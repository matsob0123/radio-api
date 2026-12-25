# Installation and DNS setup

This guide is written for matsob0123/radio-api. The radio must resolve the original service hostname to your own LAN server or reverse proxy. Running the application alone will not change where a receiver sends its requests.

All protocol adapters (Airable JSON, Frontier XML, vTuner XML and Airable Assets) are enabled together. For the expanded domain table, one-add-on configuration, AdGuard, NPM, storage paths and tests, see [Home Assistant DOCS](radio_api/DOCS.md).

## 1. Choose a deployment mode

| Setup | Radio-facing HTTP | Radio-facing HTTPS | App ports |
| --- | --- | --- | --- |
| Docker with reverse proxy | Proxy port 80 | Proxy port 443 | 8080, or custom HTTP host port |
| Docker direct | Host port 80 | Host port 443 | 8080 and 8443 inside the container |
| Home Assistant with reverse proxy | Proxy port 80 | Proxy port 443 | Any free published HTTP port |
| Home Assistant direct | Host port 80 | Host port 443 | 8080 and optional 8443 inside the app |
| Python standalone | Listener or proxy at 80 | Listener or proxy at 443 | Chosen CLI ports |

Older XML radios usually need plain HTTP. Modern Airable JSON radios often contact the vendor host on HTTPS port 443. DNS records cannot specify alternate ports, so use the standard radio-facing ports or arrange forwarding.

## 2. Docker direct, with fully automatic certificate

Requirements: Docker Engine and Compose v2. Python 3 is required for the Linux setup helper that generates a random admin token. On Windows, PowerShell uses the system random number generator.

Linux:

```sh
chmod +x setup.sh
./setup.sh tls
```

Windows PowerShell:

```powershell
.\setup.ps1 tls
```

First startup creates .env if it is missing, and inside the data volume generates tls/cert.pem and tls/key.pem automatically. The certificate uses RSA 4096, SHA-256, 3650 days validity, CN airable.wifiradiofrontier.com and SANs for both Airable hostnames. No manual OpenSSL setup on the Docker host is required. The same key and certificate are reused after restarts.

If the radio connects directly, edit .env to use the standard ports (only if free):

```dotenv
HTTP_PORT=80
HTTPS_PORT=443
TLS_CERT=
TLS_KEY=
```

Then run the same setup command again. Leaving TLS_CERT and TLS_KEY empty tells the TLS overlay to generate the certificate. If those variables are explicitly set, both files must exist; the application will not overwrite a custom certificate.

Default host ports without those changes are 8080 and 8443. Open http://SERVER_IP:8080/gui/ or http://SERVER_IP/gui/ when using port 80, enter ADMIN_TOKEN from .env and create the station catalog.

### Certificate rotation and backups

The automatic self-signed pair is private, not a publicly trusted certificate. It is not auto-renewed and is never silently replaced. To regenerate it, stop the application, securely back up both files, remove both originals and start it again. An incomplete pair fails closed rather than accidentally overwriting a retained key. Back up the entire Docker named data volume or Home Assistant add-on data. Keep private keys out of Git and public archives.

Some receiver firmware accepts a local self-signed certificate, as reported by the frontier-airable project. Other firmware may verify trust or hostname. There is no guarantee for every device.

## 3. Home Assistant with reverse proxy (recommended for existing proxy installations)

1. Add https://github.com/matsob0123/radio-api to the Home Assistant app/add-on store after the repo is published. Alternatively place the radio_api folder in /addons/radio_api for a local app.
2. Install matsob0123 Radio API and configure a long random admin token.
3. Set ssl_enabled to false because the proxy handles HTTPS.
4. In Network, map 8080/tcp to a free port, for example 18080. Leave 8443/tcp unpublished.
5. Start the app. Check http://HOME_ASSISTANT_IP:18080/health and open /gui/.
6. In Nginx Proxy Manager or another local reverse proxy, configure host entries:

| Hostname | Incoming protocol | Backend |
| --- | --- | --- |
| airable.wifiradiofrontier.com | HTTPS 443 | http://HOME_ASSISTANT_IP:18080 |
| assets.wifiradiofrontier.com | HTTPS 443 | http://HOME_ASSISTANT_IP:18080 |
| hama.wifiradiofrontier.com (if used) | HTTP 80 | http://HOME_ASSISTANT_IP:18080 |
| hama2.wifiradiofrontier.com (if used) | HTTP 80 | http://HOME_ASSISTANT_IP:18080 |
| radioyamaha.vtuner.com, radioyamaha2.vtuner.com (Yamaha) | HTTP 80 | http://HOME_ASSISTANT_IP:18080 |
| denon.vtuner.com, denon2.vtuner.com (Denon/Marantz) | HTTP 80 | http://HOME_ASSISTANT_IP:18080 |
| onkyo.vtuner.com, onkyo2.vtuner.com (Onkyo) | HTTP 80 | http://HOME_ASSISTANT_IP:18080 |
| grundig.vtuner.com, grundig2.vtuner.com, grundig.radiosetup.com, grundig2.radiosetup.com | HTTP 80 | http://HOME_ASSISTANT_IP:18080 |

