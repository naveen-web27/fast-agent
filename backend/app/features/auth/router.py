"""HTTP endpoints for authentication handoff and role onboarding."""
import json
import logging
import time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.features.auth import whatsapp
from app.features.auth.email import EmailDeliveryError, EmailNotConfiguredError
from app.features.auth.whatsapp_otp import HookSignatureError, hook_error, hook_target, verify_hook, whatsapp_to
from app.features.auth.schemas import (
    CompanyMembership,
    CompanyRequest,
    DomainOtpSendRequest,
    DomainOtpVerifyRequest,
    ExpertProfileRequest,
    ExpertProfileSummary,
    IdentitiesResponse,
    InterestRequest,
    InterestsResponse,
    LookingRequest,
    MyProfileUpdate,
    OnboardingRequest,
    PhoneCheckRequest,
    PhoneCheckResponse,
    UserResponse,
)
from app.features.auth.service import (
    PHONE_TAKEN_MESSAGE,
    CompanyConflictError,
    ExpertProfileConflictError,
    IdentityNotFoundError,
    InvalidOtpError,
    OnboardingConflictError,
    OrganizationAccessError,
    SignupFieldConflictError,
    add_company,
    add_expert_profile,
    add_interest,
    create_user_profile,
    delete_my_account,
    delete_my_company,
    delete_my_expert_profile,
    get_identities,
    get_user_profile,
    phone_registered_to_other,
    remove_interest,
    send_domain_otp,
    set_looking,
    update_my_profile,
    verify_domain_otp,
)
from app.security.dependencies import get_current_auth_user_id

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/provider-config")
async def get_provider_config() -> dict[str, str | bool]:
    """Expose only the public Supabase browser configuration needed for OAuth (and whether WhatsApp sign-in is on)."""
    settings = get_settings()
    return {
        "supabase_url": settings.supabase_url,
        "supabase_publishable_key": settings.supabase_publishable_key,
        "whatsapp_signin": settings.whatsapp_signin,
    }


@router.post("/hooks/send-sms", include_in_schema=False)
async def send_sms_hook(request: Request) -> JSONResponse:
    """Supabase Auth's Send SMS hook: deliver the sign-in / number-check code on WhatsApp.

    Signed with Standard Webhooks (SUPABASE_SMS_HOOK_SECRET). Errors are answered in Supabase's hook format so the
    message reaches the person signing in."""
    settings = get_settings()
    body = await request.body()
    try:
        verify_hook(settings.supabase_sms_hook_secret, request.headers, body, time.time())
    except HookSignatureError as exc:
        logger.warning("Rejected Send SMS hook: %s", exc)
        return JSONResponse(hook_error(401, "Unauthorized"), status_code=status.HTTP_401_UNAUTHORIZED)
    try:
        phone, code = hook_target(json.loads(body))
    except (ValueError, AttributeError):
        return JSONResponse(hook_error(400, "Bad hook payload"))
    to = whatsapp_to(phone)
    if not to or not code:
        return JSONResponse(hook_error(400, "WhatsApp sign-in works with Indian mobile numbers (+91) only."))
    try:
        await whatsapp.send_otp(settings, to, code)
    except whatsapp.WhatsAppNotConfiguredError:
        return JSONResponse(hook_error(503, "WhatsApp sign-in is not available right now. Please sign in with Google."))
    except whatsapp.WhatsAppDeliveryError as exc:
        return JSONResponse(hook_error(exc.status, str(exc)))
    return JSONResponse({})


