"""Customer (diner): scan a shop's table QR, see the menu and leave a private star review — no login."""
import re

from playwright.sync_api import expect

from support.pages import eventually

EVENTS = "/offers/shops/anbubakery1/events"
REVIEWS = re.compile(r"/reviews$")


def test_qr_page_shows_shop_menu_and_review_without_site_menu(offers, page, api):
    offers.open("?qr=anbubakery1")
    root = page.locator("#view-qr")
    expect(root.locator("h1")).to_have_text("Anbu Bakery")
    expect(page.locator("body")).to_have_class(re.compile("qr-mode"))
    expect(root.locator('[data-qr-go="menu"]')).to_be_visible()
    expect(root.locator('[data-qr-go="review"]')).to_be_visible()
    eventually(page, lambda: any(call.body.get("kind") == "scan" for call in api.calls("POST", EVENTS)), message="scan event")


def test_scan_is_counted_once_per_session(offers, page, api):
    offers.open("?qr=anbubakery1")
    expect(page.locator("#view-qr h1")).to_be_visible()
    page.reload()
    expect(page.locator("#view-qr h1")).to_be_visible()
    assert len([call for call in api.calls("POST", EVENTS) if call.body.get("kind") == "scan"]) == 1


def test_sending_without_stars_asks_to_rate_first(offers, page, api):
    offers.open("?qr=anbubakery1&go=review")
    page.locator('.rate-form button[type="submit"]').click()
    expect(page.locator(".rate-form .error")).to_have_text("Tap the stars to rate first.")
    assert api.calls("POST", REVIEWS) == []


def test_invalid_mobile_is_caught_before_sending(offers, page, api):
    offers.open("?qr=anbubakery1&go=review")
    page.locator('[data-star="4"]').click()
    page.locator("#rate-mobile").fill("12345")
    page.locator('.rate-form button[type="submit"]').click()
    expect(page.locator(".rate-form .error")).to_have_text("Enter a valid 10-digit mobile number.")
    assert api.calls("POST", REVIEWS) == []


def test_mobile_needs_consent_tick(offers, page):
    offers.open("?qr=anbubakery1&go=review")
    page.locator('[data-star="5"]').click()
    page.locator("#rate-mobile").fill("9876501234")
    page.locator('.rate-form button[type="submit"]').click()
    expect(page.locator(".rate-form .error")).to_have_text("Please tick the box to agree.")


def test_complete_review_is_sent_and_thanked(offers, page, api):
    offers.open("?qr=anbubakery1&go=review")
    page.locator('[data-star="5"]').click()
    page.locator("#rate-comment").fill("Tasty cakes and quick service")
    page.locator("#rate-name").fill("Priya")
    page.locator("#rate-mobile").fill("98765 01234")
    page.locator('.rate-form input[name="consent"]').check()
    page.locator('.rate-form button[type="submit"]').click()
    expect(page.locator(".rate-done")).to_contain_text("Thank you! Your feedback reached Anbu Bakery.")
    body = api.calls("POST", "/offers/qr/anbubakery1/reviews")[0].body
    assert body["rating"] == 5 and body["name"] == "Priya" and body["mobile"] == "9876501234" and body["consent"] is True
    assert "Tasty cakes and quick service" in body["comment"]
    assert re.fullmatch(r"[A-Za-z0-9_-]{8,64}", body["device"])


def test_inactive_qr_says_so_and_links_to_offers(offers, page):
    offers.open("?qr=notactive1")
    expect(page.locator("#view-qr")).to_contain_text("This QR code is not active.")
    expect(page.locator("#view-qr a.qr-more")).to_have_attribute("href", "/pages/offers.html")
