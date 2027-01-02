"""Namma Ooru Offers rules with no web or database dependencies: validation, abuse-word filter, dates, slots and images.

Kept standard-library only so tests can load this file directly.
"""
from __future__ import annotations

import base64
import binascii
import random
import re
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlsplit

IST = timezone(timedelta(hours=5, minutes=30))

CATEGORIES = (
    "food", "bakery", "grocery", "textiles", "fashion", "jewellery", "mobile", "electronics", "home",
    "beauty", "health", "education", "auto", "hardware", "services", "other",
)
FESTIVALS = (
    "pongal", "tamil_new_year", "aadi", "vinayagar", "ayudha_pooja", "diwali", "christmas", "ramzan", "new_year", "other",
)
# Product types per shop category (migration 048): suggested tags in the owner's offer form and the feed's second chip
# row. Each type also matches offers that only mention one of its words (older offers have no tags). The frontend keeps
# the same keys and order in PRODUCT_TYPES (frontend/assets/offers.js).
PRODUCT_TYPES: dict[str, dict[str, tuple[str, ...]]] = {
    "food": {"biryani": ("biryani", "briyani", "biriyani"), "chicken": ("chicken",), "grill": ("grill", "bbq", "barbecue", "tandoori"),
             "shawarma": ("shawarma",), "pizza": ("pizza",), "burger": ("burger",), "parotta": ("parotta", "porotta", "barotta"),
             "meals": ("meals", "thali", "lunch"), "tiffin": ("tiffin", "dosa", "idli", "idly"), "seafood": ("seafood", "fish", "prawn"),
             "juice": ("juice", "shake", "mojito"), "ice cream": ("ice cream", "icecream", "falooda")},
    "bakery": {"cake": ("cake",), "sweets": ("sweet", "mithai", "laddu"), "snacks": ("snack", "puff", "samosa", "chips"),
               "bread": ("bread", "bun"), "cookies": ("cookie", "biscuit"), "coffee": ("coffee",)},
    "grocery": {"rice": ("rice",), "oil": ("oil", "oils"), "dal": ("dal", "pulses", "paruppu"), "vegetables": ("vegetable", "veggies"),
                "fruits": ("fruit",), "dairy": ("milk", "curd", "ghee", "paneer", "butter"), "masala": ("masala", "spice")},
    "textiles": {"sarees": ("saree", "sari"), "silk": ("silk",), "cotton": ("cotton",), "churidar": ("churidar", "salwar", "dress material"),
                 "dhoti": ("dhoti", "veshti", "vesti"), "kids wear": ("kids", "baby"), "bedsheets": ("bedsheet", "bed sheet", "towel")},
    "fashion": {"footwear": ("footwear", "shoe", "sandal", "chappal", "slipper"), "shirts": ("shirt", "tshirt"),
                "jeans": ("jeans", "denim", "trouser"), "kurtis": ("kurti", "kurta"), "kids wear": ("kids", "baby"),
                "bags": ("bag", "handbag", "wallet"), "watches": ("watches", "wristwatch")},
    "jewellery": {"gold": ("gold",), "silver": ("silver",), "diamond": ("diamond",), "bridal": ("bridal", "wedding"),
                  "chains": ("chain", "necklace"), "earrings": ("earring", "jhumka", "stud"), "bangles": ("bangle", "bracelet")},
    "mobile": {"smartphones": ("smartphone", "phone", "mobile"), "iphone": ("iphone",), "accessories": ("accessor", "charger", "earphone", "earbud", "tempered"),
               "repair": ("repair", "screen replacement"), "recharge": ("recharge", "sim")},
    "electronics": {"tv": ("tv", "television"), "ac": ("ac", "air conditioner"), "fridge": ("fridge", "refrigerator"),
                    "washing machine": ("washing machine", "washer"), "laptop": ("laptop", "computer"),
                    "appliances": ("appliance", "mixer", "grinder", "oven", "induction")},
    "home": {"furniture": ("furniture", "sofa", "cot", "dining table"), "kitchenware": ("kitchen", "cookware", "vessel", "cooker", "utensil"),
             "decor": ("decor", "curtain", "lamp"), "mattress": ("mattress", "pillow")},
    "beauty": {"haircut": ("haircut", "hair cut", "hair"), "facial": ("facial", "cleanup"), "makeup": ("makeup", "bridal"),
               "spa": ("spa", "massage"), "cosmetics": ("cosmetic", "lipstick", "perfume"), "mehendi": ("mehendi", "mehndi", "henna")},
    "health": {"medicines": ("medicine", "pharmacy"), "checkup": ("checkup", "check-up", "health check", "scan", "lab"),
               "dental": ("dental", "teeth", "tooth"), "eye care": ("eye", "spectacle", "glasses", "lens"),
               "gym": ("gym", "fitness", "yoga"), "ayurveda": ("ayurved", "siddha", "herbal")},
    "education": {"tuition": ("tuition", "coaching"), "computer course": ("computer", "coding", "programming", "tally"),
                  "spoken english": ("spoken english",), "music": ("music", "keyboard", "guitar", "veena"),
                  "dance": ("dance", "bharatanatyam"), "exams": ("neet", "jee", "tnpsc", "upsc", "exam")},
    "auto": {"bike": ("bike", "two wheeler", "scooter", "motorcycle"), "car": ("car", "cars"), "tyres": ("tyre", "tire"),
             "car wash": ("wash", "detailing", "polish"), "spares": ("spare", "parts"), "helmets": ("helmet",)},
    "hardware": {"paints": ("paint",), "electricals": ("electrical", "wire", "switch", "fan", "bulb"),
                 "plumbing": ("plumbing", "pipe", "sanitary"), "tools": ("tool", "drill"), "tiles": ("tile", "granite", "marble"),
                 "cement": ("cement", "steel")},
    "services": {"repair": ("repair",), "cleaning": ("cleaning", "pest control"), "tailoring": ("tailor", "stitching", "alteration"),
                 "laundry": ("laundry", "dry clean", "ironing"), "photography": ("photo", "studio"), "travel": ("travel", "tour", "taxi", "cab"),
                 "printing": ("print", "xerox", "flex"), "events": ("event", "catering", "decoration")},
    "other": {},
}
MAX_OFFER_TAGS = 8
# "First N customers" offers (migration 049): the owner records each customer's mobile (email optional) as they get it.
# 'visit' = first to come to the shop; 'whatsapp' = customers book a spot on WhatsApp.
REDEEM_MODES = ("visit", "whatsapp")
MAX_REDEEM_LIMIT = 10_000
REDEEM_PAGE_SIZE = 50
REPORT_REASONS = ("adult", "abusive", "fake", "wrong_info", "other")
EVENT_KINDS = ("view", "share", "click")
SHOP_EVENT_KINDS = ("view", "call", "whatsapp", "maps", "share", "order")

