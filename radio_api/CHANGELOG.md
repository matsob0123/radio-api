# 1.2.3

- Optional compatibility profile for Airable FS2340 receivers following the documented pyrable API shapes.
- Legacy /frontiersmart/x_streams listing, numeric radio IDs, metadata and redirect handling.
- Existing XML, vTuner, assets, podcast and administrative features remain enabled.

## 1.2.2

- Configurable logging and authenticated live network diagnostics.

# 1.2.1

- Fix request logging before HTTP headers exist, malformed requests and idle timeouts.
- Add raw socket regression tests and HTTP/HTTPS troubleshooting.

# 1.2.0

- Concurrent Airable JSON, Frontier XML, vTuner XML and Airable Assets in one service.
- vTuner login, search, station lookup, favorites and paginated directories; DNS host profiles.
- Expanded Polish HAOS documentation, DNS record generator, proxy examples and startup paths.
- Added protocol regression tests and improved XML pagination.

# 1.1.1

- Rename display branding to matsob0123 Radio API.
- Automatic RSA 4096 certificate generation for optional HTTPS, persistent in /data/tls.
- Improved setup instructions and configuration options.
- Fix browser smoke test under strict CSP.
- GitHub repository governance, security and release automation.

# 1.1.0

- New responsive Polish control panel with dark and light themes.
- Station editing, metadata, folders, favorite flags, search and filtering.
- RSS/Atom subscriptions, background refresh, stable episode IDs and offline cache.
- RSS fetch protection with IP validation, DNS pinning, redirect checks, and bounded size.
- Shared local recent-listening directory, optional via configuration.
- M3U import and export, JSON backup, conflict detection using ETags.
- Default station images, numeric XML presets and legacy preset aliases.
- Optional direct HTTPS listener for HA, separate configurable HTTP and HTTPS host ports.
- Windows PowerShell setup, Docker TLS and AppArmor overlays.
- Polish HA option translations, icons, rest sensor example.
- Bounded worker count, socket timeout, graceful signal handling and security headers.
- Expanded protocol, TLS and parser tests; CI Docker smoke and multiarch publish workflow.

# 1.0.0

- Initial unified XML and JSON radio API.
- Persistent shared station catalog and JSON editor.
- Radio Browser search and cache.
- Docker Compose and Home Assistant app packaging.
- Custom AppArmor profile and configurable network port.
