# Support

Start with [SETUP.md](SETUP.md), [README.md](README.md) or the [Polish guide](PL.md).

For an installation problem, check:

1. The local /health endpoint and application logs.
2. DNS resolution of the exact hostnames used by your radio.
3. Whether the proxy listens on HTTP 80 and HTTPS 443 as required, then forwards to the configured backend port.
4. TLS certificate and the device's firmware behavior.
5. The Home Assistant Supervisor and AppArmor logs if using the add-on.

If the problem persists, open a [support or bug report](https://github.com/matsob0123/radio-api/issues/new/choose). Include the version, installation type, firmware if relevant, expected behavior, reproduction steps and redacted logs.

Do not post the admin token, private keys, complete station backups, radio MAC addresses or sensitive private URLs. For vulnerabilities follow [SECURITY.md](SECURITY.md).

Support is best effort. Actual hardware, Home Assistant and Docker environments vary.
