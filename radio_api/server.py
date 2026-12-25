"""matsob0123 Radio API: local catalog and Frontier protocol adapters."""
from __future__ import annotations

from collections import deque
import argparse
import hashlib
import hmac
import json
import logging
import os
import re
import ssl
import signal
import socket
import tempfile
import zlib
import threading
import time
import tomllib
import urllib.parse as u
import urllib.request as request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tls_setup import ensure_certificate
from protocols import AIRABLE_HOSTS, host_name, is_vtuner, profiles, vtuner_route
from extensions import http_url, fetch_feed, parse_feed, parse_m3u, feed_show_id

LOG = logging.getLogger("radio-api")
AIRABLE = "https://airable.wifiradiofrontier.com"
XML_DEFAULT = "http://hama.wifiradiofrontier.com"
RADIO_BROWSER = "https://all.api.radio-browser.info"
ROOT = Path(__file__).parent
VERSION = "1.2.3"
MAX_BODY = 2 * 1024 * 1024
ID_RE = re.compile(r"[A-Za-z0-9_-]{1,28}\Z")


url = http_url

def ident(value):
    value = str(value)
    if not ID_RE.fullmatch(value):
        raise ValueError("IDs must contain 1-28 letters, digits, underscores or hyphens")
    return value


def stable(value):
    return str(int(hashlib.sha256(value.encode()).hexdigest()[:14], 16))


def text_field(value, limit, default=""):
    value = str(value if value is not None else default).strip()
    if any(ord(c) < 32 and c not in "\n\r\t" for c in value):
        raise ValueError("Invalid control character")
    return value[:limit]


def xml_id(key):
    return str(zlib.crc32(key.encode()) & 0x7FFFFFFF or 1)


def normalize(data):
    if not isinstance(data, dict):
        raise ValueError("Catalog must be an object")
    title = text_field(data.get("title"), 200, "matsob0123 Radio") or "matsob0123 Radio"
    stations = data.get("stations", [])
    if not isinstance(stations, list) or len(stations) > 5000:
        raise ValueError("stations must be an array of up to 5000 entries")
    result = []
    used = set()
    for raw in stations:
        if not isinstance(raw, dict):
            raise ValueError("Each station must be an object")
        name = text_field(raw.get("name", ""), 201)
        if not name or len(name) > 200:
            raise ValueError("Station name must have 1-200 characters")
        stream = url(raw.get("url"))
        key = ident(raw.get("id") or stable(name + "|" + stream))
        if key in used:
            raise ValueError("Duplicate ID: " + key)
        used.add(key)
        kind = raw.get("kind", "radio")
        if kind not in ("radio", "episode"):
            raise ValueError("kind must be radio or episode")
        bitrate = int(raw.get("bitrate", 128))
        if not 0 <= bitrate <= 10000:
            raise ValueError("Invalid bitrate")
        logo = str(raw.get("logo", ""))
        if logo:
            url(logo)
        result.append(dict(id=key, name=name, url=stream, group=text_field(raw.get("group"), 100, "Favorites") or "Favorites",
                           description=text_field(raw.get("description"), 1000, name), logo=logo,
                           codec=text_field(raw.get("codec"), 24, "MP3").upper(),
                           bitrate=bitrate, language=text_field(raw.get("language"), 24, "pol"),
                           country=text_field(raw.get("country"), 100, "Poland"), kind=kind,
                           favorite=raw.get("favorite") is True,
                           **({"feed_id": ident(raw["feed_id"])} if raw.get("feed_id") else {})))
    feeds = data.get("feeds", [])
    if not isinstance(feeds, list) or len(feeds) > 32:
        raise ValueError("feeds must be an array of up to 32 entries")
    clean_feeds = []
    feed_ids = set()
    for f in feeds:
        if not isinstance(f, dict):
            raise ValueError("Each feed must be an object")
        name = text_field(f.get("name"), 200)
        if not name:
            raise ValueError("Feed name required")
        address = url(f.get("url"))
        key = ident(f.get("id") or "f-" + stable(address))
        if key in feed_ids:
            raise ValueError("Duplicate feed ID")
        feed_ids.add(key)
        limit = int(f.get("limit", 30))
        if not 1 <= limit <= 100:
            raise ValueError("Feed limit must be 1-100")
        logo = url(f["logo"]) if f.get("logo") else ""
        clean_feeds.append(dict(id=key, name=name, url=address, limit=limit, logo=logo))
    return dict(title=title, stations=result, feeds=clean_feeds)


def atomic_json(path, data):
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class Conflict(Exception):
    pass


