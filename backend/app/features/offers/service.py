"""Namma Ooru Offers data access: public feed and shops, owner publishing, votes, reports, packs and admin moderation."""
from __future__ import annotations

import hashlib
import logging
import re
import secrets
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import Select, and_, case, delete, exists, extract, func, literal, or_, select, true, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.core.config import Settings
from app.core.location import proximity_rank
from app.features.offers import analytics_service, rules
from app.features.offers.moderation import check_poster
from app.features.showcases.links import parse_video_link
from app.features.offers.schemas import (AdminOffer, AdminReport, AdminSummary, BannerInput, BannerOut, GrantPackInput,
                                         ImageInput, MenuPageOut, OfferCard, OfferCreate, OfferDetail, OfferImageOut, OfferPage,
                                         OfferText, OwnerDashboard,
                                         OwnerOffer, OwnerShop, OwnerVideo, PackOut, Pricing, PublicShop, QrShop, ReviewInput,
                                         ReviewOut, ReviewPage, ReviewResult, ShopBrief, ShopDetail, ContactOut, ContactPage,
                                         DrawEntryOut, DrawEntryPage, DrawInput, DrawOut, DrawWinnerPublic, PublicDraw,
                                         ClaimInput, EarnInput, JoinCardInput, LoyaltyEntryOut, LoyaltyInput, RedeemInput,
                                         RedemptionOut, RedemptionPage, MyRedeemCode,
                                         LoyaltyPage, LoyaltyPublic, LoyaltyTier, MonthTotal, MyCard, OwnerCard,
                                         ShopInput, ShopPage, SpotlightItem, SpotlightOut, VideoCard, VideoCreate, VideoPage,
                                         VideoText)
from app.models.offer import (Offer, OfferBanner, OfferDraw, OfferDrawEntry, OfferImage, OfferLoyaltyCard, OfferLoyaltyEntry,
                              OfferMember, OfferVideoLike,
                              OfferMenuPage, OfferPack, OfferRedemption, OfferReport, OfferReview, OfferShop, OfferShopContact,
                              OfferVideo,
                              OfferVote)

logger = logging.getLogger(__name__)
API = "/api/v1/offers"
NO_IMAGES = (defer(Offer.poster), defer(Offer.thumb))


class NotFoundError(Exception):
    """Shop, offer or file not found (or not visible to this person)."""


class ConflictError(Exception):
    """The action clashes with current state (no free slot, too many shops, already reported)."""


class MobileNeededError(Exception):
    """The caller must verify their WhatsApp number first (HTTP 428; the page opens WhatsApp verification and retries).
    Raised only while WhatsApp sign-in is set up (Settings.whatsapp_signin)."""


class ForbiddenError(Exception):
    """Admin-only action."""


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
        pack_days=settings.offer_pack_days, pack_videos=settings.offer_pack_videos, free_publishes=settings.offer_free_publishes,
        free_days=settings.offer_free_days, free_videos=settings.offer_free_videos,
        qr_amount_paise=settings.razorpay_offer_qr_amount_paise, qr_days=settings.offer_qr_days,
        qr_trial_days=settings.offer_qr_trial_days, max_draw_days=rules.MAX_DRAW_DAYS, boost_amount_paise=settings.razorpay_offer_boost_amount_paise,
        boost_days=settings.offer_boost_days, default_days=settings.offer_default_days, max_days=settings.offer_max_days,
        categories=list(rules.CATEGORIES), festivals=list(rules.FESTIVALS),
        product_types={category: list(types) for category, types in rules.PRODUCT_TYPES.items()},
        max_poster_kb=rules.MAX_POSTER_BYTES // 1000, max_menu_image_kb=rules.MAX_MENU_IMAGE_BYTES // 1000,
        max_menu_images=rules.MAX_MENU_IMAGES, max_menu_pdf_kb=rules.MAX_MENU_PDF_BYTES // 1000,
    )


# ---------- shared shapes ----------


def live_offer(now: datetime):
    return and_(Offer.status == "active", Offer.paused_at.is_(None), Offer.starts_at <= now, Offer.ends_at > now,
                OfferShop.status == "active")


def poster_url(offer: Offer, size: str = "full") -> str:
    # updated_at changes when the first image is replaced, so browsers fetch the new one.
    return f"{API}/posters/{offer.id}?size={size}&v={int(offer.updated_at.timestamp())}"


def image_url(image_id: UUID, size: str = "full") -> str:
    return f"{API}/offer-images/{image_id}?size={size}"


async def extra_images(session: AsyncSession, offer_ids: list[UUID]) -> dict[UUID, list[UUID]]:
    """2nd/3rd swipe image ids per offer, in order (image bytes are not loaded)."""
    if not offer_ids:
        return {}
    rows = await session.execute(select(OfferImage.offer_id, OfferImage.id).where(OfferImage.offer_id.in_(offer_ids))
                                 .order_by(OfferImage.offer_id, OfferImage.position, OfferImage.created_at))
    found: dict[UUID, list[UUID]] = {}
    for offer_id, image_id in rows:
        found.setdefault(offer_id, []).append(image_id)
    return found


def brief(shop: OfferShop) -> ShopBrief:
    rating = rules.public_rating(shop.show_rating, shop.rating_avg, shop.rating_count)
    return ShopBrief(slug=shop.slug, name=shop.name, category=shop.category, area=shop.area, district=shop.district,
                     pincode=shop.pincode, verified=shop.phone_verified_at is not None,
                     rating=rating[0] if rating else None, rating_count=rating[1] if rating else 0)


def _rating_values(shop_id) -> dict:
    """Columns for UPDATE offer_shops: the shop's current review average and count."""
    return {"rating_avg": select(func.round(func.avg(OfferReview.rating), 1)).where(OfferReview.shop_id == shop_id).scalar_subquery(),
            "rating_count": select(func.count()).select_from(OfferReview).where(OfferReview.shop_id == shop_id).scalar_subquery()}


async def refresh_rating(session: AsyncSession, shop_id: UUID) -> None:
    await session.execute(update(OfferShop).where(OfferShop.id == shop_id).values(**_rating_values(shop_id))
                          .execution_options(synchronize_session=False))


def hhmm(value) -> str | None:
    return value.strftime("%H:%M") if value else None


def card(offer: Offer, shop: OfferShop, now: datetime, extras: dict[UUID, list[UUID]] | None = None) -> OfferCard:
    state, state_time = rules.live_state(now, offer.open_time, offer.close_time, offer.today_status,
                                         offer.today_status_date, offer.today_starts_at)
    if rules.redeem_full(offer.redeem_limit, offer.redeem_count):
        state, state_time = "sold_out", None
    booking = offer.redeem_limit is not None and offer.redeem_mode == "whatsapp"
    return OfferCard(
        id=offer.id, slug=offer.slug, title=offer.title, details=offer.details, discount_label=offer.discount_label,
        coupon_code=offer.coupon_code, order_url=offer.order_url or shop.order_url, video_url=offer.video_url,
        festival=offer.festival, tags=list(offer.tags or []), deal_type=offer.deal_type,
        deal_auto=offer.deal_source == "auto" and offer.deal_type is not None, discount_pct=offer.discount_pct, poster_url=poster_url(offer), thumb_url=poster_url(offer, "thumb"),
        redeem_limit=offer.redeem_limit, redeem_count=offer.redeem_count, redeem_mode=offer.redeem_mode,
        book_whatsapp=(shop.whatsapp or shop.phone) if booking else None,
        starts_at=offer.starts_at, ends_at=offer.ends_at, created_at=offer.created_at,
        boosted=bool(offer.boosted_until and offer.boosted_until > now), like_count=offer.like_count,
        open_time=hhmm(offer.open_time), close_time=hhmm(offer.close_time), live_state=state, live_time=hhmm(state_time),
        images=[OfferImageOut(id="cover", url=poster_url(offer), thumb_url=poster_url(offer, "thumb")),
                *(OfferImageOut(id=str(image_id), url=image_url(image_id), thumb_url=image_url(image_id, "thumb"))
                  for image_id in (extras or {}).get(offer.id, []))],
        shop=brief(shop),
    )


def availability(now: datetime):
    """SQL twin of rules.live_state for sorting: 0 open now, 1 opens later today, 2 closed / out of stock today."""
    today, clock = rules.india_now(now)
    owner_today = Offer.today_status_date == today
    return case(
        (and_(Offer.redeem_limit.is_not(None), Offer.redeem_count >= Offer.redeem_limit), 2),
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


def tag_text():
    return func.array_to_string(Offer.tags, " ")


def text_filter(query: str):
    pattern = _like(query.strip())
    return or_(Offer.title.ilike(pattern, escape="\\"), Offer.details.ilike(pattern, escape="\\"),
               Offer.discount_label.ilike(pattern, escape="\\"), OfferShop.name.ilike(pattern, escape="\\"),
               OfferShop.area.ilike(pattern, escape="\\"), tag_text().ilike(pattern, escape="\\"))


def product_filter(product: str):
    """Offers tagged with this product type, or whose text mentions one of its words (older offers have no tags)."""
    columns = (Offer.title, Offer.details, Offer.discount_label, tag_text())
    words = rules.product_words(product)
    if words:
        mentions = [column.op("~*")(rules.word_regex(word)) for word in words for column in columns]
    else:
        mentions = [column.ilike(_like(product), escape="\\") for column in columns]
    return or_(Offer.tags.contains([product]), *mentions)


async def list_offers(session: AsyncSession, tab: str, page: int, page_size: int, near: str | None = None,
                      near_city: str | None = None, category: str | None = None, query: str | None = None,
                      shop_slug: str | None = None, product: str | None = None, deal: str | None = None,
                      min_discount: int | None = None) -> OfferPage:
    now = now_utc()
    product = rules.tag(product)
    stmt: Select = (select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
                    .where(live_offer(now)).options(*NO_IMAGES))
    if category:
        stmt = stmt.where(OfferShop.category == category)
    if product:
        stmt = stmt.where(product_filter(product))
    if shop_slug:
        stmt = stmt.where(OfferShop.slug == shop_slug)
    if query and query.strip():
        stmt = stmt.where(text_filter(query))
    if deal:
        stmt = stmt.where(Offer.deal_type == deal)
    if min_discount:
        stmt = stmt.where(Offer.discount_pct >= min_discount)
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
    if product:
        # Offers the owner tagged with this product type before those that only mention it.
        ordering.append(case((Offer.tags.contains([product]), 0), else_=1))
    if deal or min_discount:
        # Owner-confirmed deal types before detected ones; bigger discounts first.
        ordering.append(case((Offer.deal_source == "owner", 0), else_=1))
        ordering.append(func.coalesce(Offer.discount_pct, 0).desc())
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
    extras = await extra_images(session, [offer.id for offer, _ in rows])
    return OfferPage(results=[card(offer, shop, now, extras) for offer, shop in rows], total=total, page=page,
                     page_size=page_size)


async def _public_shop(session: AsyncSession, shop: OfferShop, now: datetime) -> PublicShop:
    plan_active = await session.scalar(select(exists().where(
        OfferPack.shop_id == shop.id, OfferPack.kind == "posters", OfferPack.status == "paid", OfferPack.expires_at > now)))
    latest = (await session.execute(select(Offer).join(OfferShop, OfferShop.id == Offer.shop_id)
                                    .where(Offer.shop_id == shop.id, live_offer(now)).options(*NO_IMAGES)
                                    .order_by(Offer.starts_at.desc()))).scalars().all()
    return PublicShop(
        **brief(shop).model_dump(), about=shop.about, phone=shop.phone, whatsapp=shop.whatsapp, address=shop.address,
        maps_url=shop.maps_url, order_url=shop.order_url, takes_orders=shop.takes_orders, home_delivery=shop.home_delivery,
        table_booking=shop.table_booking, order_note=shop.order_note, profile_id=shop.profile_id, plan_active=bool(plan_active),
        cover_url=poster_url(latest[0], "thumb") if latest else None, offer_count=len(latest),
    )


async def get_offer(session: AsyncSession, slug: str) -> OfferDetail:
    now = now_utc()
    row = (await session.execute(select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
                                 .where(Offer.slug == slug, live_offer(now)).options(*NO_IMAGES))).first()
    if row is None:
        raise NotFoundError("This offer has ended or was removed.")
    offer, shop = row
    extras = await extra_images(session, [offer.id])
    return OfferDetail(**card(offer, shop, now, extras).model_dump(), shop_detail=await _public_shop(session, shop, now))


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
                     category: str | None = None, query: str | None = None, min_rating: float | None = None) -> ShopPage:
    """Shop & menu directory: shops that have paid at least once. Shops with a running plan come first."""
    now = now_utc()
    live_count = (select(func.count()).select_from(Offer)
                  .where(Offer.shop_id == OfferShop.id, Offer.status == "active", Offer.paused_at.is_(None),
                         Offer.starts_at <= now, Offer.ends_at > now)
                  .correlate(OfferShop).scalar_subquery())
    plan = plan_active_clause(now)
    filters = [OfferShop.status == "active", ever_paid_clause()]
    if category:
        filters.append(OfferShop.category == category)
    if min_rating:
        filters += [OfferShop.show_rating.is_(True), OfferShop.rating_count >= rules.RATING_MIN_REVIEWS,
                    OfferShop.rating_avg >= min_rating]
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
    if min_rating:
        ordering.append(OfferShop.rating_avg.desc())
    ordering += [live_count.desc(), OfferShop.name]
    rows = (await session.execute(stmt.order_by(*ordering).offset((page - 1) * page_size).limit(page_size))).all()
    # Newest live poster per shop as its cover (one query for the whole page).
    covers = {shop_id: (offer_id, changed) for shop_id, offer_id, changed in (await session.execute(
        select(Offer.shop_id, Offer.id, Offer.updated_at)
        .where(Offer.shop_id.in_([row[0].id for row in rows]), Offer.status == "active", Offer.paused_at.is_(None),
               Offer.starts_at <= now, Offer.ends_at > now)
        .order_by(Offer.shop_id, Offer.starts_at.desc()).distinct(Offer.shop_id))).all()} if rows else {}
    results = []
    for shop, active, live in rows:
        cover = covers.get(shop.id)
        cover_url = f"{API}/posters/{cover[0]}?size=thumb&v={int(cover[1].timestamp())}" if cover else None
        results.append(PublicShop(
            **brief(shop).model_dump(), about=shop.about, phone=shop.phone, whatsapp=shop.whatsapp, address=shop.address,
            maps_url=shop.maps_url, order_url=shop.order_url, takes_orders=shop.takes_orders, home_delivery=shop.home_delivery,
            table_booking=shop.table_booking, order_note=shop.order_note, profile_id=shop.profile_id, plan_active=bool(active),
            cover_url=cover_url, offer_count=live or 0))
    return ShopPage(results=results, total=total, page=page, page_size=page_size)


