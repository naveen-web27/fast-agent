"""Namma Ooru Offers endpoints: public feed/shops (/offers), owner publishing (/offers/owner) and moderation (/admin/offers)."""
from collections.abc import Awaitable
from typing import Annotated, Literal, TypeVar
from uuid import UUID

import hashlib
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.protection import client_ip
from app.db.session import get_db
from app.features.admin.router import require_platform_admin
from app.features.auth import server_tokens
from app.features.offers import analytics, analytics_service, payments, rules, service
from app.features.offers.moderation import PosterRejected
from app.features.offers.schemas import (AdminOffer, AdminReport, AdminStatus, AdminSummary, Category, EventInput, MemberInput,
                                         OfferCreate, OfferDetail, OfferPage, OfferText, OwnerDashboard, OwnerShop,
                                         PackOrderInput, PaymentProof, Pricing, RelaunchInput, ReportInput, ShopDetail, TodayStatusInput,
                                         ShopEventInput, ShopInput, ShopPage, Tab, VoteInput, MenuImageInput, GrantPackInput,
                                         BannerInput, VideoCreate, VideoText, VideoPage, SpotlightOut, ImageInput, PauseInput,
                                         QrShop, ReviewInput, ReviewPage, ReviewResult, DrawEntryPage, DrawInput, DrawOut,
                                         ContactPage, ClaimInput, EarnInput, JoinCardInput, LoyaltyInput, LoyaltyPage, MyCard,
                                         OwnerCard, VideoCard, VideoLikeInput, RedeemInput, RedemptionPage, MyRedeemCode,
                                         AdminAnalytics, ShopAnalytics, DealType)
from app.models.user import User, UserRole, active_user_by_auth_id
from app.security.dependencies import (AuthIdentity, bearer_scheme, get_auth_identity, get_current_auth_user_id,
                                       get_optional_identity)

router = APIRouter()
admin_router = APIRouter()
T = TypeVar("T")
Slug = Annotated[str, Path(min_length=6, max_length=16, pattern=r"^[a-z0-9]+$")]
Near = Annotated[str | None, Query(pattern=r"^[1-9][0-9]{5}$", description="Viewer's PIN code: nearby shops first")]
ERROR_STATUS = {
    service.NotFoundError: status.HTTP_404_NOT_FOUND,
    service.ConflictError: status.HTTP_409_CONFLICT,
    service.PaymentNeededError: status.HTTP_402_PAYMENT_REQUIRED,
    service.UnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
    service.ForbiddenError: status.HTTP_403_FORBIDDEN,
    service.MobileNeededError: status.HTTP_428_PRECONDITION_REQUIRED,
    rules.RuleError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    PosterRejected: status.HTTP_422_UNPROCESSABLE_ENTITY,
}
IMAGE_CACHE = {"Cache-Control": "public, max-age=86400"}


async def _run(action: Awaitable[T]) -> T:
    try:
        return await action
    except tuple(ERROR_STATUS) as exc:
        raise HTTPException(status_code=ERROR_STATUS[type(exc)], detail=str(exc)) from exc


async def current_actor(identity: AuthIdentity = Depends(get_auth_identity), session: AsyncSession = Depends(get_db),
                        settings: Settings = Depends(get_settings)) -> service.Actor:
    """The signed-in owner; platform admins (same rule as the admin console) may manage every shop."""
    user = await session.scalar(active_user_by_auth_id(identity.auth_user_id))
    allowed = settings.admin_email_list
    is_admin = bool(user is not None and user.role is UserRole.PLATFORM_ADMIN and (not allowed or user.email.lower() in allowed))
    return service.Actor(identity.auth_user_id, is_admin, identity.mobile)


EMAIL_CACHE_SECONDS = 300
_email_cache: dict[str, tuple[str | None, float]] = {}


