"""LIVE: browser security headers, no API docs in production, no CORS for strangers, scanner paths hidden."""
import re
from urllib.parse import urlsplit

import pytest


def test_api_responses_forbid_caching_sniffing_and_framing(live_api, live_url):
    headers = live_api.get("/api/v1/offers/config").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert headers["cache-control"] == "no-store"
    assert headers["referrer-policy"] == "strict-origin-when-cross-origin"
    if live_url.startswith("https://"):
        assert re.search(r"max-age=\d+", headers.get("strict-transport-security", ""))


def test_pages_cannot_be_framed_and_hide_server_software(live_api):
    headers = live_api.get("/pages/offers.html").headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-frame-options"] == "DENY"
    assert not re.search(r"uvicorn|python", headers.get("server", ""), re.I)


def test_api_docs_are_off_outside_local(live_api, live_url):
    if urlsplit(live_url).hostname in {"127.0.0.1", "localhost"}:
        pytest.skip("docs may be enabled locally")
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert live_api.get(path).status == 404, path


def test_other_websites_cannot_read_the_api(live_api):
    response = live_api.get("/api/v1/offers/config", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_secret_files_are_not_served(live_api):
    for path in ("/.env", "/.git/config", "/backend/.env"):
        response = live_api.get(path)
        assert response.status == 404, path
        assert not re.search(r"DATABASE_URL|RAZORPAY|SUPABASE", response.text())


def test_errors_are_short_json_not_stack_traces(live_api):
    assert not re.search(r'Traceback|sqlalchemy|asyncpg|File "', live_api.get("/api/v1/offers/o/zzzzzzzz9").text())


def test_razorpay_webhook_rejects_unsigned_calls(live_api):
    assert live_api.post("/api/v1/payments/webhook", data={"event": "order.paid"}).status in (400, 401, 403)