async def shop_detail(session: AsyncSession, slug: str, settings: Settings) -> ShopDetail:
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
    videos = (await session.scalars(select(OfferVideo).options(defer(OfferVideo.cover))
                                    .where(OfferVideo.shop_id == shop.id, OfferVideo.status == "active",
                                           OfferVideo.starts_at <= now, OfferVideo.ends_at > now)
                                    .order_by(OfferVideo.starts_at.desc()))).all()
    public = await _public_shop(session, shop, now)
    extras = await extra_images(session, [offer.id for offer, _ in rows])
    loyalty = _loyalty_public(shop) if shop.loyalty_mode and await _qr_open(session, settings, shop, now, start_trial=False) else None
    return ShopDetail(**public.model_dump(), offers=[card(offer, row_shop, now, extras) for offer, row_shop in rows],
                      menu=[menu_out(page) for page in menu], videos=[video_card(video, shop) for video in videos], loyalty=loyalty)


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


# ---------- owners (and admins acting for owners) ----------


@dataclass(frozen=True)
class Actor:
    """Who is calling an owner endpoint. Admins can manage every shop. `mobile` = WhatsApp-verified mobile or None."""
    auth_id: UUID
    is_admin: bool = False
    mobile: str | None = None


def owner_clause(actor: Actor):
    return true() if actor.is_admin else OfferShop.owner_auth_id == actor.auth_id


def _require_admin(actor: Actor) -> None:
    if not actor.is_admin:
        raise ForbiddenError("Only RightConnect admins can do this.")


async def _owned_shop(session: AsyncSession, actor: Actor, shop_id: UUID, lock: bool = False) -> OfferShop:
    query = select(OfferShop).where(OfferShop.id == shop_id, owner_clause(actor))
    shop = await session.scalar(query.with_for_update() if lock else query)
    if shop is None:
        raise NotFoundError("Shop not found")
    return shop


async def _owned_offer(session: AsyncSession, actor: Actor, offer_id: UUID, lock: bool = True) -> tuple[Offer, OfferShop]:
    query = (select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
             .where(Offer.id == offer_id, owner_clause(actor)).options(*NO_IMAGES))
    row = (await session.execute(query.with_for_update(of=Offer) if lock else query)).first()
    if row is None:
        raise NotFoundError("Offer not found")
    return row[0], row[1]


async def _pack_slots(session: AsyncSession, shop_id: UUID, now: datetime, lock: bool = False,
                      exclude: UUID | None = None, videos: bool = False) -> list[rules.PackSlots]:
    """Live poster packs with poster slots used (or, with videos=True, video slots used)."""
    query = select(OfferPack).where(OfferPack.shop_id == shop_id, OfferPack.kind == "posters", OfferPack.status == "paid",
                                    OfferPack.expires_at > now)
    packs = (await session.scalars(query.with_for_update() if lock else query)).all()
    if not packs:
        return []
    model = OfferVideo if videos else Offer
    used_query = (select(model.pack_id, func.count()).where(model.pack_id.in_([pack.id for pack in packs]), model.ends_at > now)
                  .group_by(model.pack_id))
    if exclude is not None:
        used_query = used_query.where(model.id != exclude)
    used = dict((await session.execute(used_query)).all())
    return [rules.PackSlots(pack.id, pack.expires_at, pack.video_slots if videos else pack.slots, used.get(pack.id, 0))
            for pack in packs]


async def _check_profile_link(session: AsyncSession, actor: Actor, profile_id: UUID | None) -> None:
    if profile_id is None or actor.is_admin:
        return
    from app.features.profiles.service import ProfileAccessError, ProfileNotFoundError, _require_manage
    try:
        await _require_manage(session, actor.auth_id, profile_id)
    except (ProfileAccessError, ProfileNotFoundError) as exc:
        raise rules.RuleError("You can only link a RightConnect profile that you manage.") from exc


def _shop_fields(payload: ShopInput) -> dict:
    # show_rating left out (older apps) keeps the current choice.
    return payload.model_dump(exclude={"owner_email"} | ({"show_rating"} if payload.show_rating is None else set()))


def _owner_number(shop: OfferShop, actor: Actor) -> bool:
    """The owner (not an admin acting for them) has this shop's phone or WhatsApp as their WhatsApp-verified mobile."""
    return bool(actor.mobile and not actor.is_admin and shop.owner_auth_id == actor.auth_id
                and actor.mobile in (shop.phone, shop.whatsapp))


def _sync_verified(shop: OfferShop, actor: Actor, now: datetime, numbers_changed: bool = False) -> bool:
    """Keep the "Verified shop" mark right: set when the owner's verified mobile is the shop's number, cleared when the
    shop's numbers change to ones they have not verified. Returns True if it changed."""
    before = shop.phone_verified_at
    if _owner_number(shop, actor):
        shop.phone_verified_at = before if before and not numbers_changed else now
    elif numbers_changed:
        shop.phone_verified_at = None
    return shop.phone_verified_at != before


async def create_shop(session: AsyncSession, settings: Settings, actor: Actor, payload: ShopInput) -> OwnerShop:
    """Owners add their own shop. Admins can add one for an owner's Google email; it moves to them when they sign in."""
    rules.check_text(settings.offer_blocked_words, payload.name, payload.about, payload.address, payload.order_note)
    if payload.owner_email and not actor.is_admin:
        raise ForbiddenError("Only RightConnect admins can set the owner's email.")
    if not actor.is_admin:
        count = await session.scalar(select(func.count()).select_from(OfferShop).where(OfferShop.owner_auth_id == actor.auth_id))
        if count >= rules.MAX_SHOPS_PER_OWNER:
            raise ConflictError(f"One account can add up to {rules.MAX_SHOPS_PER_OWNER} shops.")
    await _check_profile_link(session, actor, payload.profile_id)
    shop = OfferShop(slug=rules.new_slug(), owner_email=payload.owner_email,
                     owner_auth_id=None if payload.owner_email else actor.auth_id, **_shop_fields(payload))
    _sync_verified(shop, actor, now_utc())
    session.add(shop)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def update_shop(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, payload: ShopInput
                      ) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.name, payload.about, payload.address, payload.order_note)
    if payload.owner_email and not actor.is_admin:
        raise ForbiddenError("Only RightConnect admins can change the owner's email.")
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    if payload.profile_id != shop.profile_id:
        await _check_profile_link(session, actor, payload.profile_id)
    numbers = (shop.phone, shop.whatsapp)
    for key, value in _shop_fields(payload).items():
        setattr(shop, key, value)
    _sync_verified(shop, actor, now_utc(), numbers_changed=(shop.phone, shop.whatsapp) != numbers)
    # A new owner email hands the shop over: the next person to sign in with that email gets it.
    if payload.owner_email and payload.owner_email != (shop.owner_email or "").lower():
        shop.owner_email = payload.owner_email
        shop.owner_auth_id = None
    shop.updated_at = now_utc()
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def claim_shops(session: AsyncSession, auth_id: UUID, email: str) -> int:
    """Give unclaimed admin-added shops for this verified email (and their packs) to this account."""
    shop_ids = (await session.scalars(
        update(OfferShop).where(OfferShop.owner_auth_id.is_(None), func.lower(OfferShop.owner_email) == email.lower())
        .values(owner_auth_id=auth_id, updated_at=now_utc()).returning(OfferShop.id)
        .execution_options(synchronize_session=False))).all()
    if shop_ids:
        await session.execute(update(OfferPack).where(OfferPack.shop_id.in_(shop_ids), OfferPack.owner_auth_id.is_(None))
                              .values(owner_auth_id=auth_id).execution_options(synchronize_session=False))
        await session.commit()
    return len(shop_ids)


async def has_unclaimed_shops(session: AsyncSession) -> bool:
    return bool(await session.scalar(select(exists().where(OfferShop.owner_auth_id.is_(None)))))


