"""A small in-memory stand-in for the RightOffers API (/api/v1/offers/*) for each role: signed-out visitor, customer,
shop owner and platform admin. Data comes from e2e/shared/fixtures.json.

Same logic as e2e/node/support/mock-api.js; keep both in step when an endpoint changes
(e2e/python/support/check_mock_parity.py compares them)."""
from __future__ import annotations

import base64
import copy
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl

FIXTURES = json.loads((Path(__file__).resolve().parents[2] / "shared" / "fixtures.json").read_text(encoding="utf-8"))
PIXEL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
SLUG = re.compile(r"^[a-z0-9]{6,16}$")
PIN = re.compile(r"^[1-9][0-9]{5}$")
MOBILE = re.compile(r"^(\+?91|0)?[6-9]\d{9}$")
REASONS = ("adult", "abusive", "fake", "wrong_info", "other")


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def resolve_dates(value: Any, now: datetime) -> Any:
    if isinstance(value, str):
        match = re.fullmatch(r"@(days|hours):(-?\d+(?:\.\d+)?)", value)
        if match:
            amount = float(match.group(2))
            return iso(now + (timedelta(days=amount) if match.group(1) == "days" else timedelta(hours=amount)))
        return value
    if isinstance(value, list):
        return [resolve_dates(item, now) for item in value]
    if isinstance(value, dict):
        return {key: resolve_dates(item, now) for key, item in value.items()}
    return value


def pick(obj: dict, keys: list[str]) -> dict:
    return {key: obj.get(key) for key in keys}


def brief(shop: dict) -> dict:
    return pick(shop, ["slug", "name", "category", "area", "district", "pincode", "rating", "rating_count"])


def validation(msg: str) -> "Result":
    return Result(422, {"detail": [{"msg": f"Value error, {msg}"}]})


def not_found(detail: str = "Not Found") -> "Result":
    return Result(404, {"detail": detail})


@dataclass
class Result:
    status: int
    json: Any = None
    body: bytes | None = None
    content_type: str | None = None


@dataclass
class Call:
    method: str
    path: str
    query: dict
    body: Any
    role: str


@dataclass
class Override:
    method: str
    path: str | re.Pattern
    respond: Callable[[dict, str], Result]