MAX_SHOPS_PER_OWNER = 5
# Swipe images per offer card (the first one is the poster itself).
MAX_OFFER_IMAGES = 3
MAX_POSTER_BYTES = 450_000
MAX_THUMB_BYTES = 90_000
MAX_MENU_IMAGE_BYTES = 300_000
MAX_MENU_PDF_BYTES = 2_000_000
MAX_MENU_IMAGES = 6
# Ended posters stay on the owner's dashboard this long (for stats and "run again"), then are deleted.
ENDED_KEEP_DAYS = 7
# Table QR reviews: one per device per shop within this many hours; kept this many days.
REVIEW_REPEAT_HOURS = 20
REVIEW_KEEP_DAYS = 365
REVIEW_PAGE_SIZE = 20
# Lucky draw: longest draw, the shortest review that can enter it, and how long a picked winner is shown on the QR page.
# Entries come only from the review form (rating + review + bill + mobile), one per mobile and one per bill in a draw.
MAX_DRAW_DAYS = 60
DRAW_REVIEW_MIN_CHARS = 10
# Customer list (mobiles left with consent on the review form): page size, CSV export cap, kept 2 years after the last visit.
CONTACT_PAGE_SIZE = 100
CONTACT_EXPORT_MAX = 5000
CONTACT_KEEP_DAYS = 730
DRAW_KEEP_DAYS = 90
WINNER_SHOW_DAYS = 7
DRAW_ENTRY_PAGE_SIZE = 50
# Loyalty card: per visit (+1 each) or per spend (+bill rupees); 1-3 rewards. Each earn counts for LOYALTY_EXPIRY_DAYS
# (6 months); a reward given uses the oldest first. Owners may undo an entry for LOYALTY_UNDO_HOURS. Kept 2 years.
LOYALTY_MODES = ("visits", "spend")
LOYALTY_MAX_TIERS = 3
LOYALTY_NEED_RANGE = {"visits": (2, 50), "spend": (100, 100_000)}
LOYALTY_MAX_BILL = 200_000
LOYALTY_EXPIRY_DAYS = 183
LOYALTY_UNDO_HOURS = 24
LOYALTY_PAGE_SIZE = 30
LOYALTY_RECENT = 8
LOYALTY_MONTHS = 6
LOYALTY_KEEP_DAYS = 730
TREND_WINDOW_HOURS = 72
ENDING_SOON_DAYS = 3

