"""Admin endpoints for RightOffers app notifications (/admin/notifications): status and announcements."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.features.admin.router import require_platform_admin
from app.features.notifications import fcm, rules, service
from app.features.notifications.schemas import BroadcastInput, BroadcastResult, PushStatus
from app.models.user import User

admin_router = APIRouter()


@admin_router.get("/status", response_model=PushStatus)
async def push_status(_: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db),
                      settings: Settings = Depends(get_settings)) -> PushStatus:
    problem = fcm.config_problem(settings)
    return PushStatus(configured=problem is None, problem=problem, digest_hour_ist=settings.push_digest_hour_ist,
                      open_url=settings.push_open_url, recent_digests=await service.recent_digests(session))


@admin_router.post("/broadcast", response_model=BroadcastResult)
async def push_broadcast(payload: BroadcastInput, _: User = Depends(require_platform_admin),
                         settings: Settings = Depends(get_settings)) -> BroadcastResult:
    """Sends a custom notification to every app, or to one PIN code's district."""
    try:
        return await service.broadcast(fcm.get_sender(settings), settings, payload.title, payload.body, payload.pincode)
    except rules.RuleError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except fcm.PushUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except fcm.PushSendError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
