"""Namma Ooru Offers endpoints: public feed/shops (/offers), owner publishing (/offers/owner) and moderation (/admin/offers)."""
from collections.abc import Awaitable
from typing import Annotated, Literal, TypeVar
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.features.admin.router import require_platform_admin
from app.features.offers import payments, rules, service
from app.features.offers.moderation import PosterRejected
from app.features.offers.schemas import (AdminOffer, AdminReport, AdminStatus, AdminSummary, Category, EventInput, MemberInput,
                                         OfferCreate, OfferDetail, OfferPage, OfferText, OwnerDashboard, OwnerShop,
                                         PackOrderInput, PaymentProof, Pricing, RelaunchInput, ReportInput, ShopDetail, TodayStatusInput,
                                         ShopEventInput, ShopInput, ShopPage, Tab, VoteInput, MenuImageInput)
from app.models.user import User
from app.security.dependencies import get_current_auth_user_id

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
    rules.RuleError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    PosterRejected: status.HTTP_422_UNPROCESSABLE_ENTITY,
}
IMAGE_CACHE = {"Cache-Control": "public, max-age=86400"}


async def _run(action: Awaitable[T]) -> T:
    try:
        return await action
    except tuple(ERROR_STATUS) as exc:
        raise HTTPException(status_code=ERROR_STATUS[type(exc)], detail=str(exc)) from exc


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
    session: AsyncSession = Depends(get_db),
) -> OfferPage:
    """Live offers, nearest first. Tabs: trending (recent likes), new, ending (≤3 days left), liked, festival."""
    return await service.list_offers(session, tab, page, page_size, near, near_city, category, q, shop)


@router.get("/o/{slug}", response_model=OfferDetail)
async def offer(slug: Slug, session: AsyncSession = Depends(get_db)) -> OfferDetail:
    return await _run(service.get_offer(session, slug))


