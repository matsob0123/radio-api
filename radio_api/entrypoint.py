"""Read Supervisor options when present, then start the standalone server."""
import json
import os
from pathlib import Path
from server import main

options = Path("/data/options.json")
if options.exists():
    cfg = json.loads(options.read_text())
    for key, env in {
        "log_level": "LOG_LEVEL",
        "admin_token": "ADMIN_TOKEN",
        "json_base_url": "JSON_BASE_URL",
        "airable_compatibility": "AIRABLE_COMPATIBILITY",
        "xml_base_url": "XML_BASE_URL",
        "radio_browser_enabled": "RADIO_BROWSER_ENABLED",
        "history_enabled": "HISTORY_ENABLED",
        "allow_private_feeds": "ALLOW_PRIVATE_FEEDS",
        "feed_refresh_seconds": "FEED_REFRESH_SECONDS",
    }.items():
        if key in cfg:
            value = cfg[key]
            os.environ[env] = str(value).lower() if isinstance(value, bool) else str(value)
    os.environ["PORT"] = "8080"
    os.environ["DATA_DIR"] = "/data"
    if cfg.get("ssl_enabled"):
        os.environ["TLS_PORT"] = "8443"
        if cfg.get("ssl_auto", True):
            os.environ["AUTO_TLS"] = "true"
            os.environ.pop("TLS_CERT", None)
            os.environ.pop("TLS_KEY", None)
        else:
            os.environ["AUTO_TLS"] = "false"
            for key, env in (("certfile", "TLS_CERT"), ("keyfile", "TLS_KEY")):
                name = cfg.get(key, "")
                if not name or Path(name).name != name or name in (".", ".."):
                    raise ValueError("Certificate filenames must be simple names under /ssl")
                os.environ[env] = str(Path("/ssl") / name)
    else:
        os.environ["AUTO_TLS"] = "false"
        os.environ.pop("TLS_CERT", None)
        os.environ.pop("TLS_KEY", None)
    # Home Assistant startup information only. Never log file contents or tokens.
    print("[matsob0123] Persistent add-on files (created as needed):", flush=True)
    for name in ("options.json", "stations.json", "stations.backup.json", "browser-cache.json",
                 "browser-queries.json", "feed-cache.json", "history.json"):
        print(f"[matsob0123] /data/{name}", flush=True)
    if cfg.get("ssl_enabled"):
        if cfg.get("ssl_auto", True):
            print("[matsob0123] TLS certificate: /data/tls/cert.pem", flush=True)
            print("[matsob0123] TLS private key: /data/tls/key.pem", flush=True)
        else:
            print(f"[matsob0123] TLS certificate: {os.environ['TLS_CERT']}", flush=True)
            print(f"[matsob0123] TLS private key: {os.environ['TLS_KEY']}", flush=True)
    else:
        print("[matsob0123] Direct TLS disabled (reverse proxy may handle HTTPS).", flush=True)
    print("[matsob0123] HTTP: 8080/tcp; HTTPS: 8443/tcp (when enabled).", flush=True)
    print("[matsob0123] Host ports: Home Assistant > Add-on > Configuration > Network.", flush=True)
if __name__ == "__main__":
    main()
