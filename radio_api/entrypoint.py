"""Read Supervisor options when present, then start the standalone server."""
import json
import os
from pathlib import Path
from server import main

options = Path("/data/options.json")
if options.exists():
    cfg = json.loads(options.read_text())
    for key, env in {
        "admin_token": "ADMIN_TOKEN",
        "json_base_url": "JSON_BASE_URL",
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
if __name__ == "__main__":
    main()
