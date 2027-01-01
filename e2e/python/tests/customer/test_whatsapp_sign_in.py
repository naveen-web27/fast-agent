"""Customer: WhatsApp sign-in on RightConnect's own API (no Supabase). The code is sent and checked by /auth/whatsapp/*,
the session is kept by rc-auth.js, survives a reload, is used for API calls, and signing out ends it on the server."""
import re

import pytest
from playwright.sync_api import expect

from support.mock_api import Result
from support.pages import eventually

VOTE = re.compile(r"/vote$")


@pytest.fixture(autouse=True)
def whatsapp_on(api):
    api.override("GET", "/auth/provider-config", lambda req, role: Result(200, {**api.data["providerConfig"], "whatsapp_signin": True}))


def test_signs_in_with_a_whatsapp_code_stays_after_reload_and_signs_out(offers, page, api):
    offers.open()
    offers.card("Christmas plum cake festival").locator("[data-like]").click()
    offers.sheet().locator("[data-wa-signin]").click()
    dialog = page.locator(".rcwa-scrim")
    dialog.locator("#rcwa-phone").fill("98765 43210")
    dialog.locator(".rcwa-go").click()
    expect(dialog).to_contain_text("+91 98765 43210")
    assert api.calls("POST", "/auth/whatsapp/code")[0].body == {"mobile": "9876543210", "purpose": "login"}

    dialog.locator("#rcwa-code").fill("000000")
    expect(dialog.locator(".rcwa-error")).to_have_text("That code is wrong. Check WhatsApp and try again.")
    dialog.locator("#rcwa-code").fill("123456")
    expect(dialog).to_have_count(0)
    expect(page.locator("#account")).to_be_visible()
    page.locator("#account").click()
    expect(page.locator("#account-menu")).to_contain_text("Signed in with WhatsApp")
    expect(page.locator("#account-sub")).to_have_text("+91 98765 43210")
    expect(page.locator("#account-verify")).to_be_hidden()
    page.keyboard.press("Escape")
    expect(page.locator("#account-menu")).to_be_hidden()

    offers.card("Christmas plum cake festival").locator("[data-like]").click()
    eventually(page, lambda: len(api.calls("PUT", VOTE)) == 1)
    assert api.calls("PUT", VOTE)[0].role == "customer"

    page.reload()
    expect(page.locator("#account")).to_be_visible()
    assert api.calls("GET", "/offers/votes")[-1].role == "customer"

    page.locator("#account").click()
    page.locator("#logout").click()
    expect(page.locator("#login")).to_be_visible()
    eventually(page, lambda: len(api.calls("POST", "/auth/session/logout")) == 1)
    assert page.evaluate("localStorage.getItem('rc-wa-session')") is None


def test_a_wrong_number_is_caught_before_sending(offers, page, api):
    offers.open()
    page.locator("#login").click()
    offers.sheet().locator("[data-wa-signin]").click()
    dialog = page.locator(".rcwa-scrim")
    dialog.locator("#rcwa-phone").fill("12345")
    dialog.locator(".rcwa-go").click()
    expect(dialog.locator(".rcwa-error")).to_contain_text("10-digit WhatsApp number")
    assert api.calls("POST", "/auth/whatsapp/code") == []
