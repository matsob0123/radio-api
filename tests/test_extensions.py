import json
import ssl
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parents[1] / "radio_api"))
import server
import extensions

FEED = {"id": "test-feed", "name": "Podcast Test", "url": "https://example.invalid/rss.xml", "limit": 20}
RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Test</title>
<item><title>First &amp; second</title><guid>ep-1</guid><description>Metadata only</description><enclosure url="/audio.mp3" type="audio/mpeg"/></item>
<item><title>Video</title><guid>ep-2</guid><enclosure url="/video.mp4" type="video/mp4"/></item>
<item><title>Duplicate</title><guid>ep-1</guid><enclosure url="/other.mp3" type="audio/mpeg"/></item>
</channel></rss>"""


class Parsers(unittest.TestCase):
    def test_rss_enclosures(self):
        rows = extensions.parse_feed(RSS, FEED, FEED["url"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "First & second")
        self.assertEqual(rows[0]["url"], "https://example.invalid/audio.mp3")
        self.assertEqual(rows[0]["feed_id"], FEED["id"])
        self.assertEqual(rows[0]["id"], extensions.parse_feed(RSS, FEED, FEED["url"])[0]["id"])

    def test_atom(self):
        body = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Episode</title><id>one</id><link rel="enclosure" href="https://example.invalid/a.m4a" type="audio/mp4"/></entry></feed>'
        self.assertEqual(extensions.parse_feed(body, FEED, FEED["url"])[0]["codec"], "AAC")

    def test_unsafe_xml_rejected(self):
        for body in (b'<!DOCTYPE x [<!ENTITY z "test">]><rss/>', b"\x00<rss/>", b"<html/>"):
            with self.assertRaises(ValueError):
                extensions.parse_feed(body, FEED, FEED["url"])

    def test_feed_ip_policy(self):
        self.assertFalse(extensions.permitted_ip("127.0.0.1", True))
        self.assertFalse(extensions.permitted_ip("169.254.169.254", True))
        self.assertFalse(extensions.permitted_ip("192.168.1.1"))
        self.assertTrue(extensions.permitted_ip("192.168.1.1", True))
        self.assertFalse(extensions.permitted_ip("::ffff:127.0.0.1", True))
        self.assertTrue(extensions.permitted_ip("1.1.1.1"))
        with patch.object(extensions.socket, "getaddrinfo", return_value=[
            (socket.AF_INET,socket.SOCK_STREAM,6,"",("1.1.1.1",443)),
            (socket.AF_INET,socket.SOCK_STREAM,6,"",("127.0.0.1",443))]):
            with self.assertRaises(ValueError):
                extensions.addresses("example.invalid",443)

    def test_m3u(self):
        text = '#EXTM3U\n#EXTINF:-1 group-title="Polskie" tvg-logo="https://example.invalid/logo.png",Test\nhttps://example.invalid/radio\nhttps://example.invalid/radio\nfile:///etc/passwd\n'
        rows=extensions.parse_m3u(text)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["group"],"Polskie")
        self.assertEqual(rows[0]["name"],"Test")
        with self.assertRaises(ValueError):
            extensions.parse_m3u("#EXTM3U\n#EXT-X-TARGETDURATION:5\n")


class NewAPI(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.c=server.Catalog(Path(self.tmp.name)/"stations.json")
        self.c.save({"stations":[{"id":"one","name":"One","url":"https://example.invalid/one","favorite":True}],"feeds":[FEED]})
        self.http=server.make_server("127.0.0.1",0,self.c,admin_token="secret")
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True)
        self.thread.start()
        self.base=f"http://127.0.0.1:{self.http.server_port}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def req(self,path,method="GET",body=None,token="secret",headers=None):
        h={"Authorization":"Bearer "+token,**(headers or {})}
        with urllib.request.urlopen(urllib.request.Request(self.base+path,data=body,method=method,headers=h),timeout=4) as r:
            return r.read(),r.headers

    def j(self,path,**kwargs):
        return json.loads(self.req(path,**kwargs)[0])

    def test_etag_conflict_and_backup(self):
        data,h=self.req("/api/catalog")
        rev=h["ETag"]
        replacement=json.loads(data)
        replacement["title"]="Changed"
        self.req("/api/catalog",method="PUT",body=json.dumps(replacement).encode(),headers={"If-Match":rev})
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.req("/api/catalog",method="PUT",body=data,headers={"If-Match":rev})
        self.assertEqual(e.exception.code,412)
        self.assertEqual(self.j("/api/backup")["title"],"matsob0123 Radio")
        self.assertEqual(self.j("/api/catalog")["title"],"Changed")

    def test_feed_refresh_and_stale(self):
        with patch.object(server,"fetch_feed",return_value=(RSS,FEED["url"])):
            self.assertTrue(self.c.refresh_feeds())
        key=next(iter(self.c.episodes))
        self.assertEqual(self.j("/frontiersmart/directory/f-test-feed")["content"]["entries"][0]["id"][2],key)
        self.assertEqual(self.j("/frontiersmart/episode/"+key+"/play")["url"], "https://example.invalid/audio.mp3")
        root=ET.fromstring(self.req("/xml/dir/podcasts")[0])
        show=root.findall("Item")[1]
        self.assertEqual(show.findtext("ItemType"),"ShowOnDemand")
        show_id=show.findtext("ShowOnDemandID")
        episode_xml=ET.fromstring(self.req("/setupapp/hama/asp/BrowseXML/GetShowXML.asp?showid="+show_id)[0])
        self.assertEqual(episode_xml.findall("Item")[1].findtext("ShowEpisodeID"),key)
        with patch.object(server,"fetch_feed",side_effect=OSError("offline")):
            self.c.refresh_feeds()
        self.assertEqual(self.c.feed_status["test-feed"]["status"],"error")
        self.assertIsNotNone(self.c.get(key))
        restarted=server.Catalog(self.c.path)
        self.assertIsNotNone(restarted.get(key))
        self.assertIn(key,restarted.history)

    def test_feed_removal(self):
        with patch.object(server,"fetch_feed",return_value=(RSS,FEED["url"])):
            self.c.refresh_feeds()
        key=next(iter(self.c.episodes))
        data=dict(self.c.snapshot(),feeds=[])
        self.c.save(data)
        self.assertIsNone(self.c.get(key))
        self.assertIsNone(server.Catalog(self.c.path).get(key))

    def test_favorites_recent(self):
        self.assertEqual(self.j("/frontiersmart/directory/favorites")["content"]["entries"][0]["id"][2],"one")
        self.req("/frontiersmart/radio/one/play",method="HEAD")
        self.assertEqual(self.c.history,[])
        self.j("/frontiersmart/radio/one/play")
        self.assertEqual(self.j("/frontiersmart/directory/recent")["content"]["entries"][0]["id"][2],"one")
        self.assertEqual(self.c.get(server.stable("one"))["id"],"one")
        self.assertEqual(self.c.get(server.xml_id("one"))["id"],"one")

    def test_browser_pool_failover(self):
        from unittest.mock import MagicMock
        def response(value):
            context=MagicMock()
            context.__enter__.return_value.read.return_value=json.dumps(value).encode()
            return context
        row={"stationuuid":"station-uuid","name":"Mock","url":"https://example.invalid/radio","codec":"MP3","bitrate":128}
        with patch.object(server.request,"urlopen",side_effect=[OSError("pool down"),response([{"name":"node.api.radio-browser.info"},{"name":"untrusted.invalid"}]),response([row])]) as mock:
            found=self.c.search("Mock")
            self.assertEqual(found[0]["name"],"Mock")
            self.assertIn("node.api.radio-browser.info",mock.call_args.args[0].full_url)
        restarted=server.Catalog(self.c.path)
        with patch.object(server.request,"urlopen",side_effect=AssertionError("cache should avoid network")):
            self.assertEqual(restarted.search("Mock")[0]["name"],"Mock")

    def test_import_m3u_auth_and_static(self):
        rows=self.j("/api/import/m3u",method="POST",body=b"#EXTM3U\n#EXTINF:-1,New\nhttps://example.invalid/audio")
        self.assertEqual(rows[0]["name"],"New")
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.req("/api/import/m3u",method="POST",body=b"#EXTM3U",token="wrong")
        self.assertEqual(e.exception.code,401)
        _,headers=self.req("/gui/")
        self.assertIn("script-src 'self'",headers["Content-Security-Policy"])
        self.assertIn(b"login-form",self.req("/gui/app.js")[0])
        self.assertEqual(self.req("/logos/default.png")[0][:8],b"\x89PNG\r\n\x1a\n")


class TLS(unittest.TestCase):
    def test_https_socket(self):
        import shutil
        if not shutil.which("openssl"):
            self.skipTest("openssl not installed")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            cert, key=root/"cert.pem",root/"key.pem"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=localhost","-keyout",str(key),"-out",str(cert)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
            c=server.Catalog(root/"stations.json")
            srv=server.make_server("127.0.0.1",0,c)
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert,key)
            srv.tls_context=ctx
            t=threading.Thread(target=srv.serve_forever,daemon=True)
            t.start()
            try:
                # The certificate is temporary and self-signed, only for this local test.
                with urllib.request.urlopen(f"https://127.0.0.1:{srv.server_port}/health",context=ssl._create_unverified_context(),timeout=3) as r:
                    self.assertEqual(json.load(r)["status"],"ok")
            finally:
                srv.shutdown();srv.server_close();t.join()

if __name__=="__main__":
    unittest.main()
