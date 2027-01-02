"""RightOffers analytics data access: batched writes from the in-memory buffer, the offer history archive, and the shop
owner and admin dashboards (migration 051)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import and_, delete, func, or_, select, text, union
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.features.offers import analytics
from app.features.offers.schemas import (AdminAnalytics, AreaHits, CategoryStats, OfferResultOut, ShopAnalytics, StatDay,
                                         StatTotals, TermHits, TopOffer, TopShop)
from app.models.offer import (Offer, OfferResult, OfferSearchStats, OfferShop, OfferShopReach, OfferShopStatsDaily,
                              OfferStatsDaily)
from app.models.pincode import PincodeArea

# ---------- batched writes ----------

OFFER_COUNTERS_SQL = text("""
UPDATE offers AS o SET view_count = o.view_count + v.views, click_count = o.click_count + v.opens,
    share_count = o.share_count + v.shares
FROM unnest(CAST(:ids AS uuid[]), CAST(:views AS integer[]), CAST(:opens AS integer[]), CAST(:shares AS integer[]))
    AS v(id, views, opens, shares)
WHERE o.id = v.id""")
SHOP_COUNTERS_SQL = text("""
UPDATE offer_shops AS s SET view_count = s.view_count + v.views, call_count = s.call_count + v.calls,
    whatsapp_count = s.whatsapp_count + v.whatsapp, maps_count = s.maps_count + v.maps,
    share_count = s.share_count + v.shares, scan_count = s.scan_count + v.scans, order_count = s.order_count + v.orders
FROM unnest(CAST(:slugs AS text[]), CAST(:views AS integer[]), CAST(:calls AS integer[]), CAST(:whatsapp AS integer[]),
            CAST(:maps AS integer[]), CAST(:shares AS integer[]), CAST(:scans AS integer[]), CAST(:orders AS integer[]))
    AS v(slug, views, calls, whatsapp, maps, shares, scans, orders)
WHERE s.slug = v.slug""")
OFFER_DAILY_SQL = text("""
INSERT INTO offer_stats_daily AS t (offer_id, day, shop_id, views, opens, shares)
SELECT o.id, v.day, o.shop_id, v.views, v.opens, v.shares
FROM unnest(CAST(:ids AS uuid[]), CAST(:days AS date[]), CAST(:views AS integer[]), CAST(:opens AS integer[]),
            CAST(:shares AS integer[])) AS v(id, day, views, opens, shares)
JOIN offers o ON o.id = v.id
ON CONFLICT (offer_id, day) DO UPDATE SET views = t.views + EXCLUDED.views, opens = t.opens + EXCLUDED.opens,
    shares = t.shares + EXCLUDED.shares""")
SHOP_DAILY_SQL = text("""
INSERT INTO offer_shop_stats_daily AS t (shop_id, day, views, calls, whatsapp, maps, shares, scans, orders)
SELECT s.id, v.day, v.views, v.calls, v.whatsapp, v.maps, v.shares, v.scans, v.orders
FROM unnest(CAST(:slugs AS text[]), CAST(:days AS date[]), CAST(:views AS integer[]), CAST(:calls AS integer[]),
            CAST(:whatsapp AS integer[]), CAST(:maps AS integer[]), CAST(:shares AS integer[]), CAST(:scans AS integer[]),
            CAST(:orders AS integer[])) AS v(slug, day, views, calls, whatsapp, maps, shares, scans, orders)