async def grant_pack(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, payload: GrantPackInput
                     ) -> OwnerShop:
    """Admin gives a poster pack for a fee collected offline (cash/UPI); the amount is recorded for reports."""
    _require_admin(actor)
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    now = now_utc()
    if payload.kind == "qr":
        days = payload.days or settings.offer_qr_days
        start = rules.qr_plan_start(now, await _qr_until(session, shop.id, now))
        session.add(OfferPack(shop_id=shop.id, owner_auth_id=shop.owner_auth_id, kind="qr", source="admin",
                              amount_paise=payload.amount_paise, slots=0, video_slots=0, days=days, status="paid", paid_at=now,
                              expires_at=start + timedelta(days=days), note=payload.note or None, granted_by_auth_id=actor.auth_id))
        await session.commit()
        return await _owner_shop(session, shop, now_utc(), settings)
    days = payload.days or settings.offer_pack_days
    session.add(OfferPack(
        shop_id=shop.id, owner_auth_id=shop.owner_auth_id, kind="posters", source="admin", amount_paise=payload.amount_paise,
        slots=payload.slots or settings.offer_pack_posters,
        video_slots=settings.offer_pack_videos if payload.video_slots is None else payload.video_slots,
        days=days, status="paid", paid_at=now, expires_at=now + timedelta(days=days), note=payload.note or None,
        granted_by_auth_id=actor.auth_id))
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def _owner_shop(session: AsyncSession, shop: OfferShop, now: datetime, settings: Settings) -> OwnerShop:
    packs = (await session.scalars(select(OfferPack).where(OfferPack.shop_id == shop.id, OfferPack.status == "paid")
                                   .order_by(OfferPack.paid_at.desc()))).all()
    offers = (await session.scalars(select(Offer).options(*NO_IMAGES)
                                    .where(Offer.shop_id == shop.id,
                                           Offer.ends_at > now - timedelta(days=rules.ENDED_KEEP_DAYS))
                                    .order_by(Offer.starts_at.desc()))).all()
    videos = (await session.scalars(select(OfferVideo).options(defer(OfferVideo.cover))
                                    .where(OfferVideo.shop_id == shop.id,
                                           OfferVideo.ends_at > now - timedelta(days=rules.ENDED_KEEP_DAYS))
                                    .order_by(OfferVideo.starts_at.desc()))).all()
    banners = (await session.scalars(select(OfferBanner).where(OfferBanner.offer_id.in_([o.id for o in offers]),
                                                               OfferBanner.ends_at > now)
                                     .order_by(OfferBanner.pincode, OfferBanner.position))).all() if offers else []
    menu = (await session.scalars(select(OfferMenuPage).options(defer(OfferMenuPage.data))
                                  .where(OfferMenuPage.shop_id == shop.id)
                                  .order_by(OfferMenuPage.position, OfferMenuPage.created_at))).all()
    extras = await extra_images(session, [offer.id for offer in offers])
    qr_until = max((p.expires_at for p in packs if p.kind == "qr" and p.expires_at and p.expires_at > now), default=None)
    review_count, review_sum, reviews_new = (await session.execute(
        select(func.count(), func.coalesce(func.sum(OfferReview.rating), 0),
               func.count().filter(OfferReview.created_at > shop.reviews_seen_at) if shop.reviews_seen_at else func.count())
        .where(OfferReview.shop_id == shop.id))).one()
    free_used, free_running = await _free_usage(session, shop, now)
    free_left, _ = rules.free_offer(free_used, free_running, settings.offer_free_publishes)
    used: dict[UUID, int] = {}
    for offer in offers:
        if offer.ends_at > now:
            used[offer.pack_id] = used.get(offer.pack_id, 0) + 1
    used_videos: dict[UUID, int] = {}
    for video in videos:
        if video.ends_at > now:
            used_videos[video.pack_id] = used_videos.get(video.pack_id, 0) + 1
    live = [p for p in packs if p.kind == "posters" and p.expires_at and p.expires_at > now]
    live_packs = [rules.PackSlots(p.id, p.expires_at, p.slots, used.get(p.id, 0)) for p in live]
    best = rules.pick_pack(live_packs, now)
    last_end = rules.latest_end(now, best.expires_at, settings.offer_max_days).astimezone(rules.IST).date() if best else None
    video_packs = [rules.PackSlots(p.id, p.expires_at, p.video_slots, used_videos.get(p.id, 0)) for p in live]
    best_video = rules.pick_pack(video_packs, now)
    video_last_end = (rules.latest_end(now, best_video.expires_at, settings.offer_max_days).astimezone(rules.IST).date()
                      if best_video else None)
    pack_ends = {p.id: p.expires_at for p in packs if p.expires_at}

    def max_end(item: Offer | OfferVideo, slots: list[rules.PackSlots]) -> date | None:
        """Latest end the owner can pick for a running item: its own pack or a newer one with a free slot."""
        ends = [pack_ends.get(item.pack_id)] + [slot.expires_at for slot in slots if slot.pack_id != item.pack_id and slot.free > 0]
        latest = max((end for end in ends if end), default=None)
        return rules.latest_end(item.starts_at, latest, settings.offer_max_days).astimezone(rules.IST).date() if latest else None
    by_offer: dict[UUID, list[BannerOut]] = {}
    for banner in banners:
        by_offer.setdefault(banner.offer_id, []).append(BannerOut(
            id=banner.id, pincode=banner.pincode, starts_at=banner.starts_at, ends_at=banner.ends_at, position=banner.position,
            amount_paise=banner.amount_paise, note=banner.note))
    return OwnerShop(
        id=shop.id, slug=shop.slug, name=shop.name, phone_verified=shop.phone_verified_at is not None, show_rating=shop.show_rating, category=shop.category, about=shop.about, phone=shop.phone,
        whatsapp=shop.whatsapp, address=shop.address, area=shop.area, district=shop.district, pincode=shop.pincode,
        maps_url=shop.maps_url, order_url=shop.order_url, profile_id=shop.profile_id, status=shop.status,
        admin_note=shop.admin_note, owner_email=shop.owner_email, claimed=shop.owner_auth_id is not None,
        view_count=shop.view_count, call_count=shop.call_count,
        whatsapp_count=shop.whatsapp_count, maps_count=shop.maps_count, share_count=shop.share_count,
        ever_paid=any(p.kind == "posters" for p in packs), free_slots=sum(p.free for p in live_packs),
        free_video_slots=sum(max(p.video_slots - used_videos.get(p.id, 0), 0) for p in live), last_end_date=last_end,
        video_last_end_date=video_last_end,
        free_used=free_used, free_left=free_left, free_running=free_running,
        google_review_url=shop.google_review_url, scan_count=shop.scan_count, qr_until=qr_until,
        qr_trial_available=not await _qr_trial_used(session, shop),
        menu_allowed=any(p.kind in ("posters", "qr") for p in packs), review_count=review_count or 0,
        review_avg=round(review_sum / review_count, 1) if review_count else None, reviews_new=reviews_new or 0,
        draws=await _shop_draws(session, shop.id, now),
        contact_count=await session.scalar(select(func.count()).select_from(OfferShopContact)
                                           .where(OfferShopContact.shop_id == shop.id)) or 0,
        takes_orders=shop.takes_orders, home_delivery=shop.home_delivery, table_booking=shop.table_booking,
        order_note=shop.order_note, order_count=shop.order_count, loyalty_mode=shop.loyalty_mode,
        loyalty_tiers=[LoyaltyTier(**tier) for tier in shop.loyalty_tiers or []],
        loyalty_cards=await session.scalar(select(func.count()).select_from(OfferLoyaltyCard)
                                           .where(OfferLoyaltyCard.shop_id == shop.id)) or 0,
        packs=[PackOut(id=p.id, kind=p.kind, source=p.source, video_slots=p.video_slots, note=p.note, slots=p.slots,
                       used=used.get(p.id, 0), days=p.days, amount_paise=p.amount_paise,
                       paid_at=p.paid_at, expires_at=p.expires_at, offer_id=p.offer_id) for p in packs],
        offers=[OwnerOffer(**card(offer, shop, now, extras).model_dump(), status=offer.status, hidden_reason=offer.hidden_reason,
                           live=offer.status == "active" and offer.paused_at is None and offer.starts_at <= now < offer.ends_at,
                           paused=offer.paused_at is not None,
                           view_count=offer.view_count, share_count=offer.share_count, click_count=offer.click_count,
                           boosted_until=offer.boosted_until, pack_id=offer.pack_id, banners=by_offer.get(offer.id, []),
                           max_end_date=max_end(offer, live_packs))
                for offer in offers],
        videos=[OwnerVideo(**video_card(video, shop).model_dump(), status=video.status, hidden_reason=video.hidden_reason,
                           live=video.status == "active" and video.starts_at <= now < video.ends_at,
                           play_count=video.play_count, share_count=video.share_count, starts_at=video.starts_at,
                           max_end_date=max_end(video, video_packs)) for video in videos],
        menu=[menu_out(page) for page in menu],
    )


async def dashboard(session: AsyncSession, settings: Settings, actor: Actor, query: str | None = None,
                    claimed: int = 0) -> OwnerDashboard:
    """Owner: their shops. Admin: the 20 most recently changed shops on the platform, or those matching the search."""
    now = now_utc()
    stmt = select(OfferShop)
    if actor.is_admin:
        if query and query.strip():
            text_value = query.strip()
            pattern = _like(text_value)
            stmt = stmt.where(or_(OfferShop.name.ilike(pattern, escape="\\"), OfferShop.owner_email.ilike(pattern, escape="\\"),
                                  OfferShop.phone == re.sub(r"\D", "", text_value)[-10:], OfferShop.pincode == text_value,
                                  OfferShop.slug == text_value.lower(), OfferShop.area.ilike(pattern, escape="\\")))
        stmt = stmt.order_by(OfferShop.updated_at.desc()).limit(20)
    else:
        stmt = stmt.where(OfferShop.owner_auth_id == actor.auth_id).order_by(OfferShop.created_at)
    shops = (await session.scalars(stmt)).all()
    if any([_sync_verified(shop, actor, now) for shop in shops]):
        await session.commit()
    member = await session.get(OfferMember, actor.auth_id)
    return OwnerDashboard(shops=[await _owner_shop(session, shop, now, settings) for shop in shops],
                          pricing=pricing(settings), member_phone=member.phone if member else None,
                          is_admin=actor.is_admin, claimed=claimed)


def _offer_fields(payload: OfferText, offer: Offer | None = None) -> dict:
    fields = payload.model_dump(include={"title", "details", "discount_label", "coupon_code", "order_url", "video_url",
                                         "festival", "open_time", "close_time"})
    if payload.tags is not None:
        fields["tags"] = payload.tags
    for key in ("redeem_limit", "redeem_mode"):
        if key in payload.model_fields_set:
            fields[key] = getattr(payload, key)
    fields.update(_deal_fields(payload, offer))
    return fields


def _deal_fields(payload: OfferText, offer: Offer | None) -> dict:
    """The owner's deal type wins; otherwise it is detected from the (new) text. An edit from an older app that does not
    send deal_type keeps the owner's earlier choice."""
    if offer is not None and "deal_type" not in payload.model_fields_set and offer.deal_source == "owner":
        return {}
    chosen = rules.deal_type(payload.deal_type)
    deal, source, pct = rules.owner_or_detected_deal(chosen, rules.discount_pct(payload.discount_pct), payload.title,
                                                     payload.discount_label, payload.details)
    return {"deal_type": deal, "deal_source": source, "discount_pct": pct}


async def classify_unsorted_offers(session: AsyncSession, limit: int = 500) -> int:
    """Detects the deal type of offers posted before migration 053 (run by the hourly cleanup)."""
    rows = (await session.execute(select(Offer.id, Offer.title, Offer.discount_label, Offer.details)
                                  .where(Offer.deal_source.is_(None)).limit(limit))).all()
    for offer_id, title, label, details in rows:
        deal, pct = rules.detect_deal(title, label, details)
        # Only still-unclassified rows: an owner may have picked a deal type since the read above.
        await session.execute(update(Offer).where(Offer.id == offer_id, Offer.deal_source.is_(None))
                              .values(deal_type=deal, deal_source="auto", discount_pct=pct))
    await session.commit()
    return len(rows)


async def create_offer(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, payload: OfferCreate
                       ) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.title, payload.details, payload.discount_label, payload.coupon_code,
                     " ".join(payload.tags or []))
    poster, poster_type = rules.image_bytes(payload.poster, rules.MAX_POSTER_BYTES)
    thumb, thumb_type = rules.image_bytes(payload.thumb, rules.MAX_THUMB_BYTES, "thumbnail")
    if thumb_type != "image/jpeg":
        raise rules.RuleError("The thumbnail must be a JPG image.")
    shop = await _owned_shop(session, actor, shop_id)
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    auto_check = await check_poster(settings, thumb, "image/jpeg",
                                    " ".join([payload.title, payload.discount_label, payload.details]))
    now = now_utc()
    await _owned_shop(session, actor, shop_id, lock=True)
    pack = rules.pick_pack(await _pack_slots(session, shop_id, now, lock=True), now)
    if pack is None:
        _check_free_verified(settings, shop, actor, now)
        pack = await _start_free_pack(session, settings, shop, now)
    ends_at = rules.offer_window(now, pack.expires_at, payload.ends_on, settings.offer_default_days, settings.offer_max_days)
    offer = Offer(shop_id=shop_id, pack_id=pack.pack_id, slug=rules.new_slug(), poster=poster, poster_type=poster_type,
                  thumb=thumb, starts_at=now, ends_at=ends_at, auto_check=auto_check, **_offer_fields(payload))
    session.add(offer)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


def _check_free_verified(settings: Settings, shop: OfferShop, actor: Actor, now: datetime) -> None:
    """Free offers are counted by shop phone, so once WhatsApp sign-in is on they need a verified shop: its phone or
    WhatsApp must be the owner's WhatsApp-verified mobile. Admins acting for an owner are not checked."""
    if not settings.whatsapp_signin or actor.is_admin:
        return
    _sync_verified(shop, actor, now)
    if shop.phone_verified_at is not None:
        return
    if not actor.mobile:
        raise MobileNeededError("Verify your WhatsApp number to use free offers.")
    raise ConflictError(f"Free offers need the shop's phone or WhatsApp to be your verified number (+91 {actor.mobile}). "
                        f"Change it in ✎ Edit shop details, or pay to publish.")


async def _free_usage(session: AsyncSession, shop: OfferShop, now: datetime) -> tuple[int, bool]:
    """(free offers already used by this shop phone or owner account, whether one of them is still running)."""
    counted = [OfferPack.free_phone == shop.phone]
    if shop.owner_auth_id is not None:
        counted.append(OfferPack.owner_auth_id == shop.owner_auth_id)
    used, running = (await session.execute(
        select(func.count(), func.count().filter(OfferPack.expires_at > now))
        .where(OfferPack.kind == "posters", OfferPack.source == "free", OfferPack.status == "paid", or_(*counted)))).one()
    return used or 0, bool(running)


async def _start_free_pack(session: AsyncSession, settings: Settings, shop: OfferShop, now: datetime) -> rules.PackSlots:
    """A free one-offer pack when the shop still has free offers and none is running; otherwise ask for payment."""
    used, running = await _free_usage(session, shop, now)
    _, blocked = rules.free_offer(used, running, settings.offer_free_publishes)
    price = settings.razorpay_offer_pack_amount_paise // 100
    if blocked == "running":
        raise PaymentNeededError(f"Your free offer is still running. Your next free offer can start when it ends — "
                                 f"or pay ₹{price} to add another offer now.")
    if blocked == "used":
        raise PaymentNeededError(f"Your {settings.offer_free_publishes} free offers are used. Pay ₹{price} to publish this offer "
                                 f"for {settings.offer_pack_days} days.")
    pack = OfferPack(shop_id=shop.id, owner_auth_id=shop.owner_auth_id, kind="posters", source="free", amount_paise=0,
                     slots=1, video_slots=settings.offer_free_videos, days=settings.offer_free_days, status="paid", paid_at=now,
                     expires_at=now + timedelta(days=settings.offer_free_days), free_phone=shop.phone,
                     note=f"Free offer {used + 1} of {settings.offer_free_publishes}")
    session.add(pack)
    await session.flush()
    return rules.PackSlots(pack.id, pack.expires_at, pack.slots, 0)


