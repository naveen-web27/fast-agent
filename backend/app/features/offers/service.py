"""Namma Ooru Offers data access: public feed and shops, owner publishing, votes, reports, packs and admin moderation."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import Select, and_, case, delete, exists, extract, func, literal, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.core.config import Settings
from app.core.location import proximity_rank
from app.features.offers import rules
from app.features.offers.moderation import check_poster
from app.features.offers.schemas import (AdminOffer, AdminReport, AdminSummary, MenuPageOut, OfferCard, OfferCreate,
                                         OfferDetail, OfferPage, OfferText, OwnerDashboard, OwnerOffer, OwnerShop, PackOut,
                                         Pricing, PublicShop, ShopBrief, ShopDetail, ShopInput, ShopPage)
from app.models.offer import Offer, OfferMember, OfferMenuPage, OfferPack, OfferReport, OfferShop, OfferVote

logger = logging.getLogger(__name__)
API = "/api/v1/offers"
NO_IMAGES = (defer(Offer.poster), defer(Offer.thumb))


class NotFoundError(Exception):
    """Shop, offer or file not found (or not visible to this person)."""


class ConflictError(Exception):
    """The action clashes with current state (no free slot, too many shops, already reported)."""


class PaymentNeededError(Exception):
    """A paid pack is required first."""


class UnavailableError(Exception):
    """Payments are not configured."""


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def pricing(settings: Settings) -> Pricing:
    return Pricing(
        available=bool(settings.razorpay_key_id and settings.razorpay_key_secret)
        and settings.razorpay_offer_pack_amount_paise >= 100,
        pack_amount_paise=settings.razorpay_offer_pack_amount_paise, pack_posters=settings.offer_pack_posters,
        pack_days=settings.offer_pack_days, boost_amount_paise=settings.razorpay_offer_boost_amount_paise,
        boost_days=settings.offer_boost_days, default_days=settings.offer_default_days, max_days=settings.offer_max_days,
        categories=list(rules.CATEGORIES), festivals=list(rules.FESTIVALS),
        max_poster_kb=rules.MAX_POSTER_BYTES // 1000, max_menu_image_kb=rules.MAX_MENU_IMAGE_BYTES // 1000,
        max_menu_images=rules.MAX_MENU_IMAGES, max_menu_pdf_kb=rules.MAX_MENU_PDF_BYTES // 1000,
    )


# ---------- shared shapes ----------


def live_offer(now: datetime):
    return and_(Offer.status == "active", Offer.starts_at <= now, Offer.ends_at > now, OfferShop.status == "active")


def poster_url(offer: Offer, size: str = "full") -> str:
    return f"{API}/posters/{offer.id}?size={size}&v={int(offer.starts_at.timestamp())}"


def brief(shop: OfferShop) -> ShopBrief:
    return ShopBrief(slug=shop.slug, name=shop.name, category=shop.category, area=shop.area, district=shop.district,
                     pincode=shop.pincode)


def hhmm(value) -> str | None:
    return value.strftime("%H:%M") if value else None


def card(offer: Offer, shop: OfferShop, now: datetime) -> OfferCard:
    state, state_time = rules.live_state(now, offer.open_time, offer.close_time, offer.today_status,
                                         offer.today_status_date, offer.today_starts_at)
    return OfferCard(
        id=offer.id, slug=offer.slug, title=offer.title, details=offer.details, discount_label=offer.discount_label,
        coupon_code=offer.coupon_code, order_url=offer.order_url or shop.order_url, video_url=offer.video_url,
        festival=offer.festival, poster_url=poster_url(offer), thumb_url=poster_url(offer, "thumb"),
        starts_at=offer.starts_at, ends_at=offer.ends_at, created_at=offer.created_at,
        boosted=bool(offer.boosted_until and offer.boosted_until > now), like_count=offer.like_count,
        open_time=hhmm(offer.open_time), close_time=hhmm(offer.close_time), live_state=state, live_time=hhmm(state_time),
        shop=brief(shop),
    )


def availability(now: datetime):
    """SQL twin of rules.live_state for sorting: 0 open now, 1 opens later today, 2 closed / out of stock today."""
    today, clock = rules.india_now(now)
    owner_today = Offer.today_status_date == today
    return case(
        (and_(owner_today, Offer.today_status == "out_of_stock"), 2),
        (and_(owner_today, Offer.today_status == "starts_at", Offer.today_starts_at > clock), 1),
        (and_(Offer.open_time.is_not(None), Offer.open_time > clock), 1),
        (and_(Offer.close_time.is_not(None), Offer.close_time <= clock), 2),
        else_=0,
    )


def menu_out(page: OfferMenuPage) -> MenuPageOut:
    return MenuPageOut(id=page.id, kind=page.kind, url=f"{API}/menu/{page.id}", size_bytes=page.size_bytes)


def plan_active_clause(now: datetime):
    return exists().where(OfferPack.shop_id == OfferShop.id, OfferPack.kind == "posters", OfferPack.status == "paid",
                          OfferPack.expires_at > now)


def ever_paid_clause():
    return exists().where(OfferPack.shop_id == OfferShop.id, OfferPack.kind == "posters", OfferPack.status == "paid")


# ---------- public feed ----------


def trend_scores(now: datetime):
    age_hours = extract("epoch", literal(now) - OfferVote.voted_at) / 3600
    return (
        select(OfferVote.offer_id, func.sum(1.0 / (1 + age_hours / 24)).label("score"))
        .where(OfferVote.value == 1, OfferVote.voted_at > now - timedelta(hours=rules.TREND_WINDOW_HOURS))
        .group_by(OfferVote.offer_id)
        .subquery()
    )


def text_filter(query: str):
    pattern = _like(query.strip())
    return or_(Offer.title.ilike(pattern, escape="\\"), Offer.details.ilike(pattern, escape="\\"),
               Offer.discount_label.ilike(pattern, escape="\\"), OfferShop.name.ilike(pattern, escape="\\"),
               OfferShop.area.ilike(pattern, escape="\\"))


async def list_offers(session: AsyncSession, tab: str, page: int, page_size: int, near: str | None = None,
                      near_city: str | None = None, category: str | None = None, query: str | None = None,
                      shop_slug: str | None = None) -> OfferPage:
    now = now_utc()
    stmt: Select = (select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
                    .where(live_offer(now)).options(*NO_IMAGES))
    if category:
        stmt = stmt.where(OfferShop.category == category)
    if shop_slug:
        stmt = stmt.where(OfferShop.slug == shop_slug)
    if query and query.strip():
        stmt = stmt.where(text_filter(query))
    if tab == "ending":
        stmt = stmt.where(Offer.ends_at <= now + timedelta(days=rules.ENDING_SOON_DAYS))
    elif tab == "festival":
        stmt = stmt.where(Offer.festival.is_not(None))
    elif tab == "live":
        stmt = stmt.where(availability(now) == 0)
    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    ordering = []
    nearness = proximity_rank(OfferShop.pincode, OfferShop.district, near, near_city)
    if nearness is not None:
        ordering.append(nearness.desc())
    # Open-now offers first, then later today, then closed / out of stock today.
    ordering.append(availability(now))
    ordering.append(case((Offer.boosted_until > now, 1), else_=0).desc())
    if tab in ("trending", "festival", "live"):
        trend = trend_scores(now)
        stmt = stmt.outerjoin(trend, trend.c.offer_id == Offer.id)
        ordering += [func.coalesce(trend.c.score, 0).desc(), Offer.like_count.desc(), Offer.starts_at.desc()]
    elif tab == "new":
        ordering.append(Offer.starts_at.desc())
    elif tab == "ending":
        ordering.append(Offer.ends_at.asc())
    else:
        ordering += [Offer.like_count.desc(), Offer.starts_at.desc()]
    rows = (await session.execute(stmt.order_by(*ordering, Offer.id).offset((page - 1) * page_size).limit(page_size))).all()
    return OfferPage(results=[card(offer, shop, now) for offer, shop in rows], total=total, page=page, page_size=page_size)


async def _public_shop(session: AsyncSession, shop: OfferShop, now: datetime) -> PublicShop:
    plan_active = await session.scalar(select(exists().where(
        OfferPack.shop_id == shop.id, OfferPack.kind == "posters", OfferPack.status == "paid", OfferPack.expires_at > now)))
    latest = (await session.execute(select(Offer).join(OfferShop, OfferShop.id == Offer.shop_id)
                                    .where(Offer.shop_id == shop.id, live_offer(now)).options(*NO_IMAGES)
                                    .order_by(Offer.starts_at.desc()))).scalars().all()
    return PublicShop(
        **brief(shop).model_dump(), about=shop.about, phone=shop.phone, whatsapp=shop.whatsapp, address=shop.address,
        maps_url=shop.maps_url, order_url=shop.order_url, profile_id=shop.profile_id, plan_active=bool(plan_active),
        cover_url=poster_url(latest[0], "thumb") if latest else None, offer_count=len(latest),
    )


async def get_offer(session: AsyncSession, slug: str) -> OfferDetail:
    now = now_utc()
    row = (await session.execute(select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
                                 .where(Offer.slug == slug, live_offer(now)).options(*NO_IMAGES))).first()
    if row is None:
        raise NotFoundError("This offer has ended or was removed.")
    offer, shop = row
    return OfferDetail(**card(offer, shop, now).model_dump(), shop_detail=await _public_shop(session, shop, now))


async def poster_bytes(session: AsyncSession, offer_id: UUID, thumb: bool, include_hidden: bool = False) -> tuple[bytes, str]:
    offer = await session.get(Offer, offer_id)
    if offer is None:
        raise NotFoundError("Poster not found")
    if not include_hidden:
        shop = await session.get(OfferShop, offer.shop_id)
        if offer.status != "active" or shop is None or shop.status != "active":
            raise NotFoundError("Poster not found")
    return (offer.thumb, "image/jpeg") if thumb else (offer.poster, offer.poster_type)


async def list_shops(session: AsyncSession, page: int, page_size: int, near: str | None = None, near_city: str | None = None,
                     category: str | None = None, query: str | None = None) -> ShopPage:
    """Shop & menu directory: shops that have paid at least once. Shops with a running plan come first."""
    now = now_utc()
    live_count = (select(func.count()).select_from(Offer)
                  .where(Offer.shop_id == OfferShop.id, Offer.status == "active", Offer.starts_at <= now, Offer.ends_at > now)
                  .correlate(OfferShop).scalar_subquery())
    plan = plan_active_clause(now)
    filters = [OfferShop.status == "active", ever_paid_clause()]
    if category:
        filters.append(OfferShop.category == category)
    if query and query.strip():
        pattern = _like(query.strip())
        filters.append(or_(OfferShop.name.ilike(pattern, escape="\\"), OfferShop.area.ilike(pattern, escape="\\"),
                           OfferShop.about.ilike(pattern, escape="\\")))
    total = await session.scalar(select(func.count()).select_from(OfferShop).where(*filters)) or 0
    stmt = select(OfferShop, plan.label("plan_active"), live_count.label("live")).where(*filters)
    ordering = [case((plan, 1), else_=0).desc()]
    nearness = proximity_rank(OfferShop.pincode, OfferShop.district, near, near_city)
    if nearness is not None:
        ordering.append(nearness.desc())
    ordering += [live_count.desc(), OfferShop.name]
    rows = (await session.execute(stmt.order_by(*ordering).offset((page - 1) * page_size).limit(page_size))).all()
    # Newest live poster per shop as its cover (one query for the whole page).
    covers = {shop_id: (offer_id, starts) for shop_id, offer_id, starts in (await session.execute(
        select(Offer.shop_id, Offer.id, Offer.starts_at)
        .where(Offer.shop_id.in_([row[0].id for row in rows]), Offer.status == "active", Offer.starts_at <= now, Offer.ends_at > now)
        .order_by(Offer.shop_id, Offer.starts_at.desc()).distinct(Offer.shop_id))).all()} if rows else {}
    results = []
    for shop, active, live in rows:
        cover = covers.get(shop.id)
        cover_url = f"{API}/posters/{cover[0]}?size=thumb&v={int(cover[1].timestamp())}" if cover else None
        results.append(PublicShop(
            **brief(shop).model_dump(), about=shop.about, phone=shop.phone, whatsapp=shop.whatsapp, address=shop.address,
            maps_url=shop.maps_url, order_url=shop.order_url, profile_id=shop.profile_id, plan_active=bool(active),
            cover_url=cover_url, offer_count=live or 0))
    return ShopPage(results=results, total=total, page=page, page_size=page_size)


async def shop_detail(session: AsyncSession, slug: str) -> ShopDetail:
    now = now_utc()
    shop = await session.scalar(select(OfferShop).where(OfferShop.slug == slug, OfferShop.status == "active", ever_paid_clause()))
    if shop is None:
        raise NotFoundError("Shop not found")
    rows = (await session.execute(select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
                                  .where(Offer.shop_id == shop.id, live_offer(now)).options(*NO_IMAGES)
                                  .order_by(Offer.starts_at.desc()))).all()
    menu = (await session.scalars(select(OfferMenuPage).options(defer(OfferMenuPage.data))
                                  .where(OfferMenuPage.shop_id == shop.id)
                                  .order_by(OfferMenuPage.position, OfferMenuPage.created_at))).all()
    public = await _public_shop(session, shop, now)
    return ShopDetail(**public.model_dump(), offers=[card(offer, row_shop, now) for offer, row_shop in rows],
                      menu=[menu_out(page) for page in menu])


async def menu_bytes(session: AsyncSession, page_id: UUID) -> tuple[bytes, str, str]:
    row = (await session.execute(select(OfferMenuPage, OfferShop.status, OfferShop.slug)
                                 .join(OfferShop, OfferShop.id == OfferMenuPage.shop_id)
                                 .where(OfferMenuPage.id == page_id))).first()
    if row is None or row[1] != "active":
        raise NotFoundError("Menu not found")
    page, _, slug = row
    return page.data, page.content_type, f"menu-{slug}.{'pdf' if page.kind == 'pdf' else page.content_type.split('/')[-1]}"


# ---------- visitors: votes, reports, counters ----------


async def _live_offer_for_update(session: AsyncSession, offer_id: UUID) -> Offer:
    now = now_utc()
    offer = await session.scalar(select(Offer).join(OfferShop, OfferShop.id == Offer.shop_id)
                                 .where(Offer.id == offer_id, live_offer(now)).options(*NO_IMAGES)
                                 .with_for_update(of=Offer))
    if offer is None:
        raise NotFoundError("This offer has ended or was removed.")
    return offer


async def set_vote(session: AsyncSession, auth_user_id: UUID, offer_id: UUID, value: int) -> dict:
    offer = await _live_offer_for_update(session, offer_id)
    vote = await session.get(OfferVote, (offer_id, auth_user_id), with_for_update=True)
    likes, dislikes = rules.vote_change(vote.value if vote else None, value)
    if value == 0:
        if vote is not None:
            await session.delete(vote)
    elif vote is None:
        session.add(OfferVote(offer_id=offer_id, auth_user_id=auth_user_id, value=value, voted_at=now_utc()))
    elif vote.value != value:
        vote.value = value
        vote.voted_at = now_utc()
    offer.like_count = max(offer.like_count + likes, 0)
    offer.dislike_count = max(offer.dislike_count + dislikes, 0)
    await session.commit()
    return {"value": value, "like_count": offer.like_count}


async def my_votes(session: AsyncSession, auth_user_id: UUID, offer_ids: list[UUID]) -> dict[str, int]:
    if not offer_ids:
        return {}
    rows = await session.execute(select(OfferVote.offer_id, OfferVote.value)
                                 .where(OfferVote.auth_user_id == auth_user_id, OfferVote.offer_id.in_(offer_ids)))
    return {str(offer_id): value for offer_id, value in rows}


async def report_offer(session: AsyncSession, settings: Settings, auth_user_id: UUID, offer_id: UUID, reason: str,
                       note: str) -> None:
    # The note is not word-filtered: reports of adult posters naturally use those words, and only admins read it.
    offer = await _live_offer_for_update(session, offer_id)
    session.add(OfferReport(offer_id=offer_id, auth_user_id=auth_user_id, reason=reason, note=note))
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("You have already reported this offer. Thank you — our team will check it.") from exc
    offer.report_count += 1
    if offer.report_count >= max(settings.offer_report_hide_threshold, 1) and offer.status == "active":
        offer.status = "hidden"
        offer.hidden_reason = f"Hidden automatically after {offer.report_count} reports. Waiting for admin review."
    await session.commit()


async def count_offer_event(session: AsyncSession, kind: str, offer_ids: list[UUID]) -> None:
    column = {"view": Offer.view_count, "share": Offer.share_count, "click": Offer.click_count}[kind]
    await session.execute(update(Offer).where(Offer.id.in_(set(offer_ids)))
                          .values({column.key: column + 1}).execution_options(synchronize_session=False))
    await session.commit()


async def count_shop_event(session: AsyncSession, slug: str, kind: str) -> None:
    column = {"view": OfferShop.view_count, "call": OfferShop.call_count, "whatsapp": OfferShop.whatsapp_count,
              "maps": OfferShop.maps_count, "share": OfferShop.share_count}[kind]
    await session.execute(update(OfferShop).where(OfferShop.slug == slug)
                          .values({column.key: column + 1}).execution_options(synchronize_session=False))
    await session.commit()


async def save_member(session: AsyncSession, auth_user_id: UUID, phone: str | None, pincode: str | None) -> dict:
    member = await session.get(OfferMember, auth_user_id)
    if member is None:
        member = OfferMember(auth_user_id=auth_user_id)
        session.add(member)
    member.phone = phone
    if pincode:
        member.pincode = pincode
    member.updated_at = now_utc()
    await session.commit()
    return {"phone": member.phone}


# ---------- owners ----------


async def _owned_shop(session: AsyncSession, auth_user_id: UUID, shop_id: UUID, lock: bool = False) -> OfferShop:
    query = select(OfferShop).where(OfferShop.id == shop_id, OfferShop.owner_auth_id == auth_user_id)
    shop = await session.scalar(query.with_for_update() if lock else query)
    if shop is None:
        raise NotFoundError("Shop not found")
    return shop


async def _owned_offer(session: AsyncSession, auth_user_id: UUID, offer_id: UUID) -> tuple[Offer, OfferShop]:
    row = (await session.execute(select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
                                 .where(Offer.id == offer_id, OfferShop.owner_auth_id == auth_user_id)
                                 .options(*NO_IMAGES).with_for_update(of=Offer))).first()
    if row is None:
        raise NotFoundError("Offer not found")
    return row[0], row[1]


async def _pack_slots(session: AsyncSession, shop_id: UUID, now: datetime, lock: bool = False,
                      exclude: UUID | None = None) -> list[rules.PackSlots]:
    query = select(OfferPack).where(OfferPack.shop_id == shop_id, OfferPack.kind == "posters", OfferPack.status == "paid",
                                    OfferPack.expires_at > now)
    packs = (await session.scalars(query.with_for_update() if lock else query)).all()
    if not packs:
        return []
    used_query = (select(Offer.pack_id, func.count()).where(Offer.pack_id.in_([pack.id for pack in packs]), Offer.ends_at > now)
                  .group_by(Offer.pack_id))
    if exclude is not None:
        used_query = used_query.where(Offer.id != exclude)
    used = dict((await session.execute(used_query)).all())
    return [rules.PackSlots(pack.id, pack.expires_at, pack.slots, used.get(pack.id, 0)) for pack in packs]


async def _check_profile_link(session: AsyncSession, auth_user_id: UUID, profile_id: UUID | None) -> None:
    if profile_id is None:
        return
    from app.features.profiles.service import ProfileAccessError, ProfileNotFoundError, _require_manage
    try:
        await _require_manage(session, auth_user_id, profile_id)
    except (ProfileAccessError, ProfileNotFoundError) as exc:
        raise rules.RuleError("You can only link a RightConnect profile that you manage.") from exc


async def create_shop(session: AsyncSession, settings: Settings, auth_user_id: UUID, payload: ShopInput) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.name, payload.about, payload.address)
    count = await session.scalar(select(func.count()).select_from(OfferShop).where(OfferShop.owner_auth_id == auth_user_id))
    if count >= rules.MAX_SHOPS_PER_OWNER:
        raise ConflictError(f"One account can add up to {rules.MAX_SHOPS_PER_OWNER} shops.")
    await _check_profile_link(session, auth_user_id, payload.profile_id)
    shop = OfferShop(owner_auth_id=auth_user_id, slug=rules.new_slug(), **payload.model_dump())
    session.add(shop)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def update_shop(session: AsyncSession, settings: Settings, auth_user_id: UUID, shop_id: UUID, payload: ShopInput
                      ) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.name, payload.about, payload.address)
    shop = await _owned_shop(session, auth_user_id, shop_id, lock=True)
    if payload.profile_id != shop.profile_id:
        await _check_profile_link(session, auth_user_id, payload.profile_id)
    for key, value in payload.model_dump().items():
        setattr(shop, key, value)
    shop.updated_at = now_utc()
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def _owner_shop(session: AsyncSession, shop: OfferShop, now: datetime, settings: Settings) -> OwnerShop:
    packs = (await session.scalars(select(OfferPack).where(OfferPack.shop_id == shop.id, OfferPack.status == "paid")
                                   .order_by(OfferPack.paid_at.desc()))).all()
    offers = (await session.scalars(select(Offer).options(*NO_IMAGES)
                                    .where(Offer.shop_id == shop.id,
                                           Offer.ends_at > now - timedelta(days=rules.ENDED_KEEP_DAYS))
                                    .order_by(Offer.starts_at.desc()))).all()
    menu = (await session.scalars(select(OfferMenuPage).options(defer(OfferMenuPage.data))
                                  .where(OfferMenuPage.shop_id == shop.id)
                                  .order_by(OfferMenuPage.position, OfferMenuPage.created_at))).all()
    used: dict[UUID, int] = {}
    for offer in offers:
        if offer.ends_at > now:
            used[offer.pack_id] = used.get(offer.pack_id, 0) + 1
    live_packs = [rules.PackSlots(p.id, p.expires_at, p.slots, used.get(p.id, 0))
                  for p in packs if p.kind == "posters" and p.expires_at and p.expires_at > now]
    best = rules.pick_pack(live_packs, now)
    last_end = rules.latest_end(now, best.expires_at, settings.offer_max_days).astimezone(rules.IST).date() if best else None
    return OwnerShop(
        id=shop.id, slug=shop.slug, name=shop.name, category=shop.category, about=shop.about, phone=shop.phone,
        whatsapp=shop.whatsapp, address=shop.address, area=shop.area, district=shop.district, pincode=shop.pincode,
        maps_url=shop.maps_url, order_url=shop.order_url, profile_id=shop.profile_id, status=shop.status,
        admin_note=shop.admin_note, view_count=shop.view_count, call_count=shop.call_count,
        whatsapp_count=shop.whatsapp_count, maps_count=shop.maps_count, share_count=shop.share_count,
        ever_paid=any(p.kind == "posters" for p in packs), free_slots=sum(p.free for p in live_packs), last_end_date=last_end,
        packs=[PackOut(id=p.id, kind=p.kind, slots=p.slots, used=used.get(p.id, 0), days=p.days, amount_paise=p.amount_paise,
                       paid_at=p.paid_at, expires_at=p.expires_at, offer_id=p.offer_id) for p in packs],
        offers=[OwnerOffer(**card(offer, shop, now).model_dump(), status=offer.status, hidden_reason=offer.hidden_reason,
                           live=offer.status == "active" and offer.starts_at <= now < offer.ends_at,
                           view_count=offer.view_count, share_count=offer.share_count, click_count=offer.click_count,
                           boosted_until=offer.boosted_until, pack_id=offer.pack_id) for offer in offers],
        menu=[menu_out(page) for page in menu],
    )


async def dashboard(session: AsyncSession, settings: Settings, auth_user_id: UUID) -> OwnerDashboard:
    now = now_utc()
    shops = (await session.scalars(select(OfferShop).where(OfferShop.owner_auth_id == auth_user_id)
                                   .order_by(OfferShop.created_at))).all()
    member = await session.get(OfferMember, auth_user_id)
    return OwnerDashboard(shops=[await _owner_shop(session, shop, now, settings) for shop in shops],
                          pricing=pricing(settings), member_phone=member.phone if member else None)


def _offer_fields(payload: OfferText) -> dict:
    return payload.model_dump(include={"title", "details", "discount_label", "coupon_code", "order_url", "video_url",
                                       "festival", "open_time", "close_time"})


async def create_offer(session: AsyncSession, settings: Settings, auth_user_id: UUID, shop_id: UUID, payload: OfferCreate
                       ) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.title, payload.details, payload.discount_label, payload.coupon_code)
    poster, poster_type = rules.image_bytes(payload.poster, rules.MAX_POSTER_BYTES)
    thumb, thumb_type = rules.image_bytes(payload.thumb, rules.MAX_THUMB_BYTES, "thumbnail")
    if thumb_type != "image/jpeg":
        raise rules.RuleError("The thumbnail must be a JPG image.")
    shop = await _owned_shop(session, auth_user_id, shop_id)
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    auto_check = await check_poster(settings, thumb, "image/jpeg",
                                    " ".join([payload.title, payload.discount_label, payload.details]))
    now = now_utc()
    await _owned_shop(session, auth_user_id, shop_id, lock=True)
    pack = rules.pick_pack(await _pack_slots(session, shop_id, now, lock=True), now)
    if pack is None:
        raise PaymentNeededError(f"All poster slots are in use. Buy a pack (₹{settings.razorpay_offer_pack_amount_paise // 100} "
                                 f"for {settings.offer_pack_posters} posters, {settings.offer_pack_days} days) "
                                 "or delete a running offer.")
    ends_at = rules.offer_window(now, pack.expires_at, payload.ends_on, settings.offer_default_days, settings.offer_max_days)
    offer = Offer(shop_id=shop_id, pack_id=pack.pack_id, slug=rules.new_slug(), poster=poster, poster_type=poster_type,
                  thumb=thumb, starts_at=now, ends_at=ends_at, auto_check=auto_check, **_offer_fields(payload))
    session.add(offer)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def update_offer(session: AsyncSession, settings: Settings, auth_user_id: UUID, offer_id: UUID, payload: OfferText
                       ) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.title, payload.details, payload.discount_label, payload.coupon_code)
    offer, shop = await _owned_offer(session, auth_user_id, offer_id)
    now = now_utc()
    if offer.ends_at <= now:
        raise ConflictError("This offer has ended. Use “Run again” to post it again.")
    if payload.ends_on is not None:
        pack = await session.get(OfferPack, offer.pack_id)
        offer.ends_at = rules.offer_window(now, pack.expires_at, payload.ends_on, settings.offer_default_days,
                                           settings.offer_max_days, start=offer.starts_at)
    for key, value in _offer_fields(payload).items():
        setattr(offer, key, value)
    offer.updated_at = now
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def set_today_status(session: AsyncSession, settings: Settings, auth_user_id: UUID, offer_id: UUID, status: str,
                           at=None, in_minutes: int | None = None) -> OwnerShop:
    """Owner's status for today (India date). 'live' clears it; any status resets by itself tomorrow."""
    offer, shop = await _owned_offer(session, auth_user_id, offer_id)
    now = now_utc()
    if offer.ends_at <= now or offer.status != "active":
        raise ConflictError("Only running offers can change today's status.")
    today, _ = rules.india_now(now)
    if status == "live":
        offer.today_status = offer.today_status_date = offer.today_starts_at = None
    else:
        offer.today_starts_at = rules.start_time(now, at, in_minutes, offer.close_time) if status == "starts_at" else None
        offer.today_status = status
        offer.today_status_date = today
    offer.updated_at = now
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def relaunch_offer(session: AsyncSession, settings: Settings, auth_user_id: UUID, offer_id: UUID, ends_on) -> OwnerShop:
    offer, shop = await _owned_offer(session, auth_user_id, offer_id)
    now = now_utc()
    if offer.ends_at > now:
        raise ConflictError("This offer is still running.")
    if offer.status != "active" or shop.status != "active":
        raise ConflictError("Hidden offers cannot be posted again.")
    pack = rules.pick_pack(await _pack_slots(session, shop.id, now, lock=True, exclude=offer.id), now)
    if pack is None:
        raise PaymentNeededError("No free poster slot. Buy a pack to run this offer again.")
    offer.pack_id = pack.pack_id
    offer.starts_at = now
    offer.today_status = offer.today_status_date = offer.today_starts_at = None
    offer.ends_at = rules.offer_window(now, pack.expires_at, ends_on, settings.offer_default_days, settings.offer_max_days)
    offer.updated_at = now
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def delete_offer(session: AsyncSession, settings: Settings, auth_user_id: UUID, offer_id: UUID) -> OwnerShop:
    offer, shop = await _owned_offer(session, auth_user_id, offer_id)
    if offer.status == "hidden":
        raise ConflictError("Hidden offers stay until an admin reviews them.")
    await session.delete(offer)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def _menu_shop(session: AsyncSession, auth_user_id: UUID, shop_id: UUID) -> OfferShop:
    shop = await _owned_shop(session, auth_user_id, shop_id, lock=True)
    paid = await session.scalar(select(exists().where(OfferPack.shop_id == shop.id, OfferPack.kind == "posters",
                                                      OfferPack.status == "paid")))
    if not paid:
        raise PaymentNeededError("Menu cards are free after your first poster pack.")
    return shop


