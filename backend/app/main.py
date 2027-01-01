"""RightConnect FastAPI application entry point."""
import asyncio
import logging
import re
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.protection import ProtectionMiddleware, SecurityHeadersMiddleware
from app.db.session import engine
from app.features.locations.loader import ensure_directory_loaded
from app.features.notifications.digest import run_daily_digest
from app.features.offers import rules as offer_rules
from app.features.offers.maintenance import flush_stats_now, run_offer_cleanup, run_stats_flush
from app.features.offers.share import router as offer_share_router
from app.features.router import feature_router

settings = get_settings()
security_log = logging.getLogger("rightconnect.security")

# The interactive API docs list every endpoint, so they are off unless API_DOCS_ENABLED=true (e.g. locally).
docs = settings.api_docs_enabled
app = FastAPI(
    title=settings.app_name,
    docs_url="/docs" if docs else None,
    redoc_url="/redoc" if docs else None,
    openapi_url="/openapi.json" if docs else None,
)
# Added innermost first: requests pass security headers -> CORS -> protection -> routes, so 403/429 answers still
# carry CORS and security headers.
app.add_middleware(
    ProtectionMiddleware,
    api_prefix=settings.api_prefix,
    proxy_hops=settings.trusted_proxy_hops,
    max_body_bytes=settings.max_request_body_bytes,
    rate_limits_enabled=settings.rate_limits_enabled,
    log=security_log.warning,
    # Menu PDFs are sent as the raw body and may be larger than the normal cap.
    large_bodies=(("POST", re.compile(r"/offers/owner/shops/[0-9a-fA-F-]{36}/menu/pdf"), offer_rules.MAX_MENU_PDF_BYTES + 16_384),),
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Worker-Key", "X-Report-Token"],
)
app.add_middleware(SecurityHeadersMiddleware, api_prefix=settings.api_prefix)
app.include_router(feature_router, prefix=settings.api_prefix)


@app.on_event("startup")
async def load_reference_data() -> None:
    # Runs in the background so the server starts answering immediately.
    asyncio.get_running_loop().create_task(ensure_directory_loaded(engine))
    # Removes ended offer posters and abandoned checkouts every hour.
    asyncio.get_running_loop().create_task(run_offer_cleanup())
    # Daily "new offers near you" app notification (only when FIREBASE_SERVICE_ACCOUNT is set).
    asyncio.get_running_loop().create_task(run_daily_digest())
    # Writes buffered offer analytics (views, calls, searches) in batches every 20 seconds.
    asyncio.get_running_loop().create_task(run_stats_flush())


@app.on_event("shutdown")
async def save_buffered_stats() -> None:
    await flush_stats_now()

admin_page = Path(__file__).resolve().parents[1] / "admin" / "index.html"
marketing_leads_page = Path(__file__).resolve().parents[1] / "admin" / "marketing-leads.html"
matrimony_page = Path(__file__).resolve().parents[1] / "admin" / "matrimony.html"
offers_page = Path(__file__).resolve().parents[1] / "admin" / "offers.html"
admin_basic = HTTPBasic(realm="RightConnect admin")


def _require_admin_basic(credentials: HTTPBasicCredentials = Depends(admin_basic)) -> None:
    user_ok = secrets.compare_digest(credentials.username.encode(), settings.admin_basic_user.encode())
    password_ok = secrets.compare_digest(credentials.password.encode(), settings.admin_basic_password.encode())
    if not (user_ok and password_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": 'Basic realm="RightConnect admin"'},
        )


# Admin UI is off unless ADMIN_PATH and both Basic-auth credentials are configured.
if settings.admin_path.startswith("/") and len(settings.admin_path) > 1 and settings.admin_basic_user and settings.admin_basic_password:

    @app.get(settings.admin_path.rstrip("/"), include_in_schema=False, dependencies=[Depends(_require_admin_basic)])
    async def admin_console() -> FileResponse:
        return FileResponse(admin_page, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})

    # RightConnect Marketing (posters + ads agency) lead pipeline, behind the same Basic auth.
    @app.get(f"{settings.admin_path.rstrip('/')}/marketing-leads", include_in_schema=False, dependencies=[Depends(_require_admin_basic)])
    async def marketing_leads_console() -> FileResponse:
        return FileResponse(marketing_leads_page, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})

    # Thirumana Thagaval Maiyam (marriage bureau) broker console, behind the same Basic auth.
    @app.get(f"{settings.admin_path.rstrip('/')}/matrimony", include_in_schema=False, dependencies=[Depends(_require_admin_basic)])
    async def matrimony_console() -> FileResponse:
        return FileResponse(matrimony_page, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})

    # Namma Ooru Offers moderation (reports, dislikes, hide/restore), behind the same Basic auth.
    @app.get(f"{settings.admin_path.rstrip('/')}/offers", include_in_schema=False, dependencies=[Depends(_require_admin_basic)])
    async def offers_console() -> FileResponse:
        return FileResponse(offers_page, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})


@app.get("/.well-known/assetlinks.json", include_in_schema=False)
async def android_asset_links() -> list[dict]:
    fingerprints = [fp.strip().upper() for fp in settings.android_sha256_fingerprints.split(",") if fp.strip()]
    if not fingerprints:
        return []
    return [
        {
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": settings.android_package_name,
                "sha256_cert_fingerprints": fingerprints,
            },
        }
    ]


# Short offer/shop share links with WhatsApp preview tags; must be added before the static mount.
app.include_router(offer_share_router)

frontend_dir = Path(__file__).resolve().parents[2] / "frontend"


# RightOffers domains (OFFERS_DOMAINS) open the offers page at "/"; RightConnect keeps its home page.
@app.get("/", include_in_schema=False)
async def home(request: Request) -> FileResponse:
    if offer_rules.offers_host(request.headers.get("host"), settings.offers_domain_list):
        return FileResponse(frontend_dir / "pages" / "offers.html", headers={"Cache-Control": "no-cache"})
    return FileResponse(frontend_dir / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")