async def _set_end(session: AsyncSession, settings: Settings, shop_id: UUID, item: Offer | OfferVideo, ends_on, now: datetime,
                   videos: bool) -> None:
    """New end date for a running offer or video. A date past its pack moves it to a newer live pack with a free slot
    (e.g. after buying a new pack), so it can keep running; never more than max_days after it started."""
    pack = await session.get(OfferPack, item.pack_id)
    expires = pack.expires_at if pack else now
    if rules.end_of_day(ends_on) > expires:
        later = [slot for slot in await _pack_slots(session, shop_id, now, lock=True, exclude=item.id, videos=videos)
                 if slot.free > 0 and slot.expires_at > expires]
        best = max(later, key=lambda slot: slot.expires_at, default=None)
        if best is not None:
            item.pack_id, expires = best.pack_id, best.expires_at
    item.ends_at = rules.offer_window(now, expires, ends_on, settings.offer_default_days, settings.offer_max_days,
                                      start=item.starts_at)


async def update_offer(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID, payload: OfferText
                       ) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.title, payload.details, payload.discount_label, payload.coupon_code,
                     " ".join(payload.tags or []))
    offer, shop = await _owned_offer(session, actor, offer_id)
    now = now_utc()
    if offer.ends_at <= now:
        raise ConflictError("This offer has ended. Use “Run again” to post it again.")
    if payload.ends_on is not None:
        await _set_end(session, settings, shop.id, offer, payload.ends_on, now, videos=False)
    if "redeem_limit" in payload.model_fields_set:
        rules.redeem_limit(payload.redeem_limit, offer.redeem_count)
    for key, value in _offer_fields(payload, offer).items():
        setattr(offer, key, value)
    offer.updated_at = now
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def set_today_status(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID, status: str,
                           at=None, in_minutes: int | None = None) -> OwnerShop:
    """Owner's status for today (India date). 'live' clears it; any status resets by itself tomorrow."""
    offer, shop = await _owned_offer(session, actor, offer_id)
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


async def relaunch_offer(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID, ends_on) -> OwnerShop:
    offer, shop = await _owned_offer(session, actor, offer_id)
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
    offer.paused_at = None
    # Posting again starts a new "first N customers" round.
    await session.execute(delete(OfferRedemption).where(OfferRedemption.offer_id == offer.id))
    offer.redeem_count = 0
    offer.ends_at = rules.offer_window(now, pack.expires_at, ends_on, settings.offer_default_days, settings.offer_max_days)
    offer.updated_at = now
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def delete_offer(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID) -> OwnerShop:
    offer, shop = await _owned_offer(session, actor, offer_id)
    if offer.status == "hidden":
        raise ConflictError("Hidden offers stay until an admin reviews them.")
    # Keeps its results for the owner's "Past offers".
    await session.execute(analytics_service.archive_offers(Offer.id == offer.id))
    await session.delete(offer)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


def _decode_image(payload: ImageInput) -> tuple[bytes, str, bytes]:
    image, image_type = rules.image_bytes(payload.poster, rules.MAX_POSTER_BYTES)
    thumb, thumb_type = rules.image_bytes(payload.thumb, rules.MAX_THUMB_BYTES, "thumbnail")
    if thumb_type != "image/jpeg":
        raise rules.RuleError("The thumbnail must be a JPG image.")
    return image, image_type, thumb


async def add_offer_image(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID, payload: ImageInput
                          ) -> OwnerShop:
    """Add a 2nd or 3rd swipe image to an offer. The automatic image check runs before the offer row is locked."""
    image, image_type, thumb = _decode_image(payload)
    title = await session.scalar(select(Offer.title).join(OfferShop, OfferShop.id == Offer.shop_id)
                                 .where(Offer.id == offer_id, owner_clause(actor)))
    if title is None:
        raise NotFoundError("Offer not found")
    auto_check = await check_poster(settings, thumb, "image/jpeg", title)
    offer, shop = await _owned_offer(session, actor, offer_id)
    if offer.status != "active" or offer.ends_at <= now_utc():
        raise ConflictError("Images can only be added to running offers.")
    positions = (await session.scalars(select(OfferImage.position).where(OfferImage.offer_id == offer.id))).all()
    if len(positions) + 1 >= rules.MAX_OFFER_IMAGES:
        raise ConflictError(f"An offer can have up to {rules.MAX_OFFER_IMAGES} images. Delete one to add another.")
    # The offer's auto_check is the worst result of its images, so an unchecked image still lands in admin review.
    if auto_check == "error":
        offer.auto_check = "error"
    session.add(OfferImage(offer_id=offer.id, position=max(positions, default=0) + 1, image=image, image_type=image_type,
                           thumb=thumb))
    offer.updated_at = now_utc()
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def delete_offer_image(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID, image_ref: str
                             ) -> OwnerShop:
    """Delete one swipe image. Deleting the first image moves the next one up; the last image cannot be deleted."""
    offer, shop = await _owned_offer(session, actor, offer_id)
    if image_ref == "cover":
        following = await session.scalar(select(OfferImage).where(OfferImage.offer_id == offer.id)
                                         .order_by(OfferImage.position, OfferImage.created_at).limit(1).with_for_update())
        if following is None:
            raise ConflictError("An offer needs at least one image. Delete the offer instead.")
        # The poster columns are deferred on this offer; set them directly in the database.
        await session.execute(update(Offer).where(Offer.id == offer.id).values(
            poster=following.image, poster_type=following.image_type, thumb=following.thumb)
            .execution_options(synchronize_session=False))
        await session.delete(following)
    else:
        try:
            image_id = UUID(image_ref)
        except ValueError as exc:
            raise NotFoundError("Image not found") from exc
        found = await session.scalar(select(OfferImage.id).where(OfferImage.id == image_id, OfferImage.offer_id == offer.id))
        if found is None:
            raise NotFoundError("Image not found")
        await session.execute(delete(OfferImage).where(OfferImage.id == image_id))
    offer.updated_at = now_utc()
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def set_paused(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID, paused: bool) -> OwnerShop:
    """Turn an offer off (hidden from visitors, slot kept, end date keeps running) or back on."""
    offer, shop = await _owned_offer(session, actor, offer_id)
    now = now_utc()
    if offer.ends_at <= now:
        raise ConflictError("This offer has ended. Use “Run again” to post it again.")
    if offer.status != "active" and not actor.is_admin:
        raise ConflictError("Hidden offers stay off until an admin reviews them.")
    offer.paused_at = (offer.paused_at or now) if paused else None
    offer.updated_at = now
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def offer_image_bytes(session: AsyncSession, image_id: UUID, thumb: bool, include_hidden: bool = False
                            ) -> tuple[bytes, str]:
    row = (await session.execute(select(OfferImage, Offer.status, OfferShop.status).join(Offer, Offer.id == OfferImage.offer_id)
                                 .join(OfferShop, OfferShop.id == Offer.shop_id).where(OfferImage.id == image_id))).first()
    if row is None or (not include_hidden and (row[1] != "active" or row[2] != "active")):
        raise NotFoundError("Image not found")
    image = row[0]
    return (image.thumb, "image/jpeg") if thumb else (image.image, image.image_type)


async def _menu_shop(session: AsyncSession, actor: Actor, shop_id: UUID) -> OfferShop:
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    paid = await session.scalar(select(exists().where(OfferPack.shop_id == shop.id, OfferPack.kind.in_(("posters", "qr")),
                                                      OfferPack.status == "paid")))
    if not paid:
        raise PaymentNeededError("Menu cards are free after your first offer or the table QR trial.")
    return shop


async def add_menu_image(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, image: str) -> OwnerShop:
    shop = await _menu_shop(session, actor, shop_id)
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


async def add_menu_pdf(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, raw: bytes) -> OwnerShop:
    shop = await _menu_shop(session, actor, shop_id)
    data = rules.pdf_bytes(raw)
    await session.execute(delete(OfferMenuPage).where(OfferMenuPage.shop_id == shop_id, OfferMenuPage.kind == "pdf"))
    session.add(OfferMenuPage(shop_id=shop_id, kind="pdf", content_type="application/pdf", data=data, size_bytes=len(data),
                              position=-1))
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def delete_menu_page(session: AsyncSession, settings: Settings, actor: Actor, page_id: UUID) -> OwnerShop:
    row = (await session.execute(select(OfferMenuPage, OfferShop).join(OfferShop, OfferShop.id == OfferMenuPage.shop_id)
                                 .options(defer(OfferMenuPage.data))
                                 .where(OfferMenuPage.id == page_id, owner_clause(actor)))).first()
    if row is None:
        raise NotFoundError("Menu page not found")
    await session.delete(row[0])
    await session.commit()
    return await _owner_shop(session, row[1], now_utc(), settings)


# ---------- table QR: menu + private reviews ----------


async def _qr_until(session: AsyncSession, shop_id: UUID, now: datetime) -> datetime | None:
    """End of the shop's running QR plan or trial (None when none is running)."""
    return await session.scalar(select(func.max(OfferPack.expires_at)).where(
        OfferPack.shop_id == shop_id, OfferPack.kind == "qr", OfferPack.status == "paid", OfferPack.expires_at > now))


async def _qr_trial_used(session: AsyncSession, shop: OfferShop) -> bool:
    """The 30-day trial is once per shop phone number or owner account (a new Gmail does not get another one)."""
    counted = [OfferPack.free_phone == shop.phone, OfferPack.shop_id == shop.id]
    if shop.owner_auth_id is not None:
        counted.append(OfferPack.owner_auth_id == shop.owner_auth_id)
    return bool(await session.scalar(select(exists().where(OfferPack.kind == "qr", OfferPack.source == "free", or_(*counted)))))


async def start_qr_trial(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID) -> OwnerShop:
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    if await _qr_trial_used(session, shop):
        raise PaymentNeededError(f"The free {settings.offer_qr_trial_days}-day trial is already used for this shop phone. "
                                 f"Continue for ₹{settings.razorpay_offer_qr_amount_paise // 100} for {settings.offer_qr_days} days.")
    now = now_utc()
    _add_qr_trial(session, settings, shop, now, await _qr_until(session, shop.id, now))
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


def _add_qr_trial(session: AsyncSession, settings: Settings, shop: OfferShop, now: datetime, running_until: datetime | None) -> None:
    days = settings.offer_qr_trial_days
    start = rules.qr_plan_start(now, running_until)
    session.add(OfferPack(shop_id=shop.id, owner_auth_id=shop.owner_auth_id, kind="qr", source="free", amount_paise=0, slots=0,
                          video_slots=0, days=days, status="paid", paid_at=now, expires_at=start + timedelta(days=days),
                          free_phone=shop.phone, note="Table QR free trial"))


async def _qr_open(session: AsyncSession, settings: Settings, shop: OfferShop, now: datetime, start_trial: bool) -> bool:
    """Reviews and lucky draws are open while a QR plan runs, or while the free trial is still unused. With
    start_trial (the first customer review / entry, or the owner's first draw) the unused trial starts by itself."""
    if await _qr_until(session, shop.id, now) is not None:
        return True
    if settings.offer_qr_trial_days <= 0 or await _qr_trial_used(session, shop):
        return False
    if start_trial:
        _add_qr_trial(session, settings, shop, now, None)
        await session.flush()
    return True


async def qr_shop(session: AsyncSession, settings: Settings, slug: str) -> QrShop:
    """The page a customer sees after scanning the table QR. The menu works without a plan; reviews and the
    lucky draw need the QR plan (or its unused free trial)."""
    now = now_utc()
    shop = await session.scalar(select(OfferShop).where(OfferShop.slug == slug, OfferShop.status == "active"))
    if shop is None:
        raise NotFoundError("This QR code is not active.")
    menu = (await session.scalars(select(OfferMenuPage).options(defer(OfferMenuPage.data))
                                  .where(OfferMenuPage.shop_id == shop.id)
                                  .order_by(OfferMenuPage.position, OfferMenuPage.created_at))).all()
    live = await session.scalar(select(func.count()).select_from(Offer).join(OfferShop, OfferShop.id == Offer.shop_id)
                                .where(Offer.shop_id == shop.id, live_offer(now))) or 0
    is_open = await _qr_open(session, settings, shop, now, start_trial=False)
    draw = await _running_draw(session, shop.id, now) if is_open else None
    winner = (await session.execute(
        select(OfferDraw, OfferDrawEntry).join(OfferDrawEntry, OfferDrawEntry.id == OfferDraw.winner_entry_id)
        .where(OfferDraw.shop_id == shop.id, OfferDraw.status == "done",
               OfferDraw.picked_at > now - timedelta(days=rules.WINNER_SHOW_DAYS))
        .order_by(OfferDraw.picked_at.desc()).limit(1))).first()
    return QrShop(**brief(shop).model_dump(), about=shop.about, phone=shop.phone, whatsapp=shop.whatsapp, address=shop.address,
                  maps_url=shop.maps_url, order_url=shop.order_url, menu=[menu_out(page) for page in menu], offer_count=live,
                  reviews_open=is_open,
                  draw=PublicDraw(id=draw.id, prize=draw.prize, details=draw.details, ends_at=draw.ends_at) if draw else None,
                  last_winner=DrawWinnerPublic(prize=winner[0].prize, name=(winner[1].name.split() or [""])[0],
                                               bill_hint=rules.bill_hint(winner[1].bill_no), picked_at=winner[0].picked_at)
                  if winner else None,
                  loyalty=_loyalty_public(shop) if is_open and shop.loyalty_mode else None)


