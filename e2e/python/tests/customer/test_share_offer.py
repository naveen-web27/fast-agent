"""Customer: share an offer on WhatsApp — copies the short /o/<slug> link, opens WhatsApp and counts the share."""
import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from support.pages import eventually


def test_copies_link_opens_whatsapp_and_counts_share(offers, page, context, api, browser_name):
    if browser_name != "chromium":
        pytest.skip("clipboard permission is Chromium-only")
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    offers.open()
    with page.expect_popup() as popup_info:
        offers.card("Christmas plum cake festival").locator("[data-share]").click()
    whatsapp = popup_info.value
    assert re.match(r"^https://wa\.me/\?text=", whatsapp.url)
    text = parse_qs(urlsplit(whatsapp.url).query)["text"][0]
    assert "25% OFF · Christmas plum cake festival — Anbu Bakery" in text
    assert "/o/cakefest01" in text
    expect(offers.toast()).to_have_text("Link copied ✓ Opening WhatsApp…")
    assert page.evaluate("navigator.clipboard.readText()").endswith("/o/cakefest01")
    eventually(page, lambda: any(call.body.get("kind") == "share" for call in api.calls("POST", "/offers/events")), message="share event")
