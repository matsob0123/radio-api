"""One backend, one catalog, multiple receiver-facing hostnames."""
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "radio_api"))
import server
from protocols import profiles

class MultiProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.catalog = server.Catalog(Path(self.temp.name) / "stations.json")
        self.catalog.save({"stations": [
            {"id": "alpha", "name": "Alpha & Beta", "url": "http://example.invalid/a.mp3", "favorite": True},
            {"id": "beta", "name": "Beta", "url": "https://example.invalid/b.mp3"},
            {"id": "episode", "name": "Podcast", "url": "https://example.invalid/p.mp3", "kind": "episode"}
        ]})
        self.server = server.make_server("127.0.0.1", 0, self.catalog, admin_token="secret", browser_enabled=False)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def get(self, host, path, method="GET", token=None):
        headers = {"Host": host}
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(self.base+path, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.read(), r.headers

    def xml(self, host, path, method="GET"):
        return ET.fromstring(self.get(host, path, method)[0])

    def test_all_protocols_one_catalog(self):
        air = "airable.wifiradiofrontier.com"
        hama = "hama2.wifiradiofrontier.com"
        yamaha = "radioyamaha.vtuner.com"
        modern = json.loads(self.get(air, "/frontiersmart/directory/stations")[0])
        self.assertEqual(modern["content"]["entries"][0]["title"], "Alpha & Beta")
        self.assertEqual(modern["content"]["entries"][0]["images"][0]["url"],
                         "https://assets.wifiradiofrontier.com/logos/default.png")
        frontier = self.xml(hama, "/setupapp/hama/asp/BrowseXML/loginXML.asp?mac=test")
        self.assertTrue(frontier.findtext("Item/UrlDir").startswith("http://" + hama))
        vtuner = self.xml(yamaha, "/setupapp/Yamaha/asp/BrowseXML/loginXML.asp?mac=test")
        self.assertTrue(vtuner.findtext("Item/UrlDir").startswith("http://" + yamaha + "/vtuner/"))
        entries = self.xml(yamaha, "/vtuner/dir/stations")
        self.assertEqual(entries.findtext("Item/StationName"), "Alpha & Beta")
        self.assertEqual(entries.findtext("ItemCount"), "2")
        self.assertNotIn("Podcast", ET.tostring(entries).decode())
        self.catalog.save({"stations": [{"id":"new","name":"New","url":"http://example.invalid/new"}]})
        self.assertEqual(self.xml(yamaha, "/vtuner/dir/stations").findtext("Item/StationName"), "New")
        self.assertEqual(json.loads(self.get(air, "/frontiersmart/directory/stations")[0])["content"]["entries"][0]["title"], "New")

    def test_vtuner_hosts_tokens_and_paging(self):
        for host in profiles()["vtuner_xml_http"] + ["other.vtuner.com"]:
            with self.subTest(host=host):
                self.assertEqual(self.xml(host, "/setupapp/vendor/asp/BrowseXML/loginXML.asp?token=0").text, "0000000000000000")
                self.assertEqual(self.xml(host, "/setupapp/vendor/asp/BrowseXML/statxml.asp?id=alpha").findtext("Item/StationUrl"), "http://example.invalid/a.mp3")
        host = "denon.vtuner.com"
        page = self.xml(host, "/vtuner/dir/stations?startitems=2&enditems=2")
        self.assertEqual(page.findtext("ItemCount"), "2")
        self.assertEqual(len(page.findall("Item")), 1)
        self.assertEqual(page.findtext("Item/StationName"), "Beta")
        self.assertEqual(self.xml(host, "/setupapp/Denon/asp/BrowseXML/FavXML.asp", "POST").findtext("Item/StationId"), "alpha")
        self.assertEqual(self.xml(host, "/vtuner/search?search=alpha").findtext("Item/StationId"), "alpha")

    def test_assets_and_diagnostics(self):
        for path in ["/logos/default.png", "/logos/alpha.png", "/logo-default.png", "/assets/logo-default.png"]:
            data, headers = self.get("assets.wifiradiofrontier.com", path)
            self.assertEqual(headers["Content-Type"], "image/png")
            self.assertTrue(data.startswith(b"\x89PNG"))
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("assets.wifiradiofrontier.com", "/api/diagnostics")
        self.assertEqual(ctx.exception.code, 401)
        diag = json.loads(self.get("localhost", "/api/diagnostics", token="secret")[0])
        self.assertIn("vTuner XML", diag["protocols"])
        self.assertIn("denon.vtuner.com", diag["dns_profiles"]["vtuner_xml_http"])
        self.assertNotIn("time.wifiradiofrontier.com", diag["dns_profiles"]["frontier_xml_http"])

    def test_frontier_total_and_vtuner_search_mock(self):
        page = self.xml("hama.wifiradiofrontier.com", "/xml/dir/stations?startitems=2&enditems=2")
        self.assertEqual(page.findtext("ItemCount"), "2")
        self.assertEqual(page.findall("Item")[1].findtext("StationName"), "Beta")
        self.server.browser_enabled = True
        item = self.catalog.get("beta")
        with patch.object(self.catalog, "search", return_value=[item]) as search:
            page = self.xml("onkyo.vtuner.com", "/vtuner/search?search=Alpha")
            self.assertEqual(page.findtext("ItemCount"), "2")
            search.assert_called_once_with(name="Alpha")

if __name__ == "__main__":
    unittest.main()