JOIN offer_shops s ON s.slug = v.slug
ON CONFLICT (shop_id, day) DO UPDATE SET views = t.views + EXCLUDED.views, calls = t.calls + EXCLUDED.calls,
    whatsapp = t.whatsapp + EXCLUDED.whatsapp, maps = t.maps + EXCLUDED.maps, shares = t.shares + EXCLUDED.shares,
    scans = t.scans + EXCLUDED.scans, orders = t.orders + EXCLUDED.orders""")
# Several offers of one shop can share a (day, kind, key), so rows are added up per shop before the upsert.
OFFER_REACH_SQL = text("""
INSERT INTO offer_shop_reach AS t (shop_id, day, kind, key, hits)
SELECT o.shop_id, v.day, v.kind, v.key, sum(v.hits)::integer
FROM unnest(CAST(:ids AS uuid[]), CAST(:days AS date[]), CAST(:kinds AS text[]), CAST(:keys AS text[]),
            CAST(:hits AS integer[])) AS v(id, day, kind, key, hits)
JOIN offers o ON o.id = v.id
GROUP BY o.shop_id, v.day, v.kind, v.key
ON CONFLICT (shop_id, day, kind, key) DO UPDATE SET hits = t.hits + EXCLUDED.hits""")
SHOP_REACH_SQL = text("""
INSERT INTO offer_shop_reach AS t (shop_id, day, kind, key, hits)
SELECT s.id, v.day, v.kind, v.key, sum(v.hits)::integer
FROM unnest(CAST(:slugs AS text[]), CAST(:days AS date[]), CAST(:kinds AS text[]), CAST(:keys AS text[]),
            CAST(:hits AS integer[])) AS v(slug, day, kind, key, hits)
