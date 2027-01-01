"""Customer: report a wrong, fake or abusive offer to the RightOffers team."""
import re

import pytest
from playwright.sync_api import expect

from support.mock_api import Result

REPORT = re.compile(r"/report$")


def test_visitor_must_sign_in_before_reporting(offers, api):
    offers.open("?o=saree0003")
    offers.viewer().locator("[data-report]").click()
    expect(offers.sheet()).to_contain_text("Sign in to like or report")
    assert api.calls("POST", REPORT) == []


@pytest.mark.role("customer")
def test_sends_reason_and_note_then_thanks(offers, api):
    offers.open("?o=saree0003")
    offers.viewer().locator("[data-report]").click()
    sheet = offers.sheet()
    expect(sheet.locator("h2")).to_have_text("Report this offer")
    sheet.locator('input[name="reason"][value="fake"]').check()
    sheet.locator('textarea[name="note"]').fill("Shop is closed for a month")
    sheet.locator('button[type="submit"]').click()
    expect(offers.toast()).to_have_text("Thank you. Our team will check it.")
    expect(sheet).to_have_count(0)
    assert api.calls("POST", "/offers/aaaaaaaa-0000-4000-8000-000000000003/report")[0].body == {
        "reason": "fake", "note": "Shop is closed for a month"}


@pytest.mark.role("customer")
def test_shows_server_message_when_refused(offers, api):
    message = "Too many requests. Please slow down and try again shortly."
    api.override("POST", REPORT, lambda request, role: Result(429, {"detail": message}))
    offers.open("?o=saree0003")
    offers.viewer().locator("[data-report]").click()
    offers.sheet().locator('button[type="submit"]').click()
    expect(offers.sheet().locator(".error")).to_have_text(message)


@pytest.mark.role("customer")
def test_cancel_closes_without_sending(offers, api):
    offers.open("?o=saree0003")
    offers.viewer().locator("[data-report]").click()
    offers.sheet().locator("[data-close]").click()
    expect(offers.sheet()).to_have_count(0)
    assert api.calls("POST", REPORT) == []