@router.get("/posters/{offer_id}")
async def poster(offer_id: UUID, size: Literal["full", "thumb"] = "full", session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(service.poster_bytes(session, offer_id, size == "thumb"))
    return Response(content=data, media_type=content_type, headers=IMAGE_CACHE)


@router.get("/shops", response_model=ShopPage)
async def shops(
    page: int = Query(default=1, ge=1, le=200),
    page_size: int = Query(default=12, ge=1, le=30),
    near: Near = None,
    near_city: str | None = Query(default=None, max_length=100),
    category: Category | None = None,
    q: str | None = Query(default=None, max_length=80),
    session: AsyncSession = Depends(get_db),
) -> ShopPage:
    """Shops & menu cards. Shops with a running plan come first, then nearest."""
    return await service.list_shops(session, page, page_size, near, near_city, category, q)


@router.get("/shops/{slug}", response_model=ShopDetail)
async def shop(slug: Slug, session: AsyncSession = Depends(get_db)) -> ShopDetail:
    return await _run(service.shop_detail(session, slug))


@router.get("/menu/{page_id}")
async def menu_file(page_id: UUID, session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type, filename = await _run(service.menu_bytes(session, page_id))
    return Response(content=data, media_type=content_type,
                    headers={**IMAGE_CACHE, "Content-Disposition": f'inline; filename="{filename}"'})


@router.post("/events", status_code=status.HTTP_204_NO_CONTENT)
async def offer_events(payload: EventInput, session: AsyncSession = Depends(get_db)) -> None:
    """Anonymous view/share/click counters for owner stats."""
    await service.count_offer_event(session, payload.kind, payload.offer_ids)


@router.post("/shops/{slug}/events", status_code=status.HTTP_204_NO_CONTENT)
async def shop_events(slug: Slug, payload: ShopEventInput, session: AsyncSession = Depends(get_db)) -> None:
    await service.count_shop_event(session, slug, payload.kind)


# ---------- signed-in visitors ----------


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


@router.get("/owner", response_model=OwnerDashboard)
async def owner_dashboard(user: UUID = Depends(get_current_auth_user_id), session: AsyncSession = Depends(get_db),
                          settings: Settings = Depends(get_settings)) -> OwnerDashboard:
    return await service.dashboard(session, settings, user)


@router.post("/owner/shops", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_shop(payload: ShopInput, user: UUID = Depends(get_current_auth_user_id), session: AsyncSession = Depends(get_db),
                   settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.create_shop(session, settings, user, payload))


@router.put("/owner/shops/{shop_id}", response_model=OwnerShop)
async def edit_shop(shop_id: UUID, payload: ShopInput, user: UUID = Depends(get_current_auth_user_id),
                    session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.update_shop(session, settings, user, shop_id, payload))


@router.post("/owner/shops/{shop_id}/offers", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_offer(shop_id: UUID, payload: OfferCreate, user: UUID = Depends(get_current_auth_user_id),
                    session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Publish a poster into a free slot of a paid pack. Default 15 days, at most 30 and never past the pack."""
    return await _run(service.create_offer(session, settings, user, shop_id, payload))


@router.put("/owner/offers/{offer_id}", response_model=OwnerShop)
async def edit_offer(offer_id: UUID, payload: OfferText, user: UUID = Depends(get_current_auth_user_id),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.update_offer(session, settings, user, offer_id, payload))


@router.put("/owner/offers/{offer_id}/today", response_model=OwnerShop)
async def today_status(offer_id: UUID, payload: TodayStatusInput, user: UUID = Depends(get_current_auth_user_id),
                       session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """Today's status (India date): live, out_of_stock, crowded, ending_soon or starts_at (with `at` or `in_minutes`).
    It resets by itself the next day."""
    return await _run(service.set_today_status(session, settings, user, offer_id, payload.status, payload.at, payload.in_minutes))


@router.post("/owner/offers/{offer_id}/relaunch", response_model=OwnerShop)
async def relaunch(offer_id: UUID, payload: RelaunchInput, user: UUID = Depends(get_current_auth_user_id),
                   session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.relaunch_offer(session, settings, user, offer_id, payload.ends_on))


@router.delete("/owner/offers/{offer_id}", response_model=OwnerShop)
async def remove_offer(offer_id: UUID, user: UUID = Depends(get_current_auth_user_id), session: AsyncSession = Depends(get_db),
                       settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.delete_offer(session, settings, user, offer_id))


@router.post("/owner/shops/{shop_id}/menu", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_menu_image(shop_id: UUID, payload: MenuImageInput, user: UUID = Depends(get_current_auth_user_id),
                         session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.add_menu_image(session, settings, user, shop_id, payload.image))


@router.post("/owner/shops/{shop_id}/menu/pdf", response_model=OwnerShop, status_code=status.HTTP_201_CREATED)
async def add_menu_pdf(shop_id: UUID, request: Request, user: UUID = Depends(get_current_auth_user_id),
                       session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    """The body is the raw PDF (≤1 MB). Replaces the shop's previous PDF menu."""
    return await _run(service.add_menu_pdf(session, settings, user, shop_id, await request.body()))


@router.delete("/owner/menu/{page_id}", response_model=OwnerShop)
async def remove_menu_page(page_id: UUID, user: UUID = Depends(get_current_auth_user_id),
                           session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> OwnerShop:
    return await _run(service.delete_menu_page(session, settings, user, page_id))


@router.post("/owner/packs/order")
async def pack_order(payload: PackOrderInput, user: UUID = Depends(get_current_auth_user_id),
                     session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return await _run(payments.create_order(session, settings, user, payload))


@router.post("/owner/packs/verify")
async def pack_verify(proof: PaymentProof, user: UUID = Depends(get_current_auth_user_id),
                      session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> dict:
    return await _run(payments.verify(session, settings, user, proof))


# ---------- admin (/admin/offers) ----------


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
