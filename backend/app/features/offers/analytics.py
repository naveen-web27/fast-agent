"""RightOffers analytics, standard library only: an in-memory buffer that adds up visitor events and feed searches, and
the pure helpers behind the shop owner and admin dashboards.

Every visitor's browser reports cards seen, offers opened, calls, WhatsApp taps and so on. Writing each event to
PostgreSQL would cost a pooled connection and a row lock per event, and busy offers would queue on their own row.
Instead the API adds events up here and `analytics_service.flush` writes them every FLUSH_SECONDS as a few batched
statements. Counts are additive, so several API instances are fine. A clean shutdown (a normal deploy) flushes first;
a crash loses at most one interval of counts. No visitor ids are kept: only the postal district (first 3 PIN digits)
and the India hour.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
FLUSH_SECONDS = 20
MAX_KEYS = 50_000
STATS_KEEP_DAYS = 400
RESULTS_KEEP_DAYS = 730
# Event kind -> column in offer_stats_daily / offer_shop_stats_daily.
OFFER_DAILY = {"view": "views", "click": "opens", "share": "shares"}
SHOP_DAILY = {"view": "views", "call": "calls", "whatsapp": "whatsapp", "maps": "maps", "share": "shares", "scan": "scans",
              "order": "orders"}
# Event kind -> running total on the offers / offer_shops row (the numbers on the owner's shop card).
OFFER_COUNTER = {"view": "view_count", "click": "click_count", "share": "share_count"}
SHOP_COUNTER = {"view": "view_count", "call": "call_count", "whatsapp": "whatsapp_count", "maps": "maps_count",
                "share": "share_count", "scan": "scan_count", "order": "order_count"}
PIN = re.compile(r"^[1-9][0-9]{5}$")
MANY_DIGITS = re.compile(r"\d{4,}")


def ist_now(now: datetime | None = None) -> datetime:
    return (now or datetime.now(timezone.utc)).astimezone(IST)


def area_of(pincode: str | None) -> str | None:
    """The postal district (first 3 digits) of a valid PIN code."""
    return pincode[:3] if pincode and PIN.match(pincode) else None


def search_term(text: str | None) -> str | None:
    """A search box entry as stored for the admin: lower case, single spaces, at most 40 letters. Entries with 4+ digits
    in a row (phone numbers, PIN codes, bills) are not stored."""
    if not text:
        return None
    # Letters, digits and combining marks (Tamil vowel signs) stay; other symbols become spaces.
    kept = "".join(ch if ch in "&'-" or unicodedata.category(ch)[0] in "LMN" else " " for ch in text.lower())
    term = " ".join(kept.split())[:40].strip()
    if len(term) < 2 or MANY_DIGITS.search(text):
        return None
    return term


@dataclass
class Batch:
    """Events added up by target, ready for batched SQL. Offer ids and shop slugs are strings; unknown ones are dropped
    by the SQL joins, so made-up ids in the anonymous counters never reach the tables."""

    offer_counters: dict[str, dict[str, int]] = field(default_factory=dict)
    shop_counters: dict[str, dict[str, int]] = field(default_factory=dict)
    offer_daily: dict[tuple[str, date], dict[str, int]] = field(default_factory=dict)
    shop_daily: dict[tuple[str, date], dict[str, int]] = field(default_factory=dict)
    offer_reach: dict[tuple[str, date, str, str], int] = field(default_factory=dict)
    shop_reach: dict[tuple[str, date, str, str], int] = field(default_factory=dict)
    searches: dict[tuple[date, str, str], int] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.offer_counters or self.shop_counters or self.searches)


def summarize(events: Counter, searches: Counter) -> Batch:
    """Raw buffer keys -> per-target totals, per-day columns, and hour/area reach."""
    batch = Batch(searches=dict(searches))
    for (target_type, target, kind, day, hour, area), hits in events.items():
        if target_type == "o":
            counters, daily, reach, columns, daily_columns = (batch.offer_counters, batch.offer_daily, batch.offer_reach,
                                                              OFFER_COUNTER, OFFER_DAILY)
        else:
            counters, daily, reach, columns, daily_columns = (batch.shop_counters, batch.shop_daily, batch.shop_reach,
                                                              SHOP_COUNTER, SHOP_DAILY)
        row = counters.setdefault(target, {})
        row[columns[kind]] = row.get(columns[kind], 0) + hits
        day_row = daily.setdefault((target, day), {})
        day_row[daily_columns[kind]] = day_row.get(daily_columns[kind], 0) + hits
        hour_key = (target, day, "hour", f"{hour:02d}")
        reach[hour_key] = reach.get(hour_key, 0) + hits
        if area:
            area_key = (target, day, "area", area)
            reach[area_key] = reach.get(area_key, 0) + hits
    return batch


class StatsBuffer:
    """Adds up events in memory until `take()`. Bounded: past `max_keys` distinct keys new keys are dropped (and
    counted in `dropped`), so a flood of made-up ids cannot grow memory."""

    def __init__(self, max_keys: int = MAX_KEYS, clock: Callable[[], datetime] = ist_now):
        self._events: Counter = Counter()
        self._searches: Counter = Counter()
        self._max_keys = max_keys
        self._clock = clock
        self.dropped = 0

    def __len__(self) -> int:
        return len(self._events) + len(self._searches)

    def _add(self, counter: Counter, key: tuple, hits: int = 1) -> None:
        if key not in counter and len(self) >= self._max_keys:
            self.dropped += hits
            return
        counter[key] += hits

    def offer_event(self, kind: str, offer_ids: Iterable[object], pincode: str | None = None) -> None:
        if kind not in OFFER_DAILY:
            raise ValueError(kind)
        now, area = self._clock(), area_of(pincode)
        for offer_id in set(map(str, offer_ids)):
            self._add(self._events, ("o", offer_id, kind, now.date(), now.hour, area))

    def shop_event(self, slug: str, kind: str, pincode: str | None = None) -> None:
        if kind not in SHOP_DAILY:
            raise ValueError(kind)
        now = self._clock()
        self._add(self._events, ("s", slug, kind, now.date(), now.hour, area_of(pincode)))

    def feed(self, tab: str, category: str | None = None, product: str | None = None, query: str | None = None,
             pincode: str | None = None, deal: str | None = None) -> None:
        """One first-page feed load: its tab, filters, search words, visitor district and hour (for the admin)."""
        now = self._clock()
        day = now.date()
        self._add(self._searches, (day, "tab", tab[:40]))
        self._add(self._searches, (day, "hour", f"{now.hour:02d}"))
        if category:
            self._add(self._searches, (day, "category", category[:40]))
        if deal:
            self._add(self._searches, (day, "deal", deal[:40]))
        if product and (term := search_term(product)):
            self._add(self._searches, (day, "product", term))
        if query and (term := search_term(query)):
            self._add(self._searches, (day, "search", term))
        if area := area_of(pincode):
            self._add(self._searches, (day, "area", area))

    def take(self) -> tuple[Counter, Counter]:
        """Hands over everything added so far and starts empty (no await in between, so nothing is lost or doubled)."""
        events, searches = self._events, self._searches
        self._events, self._searches = Counter(), Counter()
        return events, searches

    def put_back(self, events: Counter, searches: Counter) -> None:
        """Returns counts whose write failed, so the next flush retries them (within the key limit)."""
        for key, hits in events.items():
            self._add(self._events, key, hits)
        for key, hits in searches.items():
            self._add(self._searches, key, hits)


BUFFER = StatsBuffer()


# ---------- dashboard helpers ----------


def period(today: date, days: int) -> tuple[date, date, date]:
    """(start of this period, start of the previous period of the same length, end of the previous period)."""
    since = today - timedelta(days=days - 1)
    return since, since - timedelta(days=days), since - timedelta(days=1)


def fill_days(rows: dict[date, dict[str, int]], since: date, until: date) -> list[dict]:
    """One entry per day from `since` to `until`, zeros where nothing happened."""
    out, day = [], since
    while day <= until:
        out.append({"day": day, **rows.get(day, {})})
        day += timedelta(days=1)
    return out


def add_up(rows: Iterable[dict[str, int]], since: date | None = None, until: date | None = None) -> dict[str, int]:
    """Column totals of day rows (optionally only days within since..until)."""
    total: dict[str, int] = {}
    for row in rows:
        day = row.get("day")
        if (since and day < since) or (until and day > until):
            continue
        for key, value in row.items():
            if key != "day":
                total[key] = total.get(key, 0) + (value or 0)
    return total


def rate(part: int, whole: int) -> float | None:
    """Percentage with one decimal; None when there is nothing to divide by."""
    return round(100 * part / whole, 1) if whole else None


def peak_window(hours: list[int], width: int = 2) -> int | None:
    """Start hour (India time) of the busiest `width`-hour window, wrapping past midnight; None without activity."""
    if len(hours) != 24 or not any(hours):
        return None
    return max(range(24), key=lambda start: (sum(hours[(start + i) % 24] for i in range(width)), -start))


def top(items: dict[str, int], limit: int) -> list[tuple[str, int]]:
    """Largest first, ties by name, so the order is stable."""
    return sorted(items.items(), key=lambda item: (-item[1], item[0]))[:limit]