async def add_menu_image(session: AsyncSession, settings: Settings, auth_user_id: UUID, shop_id: UUID, image: str) -> OwnerShop:
    shop = await _menu_shop(session, auth_user_id, shop_id)
    data, content_type = rules.image_bytes(image, rules.MAX_MENU_IMAGE_BYTES, "menu image")
    pages = (await session.execute(select(OfferMenuPage.kind, OfferMenuPage.position)
                                   .where(OfferMenuPage.shop_id == shop_id))).all()
    if sum(kind == "image" for kind, _ in pages) >= rules.MAX_MENU_IMAGES:
        raise ConflictError(f"Up to {rules.MAX_MENU_IMAGES} menu images. Delete one to add another.")
    position = max((position for _, position in pages), default=-1) + 1
    session.add(OfferMenuPage(shop_id=shop_id, kind="image", content_type=content_type, data=data, size_bytes=len(data),
                              position=position))
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def add_menu_pdf(session: AsyncSession, settings: Settings, auth_user_id: UUID, shop_id: UUID, raw: bytes) -> OwnerShop:
    shop = await _menu_shop(session, auth_user_id, shop_id)
    data = rules.pdf_bytes(raw)
    await session.execute(delete(OfferMenuPage).where(OfferMenuPage.shop_id == shop_id, OfferMenuPage.kind == "pdf"))
    session.add(OfferMenuPage(shop_id=shop_id, kind="pdf", content_type="application/pdf", data=data, size_bytes=len(data),
                              position=-1))
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def delete_menu_page(session: AsyncSession, settings: Settings, auth_user_id: UUID, page_id: UUID) -> OwnerShop:
    row = (await session.execute(select(OfferMenuPage, OfferShop).join(OfferShop, OfferShop.id == OfferMenuPage.shop_id)
                                 .options(defer(OfferMenuPage.data))
                                 .where(OfferMenuPage.id == page_id, OfferShop.owner_auth_id == auth_user_id))).first()
    if row is None:
        raise NotFoundError("Menu page not found")
    await session.delete(row[0])
    await session.commit()
    return await _owner_shop(session, row[1], now_utc(), settings)


