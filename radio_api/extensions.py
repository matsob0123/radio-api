"""Small, dependency-free importers and bounded podcast metadata fetching."""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import re
import socket
import ssl
import time
import zlib
import urllib.parse as u
import xml.etree.ElementTree as ET

MAX_FEED = 2 * 1024 * 1024
MAX_REDIRECTS = 4
PRIVATE_RANGES = tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"))


def http_url(value):
    if not isinstance(value, str) or not value or len(value) > 4096 or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Invalid HTTP(S) URL")
    parts = u.urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None or parts.password is not None:
        raise ValueError("Only HTTP(S) URLs without credentials are supported")
    if parts.port is not None and not 1 <= parts.port <= 65535:
        raise ValueError("Invalid URL port")
    return value


def permitted_ip(value, allow_private=False):
    ip = ipaddress.ip_address(value.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if ip.is_multicast or ip.is_unspecified or ip.is_reserved or ip.is_link_local or ip.is_loopback:
        return False
    return ip.is_global or (allow_private and any(ip in net for net in PRIVATE_RANGES))


def addresses(host, port, allow_private=False):
    """Validate all DNS answers and use the exact validated address for connect."""
    answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not answers or any(not permitted_ip(a[4][0], allow_private) for a in answers):
        raise ValueError("Feed hostname resolves to a blocked network")
    return answers


def fetch_feed(url, allow_private=False):
    """Fetch bounded RSS/Atom bytes only, with DNS-pinned sockets, no proxy or auth."""
    deadline = time.monotonic() + 30
    for _ in range(MAX_REDIRECTS + 1):
        if time.monotonic() > deadline:
            raise TimeoutError("Feed request deadline exceeded")
        p = u.urlsplit(http_url(url))
        host = p.hostname
        port = p.port or (443 if p.scheme == "https" else 80)
        if port not in (80, 443) and not allow_private:
            raise ValueError("Public feeds must use port 80 or 443")
        candidates = addresses(host, port, allow_private)
        conn = http.client.HTTPConnection(host, port, timeout=6)
        last = None
        for family, kind, proto, _, addr in candidates[:4]:
            sock = socket.socket(family, kind, proto)
            sock.settimeout(6)
            try:
                sock.connect(addr)
                if p.scheme == "https":
                    sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
                conn.sock = sock
                break
            except OSError as exc:
                last = exc
                sock.close()
        if conn.sock is None:
            raise OSError("Feed connection failed") from last
        try:
            path = u.urlunsplit(("", "", p.path or "/", p.query, ""))
            conn.request("GET", path, headers={"User-Agent": "matsob0123-radio-api/1.2.1", "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
            res = conn.getresponse()
            if res.status in (301, 302, 303, 307, 308):
                location = res.getheader("Location")
                if not location:
                    raise ValueError("Redirect without location")
                next_url = u.urljoin(url, location)
                if p.scheme == "https" and u.urlsplit(next_url).scheme != "https":
                    raise ValueError("HTTPS downgrade rejected")
                url = next_url
                continue
            if res.status != 200:
                raise OSError("Feed HTTP status " + str(res.status))
            if res.getheader("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("Compressed feeds not supported")
            body = bytearray()
            while len(body) <= MAX_FEED:
                if time.monotonic() > deadline:
                    raise TimeoutError("Feed request deadline exceeded")
                chunk = res.read1(min(65536, MAX_FEED + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            if len(body) > MAX_FEED:
                raise ValueError("Feed exceeds 2 MiB")
            return bytes(body), url
        finally:
            conn.close()
    raise ValueError("Too many feed redirects")


def feed_show_id(key):
    return "P" + str(zlib.crc32(key.encode()) & 0x7FFFFFFF or 1)

def parse_feed(body, feed, base_url):
    """Extract audio enclosure metadata, never open the enclosure URL."""
    if len(body) > MAX_FEED or b"\x00" in body or re.search(br"<!\s*(DOCTYPE|ENTITY)", body, flags=re.I):
        raise ValueError("Unsafe or oversized XML")
    root = ET.fromstring(body)
    tag = lambda node: node.tag.rsplit("}", 1)[-1]
    def child(node, name):
        return next((x for x in node if tag(x) == name), None)
    def txt(node, name):
        n = child(node, name)
        return "".join(n.itertext()).strip() if n is not None else ""
    if tag(root) == "rss":
        channel = child(root, "channel")
        if channel is None:
            raise ValueError("RSS channel missing")
        entries = [x for x in channel if tag(x) == "item"]
        image = child(channel, "image")
        logo = txt(image, "url") if image is not None else ""
    elif tag(root) == "feed":
        entries = [x for x in root if tag(x) == "entry"]
        logo = txt(root, "logo") or txt(root, "icon")
    else:
        raise ValueError("Expected RSS 2.0 or Atom feed")
    episodes = []
    used = set()
    for item in entries:
        enclosure = next((e for e in item if tag(e) == "enclosure" or (tag(e) == "link" and e.get("rel") == "enclosure")), None)
        if enclosure is None:
            continue
        media = enclosure.get("url") or enclosure.get("href") or ""
        mime = enclosure.get("type", "").lower()
        if mime and not mime.startswith("audio/") and mime != "application/octet-stream":
            continue
        try:
            media = http_url(u.urljoin(base_url, media)) if media else ""
        except ValueError:
            continue
        if not media:
            continue
        guid = txt(item, "guid") or txt(item, "id") or media
        key = feed_show_id(feed["id"]) + "X" + str(int(hashlib.sha256(guid.encode()).hexdigest()[:12], 16))
        if key in used:
            continue
        used.add(key)
        codec = "AAC" if "aac" in mime or "mp4" in mime or u.urlsplit(media).path.lower().endswith((".m4a", ".aac")) else "MP3"
        if "ogg" in mime:
            codec = "OGG"
        if "flac" in mime:
            codec = "FLAC"
        image = feed.get("logo", "") or logo
        try:
            image = http_url(u.urljoin(base_url, image)) if image else ""
        except ValueError:
            image = ""
        description = re.sub(r"<[^>]*>", "", txt(item, "description") or txt(item, "summary"))[:1000]
        episodes.append({"id": key, "name": (txt(item, "title") or "Episode")[:200], "url": media,
                         "group": feed["name"], "kind": "episode", "codec": codec,
                         "description": description, "logo": image, "feed_id": feed["id"]})
        if len(episodes) >= feed["limit"]:
            break
    return episodes


def parse_m3u(text):
    """Read an extended M3U playlist without opening any listed stream."""
    if len(text.encode("utf-8")) > MAX_FEED:
        raise ValueError("Playlist exceeds 2 MiB")
    if "#EXT-X-" in text.upper():
        raise ValueError("HLS media playlists are not station lists")
    rows = []
    pending = {}
    seen = set()
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            quoted = False
            cut = len(line)
            for i, character in enumerate(line):
                if character == '"':
                    quoted = not quoted
                elif character == "," and not quoted:
                    cut = i
                    break
            attrs, name = line[:cut], line[cut+1:]
            metadata = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
            pending = {"name": name.strip() or metadata.get("tvg-name", ""), "group": metadata.get("group-title", "Imported"),
                       "logo": metadata.get("tvg-logo", "")}
        elif line and not line.startswith("#"):
            try:
                stream = http_url(line)
                if stream not in seen:
                    logo = pending.get("logo", "")
                    try:
                        logo = http_url(logo) if logo else ""
                    except ValueError:
                        logo = ""
                    rows.append({"name": (pending.get("name") or u.urlsplit(stream).hostname or "Station")[:200],
                                 "url": stream, "group": pending.get("group", "Imported"), "logo": logo})
                    seen.add(stream)
            except ValueError:
                pass
            pending = {}
            if len(rows) >= 5000:
                break
    return rows
