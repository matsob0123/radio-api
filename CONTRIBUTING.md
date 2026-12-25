# Contributing to matsob0123/radio-api

Contributions to protocol compatibility, documentation, tests, localization, and secure deployment are welcome.

## Before opening a pull request

1. Read the README, SETUP.md and SECURITY.md.
2. Check existing issues and use the relevant template to explain the problem.
3. Fork the repository, create a focused branch, and keep unrelated changes separate.
4. Do not submit copyrighted third-party source or protocol captures containing credentials. Identify relevant upstream project and licensing information when borrowing code or ideas.

## Local development

Python 3.12+ is the runtime. No third-party Python packages are needed for the service itself. OpenSSL is required for automatic HTTPS and TLS tests. Node is useful for JavaScript checks.

```sh
python3 -m unittest discover -s tests -v
python3 scripts/check_version.py
node --check radio_api/admin.js
docker compose config --quiet
docker compose -f compose.yml -f compose.tls.yml config --quiet
```

For the browser smoke test, install the dev-only Playwright dependency:

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/ui_smoke.py
```

Preserve the strict Content Security Policy. Use Playwright locator assertions and network response checks instead of string evaluation or bypassing CSP.

The core tests should use synthetic metadata, isolated temporary files and mocked upstream responses. Do not fetch real audio streams for automated tests. If using a physical radio, document its model/firmware and redact secrets.

## Code guidelines

- Preserve both legacy XML and modern JSON APIs when changing shared data.
- Keep IDs stable and existing catalogs readable.
- Validate and bound input, protect administrative routes, avoid logging secrets.
- Keep the Home Assistant slug radio_api and persistent paths stable.
- Keep documentation clear and free of em dashes.
- Update tests and changelog for user-visible changes.
- Explain any new dependency, permissions or external requests.

## Pull requests

Use the pull request template. Explain what changed, include test results and describe any untested hardware behavior. The maintainer reviews changes before merging.

Contributions are made under the project's GPL-3.0-or-later license. See LICENSE.
