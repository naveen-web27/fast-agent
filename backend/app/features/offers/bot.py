"""RightOffers chatbot rules (standard library only): understand a message, check Meta's webhook signature and write the
replies. One engine for the WhatsApp number (webhook) and the chat panel on the website/app. English only for now.

A message becomes an Intent:
  help    - "hi", "menu", unknown text without a usable word
  offers  - a PIN code, area name, product or deal words: "636101", "biryani", "buy 1 get 1 near 636101", "50% off"
  shop    - "menu Anbu Bakery", "shop anbu"
  stats   - "stats" (WhatsApp only: the shop whose phone/WhatsApp is the sender)
  optin   - "send me offers" (WhatsApp only: consent for offer messages, used once marketing is switched on)
  optout  - "stop"
"""
from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass, field

from app.features.offers import rules

MAX_TEXT = 300
OFFERS_PER_REPLY = 5
SUPPORT_PHONE = "63825 95243"
# Reply-button ids (WhatsApp interactive buttons and the web panel use the same ones).
BUTTONS = {
    "offers": "🔥 Offers near me",
    "deals": "🏷️ Best deals",
    "shops": "🏪 Find a shop",
    "optin": "🔔 Send me offers",
    "help": "❓ Help",
}
_GREETING = re.compile(r"^(hi+|hii+|hello+|hey+|helo|start|menu|help|vanakkam|வணக்கம்|hai|hlo|ok|okay|thanks|thank you)[\s!.]*$")
_OPT_OUT = re.compile(r"^(stop|unsubscribe|stop offers|stop promotions|stop messages|no more|cancel)[\s!.]*$")
_OPT_IN = re.compile(r"\b(send me offers|subscribe|notify me|offer alerts?|alerts on|yes send)\b")
_STATS = re.compile(r"^(my\s+)?(stats|statistics|analytics|report|views)[\s!.]*$")
_SHOP = re.compile(r"^(menu|shop|store)\s+(?:of\s+|for\s+)?(.{2,60})$")
_PIN = re.compile(r"(?<!\d)([1-9]\d{5})(?!\d)")
STOPWORDS = {"offer", "offers", "deal", "deals", "near", "me", "in", "at", "show", "any", "today", "the", "for", "a", "an",
             "of", "on", "with", "best", "good", "cheap", "please", "pls", "plz", "want", "need", "find", "shops", "shop",
             "around", "nearby", "my", "area", "discount", "discounts", "sale", "sales", "is", "are", "there", "what",
             "where", "get", "and", "or", "off", "free", "buy", "percent", "flat", "rs", "₹", "%", "upto", "up", "to"}


@dataclass
class Intent:
    kind: str
    pincode: str | None = None
    words: str | None = None
    deal: str | None = None
    min_pct: int | None = None
    shop: str | None = None


@dataclass
class Reply:
    """What to send back. `offers` are plain dicts (title, shop, area, deal, ends, url) so both channels can format them."""
    text: str
    buttons: list[str] = field(default_factory=list)
    offers: list[dict] = field(default_factory=list)
    links: list[tuple[str, str]] = field(default_factory=list)


def normalize(text: str | None) -> str:
    return " ".join((text or "").strip().lower().split())[:MAX_TEXT]


def parse(text: str | None) -> Intent:
    """Reads one customer message (or a reply-button id)."""
    message = normalize(text)
    if message in BUTTONS:
        return Intent({"offers": "offers", "deals": "offers", "shops": "shop", "optin": "optin", "help": "help"}[message],
                      min_pct=25 if message == "deals" else None)
    if not message or _GREETING.match(message):
        return Intent("help")
    if _OPT_OUT.match(message):
        return Intent("optout")
    if _OPT_IN.search(message):
        return Intent("optin")
    if _STATS.match(message):
        return Intent("stats")
    if shop := _SHOP.match(message):
        return Intent("shop", shop=shop.group(2).strip(" ?.!"))
    pin = _PIN.search(message)
    deal, pct = rules.detect_deal(message)
    if deal == "percent":
        deal, pct = None, pct
    elif deal in ("flat", "special_price", "free_gift", "combo", "bogo", "b2g1", "buy_get"):
        pct = None
    rest = _PIN.sub(" ", message)
    rest = re.sub(r"\d+\s*%|\b\d+\s*(?:percent|rs|₹)\b|₹\s*\d+|\bbuy\s*\d+\s*get\s*\d+\b|\bb\dg\d\b|\bbogo\b|\bcombo\b|\d\s*\+\s*\d", " ", rest)
    words = " ".join(word for word in re.split(r"[^\w&'-]+", rest) if word and word not in STOPWORDS and not word.isdigit())
    return Intent("offers", pincode=pin.group(1) if pin else None, words=words[:40] or None, deal=deal, min_pct=pct)


