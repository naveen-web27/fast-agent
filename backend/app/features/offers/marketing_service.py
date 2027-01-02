"""Weekly offer messages on WhatsApp (admin "📣 Marketing" screen): who is due, what they will read, and sending through
the approved Marketing template in the background. Rules and message text are in marketing.py."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.features.auth import whatsapp
from app.features.offers import analytics_service, marketing
from app.features.offers.service import live_offer
from app.models.offer import Offer, OfferShop
from app.models.whatsapp_bot import MarketingCampaign, WhatsAppContact

logger = logging.getLogger(__name__)
# Meta: the person stopped marketing messages from this business.
STOPPED_MARKETING = 131050
# pg_advisory_xact_lock key: only one admin can start a send at a time.
START_LOCK = 0x52_4F_4D_4B_54


class MarketingError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


@dataclass
class Area:
    area: str
    name: str | None
    people: int
    due: int
    new_offers: int
    top: str | None


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _opted():
    return and_(WhatsAppContact.opted_in_at.is_not(None), WhatsAppContact.opted_out_at.is_(None))


def _due(now: datetime):
    return or_(WhatsAppContact.last_marketing_at.is_(None),
               WhatsAppContact.last_marketing_at <= now - timedelta(days=marketing.MIN_DAYS))


async def _areas(session: AsyncSession, now: datetime) -> list[Area]:
    prefix = func.substr(WhatsAppContact.pincode, 1, 3)
    people = {key: (int(total), int(due or 0)) for key, total, due in await session.execute(
        select(prefix, func.count(), func.count().filter(_due(now)))
        .where(_opted(), WhatsAppContact.pincode.is_not(None)).group_by(prefix))}
    shop_prefix = func.substr(OfferShop.pincode, 1, 3)
    fresh = and_(live_offer(now), Offer.starts_at >= now - timedelta(days=marketing.NEW_DAYS))
    counts = {key: int(count) for key, count in await session.execute(
        select(shop_prefix, func.count()).select_from(Offer).join(OfferShop, OfferShop.id == Offer.shop_id)
        .where(fresh).group_by(shop_prefix))}
    tops = {key: marketing.highlight(title, label, shop) for key, title, label, shop in await session.execute(
        select(shop_prefix, Offer.title, Offer.discount_label, OfferShop.name).join(OfferShop, OfferShop.id == Offer.shop_id)
        .where(fresh).order_by(shop_prefix, Offer.like_count.desc(), Offer.starts_at.desc()).distinct(shop_prefix))}
    keys = sorted(set(people) | set(counts))
    names = await analytics_service.area_names(session, keys)
    areas = [Area(key, names.get(key), people.get(key, (0, 0))[0], people.get(key, (0, 0))[1], counts.get(key, 0), tops.get(key))
             for key in keys]
    return sorted(areas, key=lambda a: (-a.due * (a.new_offers > 0), -a.people, a.area))


def _stale(campaign: MarketingCampaign, now: datetime) -> bool:
    return campaign.created_at <= now - timedelta(minutes=marketing.STALE_MINUTES)


async def overview(session: AsyncSession, settings: Settings, area: str | None) -> dict:
    now = now_utc()
    opted_in, opted_out, no_area = (await session.execute(select(
        func.count().filter(_opted()), func.count().filter(WhatsAppContact.opted_out_at.is_not(None)),
        func.count().filter(and_(_opted(), WhatsAppContact.pincode.is_(None)))).select_from(WhatsAppContact))).one()
    areas = await _areas(session, now)
    chosen = [a for a in areas if a.area == area] if area else [a for a in areas if a.due and a.new_offers]
    sample = next((a for a in chosen if a.new_offers and a.top), None)
    campaigns = (await session.scalars(select(MarketingCampaign).order_by(MarketingCampaign.created_at.desc()).limit(20))).all()
    will_get = sum(a.due for a in chosen if a.new_offers)
    return {
        "enabled": marketing.setup_problem(settings.whatsapp_marketing_template, settings.whatsapp_marketing_language,
                                           settings.whatsapp_token, settings.whatsapp_phone_number_id) is None,
        "problem": marketing.setup_problem(settings.whatsapp_marketing_template, settings.whatsapp_marketing_language,
                                           settings.whatsapp_token, settings.whatsapp_phone_number_id),
        "template": settings.whatsapp_marketing_template or None, "min_days": marketing.MIN_DAYS, "new_days": marketing.NEW_DAYS,
        "totals": {"opted_in": int(opted_in or 0), "opted_out": int(opted_out or 0), "no_area": int(no_area or 0)},
        "areas": [a.__dict__ for a in areas],
        "selected": area, "will_get": will_get,
        "skipped": sum(a.due for a in chosen if not a.new_offers),
        "preview": {"area": sample.area, "area_name": sample.name or f"{sample.area}xxx", "count": sample.new_offers,
                    "top": sample.top, "text": marketing.preview_text(sample.name or f"{sample.area}xxx", sample.new_offers, sample.top)}
        if sample else None,
        "sending": any(c.status == "sending" and not _stale(c, now) for c in campaigns),
        "campaigns": [{"id": c.id, "area": c.area, "status": "stopped" if c.status == "sending" and _stale(c, now) else c.status,
                       "audience": c.audience, "sent": c.sent, "skipped": c.skipped, "failed": c.failed,
                       "created_at": c.created_at, "finished_at": c.finished_at} for c in campaigns],
    }


async def start(session: AsyncSession, settings: Settings, area: str | None, admin: UUID | None) -> tuple[UUID, list[tuple], dict]:
    """Creates the campaign and returns (id, [(mobile, district)], {district: (name, count, top)}) for send()."""
    problem = marketing.setup_problem(settings.whatsapp_marketing_template, settings.whatsapp_marketing_language,
                                      settings.whatsapp_token, settings.whatsapp_phone_number_id)
    if problem:
        raise MarketingError(problem)
    now = now_utc()
    await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": START_LOCK})
    running = await session.scalar(select(MarketingCampaign).where(
        MarketingCampaign.status == "sending", MarketingCampaign.created_at > now - timedelta(minutes=marketing.STALE_MINUTES)))
    if running is not None:
        raise MarketingError("A send is already running. Wait for it to finish.")
    areas = {a.area: a for a in await _areas(session, now)}
    prefix = func.substr(WhatsAppContact.pincode, 1, 3)
    query = select(WhatsAppContact.mobile, prefix).where(_opted(), _due(now), WhatsAppContact.pincode.is_not(None))
    if area:
        query = query.where(prefix == area)
    due = (await session.execute(query.order_by(WhatsAppContact.mobile))).all()
    recipients = [(mobile, key) for mobile, key in due if areas.get(key) and areas[key].new_offers and areas[key].top]
    if not recipients:
        await session.rollback()
        raise MarketingError("Nobody is due a message there (no opted-in people, or no new offers in their area this week).")
    campaign = MarketingCampaign(area=area, template=settings.whatsapp_marketing_template.strip(), status="sending",
                                 audience=len(due), skipped=len(due) - len(recipients), created_by=admin, created_at=now)
    session.add(campaign)
    await session.commit()
    content = {key: (areas[key].name or f"{key}xxx", areas[key].new_offers, areas[key].top) for _, key in recipients}
    return campaign.id, recipients, content


async def _claim(session_factory: async_sessionmaker, mobile: str) -> bool:
    """Marks the number as messaged only if it is still opted in and due (checked and set in one statement), so two
    sends never message it twice and a STOP sent meanwhile is respected."""
    now = now_utc()
    async with session_factory() as session:
        claimed = (await session.execute(update(WhatsAppContact)
                                         .where(WhatsAppContact.mobile == mobile, _opted(), _due(now))
                                         .values(last_marketing_at=now).returning(WhatsAppContact.mobile))).first()
        await session.commit()
    return claimed is not None


async def send(session_factory: async_sessionmaker, settings: Settings, campaign_id: UUID, recipients: list[tuple],
               content: dict) -> None:
    """Sends one message per recipient (about 20 a second) and updates the campaign. Each number is claimed just before
    its message; a failed send gives the claim back (except when Meta says the person stopped marketing)."""
    sent = failed = extra_skipped = pending_skipped = 0
    template, language = settings.whatsapp_marketing_template.strip(), settings.whatsapp_marketing_language.strip()
    try:
        for index, (mobile, key) in enumerate(recipients, 1):
            if not await _claim(session_factory, mobile):
                extra_skipped += 1
                pending_skipped += 1
            else:
                name, count, top = content[key]
                ok, code = await whatsapp.send_message(settings, marketing.template_message(f"91{mobile}", template, language,
                                                                                            name, count, top))
                if ok:
                    sent += 1
                else:
                    failed += 1
                    async with session_factory() as session:
                        values = {"opted_out_at": now_utc()} if code == STOPPED_MARKETING else {"last_marketing_at": None}
                        await session.execute(update(WhatsAppContact).where(WhatsAppContact.mobile == mobile).values(**values))
                        await session.commit()
                await asyncio.sleep(marketing.SEND_PAUSE_SECONDS)
            if index % 50 == 0 or index == len(recipients):
                async with session_factory() as session:
                    await session.execute(update(MarketingCampaign).where(MarketingCampaign.id == campaign_id)
                                          .values(sent=sent, failed=failed, skipped=MarketingCampaign.skipped + pending_skipped))
                    await session.commit()
                pending_skipped = 0
        status = "done"
    except Exception:  # noqa: BLE001 - record what happened; the admin screen shows it.
        logger.exception("Offer messages stopped early")
        status = "failed"
    async with session_factory() as session:
        await session.execute(update(MarketingCampaign).where(MarketingCampaign.id == campaign_id)
                              .values(sent=sent, failed=failed, status=status, finished_at=now_utc(),
                                      skipped=MarketingCampaign.skipped + pending_skipped))
        await session.commit()
    if extra_skipped:
        logger.info("Offer messages: %s numbers skipped during the send (stopped or already messaged)", extra_skipped)