# ---------- packs (Razorpay) ----------


async def new_pack(session: AsyncSession, settings: Settings, auth_user_id: UUID, shop_id: UUID, kind: str,
                   offer_id: UUID | None) -> OfferPack:
    price = pricing(settings)
    amount = price.pack_amount_paise if kind == "posters" else price.boost_amount_paise
    if not price.available or amount < 100:
        raise UnavailableError("Online payment is not available yet. Please try again later.")
    shop = await _owned_shop(session, auth_user_id, shop_id)
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    if kind == "boost":
        now = now_utc()
        offer = await session.scalar(select(Offer.id).join(OfferShop, OfferShop.id == Offer.shop_id)
                                     .where(Offer.id == offer_id, Offer.shop_id == shop_id, live_offer(now)))
        if offer is None:
            raise ConflictError("Choose a running offer to boost.")
    else:
        offer_id = None
    pack = OfferPack(shop_id=shop_id, owner_auth_id=auth_user_id, kind=kind, offer_id=offer_id, amount_paise=amount,
                     slots=settings.offer_pack_posters if kind == "posters" else 0,
                     days=settings.offer_pack_days if kind == "posters" else settings.offer_boost_days)
    session.add(pack)
    await session.flush()
    return pack


async def activate_pack(session: AsyncSession, pack: OfferPack, payment_id: str) -> None:
    """Idempotent: marks the pack paid and, for a boost, lifts the offer. The caller commits."""
    if pack.status == "paid":
        return
    now = now_utc()
    pack.status = "paid"
    pack.razorpay_payment_id = payment_id
    pack.paid_at = now
    pack.expires_at = now + timedelta(days=pack.days)
    if pack.kind == "boost" and pack.offer_id:
        offer = await session.get(Offer, pack.offer_id, options=NO_IMAGES, with_for_update=True)
        if offer is not None:
            offer.boosted_until = rules.boost_until(now, offer.boosted_until, pack.days)


