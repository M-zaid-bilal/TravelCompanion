"""
Browser fixtures for the opt-in end-to-end tests (pytest -m e2e).

The app runs in a background thread on a free port; every test gets its own
browser context (own cookies -> own session -> fresh TripState). Console errors,
page errors and unexpected browser dialogs fail the test.
"""

import os
import threading

import pytest

# Locally a missing browser just skips these tests; in CI (GitHub sets CI=true) it must fail,
# so a broken browser install can't turn the job green with every test skipped.
IN_CI = bool(os.environ.get("CI"))

try:
    import playwright.sync_api as playwright_api
except ImportError:
    if IN_CI:
        raise
    pytest.skip("pip install playwright  (see requirements-dev.txt)", allow_module_level=True)

from werkzeug.serving import make_server  # noqa: E402

from app import app as flask_app  # noqa: E402


@pytest.fixture(scope="session")
def base_url():
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)    # no request log noise in failure output
    server = make_server("127.0.0.1", 0, flask_app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with playwright_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            try:
                b = p.chromium.launch(executable_path="/usr/bin/chromium")
            except Exception as exc:                       # no browser installed
                message = f"Chromium not available ({exc}); run: python -m playwright install chromium"
                if IN_CI:
                    pytest.fail(message)
                pytest.skip(message)
        yield b
        b.close()


class Session:
    """One traveller/owner browser session: .page for clicking, .api for quick setup calls."""

    def __init__(self, context, base_url):
        self.base = base_url
        self.page = context.new_page()
        self.api = context.request                         # shares cookies with the page
        self.errors = []
        self.page.on("console", lambda m: m.type == "error" and self.errors.append(f"console: {m.text}"))
        self.page.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        self.page.on("dialog", lambda d: (self.errors.append(f"browser dialog: {d.message}"), d.dismiss()))

    def go(self, path):
        self.page.goto(self.base + path)
        return self.page

    def post(self, path, **data):
        return self.api.post(self.base + path, data=data).json()

    def phone_text(self):
        return self.page.locator("#phone").inner_text()

    def after_reload(self):
        """Wait for a reload triggered by the app (toast is restored ~150 ms later)."""
        self.page.wait_for_load_state("load")
        self.page.wait_for_timeout(500)


@pytest.fixture
def s(browser, base_url):
    context = browser.new_context(viewport={"width": 1300, "height": 950})
    sess = Session(context, base_url)
    sess.go("/minimal")
    sess.post("/api/reset", empty=True)
    yield sess
    context.close()
    assert not sess.errors, "browser reported errors:\n" + "\n".join(sess.errors)