def signature_ok(app_secret: str, body: bytes, header: str | None) -> bool:
    """Meta signs each webhook call: X-Hub-Signature-256 = "sha256=" + HMAC-SHA256(app secret, raw body)."""
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256=").strip())


def inbound_messages(payload: dict, phone_number_id: str) -> list[dict]:
    """Customer messages to our number from a webhook payload: [{id, mobile, text}]. Status updates, other numbers and
    non-Indian senders are skipped. Button and list replies give their id as text."""
    found = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            if change.get("field") != "messages" or str((value.get("metadata") or {}).get("phone_number_id")) != str(phone_number_id):
                continue
            for message in value.get("messages") or []:
                sender = re.sub(r"\D", "", str(message.get("from") or ""))
                if not re.fullmatch(r"91[6-9]\d{9}", sender) or not message.get("id"):
                    continue
                kind = message.get("type")
                if kind == "text":
                    text = (message.get("text") or {}).get("body") or ""
                elif kind == "interactive":
                    interactive = message.get("interactive") or {}
                    text = (interactive.get("button_reply") or interactive.get("list_reply") or {}).get("id") or ""
                elif kind == "button":
                    text = (message.get("button") or {}).get("payload") or (message.get("button") or {}).get("text") or ""
                else:
                    text = ""
                found.append({"id": str(message["id"])[:128], "mobile": sender[2:], "text": text[:MAX_TEXT], "kind": kind})
    return found


def phone_ids(payload: dict) -> set[str]:
    """The phone_number_ids a webhook payload is about (to explain in the logs why messages were ignored)."""
    return {str((change.get("value") or {}).get("metadata", {}).get("phone_number_id"))
            for entry in payload.get("entry") or [] for change in entry.get("changes") or []
            if (change.get("value") or {}).get("metadata")}


# ---------- replies ----------


def help_reply(area: str | None = None, whatsapp: bool = True) -> Reply:
    near = f"\nYour area: {area}." if area else ""
    text = ("👋 Welcome to *RightOffers* — today's offers from shops near you.\n\n"
            "Send me:\n"
            "• your *PIN code* or *area* (e.g. 636101 or Idappadi)\n"
            "• what you want (e.g. *biryani*, *saree*, *mobile*)\n"
            "• a deal (e.g. *buy 1 get 1*, *50% off*, *combo*)\n"
            "• *menu <shop name>* to see a shop's menu"
            + ("\n• *send me offers* to get new offers near you" if whatsapp else "")
            + f"{near}\n\nNeed a person? Call or WhatsApp {SUPPORT_PHONE}.")
    return Reply(text, buttons=["offers", "deals", "optin" if whatsapp else "shops"])


def deal_name(deal: str | None, pct: int | None) -> str:
    names = {"bogo": "Buy 1 Get 1", "b2g1": "Buy 2 Get 1", "buy_get": "Buy more, get free", "percent": "% off",
             "flat": "Flat ₹ off", "combo": "Combo", "free_gift": "Free gift", "special_price": "Special price"}
    if deal == "percent" and pct:
        return f"{pct}% off"
    return names.get(deal or "", "")


