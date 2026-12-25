# Configuration and installation

1. Install the app.
2. Set admin_token to a strong random secret.
3. Set the desired port under Configuration > Network. The container port is 8080/tcp; the published port can be 18080, 8095, or another free port.
4. Start the app, open its Web UI and add a station.

Example configuration:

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

## Reverse proxy

The default published port is HTTP. For JSON radios use your LAN reverse proxy with TLS on port 443, forwarding HTTP to the configured Home Assistant host port. XML radios require port 80 and should not be redirected to HTTPS. Configure exact local DNS rewrites for the hostnames used by your radio; DNS does not translate ports. Preserve the Host and Authorization headers.

For example, with Home Assistant at 192.168.1.20 and port 18080, configure Nginx Proxy Manager to forward to http://192.168.1.20:18080, and set local AdGuard DNS rewrites to the **proxy** IP.

## Optional direct HTTPS

Set ssl_enabled and ssl_auto to true, and publish 8443/tcp (host port 443 if direct and available). The add-on generates and reuses a private self-signed RSA 4096 certificate in /data/tls for both Airable domains. No manual OpenSSL command is required. To use your own certificates in /ssl, set ssl_auto to false and choose certfile and keyfile. When upgrading a custom TLS deployment, set ssl_auto to false to retain your configured pair. If TLS terminates at the reverse proxy, leave ssl_enabled false and 8443/tcp unpublished. See SETUP.md for complete setup and DNS rewrites.

## Podcasts

Add a feed URL in the Podcasty panel and save the catalog. Click Odśwież kanały or allow the background refresh. The service retrieves RSS/Atom metadata only. Media URLs are played by receivers. Public feed URLs are allowed by default; local RFC1918/ULA feeds require allow_private_feeds to be explicitly enabled by an administrator. Link-local, loopback and other unsafe addresses remain blocked. Look at diagnostics for feed refresh state.

## Security

This app uses a custom AppArmor profile and does not need privileged mode or host networking. If it fails to start, check app logs, Supervisor logs and AppArmor audit messages.

The service should be available on a private LAN only. The radio-facing API does not authenticate clients. Administrative changes require the token. All catalog data persists in /data. The previous catalog can be downloaded from the UI; Home Assistant backups can include /data. Shared playback history can be switched off in configuration.

See the repository README for supported endpoints, device limitations, backup, import, and Docker setup.

## File locations in Home Assistant

Paths below are inside the add-on container, not the Home Assistant Core container.

| File | Purpose |
| --- | --- |
| `/data/options.json` | Supervisor options, including the private admin token |
| `/data/stations.json` | Station catalog |
| `/data/stations.backup.json` | Previous catalog |
| `/data/browser-cache.json` | Radio Browser metadata cache |
| `/data/browser-queries.json` | Cached searches |
| `/data/feed-cache.json` | Podcast episode cache |
| `/data/history.json` | Optional listening history |
| `/data/tls/cert.pem` | Automatically generated public certificate |
| `/data/tls/key.pem` | Automatically generated private key |
| `/ssl/` | Custom certificates (if ssl_auto is false) |

Files are created as needed. The add-on startup log lists these locations.
On HAOS the host data directory is below `/mnt/data/supervisor/`.
The exact add-on data path depends on the installation and repository ID.
Use an add-on backup or inspect the /data mount on the HAOS host.
Never share the private key or options.json.