JOIN offer_shops s ON s.slug = v.slug
GROUP BY s.id, v.day, v.kind, v.key
ON CONFLICT (shop_id, day, kind, key) DO UPDATE SET hits = t.hits + EXCLUDED.hits""")
SEARCH_SQL = text("""
INSERT INTO offer_search_stats AS t (day, kind, term, hits)
SELECT * FROM unnest(CAST(:days AS date[]), CAST(:kinds AS text[]), CAST(:terms AS text[]), CAST(:hits AS integer[]))
ON CONFLICT (day, kind, term) DO UPDATE SET hits = t.hits + EXCLUDED.hits""")


async def write_batch(session: AsyncSession, batch: analytics.Batch) -> None:
    """All statements in one transaction; rows are sorted so concurrent flushes lock rows in the same order."""
    if batch.offer_counters:
        rows = sorted(batch.offer_counters.items())
        await session.execute(OFFER_COUNTERS_SQL, {
            "ids": [UUID(key) for key, _ in rows], "views": [c.get("view_count", 0) for _, c in rows],
            "opens": [c.get("click_count", 0) for _, c in rows], "shares": [c.get("share_count", 0) for _, c in rows]})
        daily = sorted(batch.offer_daily.items())
        await session.execute(OFFER_DAILY_SQL, {
            "ids": [UUID(key) for (key, _), _ in daily], "days": [day for (_, day), _ in daily],
            "views": [c.get("views", 0) for _, c in daily], "opens": [c.get("opens", 0) for _, c in daily],
            "shares": [c.get("shares", 0) for _, c in daily]})
        reach = sorted(batch.offer_reach.items())
        await session.execute(OFFER_REACH_SQL, {
            "ids": [UUID(key[0]) for key, _ in reach], "days": [key[1] for key, _ in reach],
            "kinds": [key[2] for key, _ in reach], "keys": [key[3] for key, _ in reach], "hits": [hits for _, hits in reach]})
    if batch.shop_counters:
        rows = sorted(batch.shop_counters.items())
        columns = ("view_count", "call_count", "whatsapp_count", "maps_count", "share_count", "scan_count", "order_count")
        names = ("views", "calls", "whatsapp", "maps", "shares", "scans", "orders")
        await session.execute(SHOP_COUNTERS_SQL, {"slugs": [key for key, _ in rows],
                                                  **{name: [c.get(col, 0) for _, c in rows] for name, col in zip(names, columns)}})
        daily = sorted(batch.shop_daily.items())
        await session.execute(SHOP_DAILY_SQL, {"slugs": [slug for (slug, _), _ in daily], "days": [day for (_, day), _ in daily],
                                               **{name: [c.get(name, 0) for _, c in daily] for name in names}})
        reach = sorted(batch.shop_reach.items())
        await session.execute(SHOP_REACH_SQL, {
            "slugs": [key[0] for key, _ in reach], "days": [key[1] for key, _ in reach],
            "kinds": [key[2] for key, _ in reach], "keys": [key[3] for key, _ in reach], "hits": [hits for _, hits in reach]})
    if batch.searches:
        rows = sorted(batch.searches.items())
        await session.execute(SEARCH_SQL, {"days": [key[0] for key, _ in rows], "kinds": [key[1] for key, _ in rows],
                                           "terms": [key[2] for key, _ in rows], "hits": [hits for _, hits in rows]})


async def flush(session_factory: async_sessionmaker, buffer: analytics.StatsBuffer = analytics.BUFFER) -> int:
    """Writes everything buffered so far; on failure the counts go back into the buffer for the next try."""
    events, searches = buffer.take()
    if not events and not searches:
        return 0
    try:
        async with session_factory() as session:
            await write_batch(session, analytics.summarize(events, searches))
            await session.commit()
    except BaseException:
        buffer.put_back(events, searches)
        raise
    return sum(events.values()) + sum(searches.values())


# ---------- history and housekeeping ----------

RESULT_COLUMNS = ("offer_id", "shop_id", "title", "discount_label", "starts_at", "ends_at", "view_count", "click_count",
                  "share_count", "like_count", "redeem_count")


def archive_offers(where) -> object:
    """INSERT ... SELECT that copies the results of the offers matching `where` into offer_results (run before deleting)."""
    source = select(Offer.id, Offer.shop_id, Offer.title, Offer.discount_label, Offer.starts_at, Offer.ends_at,
                    Offer.view_count, Offer.click_count, Offer.share_count, Offer.like_count, Offer.redeem_count).where(where)
    stmt = pg_insert(OfferResult).from_select(list(RESULT_COLUMNS), source)
    return stmt.on_conflict_do_update(index_elements=[OfferResult.offer_id], set_={
        **{name: stmt.excluded[name] for name in RESULT_COLUMNS[2:]}, "archived_at": func.now()})


async def purge_old(session: AsyncSession, now: datetime) -> dict[str, int]:
    """Daily stats older than STATS_KEEP_DAYS and offer results older than RESULTS_KEEP_DAYS (caller commits)."""
    cutoff = analytics.ist_now(now).date() - timedelta(days=analytics.STATS_KEEP_DAYS)
    removed = 0
    for table in (OfferStatsDaily, OfferShopStatsDaily, OfferShopReach, OfferSearchStats):
        removed += (await session.execute(delete(table).where(table.day < cutoff))).rowcount or 0
    results = await session.execute(delete(OfferResult).where(
        OfferResult.ends_at < now - timedelta(days=analytics.RESULTS_KEEP_DAYS)))
    return {"old daily stats": removed, "old offer results": results.rowcount or 0}


# ---------- dashboards ----------

SHOP_FIELDS = {"views": "shop_views", "calls": "calls", "whatsapp": "whatsapp", "maps": "maps", "orders": "orders",
               "scans": "scans", "shares": "shop_shares"}


def _start(day: date) -> datetime:
    return datetime.combine(day, time(0), analytics.IST)


def _series(by_day: dict[date, dict[str, int]], prev_since: date, since: date, today: date) -> tuple[list[StatDay], StatTotals, StatTotals]:
    rows = analytics.fill_days(by_day, prev_since, today)
    current = [row for row in rows if row["day"] >= since]
    previous = analytics.add_up(rows, prev_since, since - timedelta(days=1))
    return [StatDay(**row) for row in current], StatTotals(**analytics.add_up(current)), StatTotals(**previous)


async def area_names(session: AsyncSession, prefixes: list[str]) -> dict[str, str]:
    """Postal district name for each 3-digit PIN prefix (the most common district in the India Post directory)."""
    if not prefixes:
        return {}
    prefix = func.substr(PincodeArea.pincode, 1, 3)
    ranges = [and_(PincodeArea.pincode >= f"{p}000", PincodeArea.pincode <= f"{p}999") for p in prefixes]
    rows = (await session.execute(select(prefix, PincodeArea.district, func.count()).where(or_(*ranges))
                                  .group_by(prefix, PincodeArea.district))).all()
    best: dict[str, tuple[int, str]] = {}
    for key, district, count in rows:
        if key not in best or count > best[key][0]:
            best[key] = (count, district)
    return {key: district.title() for key, (_, district) in best.items()}


async def _areas(session: AsyncSession, hits: dict[str, int], limit: int = 8) -> list[AreaHits]:
    picked = analytics.top(hits, limit)
    names = await area_names(session, [area for area, _ in picked])
    return [AreaHits(area=area, name=names.get(area), hits=count) for area, count in picked]


def _offer_status(offer_status: str, paused_at: datetime | None, ends_at: datetime, now: datetime) -> str:
    if offer_status == "hidden":
        return "hidden"
    if ends_at <= now:
        return "ended"
    return "paused" if paused_at else "live"


async def shop_analytics(session: AsyncSession, shop: OfferShop, days: int, now: datetime) -> ShopAnalytics:
    """One shop's dashboard: daily chart, totals vs the previous period, best hours, viewer districts, and every offer's
    results (running, ended and deleted ones from offer_results)."""
    today = analytics.ist_now(now).date()
    since, prev_since, _ = analytics.period(today, days)
    by_day: dict[date, dict[str, int]] = {}
    offer_rows = await session.execute(
        select(OfferStatsDaily.day, func.sum(OfferStatsDaily.views), func.sum(OfferStatsDaily.opens), func.sum(OfferStatsDaily.shares))
        .where(OfferStatsDaily.shop_id == shop.id, OfferStatsDaily.day >= prev_since).group_by(OfferStatsDaily.day))
    for day, views, opens, shares in offer_rows:
        by_day.setdefault(day, {}).update(views=int(views or 0), opens=int(opens or 0), shares=int(shares or 0))
    shop_rows = await session.scalars(select(OfferShopStatsDaily).where(OfferShopStatsDaily.shop_id == shop.id,
                                                                        OfferShopStatsDaily.day >= prev_since))
    for row in shop_rows:
        by_day.setdefault(row.day, {}).update({name: getattr(row, column) for column, name in SHOP_FIELDS.items()})
    series, totals, previous = _series(by_day, prev_since, since, today)

    hours, areas = [0] * 24, {}
    reach = await session.execute(select(OfferShopReach.kind, OfferShopReach.key, func.sum(OfferShopReach.hits))
                                  .where(OfferShopReach.shop_id == shop.id, OfferShopReach.day >= since)
                                  .group_by(OfferShopReach.kind, OfferShopReach.key))
    for kind, key, hits in reach:
        if kind == "hour" and key.isdigit() and int(key) < 24:
            hours[int(key)] += int(hits or 0)
        elif kind == "area":
            areas[key] = int(hits or 0)

    period_rows = await session.execute(
        select(OfferStatsDaily.offer_id, func.sum(OfferStatsDaily.views), func.sum(OfferStatsDaily.opens))
        .where(OfferStatsDaily.shop_id == shop.id, OfferStatsDaily.day >= since).group_by(OfferStatsDaily.offer_id))
    in_period = {offer_id: (int(views or 0), int(opens or 0)) for offer_id, views, opens in period_rows}
    current = (await session.execute(
        select(Offer.id, Offer.slug, Offer.title, Offer.discount_label, Offer.starts_at, Offer.ends_at, Offer.status,
               Offer.paused_at, Offer.view_count, Offer.click_count, Offer.share_count, Offer.like_count, Offer.redeem_count)
        .where(Offer.shop_id == shop.id))).all()
    offers = [OfferResultOut(
        offer_id=o.id, slug=o.slug, title=o.title, discount_label=o.discount_label, starts_at=o.starts_at, ends_at=o.ends_at,
        status=_offer_status(o.status, o.paused_at, o.ends_at, now), views=o.view_count, opens=o.click_count,
        shares=o.share_count, likes=o.like_count, redeemed=o.redeem_count, open_rate=analytics.rate(o.click_count, o.view_count),
        period_views=in_period.get(o.id, (0, 0))[0], period_opens=in_period.get(o.id, (0, 0))[1]) for o in current]
    known = {o.id for o in current}
    archived = await session.scalars(select(OfferResult).where(OfferResult.shop_id == shop.id)
                                     .order_by(OfferResult.ends_at.desc()).limit(60))
    offers += [OfferResultOut(
        offer_id=r.offer_id, title=r.title, discount_label=r.discount_label, starts_at=r.starts_at, ends_at=r.ends_at,
        status="deleted", views=r.view_count, opens=r.click_count, shares=r.share_count, likes=r.like_count,
        redeemed=r.redeem_count, open_rate=analytics.rate(r.click_count, r.view_count),
        period_views=in_period.get(r.offer_id, (0, 0))[0], period_opens=in_period.get(r.offer_id, (0, 0))[1])
        for r in archived if r.offer_id not in known]
    offers.sort(key=lambda item: item.starts_at, reverse=True)
    return ShopAnalytics(days=days, since=since, until=today, totals=totals, previous=previous, series=series, hours=hours,
                         peak_hour=analytics.peak_window(hours), areas=await _areas(session, areas), offers=offers[:60])


async def _top_terms(session: AsyncSession, since: date, kinds: tuple[str, ...], limit: int) -> dict[str, list[TermHits]]:
    hits_sum = func.sum(OfferSearchStats.hits)
    total = hits_sum.label("hits")
    rank = func.row_number().over(partition_by=OfferSearchStats.kind, order_by=(hits_sum.desc(), OfferSearchStats.term)).label("rank")
    ranked = (select(OfferSearchStats.kind, OfferSearchStats.term, total, rank)
              .where(OfferSearchStats.day >= since, OfferSearchStats.kind.in_(kinds))
              .group_by(OfferSearchStats.kind, OfferSearchStats.term).subquery())
    rows = await session.execute(select(ranked.c.kind, ranked.c.term, ranked.c.hits).where(ranked.c.rank <= limit)
                                 .order_by(ranked.c.kind, ranked.c.rank))
    out: dict[str, list[TermHits]] = {kind: [] for kind in kinds}
    for kind, term, hits in rows:
        out[kind].append(TermHits(term=term, hits=int(hits or 0)))
    return out


async def admin_analytics(session: AsyncSession, days: int, now: datetime) -> AdminAnalytics:
    """Platform dashboard: traffic trend, busiest hours, most viewed/opened offers, top shops and categories, where
    visitors are, and what they search and tap."""
    today = analytics.ist_now(now).date()
    since, prev_since, _ = analytics.period(today, days)
    by_day: dict[date, dict[str, int]] = {}
    for day, views, opens, shares in await session.execute(
            select(OfferStatsDaily.day, func.sum(OfferStatsDaily.views), func.sum(OfferStatsDaily.opens),
                   func.sum(OfferStatsDaily.shares)).where(OfferStatsDaily.day >= prev_since).group_by(OfferStatsDaily.day)):
        by_day.setdefault(day, {}).update(views=int(views or 0), opens=int(opens or 0), shares=int(shares or 0))
    shop_sums = [func.sum(getattr(OfferShopStatsDaily, column)) for column in SHOP_FIELDS]
    for day, *values in await session.execute(select(OfferShopStatsDaily.day, *shop_sums)
                                              .where(OfferShopStatsDaily.day >= prev_since).group_by(OfferShopStatsDaily.day)):
        by_day.setdefault(day, {}).update({name: int(value or 0) for name, value in zip(SHOP_FIELDS.values(), values)})
    for day, hits in await session.execute(select(OfferSearchStats.day, func.sum(OfferSearchStats.hits))
                                           .where(OfferSearchStats.day >= prev_since, OfferSearchStats.kind == "tab")
                                           .group_by(OfferSearchStats.day)):
        by_day.setdefault(day, {})["feeds"] = int(hits or 0)
    series, totals, previous = _series(by_day, prev_since, since, today)

    terms = await _top_terms(session, since, ("search", "product", "category", "tab", "hour", "area", "deal"), 24)
    hours = [0] * 24
    for item in terms["hour"]:
        if item.term.isdigit() and int(item.term) < 24:
            hours[int(item.term)] = item.hits
    visitor_areas = await _areas(session, {item.term: item.hits for item in terms["area"]}, 10)
    viewer_rows = await session.execute(select(OfferShopReach.key, func.sum(OfferShopReach.hits))
                                        .where(OfferShopReach.day >= since, OfferShopReach.kind == "area")
                                        .group_by(OfferShopReach.key).order_by(func.sum(OfferShopReach.hits).desc()).limit(10))
    viewer_areas = await _areas(session, {key: int(hits or 0) for key, hits in viewer_rows}, 10)

    # Most opened and most viewed offers (deleted ones keep their title through offer_results).
    views_sum, opens_sum, shares_sum = (func.sum(OfferStatsDaily.views), func.sum(OfferStatsDaily.opens),
                                        func.sum(OfferStatsDaily.shares))
    base = (select(OfferStatsDaily.offer_id, OfferStatsDaily.shop_id, views_sum, opens_sum, shares_sum)
            .where(OfferStatsDaily.day >= since).group_by(OfferStatsDaily.offer_id, OfferStatsDaily.shop_id))
    picked: dict[UUID, tuple] = {}
    for order in ((opens_sum.desc(), views_sum.desc()), (views_sum.desc(), opens_sum.desc())):
        for row in await session.execute(base.order_by(*order).limit(15)):
            picked.setdefault(row[0], tuple(row))
    offer_ids, shop_ids = list(picked), {row[1] for row in picked.values()}
    titles = {row.id: (row.slug, row.title) for row in await session.execute(
        select(Offer.id, Offer.slug, Offer.title).where(Offer.id.in_(offer_ids)))} if offer_ids else {}
    for row in (await session.execute(select(OfferResult.offer_id, OfferResult.title)
                                      .where(OfferResult.offer_id.in_([i for i in offer_ids if i not in titles])))
                if offer_ids else []):
        titles[row.offer_id] = (None, row.title)

    per_shop: dict[UUID, dict[str, int]] = {}
    for shop_id, views, opens in await session.execute(
            select(OfferStatsDaily.shop_id, views_sum, opens_sum).where(OfferStatsDaily.day >= since)
            .group_by(OfferStatsDaily.shop_id)):
        per_shop.setdefault(shop_id, {}).update(views=int(views or 0), opens=int(opens or 0))
    contacts_sum = func.sum(OfferShopStatsDaily.calls + OfferShopStatsDaily.whatsapp + OfferShopStatsDaily.maps
                            + OfferShopStatsDaily.orders)
    for shop_id, shop_views, contacts in await session.execute(
            select(OfferShopStatsDaily.shop_id, func.sum(OfferShopStatsDaily.views), contacts_sum)
            .where(OfferShopStatsDaily.day >= since).group_by(OfferShopStatsDaily.shop_id)):
        per_shop.setdefault(shop_id, {}).update(shop_views=int(shop_views or 0), contacts=int(contacts or 0))
    best_shops = sorted(per_shop.items(), key=lambda item: (-(item[1].get("contacts", 0) * 5 + item[1].get("opens", 0) * 2
                                                              + item[1].get("shop_views", 0) + item[1].get("views", 0) / 10),
                                                            str(item[0])))[:15]
    shop_ids |= {shop_id for shop_id, _ in best_shops}
    shops = {row.id: row for row in await session.execute(
        select(OfferShop.id, OfferShop.slug, OfferShop.name, OfferShop.category, OfferShop.area, OfferShop.district)
        .where(OfferShop.id.in_(shop_ids)))} if shop_ids else {}
    top_offers = [TopOffer(offer_id=offer_id, slug=titles.get(offer_id, (None, ""))[0], title=titles.get(offer_id, (None, "(deleted)"))[1],
                           shop_name=shops[shop_id].name, shop_slug=shops[shop_id].slug, category=shops[shop_id].category,
                           views=int(views or 0), opens=int(opens or 0), shares=int(shares or 0),
                           open_rate=analytics.rate(int(opens or 0), int(views or 0)))
                  for offer_id, (_, shop_id, views, opens, shares) in picked.items() if shop_id in shops]
    top_shops = [TopShop(shop_id=shop_id, slug=shops[shop_id].slug, name=shops[shop_id].name, category=shops[shop_id].category,
                         area=", ".join(filter(None, (shops[shop_id].area, shops[shop_id].district))), views=stats.get("views", 0),
                         opens=stats.get("opens", 0), shop_views=stats.get("shop_views", 0), contacts=stats.get("contacts", 0))
                 for shop_id, stats in best_shops if shop_id in shops]

    categories: dict[str, dict[str, int]] = {}
    for category, views, opens in await session.execute(
            select(OfferShop.category, views_sum, opens_sum).select_from(OfferStatsDaily)
            .join(OfferShop, OfferShop.id == OfferStatsDaily.shop_id)
            .where(OfferStatsDaily.day >= since).group_by(OfferShop.category)):
        categories.setdefault(category, {}).update(views=int(views or 0), opens=int(opens or 0))
    for category, contacts in await session.execute(
            select(OfferShop.category, contacts_sum).select_from(OfferShopStatsDaily)
            .join(OfferShop, OfferShop.id == OfferShopStatsDaily.shop_id)
            .where(OfferShopStatsDaily.day >= since).group_by(OfferShop.category)):
        categories.setdefault(category, {})["contacts"] = int(contacts or 0)

    start = _start(since)
    new_shops = await session.scalar(select(func.count()).select_from(OfferShop).where(OfferShop.created_at >= start)) or 0
    started = union(select(Offer.id.label("id")).where(Offer.created_at >= start),
                    select(OfferResult.offer_id.label("id")).where(OfferResult.starts_at >= start)).subquery()
    new_offers = await session.scalar(select(func.count()).select_from(started)) or 0
    active = union(select(OfferStatsDaily.shop_id.label("id")).where(OfferStatsDaily.day >= since),
                   select(OfferShopStatsDaily.shop_id.label("id")).where(OfferShopStatsDaily.day >= since)).subquery()
    active_shops = await session.scalar(select(func.count()).select_from(active)) or 0
    return AdminAnalytics(
        days=days, since=since, until=today, totals=totals, previous=previous, series=series, hours=hours,
        peak_hour=analytics.peak_window(hours), new_shops=new_shops, new_offers=new_offers, active_shops=active_shops,
        top_offers=top_offers, top_shops=top_shops,
        categories=sorted((CategoryStats(category=name, views=c.get("views", 0), opens=c.get("opens", 0),
                                         contacts=c.get("contacts", 0)) for name, c in categories.items()),
                          key=lambda item: (-(item.opens + item.contacts * 3), item.category)),
        visitor_areas=visitor_areas, viewer_areas=viewer_areas, searches=terms["search"], products=terms["product"],
        category_taps=terms["category"], tabs=terms["tab"], deals=terms["deal"])