@router.get("/me", response_model=UserResponse)
async def get_current_user(
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Return the caller's onboarded profile, or 404 if onboarding hasn't happened yet."""
    profile = await get_user_profile(session, auth_user_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onboarding not completed")
    return profile


@router.patch("/me", response_model=UserResponse)
async def edit_my_profile(
    payload: MyProfileUpdate,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Update the caller's own name, photo, city and short about text."""
    profile = await update_my_profile(session, auth_user_id, payload)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onboarding not completed")
    return profile


@router.put("/looking", response_model=UserResponse)
async def update_looking(
    payload: LookingRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Customer turns 'looking for help' back on with a new need, or off when they're done."""
    try:
        return await set_looking(session, auth_user_id, payload.looking, payload.need)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    """Delete the caller's account (soft delete). Signing in again starts a fresh signup."""
    try:
        await delete_my_account(session, auth_user_id)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/identities/expert", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expert_profile(
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    try:
        await delete_my_expert_profile(session, auth_user_id)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/identities/companies/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company(
    organization_id: UUID,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> None:
    try:
        await delete_my_company(session, auth_user_id, organization_id)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except OrganizationAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get("/identities", response_model=IdentitiesResponse)
async def list_identities(
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> IdentitiesResponse:
    """Return everything this account can act as: customer, expert profile, and/or companies."""
    identities = await get_identities(session, auth_user_id)
    if identities is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Onboarding not completed")
    return identities


@router.post("/onboarding", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def complete_onboarding(
    payload: OnboardingRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Create a role-specific application profile after external verification."""
    try:
        return await create_user_profile(session, auth_user_id, payload)
    except OnboardingConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except SignupFieldConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": f"{exc.field}_taken", "field": exc.field, "message": exc.message},
        ) from exc


@router.post("/phone-check", response_model=PhoneCheckResponse)
async def check_phone(
    payload: PhoneCheckRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> PhoneCheckResponse:
    """Tell the signup wizard whether the mobile number is free before the user moves on."""
    if await phone_registered_to_other(session, payload.phone, auth_user_id):
        return PhoneCheckResponse(available=False, message=PHONE_TAKEN_MESSAGE)
    return PhoneCheckResponse(available=True)


@router.post("/identities/expert", response_model=ExpertProfileSummary, status_code=status.HTTP_201_CREATED)
async def create_expert_profile(
    payload: ExpertProfileRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> ExpertProfileSummary:
    """Add a personal expert listing to an existing account."""
    try:
        return await add_expert_profile(session, auth_user_id, payload)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ExpertProfileConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/identities/companies", response_model=CompanyMembership, status_code=status.HTTP_201_CREATED)
async def create_company(
    payload: CompanyRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> CompanyMembership:
    """Register a new company and make the caller its first admin."""
    try:
        return await add_company(session, auth_user_id, payload)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except CompanyConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/identities/companies/domain-otp/send", status_code=status.HTTP_202_ACCEPTED)
async def request_domain_otp(
    payload: DomainOtpSendRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Email a one-time code to prove control of a company email address."""
    try:
        await send_domain_otp(session, settings, auth_user_id, payload.organization_id, payload.email)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except OrganizationAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except EmailNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email sending is not set up on the server yet. Please try again later or contact support.",
        ) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="We couldn't deliver the code to this email. Check the address or try again later.",
        ) from exc
    return {"status": "sent"}


@router.post("/identities/companies/domain-otp/verify")
async def confirm_domain_otp(
    payload: DomainOtpVerifyRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Confirm a code and mark the company's email domain as verified."""
    try:
        await verify_domain_otp(session, auth_user_id, payload.organization_id, payload.email, payload.code)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except OrganizationAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except InvalidOtpError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"status": "verified"}


@router.post("/interests", response_model=InterestsResponse)
async def save_interest(
    payload: InterestRequest,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> InterestsResponse:
    """Add an area of interest, seeded at onboarding or captured from a marketplace search."""
    try:
        interests = await add_interest(session, auth_user_id, payload.interest)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return InterestsResponse(interests=interests)


@router.delete("/interests", response_model=InterestsResponse)
async def delete_interest(
    interest: str,
    auth_user_id: UUID = Depends(get_current_auth_user_id),
    session: AsyncSession = Depends(get_db),
) -> InterestsResponse:
    """Remove an area of interest from the caller's saved list (used by the settings editor)."""
    try:
        interests = await remove_interest(session, auth_user_id, interest)
    except IdentityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return InterestsResponse(interests=interests)
