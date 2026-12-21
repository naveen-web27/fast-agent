"""Short share links (/o/<code> for an offer, /s/<code> for a shop, /m/<code> for the table QR) with WhatsApp/Facebook
preview tags.

The static page cannot set per-offer Open Graph tags, so these tiny HTML pages carry them and forward to the page.
"""
from html import escape
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.features.offers import rules
from app.features.offers.service import live_offer, live_video, now_utc, video_cover_url
from app.models.offer import Offer, OfferShop, OfferVideo

router = APIRouter()
Slug = Annotated[str, Path(min_length=6, max_length=16, pattern=r"^[a-z0-9]+$")]
PAGE = "/pages/offers.html"


def site(request: Request, settings: Settings) -> tuple[str, str]:
    """(base URL, offers page path): the RightOffers domain serves the offers page at "/", RightConnect at /pages/offers.html."""
    host = rules.offers_host(request.headers.get("host"), settings.offers_domain_list)
    return (f"https://{host}", "/") if host else (settings.app_base_url.rstrip("/"), PAGE)


SITE = "RightOffers · RightConnect"


def preview_page(base: str, target: str, title: str, description: str, image: str | None) -> HTMLResponse:
    url = f"{base}{target}"
    tags = [
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(description)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        f'<meta property="og:site_name" content="{escape(SITE)}">',
        '<meta property="og:type" content="website">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    if image:
        # Video covers may be YouTube thumbnails (absolute https links); posters are our own paths.
        absolute = image.startswith("https://")
        tags += [f'<meta property="og:image" content="{escape(image if absolute else base + image)}">']
        if not absolute:
            tags += ['<meta property="og:image:type" content="image/jpeg">',
                     '<meta property="og:image:width" content="540">', '<meta property="og:image:height" content="675">']
    html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title>{''.join(tags)}"
        f'<meta http-equiv="refresh" content="0;url={escape(target)}">'
        f'<link rel="canonical" href="{escape(url)}"></head>'
        f'<body style="font-family:system-ui;background:#0b0b12;color:#fff;display:grid;place-items:center;min-height:100vh">'
        f'<a style="color:#ffd166" href="{escape(target)}">{escape(title)} →</a></body></html>'
    )
    return HTMLResponse(html, headers={"Cache-Control": "public, max-age=300"})


@router.get("/o/{slug}", include_in_schema=False)
async def offer_link(slug: Slug, request: Request, session: AsyncSession = Depends(get_db),
                     settings: Settings = Depends(get_settings)) -> HTMLResponse:
    base, page = site(request, settings)
    row = (await session.execute(
        select(Offer, OfferShop).join(OfferShop, OfferShop.id == Offer.shop_id)
        .where(Offer.slug == slug, live_offer(now_utc())).options(defer(Offer.poster), defer(Offer.thumb)))).first()
    if row is None:
        return preview_page(base, page, "This offer has ended", "See today's offers from shops near you.", None)
    offer, shop = row
    headline = f"{offer.discount_label} · {offer.title}" if offer.discount_label else offer.title
    place = ", ".join(part for part in (shop.area, shop.district) if part)
    return preview_page(base, f"{page}?o={offer.slug}", f"{headline} — {shop.name}",
                        f"{place} · RightOffers" if place else "RightOffers",
                        f"/api/v1/offers/posters/{offer.id}?size=thumb&v={int(offer.updated_at.timestamp())}")


@router.get("/s/{slug}", include_in_schema=False)
async def shop_link(slug: Slug, request: Request, session: AsyncSession = Depends(get_db),
                    settings: Settings = Depends(get_settings)) -> HTMLResponse:
    base, page = site(request, settings)
    shop = await session.scalar(select(OfferShop).where(OfferShop.slug == slug, OfferShop.status == "active"))
    if shop is None:
        return preview_page(base, page, "RightOffers", "See today's offers from shops near you.", None)
    now = now_utc()
    cover = (await session.execute(
        select(Offer.id, Offer.updated_at).join(OfferShop, OfferShop.id == Offer.shop_id)
        .where(Offer.shop_id == shop.id, live_offer(now)).order_by(Offer.starts_at.desc()).limit(1))).first()
    image = f"/api/v1/offers/posters/{cover[0]}?size=thumb&v={int(cover[1].timestamp())}" if cover else None
    place = ", ".join(part for part in (shop.area, shop.district) if part)
    return preview_page(base, f"{page}?shop={shop.slug}", f"{shop.name} — offers & menu",
                        f"{place} · RightOffers" if place else "RightOffers", image)


@router.get("/v/{video_id}", include_in_schema=False)
async def video_link(video_id: UUID, request: Request, session: AsyncSession = Depends(get_db),
                     settings: Settings = Depends(get_settings)) -> HTMLResponse:
    """A shared offer video: WhatsApp preview with its cover, then the offers page opens and plays it."""
    base, page = site(request, settings)
    row = (await session.execute(
        select(OfferVideo, OfferShop).join(OfferShop, OfferShop.id == OfferVideo.shop_id)
        .where(OfferVideo.id == video_id, live_video(now_utc())).options(defer(OfferVideo.cover)))).first()
    if row is None:
        return preview_page(base, page, "This video has ended", "See today's offers from shops near you.", None)
    video, shop = row
    place = ", ".join(part for part in (shop.area, shop.district) if part)
    return preview_page(base, f"{page}?video={video.id}", f"▶ {video.title} — {shop.name}",
                        f"{place} · RightOffers" if place else "RightOffers", video_cover_url(video))


@router.get("/m/{slug}", include_in_schema=False)
async def table_qr_link(slug: Slug, request: Request, session: AsyncSession = Depends(get_db),
                        settings: Settings = Depends(get_settings)) -> HTMLResponse:
    """The printed table QR: opens the shop's menu & review page."""
    base, page = site(request, settings)
    shop = await session.scalar(select(OfferShop).where(OfferShop.slug == slug, OfferShop.status == "active"))
    if shop is None:
        return preview_page(base, page, "RightOffers", "See today's offers from shops near you.", None)
    return preview_page(base, f"{page}?qr={shop.slug}", f"{shop.name} — menu & feedback",
                        "Scan · See the menu · Share your feedback", None)