async def verified_email(token: str, settings: Settings) -> str | None:
    """The caller's confirmed email from Supabase (Google sign-in emails are confirmed), lower-case; None if unknown."""
    # WhatsApp sessions are ours and carry no email; only Google (Supabase) sign-ins can claim admin-added shops.
    if server_tokens.is_ours(token):
        return None
    key = hashlib.sha256(token.encode()).hexdigest()
    cached = _email_cache.get(key)
    if cached and cached[1] > time.monotonic():
        return cached[0]
    email = None
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
                                        headers={"apikey": settings.supabase_publishable_key, "Authorization": f"Bearer {token}"})
        if response.status_code == 200:
            data = response.json()
            if data.get("email") and (data.get("email_confirmed_at") or data.get("confirmed_at")):
                email = str(data["email"]).strip().lower()
    except (httpx.HTTPError, ValueError):
        return None
    if len(_email_cache) > 5000:
        _email_cache.clear()
    _email_cache[key] = (email, time.monotonic() + EMAIL_CACHE_SECONDS)
    return email


# ---------- public ----------


@router.get("/config", response_model=Pricing)
async def config(settings: Settings = Depends(get_settings)) -> Pricing:
    return service.pricing(settings)


@router.get("", response_model=OfferPage)
async def feed(
    tab: Tab = "trending",
    page: int = Query(default=1, ge=1, le=200),
    page_size: int = Query(default=12, ge=1, le=30),
    near: Near = None,
    near_city: str | None = Query(default=None, max_length=100),
    category: Category | None = None,
    q: str | None = Query(default=None, max_length=80),
    shop: Annotated[str | None, Query(min_length=6, max_length=16, pattern=r"^[a-z0-9]+$")] = None,
    product: str | None = Query(default=None, max_length=30),
    deal: DealType | None = None,
    min_discount: int | None = Query(default=None, ge=1, le=rules.MAX_DISCOUNT_PCT),
    session: AsyncSession = Depends(get_db),
) -> OfferPage:
    """Live offers, nearest first. Tabs: trending (recent likes), new, ending (≤3 days left), liked, festival.
    `product` narrows to a product type (e.g. biryani): tagged offers first, then offers that mention it."""
    if page == 1 and not shop:
        analytics.BUFFER.feed(tab, category, product, q, near, deal)
    return await service.list_offers(session, tab, page, page_size, near, near_city, category, q, shop, product, deal,
                                     min_discount)


@router.get("/o/{slug}", response_model=OfferDetail)
async def offer(slug: Slug, session: AsyncSession = Depends(get_db)) -> OfferDetail:
    return await _run(service.get_offer(session, slug))


