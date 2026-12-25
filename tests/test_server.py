import importlib.util
import sys
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parents[1] / "radio_api"))
spec = importlib.util.spec_from_file_location("server", Path(__file__).parents[1] / "radio_api/server.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
SAMPLE = {"title": "Test radio", "stations": [
    {"id": "test1", "name": "Rock & Jazz <PL>", "url": "http://example.invalid/radio.mp3", "group": "PL"},
    {"id": "pod1", "name": "Episode", "url": "https://example.invalid/e.mp3", "kind": "episode"},
]}


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.c = s.Catalog(Path(self.temp.name) / "stations.json")
        self.c.save(SAMPLE)
        self.server = s.make_server("127.0.0.1", 0, self.c, json_base="https://radio.example.invalid",
                                    xml_base="http://radio.example.invalid", admin_token="secret")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def get(self, p, token=False):
        req = urllib.request.Request(self.base+p, headers={"Authorization": "Bearer secret"} if token else {})
        with urllib.request.urlopen(req, timeout=4) as r:
            data = r.read()
            self.assertEqual(len(data), int(r.headers["Content-Length"]))
            return data

    def j(self, p, token=False):
        return json.loads(self.get(p, token))

    def test_json_index_and_catalog(self):
        self.assertEqual(self.j("/")["id"], ["airable", "directory", "index"])
        self.assertEqual(len(self.j("/")["content"]["entries"]), 2)
        self.assertEqual(self.j("/frontiersmart/directory/stations")["content"]["entries"][0]["title"], SAMPLE["stations"][0]["name"])
        self.assertEqual(self.j("/frontiersmart/radio/test1")["streams"][0]["url"], "https://radio.example.invalid/frontiersmart/radio/test1/play")
        self.assertEqual(self.j("/frontiersmart/radio/test1/play")["url"], SAMPLE["stations"][0]["url"])
        self.assertEqual(self.j("/frontiersmart/x_streams")["content"]["entries"][0]["id"][2], "test1")
        self.assertEqual(self.j("/api/play/test1")["id"][1], "redirect")

    def test_xml_and_preset(self):
        self.assertIn(b"EncryptedToken", self.get("/setupapp/hama/asp/BrowseXML/loginXML.asp?token=0"))
        root = ET.fromstring(self.get("/setupapp/hama/asp/BrowseXML/loginXML.asp?gofile=&mac=test"))
        self.assertEqual(root.findtext("Item/ItemType"), "Dir")
        items = ET.fromstring(self.get("/xml/dir/stations?startItems=1&endItems=100"))
        station = items.findall("Item")[1]
        self.assertEqual(station.findtext("StationName"), SAMPLE["stations"][0]["name"])
        key = station.findtext("StationId")
        selected = ET.fromstring(self.get("/setupapp/hama/asp/BrowseXML/Search.asp?sSearchtype=3&Search="+key))
        self.assertEqual(selected.findtext("Item/StationUrl"), SAMPLE["stations"][0]["url"])

    def test_podcast(self):
        self.assertEqual(self.j("/frontiersmart/directory/podcasts")["content"]["entries"][0]["id"][1], "episode")
        self.assertEqual(self.j("/frontiersmart/episode/pod1/play")["url"], SAMPLE["stations"][1]["url"])
        root = ET.fromstring(self.get("/setupapp/hama/asp/BrowseXML/Search.asp?sSearchtype=5&Search=pod1"))
        self.assertEqual(root.findtext("Item/ShowEpisodeURL"), SAMPLE["stations"][1]["url"])

    def test_admin_auth_and_persistence(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/api/catalog")
        self.assertEqual(e.exception.code, 401)
        self.assertEqual(self.j("/api/catalog", True)["title"], "Test radio")
        payload = json.dumps({"title": "Updated", "stations": []}).encode()
        q = urllib.request.Request(self.base+"/api/catalog", data=payload, method="PUT",
                                   headers={"Authorization": "Bearer secret", "Content-Type": "application/json"})
        with urllib.request.urlopen(q) as r:
            self.assertEqual(r.status, 200)
        self.assertEqual(s.Catalog(self.c.path).snapshot()["title"], "Updated")

    def test_invalid_urls_and_ids(self):
        for row in [{"name":"x","url":"file:///etc/passwd"}, {"name":"x","url":"https://user:pass@example.com/"}, {"id":"../x","name":"x","url":"https://example.com/"}]:
            with self.assertRaises(ValueError):
                s.normalize({"stations":[row]})

    def test_browser_mock_and_cache(self):
        row = {"stationuuid":"abc", "name":"Test", "url":"https://example.invalid/stream", "codec":"AAC", "bitrate":96}
        with patch.object(s.request, "urlopen") as mock:
            mock.return_value.__enter__.return_value.read.return_value = json.dumps([row]).encode()
            rows = self.c.search(country="PL")
            self.assertEqual(rows[0]["codec"], "AAC")
            self.c.search(country="PL")
            mock.assert_called_once()
        restarted = s.Catalog(self.c.path)
        self.assertEqual(restarted.get(rows[0]["id"])["name"], "Test")

    def test_importers(self):
        p = Path(self.temp.name) / "stations.toml"
        p.write_text('[Poland]\nlabel="PL"\n[[Poland.station]]\nid="x"\nname="Test"\nurl="https://example.invalid/a"\n')
        self.assertEqual(s.import_toml(p)["stations"][0]["group"], "PL")
        p = p.with_suffix(".json")
        p.write_text(json.dumps({"name":"Test","stations":[{"title":"Test","url":"https://example.invalid/a"}]}))
        self.assertEqual(s.import_pyrable(p)["stations"][0]["name"], "Test")

    def test_health_playlist_ui_unknown(self):
        self.assertEqual(self.j("/health")["status"], "ok")
        self.assertIn(b"#EXTM3U", self.get("/playlist.m3u"))
        self.assertIn(b"matsob0123 Radio API", self.get("/gui/"))
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/frontiersmart/radio/missing")
        self.assertEqual(e.exception.code, 404)

if __name__ == "__main__":
    unittest.main()