IMAGE_SIGNATURES = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG\r\n\x1a\n", "image/png"))
SLUG_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"

# Matched at the start of a word so suffixes ("...ing") are caught. A trailing space means "whole word only".
LATIN_BLOCKED = (
    "fuck", "fuk ", "shit", "bitch", "bastard", "asshole", "motherf", "cunt", "dickhead", "pussy", "slut", "whore",
    "porn", "xxx ", "nude", "sexy", "sex ", "boobs", "escort",
    "punda", "thevidiya", "thevdiya", "thevudiya", "ommala", "otha ", "oombu", "koothi", "baadu ", "sootha",
    "chutiya", "chutiye", "madarchod", "bhenchod", "behenchod", "randi ", "gaandu",
)
# Tamil script: matched anywhere, because Tamil words take suffixes and spacing varies.
TAMIL_BLOCKED = ("புண்டை", "ஓத்தா", "ஓம்மால", "தேவடியா", "தேவுடியா", "சுன்னி", "கூதி", "ஊம்பு")
# Ordinary words that would otherwise trip the filter after repeated letters are collapsed.
ALLOWED = ("shiitake", "essex", "sussex", "middlesex", "scunthorpe")
LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})


class RuleError(ValueError):
    """Input that breaks an Namma Ooru Offers rule; the message is shown to the user."""


def new_slug(length: int = 10) -> str:
    return "".join(secrets.choice(SLUG_ALPHABET) for _ in range(length))


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    for word in ALLOWED:
        text = text.replace(word, " ")
    text = text.translate(LEET)
    # "f.u.c.k" / "f u c k": join single letters separated by spaces or punctuation.
    return re.sub(r"(?<=\b\w)[\s._\-*]+(?=\w\b)", "", text)


def blocked_word(text: str, extra: str | tuple[str, ...] = ()) -> str | None:
    """The first abusive/adult word found in the text, or None."""
    if not text:
        return None
    if isinstance(extra, str):
        extra = tuple(word.strip().lower() for word in extra.split(",") if word.strip())
    plain = f" {_normalize(text)} "
    collapsed = re.sub(r"([a-z])\1+", r"\1", plain)
    for word in (*LATIN_BLOCKED, *extra):
        stem = word.strip()
        pattern = rf"(?<![a-z]){re.escape(stem)}" + (r"(?![a-z])" if word.endswith(" ") else "")
        if re.search(pattern, plain) or re.search(pattern, collapsed):
            return stem
    for word in TAMIL_BLOCKED:
        if word in plain:
            return word
    return None


def check_text(extra_words: str, *values: str | None) -> None:
    for value in values:
        if blocked_word(value or "", extra_words):
            raise RuleError("Please remove abusive or adult words from the text.")


def phone_number(value: str | None, *, mobile: bool = False, required: bool = True) -> str | None:
    """Indian phone as 10 digits. Accepts +91 / 0 prefixes and spaces. Mobile numbers start with 6-9."""
    digits = re.sub(r"\D", "", value or "")
    if not digits:
        if required:
            raise RuleError("Enter a 10-digit phone number.")
        return None
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] == "0" or (mobile and digits[0] not in "6789"):
        raise RuleError("Enter a valid 10-digit mobile number." if mobile else "Enter a valid 10-digit phone number.")
    return digits


GOOGLE_MAPS_HOSTS = ("maps.app.goo.gl", "maps.google.com", "goo.gl", "google.com", "www.google.com", "g.co")


def https_url(value: str | None, *, maps: bool = False) -> str | None:
    """A plain https link (no credentials, ports or spaces); map links must be Google Maps."""
    value = (value or "").strip()
    if not value:
        return None
    if "://" not in value:
        value = f"https://{value}"
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as exc:
        raise RuleError("Enter a valid https link.") from exc
    host = (parts.hostname or "").lower()
    if (parts.scheme != "https" or parts.username or parts.password or port is not None or "." not in host
            or re.search(r"[\s\\<>\"'\x00-\x1f\x7f]", value) or len(value) > 500):
        raise RuleError("Enter a valid https link.")
    if maps:
        short = host in ("maps.app.goo.gl", "g.co") or host.startswith("maps.google.")
        long = host in ("goo.gl", "google.com", "www.google.com") and parts.path.startswith("/maps")
        if not (short or long):
            raise RuleError("Paste a Google Maps share link for the shop location.")
    return value


GOOGLE_REVIEW_HOSTS = ("g.page", "maps.app.goo.gl", "goo.gl", "g.co", "search.google.com", "www.google.com", "google.com",
                       "maps.google.com")