@router.get("/posters/{offer_id}")
async def poster(offer_id: UUID, size: Literal["full", "thumb"] = "full", session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(service.poster_bytes(session, offer_id, size == "thumb"))
    return Response(content=data, media_type=content_type, headers=IMAGE_CACHE)


@router.get("/spotlight", response_model=SpotlightOut)
async def spotlight(near: Near = None, near_city: str | None = Query(default=None, max_length=100),
                    session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> SpotlightOut:
    """Big banner: paid banners for this PIN code first (marked sponsored), then a fair daily rotation of nearby offers."""
    return await service.spotlight(session, settings, near, near_city)


@router.get("/videos", response_model=VideoPage)
async def videos(
    page: int = Query(default=1, ge=1, le=200),
    page_size: int = Query(default=12, ge=1, le=30),
    near: Near = None,
    near_city: str | None = Query(default=None, max_length=100),
    shop: Annotated[str | None, Query(min_length=6, max_length=16, pattern=r"^[a-z0-9]+$")] = None,
    session: AsyncSession = Depends(get_db),
) -> VideoPage:
    """Shop owners' offer videos that are live now, nearest shops first."""
    return await service.list_videos(session, page, page_size, near, near_city, shop)


@router.get("/offer-images/{image_id}")
async def offer_image(image_id: UUID, size: Literal["full", "thumb"] = "full", session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(service.offer_image_bytes(session, image_id, size == "thumb"))
    return Response(content=data, media_type=content_type, headers=IMAGE_CACHE)


@router.get("/video-covers/{video_id}")
async def video_cover(video_id: UUID, session: AsyncSession = Depends(get_db)) -> Response:
    return Response(content=await _run(service.video_cover_bytes(session, video_id)), media_type="image/jpeg", headers=IMAGE_CACHE)


@router.post("/videos/{video_id}/play", status_code=status.HTTP_204_NO_CONTENT)
async def video_play(video_id: UUID, session: AsyncSession = Depends(get_db)) -> None:
    await service.count_video_play(session, video_id)


@router.post("/videos/{video_id}/share", status_code=status.HTTP_204_NO_CONTENT)
async def video_share(video_id: UUID, session: AsyncSession = Depends(get_db)) -> None:
    await service.count_video_share(session, video_id)


@router.get("/videos/{video_id}", response_model=VideoCard)
async def video_detail(video_id: UUID, session: AsyncSession = Depends(get_db)) -> VideoCard:
    """One live video (opened from a shared link)."""
    return await _run(service.get_video(session, video_id))


@router.get("/shops", response_model=ShopPage)
async def shops(
    page: int = Query(default=1, ge=1, le=200),
    page_size: int = Query(default=12, ge=1, le=30),
    near: Near = None,
    near_city: str | None = Query(default=None, max_length=100),
    category: Category | None = None,
    q: str | None = Query(default=None, max_length=80),
    min_rating: float | None = Query(default=None, ge=1, le=5),
    session: AsyncSession = Depends(get_db),
) -> ShopPage:
    """Shops & menu cards. Shops with a running plan come first, then nearest. `min_rating` keeps shops that show their
    rating publicly (3+ reviews) with at least that average."""
    return await service.list_shops(session, page, page_size, near, near_city, category, q, min_rating)


@router.get("/shops/{slug}", response_model=ShopDetail)
async def shop(slug: Slug, session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> ShopDetail:
    return await _run(service.shop_detail(session, slug, settings))


@router.get("/menu/{page_id}")
async def menu_file(page_id: UUID, session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type, filename = await _run(service.menu_bytes(session, page_id))
    return Response(content=data, media_type=content_type,
                    headers={**IMAGE_CACHE, "Content-Disposition": f'inline; filename="{filename}"'})


@router.post("/events", status_code=status.HTTP_204_NO_CONTENT)
async def offer_events(payload: EventInput) -> None:
    """Anonymous view/share/click counters for owner stats. Added up in memory and written in batches (no DB call here)."""
    analytics.BUFFER.offer_event(payload.kind, payload.offer_ids, payload.near)


@router.post("/shops/{slug}/events", status_code=status.HTTP_204_NO_CONTENT)
async def shop_events(slug: Slug, payload: ShopEventInput) -> None:
    analytics.BUFFER.shop_event(slug, payload.kind, payload.near)


@router.get("/qr/{slug}", response_model=QrShop)
async def qr_page(slug: Slug, session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> QrShop:
    """The table QR page: shop contact, menu, whether reviews are open, the running lucky draw and the last winner. No login."""
    return await _run(service.qr_shop(session, settings, slug))


@router.post("/qr/{slug}/reviews", response_model=ReviewResult, status_code=status.HTTP_201_CREATED)
async def qr_review(slug: Slug, payload: ReviewInput, request: Request, session: AsyncSession = Depends(get_db),
                    settings: Settings = Depends(get_settings),
                    identity: AuthIdentity | None = Depends(get_optional_identity)) -> ReviewResult:
    """A private review for the shop owner (no login; one per device per shop per day). With bill number + mobile +
    consent while a lucky draw runs, it also enters the draw; a mobile with consent joins the shop's customer list.
    Once WhatsApp sign-in is on, a draw entry needs the WhatsApp-verified mobile of the signed-in customer (428)."""
    ip = client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None,
                   settings.trusted_proxy_hops)
    return await _run(service.add_review(session, settings, slug, payload, ip, identity.mobile if identity else None))


# ---------- signed-in visitors ----------


@router.post("/{offer_id}/redeem-code", response_model=MyRedeemCode)
async def redeem_code(offer_id: UUID, identity: AuthIdentity = Depends(get_auth_identity),
                      session: AsyncSession = Depends(get_db)) -> MyRedeemCode:
    """The customer's 6-digit claim code for a "first N customers" offer, tied to their WhatsApp-verified mobile (428
    until verified). The same code comes back on every call; it counts once the shop enters it."""
    return await _run(service.my_redeem_code(session, identity.auth_user_id, identity.mobile, offer_id))


@router.get("/video-likes")
async def video_likes(ids: str = Query(max_length=1200, description="Comma-separated video ids (max 30)"),
                      user: UUID = Depends(get_current_auth_user_id), session: AsyncSession = Depends(get_db)) -> list[str]:
    """Which of these videos the signed-in visitor liked."""
    try:
        video_ids = [UUID(value) for value in ids.split(",") if value.strip()][:30]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid video id") from exc
    return await service.my_video_likes(session, user, video_ids)


@router.put("/videos/{video_id}/like")
async def like_video(video_id: UUID, payload: VideoLikeInput, user: UUID = Depends(get_current_auth_user_id),
                     session: AsyncSession = Depends(get_db)) -> dict:
    return await _run(service.set_video_like(session, user, video_id, payload.liked))


@router.get("/loyalty/cards", response_model=list[MyCard])
async def my_loyalty_cards(user: UUID = Depends(get_current_auth_user_id), session: AsyncSession = Depends(get_db),
                           settings: Settings = Depends(get_settings)) -> list[MyCard]:
    """The signed-in customer's loyalty cards at every shop: balance, rewards ready, next goal and monthly totals."""
    return await service.my_cards(session, settings, user)


@router.post("/loyalty/cards", response_model=MyCard, status_code=status.HTTP_201_CREATED)
async def join_loyalty_card(payload: JoinCardInput, identity: AuthIdentity = Depends(get_auth_identity),
                            session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> MyCard:
    """Create the customer's card at a shop with their mobile (returns the existing card if they already have one).
    Once WhatsApp sign-in is on, the card uses the account's WhatsApp-verified mobile (428 until they verify it)."""
    return await _run(service.join_card(session, settings, identity.auth_user_id, payload, identity.mobile))


@router.delete("/loyalty/cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def leave_loyalty_card(card_id: UUID, user: UUID = Depends(get_current_auth_user_id),
                             session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.leave_card(session, user, card_id))


@router.get("/votes")
async def votes(ids: str = Query(max_length=1200, description="Comma-separated offer ids (max 30)"),
                user: UUID = Depends(get_current_auth_user_id), session: AsyncSession = Depends(get_db)) -> dict[str, int]:
    try:
        offer_ids = [UUID(value) for value in ids.split(",") if value.strip()][:30]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid offer id") from exc
    return await service.my_votes(session, user, offer_ids)


@router.put("/{offer_id}/vote")
async def vote(offer_id: UUID, payload: VoteInput, user: UUID = Depends(get_current_auth_user_id),
               session: AsyncSession = Depends(get_db)) -> dict:
    """Like (1), dislike (-1) or clear (0). Only the like count is public."""
    return await _run(service.set_vote(session, user, offer_id, payload.value))


@router.post("/{offer_id}/report", status_code=status.HTTP_204_NO_CONTENT)
async def report(offer_id: UUID, payload: ReportInput, user: UUID = Depends(get_current_auth_user_id),
                 session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> None:
    await _run(service.report_offer(session, settings, user, offer_id, payload.reason, payload.note))


@router.put("/member")
async def member(payload: MemberInput, user: UUID = Depends(get_current_auth_user_id),
                 session: AsyncSession = Depends(get_db)) -> dict:
    """Optional mobile number (and area) for a signed-in visitor."""
    return await service.save_member(session, user, payload.phone, payload.pincode)


# ---------- shop owners ----------


@router.get("/owner/shops/{shop_id}/analytics", response_model=ShopAnalytics)
async def shop_analytics(shop_id: UUID, days: Literal[7, 30, 90] = 30, user: service.Actor = Depends(current_actor),
                         session: AsyncSession = Depends(get_db)) -> ShopAnalytics:
    """The owner's analytics: daily chart, funnel, best hours, viewer districts and every offer's results (past ones too)."""
    shop = await _run(service._owned_shop(session, user, shop_id))
    return await analytics_service.shop_analytics(session, shop, days, service.now_utc())


@router.get("/owner", response_model=OwnerDashboard)
async def owner_dashboard(q: str | None = Query(default=None, max_length=80), user: service.Actor = Depends(current_actor),
                          credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
                          session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerDashboard:
    """Owner: their shops; shops an admin added for their verified Google email move to them here. Admin: all shops
    (search by name, owner email, phone, PIN code or shop code)."""
    claimed = 0
    if credentials is not None and await service.has_unclaimed_shops(session):
        email = await verified_email(credentials.credentials, settings)
        if email:
            claimed = await service.claim_shops(session, user.auth_id, email)
    return await service.dashboard(session, settings, user, q, claimed)


@router.post("/owner/shops", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_shop(payload: ShopInput, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db),
                   settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.create_shop(session, settings, user, payload))


@router.put("/owner/shops/{shop_id}", response_model=OwnerShop)
async def edit_shop(shop_id: UUID, payload: ShopInput, user: service.Actor = Depends(current_actor),
                    session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.update_shop(session, settings, user, shop_id, payload))


@router.post("/owner/shops/{shop_id}/offers", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_offer(shop_id: UUID, payload: OfferCreate, user: service.Actor = Depends(current_actor),
                    session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Publish a poster into a free slot of a paid pack. Default 15 days, at most 30 and never past the pack."""
    return await _run(service.create_offer(session, settings, user, shop_id, payload))


@router.put("/owner/offers/{offer_id}", response_model=OwnerShop)
async def edit_offer(offer_id: UUID, payload: OfferText, user: service.Actor = Depends(current_actor),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.update_offer(session, settings, user, offer_id, payload))


@router.put("/owner/offers/{offer_id}/today", response_model=OwnerShop)
async def today_status(offer_id: UUID, payload: TodayStatusInput, user: service.Actor = Depends(current_actor),
                       session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Today's status (India date): live, out_of_stock, crowded, ending_soon or starts_at (with `at` or `in_minutes`).
    It resets by itself the next day."""
    return await _run(service.set_today_status(session, settings, user, offer_id, payload.status, payload.at, payload.in_minutes))


@router.post("/owner/offers/{offer_id}/relaunch", response_model=OwnerShop)
async def relaunch(offer_id: UUID, payload: RelaunchInput, user: service.Actor = Depends(current_actor),
                   session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.relaunch_offer(session, settings, user, offer_id, payload.ends_on))


@router.delete("/owner/offers/{offer_id}", response_model=OwnerShop)
async def remove_offer(offer_id: UUID, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db),
                       settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.delete_offer(session, settings, user, offer_id))


@router.post("/owner/shops/{shop_id}/menu", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_menu_image(shop_id: UUID, payload: MenuImageInput, user: service.Actor = Depends(current_actor),
                         session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.add_menu_image(session, settings, user, shop_id, payload.image))


@router.post("/owner/shops/{shop_id}/menu/pdf", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_menu_pdf(shop_id: UUID, request: Request, user: service.Actor = Depends(current_actor),
                       session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """The body is the raw PDF (≤2 MB; the protection middleware allows this path past the normal body cap). Replaces the shop's previous PDF menu."""
    return await _run(service.add_menu_pdf(session, settings, user, shop_id, await request.body()))


@router.delete("/owner/menu/{page_id}", response_model=OwnerShop)
async def remove_menu_page(page_id: UUID, user: service.Actor = Depends(current_actor),
                           session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.delete_menu_page(session, settings, user, page_id))


@router.post("/owner/packs/order")
async def pack_order(payload: PackOrderInput, user: service.Actor = Depends(current_actor),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return await _run(payments.create_order(session, settings, user, payload))


@router.post("/owner/packs/verify")
async def pack_verify(proof: PaymentProof, user: service.Actor = Depends(current_actor),
                      session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return await _run(payments.verify(session, settings, user.auth_id, proof))


@router.post("/owner/offers/{offer_id}/images", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_offer_image(offer_id: UUID, payload: ImageInput, user: service.Actor = Depends(current_actor),
                          session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Add a swipe image (an offer has up to 3, the first is the poster)."""
    return await _run(service.add_offer_image(session, settings, user, offer_id, payload))


@router.delete("/owner/offers/{offer_id}/images/{image_ref}", response_model=OwnerShop)
async def remove_offer_image(offer_id: UUID, image_ref: Annotated[str, Path(max_length=40, pattern=r"^(cover|[0-9a-fA-F-]{36})$")],
                             user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db),
                             settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Delete one image ("cover" = the first). The next image moves up; an offer keeps at least one image."""
    return await _run(service.delete_offer_image(session, settings, user, offer_id, image_ref))


@router.put("/owner/offers/{offer_id}/pause", response_model=OwnerShop)
async def pause_offer(offer_id: UUID, payload: PauseInput, user: service.Actor = Depends(current_actor),
                      session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Turn an offer off (hidden from visitors; slot kept; end date keeps running) or back on."""
    return await _run(service.set_paused(session, settings, user, offer_id, payload.paused))


@router.post("/owner/shops/{shop_id}/qr/trial", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def qr_trial(shop_id: UUID, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db),
                   settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Starts the free table-QR trial (once per shop phone / owner account)."""
    return await _run(service.start_qr_trial(session, settings, user, shop_id))


@router.get("/owner/shops/{shop_id}/reviews", response_model=ReviewPage)
async def owner_reviews(shop_id: UUID, page: int = Query(default=1, ge=1, le=500), user: service.Actor = Depends(current_actor),
                        session: AsyncSession = Depends(get_db)) -> ReviewPage:
    return await _run(service.owner_reviews(session, user, shop_id, page))


@router.post("/owner/shops/{shop_id}/draws", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def start_draw(shop_id: UUID, payload: DrawInput, user: service.Actor = Depends(current_actor),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.create_draw(session, settings, user, shop_id, payload))


@router.get("/owner/draws/{draw_id}/entries", response_model=DrawEntryPage)
async def draw_entries(draw_id: UUID, page: int = Query(default=1, ge=1, le=500), user: service.Actor = Depends(current_actor),
                       session: AsyncSession = Depends(get_db)) -> DrawEntryPage:
    return await _run(service.draw_entries(session, user, draw_id, page))


@router.post("/owner/draws/{draw_id}/pick", response_model=DrawOut)
async def pick_draw(draw_id: UUID, redraw: bool = Query(default=False), user: service.Actor = Depends(current_actor),
                    session: AsyncSession = Depends(get_db)) -> DrawOut:
    """Picks a random winner and closes the draw; redraw=true disqualifies the current winner and picks again."""
    return await _run(service.pick_draw_winner(session, user, draw_id, redraw))


@router.post("/owner/draws/{draw_id}/cancel", response_model=OwnerShop)
async def cancel_draw(draw_id: UUID, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db),
                      settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.cancel_draw(session, settings, user, draw_id))


@router.get("/owner/shops/{shop_id}/contacts", response_model=ContactPage)
async def owner_contacts(shop_id: UUID, page: int = Query(default=1, ge=1, le=500), export: bool = Query(default=False),
                         user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db)) -> ContactPage:
    """Customers who left their mobile for offers (full numbers: they agreed to be contacted). export=true for the CSV."""
    return await _run(service.owner_contacts(session, user, shop_id, page, export))


@router.put("/owner/shops/{shop_id}/loyalty", response_model=OwnerShop)
async def owner_set_loyalty(shop_id: UUID, payload: LoyaltyInput, user: service.Actor = Depends(current_actor),
                            session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Turn the loyalty card on (per visit or per spend, 1-3 rewards) or off (mode: null). Customers' cards are kept."""
    return await _run(service.set_loyalty(session, settings, user, shop_id, payload))


@router.get("/owner/shops/{shop_id}/loyalty", response_model=LoyaltyPage)
async def owner_loyalty(shop_id: UUID, page: int = Query(default=1, ge=1, le=500),
                        q: str | None = Query(default=None, pattern=r"^[0-9]{4,10}$", description="Mobile or its last digits"),
                        user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db)) -> LoyaltyPage:
    """Customers' loyalty cards, most recently used first. `q` finds a customer by mobile (or its last 4+ digits)."""
    return await _run(service.owner_loyalty(session, user, shop_id, page, q))


@router.post("/owner/loyalty/cards/{card_id}/earn", response_model=OwnerCard)
async def owner_loyalty_earn(card_id: UUID, payload: EarnInput, user: service.Actor = Depends(current_actor),
                             session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerCard:
    """Add +1 visit (per visit) or the bill amount in rupees (per spend)."""
    return await _run(service.add_loyalty_entry(session, settings, user, card_id, payload))


@router.post("/owner/loyalty/cards/{card_id}/claim", response_model=OwnerCard)
async def owner_loyalty_claim(card_id: UUID, payload: ClaimInput, user: service.Actor = Depends(current_actor),
                              session: AsyncSession = Depends(get_db)) -> OwnerCard:
    """Give one reward: its amount is taken off the card."""
    return await _run(service.claim_loyalty_reward(session, user, card_id, payload))


@router.get("/owner/offers/{offer_id}/redemptions", response_model=RedemptionPage)
async def owner_redemptions(offer_id: UUID, page: int = Query(default=1, ge=1, le=500),
                            q: str | None = Query(default=None, pattern=r"^[0-9]{4,10}$", description="Mobile or its last digits"),
                            user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db)) -> RedemptionPage:
    """Customers who got a "first N customers" offer, newest first, with its limit and count."""
    return await _run(service.owner_redemptions(session, user, offer_id, page, q))


@router.post("/owner/offers/{offer_id}/redemptions", response_model=RedemptionPage, status_code=status.HTTP_201_CREATED)
async def owner_add_redemption(offer_id: UUID, payload: RedeemInput, user: service.Actor = Depends(current_actor),
                               session: AsyncSession = Depends(get_db)) -> RedemptionPage:
    """Record a customer (mobile, email optional) who got the offer: +1 on "37 of 100 claimed". One per mobile."""
    return await _run(service.add_redemption(session, user, offer_id, payload))


@router.delete("/owner/redemptions/{redemption_id}", response_model=RedemptionPage)
async def owner_remove_redemption(redemption_id: UUID, user: service.Actor = Depends(current_actor),
                                  session: AsyncSession = Depends(get_db)) -> RedemptionPage:
    """Remove a customer added by mistake (-1 on the count)."""
    return await _run(service.remove_redemption(session, user, redemption_id))


@router.delete("/owner/loyalty/entries/{entry_id}", response_model=OwnerCard)
async def owner_loyalty_undo(entry_id: UUID, user: service.Actor = Depends(current_actor),
                             session: AsyncSession = Depends(get_db)) -> OwnerCard:
    """Undo a visit, bill or reward added by mistake (within 24 hours)."""
    return await _run(service.undo_loyalty_entry(session, user, entry_id))


@router.delete("/owner/loyalty/cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def owner_loyalty_remove(card_id: UUID, user: service.Actor = Depends(current_actor),
                               session: AsyncSession = Depends(get_db)) -> None:
    """Remove a card made with a wrong mobile so the right customer can create theirs."""
    await _run(service.remove_loyalty_card(session, user, card_id))


@router.delete("/owner/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_contact(contact_id: UUID, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.delete_contact(session, user, contact_id))


@router.delete("/owner/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_review(review_id: UUID, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.delete_review(session, user, review_id))


@router.post("/owner/shops/{shop_id}/packs/grant", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def grant_pack(shop_id: UUID, payload: GrantPackInput, user: service.Actor = Depends(current_actor),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Admin only: give a poster pack or table-QR plan for a fee the owner paid offline (cash/UPI); the amount can be ₹0."""
    return await _run(service.grant_pack(session, settings, user, shop_id, payload))


@router.post("/owner/shops/{shop_id}/videos", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_video(shop_id: UUID, payload: VideoCreate, user: service.Actor = Depends(current_actor),
                    session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Offer video (YouTube Shorts / Instagram Reel link). Uses one of the pack's video slots; expires like posters."""
    return await _run(service.create_video(session, settings, user, shop_id, payload))


@router.put("/owner/videos/{video_id}", response_model=OwnerShop)
async def edit_video(video_id: UUID, payload: VideoText, user: service.Actor = Depends(current_actor),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.update_video(session, settings, user, video_id, payload))


@router.delete("/owner/videos/{video_id}", response_model=OwnerShop)
async def remove_video(video_id: UUID, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db),
                       settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.delete_video(session, settings, user, video_id))


@router.post("/owner/offers/{offer_id}/banners", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_banner(offer_id: UUID, payload: BannerInput, user: service.Actor = Depends(current_actor),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Admin only: show this offer first in the big banner for one PIN code (fee collected offline)."""
    return await _run(service.add_banner(session, settings, user, offer_id, payload))


@router.delete("/owner/banners/{banner_id}", response_model=OwnerShop)
async def remove_banner(banner_id: UUID, user: service.Actor = Depends(current_actor), session: AsyncSession = Depends(get_db),
                        settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.delete_banner(session, settings, user, banner_id))


# ---------- admin (/admin/offers) ----------


@admin_router.get("/analytics", response_model=AdminAnalytics)
async def admin_analytics(days: Literal[7, 30, 90] = 30, _: User = Depends(require_platform_admin),
                          session: AsyncSession = Depends(get_db)) -> AdminAnalytics:
    """Platform analytics: traffic, most viewed/opened offers, top shops and categories, visitor areas and searches."""
    return await analytics_service.admin_analytics(session, days, service.now_utc())


@admin_router.get("/summary", response_model=AdminSummary)
async def admin_summary(_: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> AdminSummary:
    return await service.admin_summary(session)


@admin_router.get("", response_model=list[AdminOffer])
async def admin_offers(view: Literal["flagged", "live", "hidden", "all"] = "flagged",
                       q: str | None = Query(default=None, max_length=80),
                       _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> list[AdminOffer]:
    """Includes dislike and report counts, which are never shown publicly."""
    return await service.admin_offers(session, view, q)


@admin_router.get("/{offer_id}/poster")
async def admin_poster(offer_id: UUID, _: User = Depends(require_platform_admin),
                       session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(service.poster_bytes(session, offer_id, thumb=False, include_hidden=True))
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, no-store"})


@admin_router.get("/images/{image_id}")
async def admin_offer_image(image_id: UUID, _: User = Depends(require_platform_admin),
                            session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(service.offer_image_bytes(session, image_id, thumb=False, include_hidden=True))
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, no-store"})


@admin_router.get("/{offer_id}/reports", response_model=list[AdminReport])
async def admin_reports(offer_id: UUID, _: User = Depends(require_platform_admin),
                        session: AsyncSession = Depends(get_db)) -> list[AdminReport]:
    return await service.admin_reports(session, offer_id)


@admin_router.post("/{offer_id}/status", status_code=status.HTTP_204_NO_CONTENT)
async def admin_offer_status(offer_id: UUID, payload: AdminStatus, _: User = Depends(require_platform_admin),
                             session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.admin_set_offer(session, offer_id, payload.status, payload.note))


@admin_router.post("/shops/{shop_id}/status", status_code=status.HTTP_204_NO_CONTENT)
async def admin_shop_status(shop_id: UUID, payload: AdminStatus, _: User = Depends(require_platform_admin),
                            session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.admin_set_shop(session, shop_id, payload.status, payload.note))
