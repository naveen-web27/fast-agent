"""Customer: a shop's own page — contact buttons, offers, menu card and counters."""
import re

from playwright.sync_api import expect

from support.pages import eventually

EVENTS = "/offers/shops/anbubakery1/events"


def test_shows_shop_with_contact_links(offers, page, api):
    offers.open("?shop=anbubakery1")
    root = page.locator("#view-shop")
    expect(root.locator("h1")).to_have_text("Anbu Bakery")
    expect(root).to_contain_text("12 Cherry Road")
    expect(root.locator('a[data-track="call"]')).to_have_attribute("href", "tel:+919876543210")
    expect(root.locator('a[data-track="whatsapp"]')).to_have_attribute("href", re.compile(r"^https://wa\.me/919876543210\?text="))
    expect(root.locator('a[data-track="maps"]')).to_have_attribute("href", "https://maps.app.goo.gl/e2e")
    eventually(page, lambda: any(call.body.get("kind") == "view" for call in api.calls("POST", EVENTS)), message="view event")


def test_lists_shop_offers_and_opens_one(offers, page):
    offers.open("?shop=anbubakery1")
    section = page.locator("#shop-section")
    expect(section.locator(".card")).to_have_count(2)
    section.locator(".card").filter(has_text="Evening egg puffs combo").locator(".poster").click()
    expect(offers.viewer().locator("h2")).to_have_text("Evening egg puffs combo")


def test_menu_tab_shows_menu_pages(offers, page):
    offers.open("?shop=anbubakery1")
    page.locator('#view-shop [data-section="menu"]').click()
    expect(page.locator("#shop-section img")).to_have_count(1)


def test_call_tap_is_counted(offers, page, api):
    offers.open("?shop=anbubakery1")
    call_link = page.locator('#view-shop a[data-track="call"]')
    call_link.evaluate("link => link.addEventListener('click', event => event.preventDefault())")
    call_link.click()
    eventually(page, lambda: any(call.body.get("kind") == "call" for call in api.calls("POST", EVENTS)), message="call event")


def test_unknown_shop_shows_message_with_way_back(offers, page):
    offers.open("?shop=nosuchshop1")
    expect(page.locator("#view-shop .oo-empty")).to_contain_text("Shop not found")
    page.locator('#view-shop [data-goto="offers"]').click()
    expect(page.locator("#view-offers")).to_be_visible()
