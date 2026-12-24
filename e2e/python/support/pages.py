"""Page helpers for RightOffers (pages/offers.html) used by the Python UI tests."""
from __future__ import annotations

import time
from typing import Callable

from playwright.sync_api import Locator, Page, expect


class OffersPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def open(self, search: str = "") -> None:
        self.page.goto(f"{self.base_url}/pages/offers.html{search}")
        expect(self.page.locator("#main")).to_be_visible()

    def card(self, title: str) -> Locator:
        return self.page.locator("#grid .card").filter(has_text=title)

    def viewer(self) -> Locator:
        return self.page.locator('.viewer[role="dialog"]')

    def sheet(self) -> Locator:
        return self.page.locator(".scrim .sheet")

    def toast(self) -> Locator:
        return self.page.locator(".toast")

    def nav(self, name: str) -> Locator:
        return self.page.locator(f'.switcher [data-view="{name}"]')


def eventually(page: Page, check: Callable[[], bool], timeout: float = 7.0, message: str = "condition") -> None:
    """Python has no expect.poll: wait until `check()` is true (used for API calls the page sends in the background)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"timed out waiting for {message}")