class Catalog:
    def __init__(self, path, *, history_enabled=True, allow_private_feeds=False):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.feed_lock = threading.Lock()
        self.browser_path = self.path.with_name("browser-cache.json")
        self.browser_query_path = self.path.with_name("browser-queries.json")
        self.feed_path = self.path.with_name("feed-cache.json")
        self.history_path = self.path.with_name("history.json")
        self.backup_path = self.path.with_name("stations.backup.json")
        self.history_enabled = history_enabled
        self.allow_private_feeds = allow_private_feeds
        if not self.path.exists():
            atomic_json(self.path, {"title": "matsob0123 Radio", "stations": [], "feeds": []})
        self.data = normalize(json.loads(self.path.read_text(encoding="utf-8")))
        self.browser = self.load_stations(self.browser_path)
        self.episodes = self.load_stations(self.feed_path)
        self.history = []
        if self.history_enabled and self.history_path.exists():
            try:
                self.history = [ident(x) for x in json.loads(self.history_path.read_text())][:50]
            except (ValueError, TypeError, OSError):
                LOG.warning("Ignoring invalid history cache")
        self.feed_status = {}
        self.cache = {}
        if self.browser_query_path.exists():
            try:
                for q in json.loads(self.browser_query_path.read_text())[-100:]:
                    key = tuple(q["query"])
                    if len(key) == 3 and all(isinstance(v, str) for v in key):
                        self.cache[key] = (float(q["time"]), [self.browser[k] for k in q["ids"] if k in self.browser])
            except (ValueError, KeyError, TypeError, OSError):
                LOG.warning("Ignoring invalid Radio Browser query cache")
        self.revision = self.etag()
        self.stop_event = threading.Event()

    def load_stations(self, path):
        if path.exists():
            try:
                return {s["id"]: s for s in normalize(json.loads(path.read_text(encoding="utf-8")))["stations"]}
            except (ValueError, OSError, TypeError):
                LOG.warning("Ignoring invalid cache %s", path.name)
        return {}

    def etag(self):
        return '"' + hashlib.sha256(json.dumps(self.data, sort_keys=True).encode()).hexdigest() + '"'

    def save(self, data, expected=None):
        data = normalize(data)
        if len(json.dumps(data, ensure_ascii=False, indent=2).encode()) > MAX_BODY:
            raise ValueError("Normalized catalog exceeds 2 MiB")
        with self.lock:
            if expected and expected != self.revision:
                raise Conflict("Catalog changed in another session. Reload and retry.")
            atomic_json(self.backup_path, self.data)
            atomic_json(self.path, data)
            old_feeds = {f["id"]: f for f in self.data["feeds"]}
            new_feeds = {f["id"]: f for f in data["feeds"]}
            self.data = data
            self.revision = self.etag()
            self.episodes = {k: v for k, v in self.episodes.items()
                             if v.get("feed_id") in new_feeds and old_feeds.get(v.get("feed_id")) == new_feeds[v["feed_id"]]}
            try:
                atomic_json(self.feed_path, {"stations": list(self.episodes.values())})
            except OSError:
                LOG.warning("Could not update cached feeds on disk")
            return self.data, self.revision

    def snapshot(self):
        with self.lock:
            return self.data

    def items(self):
        with self.lock:
            active = {f["id"] for f in self.data["feeds"]}
            return self.data["stations"] + [s for s in self.episodes.values() if s.get("feed_id") in active]

    def get(self, key):
        with self.lock:
            stations = self.items() + list(self.browser.values())
            direct = next((s for s in stations if s["id"] == key), None)
            if direct:
                return direct
            matches = [s for s in stations if stable(s["id"]) == key or xml_id(s["id"]) == key]
            return matches[0] if len({s["id"] for s in matches}) == 1 else None

    def played(self, key):
        if not self.history_enabled:
            return
        with self.lock:
            updated = [key] + [k for k in self.history if k != key]
            if updated[:50] != self.history:
                self.history = updated[:50]
                try:
                    atomic_json(self.history_path, self.history)
                except OSError:
                    LOG.warning("Could not save listening history")

    def refresh_feeds(self):
        if not self.feed_lock.acquire(blocking=False):
            return False
        try:
            for feed in self.snapshot()["feeds"]:
                if self.stop_event.is_set():
                    break
                key = feed["id"]
                try:
                    blob, base = fetch_feed(feed["url"], self.allow_private_feeds)
                    rows = normalize({"stations": parse_feed(blob, feed, base)})["stations"]
                    with self.lock:
                        if feed not in self.data["feeds"]:
                            continue
                        updated = {k: v for k, v in self.episodes.items() if v.get("feed_id") != key}
                        updated.update({s["id"]: s for s in rows})
                        atomic_json(self.feed_path, {"stations": list(updated.values())})
                        self.episodes = updated
                        self.feed_status[key] = {"status": "ok", "episodes": len(rows), "updated": int(time.time())}
                except (ValueError, OSError, TypeError, ET.ParseError) as exc:
                    LOG.warning("Feed %s unavailable: %s", key, type(exc).__name__)
                    with self.lock:
                        self.feed_status[key] = {"status": "error", "message": type(exc).__name__, "updated": int(time.time())}
            return True
        finally:
            self.feed_lock.release()

    def feed_worker(self, interval):
        while not self.stop_event.is_set():
            self.refresh_feeds()
            self.stop_event.wait(interval)

    def search(self, name="", country="", tag=""):
        query = (name[:120], country[:2].upper(), tag[:80])
        with self.lock:
            cached = self.cache.get(query)
            if cached and time.time() - cached[0] < 900:
                return cached[1]
        params = dict(limit=100, hidebroken="true", order="clickcount", reverse="true")
        if query[0]:
            params["name"] = query[0]
        if query[1]:
            params["countrycode"] = query[1]
        if query[2]:
            params["tag"] = query[2]
        path = "/json/stations/search?" + u.urlencode(params)

        def fetch_json(base, path):
            req = request.Request(base + path, headers={"User-Agent": "matsob0123-radio-api/" + VERSION})
            with request.urlopen(req, timeout=5) as response:
                raw = response.read(MAX_BODY + 1)
            if len(raw) > MAX_BODY:
                raise ValueError("Radio Browser response too large")
            data = json.loads(raw)
            if not isinstance(data, list):
                raise ValueError("Invalid Radio Browser response")
            return data

        try:
            rows = fetch_json(RADIO_BROWSER, path)
        except (OSError, ValueError):
            try:
                # Official server pool discovery instead of relying on a retired fixed mirror.
                nodes = fetch_json(RADIO_BROWSER, "/json/servers")
                mirrors = [node.get("name", "") for node in nodes if isinstance(node, dict)]
                mirrors = list(dict.fromkeys(n for n in mirrors if re.fullmatch(r"[a-z0-9-]+\.api\.radio-browser\.info", n) and n != "all.api.radio-browser.info"))
                for mirror in mirrors[:2]:
                    try:
                        rows = fetch_json("https://" + mirror, path)
                        break
                    except (OSError, ValueError):
                        continue
                else:
                    raise OSError("Radio Browser mirrors unavailable")
            except (OSError, ValueError):
                if cached:
                    LOG.warning("Radio Browser unavailable, returning cached results")
                    return cached[1]
                raise
        found = []
        for row in rows:
            try:
                if not isinstance(row, dict):
                    continue
                stream = row.get("url_resolved") or row["url"]
                if row.get("hls") or not row.get("stationuuid"):
                    continue
                item = dict(id="rb-" + stable(row["stationuuid"]), name=row["name"][:200], url=stream,
                            group="Radio Browser", codec=row.get("codec") or "MP3", bitrate=row.get("bitrate") or 128,
                            logo=row.get("favicon") or "", country=row.get("country") or "", description=row.get("tags") or "")
                if item["logo"]:
                    try:
                        url(item["logo"])
                    except ValueError:
                        item["logo"] = ""
                found.extend(normalize({"stations": [item]})["stations"])
            except (KeyError, ValueError, TypeError):
                continue
        found = list({s["id"]: s for s in found}.values())
        with self.lock:
            self.browser.update({s["id"]: s for s in found})
            self.browser = dict(list(self.browser.items())[-5000:])
            atomic_json(self.browser_path, {"stations": list(self.browser.values())})
            if len(self.cache) >= 100:
                self.cache.pop(min(self.cache, key=lambda k: self.cache[k][0]), None)
            self.cache[query] = (time.time(), found)
            atomic_json(self.browser_query_path, [{"query": list(k), "time": t, "ids": [s["id"] for s in vals]}
                                                  for k, (t, vals) in self.cache.items()])
        return found


