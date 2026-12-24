"""Shop owner: set today's status on a live offer (Out of stock, Crowded, Ending soon, back to Live)."""
import re

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.role("owner")


def test_out_of_stock_is_saved_and_pressed(offers, page, api):
    offers.open("?view=business")
    offer = lambda: page.locator(".owner-offer").filter(has_text="Christmas plum cake festival")  # noqa: E731
    offer().locator('[data-today="out_of_stock"]').click()
    expect(offers.toast()).to_have_text("Status updated ✓")
    expect(offer().locator('[data-today="out_of_stock"]')).to_have_attribute("aria-pressed", "true")
    assert api.calls("PUT", "/offers/owner/offers/aaaaaaaa-0000-4000-8000-000000000001/today")[0].body == {"status": "out_of_stock"}


def test_starts_at_asks_for_a_time_first(offers, page, api):
    offers.open("?view=business")
    page.locator(".owner-offer").first.locator('[data-today="starts_at"]').click()
    expect(offers.sheet().locator("h2")).to_have_text("When does this offer go live today?")
    assert api.calls("PUT", re.compile(r"/today$")) == []
