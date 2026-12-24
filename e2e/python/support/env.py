"""Settings for every test run, all from environment variables (see e2e/README.md)."""
from __future__ import annotations

import os
from urllib.parse import urlsplit


def flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes"}


STATIC_PORT = int(os.environ.get("E2E_STATIC_PORT_PY", "4174"))
MOCK_BASE_URL = f"http://127.0.0.1:{STATIC_PORT}"
LIVE_BASE_URL = os.environ.get("LIVE_BASE_URL", "").rstrip("/")
LIVE_USER_AGENT = "Mozilla/5.0 (RightOffers-E2E; +https://rightconnect.app) Playwright"
PRODUCTION_HOSTS = {"rightconnect.app", "www.rightconnect.app", "rightoffers.in", "www.rightoffers.in"}
IS_PRODUCTION = bool(LIVE_BASE_URL) and urlsplit(LIVE_BASE_URL).hostname in PRODUCTION_HOSTS
# Rate-limit tests send bursts that get your IP banned for 15 minutes; never point them at production.
RATE_LIMIT_TESTS = flag("E2E_RATE_LIMIT_TESTS")