def import_toml(path):
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    rows = []
    for group, value in data.items():
        items = value if group == "station" else value.get("station", []) if isinstance(value, dict) else []
        for s in items:
            rows.append(dict(id=stable(group + "/" + str(s.get("id", s["name"]))), name=s["name"], url=s["url"],
                             group="Favorites" if group == "station" else value.get("label", group)))
    return normalize({"stations": rows})


def import_pyrable(path):
    # JSON export of the configuration dictionary, never execute Python configs.
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data = data.get("my_pyrable", data)
    return normalize({"title": data.get("name", "matsob0123 Radio"),
                      "stations": [dict(name=s["title"], url=s["url"], description=s.get("description", ""),
                                        logo=s.get("image", {}).get("url", "") if isinstance(s.get("image"), dict)
                                        else s.get("image", "")) for s in data["stations"]]})


def xml_list(items, total=None):
    root = ET.Element("ListOfItems")
    ET.SubElement(root, "ItemCount").text = str(sum(i["ItemType"] != "Previous" for i in items) if total is None else total)
    for item in items:
        node = ET.SubElement(root, "Item")
        for key, value in item.items():
            ET.SubElement(node, key).text = str(value)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


class DebugEvents:
    def __init__(self):
        self.lock = threading.Lock()
        self.events = deque(maxlen=500)

    def add(self, event, **fields):
        row = dict(time=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), event=event, **fields)
        with self.lock:
            self.events.append(row)
        LOG.debug("Network: %s", json.dumps(row, ensure_ascii=True))

    def snapshot(self):
        with self.lock:
            return list(reversed(self.events))


def clean_debug(value, limit=200):
    return re.sub(r"[\x00-\x1f\x7f]", "?", str(value))[:limit]