@dataclass
class MockApi:
    data: dict = field(default_factory=lambda: resolve_dates(copy.deepcopy(FIXTURES), datetime.now(timezone.utc)))
    requests: list[Call] = field(default_factory=list)
    unhandled: list[str] = field(default_factory=list)
    overrides: list[Override] = field(default_factory=list)
    votes: dict[str, int] = field(default_factory=dict)
    _counter: int = 0

    def __post_init__(self) -> None:
        self.users = self.data["users"]
        self.config = self.data["config"]
        self.shops = self.data["shops"]
        self.offers = []
        for index, offer in enumerate(self.data["offers"]):
            card = {key: value for key, value in offer.items() if key not in ("shopKey", "extraImages")}
            poster = f"/api/v1/offers/posters/{offer['id']}"
            images = [{"id": "cover", "url": poster, "thumb_url": f"{poster}?size=thumb"}]
            for i in range(offer["extraImages"]):
                image_id = f"eeeeeeee-0000-4000-8000-{index * 10 + i + 1:012d}"
                images.append({"id": image_id, "url": f"/api/v1/offers/offer-images/{image_id}",
                               "thumb_url": f"/api/v1/offers/offer-images/{image_id}?size=thumb"})
            self.offers.append({**card, "poster_url": poster, "thumb_url": f"{poster}?size=thumb", "images": images,
                                "shop": brief(self.shops[offer["shopKey"]]), "shopKey": offer["shopKey"]})
        self.videos = [{**{k: v for k, v in video.items() if k != "shopKey"}, "shop": brief(self.shops[video["shopKey"]])}
                       for video in self.data["videos"]]
        self.owner_shops = {
            "owner": [self.owner_shop("anbu", owner_email=None)],
            "admin": [self.owner_shop("anbu", owner_email=self.users["owner"]["email"], claimed=True),
                      self.owner_shop("kumar", owner_email="kumar.textiles@example.com", claimed=False, ever_paid=False)],
            "customer": [],
        }

    # ---------- builders ----------
    def new_id(self) -> str:
        self._counter += 1
        return f"f0000000-0000-4000-8000-{self._counter:012d}"

    @staticmethod
    def card(offer: dict) -> dict:
        return {key: value for key, value in offer.items() if key != "shopKey"}

    def like_count(self, offer: dict) -> int:
        mine = sum(1 for key, value in self.votes.items() if key.endswith(f":{offer['id']}") and value == 1)
        return offer["like_count"] + mine

    def public_shop(self, key: str) -> dict:
        return {**self.shops[key], "offer_count": sum(1 for offer in self.offers if offer["shopKey"] == key)}

    def owner_shop(self, key: str, **extra: Any) -> dict:
        shop = {k: v for k, v in self.shops[key].items() if k not in ("plan_active", "cover_url", "offer_count")}
        offers = [{**self.card(offer), "status": "active", "hidden_reason": None, "live": True, "view_count": 20, "share_count": 1,
                   "click_count": 5, "boosted_until": None, "pack_id": "a1000000-0000-4000-8000-000000000001", "banners": [],
                   "paused": False, "max_end_date": None} for offer in self.offers if offer["shopKey"] == key]
        return {**shop, **copy.deepcopy(self.data["ownerShopExtras"]), "offers": offers,
                "menu": self.data["menu"] if key == "anbu" else [], **extra}

    def wa_session(self, mobile: str | None) -> dict:
        customer = self.users["customer"]
        return {"access_token": customer["token"], "refresh_token": "e2e-refresh-customer-000000", "token_type": "bearer",
                "expires_in": 3600, "expires_at": 4102444800,
                "user": {"id": customer["id"], "phone": f"+91{mobile}", "phone_confirmed_at": "2027-01-01T00:00:00Z", "email": ""}}

    def bot_reply(self, text: str, pincode: str | None) -> dict:
        """The chat assistant (POST /offers/bot): help for greetings, a shop for "menu …", otherwise the first offers."""
        titles = {"offers": "🔥 Offers near me", "deals": "🏷️ Best deals", "shops": "🏪 Find a shop", "help": "❓ Help"}
        buttons = lambda ids: [{"id": key, "title": titles[key]} for key in ids]  # noqa: E731
        words = text.strip().lower()
        if not words or words in ("hi", "hello", "help", "menu"):
            return {"text": "👋 Welcome to RightOffers — today's offers from shops near you.", "buttons": buttons(["offers", "deals", "shops"]),
                    "offers": [], "links": [], "pincode": pincode}
        if words.startswith("menu "):
            shop = self.shops["anbu"]
            return {"text": "🏪 Shops found", "buttons": buttons(["offers", "help"]), "offers": [],
                    "links": [{"title": shop["name"], "url": f"https://rightoffers.in/s/{shop['slug']}"}], "pincode": pincode}
        offers = [{"slug": o["slug"], "title": o["title"], "shop": o["shop"]["name"], "area": o["shop"]["area"],
                   "deal": "Combo" if o.get("deal_type") == "combo" else f"{o.get('discount_pct') or ''}% off",
                   "deal_auto": bool(o.get("deal_auto")), "ends": "7 Jan", "thumb_url": o["thumb_url"],
                   "url": f"https://rightoffers.in/o/{o['slug']}"} for o in self.offers[:2]]
        return {"text": "🔥 Top offers\n\n1. …", "buttons": buttons(["deals", "shops", "help"]), "offers": offers, "links": [],
                "pincode": pincode}

    def role_for(self, token: str | None) -> str:
        if not token:
            return "visitor"
        return next((role for role, user in self.users.items() if user["token"] == token), "invalid")

    def override(self, method: str, path: str | re.Pattern, respond: Callable[[dict, str], Result]) -> None:
        """Let one test replace a response: api.override("GET", "/offers/shops", lambda req, role: Result(500, {...}))."""
        self.overrides.insert(0, Override(method, path, respond))

    def calls(self, method: str, path: str | re.Pattern) -> list[Call]:
        return [call for call in self.requests if call.method == method
                and (path.search(call.path) if isinstance(path, re.Pattern) else call.path == path)]

    # ---------- request handling ----------
    def handle(self, method: str, path: str, query: str | dict, body: Any, token: str | None) -> Result:
        """`path` is after /api/v1; `query` is the raw query string (or a dict)."""
        params = dict(parse_qsl(query, keep_blank_values=True)) if isinstance(query, str) else dict(query)
        role = self.role_for(token)
        self.requests.append(Call(method, path, params, body, role))
        request = {"method": method, "path": path, "query": params, "body": body}
        for item in self.overrides:
            matches = item.path.search(path) if isinstance(item.path, re.Pattern) else item.path == path
            if item.method == method and matches:
                return item.respond(request, role)
        result = self.route(method, path, params, body, role)
        if result is None:
            self.unhandled.append(f"{method} {path}")
            return not_found()
        return result

    def route(self, method: str, p: str, query: dict, body: Any, role: str) -> Result | None:  # noqa: C901 - one table
        signed_in = role in ("customer", "owner", "admin")

        def need_auth() -> Result | None:
            if signed_in:
                return None
            return Result(401, {"detail": "Invalid or expired access token" if role == "invalid" else "Bearer token required"})

        image = Result(200, body=PIXEL, content_type="image/png")
        body = body if isinstance(body, dict) else ({} if body is None else body)

        if method == "GET" and p == "/auth/provider-config":
            return Result(200, self.data["providerConfig"])
        # RightConnect's own WhatsApp sign-in (code 123456 works; the session belongs to the e2e customer).
        if method == "GET" and p == "/auth/whatsapp/me":
            return need_auth() or Result(200, {"mobile": None})
        if method == "POST" and p == "/auth/whatsapp/code":
            if not re.fullmatch(r"[6-9]\d{9}", str(body.get("mobile") or "")):
                return validation("Enter your 10-digit WhatsApp number (starts with 6, 7, 8 or 9).")
            if body.get("purpose") == "verify" and not signed_in:
                return need_auth()
            return Result(204)
        if method == "POST" and p == "/auth/whatsapp/verify":
            if body.get("code") != "123456":
                return Result(400, {"detail": "That code is wrong. Check WhatsApp and try again."})
            if body.get("purpose") == "verify":
                return need_auth() or Result(200, {"mobile": body.get("mobile")})
            return Result(200, self.wa_session(body.get("mobile")))
        if method == "POST" and p == "/auth/session/refresh":
            if body.get("refresh_token") != "e2e-refresh-customer-000000":
                return Result(401, {"detail": "Please sign in again."})
            return Result(200, self.wa_session("9876543210"))
        if method == "POST" and p == "/auth/session/logout":
            return Result(204)
        if method == "GET" and p == "/locations/search":
            return Result(200, self.data["places"])
        if method == "GET" and (m := re.fullmatch(r"/locations/(\d+)", p)):
            return Result(200, [place for place in self.data["places"] if place["pincode"] == m.group(1)])

        if method == "GET" and re.fullmatch(r"/offers/(posters|offer-images|video-covers|menu)/[^/]+", p):
            return image
        if method == "POST" and (p == "/offers/events" or re.fullmatch(r"/offers/shops/[^/]+/events", p)
                                 or re.fullmatch(r"/offers/videos/[^/]+/(play|share)", p)):
            return Result(204)

        if method == "POST" and p == "/offers/bot":
            return Result(200, self.bot_reply(str(body.get("text") or ""), body.get("pincode")))
        if method == "GET" and p == "/offers/config":
            return Result(200, self.config)
        if method == "GET" and p == "/offers":
            near = query.get("near")
            if near and not PIN.match(near):
                return validation("near must be a PIN code")
            q = (query.get("q") or "").lower()
            category = query.get("category")
            items = [offer for offer in self.offers
                     if (not category or self.shops[offer["shopKey"]]["category"] == category)
                     and (not q or q in f"{offer['title']} {offer['details']} {offer['shop']['name']}".lower())]
            now = datetime.now(timezone.utc)
            if query.get("tab") == "ending":
                items = [o for o in items if datetime.fromisoformat(o["ends_at"].replace("Z", "+00:00")) - now < timedelta(days=3)]
            if query.get("tab") == "festival":
                items = [o for o in items if o["festival"]]
            deal = query.get("deal")
            if deal and deal not in ("bogo", "b2g1", "buy_get", "percent", "flat", "combo", "free_gift", "special_price"):
                return validation("Unknown deal type")
            if deal:
                items = [o for o in items if o.get("deal_type") == deal]
            min_discount = int(query.get("min_discount") or 0)
            if min_discount:
                items = [o for o in items if (o.get("discount_pct") or 0) >= min_discount]
            page, size = int(query.get("page") or 1), int(query.get("page_size") or 12)
            results = [{**self.card(o), "like_count": self.like_count(o)} for o in items[(page - 1) * size:page * size]]
            return Result(200, {"results": results, "total": len(items), "page": page, "page_size": size})
        if method == "GET" and p == "/offers/spotlight":
            return Result(200, {"results": [{**self.card(self.offers[0]), "sponsored": True}]})
        if method == "GET" and p == "/offers/videos":
            return Result(200, {"results": self.videos, "total": len(self.videos), "page": 1, "page_size": 12})
        if method == "GET" and (m := re.fullmatch(r"/offers/videos/([^/]+)", p)):
            video = next((v for v in self.videos if v["id"] == m.group(1)), None)
            return Result(200, video) if video else not_found("Video not found")
        if method == "GET" and (m := re.fullmatch(r"/offers/o/([^/]+)", p)):
            if not SLUG.match(m.group(1)):
                return validation("bad slug")
            offer = next((o for o in self.offers if o["slug"] == m.group(1)), None)
            if not offer:
                return not_found("This offer has ended or was removed.")
            return Result(200, {**self.card(offer), "shop_detail": self.public_shop(offer["shopKey"])})
        if method == "GET" and p == "/offers/shops":
            q = (query.get("q") or "").lower()
            category = query.get("category")
            min_rating = float(query.get("min_rating") or 0)
            items = [self.public_shop(key) for key, shop in self.shops.items()
                     if (not category or shop["category"] == category) and (not q or q in shop["name"].lower())
                     and (not min_rating or (shop.get("rating") or 0) >= min_rating)]
            return Result(200, {"results": items, "total": len(items), "page": 1, "page_size": int(query.get("page_size") or 12)})
        if method == "GET" and (m := re.fullmatch(r"/offers/shops/([^/]+)", p)):
            key = next((k for k, shop in self.shops.items() if shop["slug"] == m.group(1)), None)
            if not key:
                return not_found("Shop not found")
            return Result(200, {**self.public_shop(key), "offers": [self.card(o) for o in self.offers if o["shopKey"] == key],
                                "menu": self.data["menu"] if key == "anbu" else [],
                                "videos": [v for v in self.videos if v["shop"]["slug"] == m.group(1)], "loyalty": None})
        if method == "GET" and (m := re.fullmatch(r"/offers/qr/([^/]+)", p)):
            qr = {k: v for k, v in self.data["qr"].items() if k != "shopKey"}
            shop = self.shops[self.data["qr"]["shopKey"]]
            if m.group(1) != shop["slug"]:
                return not_found("This QR code is not active.")
            return Result(200, {**brief(shop), **pick(shop, ["about", "phone", "whatsapp", "address", "maps_url", "order_url"]),
                                "menu": self.data["menu"], "offer_count": self.public_shop(self.data["qr"]["shopKey"])["offer_count"], **qr})
        if method == "POST" and re.fullmatch(r"/offers/qr/[^/]+/reviews", p):
            rating = body.get("rating")
            if not isinstance(rating, int) or isinstance(rating, bool) or not 1 <= rating <= 5:
                return validation("rating must be 1-5")
            if body.get("mobile") and not re.fullmatch(r"[6-9]\d{9}", re.sub(r"^(\+?91|0)", "", str(body["mobile"]))):
                return validation("Enter a valid 10-digit mobile number.")
            return Result(201, {"ok": True, "google_review_url": None, "draw_entered": False, "bill_no": None,
                                "draw_ends_at": None, "contact_saved": bool(body.get("mobile") and body.get("consent"))})

        # ---------- signed-in visitors ----------
        if method == "GET" and p == "/offers/votes":
            if denied := need_auth():
                return denied
            user = self.users[role]["id"]
            ids = [i for i in (query.get("ids") or "").split(",") if i]
            return Result(200, {i: self.votes[f"{user}:{i}"] for i in ids if self.votes.get(f"{user}:{i}")})
        if method == "PUT" and (m := re.fullmatch(r"/offers/([^/]+)/vote", p)):
            if denied := need_auth():
                return denied
            if not UUID.match(m.group(1)):
                return validation("bad id")
            if body.get("value") not in (-1, 0, 1) or isinstance(body.get("value"), bool):
                return validation("value must be -1, 0 or 1")
            offer = next((o for o in self.offers if o["id"] == m.group(1)), None)
            if not offer:
                return not_found("This offer has ended or was removed.")
            self.votes[f"{self.users[role]['id']}:{offer['id']}"] = body["value"]
            return Result(200, {"value": body["value"], "like_count": self.like_count(offer)})
        if method == "POST" and re.fullmatch(r"/offers/[^/]+/report", p):
            if denied := need_auth():
                return denied
            return Result(204) if body.get("reason") in REASONS else validation("bad reason")
        if method == "GET" and p == "/offers/video-likes":
            return need_auth() or Result(200, [])
        if method == "PUT" and re.fullmatch(r"/offers/videos/[^/]+/like", p):
            return need_auth() or Result(200, {"liked": bool(body.get("liked")), "like_count": 5})
        if method == "PUT" and p == "/offers/member":
            return need_auth() or Result(200, {"phone": body.get("phone")})
        if method == "GET" and p == "/offers/loyalty/cards":
            return need_auth() or Result(200, [])

        # ---------- shop owners and admins ----------
        if p.startswith("/offers/owner"):
            if denied := need_auth():
                return denied
            shops = self.owner_shops[role]
            is_admin = role == "admin"
            find = lambda shop_id: next((s for s in shops if s["id"] == shop_id), None)  # noqa: E731
            if method == "GET" and p == "/offers/owner":
                q = (query.get("q") or "").lower()
                items = [s for s in shops if q in " ".join(str(s.get(k) or "") for k in ("name", "owner_email", "phone", "pincode", "slug")).lower()] if q else shops
                return Result(200, {"shops": items, "pricing": self.config, "member_phone": None, "is_admin": is_admin, "claimed": 0})
            if method == "POST" and p == "/offers/owner/shops":
                if len(str(body.get("name") or "").strip()) < 2:
                    return validation("Shop name is too short")
                if not MOBILE.match(re.sub(r"[\s-]", "", str(body.get("phone") or ""))):
                    return validation("Enter a valid phone number")
                if len(str(body.get("address") or "").strip()) < 4:
                    return validation("Address is too short")
                if not PIN.match(body.get("pincode") or ""):
                    return validation("PIN code must be 6 digits")
                shop_id = self.new_id()
                shop = {**copy.deepcopy(self.data["ownerShopExtras"]), **body, "id": shop_id, "slug": f"newshop{self._counter}",
                        "status": "active", "admin_note": None, "owner_email": body.get("owner_email") if is_admin else None,
                        "claimed": (not is_admin) or not body.get("owner_email"), "ever_paid": False, "free_used": 0,
                        "free_left": self.config["free_publishes"], "free_running": False, "view_count": 0, "call_count": 0,
                        "whatsapp_count": 0, "maps_count": 0, "share_count": 0, "scan_count": 0, "menu_allowed": False,
                        "offers": [], "menu": [], "videos": [], "packs": []}
                shops.append(shop)
                return Result(201, shop)
            if method == "PUT" and (m := re.fullmatch(r"/offers/owner/shops/([^/]+)", p)):
                shop = find(m.group(1))
                if not shop:
                    return not_found("Shop not found")
                shop.update({**body, "id": shop["id"], "slug": shop["slug"]})
                return Result(200, shop)
            if method == "GET" and (m := re.fullmatch(r"/offers/owner/shops/([^/]+)/analytics", p)):
                if not find(m.group(1)):
                    return not_found("Shop not found")
                days = int(query.get("days") or 30) if str(query.get("days") or "30").isdigit() else 0
                if days not in (7, 30, 90):
                    return validation("days must be 7, 30 or 90")
                return Result(200, {**copy.deepcopy(self.data["shopAnalytics"]), "days": days})
            if method == "PUT" and (m := re.fullmatch(r"/offers/owner/offers/([^/]+)/today", p)):
                shop = next((s for s in shops if any(o["id"] == m.group(1) for o in s["offers"])), None)
                if not shop:
                    return not_found("Offer not found")
                offer = next(o for o in shop["offers"] if o["id"] == m.group(1))
                offer["live_state"] = "live" if body.get("status") == "live" else body.get("status")
                return Result(200, shop)
            if method == "POST" and (m := re.fullmatch(r"/offers/owner/shops/([^/]+)/packs/grant", p)):
                if not is_admin:
                    return Result(403, {"detail": "Only RightConnect admins can do this."})
                shop = find(m.group(1))
                if not shop:
                    return not_found("Shop not found")
                amount = body.get("amount_paise")
                if not isinstance(amount, int) or amount < 0:
                    return validation("amount_paise must be 0 or more")
                days = body.get("days") or self.config["pack_days"]
                slots = body.get("slots") if body.get("slots") is not None else self.config["pack_posters"]
                now = datetime.now(timezone.utc)
                shop["packs"].append({"id": self.new_id(), "kind": body.get("kind") or "posters", "source": "admin",
                                      "video_slots": body.get("video_slots") if body.get("video_slots") is not None else self.config["pack_videos"],
                                      "note": body.get("note") or None, "slots": slots, "used": 0, "days": days, "amount_paise": amount,
                                      "paid_at": iso(now), "expires_at": iso(now + timedelta(days=days)), "offer_id": None})
                shop["free_slots"] += slots
                shop["ever_paid"] = True
                return Result(201, shop)
        return None
