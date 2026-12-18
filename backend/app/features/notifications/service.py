"""RightOffers app notifications: the daily "new offers near you" summary per postal district and admin announcements."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.features.notifications import rules
from app.features.notifications.fcm import FcmSender
from app.features.notifications.schemas import BroadcastResult, DigestRunOut
from app.features.offers.service import live_offer
from app.models.offer import Offer, OfferShop
from app.models.push import PushDigestRun

logger = logging.getLogger(__name__)


async def digest_sent(session: AsyncSession, run_date: date) -> bool:
    return await session.get(PushDigestRun, run_date) is not None


async def claim_digest(session: AsyncSession, run_date: date) -> bool:
    """Marks today's summary as taken; False if another run (restart, second server) already did."""
    claimed = await session.scalar(pg_insert(PushDigestRun).values(run_date=run_date)
                                   .on_conflict_do_nothing(index_elements=[PushDigestRun.run_date])
                                   .returning(PushDigestRun.run_date))
    await session.commit()
    return claimed is not None


async def new_offers_by_district(session: AsyncSession, now: datetime) -> dict[str, tuple[int, list[str]]]:
    """{first 3 PIN digits: (live offers that started in the last day, shop names most-liked first)}."""
    district = func.substr(OfferShop.pincode, 1, 3)
    rows = (await session.execute(
        select(district, OfferShop.name).select_from(Offer).join(OfferShop, OfferShop.id == Offer.shop_id)
        .where(live_offer(now), Offer.starts_at > now - timedelta(hours=rules.NEW_OFFER_HOURS))
        .order_by(district, Offer.like_count.desc(), Offer.starts_at.desc())
    )).all()
    groups: dict[str, tuple[int, list[str]]] = {}
    for prefix, name in rows:
        count, names = groups.get(prefix, (0, []))
        groups[prefix] = (count + 1, names + [name])
    return groups


async def send_digest(session: AsyncSession, sender: FcmSender, settings: Settings, now: datetime) -> tuple[int, int]:
    """Sends each district with new offers its summary; returns (districts sent, offers announced)."""
    groups = await new_offers_by_district(session, now)
    messages, offers = [], 0
    for prefix, (count, names) in sorted(groups.items()):
        title, body = rules.digest_message(count, names)
        messages.append(rules.fcm_message(f"area-{prefix}", title, body, settings.push_open_url, rules.DIGEST_TTL_SECONDS,
                                          "daily-offers"))
        offers += count
    sent = await sender.send_all(messages) if messages else 0
    run = await session.get(PushDigestRun, rules.india_date(now))
    if run is not None:
        run.districts, run.offers = sent, offers
        await session.commit()
    return sent, offers


async def recent_digests(session: AsyncSession, limit: int = 7) -> list[DigestRunOut]:
    rows = await session.scalars(select(PushDigestRun).order_by(PushDigestRun.run_date.desc()).limit(limit))
    return [DigestRunOut(run_date=row.run_date, districts=row.districts, offers=row.offers) for row in rows]


async def broadcast(sender: FcmSender, settings: Settings, title: str, body: str, pincode: str | None) -> BroadcastResult:
    title = rules.clean_text(title, rules.MAX_TITLE, "Title")
    body = rules.clean_text(body, rules.MAX_BODY, "Message")
    pincode = (pincode or "").replace(" ", "")
    topic = rules.area_topic(pincode) if pincode else rules.EVERYONE_TOPIC
    await sender.send(rules.fcm_message(topic, title, body, settings.push_open_url, rules.BROADCAST_TTL_SECONDS, "announcement"))
    logger.info("admin notification sent to %s: %s", topic, title)
    return BroadcastResult(topic=topic)
