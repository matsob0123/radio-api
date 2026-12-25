"""Radio-facing DNS profiles and a separate vTuner XML compatibility adapter."""
import re
import urllib.parse as u
import xml.etree.ElementTree as ET

AIRABLE_HOSTS = ("airable.wifiradiofrontier.com", "assets.wifiradiofrontier.com")
FRONTIER_HOSTS = ("hama.wifiradiofrontier.com", "hama2.wifiradiofrontier.com",
                  "pri.wifiradiofrontier.com", "sec.wifiradiofrontier.com",
                  "shim-pri.wifiradiofrontier.com", "shim-sec.wifiradiofrontier.com")
VTUNER_HOSTS = ("radioyamaha.vtuner.com", "radioyamaha2.vtuner.com",
                "onkyo.vtuner.com", "onkyo2.vtuner.com",
                "denon.vtuner.com", "denon2.vtuner.com",
                "grundig.vtuner.com", "grundig2.vtuner.com",
                "grundig.radiosetup.com", "grundig2.radiosetup.com",
                "www.radiodenon.com", "radiodenon.com")


def host_name(header):
    return header.split(":", 1)[0].lower().rstrip(".")


def is_vtuner(host):
    return host in VTUNER_HOSTS or bool(re.fullmatch(r"[a-z0-9-]+\.vtuner\.com", host))


def profiles():
    return {"airable_json_https": list(AIRABLE_HOSTS),
            "frontier_xml_http": list(FRONTIER_HOSTS),
            "vtuner_xml_http": list(VTUNER_HOSTS),
            "do_not_rewrite": ["time.wifiradiofrontier.com", "update.wifiradiofrontier.com"]}


def vtuner_base(handler):
    host = host_name(handler.headers.get("Host", ""))
    return "http://" + host if is_vtuner(host) else handler.xmlbase


def reply(handler, items, q):
    # Receivers expect the unpaginated total, including when requesting a slice.
    lower = {k.lower(): v[0] for k, v in q.items()}
    start = max(0, int(lower.get("startitems", lower.get("start", "1"))) - 1)
    end = max(start, int(lower.get("enditems", start + int(lower.get("howmany", len(items))))))
    root = ET.Element("ListOfItems")
    ET.SubElement(root, "ItemCount").text = str(len(items))
    for values in items[start:end]:
        item = ET.SubElement(root, "Item")
        for key, value in values.items():
            ET.SubElement(item, key).text = str(value)
    return handler.send(ET.tostring(root, encoding="utf-8", xml_declaration=True),
                        mime="text/xml; charset=UTF-8")


def vtuner_route(handler, path, q):
    """Native receiver login/navigation/station selection, not an upstream proxy."""
    base = vtuner_base(handler)
    low = path.lower()
    query = {k.lower(): v[0] for k, v in q.items()}
    def link(key):
        return base + "/vtuner/dir/" + u.quote(key, safe="") + "?empty="
    def station(s):
        item = handler.xml_station(s)
        item["StationId"] = s["id"]
        item["Logo"] = base + "/vtuner/icon?id=" + u.quote(s["id"], safe="")
        item["Bookmark"] = ""
        return item
    def listing(key):
        dirs = [(k, title) for k, title in handler.directories(key) if k != "podcasts"]
        rows = [dict(ItemType="Dir", Title=title, UrlDir=link(k), UrlDirBackUp=link(k), DirCount=-1)
                for k, title in dirs]
        rows.extend(station(s) for s in handler.directory_stations(key) if s["kind"] == "radio")
        if key == "root":
            search = base + "/vtuner/search?empty="
            rows.append(dict(ItemType="Search", SearchURL=search, SearchURLBackUp=search,
                             SearchCaption="Search stations", SearchTextbox="", SearchButtonGo="Search",
                             SearchButtonCancel="Cancel"))
        return reply(handler, rows, q)
    if low.startswith("/setupapp/") and query.get("token") == "0":
        return handler.send("<EncryptedToken>0000000000000000</EncryptedToken>", mime="text/xml; charset=UTF-8")
    if low.endswith("/statxml.asp") or low == "/vtuner/station" or (
            low.endswith("/search.asp") and query.get("ssearchtype") == "3"):
        s = handler.catalog.get(query.get("id", query.get("search", "")))
        if s and s["kind"] == "radio":
            if handler.command != "HEAD":
                handler.catalog.played(s["id"])
            return reply(handler, [station(s)], q)
        return reply(handler, [], q)
    if low == "/vtuner/search" or ("search" in query and low.startswith("/setupapp/")):
        name = query.get("search", "").strip()[:100]
        if not name:
            return reply(handler, [], q)
        rows = {s["id"]: s for s in handler.catalog.items()
                if s["kind"] == "radio" and name.casefold() in s["name"].casefold()}
        if len(name) >= 3 and handler.server.browser_enabled:
            try:
                rows.update({s["id"]: s for s in handler.catalog.search(name=name)})
            except (OSError, ValueError):
                # Local catalog search remains available during directory outages.
                pass
        return reply(handler, [station(s) for s in rows.values()], q)
    if low == "/vtuner/icon":
        if not handler.catalog.get(query.get("id", "")):
            return handler.error(404, "Station not found")
        return handler.default_logo()
    if low == "/vtuner/play":
        s = handler.catalog.get(query.get("id", ""))
        if not s or s["kind"] != "radio":
            return handler.error(404, "Station not found")
        if handler.command != "HEAD":
            handler.catalog.played(s["id"])
        # Preserve configured media scheme. Do not fetch or blindly downgrade URLs.
        return handler.send(b"", status=302, headers={"Location": s["url"]})
    if low.endswith("/favxml.asp"):
        return listing("favorites")
    if low.endswith("/navxml.asp"):
        return listing("browser" if handler.server.browser_enabled else "stations")
    if low.endswith("/loginxml.asp") or low in ("/", "/vtuner"):
        return listing("root")
    if low.startswith("/vtuner/dir/"):
        return listing(path.rsplit("/", 1)[-1])
    return handler.error(404, "Unsupported vTuner request")
