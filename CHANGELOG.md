## [1.2.3] - 2026-12-25

- Add optional pyrable-compatible Airable bootstrap, network listing, and numeric station IDs.
- Preserve the standard Airable directory bootstrap as the default.
- Provide device-specific configuration in Home Assistant and Docker without replacing the other protocol adapters.
- Add regression tests and Polish documentation for Airable compatibility.

## 1.2.2

- Configurable logging and authenticated live network diagnostics.

# 1.2.1

- Fix request logging before HTTP headers exist, malformed requests and idle timeouts.
- Add raw socket regression tests and HTTP/HTTPS troubleshooting.

# Changelog

## [1.2.0]

- Concurrent Airable JSON, Frontier XML, vTuner XML and Airable Assets in one service.
- vTuner login, search, station lookup, favorites and paginated directories; DNS host profiles.
- Expanded Polish HAOS documentation, DNS record generator, proxy examples and startup paths.
- Added protocol regression tests and improved XML pagination.

## [1.1.1]

- Standardized project branding as matsob0123 Radio API without changing the add-on slug, data directory or catalog format.
- Optional direct HTTPS now generates a persistent RSA 4096 self-signed certificate automatically, including both Airable domain names.
- Added detailed installation and reverse-proxy troubleshooting instructions.
- Added security policy, contribution and support documents, issue forms, pull request template, CODEOWNERS and repository maintenance guidance.
- Added Dependabot, CodeQL, release checks and automated source archive and checksum packaging.
- Fixed the browser smoke test to work with the strict Content Security Policy, using locator assertions and HTTP response checks rather than JavaScript evaluation.

## [1.1.0]

- Responsive Polish admin UI with dark/light themes.
- RSS/Atom subscriptions, favorite stations, recent history and persistent Radio Browser query cache.
- M3U import/export, JSON backup, ETag conflict handling and diagnostics.
- Direct HTTPS, configurable HA ports, AppArmor support, Windows setup and expanded tests.

## [1.0.0]

- Initial shared XML and JSON station catalog, Docker and Home Assistant packaging.
