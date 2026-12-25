"""Protocol compatibility tests derived from documented pyrable request shapes.

No pyrable source code is copied into this repository.
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "radio_api"))
import server


class PyrableCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.catalog = server.Catalog(Path(self.temp.name) / "stations.json")
        self.catalog.save({"title": "Moje radio", "stations": [
            {"id": "first", "name": "Pierwsza", "url": "http://example.invalid/first.mp3",
             "logo": "https://example.invalid/logo.png", "description": "Pierwszy opis"},
            {"id": "second", "name": "Druga", "url": "https://example.invalid/second.mp3"},
            {"id": "podcast", "name": "Audycja", "url": "https://example.invalid/podcast.mp3", "kind": "episode"},
        ]})

    def tearDown(self):
        self.temp.cleanup()

    def serve(self, mode):
        self.s = server.make_server("127.0.0.1", 0, self.catalog,
                                    browser_enabled=False, airable_compatibility=mode)
        self.t = threading.Thread(target=self.s.serve_forever, daemon=True)
        self.t.start()
        self.base = f"http://127.0.0.1:{self.s.server_port}"

    def stop(self):
        self.s.shutdown()
        self.s.server_close()
        self.t.join()

    def get(self, route, host="airable.wifiradiofrontier.com"):
        req = urllib.request.Request(self.base+route, headers={"Host": host})
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.loads(response.read())

    def test_pyrable_bootstrap_network_station_play(self):
        self.serve("pyrable")
        try:
            index = self.get("/")
            self.assertEqual(index["id"], ["airable", "listing", "index"])
            self.assertEqual(index["content"]["entries"][0]["url"],
                             "https://airable.wifiradiofrontier.com/frontiersmart/x_streams")
            directory = self.get("/frontiersmart/x_streams")
            self.assertEqual(directory["id"], ["frontiersmart", "network", "x_streams"])
            radios = directory["content"]["entries"]
            self.assertEqual([x["id"] for x in radios], [
                ["frontiersmart", "radio", 1], ["frontiersmart", "radio", 2]])
            self.assertEqual(radios[0]["images"][0]["width"], 128)
            station = self.get("/frontiersmart/radio/1")
            self.assertEqual(station["title"], "Pierwsza")
            self.assertEqual(station["description"], "Pierwszy opis")
            self.assertEqual(station["streams"][0]["url"],
                             "https://airable.wifiradiofrontier.com/frontiersmart/radio/1/play")
            redirect = self.get("/frontiersmart/radio/1/play")
            self.assertEqual(redirect["id"], ["frontiersmart", "redirect", 1])
            self.assertEqual(redirect["url"], "http://example.invalid/first.mp3")
            self.assertEqual(redirect["content"]["streams"][0]["id"],
                             ["frontiersmart", "stream", 1])
            self.assertEqual(self.get("/frontiersmart/radio/second/play")["url"],
                             "https://example.invalid/second.mp3")
            self.assertEqual(self.get("/frontiersmart/directory/stations")["id"],
                             ["frontiersmart", "directory", "stations"])
            self.assertEqual(self.get("/frontiersmart/radio/1")["images"][0]["url"],
                             "https://example.invalid/logo.png")
            for path in ("/frontiersmart/radio/0", "/frontiersmart/radio/3"):
                with self.subTest(path=path), self.assertRaises(urllib.error.HTTPError) as err:
                    self.get(path)
                self.assertEqual(err.exception.code, 404)
        finally:
            self.stop()

    def test_standard_mode_unchanged(self):
        self.serve("standard")
        try:
            self.assertEqual(self.get("/")["id"], ["airable", "directory", "index"])
            self.assertEqual(self.get("/frontiersmart/x_streams")["content"]["entries"][0]["id"],
                             ["frontiersmart", "radio", "first"])
            with self.assertRaises(urllib.error.HTTPError):
                self.get("/frontiersmart/radio/1")
            self.assertEqual(self.get("/frontiersmart/radio/first")["id"],
                             ["frontiersmart", "radio", "first"])
        finally:
            self.stop()

    def test_shared_catalog_and_validation(self):
        with self.assertRaises(ValueError):
            server.make_server("127.0.0.1", 0, self.catalog, airable_compatibility="weird")
        self.serve("pyrable")
        try:
            self.catalog.save({"stations": [
                {"id": "new", "name": "Nowa", "url": "http://example.invalid/new.mp3"}]})
            self.assertEqual(self.get("/frontiersmart/radio/1/play")["url"],
                             "http://example.invalid/new.mp3")
            with urllib.request.urlopen(self.base+"/health", timeout=5) as r:
                self.assertEqual(json.loads(r.read())["stations"], 1)
        finally:
            self.stop()

if __name__ == "__main__":
    unittest.main()
