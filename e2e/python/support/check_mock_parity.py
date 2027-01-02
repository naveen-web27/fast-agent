"""Checks that the Python and Node mock APIs answer the same way (standard library + node only).

Run from the repository root:  python3 e2e/python/support/check_mock_parity.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mock_api import MockApi  # noqa: E402

SHOP = "11111111-1111-4111-8111-111111111111"
OFFER = "aaaaaaaa-0000-4000-8000-000000000001"
SCENARIO = [
    # (method, path, query, body, token)
    ("GET", "/auth/provider-config", "", None, None),
    ("GET", "/offers/config", "", None, None),
    ("GET", "/offers", "tab=trending&page=1&page_size=12", None, None),
    ("GET", "/offers", "tab=ending&page=1&page_size=12", None, None),
    ("GET", "/offers", "tab=festival&category=textiles", None, None),
    ("GET", "/offers", "q=PUFFS", None, None),
    ("GET", "/offers", "near=12", None, None),
    ("GET", "/offers", "deal=percent", None, None),
    ("GET", "/offers", "deal=combo&min_discount=10", None, None),
    ("GET", "/offers", "min_discount=28", None, None),
    ("GET", "/offers", "deal=mega", None, None),
    ("GET", "/offers/shops", "min_rating=4", None, None),
    ("POST", "/offers/bot", "", {"text": ""}, None),
    ("POST", "/offers/bot", "", {"text": "deals", "pincode": "636101"}, None),
    ("POST", "/offers/bot", "", {"text": "menu anbu"}, None),
    ("GET", "/offers/spotlight", "near=636001", None, None),
    ("GET", "/offers/videos", "", None, None),
    ("GET", "/offers/videos/bbbbbbbb-0000-4000-8000-000000000001", "", None, None),
    ("GET", "/offers/o/cakefest01", "", None, None),
    ("GET", "/offers/o/gone00001", "", None, None),
    ("GET", "/offers/o/A", "", None, None),
    ("GET", "/offers/shops", "category=bakery", None, None),
    ("GET", "/offers/shops/anbubakery1", "", None, None),
    ("GET", "/offers/shops/nosuchshop1", "", None, None),
    ("GET", "/offers/qr/anbubakery1", "", None, None),
    ("GET", "/offers/qr/notactive1", "", None, None),
    ("POST", "/offers/qr/anbubakery1/reviews", "", {"rating": 9}, None),
    ("POST", "/offers/qr/anbubakery1/reviews", "", {"rating": 5, "mobile": "12345"}, None),
    ("POST", "/offers/qr/anbubakery1/reviews", "", {"rating": 5, "mobile": "9876501234", "consent": True}, None),
    ("POST", "/offers/events", "", {"kind": "view", "offer_ids": [OFFER]}, None),
    ("GET", "/offers/votes", f"ids={OFFER}", None, None),
    ("PUT", f"/offers/{OFFER}/vote", "", {"value": 1}, "bad-token"),
    ("PUT", f"/offers/{OFFER}/vote", "", {"value": 1}, "e2e-token-customer"),
    ("GET", "/offers/votes", f"ids={OFFER}", None, "e2e-token-customer"),
    ("GET", "/offers", "page_size=1", None, "e2e-token-customer"),
    ("POST", f"/offers/{OFFER}/report", "", {"reason": "nope"}, "e2e-token-customer"),
    ("POST", f"/offers/{OFFER}/report", "", {"reason": "fake", "note": ""}, "e2e-token-customer"),
    ("GET", "/offers/loyalty/cards", "", None, "e2e-token-customer"),
    ("PUT", "/offers/member", "", {"phone": "9876501234"}, "e2e-token-customer"),
    ("GET", "/offers/owner", "", None, None),
    ("GET", "/offers/owner", "", None, "e2e-token-customer"),
    ("GET", "/offers/owner", "", None, "e2e-token-owner"),
    ("GET", "/offers/owner", "q=636016", None, "e2e-token-admin"),
    ("POST", "/offers/owner/shops", "", {"name": "S", "phone": "9876512345", "address": "7 Market", "pincode": "636001"}, "e2e-token-owner"),
    ("POST", "/offers/owner/shops", "", {"name": "Selvi", "phone": "9876512345", "address": "7 Market", "pincode": "636001",
                                         "owner_email": "x@example.com"}, "e2e-token-admin"),
    ("PUT", f"/offers/owner/shops/{SHOP}", "", {"name": "Anbu Cafe"}, "e2e-token-owner"),
    ("PUT", "/offers/owner/shops/22222222-2222-4222-8222-222222222222", "", {"name": "Not mine"}, "e2e-token-owner"),
    ("PUT", f"/offers/owner/offers/{OFFER}/today", "", {"status": "crowded"}, "e2e-token-owner"),
    ("POST", f"/offers/owner/shops/{SHOP}/packs/grant", "", {"amount_paise": 0}, "e2e-token-owner"),
    ("POST", f"/offers/owner/shops/{SHOP}/packs/grant", "", {"kind": "posters", "amount_paise": 19900, "note": "UPI", "slots": 2,
                                                              "video_slots": None, "days": 45}, "e2e-token-admin"),
    ("GET", f"/offers/owner/shops/{SHOP}/analytics", "days=7", None, "e2e-token-owner"),
    ("GET", f"/offers/owner/shops/{SHOP}/analytics", "days=5", None, "e2e-token-owner"),
    ("GET", "/offers/owner/shops/22222222-2222-4222-8222-222222222222/analytics", "", None, "e2e-token-owner"),
    ("POST", "/auth/whatsapp/code", "", {"mobile": "9876543210", "purpose": "login"}, None),
    ("POST", "/auth/whatsapp/code", "", {"mobile": "12345", "purpose": "login"}, None),
    ("POST", "/auth/whatsapp/code", "", {"mobile": "9876543210", "purpose": "verify"}, None),
    ("POST", "/auth/whatsapp/verify", "", {"mobile": "9876543210", "code": "000000", "purpose": "login"}, None),
    ("POST", "/auth/whatsapp/verify", "", {"mobile": "9876543210", "code": "123456", "purpose": "login"}, None),
    ("POST", "/auth/whatsapp/verify", "", {"mobile": "9876543210", "code": "123456", "purpose": "verify"}, "e2e-token-owner"),
    ("GET", "/auth/whatsapp/me", "", None, "e2e-token-owner"),
    ("POST", "/auth/session/refresh", "", {"refresh_token": "e2e-refresh-customer-000000"}, None),
    ("POST", "/auth/session/refresh", "", {"refresh_token": "nope-nope-nope-nope-nope"}, None),
    ("POST", "/auth/session/logout", "", {"refresh_token": "e2e-refresh-customer-000000"}, None),
    ("GET", "/offers/not/a/route", "", None, None),
]

NODE = r"""
const { MockApi } = require(process.argv[1]);
const api = new MockApi();
const scenario = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = scenario.map(([method, path, query, body, token]) => {
  const result = api.handle({ method, path, query: new URLSearchParams(query), body, token });
  return { status: result.status, json: result.bytes ? '<bytes>' : (result.json ?? null) };
});
process.stdout.write(JSON.stringify({ out, unhandled: api.unhandled }));
"""
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z")


def normalise(value: object) -> object:
    return json.loads(TIME.sub("<time>", json.dumps(value, sort_keys=True)))


def first_difference(a: object, b: object, where: str = "") -> str | None:
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b)):
            if key not in a or key not in b:
                return f"{where}.{key}: only in {'node' if key in a else 'python'}"
            found = first_difference(a[key], b[key], f"{where}.{key}")
            if found:
                return found
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{where}: {len(a)} items (node) vs {len(b)} (python)"
        for index, (x, y) in enumerate(zip(a, b)):
            found = first_difference(x, y, f"{where}[{index}]")
            if found:
                return found
        return None
    return None if a == b else f"{where}: node={a!r} python={b!r}"


def main() -> int:
    node_mock = HERE.parents[1] / "node" / "support" / "mock-api.js"
    node = subprocess.run(["node", "-e", NODE, str(node_mock)], input=json.dumps(SCENARIO), capture_output=True, text=True, check=True)
    node_result = json.loads(node.stdout)
    api = MockApi()
    python_out = []
    for method, path, query, body, token in SCENARIO:
        result = api.handle(method, path, query, body, token)
        python_out.append({"status": result.status, "json": "<bytes>" if result.body is not None else result.json})
    failures = 0
    for step, (js, py) in enumerate(zip(node_result["out"], python_out)):
        if normalise(js) != normalise(py):
            failures += 1
            method, path, *_ = SCENARIO[step]
            print(f"MISMATCH step {step} {method} {path}: {first_difference(normalise(js), normalise(py))}")
    if node_result["unhandled"] != api.unhandled:
        failures += 1
        print(f"MISMATCH unhandled: node={node_result['unhandled']} python={api.unhandled}")
    print(f"{len(SCENARIO)} requests compared, {failures} mismatches")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