def review_client_key(shop_id: UUID, device: str | None, ip: str) -> str:
    return hashlib.sha256(f"{shop_id}:{f'd:{device}' if device else f'ip:{ip}'}".encode()).hexdigest()


async def add_review(session: AsyncSession, settings: Settings, slug: str, payload: ReviewInput, ip: str,
                     verified: str | None = None) -> ReviewResult:
    now = now_utc()
    shop = await session.scalar(select(OfferShop).where(OfferShop.slug == slug, OfferShop.status == "active").with_for_update())
    if shop is None:
        raise NotFoundError("This QR code is not active.")
    if not await _qr_open(session, settings, shop, now, start_trial=True):
        raise ConflictError("This shop is not taking reviews right now. Thank you!")
    comment, name = payload.comment.strip(), payload.name.strip()
    rules.check_text(settings.offer_blocked_words, comment, name)
    key = review_client_key(shop.id, payload.device, ip)
    recent = await session.scalar(select(exists().where(
        OfferReview.shop_id == shop.id, OfferReview.client_key == key,
        OfferReview.created_at > now - timedelta(hours=rules.REVIEW_REPEAT_HOURS))))
    if recent:
        raise ConflictError("You already shared your feedback today. Thank you!")
    mobile = payload.mobile
    if mobile and not payload.consent:
        raise rules.RuleError("Please tick the box to agree, or clear the mobile number.")
    # Lucky draw: only while one runs, and only with all four of rating, review, bill number and mobile.
    draw = await _running_draw(session, shop.id, now) if payload.bill_no else None
    if draw is not None:
        # Once WhatsApp sign-in is on, entries use the customer's WhatsApp-verified mobile: one real person, one entry.
        if settings.whatsapp_signin:
            if not verified:
                raise MobileNeededError("Verify your WhatsApp number to join the lucky draw.")
            if not payload.consent:
                raise rules.RuleError("Please tick the box to agree, to join the lucky draw.")
            mobile = verified
        if not mobile:
            raise rules.RuleError("Add your mobile number to join the lucky draw.")
        if len(comment) < rules.DRAW_REVIEW_MIN_CHARS:
            raise rules.RuleError(f"Write a short review (at least {rules.DRAW_REVIEW_MIN_CHARS} letters) to join the lucky draw.")
        taken = (await session.execute(select(OfferDrawEntry.mobile == mobile, OfferDrawEntry.bill_no == payload.bill_no)
                                       .where(OfferDrawEntry.draw_id == draw.id,
                                              or_(OfferDrawEntry.mobile == mobile, OfferDrawEntry.bill_no == payload.bill_no))
                                       .limit(1))).first()
        if taken:
            raise ConflictError("This mobile number is already in the lucky draw. One entry per mobile — thank you!" if taken[0]
                                else "This bill number is already entered in the lucky draw.")
    review = OfferReview(shop_id=shop.id, rating=payload.rating, comment=comment, name=name, client_key=key)
    session.add(review)
    await session.flush()
    await refresh_rating(session, shop.id)
    if draw is not None:
        session.add(OfferDrawEntry(draw_id=draw.id, bill_no=payload.bill_no, mobile=mobile, name=name, client_key=key,
                                   consent_at=now, review_id=review.id))
    if mobile:
        await session.execute(pg_insert(OfferShopContact).values(
            shop_id=shop.id, mobile=mobile, name=name, visits=1, consent_at=now, last_seen_at=now, created_at=now,
        ).on_conflict_do_update(constraint="offer_shop_contacts_mobile_key", set_={
            "visits": OfferShopContact.visits + 1, "last_seen_at": now, "consent_at": now,
            "name": func.coalesce(func.nullif(name, ""), OfferShopContact.name)}))
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("This mobile number or bill number is already in the lucky draw.") from exc
    return ReviewResult(ok=True, google_review_url=shop.google_review_url if payload.rating >= 4 else None,
                        draw_entered=draw is not None, bill_no=payload.bill_no if draw is not None else None,
                        draw_ends_at=draw.ends_at if draw is not None else None, contact_saved=bool(mobile))


async def owner_contacts(session: AsyncSession, actor: Actor, shop_id: UUID, page: int, export: bool = False) -> ContactPage:
    """The shop's customer list (mobiles left with consent for offers), most recent visit first. export=True returns
    up to CONTACT_EXPORT_MAX rows for the CSV download."""
    shop = await _owned_shop(session, actor, shop_id)
    size = rules.CONTACT_EXPORT_MAX if export else rules.CONTACT_PAGE_SIZE
    page = 1 if export else page
    total = await session.scalar(select(func.count()).select_from(OfferShopContact).where(OfferShopContact.shop_id == shop.id)) or 0
    rows = (await session.scalars(select(OfferShopContact).where(OfferShopContact.shop_id == shop.id)
                                  .order_by(OfferShopContact.last_seen_at.desc(), OfferShopContact.id)
                                  .offset((page - 1) * size).limit(size))).all()
    return ContactPage(results=[ContactOut(id=c.id, mobile=c.mobile, name=c.name, visits=c.visits, created_at=c.created_at,
                                           last_seen_at=c.last_seen_at) for c in rows], total=total, page=page, page_size=size)


async def delete_contact(session: AsyncSession, actor: Actor, contact_id: UUID) -> None:
    contact = await session.scalar(select(OfferShopContact).join(OfferShop, OfferShop.id == OfferShopContact.shop_id)
                                   .where(OfferShopContact.id == contact_id, owner_clause(actor)))
    if contact is None:
        raise NotFoundError("Customer not found")
    await session.delete(contact)
    await session.commit()


async def owner_reviews(session: AsyncSession, actor: Actor, shop_id: UUID, page: int) -> ReviewPage:
    """The owner's private reviews, newest first. Opening the first page marks them as read."""
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    seen = shop.reviews_seen_at
    rows = (await session.execute(select(OfferReview.rating, func.count()).where(OfferReview.shop_id == shop.id)
                                  .group_by(OfferReview.rating))).all()
    counts = [0] * 5
    for rating, count in rows:
        counts[rating - 1] = count
    total = sum(counts)
    reviews = (await session.scalars(select(OfferReview).where(OfferReview.shop_id == shop.id)
                                     .order_by(OfferReview.created_at.desc(), OfferReview.id)
                                     .offset((page - 1) * rules.REVIEW_PAGE_SIZE).limit(rules.REVIEW_PAGE_SIZE))).all()
    result = ReviewPage(results=[ReviewOut(id=r.id, rating=r.rating, comment=r.comment, name=r.name, created_at=r.created_at,
                                           new=seen is None or r.created_at > seen) for r in reviews],
                        total=total, page=page, page_size=rules.REVIEW_PAGE_SIZE,
                        average=round(sum((i + 1) * c for i, c in enumerate(counts)) / total, 1) if total else None,
                        counts=counts)
    if page == 1:
        shop.reviews_seen_at = now_utc()
    await session.commit()
    return result


async def delete_review(session: AsyncSession, actor: Actor, review_id: UUID) -> None:
    review = await session.scalar(select(OfferReview).join(OfferShop, OfferShop.id == OfferReview.shop_id)
                                  .where(OfferReview.id == review_id, owner_clause(actor)))
    if review is None:
        raise NotFoundError("Review not found")
    await session.delete(review)
    await session.flush()
    await refresh_rating(session, review.shop_id)
    await session.commit()


# ---------- loyalty cards ----------


def _loyalty_public(shop: OfferShop) -> LoyaltyPublic | None:
    tiers = shop.loyalty_tiers or []
    return LoyaltyPublic(mode=shop.loyalty_mode, tiers=[LoyaltyTier(**tier) for tier in tiers]) if shop.loyalty_mode and tiers else None


async def _card_entries(session: AsyncSession, card_ids: list[UUID]) -> dict[UUID, list[OfferLoyaltyEntry]]:
    grouped: dict[UUID, list[OfferLoyaltyEntry]] = {card_id: [] for card_id in card_ids}
    if card_ids:
        for entry in await session.scalars(select(OfferLoyaltyEntry).where(OfferLoyaltyEntry.card_id.in_(card_ids))
                                           .order_by(OfferLoyaltyEntry.created_at, OfferLoyaltyEntry.id)):
            grouped[entry.card_id].append(entry)
    return grouped


def _card_unit(shop: OfferShop, entries: list[OfferLoyaltyEntry]) -> str:
    """The shop's current mode; if the owner turned the card off, the unit of the last entry."""
    return shop.loyalty_mode or (entries[-1].unit if entries else "spend")


def _progress(shop: OfferShop, entries: list[OfferLoyaltyEntry], now: datetime) -> dict:
    unit = _card_unit(shop, entries)
    mine = [entry for entry in entries if entry.unit == unit]
    balance = rules.loyalty_balance([(entry.created_at, entry.amount) for entry in mine], now)
    ready, upcoming, remaining = rules.loyalty_progress(balance, (shop.loyalty_tiers or []) if shop.loyalty_mode else [])
    return {"balance": balance, "ready": [LoyaltyTier(**tier) for tier in ready],
            "next": LoyaltyTier(**upcoming) if upcoming else None, "remaining": remaining,
            "rewards_given": sum(1 for entry in mine if entry.kind == "claim")}


def _entry_out(entry: OfferLoyaltyEntry, now: datetime, owner: bool) -> LoyaltyEntryOut:
    return LoyaltyEntryOut(id=entry.id, kind=entry.kind, amount=entry.amount, reward=entry.reward, note=entry.note,
                           created_at=entry.created_at,
                           can_undo=owner and now - entry.created_at < timedelta(hours=rules.LOYALTY_UNDO_HOURS))


def _recent(shop: OfferShop, entries: list[OfferLoyaltyEntry], now: datetime, owner: bool) -> list[LoyaltyEntryOut]:
    unit = _card_unit(shop, entries)
    return [_entry_out(entry, now, owner) for entry in reversed([e for e in entries if e.unit == unit][-rules.LOYALTY_RECENT:])]


def _owner_card(card: OfferLoyaltyCard, shop: OfferShop, entries: list[OfferLoyaltyEntry], now: datetime) -> OwnerCard:
    unit = _card_unit(shop, entries)
    claims = [entry.created_at for entry in entries if entry.unit == unit and entry.kind == "claim"]
    return OwnerCard(**_progress(shop, entries, now), id=card.id, mobile=card.mobile, name=card.name,
                     last_reward_at=max(claims, default=None), last_at=card.updated_at, recent=_recent(shop, entries, now, True))


async def _my_card(session: AsyncSession, settings: Settings, card: OfferLoyaltyCard, shop: OfferShop,
                   entries: list[OfferLoyaltyEntry], now: datetime) -> MyCard:
    unit = _card_unit(shop, entries)
    is_open = bool(shop.status == "active" and shop.loyalty_mode
                   and await _qr_open(session, settings, shop, now, start_trial=False))
    months = rules.loyalty_months([(entry.created_at, entry.amount) for entry in entries if entry.unit == unit], now)
    return MyCard(**_progress(shop, entries, now), id=card.id, shop=brief(shop), mode=shop.loyalty_mode,
                  tiers=[LoyaltyTier(**tier) for tier in shop.loyalty_tiers or []] if shop.loyalty_mode else [],
                  name=card.name, mobile=card.mobile, open=is_open,
                  months=[MonthTotal(month=month, amount=amount) for month, amount in months],
                  recent=_recent(shop, entries, now, False), created_at=card.created_at)


async def my_cards(session: AsyncSession, settings: Settings, user: UUID) -> list[MyCard]:
    """All of the signed-in customer's cards, most recently used first."""
    now = now_utc()
    rows = (await session.execute(select(OfferLoyaltyCard, OfferShop).join(OfferShop, OfferShop.id == OfferLoyaltyCard.shop_id)
                                  .where(OfferLoyaltyCard.auth_user_id == user)
                                  .order_by(OfferLoyaltyCard.updated_at.desc()))).all()
    entries = await _card_entries(session, [card.id for card, _ in rows])
    return [await _my_card(session, settings, card, shop, entries[card.id], now) for card, shop in rows]


