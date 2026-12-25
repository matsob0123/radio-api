# Security policy

## Supported versions

| Version | Support |
| --- | --- |
| 1.1.1 | Current maintenance release |
| 1.1.0 and earlier | Upgrade recommended; no separate security backports |

This is a community project. Maintenance and responses are best effort, not a guaranteed service-level agreement.

## Report a security issue privately

Please do not publish exploits, secrets, private LAN addresses, complete device logs or proof-of-concept details in public issues.

1. Open [the repository security page](https://github.com/matsob0123/radio-api/security).
2. If private vulnerability reporting is enabled, use [Report a vulnerability](https://github.com/matsob0123/radio-api/security/advisories/new).
3. If the private form is unavailable, create a public issue asking for a private contact channel. Do not include any sensitive technical details.
4. Include the affected version, deployment mode (Docker, Home Assistant or standalone), a minimal reproduction, the impact and any safe remediation suggestions in the private report.

Allow the maintainer a reasonable opportunity to investigate and coordinate a fix before disclosure. Do not test against installations you do not own or have permission to assess.

## Deployment security

- Keep radio endpoints available only to trusted LAN clients. Legacy devices do not authenticate directory requests, and the service is not designed for public Internet exposure.
- Set a strong, unique admin token. An empty token disables editing. Do not transmit the token across an untrusted plain HTTP network.
- Terminate TLS at your trusted local reverse proxy or enable built-in HTTPS. The automatic certificate is self-signed, intended for compatible local receivers; do not disable certificate validation globally on your computers.
- Automatic TLS keys live in the persistent data directory under tls/key.pem. Never commit, upload publicly or expose private keys. To rotate the automatic certificate, stop the service, back up both files securely, remove both originals and restart.
- Do not use globally overridden DNS records or forward radio service ports from the Internet. Apply exact host overrides only in your own LAN and restrict traffic by firewall or VLAN.
- Treat station URLs and podcast feeds as trusted configuration. Use public feeds by default. Enable private RSS access only for a trusted local source; loopback, link-local and other unsafe ranges remain blocked. Media URLs are sent to the radio and are not proxied.
- Docker uses a read-only root filesystem, a data volume, dropped capabilities and no-new-privileges. The Home Assistant app has a custom AppArmor profile and does not request host networking or full access. Validate the profile on your host.
- Keep the base image, OpenSSL and Python patched; review Dependabot pull requests and update to maintained versions.
- Redact administrator tokens, certificate keys, sensitive feed URLs, radio MAC addresses and internal addresses from logs and support reports. Keep backups private.

## Scope

Report authentication bypasses, unsafe remote fetch behavior, XML or JSON parser issues, unintended data exposure, filesystem escapes, denial-of-service weaknesses, container packaging and relevant supply-chain risks. Ordinary radio compatibility reports belong in the device compatibility issue template.

The GitHub repository owner must enable private vulnerability reporting separately in repository settings. This document does not enable that feature by itself.
