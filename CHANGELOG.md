# Changelog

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