async def join_card(session: AsyncSession, settings: Settings, user: UUID, payload: JoinCardInput,
                    verified: str | None = None) -> MyCard:
    """The customer creates their card at a shop (one per account and one per mobile at that shop). Once WhatsApp
    sign-in is on, the card uses their WhatsApp-verified mobile, so nobody can take someone else's number."""
    now = now_utc()
    shop = await session.scalar(select(OfferShop).where(OfferShop.slug == payload.shop, OfferShop.status == "active"))
    if shop is None:
        raise NotFoundError("Shop not found")
    mine = await session.scalar(select(OfferLoyaltyCard).where(OfferLoyaltyCard.shop_id == shop.id,
                                                               OfferLoyaltyCard.auth_user_id == user))
    if mine is not None:
        return await _my_card(session, settings, mine, shop, (await _card_entries(session, [mine.id]))[mine.id], now)
    if not shop.loyalty_mode or not await _qr_open(session, settings, shop, now, start_trial=False):
        raise ConflictError("This shop has no loyalty card right now.")
    mobile = payload.mobile
    if settings.whatsapp_signin:
        if not verified:
            raise MobileNeededError("Verify your WhatsApp number to get a loyalty card.")
        mobile = verified
    if not mobile:
        raise rules.RuleError("Enter your 10-digit mobile number.")
    name = payload.name.strip()
    rules.check_text(settings.offer_blocked_words, name)
    if await session.scalar(select(exists().where(OfferLoyaltyCard.shop_id == shop.id, OfferLoyaltyCard.mobile == mobile))):
        raise ConflictError("This mobile number already has a card at this shop. If it is yours, ask the shop to remove it.")
    card = OfferLoyaltyCard(shop_id=shop.id, auth_user_id=user, mobile=mobile, name=name)
    session.add(card)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("You or this mobile number already have a card at this shop.") from exc
    return await _my_card(session, settings, card, shop, [], now)


async def leave_card(session: AsyncSession, user: UUID, card_id: UUID) -> None:
    card = await session.scalar(select(OfferLoyaltyCard).where(OfferLoyaltyCard.id == card_id,
                                                               OfferLoyaltyCard.auth_user_id == user))
    if card is None:
        raise NotFoundError("Card not found")
    await session.delete(card)
    await session.commit()


async def set_loyalty(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, payload: LoyaltyInput) -> OwnerShop:
    """Turn the loyalty card on (per visit or per spend, 1-3 rewards) or off. Customers' cards and entries are kept."""
    tiers = rules.loyalty_tiers(payload.mode, [(tier.need, tier.reward) for tier in payload.tiers])
    rules.check_text(settings.offer_blocked_words, *(tier["reward"] for tier in tiers))
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    shop.loyalty_mode, shop.loyalty_tiers = payload.mode, tiers
    shop.updated_at = now_utc()
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def owner_loyalty(session: AsyncSession, actor: Actor, shop_id: UUID, page: int, search: str | None = None) -> LoyaltyPage:
    """The shop's cards, most recently used first; `search` (4-10 digits) finds mobiles ending with them."""
    shop = await _owned_shop(session, actor, shop_id)
    query = select(OfferLoyaltyCard).where(OfferLoyaltyCard.shop_id == shop.id)
    if search:
        query = query.where(OfferLoyaltyCard.mobile.like(f"%{search}"))
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    cards = (await session.scalars(query.order_by(OfferLoyaltyCard.updated_at.desc(), OfferLoyaltyCard.id)
                                   .offset((page - 1) * rules.LOYALTY_PAGE_SIZE).limit(rules.LOYALTY_PAGE_SIZE))).all()
    entries = await _card_entries(session, [card.id for card in cards])
    now = now_utc()
    return LoyaltyPage(results=[_owner_card(card, shop, entries[card.id], now) for card in cards], total=total, page=page,
                       page_size=rules.LOYALTY_PAGE_SIZE, mode=shop.loyalty_mode,
                       tiers=[LoyaltyTier(**tier) for tier in shop.loyalty_tiers or []])


async def _owned_card(session: AsyncSession, actor: Actor, card_id: UUID, lock: bool = False
                      ) -> tuple[OfferLoyaltyCard, OfferShop]:
    query = (select(OfferLoyaltyCard, OfferShop).join(OfferShop, OfferShop.id == OfferLoyaltyCard.shop_id)
             .where(OfferLoyaltyCard.id == card_id, owner_clause(actor)))
    row = (await session.execute(query.with_for_update(of=OfferLoyaltyCard) if lock else query)).first()
    if row is None:
        raise NotFoundError("Card not found")
    return row[0], row[1]


async def _fresh_owner_card(session: AsyncSession, card: OfferLoyaltyCard, shop: OfferShop) -> OwnerCard:
    return _owner_card(card, shop, (await _card_entries(session, [card.id]))[card.id], now_utc())


async def add_loyalty_entry(session: AsyncSession, settings: Settings, actor: Actor, card_id: UUID, payload: EarnInput) -> OwnerCard:
    """Owner adds +1 visit or the bill amount. Needs the table QR plan (its unused free trial starts by itself)."""
    now = now_utc()
    card, shop = await _owned_card(session, actor, card_id, lock=True)
    if not shop.loyalty_mode:
        raise ConflictError("Turn on the loyalty card first.")
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    if not await _qr_open(session, settings, shop, now, start_trial=True):
        raise PaymentNeededError("Loyalty cards need the table QR plan. Renew it to keep adding visits and bills.")
    amount = 1 if shop.loyalty_mode == "visits" else payload.amount
    if not amount:
        raise rules.RuleError("Enter the bill amount in rupees.")
    note = payload.note.strip()
    rules.check_text(settings.offer_blocked_words, note)
    session.add(OfferLoyaltyEntry(card_id=card.id, unit=shop.loyalty_mode, kind="earn", amount=amount, note=note,
                                  created_by=actor.auth_id))
    card.updated_at = now
    await session.commit()
    return await _fresh_owner_card(session, card, shop)


async def claim_loyalty_reward(session: AsyncSession, actor: Actor, card_id: UUID, payload: ClaimInput) -> OwnerCard:
    """Owner gives one reward: its amount is taken off the card (oldest bills first). Works even if the plan ended."""
    card, shop = await _owned_card(session, actor, card_id, lock=True)
    tier = next((tier for tier in shop.loyalty_tiers or [] if tier["need"] == payload.need), None) if shop.loyalty_mode else None
    if tier is None:
        raise NotFoundError("This reward is not on the shop's loyalty card any more.")
    progress = _progress(shop, (await _card_entries(session, [card.id]))[card.id], now_utc())
    if progress["balance"] < tier["need"]:
        raise ConflictError(f"Not ready yet: {progress['balance']} of {tier['need']} visits." if shop.loyalty_mode == "visits"
                            else f"Not ready yet: ₹{progress['balance']} of ₹{tier['need']}.")
    session.add(OfferLoyaltyEntry(card_id=card.id, unit=shop.loyalty_mode, kind="claim", amount=-tier["need"],
                                  reward=tier["reward"], created_by=actor.auth_id))
    card.updated_at = now_utc()
    await session.commit()
    return await _fresh_owner_card(session, card, shop)


async def undo_loyalty_entry(session: AsyncSession, actor: Actor, entry_id: UUID) -> OwnerCard:
    """Remove a visit, bill or reward added by mistake, within LOYALTY_UNDO_HOURS."""
    row = (await session.execute(select(OfferLoyaltyEntry, OfferLoyaltyCard, OfferShop)
                                 .join(OfferLoyaltyCard, OfferLoyaltyCard.id == OfferLoyaltyEntry.card_id)
                                 .join(OfferShop, OfferShop.id == OfferLoyaltyCard.shop_id)
                                 .where(OfferLoyaltyEntry.id == entry_id, owner_clause(actor)))).first()
    if row is None:
        raise NotFoundError("Entry not found")
    entry, card, shop = row
    if now_utc() - entry.created_at > timedelta(hours=rules.LOYALTY_UNDO_HOURS):
        raise ConflictError(f"Entries can only be undone within {rules.LOYALTY_UNDO_HOURS} hours.")
    await session.delete(entry)
    await session.commit()
    return await _fresh_owner_card(session, card, shop)


async def remove_loyalty_card(session: AsyncSession, actor: Actor, card_id: UUID) -> None:
    """Owner removes a card made with a wrong mobile, so the right customer can create theirs."""
    card, _ = await _owned_card(session, actor, card_id, lock=True)
    await session.delete(card)
    await session.commit()


# ---------- "first N customers" offers ----------


async def _redemption_page(session: AsyncSession, offer: Offer, page: int, search: str | None = None) -> RedemptionPage:
    query = select(OfferRedemption).where(OfferRedemption.offer_id == offer.id, OfferRedemption.confirmed_at.is_not(None))
    if search:
        query = query.where(OfferRedemption.mobile.like(f"%{search}"))
    total = await session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = (await session.scalars(query.order_by(OfferRedemption.confirmed_at.desc(), OfferRedemption.id)
                                  .offset((page - 1) * rules.REDEEM_PAGE_SIZE).limit(rules.REDEEM_PAGE_SIZE))).all()
    return RedemptionPage(offer_id=offer.id, title=offer.title, limit=offer.redeem_limit, count=offer.redeem_count,
                          mode=offer.redeem_mode, total=total, page=page, page_size=rules.REDEEM_PAGE_SIZE,
                          results=[RedemptionOut(id=row.id, mobile=row.mobile, email=row.email, created_at=row.confirmed_at,
                                                 verified=row.auth_user_id is not None) for row in rows])


async def owner_redemptions(session: AsyncSession, actor: Actor, offer_id: UUID, page: int,
                            search: str | None = None) -> RedemptionPage:
    """Customers recorded for an offer, newest first; `search` (4-10 digits) finds mobiles ending with them."""
    offer, _ = await _owned_offer(session, actor, offer_id, lock=False)
    return await _redemption_page(session, offer, page, search)


async def add_redemption(session: AsyncSession, actor: Actor, offer_id: UUID, payload: RedeemInput) -> RedemptionPage:
    """Owner records a customer who got the offer: +1 on its count. By the customer's claim code (WhatsApp-verified) or
    their mobile typed in. The offer row stays locked until commit, so two staff saving at once cannot pass the limit."""
    offer, shop = await _owned_offer(session, actor, offer_id)
    now = now_utc()
    if offer.redeem_limit is None:
        raise ConflictError("Turn on “First customers” for this offer first (Edit offer).")
    if offer.status != "active" or shop.status != "active" or not offer.starts_at <= now < offer.ends_at:
        raise ConflictError("Customers can be added only while the offer is running.")
    if rules.redeem_full(offer.redeem_limit, offer.redeem_count):
        raise ConflictError(f"All {offer.redeem_limit} spots are taken. Raise the limit in Edit offer to add more.")
    match = (OfferRedemption.code == payload.code) if payload.code else (OfferRedemption.mobile == payload.mobile)
    row = await session.scalar(select(OfferRedemption).where(OfferRedemption.offer_id == offer.id, match))
    if row is not None and row.confirmed_at is not None:
        day = row.confirmed_at.astimezone(rules.IST).strftime("%d %b")
        raise ConflictError(f"{'This code was already used' if payload.code else 'This mobile already got this offer'} on {day}.")
    if row is None and payload.code:
        raise NotFoundError("No customer has this code for this offer. Check the 6 digits on their phone.")
    if row is None:
        session.add(OfferRedemption(offer_id=offer.id, mobile=payload.mobile, email=payload.email, created_by=actor.auth_id,
                                    confirmed_at=now))
    else:
        # A customer who got a code: the owner confirms it (by the code, or by typing the same mobile).
        row.confirmed_at, row.created_by = now, actor.auth_id
        if payload.email and not row.email:
            row.email = payload.email
    # updated_at is left alone: it versions the poster image URL.
    offer.redeem_count += 1
    await session.commit()
    return await _redemption_page(session, offer, 1)


async def remove_redemption(session: AsyncSession, actor: Actor, redemption_id: UUID) -> RedemptionPage:
    """Remove a customer added by mistake: -1 on the offer's count."""
    row = (await session.execute(select(OfferRedemption, Offer).join(Offer, Offer.id == OfferRedemption.offer_id)
                                 .join(OfferShop, OfferShop.id == Offer.shop_id)
                                 .where(OfferRedemption.id == redemption_id, owner_clause(actor))
                                 .options(*NO_IMAGES).with_for_update(of=Offer))).first()
    if row is None:
        raise NotFoundError("Customer entry not found")
    redemption, offer = row
    await session.delete(redemption)
    if redemption.confirmed_at is not None:
        offer.redeem_count = max(0, offer.redeem_count - 1)
    await session.commit()
    return await _redemption_page(session, offer, 1)


