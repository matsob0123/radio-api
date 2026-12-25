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
certfile: fullchain.pem
keyfile: privkey.pem
```

## Reverse proxy

The default published port is HTTP. For JSON radios use your LAN reverse proxy with TLS on port 443, forwarding HTTP to the configured Home Assistant host port. XML radios require port 80 and should not be redirected to HTTPS. Configure exact local DNS rewrites for the hostnames used by your radio; DNS does not translate ports. Preserve the Host and Authorization headers.

For example, with Home Assistant at 192.168.1.20 and port 18080, configure Nginx Proxy Manager to forward to http://192.168.1.20:18080, and set local AdGuard DNS rewrites to the **proxy** IP.

## Optional direct HTTPS

Place a suitable certificate and key in the Home Assistant SSL directory. Enable ssl_enabled, configure simple filenames, and publish the optional 8443/tcp host port (for example 443 on a dedicated IP or 18443 behind a suitable TCP proxy). If TLS is terminated by your reverse proxy, leave ssl_enabled false and 8443/tcp unpublished.

## Podcasts

Add a feed URL in the Podcasty panel and save the catalog. Click Odśwież kanały or allow the background refresh. The service retrieves RSS/Atom metadata only. Media URLs are played by receivers. Public feed URLs are allowed by default; local RFC1918/ULA feeds require allow_private_feeds to be explicitly enabled by an administrator. Link-local, loopback and other unsafe addresses remain blocked. Look at diagnostics for feed refresh state.

## Security

This app uses a custom AppArmor profile and does not need privileged mode or host networking. If it fails to start, check app logs, Supervisor logs and AppArmor audit messages.

The service should be available on a private LAN only. The radio-facing API does not authenticate clients. Administrative changes require the token. All catalog data persists in /data. The previous catalog can be downloaded from the UI; Home Assistant backups can include /data. Shared playback history can be switched off in configuration.

See the repository README for supported endpoints, device limitations, backup, import, and Docker setup.