# ---------- admin ----------


async def admin_summary(session: AsyncSession) -> AdminSummary:
    now = now_utc()
    since = now - timedelta(days=30)
    shops = await session.scalar(select(func.count()).select_from(OfferShop)) or 0
    live = await session.scalar(select(func.count()).select_from(Offer).join(OfferShop, OfferShop.id == Offer.shop_id)
                                .where(live_offer(now))) or 0
    hidden = await session.scalar(select(func.count()).select_from(Offer).where(Offer.status == "hidden")) or 0
    packs, revenue = (await session.execute(select(func.count(), func.coalesce(func.sum(OfferPack.amount_paise), 0))
                                            .where(OfferPack.status == "paid", OfferPack.paid_at >= since))).one()
    return AdminSummary(shops=shops, live_offers=live, hidden_offers=hidden, paid_packs_30d=packs, revenue_paise_30d=revenue)


async def admin_offers(session: AsyncSession, view: str, query: str | None, limit: int = 200) -> list[AdminOffer]:
    now = now_utc()
    stmt = select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id).options(*NO_IMAGES)
    if view == "flagged":
        stmt = stmt.where(or_(Offer.status == "hidden", Offer.report_count > 0, Offer.auto_check == "error",
                              Offer.dislike_count > Offer.like_count))
    elif view == "live":
        stmt = stmt.where(live_offer(now))
    elif view == "hidden":
        stmt = stmt.where(or_(Offer.status == "hidden", OfferShop.status == "hidden"))
    if query and query.strip():
        stmt = stmt.where(text_filter(query))
    rows = (await session.execute(stmt.order_by(Offer.report_count.desc(), Offer.dislike_count.desc(), Offer.created_at.desc())
                                  .limit(limit))).all()
    return [AdminOffer(
        id=o.id, slug=o.slug, title=o.title, discount_label=o.discount_label, details=o.details, status=o.status,
        hidden_reason=o.hidden_reason, auto_check=o.auto_check, thumb_url=f"/api/v1/admin/offers/{o.id}/poster",
        shop_id=s.id, shop_name=s.name, shop_slug=s.slug, shop_status=s.status, pincode=s.pincode, like_count=o.like_count,
        dislike_count=o.dislike_count, report_count=o.report_count, view_count=o.view_count, starts_at=o.starts_at,
        ends_at=o.ends_at, created_at=o.created_at) for o, s in rows]


