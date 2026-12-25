"""Browser smoke test. Keep strict CSP enabled; no string evaluation or bypass."""
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).parents[1] / "radio_api"))
from server import Catalog, make_server


def save_catalog(page):
    # Locator assertions work under script-src 'self'. String-based wait_for_function
    # uses eval in Chromium and conflicts with the application's CSP.
    save = page.get_by_role("button", name="Zapisz zmiany")
    expect(save).to_be_enabled()
    with page.expect_response(
        lambda response: response.url.endswith("/api/catalog") and response.request.method == "PUT",
        timeout=10000,
    ) as pending:
        save.click()
    response = pending.value
    assert response.ok, f"Catalog save failed: HTTP {response.status}: {response.text()}"
    expect(save).to_be_disabled(timeout=10000)


def main():
    with tempfile.TemporaryDirectory() as td:
        catalog = Catalog(Path(td) / "stations.json")
        server = make_server("127.0.0.1", 0, catalog, admin_token="test-token")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True, args=["--no-sandbox"])
                page = browser.new_page(viewport={"width": 1440, "height": 920})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                response = page.goto(f"http://127.0.0.1:{server.server_port}/gui/")
                csp = response.headers.get("content-security-policy", "")
                assert "script-src 'self'" in csp and "'unsafe-eval'" not in csp
                page.locator("#token").fill("test-token")
                page.locator("#login-form button").click()
                expect(page.locator("#workspace")).to_be_visible()
                page.locator("#new-station").click()
                page.locator("#name").fill("My local station")
                page.locator("#url").fill("http://example.invalid/radio")
                page.locator("#favorite").check()
                page.locator("#station-form button").last.click()
                save_catalog(page)
                assert catalog.snapshot()["stations"][0]["favorite"]
                page.locator('[data-tab="podcasts"]').click()
                page.locator("#feed-name").fill("Local test")
                page.locator("#feed-url").fill("https://example.invalid/rss")
                page.locator("#feed-form button").click()
                save_catalog(page)
                assert len(catalog.snapshot()["feeds"]) == 1
                page.locator('[data-tab="stations"]').click()
                page.locator("#theme").click()
                page.set_viewport_size({"width": 390, "height": 844})
                expect(page.locator("#station-list")).to_be_visible()
                assert not errors, errors
                browser.close()
                print("Browser smoke passed: CSP, station and feed saves, favorites, theme and mobile.")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    main()