def google_review_url(value: str | None) -> str | None:
    """The shop's Google review / Google Business link (shown after a 4-5 star review)."""
    value = https_url(value)
    host = (urlsplit(value).hostname or "").lower() if value else ""
    if value and host not in GOOGLE_REVIEW_HOSTS and not host.startswith("maps.google."):
        raise RuleError("Paste your shop's Google review link (from Google Business Profile → Ask for reviews).")
    return value


def bill_number(value: str) -> str:
    """A shop bill / invoice number: letters, digits, '-' and '/', compared without spaces and case."""
    bill = re.sub(r"\s+", "", unicodedata.normalize("NFKC", value or "")).upper()
    if not 1 <= len(bill) <= 24 or not re.fullmatch(r"[A-Z0-9][A-Z0-9/-]*", bill):
        raise RuleError("Enter the bill number printed on your bill (letters and numbers).")
    return bill


def mask_mobile(mobile: str) -> str:
    """98•••••210: owners see entries without the full number (only the winner's is shown)."""
    return f"{mobile[:2]}•••••{mobile[-3:]}" if len(mobile) == 10 else "••••••••••"


def bill_hint(bill: str) -> str:
    """Last 3 characters of a bill, for the public winner announcement."""
    return f"••{bill[-3:]}" if len(bill) > 3 else bill


def draw_window(now: datetime, ends_on: date) -> datetime:
    """A draw ends at the end of the chosen India day: from today up to MAX_DRAW_DAYS ahead."""
    today = now.astimezone(IST).date()
    if ends_on < today:
        raise RuleError("Choose an end date from today onwards.")
    if ends_on > today + timedelta(days=MAX_DRAW_DAYS):
        raise RuleError(f"A lucky draw can run up to {MAX_DRAW_DAYS} days.")
    return end_of_day(ends_on)


def pick_winner(entry_ids: list, chooser=secrets.choice):
    """Fair random pick among eligible entries (cryptographic randomness); None when there are no entries."""
    return chooser(entry_ids) if entry_ids else None


def offers_host(host_header: str | None, allowed: set[str]) -> str | None:
    """The RightOffers domain this request came to (lower case, no port), or None for the RightConnect domain."""
    host = (host_header or "").strip().lower().rsplit(":", 1)[0].rstrip(".") if host_header else ""
    if host.startswith("[") or not host:
        return None
    return host if host in allowed else None


def qr_plan_start(now: datetime, current_until: datetime | None) -> datetime:
    """A new QR plan starts after the running one ends, so renewing early never loses days."""
    return max(now, current_until) if current_until else now


def coupon(value: str | None) -> str | None:
    value = re.sub(r"\s+", "", value or "").upper()
    if not value:
        return None
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,23}", value):
        raise RuleError("Coupon codes use letters, numbers, - or _ (2 to 24 characters).")
    return value


def _tag_char(char: str) -> bool:
    return char.isalnum() or unicodedata.category(char).startswith("M")


def tag(value: str | None) -> str | None:
    """A product-type tag in its stored form ('  #Mutton  Biryani ' -> 'mutton biryani'), or None if it is not valid.
    Letters (any script, with their vowel signs), digits, spaces, & ' -; starts and ends with a letter or digit."""
    value = re.sub(r"\s+", " ", (value or "").strip().lstrip("#").strip()).lower()
    if not 2 <= len(value) <= 24 or not value[0].isalnum() or not _tag_char(value[-1]):
        return None
    return value if all(_tag_char(char) or char in " &'-" for char in value) else None


def offer_tags(values: list[str] | None) -> list[str] | None:
    """The owner's product-type tags, cleaned and de-duplicated in order (at most MAX_OFFER_TAGS). None = keep as is."""
    if values is None:
        return None
    cleaned: list[str] = []
    for raw in values:
        if not (raw or "").strip():
            continue
        value = tag(raw)
        if value is None:
            raise RuleError("Product types use letters, numbers, spaces, - or & (2 to 24 characters each).")
        if value not in cleaned:
            cleaned.append(value)
    if len(cleaned) > MAX_OFFER_TAGS:
        raise RuleError(f"Add up to {MAX_OFFER_TAGS} product types.")
    return cleaned


def product_words(product: str) -> tuple[str, ...]:
    """Words that also count as this product type in offer text: the listed type's keywords, else the tag itself."""
    for types in PRODUCT_TYPES.values():
        if product in types:
            return types[product]
    return ()


def word_regex(word: str) -> str:
    """PostgreSQL regex (case-insensitive with ~*) matching `word` at the start of a word; words of 3 letters or fewer must
    match whole, so 'ac' does not match 'accessories'."""
    return r"\m" + re.escape(word) + (r"\M" if len(word) <= 3 else "")