async def admin_reports(session: AsyncSession, offer_id: UUID) -> list[AdminReport]:
    rows = (await session.scalars(select(OfferReport).where(OfferReport.offer_id == offer_id)
                                  .order_by(OfferReport.created_at.desc()))).all()
    return [AdminReport(id=r.id, offer_id=r.offer_id, reason=r.reason, note=r.note, created_at=r.created_at) for r in rows]


async def admin_set_offer(session: AsyncSession, offer_id: UUID, status: str, note: str) -> None:
    offer = await session.get(Offer, offer_id, options=NO_IMAGES, with_for_update=True)
    if offer is None:
        raise NotFoundError("Offer not found")
    offer.status = status
    offer.hidden_reason = (note or "Hidden by RightConnect admin.") if status == "hidden" else None
    if status == "active":
        # Reviewed and approved: earlier reports no longer count toward auto-hiding.
        await session.execute(delete(OfferReport).where(OfferReport.offer_id == offer_id))
        offer.report_count = 0
    offer.updated_at = now_utc()
    await session.commit()


async def admin_set_shop(session: AsyncSession, shop_id: UUID, status: str, note: str) -> None:
    shop = await session.get(OfferShop, shop_id, with_for_update=True)
    if shop is None:
        raise NotFoundError("Shop not found")
    shop.status = status
    shop.admin_note = (note or "Hidden by RightConnect admin.") if status == "hidden" else None
    shop.updated_at = now_utc()
    await session.commit()


# ---------- housekeeping ----------


async def purge(session: AsyncSession) -> tuple[int, int]:
    """Delete posters that ended more than ENDED_KEEP_DAYS ago (hidden ones after 30 days, for admin review) and
    checkouts never paid within two days."""
    now = now_utc()
    offers = await session.execute(delete(Offer).where(or_(
        and_(Offer.status == "active", Offer.ends_at < now - timedelta(days=rules.ENDED_KEEP_DAYS)),
        Offer.ends_at < now - timedelta(days=30))))
    packs = await session.execute(delete(OfferPack).where(OfferPack.status == "pending",
                                                          OfferPack.created_at < now - timedelta(days=2)))
    await session.commit()
    return offers.rowcount or 0, packs.rowcount or 0
