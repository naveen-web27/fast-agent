"""RightOffers chatbot data access: answers one message (WhatsApp or the website chat) using the live offers feed, the
India Post area directory, shop search and the analytics tables. Message rules and reply text are in bot.py."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.features.offers import bot, rules, service
from app.models.offer import OfferShop, OfferShopStatsDaily, OfferStatsDaily
from app.models.pincode import PincodeArea
from app.models.whatsapp_bot import WhatsAppContact, WhatsAppInbound

IST = timezone(timedelta(hours=5, minutes=30))
CONTACT_IDLE_DAYS = 180
INBOUND_KEEP_DAYS = 7


def site_base(settings: Settings) -> str:
    """Links in replies use the RightOffers domain when one is set (OFFERS_DOMAINS), else APP_BASE_URL."""
    domains = sorted(settings.offers_domain_list)
    preferred = next((d for d in domains if not d.startswith("www.")), domains[0] if domains else None)
    return f"https://{preferred}" if preferred else settings.app_base_url.rstrip("/")


async def area_label(session: AsyncSession, pincode: str | None) -> str | None:
    if not pincode:
        return None
    row = (await session.execute(select(PincodeArea.area, PincodeArea.taluk).where(PincodeArea.pincode == pincode)
                                 .order_by((func.lower(PincodeArea.area) != func.lower(PincodeArea.taluk)), PincodeArea.area)
                                 .limit(1))).first()
    name = (row.taluk or row.area) if row else None
    return f"{name.title()} ({pincode})" if name else pincode


async def pincode_for_place(session: AsyncSession, words: str) -> str | None:
    """A PIN code for an area/taluk/district name ("idappadi", "salem"), or None (then the words are a product search)."""
    name = words.strip().lower()
    if len(name) < 3 or any(char.isdigit() for char in name):
        return None
    exact = or_(func.lower(PincodeArea.area) == name, func.lower(PincodeArea.taluk) == name, func.lower(PincodeArea.district) == name)
    row = (await session.execute(select(PincodeArea.pincode).where(exact)
                                 .order_by((func.lower(PincodeArea.taluk) != name), (func.lower(PincodeArea.area) != name),
                                           PincodeArea.pincode).limit(1))).first()
    return row[0] if row else None


def _offer_item(card, base: str) -> dict:
    ends = card.ends_at.astimezone(IST)
    return {"slug": card.slug, "title": f"{card.discount_label} · {card.title}" if card.discount_label else card.title,
            "shop": card.shop.name, "area": card.shop.area or card.shop.district or card.shop.pincode,
            "deal": bot.deal_name(card.deal_type, card.discount_pct), "deal_auto": card.deal_auto,
            "ends": f"{ends.day} {ends:%b}", "thumb_url": card.thumb_url, "url": f"{base}/o/{card.slug}"}


async def _offers(session: AsyncSession, settings: Settings, intent: bot.Intent, pincode: str | None,
                  whatsapp: bool) -> tuple[bot.Reply, str | None]:
    words = intent.words
    if words and not intent.pincode and (place := await pincode_for_place(session, words)):
        pincode, words = place, None
    elif intent.pincode:
        pincode = intent.pincode
    product = rules.tag(words) if words and rules.product_words(rules.tag(words) or "") else None
    page = await service.list_offers(session, "trending", 1, bot.OFFERS_PER_REPLY, pincode, None, None,
                                     None if product else words, None, product, intent.deal, intent.min_pct)
    base = site_base(settings)
    what = " ".join(part for part in [bot.deal_name(intent.deal, intent.min_pct) if (intent.deal or intent.min_pct) else None,
                                      words] if part) or None
    if intent.min_pct and not intent.deal:
        what = " ".join(part for part in [f"{intent.min_pct}%+ off", words] if part)
    return bot.offers_reply([_offer_item(card, base) for card in page.results], await area_label(session, pincode), what,
                            whatsapp), pincode


async def _shops(session: AsyncSession, settings: Settings, name: str | None) -> bot.Reply:
    if not name:
        return bot.shops_reply([], None)
    base = site_base(settings)
    rows = (await session.scalars(select(OfferShop).where(OfferShop.status == "active", service.ever_paid_clause(),
                                                          OfferShop.name.ilike(service._like(name), escape="\\"))
                                  .order_by(OfferShop.name).limit(3))).all()
    return bot.shops_reply([{"name": shop.name, "area": shop.area or shop.district or shop.pincode, "url": f"{base}/s/{shop.slug}",
                             "rating": (service.brief(shop).rating)} for shop in rows], name)


async def _stats(session: AsyncSession, mobile: str | None) -> bot.Reply:
    if not mobile:
        return bot.stats_reply([])
    shops = (await session.scalars(select(OfferShop).where(OfferShop.status == "active",
                                                           or_(OfferShop.phone == mobile, OfferShop.whatsapp == mobile))
                                   .order_by(OfferShop.name).limit(5))).all()
    today = datetime.now(IST).date()
    out = []
    for shop in shops:
        views, opens = (await session.execute(select(func.coalesce(func.sum(OfferStatsDaily.views), 0),
                                                     func.coalesce(func.sum(OfferStatsDaily.opens), 0))
                                              .where(OfferStatsDaily.shop_id == shop.id, OfferStatsDaily.day == today))).one()
        daily = await session.scalar(select(OfferShopStatsDaily).where(OfferShopStatsDaily.shop_id == shop.id,
                                                                       OfferShopStatsDaily.day == today))
        out.append({"name": shop.name, "today": {"views": int(views), "opens": int(opens), "calls": daily.calls if daily else 0,
                                                 "whatsapp": daily.whatsapp if daily else 0, "maps": daily.maps if daily else 0}})
    return bot.stats_reply(out)


async def answer(session: AsyncSession, settings: Settings, text: str | None, *, mobile: str | None = None,
                 pincode: str | None = None) -> tuple[bot.Reply, str | None]:
    """The reply to one message and the PIN code in use. `mobile` (WhatsApp sender, proven by Meta) enables stats,
    consent and a remembered area; the website passes the visitor's chosen `pincode` instead."""
    intent = bot.parse(text)
    whatsapp = mobile is not None
    contact = None
    now = datetime.now(timezone.utc)
    if whatsapp:
        # Create the row first (two first messages can arrive together), then lock it; FOR UPDATE cannot lock a row
        # that does not exist yet.
        await session.execute(pg_insert(WhatsAppContact).values(mobile=mobile, created_at=now, last_message_at=now)
                              .on_conflict_do_nothing(index_elements=[WhatsAppContact.mobile]))
        contact = await session.get(WhatsAppContact, mobile, with_for_update=True, populate_existing=True)
        contact.last_message_at = now
        pincode = pincode or contact.pincode
    if intent.kind == "offers":
        reply, pincode = await _offers(session, settings, intent, pincode, whatsapp)
    elif intent.kind == "shop":
        reply = await _shops(session, settings, intent.shop)
    elif intent.kind == "stats":
        reply = await _stats(session, mobile)
    elif intent.kind == "optin":
        if contact is None:
            reply = bot.Reply("🔔 To get new offers on WhatsApp, message *send me offers* to our WhatsApp number.",
                              buttons=["offers", "help"])
        else:
            contact.opted_in_at, contact.opted_out_at = now, None
            reply = bot.optin_reply(await area_label(session, pincode))
    elif intent.kind == "optout":
        if contact is not None:
            contact.opted_out_at = now
        reply = bot.optout_reply()
    else:
        reply = bot.help_reply(await area_label(session, pincode), whatsapp)
    if contact is not None and pincode and contact.pincode != pincode:
        contact.pincode = pincode
    await session.commit()
    return reply, pincode


async def first_time(session: AsyncSession, message_id: str) -> bool:
    """Records a WhatsApp message id; False when it was handled already (Meta retries webhooks)."""
    result = await session.execute(pg_insert(WhatsAppInbound).values(message_id=message_id)
                                   .on_conflict_do_nothing().returning(WhatsAppInbound.message_id))
    fresh = result.first() is not None
    await session.commit()
    return fresh


async def purge(session: AsyncSession) -> int:
    now = datetime.now(timezone.utc)
    seen = await session.execute(delete(WhatsAppInbound).where(WhatsAppInbound.received_at < now - timedelta(days=INBOUND_KEEP_DAYS)))
    idle = await session.execute(delete(WhatsAppContact).where(
        WhatsAppContact.last_message_at < now - timedelta(days=CONTACT_IDLE_DAYS),
        or_(WhatsAppContact.opted_in_at.is_(None), WhatsAppContact.opted_out_at.is_not(None))))
    await session.commit()
    return (seen.rowcount or 0) + (idle.rowcount or 0)
