"""Single registry for all feature routers imported by the application entry point."""
from fastapi import APIRouter

from app.features.admin.router import router as admin_router
from app.features.ai_reports.router import router as ai_reports_router
from app.features.auth.router import router as auth_router
from app.features.booking.router import router as booking_router
from app.features.claims.router import router as claims_router
from app.features.dashboard.router import router as dashboard_router
from app.features.health.router import router as health_router
from app.features.leads.router import router as leads_router
from app.features.locations.router import router as locations_router
from app.features.marketing.router import router as marketing_router
from app.features.marketplace.router import router as marketplace_router
from app.features.matrimony.router import public_router as matrimony_public_router
from app.features.matrimony.router import router as matrimony_router
from app.features.notifications.router import admin_router as notifications_admin_router
from app.features.offers.router import admin_router as offers_admin_router
from app.features.offers.router import router as offers_router
from app.features.offers.bot_router import chat_router as offers_bot_router
from app.features.offers.marketing_router import router as offers_marketing_router
from app.features.offers.bot_router import webhook_router as whatsapp_webhook_router
from app.features.organizations.router import router as organizations_router
from app.features.payments.router import router as payments_router
from app.features.porutham.router import router as porutham_router
from app.features.profiles.router import router as profiles_router
from app.features.requests.router import router as requests_router
from app.features.showcases.router import router as showcases_router
from app.features.workers.router import router as workers_router

feature_router = APIRouter()
feature_router.include_router(ai_reports_router)
feature_router.include_router(health_router, tags=["health"])
feature_router.include_router(locations_router, prefix="/locations", tags=["locations"])
feature_router.include_router(auth_router, prefix="/auth", tags=["auth"])
feature_router.include_router(marketplace_router, tags=["marketplace"])
feature_router.include_router(profiles_router, tags=["profiles"])
feature_router.include_router(showcases_router, tags=["showcases"])
feature_router.include_router(leads_router, prefix="/admin/leads", tags=["admin"])
feature_router.include_router(marketing_router, prefix="/admin/marketing-leads", tags=["admin"])
feature_router.include_router(matrimony_router, prefix="/admin/matrimony", tags=["admin"])
feature_router.include_router(matrimony_public_router, prefix="/matrimony", tags=["matrimony"])
feature_router.include_router(offers_marketing_router, prefix="/admin/offers/marketing", tags=["admin"])
feature_router.include_router(offers_admin_router, prefix="/admin/offers", tags=["admin"])
feature_router.include_router(notifications_admin_router, prefix="/admin/notifications", tags=["admin"])
feature_router.include_router(offers_bot_router, prefix="/offers", tags=["offers"])
feature_router.include_router(offers_router, prefix="/offers", tags=["offers"])
feature_router.include_router(whatsapp_webhook_router, prefix="/whatsapp", tags=["whatsapp"])
feature_router.include_router(admin_router, prefix="/admin", tags=["admin"])
feature_router.include_router(requests_router, prefix="/requests", tags=["requests"])
feature_router.include_router(booking_router, prefix="/requests", tags=["booking"])
feature_router.include_router(organizations_router, prefix="/organizations", tags=["organizations"])
feature_router.include_router(claims_router, prefix="/claims", tags=["claims"])
feature_router.include_router(workers_router, prefix="/workers", tags=["workers"])
feature_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])
feature_router.include_router(payments_router, prefix="/payments", tags=["payments"])
feature_router.include_router(porutham_router, prefix="/porutham", tags=["porutham"])