async def my_redeem_code(session: AsyncSession, user: UUID, mobile: str | None, offer_id: UUID) -> MyRedeemCode:
    """A customer's 6-digit claim code for a "first N customers" offer, made with their WhatsApp-verified mobile.
    One per account and per mobile per offer; asking again returns the same code. It counts once the owner enters it."""
    if not mobile:
        raise MobileNeededError("Verify your WhatsApp number to get your code.")
    now = now_utc()
    found = (await session.execute(select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
                                   .where(Offer.id == offer_id, live_offer(now)).options(*NO_IMAGES)
                                   .with_for_update(of=Offer))).first()
    if found is None:
        raise NotFoundError("This offer has ended.")
    offer = found[0]
    if offer.redeem_limit is None:
        raise ConflictError("This offer is for everyone — no code needed.")
    row = await session.scalar(select(OfferRedemption).where(
        OfferRedemption.offer_id == offer.id, or_(OfferRedemption.auth_user_id == user, OfferRedemption.mobile == mobile)))
    if row is None:
        if rules.redeem_full(offer.redeem_limit, offer.redeem_count):
            raise ConflictError(f"All {offer.redeem_limit} spots are taken.")
        taken = set(await session.scalars(select(OfferRedemption.code).where(OfferRedemption.offer_id == offer.id,
                                                                             OfferRedemption.code.is_not(None))))
        code = next(code for code in (f"{secrets.randbelow(1_000_000):06d}" for _ in range(50)) if code not in taken)
        row = OfferRedemption(offer_id=offer.id, mobile=mobile, auth_user_id=user, code=code)
        session.add(row)
        await session.commit()
    elif row.code is None:
        # The owner typed this mobile in earlier: it is already counted, so give it a code for the record.
        row.code, row.auth_user_id = f"{secrets.randbelow(1_000_000):06d}", user
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise ConflictError("Please try again.") from None
    return MyRedeemCode(offer_id=offer.id, code=row.code, mobile=row.mobile, confirmed=row.confirmed_at is not None,
                        limit=offer.redeem_limit, count=offer.redeem_count)


# ---------- table QR: lucky draw ----------


async def _running_draw(session: AsyncSession, shop_id: UUID, now: datetime) -> OfferDraw | None:
    return await session.scalar(select(OfferDraw).where(OfferDraw.shop_id == shop_id, OfferDraw.status == "open",
                                                        OfferDraw.starts_at <= now, OfferDraw.ends_at > now))


def _entry_out(entry: OfferDrawEntry, winner_id: UUID | None) -> DrawEntryOut:
    winner = entry.id == winner_id
    return DrawEntryOut(id=entry.id, bill_no=entry.bill_no, mobile=entry.mobile if winner else rules.mask_mobile(entry.mobile),
                        name=entry.name, created_at=entry.created_at, disqualified=entry.disqualified, winner=winner)


async def _draw_out(session: AsyncSession, draw: OfferDraw, now: datetime) -> DrawOut:
    count = await session.scalar(select(func.count()).select_from(OfferDrawEntry).where(OfferDrawEntry.draw_id == draw.id)) or 0
    winner = await session.get(OfferDrawEntry, draw.winner_entry_id) if draw.winner_entry_id else None
    return DrawOut(id=draw.id, prize=draw.prize, details=draw.details, status=draw.status, starts_at=draw.starts_at,
                   ends_at=draw.ends_at, running=draw.status == "open" and draw.starts_at <= now < draw.ends_at,
                   entry_count=count, picked_at=draw.picked_at, winner=_entry_out(winner, draw.winner_entry_id) if winner else None)


async def _shop_draws(session: AsyncSession, shop_id: UUID, now: datetime) -> list[DrawOut]:
    draws = (await session.scalars(select(OfferDraw).where(OfferDraw.shop_id == shop_id, OfferDraw.status != "cancelled")
                                   .order_by(case((OfferDraw.status == "open", 0), else_=1), OfferDraw.created_at.desc())
                                   .limit(4))).all()
    return [await _draw_out(session, draw, now) for draw in draws]


async def create_draw(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, payload: DrawInput) -> OwnerShop:
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    rules.check_text(settings.offer_blocked_words, payload.prize, payload.details)
    now = now_utc()
    ends_at = rules.draw_window(now, payload.ends_on)
    if not actor.is_admin and not await _qr_open(session, settings, shop, now, start_trial=True):
        raise PaymentNeededError(f"Lucky draws need the table QR plan: ₹{settings.razorpay_offer_qr_amount_paise // 100} "
                                 f"for {settings.offer_qr_days} days.")
    if await session.scalar(select(exists().where(OfferDraw.shop_id == shop.id, OfferDraw.status == "open"))):
        raise ConflictError("A lucky draw is already open. Pick its winner or cancel it first.")
    session.add(OfferDraw(shop_id=shop.id, prize=payload.prize.strip(), details=payload.details.strip(), starts_at=now,
                          ends_at=ends_at))
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("A lucky draw is already open. Pick its winner or cancel it first.") from exc
    return await _owner_shop(session, shop, now_utc(), settings)


async def _owned_draw(session: AsyncSession, actor: Actor, draw_id: UUID, lock: bool = False) -> tuple[OfferDraw, OfferShop]:
    query = (select(OfferDraw, OfferShop).join(OfferShop, OfferShop.id == OfferDraw.shop_id)
             .where(OfferDraw.id == draw_id, owner_clause(actor)))
    row = (await session.execute(query.with_for_update(of=OfferDraw) if lock else query)).first()
    if row is None:
        raise NotFoundError("Lucky draw not found")
    return row[0], row[1]


async def draw_entries(session: AsyncSession, actor: Actor, draw_id: UUID, page: int) -> DrawEntryPage:
    draw, _ = await _owned_draw(session, actor, draw_id)
    now = now_utc()
    total = await session.scalar(select(func.count()).select_from(OfferDrawEntry).where(OfferDrawEntry.draw_id == draw.id)) or 0
    entries = (await session.scalars(select(OfferDrawEntry).where(OfferDrawEntry.draw_id == draw.id)
                                     .order_by(OfferDrawEntry.created_at.desc(), OfferDrawEntry.id)
                                     .offset((page - 1) * rules.DRAW_ENTRY_PAGE_SIZE).limit(rules.DRAW_ENTRY_PAGE_SIZE))).all()
    return DrawEntryPage(draw=await _draw_out(session, draw, now), results=[_entry_out(e, draw.winner_entry_id) for e in entries],
                         total=total, page=page, page_size=rules.DRAW_ENTRY_PAGE_SIZE)


async def pick_draw_winner(session: AsyncSession, actor: Actor, draw_id: UUID, redraw: bool = False) -> DrawOut:
    """Closes the draw and picks one entry at random. With redraw, the current winner is disqualified (for example
    the bill did not match) and another entry is picked."""
    draw, _ = await _owned_draw(session, actor, draw_id, lock=True)
    if draw.status == "cancelled":
        raise ConflictError("This lucky draw was cancelled.")
    if draw.status == "done" and not redraw:
        raise ConflictError("The winner is already picked.")
    if redraw and draw.winner_entry_id:
        await session.execute(update(OfferDrawEntry).where(OfferDrawEntry.id == draw.winner_entry_id).values(disqualified=True))
    eligible = list((await session.scalars(select(OfferDrawEntry.id).where(OfferDrawEntry.draw_id == draw.id,
                                                                          OfferDrawEntry.disqualified.is_(False)))).all())
    winner = rules.pick_winner(eligible)
    if winner is None:
        await session.rollback()
        raise ConflictError("No entries to pick from yet.")
    now = now_utc()
    draw.winner_entry_id, draw.picked_at, draw.status = winner, now, "done"
    if draw.ends_at > now:
        draw.ends_at = now
    await session.commit()
    return await _draw_out(session, draw, now)


async def cancel_draw(session: AsyncSession, settings: Settings, actor: Actor, draw_id: UUID) -> OwnerShop:
    draw, shop = await _owned_draw(session, actor, draw_id, lock=True)
    if draw.status != "open":
        raise ConflictError("Only an open lucky draw can be cancelled.")
    draw.status = "cancelled"
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


# ---------- packs (Razorpay) ----------


async def new_pack(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, kind: str,
                   offer_id: UUID | None) -> OfferPack:
    price = pricing(settings)
    amount = {"posters": price.pack_amount_paise, "boost": price.boost_amount_paise, "qr": price.qr_amount_paise}[kind]
    if not price.available or amount < 100:
        raise UnavailableError("Online payment is not available yet. Please try again later.")
    shop = await _owned_shop(session, actor, shop_id)
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    if kind == "boost":
        now = now_utc()
        offer = await session.scalar(select(Offer.id).join(OfferShop, OfferShop.id == Offer.shop_id)
                                     .where(Offer.id == offer_id, Offer.shop_id == shop_id, live_offer(now)))
        if offer is None:
            raise ConflictError("Choose a running offer to boost.")
    elif kind == "posters" and offer_id is not None:
        # Extend: a normal pack that, once paid, carries this running (or turned-off) offer for another run.
        offer = await session.scalar(select(Offer.id).where(Offer.id == offer_id, Offer.shop_id == shop_id,
                                                            Offer.status == "active", Offer.ends_at > now_utc()))
        if offer is None:
            raise ConflictError("This offer has ended or is hidden. Use “Run again” instead.")
    else:
        offer_id = None
    pack = OfferPack(shop_id=shop_id, owner_auth_id=actor.auth_id, kind=kind, offer_id=offer_id, amount_paise=amount,
                     slots=settings.offer_pack_posters if kind == "posters" else 0,
                     video_slots=settings.offer_pack_videos if kind == "posters" else 0,
                     days={"posters": settings.offer_pack_days, "boost": settings.offer_boost_days, "qr": settings.offer_qr_days}[kind])
    session.add(pack)
    await session.flush()
    return pack


async def activate_pack(session: AsyncSession, pack: OfferPack, payment_id: str, settings: Settings | None = None) -> None:
    """Idempotent: marks the pack paid; for a boost, lifts the offer; for an extension (posters pack with an offer),
    moves that offer onto the new pack for a new run of up to max days. The caller commits."""
    if pack.status == "paid":
        return
    now = now_utc()
    pack.status = "paid"
    pack.razorpay_payment_id = payment_id
    pack.paid_at = now
    start = rules.qr_plan_start(now, await _qr_until(session, pack.shop_id, now)) if pack.kind == "qr" else now
    pack.expires_at = start + timedelta(days=pack.days)
    if pack.kind == "boost" and pack.offer_id:
        offer = await session.get(Offer, pack.offer_id, options=NO_IMAGES, with_for_update=True)
        if offer is not None:
            offer.boosted_until = rules.boost_until(now, offer.boosted_until, pack.days)
    elif pack.kind == "posters" and pack.offer_id:
        offer = await session.get(Offer, pack.offer_id, options=NO_IMAGES, with_for_update=True)
        # If the offer ended or was hidden meanwhile, the pack simply stays a normal pack with its slot free.
        if offer is not None and offer.shop_id == pack.shop_id and offer.status == "active" and offer.ends_at > now:
            max_days = settings.offer_max_days if settings else pack.days
            offer.pack_id = pack.id
            offer.starts_at = now
            offer.ends_at = rules.extended_end(now, pack.expires_at, max_days)
            offer.updated_at = now


# ---------- videos ----------


def video_cover_url(video: OfferVideo) -> str:
    return video.cover_url or f"{API}/video-covers/{video.id}?v={int(video.updated_at.timestamp())}"


def video_card(video: OfferVideo, shop: OfferShop) -> VideoCard:
    return VideoCard(id=video.id, title=video.title, description=video.description, source_url=video.source_url,
                     platform=video.platform, cover_url=video_cover_url(video), ends_at=video.ends_at, shop=brief(shop),
                     like_count=video.like_count)


def live_video(now: datetime):
    return and_(OfferVideo.status == "active", OfferVideo.starts_at <= now, OfferVideo.ends_at > now, OfferShop.status == "active")


async def list_videos(session: AsyncSession, page: int, page_size: int, near: str | None = None, near_city: str | None = None,
                      shop_slug: str | None = None) -> VideoPage:
    """Owner offer videos that are live now, nearest shops first."""
    now = now_utc()
    stmt = (select(OfferVideo, OfferShop).join(OfferShop, OfferShop.id == OfferVideo.shop_id).where(live_video(now))
            .options(defer(OfferVideo.cover)))
    if shop_slug:
        stmt = stmt.where(OfferShop.slug == shop_slug)
    total = await session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    ordering = []
    nearness = proximity_rank(OfferShop.pincode, OfferShop.district, near, near_city)
    if nearness is not None:
        ordering.append(nearness.desc())
    ordering += [OfferVideo.starts_at.desc(), OfferVideo.id]
    rows = (await session.execute(stmt.order_by(*ordering).offset((page - 1) * page_size).limit(page_size))).all()
    return VideoPage(results=[video_card(video, shop) for video, shop in rows], total=total, page=page, page_size=page_size)


async def video_cover_bytes(session: AsyncSession, video_id: UUID) -> bytes:
    row = (await session.execute(select(OfferVideo.cover, OfferVideo.status, OfferShop.status)
                                 .join(OfferShop, OfferShop.id == OfferVideo.shop_id).where(OfferVideo.id == video_id))).first()
    if row is None or row[0] is None or row[1] != "active" or row[2] != "active":
        raise NotFoundError("Cover not found")
    return row[0]