def offers_reply(offers: list[dict], where: str | None, what: str | None, whatsapp: bool = True) -> Reply:
    """`offers`: [{title, shop, area, deal, deal_auto, ends, url}] nearest first."""
    label = " ".join(part for part in [what, f"near {where}" if where else None] if part)
    joiner = " " if label.startswith("near ") else " for "
    if not offers:
        tip = "Send another area or PIN code, or try a different word." if where else "Send your PIN code or area so I can look near you."
        return Reply(f"😕 No live offers found{(joiner + label) if label else ''} right now.\n{tip}",
                     buttons=["offers", "deals", "help"])
    lines = [f"🔥 *Top offers{(joiner + label) if label else ''}*", ""]
    for number, offer in enumerate(offers[:OFFERS_PER_REPLY], 1):
        deal = f"{offer['deal']}{' (auto)' if offer.get('deal_auto') else ''} · " if offer.get("deal") else ""
        lines.append(f"{number}. {deal}*{offer['title']}*\n   🏪 {offer['shop']} · 📍 {offer['area']} · ⏳ {offer['ends']}"
                     + (f"\n   {offer['url']}" if whatsapp else ""))
    if any(offer.get("deal_auto") for offer in offers):
        lines += ["", "(auto) = deal type guessed from the offer text; please confirm with the shop."]
    if not where:
        lines += ["", "📍 Send your PIN code to see offers near you first."]
    return Reply("\n".join(lines), buttons=["deals", "shops", "help"], offers=offers[:OFFERS_PER_REPLY])


def shops_reply(shops: list[dict], name: str | None) -> Reply:
    """`shops`: [{name, area, url, menu_url, rating}]."""
    if not name:
        return Reply("🏪 Send *menu* and the shop name, e.g. *menu Anbu Bakery*.", buttons=["offers", "help"])
    if not shops:
        return Reply(f"😕 I couldn't find a shop called “{name}”. Check the spelling or send part of the name.",
                     buttons=["offers", "help"])
    lines = ["🏪 *Shops found*", ""]
    links = []
    for shop in shops:
        stars = f" · ★ {shop['rating']}" if shop.get("rating") else ""
        lines.append(f"*{shop['name']}* · 📍 {shop['area']}{stars}\n   Menu & offers: {shop['url']}")
        links.append((shop["name"], shop["url"]))
    return Reply("\n".join(lines), buttons=["offers", "help"], links=links)


def stats_reply(shops: list[dict]) -> Reply:
    """`shops`: [{name, today: {views, opens, calls, whatsapp, maps}, total_views}] for shops with the sender's number."""
    if not shops:
        return Reply("📊 Stats are for shop owners. Send this from your shop's phone or WhatsApp number (the one on your "
                     "RightOffers shop), or open *Shop owners → 📊 Analytics* on the website.", buttons=["help"])
    lines = ["📊 *Today so far* (India time)", ""]
    for shop in shops:
        today = shop["today"]
        lines.append(f"*{shop['name']}*\n   👁 {today.get('views', 0)} offer views · 👆 {today.get('opens', 0)} opened\n"
                     f"   📞 {today.get('calls', 0)} calls · 💬 {today.get('whatsapp', 0)} WhatsApp · 🧭 {today.get('maps', 0)} directions")
    lines += ["", "More in *Shop owners → 📊 Analytics* on the website."]
    return Reply("\n".join(lines), buttons=["offers", "help"])


def optin_reply(area: str | None) -> Reply:
    where = f" near {area}" if area else ""
    tip = "" if area else "\n📍 Send your PIN code so the offers are from your area."
    return Reply(f"🔔 Done! We'll send you new offers{where} on WhatsApp (about once a week). Reply *STOP* any time to stop.{tip}",
                 buttons=["offers", "help"])


def optout_reply() -> Reply:
    return Reply("✅ You won't get offer messages from RightOffers any more. You can still message us any time to find offers.",
                 buttons=["help"])


def whatsapp_messages(to: str, reply: Reply) -> list[dict]:
    """Cloud API bodies for a reply: interactive reply buttons (up to 3, titles ≤ 20 characters) when there are any,
    else plain text. Text over the 1024-character button limit goes as text, then the buttons separately."""
    buttons = [{"type": "reply", "reply": {"id": key, "title": BUTTONS[key][:20]}} for key in reply.buttons[:3] if key in BUTTONS]
    base = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to}
    if not buttons:
        return [{**base, "type": "text", "text": {"body": reply.text[:4096], "preview_url": True}}]
    if len(reply.text) <= 1024:
        return [{**base, "type": "interactive", "interactive": {"type": "button", "body": {"text": reply.text},
                                                                 "action": {"buttons": buttons}}}]
    return [{**base, "type": "text", "text": {"body": reply.text[:4096], "preview_url": True}},
            {**base, "type": "interactive", "interactive": {"type": "button", "body": {"text": "What next?"},
                                                             "action": {"buttons": buttons}}}]
