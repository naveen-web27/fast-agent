"""Customer: the chat assistant (same answers as the WhatsApp bot): welcome with quick buttons, offers as cards that open
the offer viewer, a shop's menu link, and the visitor's chosen area is sent along."""
import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.place({"pincode": "636001", "area": "Salem Town", "district": "Salem", "state": "Tamil Nadu"})


def test_welcome_quick_button_offer_cards_and_viewer(offers, page, api):
    offers.open()
    page.locator("#chat-open").click()
    panel = page.locator("#chat-panel")
    expect(panel.locator(".chat-msg.bot").first).to_contain_text("Welcome to RightOffers")
    assert api.calls("POST", "/offers/bot")[0].body == {"text": "", "pincode": "636001"}
    panel.locator('[data-chat-say="deals"]').first.click()
    expect(panel.locator(".chat-msg.me")).to_have_text("🏷️ Best deals")
    expect(panel.locator(".chat-offer")).to_have_count(2)
    expect(panel.locator(".chat-offer").nth(1)).to_contain_text("(auto)")
    panel.locator(".chat-offer").first.click()
    expect(page.locator(".viewer h2")).to_have_text("Christmas plum cake festival")


def test_typed_question_and_shop_menu_link(offers, page, api):
    offers.open()
    page.locator("#chat-open").click()
    panel = page.locator("#chat-panel")
    expect(panel.locator(".chat-msg.bot")).to_have_count(1)
    panel.locator("#chat-input").fill("menu anbu")
    panel.locator("#chat-input").press("Enter")
    expect(panel.locator(".chat-buttons a")).to_have_attribute("href", re.compile(r"/s/anbu"))
    assert api.calls("POST", "/offers/bot")[-1].body["text"] == "menu anbu"
    page.locator("#chat-close").click()
    expect(panel).to_be_hidden()
