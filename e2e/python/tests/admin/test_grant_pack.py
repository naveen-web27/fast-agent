"""Admin: give a poster pack when the owner paid by cash or UPI."""
import re

import pytest
from playwright.sync_api import expect

from support.mock_api import Result

pytestmark = pytest.mark.role("admin")
GRANT = re.compile(r"/packs/grant$")


def test_sends_amount_in_paise_with_slots_and_days(offers, page, api):
    offers.open("?view=business")
    page.locator('[data-grant="22222222-2222-4222-8222-222222222222"]').click()
    sheet = offers.sheet()
    expect(sheet.locator("h2")).to_contain_text("Give a poster pack · Kumar Textiles")
    expect(sheet.locator("#grant-amount")).to_have_value("99")
    sheet.locator("#grant-amount").fill("199")
    sheet.locator("#grant-slots").fill("2")
    sheet.locator("#grant-days").fill("45")
    sheet.locator("#grant-note").fill("UPI ref 1234")
    sheet.locator('button[type="submit"]').click()
    expect(offers.toast()).to_have_text("Pack added ✓")
    assert api.calls("POST", "/offers/owner/shops/22222222-2222-4222-8222-222222222222/packs/grant")[0].body == {
        "kind": "posters", "amount_paise": 19900, "note": "UPI ref 1234", "slots": 2, "video_slots": None, "days": 45}


def test_empty_counts_fall_back_to_normal_pack(offers, page, api):
    offers.open("?view=business")
    page.locator('[data-grant="11111111-1111-4111-8111-111111111111"]').click()
    offers.sheet().locator('button[type="submit"]').click()
    expect(offers.toast()).to_have_text("Pack added ✓")
    body = api.calls("POST", GRANT)[0].body
    assert (body["amount_paise"], body["slots"], body["video_slots"], body["days"]) == (9900, None, None, None)


def test_server_refusal_is_shown(offers, page, api):
    api.override("POST", GRANT, lambda request, role: Result(403, {"detail": "Only RightConnect admins can do this."}))
    offers.open("?view=business")
    page.locator('[data-grant="11111111-1111-4111-8111-111111111111"]').click()
    offers.sheet().locator('button[type="submit"]').click()
    expect(offers.sheet().locator(".error")).to_have_text("Only RightConnect admins can do this.")