def image_bytes(data: str, limit: int, label: str = "poster") -> tuple[bytes, str]:
    """Decode a base64 (or data URL) image and check its real type by signature."""
    try:
        raw = base64.b64decode(data.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise RuleError(f"The {label} could not be read. Please choose it again.") from exc
    if not raw:
        raise RuleError(f"The {label} is empty. Please choose it again.")
    if len(raw) > limit:
        raise RuleError(f"The {label} is larger than {limit // 1000} KB. Please choose a smaller image.")
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return raw, "image/webp"
    for signature, content_type in IMAGE_SIGNATURES:
        if raw.startswith(signature):
            return raw, content_type
    raise RuleError("Only JPG, PNG or WebP images are allowed.")


def pdf_bytes(raw: bytes) -> bytes:
    if not raw.startswith(b"%PDF-"):
        raise RuleError("Upload a PDF file for the menu card.")
    if len(raw) > MAX_MENU_PDF_BYTES:
        raise RuleError(f"The menu PDF is larger than {MAX_MENU_PDF_BYTES // 1_000_000} MB. Upload a smaller PDF or photos of the pages.")
    return raw


def end_of_day(day: date) -> datetime:
    """23:59:59 India time on that date, in UTC."""
    return datetime.combine(day, time(23, 59, 59), IST).astimezone(timezone.utc)


def latest_end(start: datetime, pack_expires_at: datetime, max_days: int) -> datetime:
    return min(start + timedelta(days=max_days), pack_expires_at)


def extended_end(now: datetime, pack_expires_at: datetime, max_days: int) -> datetime:
    """A paid extension starts a new run from now: up to max_days, never past the new pack."""
    return latest_end(now, pack_expires_at, max_days)


def offer_window(now: datetime, pack_expires_at: datetime, ends_on: date | None, default_days: int, max_days: int,
                 start: datetime | None = None) -> datetime:
    """When an offer ends: the chosen date (end of day, India time) or the default, never past the pack or
    `max_days` after the offer started."""
    latest = latest_end(start or now, pack_expires_at, max_days)
    if ends_on is None:
        return min(now + timedelta(days=default_days), latest)
    if ends_on < now.astimezone(IST).date():
        raise RuleError("The end date is in the past.")
    end = end_of_day(ends_on)
    if end <= latest:
        return end
    if ends_on == latest.astimezone(IST).date():
        return latest
    raise RuleError(f"This offer can run until {latest.astimezone(IST).date().isoformat()} at most. "
                    "Buy a new pack to run longer.")


@dataclass(frozen=True)
class PackSlots:
    pack_id: object
    expires_at: datetime
    slots: int
    used: int

    @property
    def free(self) -> int:
        return max(self.slots - self.used, 0)


def pick_pack(packs: list[PackSlots], now: datetime) -> PackSlots | None:
    """The live pack with a free slot that runs longest, so the new poster can stay up as long as possible."""
    open_packs = [pack for pack in packs if pack.expires_at > now and pack.free > 0]
    return max(open_packs, key=lambda pack: pack.expires_at, default=None)


def trend_weight(age_hours: float) -> float:
    """A like counts 1 when new, 0.5 after a day, 0.33 after two; nothing after the trending window."""
    if age_hours < 0 or age_hours > TREND_WINDOW_HOURS:
        return 0.0
    return 1 / (1 + age_hours / 24)


def boost_until(now: datetime, current: datetime | None, days: int) -> datetime:
    """Boosts stack: a second boost starts when the first ends."""
    start = current if current and current > now else now
    return start + timedelta(days=days)


def vote_change(previous: int | None, new: int) -> tuple[int, int]:
    """(like delta, dislike delta) when a person's vote moves from previous (None = none) to new (0 = cleared)."""
    likes = (new == 1) - (previous == 1)
    dislikes = (new == -1) - (previous == -1)
    return likes, dislikes


# ---------- free offers ----------


def free_offer(used: int, running: bool, limit: int) -> tuple[int, str | None]:
    """(free offers left, reason a new free offer can't start now or None). One free offer runs at a time."""
    left = max(limit - used, 0)
    if left == 0:
        return 0, "used"
    if running:
        return left, "running"
    return left, None


# ---------- admin-added shops, videos and the big banner ----------

MAX_VIDEO_COVER_BYTES = 150_000
MAX_BANNER_DAYS = 90
ROTATION_POOL = 15


def redeem_full(limit: int | None, count: int) -> bool:
    return limit is not None and count >= limit


def redeem_limit(limit: int | None, count: int) -> int | None:
    """A new "first N customers" limit (None = off). It cannot go below the customers already recorded."""
    if limit is not None and limit < count:
        raise RuleError(f"{count} customers already got this offer, so the limit must be {count} or more.")
    return limit


def customer_email(value: str | None) -> str | None:
    """Optional customer email: trimmed and lower-case."""
    value = (value or "").strip().lower()
    if not value:
        return None
    if len(value) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", value):
        raise RuleError("Enter a valid email address, or leave it empty.")
    return value


def owner_email(value: str | None) -> str | None:
    """Gmail/Google account email as stored for claiming: trimmed and lower-case."""
    value = (value or "").strip().lower()
    if not value:
        return None
    if len(value) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", value):
        raise RuleError("Enter the owner's Google (Gmail) email address.")
    return value


def rotation(items: list, seed: str, count: int) -> list:
    """A fair daily pick: shuffle the best few candidates with a seed (date + area), so every visitor in the same area
    sees the same banner today and a different mix tomorrow. Deterministic across processes and restarts."""
    if count <= 0:
        return []
    pool = list(items[:ROTATION_POOL])
    random.Random(seed).shuffle(pool)
    return pool[:count]


def spotlight_mix(paid: list, auto: list, seed: str, limit: int, key=lambda item: item) -> list[tuple[object, bool]]:
    """Paid banners first (in admin order), then the daily rotation; no item twice. Returns (item, sponsored)."""
    picked, seen = [], set()
    for item in paid:
        if key(item) not in seen and len(picked) < limit:
            seen.add(key(item))
            picked.append((item, True))
    rest = [item for item in auto if key(item) not in seen]
    picked += [(item, False) for item in rotation(rest, seed, limit - len(picked))]
    return picked


# ---------- daily hours and today's status (India time) ----------

TODAY_STATUSES = ("out_of_stock", "crowded", "ending_soon", "starts_at")
# What visitors see. 'live', 'crowded' and 'ending_soon' are open now; the rest are not.
# 'sold_out' = a "first N customers" offer whose N spots are all taken.
LIVE_STATES = ("live", "crowded", "ending_soon", "starts_at", "closed", "out_of_stock", "sold_out")
OPEN_STATES = ("live", "crowded", "ending_soon")
MIN_START_DELAY_MINUTES, MAX_START_DELAY_MINUTES = 5, 12 * 60


def india_now(now: datetime) -> tuple[date, time]:
    local = now.astimezone(IST)
    return local.date(), local.time().replace(tzinfo=None)


def loyalty_tiers(mode: str | None, tiers: list[tuple[int, str]]) -> list[dict]:
    """The owner's rewards, smallest first: [{"need": 1000, "reward": "Dessert"}]. need = visits or rupees."""
    if mode is None:
        return []
    if mode not in LOYALTY_MODES:
        raise RuleError("Choose per visit or per spend.")
    if not 1 <= len(tiers) <= LOYALTY_MAX_TIERS:
        raise RuleError(f"Add 1 to {LOYALTY_MAX_TIERS} rewards.")
    low, high = LOYALTY_NEED_RANGE[mode]
    cleaned = []
    for need, reward in tiers:
        reward = re.sub(r"\s+", " ", reward or "").strip()
        if not low <= need <= high:
            raise RuleError(f"Each reward needs {low} to {high} visits." if mode == "visits"
                            else f"Each reward needs ₹{low} to ₹{high:,} spent.")
        if not 3 <= len(reward) <= 80:
            raise RuleError("Write each reward, e.g. Free dessert or 10% off the next bill.")
        cleaned.append({"need": need, "reward": reward})
    cleaned.sort(key=lambda tier: tier["need"])
    if len({tier["need"] for tier in cleaned}) != len(cleaned):
        raise RuleError("Two rewards cannot need the same amount.")
    return cleaned


def loyalty_balance(entries: list[tuple[datetime, int]], now: datetime, days: int = LOYALTY_EXPIRY_DAYS) -> int:
    """What counts now: each earn (+) lasts `days`; each claim (-) uses up the oldest earns still valid at that time."""
    lots: list[list] = []
    for at, amount in sorted(entries, key=lambda entry: (entry[0], entry[1] < 0)):
        lots = [lot for lot in lots if lot[0] > at - timedelta(days=days) and lot[1] > 0]
        if amount > 0:
            lots.append([at, amount])
            continue
        need = -amount
        for lot in lots:
            used = min(lot[1], need)
            lot[1] -= used
            need -= used
            if not need:
                break
    cutoff = now - timedelta(days=days)
    return sum(remaining for at, remaining in lots if at > cutoff)


def loyalty_progress(balance: int, tiers: list[dict]) -> tuple[list[dict], dict | None, int | None]:
    """(rewards that can be given now, the next reward not yet reached, how much more it needs)."""
    ready = [tier for tier in tiers if balance >= tier["need"]]
    upcoming = next((tier for tier in tiers if balance < tier["need"]), None)
    return ready, upcoming, upcoming["need"] - balance if upcoming else None


def loyalty_months(entries: list[tuple[datetime, int]], now: datetime, months: int = LOYALTY_MONTHS) -> list[tuple[str, int]]:
    """Earned per India month for the last `months` months, oldest first: [("2026-07", 2400), ...]."""
    year, month = now.astimezone(IST).year, now.astimezone(IST).month
    keys = []
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    totals = dict.fromkeys(reversed(keys), 0)
    for at, amount in entries:
        key = at.astimezone(IST).strftime("%Y-%m")
        if amount > 0 and key in totals:
            totals[key] += amount
    return list(totals.items())


def daily_hours(open_time: time | None, close_time: time | None) -> tuple[time | None, time | None]:
    """Both empty = live all day; otherwise both are needed and the offer must close after it opens (same day)."""
    if open_time is None and close_time is None:
        return None, None
    if open_time is None or close_time is None:
        raise RuleError("Set both the opening and the closing time, or leave both empty for all day.")
    open_time, close_time = open_time.replace(second=0, microsecond=0), close_time.replace(second=0, microsecond=0)
    if close_time <= open_time:
        raise RuleError("The closing time must be later than the opening time (same day).")
    return open_time, close_time


def live_state(now: datetime, open_time: time | None, close_time: time | None, status: str | None,
               status_date: date | None, starts_at: time | None) -> tuple[str, time | None]:
    """(state, time to show). Owner statuses count only on the India date they were set, so they reset next day.

    starts_at / closed come with the time the offer opens (today / tomorrow)."""
    today, clock = india_now(now)
    override = status if status_date == today else None
    if override == "out_of_stock":
        return "out_of_stock", open_time
    if override == "starts_at" and starts_at and clock < starts_at:
        return "starts_at", starts_at
    if open_time and close_time:
        if clock < open_time:
            return "starts_at", open_time
        if clock >= close_time:
            return "closed", open_time
    if override in ("crowded", "ending_soon"):
        return override, None
    return "live", None


def start_time(now: datetime, at: time | None, in_minutes: int | None, close_time: time | None) -> time:
    """Today's 'going live at' time from a clock time or a delay; must be later today and before closing."""
    today, clock = india_now(now)
    if in_minutes is not None:
        if not MIN_START_DELAY_MINUTES <= in_minutes <= MAX_START_DELAY_MINUTES:
            raise RuleError("Choose a start between 5 minutes and 12 hours from now.")
        target = (datetime.combine(today, clock) + timedelta(minutes=in_minutes))
        if target.date() != today:
            raise RuleError("The start time must be today. Set it again tomorrow.")
        at = target.time()
    if at is None:
        raise RuleError("Choose when the offer goes live.")
    at = at.replace(second=0, microsecond=0)
    if at <= clock:
        raise RuleError("The start time has already passed today.")
    if close_time and at >= close_time:
        raise RuleError("The start time must be before today's closing time.")
    return at


# ---------- deal types (migration 053) ----------

# Owner-chosen first; otherwise detected from the offer text (marked "auto" and shown with a may-not-be-exact note).
DEAL_TYPES = ("bogo", "b2g1", "buy_get", "percent", "flat", "combo", "free_gift", "special_price")
# Effective discount for "buy X get Y free" deals, so they also appear under discount filters (Buy 1 Get 1 = 50%).
DEAL_DEFAULT_PCT = {"bogo": 50, "b2g1": 33}
MAX_DISCOUNT_PCT = 95
DISCOUNT_FILTERS = (10, 25, 50)

_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ஒன்று": 1, "ஒரு": 1, "இரண்டு": 2, "ரெண்டு": 2}
_N = r"(\d|one|two|three|four|five)"
_BUY_GET = (
    re.compile(rf"\bbuy\s*{_N}\s*(?:\+|and|&)?\s*get\s*{_N}\b"),
    re.compile(r"\bb(\d)\s*g(\d)\b"),
    re.compile(r"(?<![\d%₹.])(\d)\s*\+\s*(\d)(?![\d%])(?:\s*(?:free|offer|deal|combo|இலவசம்))?"),
    # Tamil: "1 வாங்கினால் 1 இலவசம்" (buy 1, get 1 free).
    re.compile(r"(\d|ஒன்று|ஒரு|இரண்டு|ரெண்டு)\s*(?:வாங்கினால்|வாங்கு(?:ங்கள்)?)\s*(\d|ஒன்று|ஒரு|இரண்டு|ரெண்டு)"),
)
_BOGO = re.compile(r"\bbogo\b|\bbuy\s*one\s*get\s*one\b")
_PERCENT = re.compile(r"(\d{1,2})\s*(?:%|percent\b|சதவீதம்)")
_FLAT = re.compile(r"(?:\bflat\s*(?:rs\.?|₹|inr)?\s*(\d{2,5})|(?:rs\.?|₹|inr)\s*(\d{2,5})\s*(?:off|discount|தள்ளுபடி)|\b(\d{2,5})\s*(?:rs\.?|₹|rupees)?\s*off\b)")
_COMBO = re.compile(r"\bcombo\b|காம்போ")
_FREE = re.compile(r"\bfree\b|இலவச")
_FREE_NOT_GIFT = re.compile(r"\bfree\s*(?:home\s*)?(?:delivery|shipping|parking|wifi|wi-fi|entry|consultation)\b")
_PRICE = re.compile(r"(?:\b(?:only|just|at|@|price)\s*(?:rs\.?|₹|inr)\s*\d{1,5}|(?:rs\.?|₹)\s*\d{1,5}\s*(?:only|each|per)\b|^\s*(?:rs\.?|₹)\s*\d{1,5}\s*$)")


def _count(word: str) -> int:
    return int(word) if word.isdigit() else _NUM.get(word, 0)


def deal_type(value: str | None) -> str | None:
    """An owner's deal-type choice: one of DEAL_TYPES, or None for "detect automatically"."""
    if value in (None, "", "auto"):
        return None
    if value not in DEAL_TYPES:
        raise RuleError("Pick a deal type from the list.")
    return value


def discount_pct(value: int | None) -> int | None:
    if value is None:
        return None
    if not 1 <= value <= MAX_DISCOUNT_PCT:
        raise RuleError(f"Discount must be between 1% and {MAX_DISCOUNT_PCT}%.")
    return value


def detect_deal(*texts: str | None) -> tuple[str | None, int | None]:
    """(deal type, discount %) guessed from the offer's title, discount label and details. Buy-get deals come first,
    then % off, flat ₹ off, combo, free gift and special price. Guesses can be wrong, so the page marks them as auto."""
    text = " ".join(t for t in texts if t).lower().replace("rs.", "rs ").replace("₹ ", "₹")
    if not text.strip():
        return None, None
    percents = [int(m) for m in _PERCENT.findall(text) if 0 < int(m) <= MAX_DISCOUNT_PCT]
    best_pct = max(percents) if percents else None
    if _BOGO.search(text):
        return "bogo", DEAL_DEFAULT_PCT["bogo"]
    for pattern in _BUY_GET:
        for first, second in pattern.findall(text):
            buy, get = _count(first), _count(second)
            if not (1 <= buy <= 9 and 1 <= get <= 9):
                continue
            if (buy, get) == (1, 1):
                return "bogo", DEAL_DEFAULT_PCT["bogo"]
            if (buy, get) == (2, 1):
                return "b2g1", DEAL_DEFAULT_PCT["b2g1"]
            return "buy_get", round(100 * get / (buy + get))
    if best_pct:
        return "percent", best_pct
    if _FLAT.search(text):
        return "flat", None
    if _COMBO.search(text):
        return "combo", None
    if _FREE.search(_FREE_NOT_GIFT.sub(" ", text)):
        return "free_gift", None
    if _PRICE.search(text):
        return "special_price", None
    return None, None


def owner_or_detected_deal(chosen: str | None, chosen_pct: int | None, *texts: str | None
                           ) -> tuple[str | None, str, int | None]:
    """(deal_type, source 'owner'|'auto', discount %). The owner's choice wins; the % falls back to the text or the
    deal's usual value (Buy 1 Get 1 = 50%)."""
    detected, detected_pct = detect_deal(*texts)
    if chosen:
        pct = chosen_pct or (detected_pct if detected == chosen or chosen == "percent" else None) or DEAL_DEFAULT_PCT.get(chosen)
        return chosen, "owner", pct
    return detected, "auto", chosen_pct or detected_pct


# ---------- public ratings (migration 053) ----------

RATING_MIN_REVIEWS = 3


def public_rating(show: bool, average: float | None, count: int) -> tuple[float, int] | None:
    """(average stars, reviews) to show publicly: only when the owner turned it on and there are RATING_MIN_REVIEWS+."""
    if not show or average is None or count < RATING_MIN_REVIEWS:
        return None
    return round(float(average), 1), count
