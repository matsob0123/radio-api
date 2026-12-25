# matsob0123/radio-api

![matsob0123 Radio API](radio_api/logo.png)

[![Verify](https://github.com/matsob0123/radio-api/actions/workflows/ci.yml/badge.svg)](https://github.com/matsob0123/radio-api/actions/workflows/ci.yml) [![CodeQL](https://github.com/matsob0123/radio-api/actions/workflows/codeql.yml/badge.svg)](https://github.com/matsob0123/radio-api/actions/workflows/codeql.yml)

A self-hosted Internet radio directory for Frontier Silicon, Frontier Smart and vTuner receivers. One Python service and one Home Assistant add-on provide all protocol families concurrently using a shared station catalog.

**Version:** 1.2.3
**License:** GPL-3.0-or-later  
**Deployment:** Linux, Docker Compose, Home Assistant OS / Supervised

[Installation guide](SETUP.md) | [Detailed Home Assistant guide (PL)](radio_api/DOCS.md) | [Polish guide](PL.md) | [Security](SECURITY.md) | [Changelog](CHANGELOG.md) | [Contributing](CONTRIBUTING.md) | [Support](SUPPORT.md)

This project is independent of Frontier Silicon, Airable, and all referenced upstream projects.

## Features

- vTuner XML: native receiver login, menu, favorites, station lookup, search and playback URLs, including Yamaha, Denon/Marantz, Onkyo and Grundig host profiles. Experimental on physical hardware.
- Airable Assets: separate hostname for default images and logo aliases on the same HTTPS listener.
- Legacy XML: login handshake, directory navigation, station lookup and numeric preset IDs.
- Modern JSON: Airable index, directory entries, metadata, stream redirects, and compatibility aliases for different endpoint variants.
- One persistent catalog of custom radio stations and individual podcast episodes, favorites and optional recent listening.
- RSS/Atom subscriptions, automatic background refresh, stable episode IDs and cached episodes during feed outages.
- Station folders, optional logos, codec, bitrate and language metadata.
- Radio Browser integration: popular stations in Poland and worldwide, station search in the web UI, 15-minute persistent search caching, official server-pool discovery, stale-cache fallback and stable cached station IDs.
- Responsive Polish web UI at `/gui/` with dark/light theme, metadata editing, filters, podcast subscriptions, token-protected management and diagnostics.
- Atomic catalog updates, automatic previous-version backup and ETag-based conflict detection.
- M3U import and export at `/playlist.m3u`.
- Import frontier-airable TOML and pyrable-style JSON configurations.
- Optional `AIRABLE_COMPATIBILITY=pyrable` bootstrap and numeric Airable station IDs for select FS2340/Philips firmware.
- Built-in HTTP and optional HTTPS, automatic persistent RSA 4096 self-signed certificates for local Airable receivers, or external reverse proxy.
- Home Assistant app (add-on), persistent data, independently configurable HTTP and optional HTTPS host ports, custom AppArmor profile and Polish option labels.
- No database or external Python packages needed. Python 3.12+. OpenSSL is bundled in Docker and Home Assistant for automatic TLS.

## All-in-one Home Assistant

All adapters are active concurrently, no separate add-ons or protocol selection. See the [complete HAOS guide](radio_api/DOCS.md) for all exact DNS names, AdGuard Home, vTuner, Airable Assets, optional reverse proxy, automatic certificates, data paths and testing. Run `python scripts/dns_records.py 192.168.1.20 --profile all --format adguard` to print DNS record suggestions. Use only observed receiver domains; the app does not run its own DNS resolver.

## Architecture

```text
Frontier XML / vTuner (HTTP 80)     Airable JSON / Assets (HTTPS 443)
              |                                  |
              +---------- LAN DNS rewrite -------+
                                 |
                         Reverse proxy / TLS
                                 |
                   HA host port / Docker host port
                                 |
                     matsob0123 Radio API (8080)
                     /        |           \
               XML / vTuner  JSON / Assets  Web UI
                     \        |           /
                       Shared JSON catalog
                               |
                         Radio Browser API
                       (directory data only)
```

The application supplies directory metadata. Audio is played directly by the radio from the configured stream URL. It does not record, relay, or transcode audio.

## Quick start: Docker Compose

Requirements: Docker with Compose v2, Python 3 for the optional setup helper.

```sh
chmod +x setup.sh
./setup.sh docker
```

The setup helper creates `.env` with a random admin token only if that file does not exist. Otherwise it preserves your settings. To install manually:

```sh
cp .env.example .env
# Set ADMIN_TOKEN to a long random secret before starting.
mkdir -p ssl
docker compose up -d --build
docker compose logs -f radio-api
```

Open `http://YOUR_SERVER:8080/gui/`. Enter your `ADMIN_TOKEN`, click Połącz, add your own stream, and select Zapisz zmiany. On Windows PowerShell, run `.\setup.ps1 docker` from the extracted repository.

The catalog starts empty intentionally. Import `examples/stations.json` only after replacing the example LAN stream addresses.

### Docker configuration

| Variable | Default | Description |
|---|---|---|
| BIND_ADDRESS | 0.0.0.0 | Published interface; use a LAN IP or 127.0.0.1 as appropriate |
| HTTP_PORT | 8080 | Host port mapped to internal 8080 |
| HTTPS_PORT | 8443 | Host port mapped to internal 8443 (TLS overlay only) |
| ADMIN_TOKEN | empty | Editing disabled when empty |
| JSON_BASE_URL | https://airable.wifiradiofrontier.com | Radio-facing URL; normally preserve the original hostname |
| XML_BASE_URL | empty | Derive the standard vendor hostname from the HTTP Host header, or set an explicit radio-facing URL |
| RADIO_BROWSER_ENABLED | true | Allow directory metadata queries to Radio Browser |
| HISTORY_ENABLED | true | Store up to 50 recent selections in a shared local history |
| ALLOW_PRIVATE_FEEDS | false | Allow explicitly configured private RFC1918/ULA podcast feeds |
| FEED_REFRESH_SECONDS | 1800 | Background RSS refresh interval (300-86400 seconds) |
| AUTO_TLS | false | Enable automatic TLS in standalone mode; always enabled by the Docker TLS overlay when no custom pair is set |
| TLS_GID | 0 | Supplementary container group permitted to read the private key in the TLS overlay |
| TLS_CERT | empty | Certificate inside the container, for example /ssl/cert.pem |
| TLS_KEY | empty | Private key inside the container, for example /ssl/key.pem |

Change the host port by setting `HTTP_PORT=18080` in `.env` and running `docker compose up -d`. The app still listens internally on 8080.

### Direct HTTP and HTTPS (automatic TLS)

For direct installation without a reverse proxy, choose the standard radio-facing ports if free. The first run of the TLS overlay automatically generates and securely stores a private self-signed RSA 4096 certificate for 3650 days, with CN airable.wifiradiofrontier.com and SANs for both airable.wifiradiofrontier.com and assets.wifiradiofrontier.com. It is reused on every subsequent startup.

```sh
./setup.sh tls
```

Set `HTTP_PORT=80` and `HTTPS_PORT=443` in .env when the radio connects directly; otherwise the defaults are 8080 and 8443. Leave TLS_CERT and TLS_KEY empty to use automatic generation. If you provide a custom pair, set both paths under /ssl and ensure the TLS_GID group can read the key and traverse the directory. All generated files persist in the data volume under /data/tls.

Windows: `.\setup.ps1 tls`. Alternatively run `docker compose -f compose.yml -f compose.tls.yml up -d --build`.

The self-signed certificate is intended for compatible local receivers; not every firmware accepts it. It is not publicly trusted. For detailed setup, proxy configuration and certificate rotation, see [SETUP.md](SETUP.md).

## Home Assistant OS / Supervised

The `radio_api/` folder is a complete Home Assistant app. It has its own `config.yaml`, `Dockerfile`, documentation and `apparmor.txt`, using the same server as Docker Compose.

### Option A: Install after publishing the repository

1. Publish this repository under `https://github.com/matsob0123/radio-api`.
2. In Home Assistant, go to Settings > Apps (or Add-ons) > App store.
3. Open the menu and choose Repositories.
4. Add `https://github.com/matsob0123/radio-api`.
5. Install matsob0123 Radio API and configure its options.
6. Start the app.

The ZIP itself does not create or publish a GitHub repository.

### Option B: Local app installation without publishing

1. Extract the ZIP.
2. With Samba share or the Advanced SSH & Web Terminal app, copy the **radio_api** directory into the local apps/add-ons directory, so that `/addons/radio_api/config.yaml` exists.
3. Refresh the app store. In the Local apps/add-ons section, select matsob0123 Radio API and install it.
4. Configure and start it.

The app is locally built for amd64 and aarch64. Home Assistant Container or Core without Supervisor cannot install apps, so use the Docker Compose deployment instead.

### Options

```yaml
admin_token: "replace-with-a-long-random-secret"
json_base_url: "https://airable.wifiradiofrontier.com"
xml_base_url: ""
radio_browser_enabled: true
history_enabled: true
allow_private_feeds: false
feed_refresh_seconds: 1800
ssl_enabled: false
ssl_auto: true
certfile: fullchain.pem
keyfile: privkey.pem
```

In Configuration > Network, change the host port mapped from **8080/tcp** to any free port, for example **18080**. Save and restart. The UI is then at `http://HOME_ASSISTANT_IP:18080/gui/`.

If using direct HTTPS, set ssl_enabled and ssl_auto to true and publish 8443/tcp. The application generates the certificate in /data/tls automatically. Use host port 443 if the receiver connects directly and it is available. To retain your own certificate, set ssl_auto to false and select filenames from /ssl. When upgrading an earlier custom-certificate deployment, set ssl_auto to false before starting.

For your reverse proxy:

| Setting | Value |
|---|---|
| Forward scheme | http |
| Forward hostname / IP | Home Assistant LAN IP |
| Forward port | 18080 (or the chosen host port) |
| Public-facing HTTP | 80, for legacy XML radios |
| Public-facing HTTPS | 443, for Airable JSON radios |
| Preserve Host header | Yes |

Here "public-facing" means facing the radio on the private network, not the public internet.

Home Assistant Ingress is deliberately not enabled because the physical radios need unauthenticated access to the protocol routes outside Home Assistant's UI. Admin writes still require the configured token.

## DNS rewrite (AdGuard Home, Pi-hole or router)

Use **exact local DNS rewrites**, targeting the LAN IP of your reverse proxy, or your direct Docker server on the standard ports. For example, if the proxy is on 192.168.1.20:

| Domain | Address |
|---|---|
| hama.wifiradiofrontier.com | 192.168.1.20 |
| hama2.wifiradiofrontier.com | 192.168.1.20 |
| airable.wifiradiofrontier.com | 192.168.1.20 |
| assets.wifiradiofrontier.com | 192.168.1.20 |

For vTuner and additional Frontier domains see the full [HAOS domain table](radio_api/DOCS.md#2-domeny-dns-dokładna-lista). Add the particular vendor hostname used by your radio if different. Check the DNS query log on AdGuard to identify it. Do not blanket-override firmware, NTP, Spotify, or all Frontier domains.

Set the radio's DNS server to your LAN resolver. Restart the radio, open Internet Radio, and check the API logs. No DNS server is bundled because existing resolvers can do this and there should not be two services fighting over port 53.

**Important:** DNS cannot specify a port. A radio requesting port 80 or 443 will not connect directly to 18080. Your proxy must accept the original host and port, then forward internally to your chosen host port.

## Reverse proxy

See `examples/nginx.conf` for HTTP and HTTPS virtual hosts. An optional HA REST sensor definition is available at `examples/home-assistant-sensor.yaml`. Replace the example backend address and allowed LAN CIDR; test the config before deploying. Install a suitable certificate and key on the proxy. The automatic application certificate does not configure a separate proxy by itself; see SETUP.md.

With Nginx Proxy Manager:
- Create host entries for the exact vendor names with scheme HTTP and forwarding to your HA/Docker address and custom port.
- Use a custom certificate for Airable TLS if supported by your radio, using `examples/generate-cert.sh`.
- Do not force HTTPS for old XML radios. Do not enable a login/access-list challenge on radio protocol endpoints.
- Restrict availability to your radio LAN/VLAN with your firewall. No public DNS record or router port forwarding is required.

Preserve Host, Authorization, and query parameters. If a third-party proxy sends all requests to an alternate hostname, set the respective base URL explicitly. The generated radio-facing URLs must lead back to a listener the radio can reach.

## Standalone (without Docker)

Python 3.12 or newer:

```sh
./setup.sh local
```

Or:

```sh
ADMIN_TOKEN="your-secret" python3 radio_api/server.py --port 8080 --data data
```

The server will use `data/stations.json` and `data/browser-cache.json`. To stop it, use Ctrl+C. TLS can be enabled using `--auto-tls --tls-port 8443` (requires host OpenSSL) or supply your own pair with `--tls-cert` and `--tls-key`.

## Import and backup

Recommended migration: export your previous configuration, make a copy, then use the appropriate importer.

```sh
# frontier-airable stations.toml
python3 radio_api/server.py --data data --import-toml stations.toml

# pyrable dictionary exported as JSON, not an executable config.py
python3 radio_api/server.py --data data --import-pyrable pyrable.json

# Extended M3U list (not an HLS segment playlist)
python3 radio_api/server.py --data data --import-m3u radio.m3u
```

Imports replace the local catalog. Back up stations.json first. The importer for pyrable intentionally does not run arbitrary Python code. A TOML migration assigns new stable IDs, so old radio presets might need recreation.

Use the UI's JSON export and import for migration into Docker or Home Assistant. The panel can also append M3U station entries and skip duplicate URLs. The automatic previous catalog is written as stations.backup.json; a write with an outdated ETag is rejected with HTTP 412. Example structure:

```json
{
  "title": "matsob0123 Radio",
  "stations": [
    {
      "id": "home-radio",
      "name": "Home radio",
      "url": "http://192.168.1.100:8000/radio.mp3",
      "group": "Local",
      "codec": "MP3",
      "bitrate": 128
    }
  ]
}
```

IDs must be unique, 1 to 28 characters, with letters, digits, hyphens or underscores. Do not change assigned IDs if you want to keep presets. IDs are generated on save if omitted. The `kind` field defaults to radio; set it to episode for a direct podcast media URL. A station can contain favorite: true. Numeric XML IDs in v1.1 use a 31-bit CRC alias; the old SHA-derived preset IDs remain accepted. In the unlikely case of colliding aliases, lookup is rejected rather than playing an unintended station.

For Docker, the catalog is in the named volume radio-data. Use standard Docker volume backups as well as JSON export. In Home Assistant, the files are stored under the app's persistent `/data` directory and included in app backups.

## Podcast RSS / Atom

Open the Podcasty panel, enter a podcast name and RSS/Atom URL, choose a limit (1-100), add it and save the catalog. Press Odśwież kanały to refresh now. The background worker also refreshes on startup and at the configured interval. Supported feeds use RSS enclosure or Atom enclosure links. Only metadata is retrieved by the server; the receiver opens the actual audio URL.

A failed request keeps the last successful episode list. The panel diagnostics indicate whether refresh succeeded. Episodes have stable IDs derived from feed and episode identifiers. Feed metadata is limited to 2 MiB per request; DTD/entity declarations, non-audio enclosures, unsafe network targets and HTTPS-to-HTTP redirects are rejected.

Public network access is the default. To use your own NAS or local RSS service, explicitly enable ALLOW_PRIVATE_FEEDS. Loopback, link-local, multicast, unspecified and reserved addresses remain blocked. Domain resolution is checked and the actual socket connects to a validated IP. Configured feeds are trusted administrative input, so still restrict the service and its outbound network as needed. No private-feed credentials are supported.

## Endpoints

| Route | Purpose |
|---|---|
| GET /health | Readiness status |
| GET /gui/ | Station administration |
| GET /api/catalog | Read catalog, admin Bearer token |
| PUT /api/catalog | Replace catalog, admin Bearer token |
| GET /api/search?name=...&country=PL&tag=jazz | Radio Browser search, admin Bearer token |
| GET /api/diagnostics | Runtime diagnostics, admin Bearer token |
| GET /api/backup | Previous catalog, admin Bearer token |
| POST /api/import/m3u | Preview parsed M3U entries, admin Bearer token |
| POST /api/feeds/refresh | Request background refresh, admin Bearer token |
| GET /playlist.m3u | M3U list |
| GET / (Airable Host) | Airable bootstrap JSON |
| GET / (vTuner Host) | vTuner bootstrap XML |
| GET /vtuner/dir/{key} | vTuner paginated directory |
| GET /vtuner/search?search=... | vTuner local and Radio Browser search |
| GET /setupapp/{vendor}/asp/BrowseXML/statxml.asp?id={id} (vTuner Host) | vTuner station lookup |
| GET /vtuner/play?id={id} | Optional 302 to configured stream |
| GET /logos/default.png (Airable Assets Host) | Local default PNG |
| GET /index | Modern directory |
| GET /frontiersmart | Modern directory |
| GET /frontiersmart/directory/stations | All local stations |
| GET /frontiersmart/radio/{id} | Station details |
| GET /frontiersmart/radio/{id}/play | Audio stream redirect JSON |
| GET /frontiersmart/x_streams | Compatibility alias |
| GET /api/dir | Compatibility alias |
| GET /setupapp/{vendor}/asp/BrowseXML/loginXML.asp?token=0 | Legacy XML handshake |
| GET /setupapp/{vendor}/asp/BrowseXML/loginXML.asp?gofile=&mac=... | Legacy menu |
| GET /setupapp/{vendor}/asp/BrowseXML/Search.asp?sSearchtype=3&Search={id} | Legacy station lookup |

## Security

- Keep radio endpoints within the private LAN. Radio firmware does not support modern authentication for all requests.
- A strong admin token is mandatory to modify the catalog through the API. Do not send it over an untrusted network.
- Station metadata and stream URLs are visible to radio clients. Never include secret credentials in station URLs.
- Docker uses a read-only root filesystem, a dedicated writable data volume, dropped capabilities, and no-new-privileges.
- Home Assistant uses a custom `apparmor.txt` profile, no full access, no host network and no privileged capabilities.
- The administration UI uses an origin-restricted content security policy, and server concurrency and socket timeouts are bounded.
- The AppArmor profile permits Python, required system libraries, DNS/network connections, and data writes in /data and /tmp. It should be tested on your specific HAOS installation. Check Supervisor and host audit logs for denials.
- No upstream Airable traffic forwarding or recording is performed.
- Radio Browser uses an external metadata service. Disable it if you want an entirely local directory. Podcast subscriptions independently contact their configured feed servers.
- The optional shared history is local and can be disabled. Existing history.json remains on disk when disabled; remove it from the backed-up data directory while the service is stopped if you want to erase past history.

### Optional AppArmor for Docker on Linux

On an AppArmor-enabled Docker host with apparmor_parser installed, review and load the supplied profile before running the override:

```sh
sudo apparmor_parser -r radio_api/apparmor.txt
docker compose -f compose.yml -f compose.apparmor.yml up -d
```

For direct TLS combine both overlays. The HA Supervisor loads its own profile automatically; do not manually load it on HAOS. Policy validation in a real host environment is still required.

## Compatibility and limitations

This is an independently implemented unified service, not a byte-for-byte merge of the upstream repositories. It uses documented protocol structures and a common data model.

Targeted protocol families include older Hama/UNDOK-style XML, newer Majority/Philips-style Airable JSON and basic vTuner XML for receivers. Actual hardware compatibility depends on firmware. The original projects have tested specific models; this integration has not been tested on those receivers.

This version does not implement every upstream feature: Nextcloud share browsing, per-radio catalogs and history, upstream caching proxy, media transcode/HTTPS-to-HTTP audio relay, radio remote control via FSAPI or all vendor-specific routes are not implemented. Both direct episode URLs and RSS/Atom subscriptions are supported. HTTP-only radios need HTTP-compatible media and logo URLs, and newer radios may not support HLS/M3U. Native radio presets remain device-specific.

## Development

```sh
python3 -m unittest discover -s tests -v
docker compose config
docker build -t matsob0123/radio-api:local radio_api
```

The tests use local HTTP and HTTPS servers, a temporary self-signed certificate, mocked Radio Browser and podcast metadata, and test optimistic writes, RSS parsing, stale caches and network policy. CI builds the container and checks health. A second workflow publishes multiarch amd64/arm64 images to GHCR only when a version tag is pushed to the published repository. Docker builds, HAOS/AppArmor and physical radios still require actual host validation.

## Repository maintenance

See [maintainer guide](docs/MAINTAINER_GUIDE.md) for private vulnerability reporting, release automation, GitHub settings and community files. The repository includes issue forms, CODEOWNERS, Dependabot, CodeQL, CI and a version consistency check.

## Credits and licensing

The following projects provided the protocol references and design ideas:

- [YCast](https://github.com/milaq/YCast): vTuner XML protocol shapes and vendor DNS names (GPL-3.0).
- [Radio Browser API documentation](https://api.radio-browser.info/howto): server-pool discovery and directory queries.
- [KIMB-technologies/Radio-API](https://github.com/KIMB-technologies/Radio-API): shared XML/JSON API, Radio Browser, custom station management and deployment concepts (GPL-3.0).
- [seife/frontier-airable](https://github.com/seife/frontier-airable): minimal Airable implementation, TOML folders and legacy protocol compatibility (GPL-3.0-or-later, Stefan Seyfried).
- [rhaamo/pyrable](https://github.com/rhaamo/pyrable): modern endpoint structure and configuration concepts. No license file was visible in the reviewed repository; its source is not redistributed.
- [kimbtech/WiFi-RadioAPI](https://github.com/kimbtech/WiFi-RadioAPI): observed Hama XML and Majority JSON protocol documentation. No license file was visible in the reviewed repository; its documentation is referenced, not republished.

New implementation and packaging: matsob0123/radio-api, GPL-3.0-or-later. See [LICENSE](LICENSE). All upstream names and trademarks belong to their respective owners.