async def count_video_play(session: AsyncSession, video_id: UUID) -> None:
    await session.execute(update(OfferVideo).where(OfferVideo.id == video_id)
                          .values(play_count=OfferVideo.play_count + 1).execution_options(synchronize_session=False))
    await session.commit()


async def count_video_share(session: AsyncSession, video_id: UUID) -> None:
    await session.execute(update(OfferVideo).where(OfferVideo.id == video_id)
                          .values(share_count=OfferVideo.share_count + 1).execution_options(synchronize_session=False))
    await session.commit()


async def get_video(session: AsyncSession, video_id: UUID) -> VideoCard:
    """One live video (opened from a shared /v/ link)."""
    row = (await session.execute(select(OfferVideo, OfferShop).join(OfferShop, OfferShop.id == OfferVideo.shop_id)
                                 .where(OfferVideo.id == video_id, live_video(now_utc())).options(defer(OfferVideo.cover)))).first()
    if row is None:
        raise NotFoundError("This video has ended")
    return video_card(row[0], row[1])


async def set_video_like(session: AsyncSession, auth_user_id: UUID, video_id: UUID, liked: bool) -> dict:
    video = await session.scalar(select(OfferVideo).join(OfferShop, OfferShop.id == OfferVideo.shop_id)
                                 .where(OfferVideo.id == video_id, live_video(now_utc())).with_for_update(of=OfferVideo))
    if video is None:
        raise NotFoundError("This video has ended")
    like = await session.get(OfferVideoLike, (video_id, auth_user_id), with_for_update=True)
    if liked and like is None:
        session.add(OfferVideoLike(video_id=video_id, auth_user_id=auth_user_id))
        video.like_count += 1
    elif not liked and like is not None:
        await session.delete(like)
        video.like_count = max(video.like_count - 1, 0)
    await session.commit()
    return {"liked": liked, "like_count": video.like_count}


async def my_video_likes(session: AsyncSession, auth_user_id: UUID, video_ids: list[UUID]) -> list[str]:
    if not video_ids:
        return []
    rows = await session.scalars(select(OfferVideoLike.video_id).where(OfferVideoLike.auth_user_id == auth_user_id,
                                                                      OfferVideoLike.video_id.in_(video_ids)))
    return [str(video_id) for video_id in rows]


async def _owned_video(session: AsyncSession, actor: Actor, video_id: UUID) -> tuple[OfferVideo, OfferShop]:
    row = (await session.execute(select(OfferVideo, OfferShop).join(OfferShop, OfferShop.id == OfferVideo.shop_id)
                                 .where(OfferVideo.id == video_id, owner_clause(actor)).options(defer(OfferVideo.cover))
                                 .with_for_update(of=OfferVideo))).first()
    if row is None:
        raise NotFoundError("Video not found")
    return row[0], row[1]


async def create_video(session: AsyncSession, settings: Settings, actor: Actor, shop_id: UUID, payload: VideoCreate
                       ) -> OwnerShop:
    """Owner offer video. Uses one of the pack's video slots (3 per pack), default 15 days, never past the pack."""
    rules.check_text(settings.offer_blocked_words, payload.title, payload.description)
    link = parse_video_link(payload.source_url)
    cover = rules.image_bytes(payload.cover, rules.MAX_VIDEO_COVER_BYTES, "cover")[0] if payload.cover else None
    if cover is None and not link.thumbnail_url:
        raise rules.RuleError("Upload a cover image for Instagram reels.")
    shop = await _owned_shop(session, actor, shop_id, lock=True)
    if shop.status != "active":
        raise ConflictError("This shop is hidden by RightConnect. Please contact support.")
    now = now_utc()
    duplicate = await session.scalar(select(OfferVideo.id).where(OfferVideo.shop_id == shop.id, OfferVideo.ends_at > now,
                                                                 OfferVideo.source_url == link.url))
    if duplicate is not None:
        raise ConflictError("This video is already running for this shop.")
    pack = rules.pick_pack(await _pack_slots(session, shop.id, now, lock=True, videos=True), now)
    if pack is None:
        raise PaymentNeededError(f"All video slots are in use. Each pack includes {settings.offer_pack_videos} videos; "
                                 "delete a running video or buy a new pack.")
    ends_at = rules.offer_window(now, pack.expires_at, payload.ends_on, settings.offer_default_days, settings.offer_max_days)
    session.add(OfferVideo(shop_id=shop.id, pack_id=pack.pack_id, source_url=link.url, platform=link.platform,
                           title=payload.title, description=payload.description, cover=cover,
                           cover_url=None if cover else link.thumbnail_url, starts_at=now, ends_at=ends_at))
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def update_video(session: AsyncSession, settings: Settings, actor: Actor, video_id: UUID, payload: VideoText
                       ) -> OwnerShop:
    rules.check_text(settings.offer_blocked_words, payload.title, payload.description)
    video, shop = await _owned_video(session, actor, video_id)
    now = now_utc()
    if video.ends_at <= now:
        raise ConflictError("This video has ended. Add it again to run it.")
    if payload.ends_on is not None:
        await _set_end(session, settings, shop.id, video, payload.ends_on, now, videos=True)
    video.title, video.description, video.updated_at = payload.title, payload.description, now
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def delete_video(session: AsyncSession, settings: Settings, actor: Actor, video_id: UUID) -> OwnerShop:
    video, shop = await _owned_video(session, actor, video_id)
    if video.status == "hidden" and not actor.is_admin:
        raise ConflictError("Hidden videos stay until an admin reviews them.")
    await session.delete(video)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


# ---------- big banner (spotlight) ----------


async def add_banner(session: AsyncSession, settings: Settings, actor: Actor, offer_id: UUID, payload: BannerInput
                     ) -> OwnerShop:
    """Admin puts an offer in the big banner for one PIN code (fee collected offline). Ends with the offer at the latest."""
    _require_admin(actor)
    offer, shop = await _owned_offer(session, actor, offer_id)
    now = now_utc()
    if offer.status != "active" or shop.status != "active" or offer.ends_at <= now:
        raise ConflictError("Only running offers can go in the banner.")
    session.add(OfferBanner(offer_id=offer.id, pincode=payload.pincode, starts_at=now,
                            ends_at=min(now + timedelta(days=payload.days), offer.ends_at), position=payload.position,
                            amount_paise=payload.amount_paise, note=payload.note, created_by_auth_id=actor.auth_id))
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def delete_banner(session: AsyncSession, settings: Settings, actor: Actor, banner_id: UUID) -> OwnerShop:
    _require_admin(actor)
    banner = await session.get(OfferBanner, banner_id)
    if banner is None:
        raise NotFoundError("Banner not found")
    offer, shop = await _owned_offer(session, actor, banner.offer_id)
    await session.delete(banner)
    await session.commit()
    return await _owner_shop(session, shop, now_utc(), settings)


async def spotlight(session: AsyncSession, settings: Settings, near: str | None, near_city: str | None) -> SpotlightOut:
    """Paid banners for the visitor's PIN code first, then a fair daily rotation of the best open offers nearby."""
    now = now_utc()
    limit = max(settings.offer_spotlight_size, 1)
    base = (select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id).where(live_offer(now))
            .options(*NO_IMAGES))
    paid_rows = []
    if near:
        paid_rows = (await session.execute(
            base.join(OfferBanner, OfferBanner.offer_id == Offer.id)
            .where(OfferBanner.pincode == near, OfferBanner.starts_at <= now, OfferBanner.ends_at > now)
            .order_by(availability(now), OfferBanner.position, OfferBanner.created_at).limit(limit * 2))).all()
    trend = trend_scores(now)
    ordering = []
    nearness = proximity_rank(OfferShop.pincode, OfferShop.district, near, near_city)
    if nearness is not None:
        ordering.append(nearness.desc())
    ordering += [case((Offer.boosted_until > now, 1), else_=0).desc(), func.coalesce(trend.c.score, 0).desc(),
                 Offer.like_count.desc(), Offer.starts_at.desc()]
    auto_rows = (await session.execute(base.outerjoin(trend, trend.c.offer_id == Offer.id).where(availability(now) == 0)
                                       .order_by(*ordering).limit(rules.ROTATION_POOL))).all()
    today, _ = rules.india_now(now)
    picked = rules.spotlight_mix(list(paid_rows), list(auto_rows), f"{today.isoformat()}:{near or '-'}", limit,
                                 key=lambda row: row[0].id)
    extras = await extra_images(session, [row[0].id for row, _ in picked])
    return SpotlightOut(results=[SpotlightItem(**card(offer, shop, now, extras).model_dump(), sponsored=sponsored)
                                 for (offer, shop), sponsored in picked])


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
    banner_revenue = await session.scalar(select(func.coalesce(func.sum(OfferBanner.amount_paise), 0))
                                          .where(OfferBanner.created_at >= since)) or 0
    return AdminSummary(shops=shops, live_offers=live, hidden_offers=hidden, paid_packs_30d=packs, revenue_paise_30d=revenue,
                        banner_revenue_paise_30d=banner_revenue)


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
    extras = await extra_images(session, [o.id for o, _ in rows])
    return [AdminOffer(
        id=o.id, slug=o.slug, title=o.title, discount_label=o.discount_label, details=o.details, status=o.status,
        hidden_reason=o.hidden_reason, auto_check=o.auto_check, thumb_url=f"/api/v1/admin/offers/{o.id}/poster",
        shop_id=s.id, shop_name=s.name, shop_slug=s.slug, shop_status=s.status, pincode=s.pincode, like_count=o.like_count,
        dislike_count=o.dislike_count, report_count=o.report_count, view_count=o.view_count, starts_at=o.starts_at,
        ends_at=o.ends_at, created_at=o.created_at, paused=o.paused_at is not None,
        image_urls=[f"/api/v1/admin/offers/images/{image_id}" for image_id in extras.get(o.id, [])]) for o, s in rows]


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


async def purge(session: AsyncSession) -> dict[str, int]:
    """Delete posters and videos that ended more than ENDED_KEEP_DAYS ago (hidden ones after 30 days, for admin review),
    banners that ended 30 days ago, checkouts never paid within two days, reviews older than REVIEW_KEEP_DAYS and lucky
    draws (with their mobile numbers) DRAW_KEEP_DAYS after they ended, customer contacts CONTACT_KEEP_DAYS after their
    last visit, and loyalty entries (and cards idle that long) after LOYALTY_KEEP_DAYS. Deleted offers' results are
    copied to offer_results first; old daily analytics are removed too."""
    now = now_utc()
    keep, review = now - timedelta(days=rules.ENDED_KEEP_DAYS), now - timedelta(days=30)
    ended = or_(and_(Offer.status == "active", Offer.ends_at < keep), Offer.ends_at < review)
    await session.execute(analytics_service.archive_offers(ended))
    offers = await session.execute(delete(Offer).where(ended))
    videos = await session.execute(delete(OfferVideo).where(or_(and_(OfferVideo.status == "active", OfferVideo.ends_at < keep),
                                                                OfferVideo.ends_at < review)))
    banners = await session.execute(delete(OfferBanner).where(OfferBanner.ends_at < review))
    packs = await session.execute(delete(OfferPack).where(OfferPack.status == "pending",
                                                          OfferPack.created_at < now - timedelta(days=2)))
    reviews = await session.execute(delete(OfferReview).where(OfferReview.created_at < now - timedelta(days=rules.REVIEW_KEEP_DAYS)))
    if reviews.rowcount:
        # Old reviews left the averages; recount every shop that has a rating.
        await session.execute(update(OfferShop).where(OfferShop.rating_count > 0).values(**_rating_values(OfferShop.id))
                              .execution_options(synchronize_session=False))
    draws = await session.execute(delete(OfferDraw).where(OfferDraw.ends_at < now - timedelta(days=rules.DRAW_KEEP_DAYS)))
    contacts = await session.execute(delete(OfferShopContact).where(
        OfferShopContact.last_seen_at < now - timedelta(days=rules.CONTACT_KEEP_DAYS)))
    loyalty_cutoff = now - timedelta(days=rules.LOYALTY_KEEP_DAYS)
    stamps = await session.execute(delete(OfferLoyaltyEntry).where(OfferLoyaltyEntry.created_at < loyalty_cutoff))
    cards = await session.execute(delete(OfferLoyaltyCard).where(OfferLoyaltyCard.updated_at < loyalty_cutoff))
    stats = await analytics_service.purge_old(session, now)
    await session.commit()
    return {"posters": offers.rowcount or 0, "videos": videos.rowcount or 0, "banners": banners.rowcount or 0,
            "unpaid checkouts": packs.rowcount or 0, "old reviews": reviews.rowcount or 0, "old lucky draws": draws.rowcount or 0,
            "old customer contacts": contacts.rowcount or 0, "old loyalty entries": stamps.rowcount or 0,
            "idle loyalty cards": cards.rowcount or 0, **stats}
