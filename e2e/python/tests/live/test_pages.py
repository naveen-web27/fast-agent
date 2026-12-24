"""LIVE: the RightOffers pages load on a real server without JavaScript errors and show content. Read-only."""
import os
import time

import pytest
from playwright.sync_api import expect

VIEWS = ["videos", "business", "poster", "about", "contact"]
STATIC = ["/pages/terms.html", "/pages/refunds.html", "/pages/privacy.html", "/assets/offers.js", "/assets/location.js"]


def test_offers_page_loads_with_feed(page, live_url):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{live_url}/pages/offers.html")
    expect(page.locator("#grid .card, #grid .oo-empty").first).to_be_visible(timeout=20_000)
    expect(page.locator("#grid")).not_to_contain_text("Something went wrong")
    assert errors == []


def test_shops_tab_shows_shops_not_an_error(page, live_url):
    # Regression: GET /offers/shops returned 500 for every request (Dec 2026).
    page.goto(f"{live_url}/pages/offers.html?view=shops")
    expect(page.locator("#shop-grid .shop-card, #shop-grid .oo-empty").first).to_be_visible(timeout=20_000)
    expect(page.locator("#shop-grid")).not_to_contain_text("Internal Server Error")
    expect(page.locator("#shop-grid")).not_to_contain_text("Something went wrong")


@pytest.mark.parametrize("view", VIEWS)
def test_view_renders(page, live_url, view):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{live_url}/pages/offers.html?view={view}")
    expect(page.locator(f"#view-{view}")).to_be_visible()
    expect(page.locator(f"#view-{view}")).not_to_be_empty(timeout=20_000)
    assert errors == []


def test_sign_in_is_enabled(page, live_url):
    page.goto(f"{live_url}/pages/offers.html")
    expect(page.locator("#login")).to_be_enabled(timeout=20_000)


@pytest.mark.parametrize("path", STATIC)
def test_static_file_is_served(live_api, path):
    assert live_api.get(path).status == 200


def test_share_links_give_preview_pages(live_api):
    for path in ("/o/endedoffer1", "/s/unknownshop1"):
        response = live_api.get(path, max_redirects=0)
        assert response.status == 200, path
        html = response.text()
        assert "og:title" in html and 'http-equiv="refresh"' in html


def test_offers_domain_opens_offers_page():
    url = os.environ.get("LIVE_OFFERS_DOMAIN_URL")
    if not url:
        pytest.skip("LIVE_OFFERS_DOMAIN_URL not set")
    import urllib.request
    with urllib.request.urlopen(url, timeout=20) as response:  # noqa: S310 - test URL from env
        assert response.status == 200 and "RightOffers" in response.read().decode()


def test_pages_and_api_answer_quickly(live_api):
    for path in ("/pages/offers.html", "/api/v1/offers/config", "/api/v1/offers?page_size=12"):
        started = time.monotonic()
        response = live_api.get(path)
        assert response.ok, path
        assert time.monotonic() - started < 3, f"{path} took too long"