class Handler(BaseHTTPRequestHandler):
    server_version = "matsob0123-radio-api/" + VERSION

    def parse_request(self):
        # A persistent connection must not reuse metadata from a previous request.
        self.headers = {}
        self.path = ""
        return super().parse_request()

    def send_response(self, code, message=None):
        headers = getattr(self, "headers", {})
        try:
            path = u.urlsplit(getattr(self, "path", "")).path
        except ValueError:
            path = "-"
        # Do not record query strings, arbitrary path IDs, tokens or headers.
        if path not in ("/", "/health", "/frontiersmart", "/gui/", "/gui", "/api/catalog", "/api/diagnostics"):
            parts = path.strip("/").split("/")
            known = {"frontiersmart", "directory", "radio", "episode", "feed", "play", "setupapp", "vtuner", "logos", "assets", "api", "gui", "podcasts", "stations", "search", "loginxml.asp", "navxml.asp", "favxml.asp", "statxml.asp", "browsexml", "asp", "hama"}
            path = "/" + "/".join(x if x.lower() in known else "[id]" for x in parts[:12])
        if not getattr(self, "path", "").startswith("/api/debug"):
            self.server.debug_events.add("HTTP", peer=self.client_address[0],
                host=clean_debug(host_name(headers.get("Host", ""))),
                forwarded=clean_debug(headers.get("X-Forwarded-For", "")),
                agent=clean_debug(headers.get("User-Agent", "")),
                method=clean_debug(getattr(self, "command", "") or "-", 16),
                path=path, status=code, http=clean_debug(getattr(self, "request_version", "")),
                tls=self.connection.version() if isinstance(self.connection, ssl.SSLSocket) else None)
        super().send_response(code, message)

    def log_message(self, fmt, *args):
        # Parsing can fail before headers, command or path exist. Never log raw
        # request lines, query credentials or untrusted parser error messages.
        host = host_name(getattr(self, "headers", {}).get("Host", ""))
        method = getattr(self, "command", None) or "-"
        try:
            path = u.urlsplit(getattr(self, "path", "")).path
        except ValueError:
            path = "-"
        path = re.sub(r"[\x00-\x1f\x7f]", "?", path)[:512] or "-"
        LOG.info("%s %s host=%s path=%s", self.client_address[0],
                 method if re.fullmatch(r"[A-Z]{1,16}", method) else "-",
                 host if re.fullmatch(r"[a-z0-9.-]{1,253}", host) else "-", path)

    def log_error(self, fmt, *args):
        # Timeouts are normal for idle browser/proxy connections.
        if fmt.startswith("Request timed out"):
            self.server.debug_events.add("timeout", peer=self.client_address[0])
            LOG.debug("Idle/read timeout from %s", self.client_address[0])
        else:
            code = args[0] if args and isinstance(args[0], int) else "-"
            LOG.warning("HTTP request rejected from %s (status=%s); check HTTP/HTTPS port if repeated",
                        self.client_address[0], code)

    def send(self, body, status=200, mime="application/json", headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if headers:
            for name, value in headers.items():
                self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def error(self, code, message):
        self.send({"error": message}, code)

    @property
    def catalog(self):
        return self.server.catalog

    @property
    def jsonbase(self):
        return self.server.json_base

    @property
    def xmlbase(self):
        if self.server.xml_base:
            return self.server.xml_base
        host = self.headers.get("Host", "").split(":")[0].lower()
        if re.fullmatch(r"[a-z0-9-]+\.wifiradiofrontier\.com", host):
            return "http://" + host
        return XML_DEFAULT

    def default_logo(self):
        return self.send((ROOT / "icon.png").read_bytes(), mime="image/png")

    def admin(self):
        token = self.server.admin_token
        if not token:
            self.error(403, "Editing is disabled; set ADMIN_TOKEN")
            return False
        if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()):
            self.error(401, "Admin token required")
            return False
        return True

    def entry(self, kind, key, title, namespace="frontiersmart"):
        path = "/" + "/".join([namespace, kind, u.quote(str(key), safe="")])
        return {"id": [namespace, kind, key], "title": title, "url": self.jsonbase + path}

    def station(self, s, namespace="frontiersmart", public_id=None):
        # In pyrable mode, older Airable firmware uses an integer in the
        # station's JSON ID and requests /frontiersmart/radio/<number>.
        key = s["id"] if public_id is None else public_id
        e = self.entry(s["kind"], key, s["name"], namespace)
        image = {"url": s["logo"] or ("https://" + AIRABLE_HOSTS[1] if self.jsonbase == AIRABLE else self.jsonbase) + "/logos/default.png",
                 "size": [128, 128], "type": "cover"}
        if self.server.airable_compatibility == "pyrable" and namespace == "frontiersmart":
            image.update(width=128, height=128)
        e["images"] = [image]
        e["contains"] = ["feeds", "networks"]
        return e

    def details(self, s, namespace="frontiersmart", public_id=None):
        e = self.station(s, namespace, public_id=public_id)
        station_key = s["id"] if public_id is None else public_id
        e.update(description=s["description"], slogan=s["name"], content={"entries": []},
                 language={"id": [namespace, "language", s["language"]], "iso": s["language"], "title": s["language"]},
                 place={"id": [namespace, "place", stable(s["country"])], "title": s["country"], "type": "country"})
        e["streams"] = [{"id": [namespace, "stream", station_key], "codec": {"name": s["codec"], "bitrate": s["bitrate"]},
                         "reliability": 1, "url": e["url"] + "/play", "title": s["name"]}]
        return e

    def index(self):
        ns = "frontiersmart"
        if self.server.airable_compatibility == "pyrable":
            # Optional bootstrap shape used by early FS2340 Airable clients.
            # The standard bootstrap remains the default for other receivers.
            return {"id": ["airable", "listing", "index"], "title": "Index", "url": self.jsonbase + "/",
                    "content": {"entries": [{"id": [ns, "directory", "radio"],
                                            "title": self.catalog.snapshot()["title"],
                                            "url": self.jsonbase + "/frontiersmart/x_streams"}]}}
        return {"id": ["airable", "directory", "index"], "title": "Index", "url": self.jsonbase + "/",
                "content": {"entries": [{"id": [ns, "service", "radio"], "title": "Internet radio",
                                         "url": self.jsonbase + "/frontiersmart"},
                                        {"id": [ns, "service", "feed"], "title": "Podcasts",
                                         "url": self.jsonbase + "/frontiersmart/directory/podcasts"}]}}

    def directories(self, key):
        stations = self.catalog.items()
        groups = sorted({s["group"] for s in stations if s["kind"] == "radio"})
        if key == "root":
            return [("stations", "All stations"), ("favorites", "Favorites"), ("groups", "Folders"), ("podcasts", "Podcasts")] + ([("recent", "Recently played")] if self.catalog.history_enabled else []) + (
                [("browser", "Radio Browser")] if self.server.browser_enabled else [])
        if key == "groups":
            return [("g-" + stable(g), g) for g in groups]
        if key == "podcasts":
            return [("f-" + f["id"], f["name"]) for f in self.catalog.snapshot()["feeds"]]
        if key == "browser" and self.server.browser_enabled:
            return [("rb-pl", "Poland"), ("rb-world", "Popular worldwide"), ("rb-tag-jazz", "Jazz"),
                    ("rb-tag-rock", "Rock"), ("rb-tag-classical", "Classical"), ("rb-tag-news", "News")]
        return []

    def directory_stations(self, key):
        stations = self.catalog.items()
        if key == "favorites":
            return [s for s in stations if s.get("favorite")]
        if key == "recent" and self.catalog.history_enabled:
            return [s for k in list(self.catalog.history) if (s := self.catalog.get(k))]
        if key == "stations":
            return [s for s in stations if s["kind"] == "radio"]
        if key == "podcasts":
            return [s for s in stations if s["kind"] == "episode" and not s.get("feed_id")]
        if key.startswith("f-"):
            return [s for s in stations if s.get("feed_id") == key[2:]]
        if key.startswith("g-"):
            return [s for s in stations if "g-" + stable(s["group"]) == key and s["kind"] == "radio"]
        if key in ("rb-pl", "rb-world") and self.server.browser_enabled:
            return self.catalog.search(country="PL" if key == "rb-pl" else "")
        if key.startswith("rb-tag-") and self.server.browser_enabled:
            return self.catalog.search(tag=key[7:])
        return []

    def json_directory(self, key, namespace="frontiersmart"):
        entries = [self.entry("directory", k, title, namespace) for k, title in self.directories(key)]
        entries += [self.station(s, namespace) for s in self.directory_stations(key)]
        title = next((name for k, name in self.directories("root") + self.directories("groups") + self.directories("browser") + self.directories("podcasts") if k == key), self.catalog.snapshot()["title"])
        obj = self.entry("directory", key, title, namespace)
        if key.startswith("f-"):
            obj["id"][1] = "feed"
        obj["content"] = {"entries": entries}
        self.send(obj)

    def xml_station(self, s):
        if s["kind"] == "episode":
            return dict(ItemType="ShowEpisode", ShowEpisodeID=s["id"], ShowName=s["group"], ShowEpisodeName=s["name"],
                        ShowEpisodeURL=s["url"], Logo=s["logo"] or self.xmlbase + "/logos/default.png", ShowDesc=s["description"], ShowMime=s["codec"],
                        ShowFormat="Podcast", Lang=s["language"], Country=s["country"], BookmarkShow="")
        return dict(ItemType="Station", StationId=xml_id(s["id"]), StationName=s["name"], StationUrl=s["url"],
                    StationDesc=s["description"], Logo=s["logo"] or self.xmlbase + "/logos/default.png", StationFormat=s["group"], StationLocation=s["country"],
                    StationBandWidth=s["bitrate"], StationMime=s["codec"], Relia=5)

    def xml_directory(self, key, q):
        items = []
        if key != "root":
            parent = "groups" if key.startswith("g-") else "podcasts" if key.startswith("f-") else "browser" if key.startswith("rb-") else "root"
            p = self.xmlbase + "/xml/dir/" + parent
            items.append(dict(ItemType="Previous", Title="Back", UrlPrevious=p, UrlPreviousBackUp=p))
        for sub, title in self.directories(key):
            p = self.xmlbase + "/xml/dir/" + sub
            items.append(dict(ItemType="Dir", Title=title, UrlDir=p, UrlDirBackUp=p))
        items += [self.xml_station(s) for s in self.directory_stations(key)]
        if key == "podcasts":
            # Use explicit ShowOnDemand objects as well as manual episode items.
            for item in items:
                if item["ItemType"] == "Dir" and "/f-" in item["UrlDir"]:
                    k = item["UrlDir"].rsplit("/", 1)[-1]
                    link = item["UrlDir"]
                    title = item["Title"]
                    item.clear()
                    item.update(ItemType="ShowOnDemand", ShowOnDemandID=feed_show_id(k[2:]), ShowOnDemandName=title,
                                ShowOnDemandURL=link, ShowOnDemandURLBackUp=link, BookmarkShow="")
        total = sum(i["ItemType"] != "Previous" for i in items)
        params = {k.lower(): v for k, v in q.items()}
        start = max(0, int(params.get("startitems", ["1"])[0]) - 1)
        end = max(start, int(params.get("enditems", [str(len(items))])[0]))
        if key != "root" and items and items[0]["ItemType"] == "Previous":
            items = items[:1] + items[1:][start:end]
        else:
            items = items[start:end]
        self.send(xml_list(items, total), mime="text/html; charset=UTF-8")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            self.route()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (ValueError, TypeError, KeyError) as e:
            self.error(400, str(e))
        except (OSError, TimeoutError, request.URLError) as e:
            LOG.warning("Dependency unavailable: %s", type(e).__name__)
            self.error(503, "Catalog dependency unavailable")

    def route(self):
        parsed = u.urlsplit(self.path)
        p = u.unquote(parsed.path).rstrip("/") or "/"
        low = p.lower()
        q = u.parse_qs(parsed.query, keep_blank_values=True)
        host = host_name(self.headers.get("Host", ""))
        if low.startswith("/vtuner/") or low == "/vtuner" or (is_vtuner(host) and (low.startswith("/setupapp/") or p == "/")):
            return vtuner_route(self, p, q)
        if low in ("/logo-default.png", "/logos/logo-internet-radio.png", "/assets/logo-default.png") or re.fullmatch(r"/logos/[A-Za-z0-9_-]{1,28}\.png", p):
            return self.default_logo()
        if p == "/health":
            return self.send({"status": "ok", "version": VERSION, "stations": len(self.catalog.snapshot()["stations"]), "feeds": len(self.catalog.snapshot()["feeds"])})
        if p in ("/gui", "/admin"):
            return self.send((ROOT / "admin.html").read_bytes(), mime="text/html; charset=UTF-8",
                             headers={"Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})
        if p in ("/gui/app.js", "/gui/style.css", "/logos/default.png"):
            filename, mime = {"/gui/app.js": ("admin.js", "text/javascript; charset=UTF-8"),
                              "/gui/style.css": ("admin.css", "text/css; charset=UTF-8"),
                              "/logos/default.png": ("icon.png", "image/png")}[p]
            return self.send((ROOT / filename).read_bytes(), mime=mime)
        if p == "/api/catalog":
            if self.admin():
                with self.catalog.lock:
                    return self.send(self.catalog.snapshot(), headers={"ETag": self.catalog.revision})
            return
        if p == "/api/search":
            if not self.admin():
                return
            if not self.server.browser_enabled:
                return self.error(403, "Radio Browser disabled")
            return self.send(self.catalog.search(q.get("name", [""])[0], q.get("country", [""])[0], q.get("tag", [""])[0]))
        if p == "/api/debug":
            if not self.admin():
                return
            return self.send({"events": self.server.debug_events.snapshot(), "log_level": logging.getLevelName(LOG.getEffectiveLevel()), "limit": 500})
        if p == "/api/diagnostics":
            if not self.admin():
                return
            with self.catalog.lock:
                return self.send({"version": VERSION, "stations": len(self.catalog.data["stations"]),
                                  "episodes": len(self.catalog.episodes), "feeds": self.catalog.data["feeds"],
                                  "feed_status": self.catalog.feed_status, "refreshing": self.catalog.feed_lock.locked(),
                                  "history_enabled": self.catalog.history_enabled, "browser_enabled": self.server.browser_enabled,
                                  "protocols": ["Airable JSON", "Frontier XML", "vTuner XML", "Airable assets"],
                                  "airable_compatibility": self.server.airable_compatibility,
                                  "dns_profiles": profiles(), "data_directory": str(self.catalog.path.parent),
                                  "json_base_url": self.jsonbase, "xml_base_url": self.xmlbase,
                                  "browser_cache": len(self.catalog.browser), "backup": self.catalog.backup_path.exists()})
        if p == "/api/backup":
            if not self.admin():
                return
            if not self.catalog.backup_path.exists():
                return self.error(404, "No previous catalog yet")
            return self.send(self.catalog.backup_path.read_bytes(), headers={"Content-Disposition": 'attachment; filename="stations.backup.json"'})
        if p == "/playlist.m3u":
            rows = ["#EXTM3U"]
            for s in self.catalog.items():
                name = s["name"].replace("\r", " ").replace("\n", " ")
                group = s["group"].replace('"', "").replace("\n", " ").replace("\r", " ")
                rows += ['#EXTINF:-1 group-title="' + group + '",' + name, s["url"]]
            return self.send("\n".join(rows) + "\n", mime="audio/x-mpegurl")
        if low.startswith("/setupapp/"):
            if low.endswith("/loginxml.asp"):
                if q.get("token") == ["0"]:
                    return self.send("<EncryptedToken>3a3f5ac48a1dab4e</EncryptedToken>", mime="text/html; charset=UTF-8")
                return self.xml_directory("root", q)
            if low.endswith("/search.asp"):
                if q.get("sSearchtype") == ["3"] or q.get("sSearchtype") == ["5"]:
                    s = self.catalog.get(q.get("Search", [""])[0])
                    if s and self.command != "HEAD":
                        self.catalog.played(s["id"])
                    return self.send(xml_list([self.xml_station(s)] if s else []), mime="text/html; charset=UTF-8")
                return self.send(xml_list([]), mime="text/html; charset=UTF-8")
            if low.endswith("/getshowxml.asp"):
                show = q.get("showid", ["podcasts"])[0]
                key = next(("f-" + f["id"] for f in self.catalog.snapshot()["feeds"] if feed_show_id(f["id"]) == show), show)
                return self.xml_directory(key, q)
            if low.endswith("/favxml.asp"):
                return self.xml_directory("favorites", q)
            if low.endswith("/navxml.asp"):
                return self.xml_directory("root", q)
        if p.startswith("/xml/dir/") or p.startswith("/xmlapi/dir/"):
            return self.xml_directory(p.split("/")[-1], q)
        if p in ("/xmlapi/dir", "/xml"):
            return self.xml_directory("root", q)
        if p in ("/", "/index"):
            return self.send(self.index()) if p == "/" else self.json_directory("root")
        if p == "/api/dir":
            return self.json_directory("root", "api")
        if p in ("/frontiersmart", "/frontiersmart/directory/radio", "/frontiersmart/service/radio"):
            return self.json_directory("root")
        if p == "/frontiersmart/service/feed":
            return self.json_directory("podcasts")
        if p == "/frontiersmart/x_streams":
            title = self.catalog.snapshot()["title"]
            items = self.directory_stations("stations")
            numeric = self.server.airable_compatibility == "pyrable"
            entries = [self.station(s, public_id=i if numeric else None) for i, s in enumerate(items, start=1)]
            return self.send({"id": ["frontiersmart", "network", "x_streams"], "title": title,
                              "description": title, "slogan": title,
                              "images": [{"url": self.jsonbase + "/logos/default.png", "size": [128, 128],
                                          "width": 128, "height": 128, "type": "cover"}],
                              "url": self.jsonbase + p, "content": {"entries": entries}})
        parts = p.strip("/").split("/")
        if len(parts) == 3 and parts[0] in ("frontiersmart", "api") and parts[1] in ("directory", "dir", "feed"):
            return self.json_directory(parts[2], parts[0])
        if len(parts) in (3, 4) and parts[0] in ("frontiersmart", "api") and parts[1] in ("radio", "episode", "play", "stream"):
            if len(parts) == 4 and parts[3] != "play":
                return self.error(404, "Not found")
            s = None
            numeric_id = None
            if (self.server.airable_compatibility == "pyrable" and
                    parts[0] == "frontiersmart" and parts[1] in ("radio", "play", "stream") and
                    parts[2].isascii() and parts[2].isdecimal()):
                index = int(parts[2])
                # Reject zero/out-of-range identifiers; never allow negative
                # indexing to select an unintended station.
                items = self.directory_stations("stations")
                if 1 <= index <= len(items):
                    s = items[index - 1]
                    numeric_id = index
            if not s:
                s = self.catalog.get(parts[2])
            if not s:
                return self.error(404, "Station not found")
            d = self.details(s, parts[0], public_id=numeric_id)
            if len(parts) == 4 or parts[1] in ("play", "stream"):
                if self.command != "HEAD":
                    self.catalog.played(s["id"])
                return self.send({"id": [parts[0], "redirect", numeric_id if numeric_id is not None else s["id"]], "title": "Play Stream",
                                  "url": s["url"], "codec": d["streams"][0]["codec"], "content": d})
            return self.send(d)
        if p.startswith("/xmlapi/radio/"):
            s = self.catalog.get(p.split("/")[-1])
            if s and self.command != "HEAD":
                self.catalog.played(s["id"])
            return self.send(s["url"], mime="audio/x-mpegurl") if s else self.error(404, "Station not found")
        return self.error(404, "Not found")

    def read_body(self):
        if self.headers.get("Transfer-Encoding"):
            raise ValueError("Chunked requests are not supported")
        n = int(self.headers.get("Content-Length", "0"))
        if not 0 < n <= MAX_BODY:
            raise ValueError("Request must be between 1 byte and 2 MiB")
        data = self.rfile.read(n)
        if len(data) != n:
            raise ValueError("Incomplete request")
        return data

    def do_PUT(self):
        if u.urlsplit(self.path).path != "/api/catalog":
            return self.error(404, "Not found")
        if not self.admin():
            return
        try:
            body = json.loads(self.read_body())
            result, revision = self.catalog.save(body, self.headers.get("If-Match"))
            self.send(result, headers={"ETag": revision})
        except Conflict as e:
            self.error(412, str(e))
        except (ValueError, TypeError, KeyError) as e:
            self.error(400, str(e))
        except OSError:
            self.error(500, "Could not write catalog")

    def do_POST(self):
        path = u.urlsplit(self.path).path
        if (is_vtuner(host_name(self.headers.get("Host", ""))) and path.lower().startswith("/setupapp/")) or path.lower().startswith("/vtuner/"):
            return self.do_GET()
        if path not in ("/api/feeds/refresh", "/api/import/m3u"):
            return self.error(404, "Not found")
        if not self.admin():
            return
        if path == "/api/feeds/refresh":
            threading.Thread(target=self.catalog.refresh_feeds, daemon=True).start()
            return self.send({"status": "refresh requested"}, 202)
        try:
            rows = parse_m3u(self.read_body().decode("utf-8-sig"))
            return self.send(normalize({"stations": rows})["stations"])
        except (ValueError, TypeError) as exc:
            self.error(400, str(exc))


class RadioServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

    def __init__(self, address, handler):
        self.slots = threading.BoundedSemaphore(64)
        self.tls_context = None
        self.debug_events = DebugEvents()
        super().__init__(address, handler)

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(10)
        self.debug_events.add("TCP", peer=addr[0], port=self.server_port, direct_tls=bool(self.tls_context))
        if self.tls_context:
            # Handshake occurs in the bounded worker, not on the accept thread.
            sock = self.tls_context.wrap_socket(sock, server_side=True, do_handshake_on_connect=False)
        return sock, addr

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            if isinstance(request, ssl.SSLSocket):
                try:
                    request.do_handshake()
                    self.debug_events.add("TLS OK", peer=client_address[0], tls=request.version(), cipher=request.cipher()[0])
                except (OSError, ssl.SSLError) as exc:
                    self.debug_events.add("TLS ERROR", peer=client_address[0], reason=clean_debug(getattr(exc, "reason", None) or type(exc).__name__))
                    self.shutdown_request(request)
                    return
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def make_server(host, port, catalog, json_base=AIRABLE, xml_base="", admin_token="", browser_enabled=True,
                airable_compatibility="standard"):
    if airable_compatibility not in ("standard", "pyrable"):
        raise ValueError("airable_compatibility must be standard or pyrable")
    server = RadioServer((host, port), Handler)
    server.daemon_threads = True
    server.catalog = catalog
    server.json_base = url(json_base).rstrip("/")
    server.xml_base = url(xml_base).rstrip("/") if xml_base else ""
    server.admin_token = admin_token
    server.browser_enabled = browser_enabled
    server.airable_compatibility = airable_compatibility
    return server


def main():
    logging.basicConfig(level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO").upper(), logging.INFO), format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(description="matsob0123 Radio API")
    p.add_argument("--data", default=os.environ.get("DATA_DIR", "data"))
    p.add_argument("--host", default=os.environ.get("BIND_HOST", "0.0.0.0"))
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    p.add_argument("--import-toml")
    p.add_argument("--import-pyrable")
    p.add_argument("--import-m3u")
    p.add_argument("--auto-tls", action="store_true", default=os.environ.get("AUTO_TLS", "false").lower() == "true",
                   help="Generate and reuse a private self-signed certificate in the data directory")
    p.add_argument("--tls-cert", default=os.environ.get("TLS_CERT", ""))
    p.add_argument("--tls-key", default=os.environ.get("TLS_KEY", ""))
    p.add_argument("--tls-port", type=int, default=int(os.environ.get("TLS_PORT", "8443")))
    a = p.parse_args()
    catalog = Catalog(Path(a.data) / "stations.json", history_enabled=os.environ.get("HISTORY_ENABLED", "true").lower() == "true",
                      allow_private_feeds=os.environ.get("ALLOW_PRIVATE_FEEDS", "false").lower() == "true")
    imports = [a.import_toml, a.import_pyrable, a.import_m3u]
    if any(imports):
        if sum(bool(x) for x in imports) != 1:
            p.error("Choose one import format")
        catalog.save(import_toml(a.import_toml) if a.import_toml else import_pyrable(a.import_pyrable) if a.import_pyrable
                     else {"stations": parse_m3u(Path(a.import_m3u).read_text(encoding="utf-8-sig"))})
        return
    if bool(a.tls_cert) != bool(a.tls_key):
        p.error("TLS certificate and key are both required")
    if a.auto_tls and not a.tls_cert:
        try:
            a.tls_cert, a.tls_key = map(str, ensure_certificate(Path(a.data)))
        except (ValueError, RuntimeError, OSError) as exc:
            p.error(str(exc))
    interval = max(300, min(86400, int(os.environ.get("FEED_REFRESH_SECONDS", "1800"))))
    threading.Thread(target=catalog.feed_worker, args=(interval,), daemon=True).start()
    settings = dict(json_base=os.environ.get("JSON_BASE_URL", AIRABLE), xml_base=os.environ.get("XML_BASE_URL", ""),
                    admin_token=os.environ.get("ADMIN_TOKEN", ""),
                    browser_enabled=os.environ.get("RADIO_BROWSER_ENABLED", "true").lower() == "true",
                    airable_compatibility=os.environ.get("AIRABLE_COMPATIBILITY", "standard").lower())
    server = make_server(a.host, a.port, catalog, **settings)
    tls = None
    if a.tls_cert or a.tls_key:
        if not (a.tls_cert and a.tls_key):
            p.error("TLS certificate and key are both required")
        tls = make_server(a.host, a.tls_port, catalog, **settings)
        tls.debug_events = server.debug_events
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(a.tls_cert, a.tls_key)
        tls.tls_context = ctx
        threading.Thread(target=tls.serve_forever, daemon=True).start()
        LOG.info("HTTPS on %s:%s", a.host, a.tls_port)
    LOG.info("Active protocols: Airable JSON (%s), Frontier XML, vTuner XML and Airable assets", settings["airable_compatibility"])
    LOG.info("HTTP on %s:%s; admin editing %s", a.host, a.port, "enabled" if settings["admin_token"] else "disabled")
    def stop_signal(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop_signal)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        catalog.stop_event.set()
        server.server_close()
        if tls:
            tls.shutdown()
            tls.server_close()


if __name__ == "__main__":
    main()