The proxy must have a matching certificate for the two HTTPS domains. If you need a self-signed key pair for the proxy, run examples/generate-cert.sh on a trusted machine that has OpenSSL, then import cert.pem and key.pem into the proxy's custom certificate UI. The app cannot safely install a private key inside an unrelated reverse proxy automatically.

If you prefer the app's own automatic TLS certificate, enable direct HTTPS temporarily or permanently and import the pair from its private data volume into your proxy. Do not publish the private key or expose it via a web endpoint. With Docker, you can copy the generated pair securely from the running container using docker compose cp; the files are under /data/tls/. Do not use shared/public folders for the key.

Preserve Host and Authorization headers. Do not force HTTPS for old XML radios or add an interactive sign-in challenge to the radio endpoints. Restrict access to your LAN.

## 4. Home Assistant direct automatic HTTPS

In the add-on configuration:

```yaml
admin_token: "replace-with-a-long-random-secret"
json_base_url: "https://airable.wifiradiofrontier.com"
xml_base_url: ""
radio_browser_enabled: true
history_enabled: true
allow_private_feeds: false
feed_refresh_seconds: 1800
ssl_enabled: true
ssl_auto: true
certfile: fullchain.pem
keyfile: privkey.pem
```

The two filename settings are ignored when ssl_auto is true. In Network map 8443/tcp to 443 if that port is free and the receiver connects directly. Map 8080/tcp to 80 only for legacy devices if free. Other host ports are permitted when you use a proxy. Start the app. OpenSSL is included in the add-on container and the auto pair is stored under /data/tls.

To use your own HA certificates, set ssl_auto to false and specify the two filenames under /ssl. If upgrading an installation with an existing custom TLS certificate, set ssl_auto to false before starting this version.

## 5. DNS rewrites: AdGuard Home / Pi-hole

Create exact local DNS rewrites or local records. The address must be that of the machine listening on ports 80 or 443 for the radio, **not necessarily the Home Assistant IP**.

Example target 192.168.1.20:

| Domain | Local IP |
| --- | --- |
| airable.wifiradiofrontier.com | 192.168.1.20 |
| assets.wifiradiofrontier.com | 192.168.1.20 |
| hama.wifiradiofrontier.com | 192.168.1.20 (if used) |
| hama2.wifiradiofrontier.com | 192.168.1.20 (if used) |

If your radio uses a different manufacturer hostname, identify it in the DNS query log and add only that exact hostname. Do not override firmware update, NTP or unrelated service domains. Configure your radio to use the local resolver, restart it and try Internet Radio.

## 6. Verify before testing the radio

On a computer using the same local DNS:

```sh
nslookup airable.wifiradiofrontier.com
nslookup assets.wifiradiofrontier.com
curl http://192.168.1.20:18080/health
```

The DNS queries should return your local proxy or server IP. Replace the sample IP and port throughout. If testing direct TLS on port 443, use the generated public certificate as your trusted test certificate:

```sh
curl --cacert cert.pem --resolve airable.wifiradiofrontier.com:443:192.168.1.20 https://airable.wifiradiofrontier.com/
```

For legacy XML over HTTP:

```sh
curl --resolve hama.wifiradiofrontier.com:80:192.168.1.20 "http://hama.wifiradiofrontier.com/setupapp/hama/asp/BrowseXML/loginXML.asp?token=0"
```

The JSON request should return an Airable index; the XML request should return an EncryptedToken element. Check the real receiver's request logs if it still fails.

## 7. Standalone Python

Install Python 3.12+ and OpenSSL on your host. Automatic TLS:

```sh
python3 radio_api/server.py --data data --port 8080 --auto-tls --tls-port 8443
```

Configure ADMIN_TOKEN in your environment to enable edits. The auto pair is generated under data/tls. If you use setup.sh local or setup.ps1 local, set AUTO_TLS=true and the desired HTTPS_PORT in .env.

## 8. Troubleshooting

| Symptom | Check |
| --- | --- |
| Radio still shows upstream catalog | Local DNS resolution on the radio; cached records; another DNS server |
| Connection refused | Standard incoming port 80/443, firewall and published backend port |
| HTTPS fails | Certificate CN/SAN, private-key match, firmware certificate validation and correct TLS listener |
| Admin edit disabled | ADMIN_TOKEN or admin_token option |
| HA app will not start | Supervisor logs, port collision, AppArmor denial, missing custom TLS files |
| Radio cannot play listed stream | Media URL, radio-supported codec and HTTP/HTTPS support; direct streams are not transcoded |
| Repeated custom DNS issues | Restrict rewrites to the exact required domains, confirm correct proxy IP |
| CI UI test fails on CSP | Use the updated tests/ui_smoke.py, not a bypass of the application's CSP |

The HTTP and HTTPS listener, DNS rewrite, and reverse proxy all have separate jobs. Never expose the radio directory to the Internet just to make local DNS work.

References: [frontier-airable](https://github.com/seife/frontier-airable), [README](README.md), [Security policy](SECURITY.md).
