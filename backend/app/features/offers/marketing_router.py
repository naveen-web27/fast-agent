"""Admin "📣 Marketing": weekly offer messages on WhatsApp to people who said "send me offers" (platform admins only).

GET  /api/v1/admin/offers/marketing?area=636 - who is due, per postal district, a preview and past sends.
POST /api/v1/admin/offers/marketing/send     - {area: "636" | null}; sends in the background (202). Off until an approved
                                               Marketing template is set (WHATSAPP_MARKETING_TEMPLATE).
"""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal, get_db
from app.features.admin.router import require_platform_admin
from app.features.offers import marketing_service
from app.models.user import User

router = APIRouter()
District = Annotated[str | None, Query(pattern=r"^[1-9][0-9]{2}$", description="Postal district: first 3 PIN digits")]


class AreaOut(BaseModel):
    area: str
    name: str | None
    people: int
    due: int
    new_offers: int
    top: str | None


class PreviewOut(BaseModel):
    area: str
    area_name: str
    count: int
    top: str
    text: str


class CampaignOut(BaseModel):
    id: UUID
    area: str | None
    status: str
    audience: int
    sent: int
    skipped: int
    failed: int
    created_at: datetime
    finished_at: datetime | None


class Totals(BaseModel):
    opted_in: int
    opted_out: int
    no_area: int


class MarketingOverview(BaseModel):
    enabled: bool
    problem: str | None
    template: str | None
    min_days: int
    new_days: int
    totals: Totals
    areas: list[AreaOut]
    selected: str | None
    will_get: int
    skipped: int
    preview: PreviewOut | None
    sending: bool
    campaigns: list[CampaignOut]


class SendInput(BaseModel):
    model_config = {"extra": "forbid"}
    area: str | None = Field(default=None, pattern=r"^[1-9][0-9]{2}$")


class SendOut(BaseModel):
    campaign_id: UUID
    recipients: int


@router.get("", response_model=MarketingOverview)
async def overview(area: District = None, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db),
                   settings: Settings = Depends(get_settings)) -> MarketingOverview:
    return MarketingOverview(**await marketing_service.overview(session, settings, area))


@router.post("/send", response_model=SendOut, status_code=status.HTTP_202_ACCEPTED)
async def send(payload: SendInput, background: BackgroundTasks, admin: User = Depends(require_platform_admin),
               session: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)) -> SendOut:
    try:
        campaign_id, recipients, content = await marketing_service.start(session, settings, payload.area, admin.auth_user_id)
    except marketing_service.MarketingError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    background.add_task(marketing_service.send, SessionLocal, settings, campaign_id, recipients, content)
    return SendOut(campaign_id=campaign_id, recipients=len(recipients))
