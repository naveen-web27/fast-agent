"""Customer: open an offer in the full-screen viewer, copy its coupon, move between offers and open shared links."""
import re

import pytest
from playwright.sync_api import expect

from support.pages import eventually


def test_opens_from_card_and_closes_with_escape(offers, page):
    offers.open()
    offers.card("Christmas plum cake festival").locator(".poster").click()
    viewer = offers.viewer()
    expect(viewer).to_be_visible()
    expect(viewer.locator("h2")).to_have_text("Christmas plum cake festival")
    expect(viewer).to_contain_text("Buy 1 kg plum cake, get 250 g free.")
    expect(viewer.locator('[data-coupon="XMAS25"]')).to_be_visible()
    expect(viewer.locator(".shop-box")).to_contain_text("Anbu Bakery")
    expect(page).to_have_url(re.compile(r"[?&]o=cakefest01"))
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(page).not_to_have_url(re.compile(r"[?&]o="))


def test_counts_the_click_for_owner_stats(offers, page, api):
    offers.open()
    offers.card("Christmas plum cake festival").locator(".poster").click()
    eventually(page, lambda: any(call.body.get("kind") == "click" for call in api.calls("POST", "/offers/events")), message="click event")


def test_coupon_button_copies_the_code(offers, page, context, browser_name):
    if browser_name != "chromium":
        pytest.skip("clipboard permission is Chromium-only")
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    offers.open()
    offers.card("Christmas plum cake festival").locator(".poster").click()
    offers.viewer().locator("[data-coupon]").click()
    expect(offers.toast()).to_have_text("Copied ✓")
    assert page.evaluate("navigator.clipboard.readText()") == "XMAS25"


def test_arrow_keys_move_between_offers(offers, page):
    offers.open()
    offers.card("Christmas plum cake festival").locator(".poster").click()
    page.keyboard.press("ArrowRight")
    expect(offers.viewer().locator("h2")).to_have_text("Evening egg puffs combo")
    page.keyboard.press("ArrowLeft")
    expect(offers.viewer().locator("h2")).to_have_text("Christmas plum cake festival")


def test_shared_link_opens_the_offer(offers):
    offers.open("?o=saree0003")
    expect(offers.viewer().locator("h2")).to_have_text("Pongal silk saree sale")


def test_ended_offer_link_shows_message(offers, page):
    offers.open("?o=gone00001")
    expect(offers.toast()).to_have_text("This offer has ended or was removed.")
    expect(offers.viewer()).to_have_count(0)
    expect(page.locator("#grid .card").first).to_be_visible()


def test_shop_button_opens_shop_page(offers, page):
    offers.open()
    offers.card("Christmas plum cake festival").locator(".poster").click()
    offers.viewer().locator('.shop-box [data-shop="anbubakery1"]').last.click()
    expect(page.locator("#view-shop h1")).to_have_text("Anbu Bakery")
