"""Marriage bureau endpoints: the public application form (/matrimony) and the broker console API (/admin/matrimony)."""
from collections.abc import Awaitable
from typing import Annotated, Literal, TypeVar
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.features.admin.router import require_platform_admin
from app.features.matrimony import service, shares
from app.features.matrimony.schemas import (Application, ApplicationReceipt, DocumentOut, PhotoOut, PhotoUpload, ProfileCreate,
                                            ProfileOut, ProfileUpdate, ProposalCreate, ProposalOut, ProposalUpdate, PublicPhotoUpload,
                                            PublicShare, QuickMatch, ShareCreate, ShareCreated, ShareOut, ShortlistIds, SharedProfile,
                                            StatusChange)
from app.models.user import User

public_router = APIRouter()
router = APIRouter()

T = TypeVar("T")
ProfileRef = Annotated[str, Path(min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]
ERROR_STATUS = {
    service.NotFoundError: status.HTTP_404_NOT_FOUND,
    service.InvalidError: status.HTTP_422_UNPROCESSABLE_ENTITY,
    service.ConflictError: status.HTTP_409_CONFLICT,
    shares.LinkClosedError: status.HTTP_410_GONE,
}
Language = Literal["ta", "en"]


async def _run(action: Awaitable[T]) -> T:
    try:
        return await action
    except tuple(ERROR_STATUS) as exc:
        raise HTTPException(status_code=ERROR_STATUS[type(exc)], detail=str(exc)) from exc


# ---------- public form ----------


@public_router.post("/applications", response_model=ApplicationReceipt, status_code=status.HTTP_201_CREATED)
async def apply(payload: Application, session: AsyncSession = Depends(get_db)) -> ApplicationReceipt:
    """A family registers a bride or groom. The profile stays hidden (pending) until the bureau verifies it."""
    return await _run(service.submit_application(session, payload))


@public_router.post("/applications/{profile_id}/photos", response_model=PhotoOut, status_code=status.HTTP_201_CREATED)
async def apply_photo(profile_id: UUID, payload: PublicPhotoUpload, session: AsyncSession = Depends(get_db)) -> PhotoOut:
    return await _run(service.add_public_photo(session, profile_id, payload))


# ---------- broker console ----------


@router.get("/profiles", response_model=list[ProfileOut])
async def profiles(_: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> list[ProfileOut]:
    return await service.list_profiles(session)


@router.post("/profiles", response_model=ProfileOut, status_code=status.HTTP_201_CREATED)
async def add_profile(payload: ProfileCreate, admin: User = Depends(require_platform_admin),
                      session: AsyncSession = Depends(get_db)) -> ProfileOut:
    return await service.create_profile(session, admin, payload)


@router.put("/profiles/{profile_id}", response_model=ProfileOut)
async def edit_profile(profile_id: UUID, payload: ProfileUpdate, _: User = Depends(require_platform_admin),
                       session: AsyncSession = Depends(get_db)) -> ProfileOut:
    return await _run(service.update_profile(session, profile_id, payload))


@router.post("/profiles/{profile_id}/status", response_model=ProfileOut)
async def change_status(profile_id: UUID, payload: StatusChange, admin: User = Depends(require_platform_admin),
                        session: AsyncSession = Depends(get_db)) -> ProfileOut:
    """Verify (active), reject, hold, or mark engaged/married."""
    return await _run(service.set_status(session, admin, profile_id, payload))


@router.delete("/profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_profile(profile_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.delete_profile(session, profile_id))


@router.post("/profiles/{profile_id}/photos", response_model=PhotoOut, status_code=status.HTTP_201_CREATED)
async def add_photo(profile_id: UUID, payload: PhotoUpload, _: User = Depends(require_platform_admin),
                    session: AsyncSession = Depends(get_db)) -> PhotoOut:
    return await _run(service.add_photo(session, profile_id, payload))


@router.get("/photos/{photo_id}")
async def photo(photo_id: UUID, size: Literal["full", "thumb"] = "full", _: User = Depends(require_platform_admin),
                session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(service.photo_bytes(session, photo_id, size == "thumb"))
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, max-age=86400"})


@router.post("/photos/{photo_id}/main", status_code=status.HTTP_204_NO_CONTENT)
async def main_photo(photo_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.make_main_photo(session, photo_id))


@router.delete("/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_photo(photo_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.delete_photo(session, photo_id))


@router.post("/profiles/{profile_id}/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def add_document(profile_id: UUID, request: Request, name: str = Query(default="", max_length=200),
                       admin: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> DocumentOut:
    """Attach a medical report. The body is the raw PDF/JPG/PNG file (≤1 MB); `name` is the original file name."""
    return await _run(service.add_document(session, admin, profile_id, await request.body(), name))


@router.get("/documents/{document_id}")
async def document(document_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type, file_name = await _run(service.document_bytes(session, document_id))
    return Response(content=data, media_type=content_type,
                    headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(file_name)}", "Cache-Control": "private, no-store",
                             "X-Content-Type-Options": "nosniff"})


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_document(document_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.delete_document(session, document_id))


@router.get("/profiles/{profile_id}/matches")
async def matches(profile_id: UUID, limit: int = Query(default=200, ge=1, le=1000), _: User = Depends(require_platform_admin),
                  session: AsyncSession = Depends(get_db)) -> list[dict]:
    """Active profiles of the opposite gender ranked by match score (porutham, age gap, dosham, location, expectations)."""
    return await _run(service.recommendations(session, profile_id, limit))


@router.get("/match")
async def match(a: UUID, b: UUID, language: Language = "ta", _: User = Depends(require_platform_admin),
                session: AsyncSession = Depends(get_db)) -> dict:
    """Full comparison of one bride and one groom, including the 12 porutham checks and jathagam checks."""
    return await _run(service.match_detail(session, a, b, language))


@router.post("/quick-match")
async def quick_match(payload: QuickMatch, _: User = Depends(require_platform_admin)) -> dict:
    """Porutham for two people who aren't registered: star details or birth details for each."""
    try:
        return service.quick_match(payload)
    except service.InvalidError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/proposals", response_model=list[ProposalOut])
async def proposals(_: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> list[ProposalOut]:
    return await service.list_proposals(session)


@router.post("/proposals", response_model=ProposalOut, status_code=status.HTTP_201_CREATED)
async def add_proposal(payload: ProposalCreate, admin: User = Depends(require_platform_admin),
                       session: AsyncSession = Depends(get_db)) -> ProposalOut:
    return await _run(service.create_proposal(session, admin, payload))


@router.patch("/proposals/{proposal_id}", response_model=ProposalOut)
async def edit_proposal(proposal_id: UUID, payload: ProposalUpdate, _: User = Depends(require_platform_admin),
                        session: AsyncSession = Depends(get_db)) -> ProposalOut:
    """Move along: suggested → biodata shared → families talking → ponnu paarthal → nichayam → married (or dropped)."""
    return await _run(service.update_proposal(session, proposal_id, payload))


@router.delete("/proposals/{proposal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_proposal(proposal_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> None:
    await _run(service.delete_proposal(session, proposal_id))


# ---------- customer shortlist links ----------


@router.post("/profiles/{profile_id}/shares", response_model=ShareCreated, status_code=status.HTTP_201_CREATED)
async def create_share(profile_id: UUID, payload: ShareCreate, admin: User = Depends(require_platform_admin),
                       session: AsyncSession = Depends(get_db)) -> ShareCreated:
    """Create a shortlist link. The token in the response is shown only once."""
    return await _run(shares.create_share(session, admin, profile_id, payload))


@router.get("/profiles/{profile_id}/shares", response_model=list[ShareOut])
async def list_shares(profile_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> list[ShareOut]:
    return await _run(shares.list_shares(session, profile_id))


@router.post("/shares/{share_id}/revoke", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share(share_id: UUID, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> None:
    await _run(shares.revoke_share(session, share_id))


@router.post("/shares/{share_id}/profiles/{profile_id}/revoke", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share_profile(share_id: UUID, profile_id: UUID, _: User = Depends(require_platform_admin),
                               session: AsyncSession = Depends(get_db)) -> None:
    await _run(shares.revoke_item(session, share_id, profile_id))


@router.post("/shortlist/zip")
async def shortlist_zip(payload: ShortlistIds, _: User = Depends(require_platform_admin), session: AsyncSession = Depends(get_db)) -> Response:
    """Download the photos and jathagam pages of the selected profiles as one ZIP, one folder per profile."""
    data, filename = await _run(shares.shortlist_zip(session, payload.profile_ids))
    return Response(content=data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})


# ---------- customer view of a shortlist link (public, token protected) ----------


@public_router.get("/share/{token}", response_model=PublicShare)
async def shared_list(token: str, session: AsyncSession = Depends(get_db)) -> PublicShare:
    """Opening the master link counts as one view, so the view limit is checked here only."""
    return await _run(shares.master_view(session, token))


@public_router.get("/share/{token}/photos/{photo_id}")
async def shared_list_photo(token: str, photo_id: UUID, size: Literal["full", "thumb"] = "thumb",
                            session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(shares.photo_by_token(session, token, photo_id, size == "thumb"))
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "no-store"})


@public_router.get("/shared-profile/{ref}", response_model=SharedProfile)
async def shared_profile(ref: ProfileRef, session: AsyncSession = Depends(get_db)) -> SharedProfile:
    """The per-profile link sent on WhatsApp. Stops working when the master link is revoked or expires."""
    return await _run(shares.profile_view(session, ref))


@public_router.get("/shared-profile/{ref}/photos/{photo_id}")
async def shared_profile_photo(ref: ProfileRef, photo_id: UUID, size: Literal["full", "thumb"] = "thumb",
                               session: AsyncSession = Depends(get_db)) -> Response:
    data, content_type = await _run(shares.photo_by_ref(session, ref, photo_id, size == "thumb"))
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "no-store"})
