"""Shared pytest fixtures for the RightOffers Playwright tests (pytest-playwright).

UI tests (tests/customer, tests/shop_owner, tests/admin) run against the static frontend with a mocked API:
    @pytest.mark.role("owner")         # visitor (default), customer, owner or admin
    @pytest.mark.place({...})          # a PIN-code place saved on the device before the page loads
    def test_x(offers, api, page): offers.open("?view=business") ...
Live tests (tests/live) use the real server at LIVE_BASE_URL and are skipped when it is not set.
"""
from __future__ import annotations

import functools
import http.server
import json
import re
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support.env import LIVE_BASE_URL, LIVE_USER_AGENT, MOCK_BASE_URL, STATIC_PORT  # noqa: E402
from support.mock_api import MockApi  # noqa: E402
from support.pages import OffersPage  # noqa: E402

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
SUPABASE_STUB = (Path(__file__).resolve().parents[1] / "shared" / "supabase-stub.js").read_text(encoding="utf-8")
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "role(name): visitor, customer, owner or admin for mocked UI tests")
    config.addinivalue_line("markers", "place(dict): a saved PIN-code place for mocked UI tests")
    config.addinivalue_line("markers", "live: runs against the real server at LIVE_BASE_URL")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip_live = pytest.mark.skip(reason="set LIVE_BASE_URL to run live tests")
    for item in items:
        if "/live/" in str(item.fspath).replace("\\", "/"):
            item.add_marker(pytest.mark.live)
            if not LIVE_BASE_URL:
                item.add_marker(skip_live)


# ---------- static frontend ----------
class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


@pytest.fixture(scope="session")
def mock_base_url() -> str:
    handler = functools.partial(_QuietHandler, directory=str(FRONTEND))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", STATIC_PORT), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield MOCK_BASE_URL
    server.shutdown()


# ---------- mocked UI ----------
@pytest.fixture
def role(request: pytest.FixtureRequest) -> str:
    marker = request.node.get_closest_marker("role")
    return marker.args[0] if marker else "visitor"


@pytest.fixture
def place(request: pytest.FixtureRequest) -> dict | None:
    marker = request.node.get_closest_marker("place")
    return marker.args[0] if marker else None


@pytest.fixture
def api() -> MockApi:
    return MockApi()


@pytest.fixture
def offers(page, context, api: MockApi, role: str, place: dict | None, mock_base_url: str) -> OffersPage:
    auth = None if role == "visitor" else api.users[role]
    page.add_init_script(
        "(([auth, place]) => { window.__E2E_AUTH__ = auth; try {"
        " localStorage.setItem('rightconnect-install-dismissed', '1');"
        " if (place) localStorage.setItem('rightconnect-place', JSON.stringify(place)); } catch (_) {} })"
        f"({json.dumps([auth, place])})"
    )

    def handle(route) -> None:
        request = route.request
        url = urlsplit(request.url)
        if url.hostname == "cdn.jsdelivr.net" and "@supabase/supabase-js" in url.path:
            route.fulfill(content_type="text/javascript", body=SUPABASE_STUB)
            return
        # WhatsApp links open in a pop-up: answer with a blank page so the test can read the pop-up's URL.
        if url.hostname == "wa.me":
            route.fulfill(content_type="text/html", body="<title>WhatsApp (test)</title>")
            return
        # No other real network: fonts, analytics, Razorpay and YouTube are all blocked.
        if url.hostname not in LOCAL_HOSTS:
            route.abort()
            return
        if not url.path.startswith("/api/v1/"):
            route.continue_()
            return
        token = re.sub(r"^Bearer\s+", "", request.headers.get("authorization", ""), flags=re.I) or None
        try:
            body = request.post_data_json
        except Exception:  # noqa: BLE001 - not JSON
            body = None
        result = api.handle(request.method, url.path[len("/api/v1"):], url.query, body, token)
        if result.body is not None:
            route.fulfill(status=result.status, body=result.body, content_type=result.content_type)
        else:
            route.fulfill(status=result.status, content_type="application/json",
                          body="" if result.status == 204 else json.dumps(result.json))

    context.route("**/*", handle)
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield OffersPage(page, mock_base_url)
    assert errors == [], f"uncaught JavaScript errors on the page: {errors}"
    assert api.unhandled == [], f"API calls the mock does not handle (add them to support/mock_api.py): {api.unhandled}"


# ---------- live server ----------
@pytest.fixture
def live_url() -> str:
    return LIVE_BASE_URL


@pytest.fixture
def live_api(playwright):
    context = playwright.request.new_context(base_url=LIVE_BASE_URL, user_agent=LIVE_USER_AGENT)
    yield context
    context.dispose()
