"""Marriage bureau data access: profiles, public applications, photos, matching and proposals."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from app.features.matrimony import rules
from app.features.matrimony.schemas import (Application, ApplicationReceipt, DocumentOut, PersonInput, PhotoOut, PhotoUpload,
                                            ProfileCreate, ProfileOut, ProfileUpdate, ProposalCreate, ProposalOut, ProposalUpdate,
                                            PublicPhotoUpload, QuickMatch, StatusChange)
from app.models.matrimony import MatrimonyDocument, MatrimonyPhoto, MatrimonyProfile, MatrimonyProposal
from app.models.user import User

STAR_KEYS = ("rasi", "nakshatra", "pada", "lagnam")
HOROSCOPE_KEYS = STAR_KEYS + ("chevvai_dosham", "rahu_ketu_dosham")
MAX_PHOTO_BYTES = 500_000
MAX_THUMB_BYTES = 40_000
PHOTO_LIMITS = {"photo": 6, "horoscope": 2}
PUBLIC_PHOTO_LIMITS = {"photo": 4, "horoscope": 2}
UPLOAD_WINDOW = timedelta(hours=2)
SIGNATURES = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG\r\n\x1a\n", "image/png"))
# Medical reports are uploaded as the raw request body, which the API caps at about 1 MB.
MAX_DOCUMENT_BYTES = 1_000_000
DOCUMENT_LIMIT = 4
DOCUMENT_SIGNATURES = ((b"%PDF-", "application/pdf"),) + SIGNATURES
DOCUMENT_EXTENSIONS = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}
UNSAFE_FILENAME_CHARS = re.compile(r"[\\/:*?\"<>|\x00-\x1f]+")
# Moving a proposal to these stages updates both people so they leave the active list.
STAGE_STATUS = {"nichayam": "engaged", "married": "married"}
PROFILE_COLUMNS = [column for column in MatrimonyProfile.__table__.columns.keys() if column != "upload_token_hash"]


class NotFoundError(Exception):
    """The profile, photo or proposal doesn't exist."""


class InvalidError(Exception):
    """The request can't be applied (wrong gender pair, too many photos, bad image, expired upload link)."""


class ConflictError(Exception):
    """The proposal already exists."""


def code(profile: MatrimonyProfile) -> str:
    return f"TM{profile.profile_no}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _today() -> date:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def person(profile: MatrimonyProfile) -> dict:
    return {column: getattr(profile, column) for column in PROFILE_COLUMNS}


def _out(profile: MatrimonyProfile, photos: list[PhotoOut], documents: list[DocumentOut]) -> ProfileOut:
    return ProfileOut(**person(profile), code=code(profile), age=rules.age_on(profile.date_of_birth, _today()), photos=photos,
                      documents=documents)


async def _photos_for(session: AsyncSession, profile_ids: list[UUID]) -> dict[UUID, list[PhotoOut]]:
    if not profile_ids:
        return {}
    rows = await session.execute(
        select(MatrimonyPhoto.id, MatrimonyPhoto.profile_id, MatrimonyPhoto.kind, MatrimonyPhoto.position)
        .where(MatrimonyPhoto.profile_id.in_(profile_ids))
        .order_by(MatrimonyPhoto.position, MatrimonyPhoto.created_at)
    )
    grouped: dict[UUID, list[PhotoOut]] = {}
    for photo_id, profile_id, kind, position in rows.all():
        grouped.setdefault(profile_id, []).append(PhotoOut(id=photo_id, kind=kind, position=position))
    return grouped


async def _documents_for(session: AsyncSession, profile_ids: list[UUID]) -> dict[UUID, list[DocumentOut]]:
    if not profile_ids:
        return {}
    rows = await session.execute(
        select(MatrimonyDocument.id, MatrimonyDocument.profile_id, MatrimonyDocument.file_name, MatrimonyDocument.content_type,
               MatrimonyDocument.size_bytes, MatrimonyDocument.created_at)
        .where(MatrimonyDocument.profile_id.in_(profile_ids))
        .order_by(MatrimonyDocument.created_at)
    )
    grouped: dict[UUID, list[DocumentOut]] = {}
    for document_id, profile_id, file_name, content_type, size_bytes, created_at in rows.all():
        grouped.setdefault(profile_id, []).append(DocumentOut(id=document_id, file_name=file_name, content_type=content_type,
                                                              size_bytes=size_bytes, created_at=created_at))
    return grouped


async def _one_out(session: AsyncSession, profile: MatrimonyProfile) -> ProfileOut:
    await session.refresh(profile)
    photos = (await _photos_for(session, [profile.id])).get(profile.id, [])
    return _out(profile, photos, (await _documents_for(session, [profile.id])).get(profile.id, []))


async def _get(session: AsyncSession, profile_id: UUID) -> MatrimonyProfile:
    profile = await session.get(MatrimonyProfile, profile_id)
    if profile is None:
        raise NotFoundError("Profile not found")
    return profile


def _apply(profile: MatrimonyProfile, fields: dict) -> None:
    """Copies form fields onto the profile and fills star details and dosham from the birth details."""
    if fields.get("birth_latitude") is not None and not fields.get("birth_timezone"):
        fields["birth_timezone"] = "Asia/Kolkata"
    entered = {key: fields.pop(key, None) for key in HOROSCOPE_KEYS}
    for field, value in fields.items():
        setattr(profile, field, value)
    computed = rules.computed_horoscope(fields | {"date_of_birth": profile.date_of_birth})
    if computed:
        # The edit form may send back values calculated last time; recalculate those instead of treating them as entered.
        stale = list(STAR_KEYS) if profile.horoscope_source == "computed" else []
        stale += [key for key in rules.DOSHAM_KEYS if getattr(profile, rules.DOSHAM_SOURCE[key]) == "computed"]
        for key in stale:
            if entered[key] is not None and entered[key] == getattr(profile, key):
                entered[key] = None
    for key, value in rules.merge_horoscope(entered, computed).items():
        setattr(profile, key, value)


async def list_profiles(session: AsyncSession) -> list[ProfileOut]:
    """Newest first. The admin page searches, filters and groups them in the browser."""
    profiles = (await session.scalars(
        select(MatrimonyProfile).options(load_only(*[getattr(MatrimonyProfile, column) for column in PROFILE_COLUMNS]))
        .order_by(MatrimonyProfile.created_at.desc()).limit(10_000)
    )).all()
    photos = await _photos_for(session, [profile.id for profile in profiles])
    documents = await _documents_for(session, [profile.id for profile in profiles])
    return [_out(profile, photos.get(profile.id, []), documents.get(profile.id, [])) for profile in profiles]


async def create_profile(session: AsyncSession, admin: User, payload: ProfileCreate) -> ProfileOut:
    fields = payload.model_dump()
    profile = MatrimonyProfile(source="admin", created_by=admin.id, status=fields.pop("status"))
    if profile.status != "pending":
        profile.reviewed_by, profile.reviewed_at = admin.id, _now()
    _apply(profile, fields)
    session.add(profile)
    await session.commit()
    return await _one_out(session, profile)


async def submit_application(session: AsyncSession, payload: Application) -> ApplicationReceipt:
    if payload.website:
        raise InvalidError("Could not submit the form.")
    fields = payload.model_dump(exclude={"consent", "website"})
    token = secrets.token_urlsafe(24)
    profile = MatrimonyProfile(source="web_form", status="pending", consent_at=_now(),
                               upload_token_hash=_hash(token), upload_token_expires_at=_now() + UPLOAD_WINDOW)
    _apply(profile, fields)
    session.add(profile)
    await session.commit()
    await session.refresh(profile)
    return ApplicationReceipt(id=profile.id, code=code(profile), upload_token=token)


async def update_profile(session: AsyncSession, profile_id: UUID, payload: ProfileUpdate) -> ProfileOut:
    profile = await _get(session, profile_id)
    _apply(profile, payload.model_dump())
    profile.updated_at = _now()
    await session.commit()
    return await _one_out(session, profile)


async def set_status(session: AsyncSession, admin: User, profile_id: UUID, payload: StatusChange) -> ProfileOut:
    profile = await _get(session, profile_id)
    if profile.status == "pending" and payload.status != "pending":
        profile.reviewed_by, profile.reviewed_at = admin.id, _now()
        profile.upload_token_hash = profile.upload_token_expires_at = None
    if payload.note:
        stamp = _today().strftime("%d %b %Y")
        profile.admin_notes = f"{profile.admin_notes}\n" if profile.admin_notes else ""
        profile.admin_notes += f"[{stamp}] {payload.note}"
    profile.status = payload.status
    profile.updated_at = _now()
    await session.commit()
    return await _one_out(session, profile)


async def delete_profile(session: AsyncSession, profile_id: UUID) -> None:
    await session.delete(await _get(session, profile_id))
    await session.commit()


# ---------- photos ----------


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _image(data: str, limit: int) -> tuple[bytes, str]:
    try:
        raw = base64.b64decode(data.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidError("The photo could not be read. Please choose it again.") from exc
    if len(raw) > limit:
        raise InvalidError("The photo is too large. Please choose a smaller photo.")
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return raw, "image/webp"
    for signature, content_type in SIGNATURES:
        if raw.startswith(signature):
            return raw, content_type
    raise InvalidError("Only JPG, PNG or WebP photos are allowed.")


async def _save_photo(session: AsyncSession, profile: MatrimonyProfile, payload: PhotoUpload, limits: dict[str, int]) -> PhotoOut:
    data, content_type = _image(payload.data, MAX_PHOTO_BYTES)
    thumb = _image(payload.thumb, MAX_THUMB_BYTES)[0] if payload.thumb else None
    existing = await session.scalar(select(func.count()).select_from(MatrimonyPhoto).where(
        MatrimonyPhoto.profile_id == profile.id, MatrimonyPhoto.kind == payload.kind))
    if existing >= limits[payload.kind]:
        raise InvalidError(f"At most {limits[payload.kind]} {'photos' if payload.kind == 'photo' else 'horoscope pages'} per profile.")
    position = await session.scalar(select(func.coalesce(func.max(MatrimonyPhoto.position), -1) + 1)
                                    .where(MatrimonyPhoto.profile_id == profile.id))
    photo = MatrimonyPhoto(profile_id=profile.id, kind=payload.kind, content_type=content_type, data=data, thumb=thumb, position=position)
    session.add(photo)
    profile.updated_at = _now()
    await session.commit()
    return PhotoOut(id=photo.id, kind=photo.kind, position=photo.position)


async def add_photo(session: AsyncSession, profile_id: UUID, payload: PhotoUpload) -> PhotoOut:
    return await _save_photo(session, await _get(session, profile_id), payload, PHOTO_LIMITS)


async def add_public_photo(session: AsyncSession, profile_id: UUID, payload: PublicPhotoUpload) -> PhotoOut:
    profile = await session.get(MatrimonyProfile, profile_id)
    valid = (profile is not None and profile.status == "pending" and profile.upload_token_hash
             and profile.upload_token_expires_at and profile.upload_token_expires_at > _now()
             and hmac.compare_digest(profile.upload_token_hash, _hash(payload.upload_token)))
    if not valid:
        raise InvalidError("This upload link has expired. Please send the photos to the bureau on WhatsApp.")
    return await _save_photo(session, profile, payload, PUBLIC_PHOTO_LIMITS)


async def photo_bytes(session: AsyncSession, photo_id: UUID, thumb: bool) -> tuple[bytes, str]:
    photo = await session.get(MatrimonyPhoto, photo_id)
    if photo is None:
        raise NotFoundError("Photo not found")
    if thumb and photo.thumb:
        return photo.thumb, "image/jpeg"
    return photo.data, photo.content_type


async def make_main_photo(session: AsyncSession, photo_id: UUID) -> None:
    photo = await session.get(MatrimonyPhoto, photo_id)
    if photo is None:
        raise NotFoundError("Photo not found")
    photos = (await session.scalars(select(MatrimonyPhoto).options(load_only(MatrimonyPhoto.id, MatrimonyPhoto.position))
                                    .where(MatrimonyPhoto.profile_id == photo.profile_id)
                                    .order_by(MatrimonyPhoto.position, MatrimonyPhoto.created_at))).all()
    for index, item in enumerate(sorted(photos, key=lambda item: item.id != photo.id)):
        item.position = index
    await session.commit()


async def delete_photo(session: AsyncSession, photo_id: UUID) -> None:
    photo = await session.get(MatrimonyPhoto, photo_id)
    if photo is None:
        raise NotFoundError("Photo not found")
    await session.delete(photo)
    await session.commit()


# ---------- medical reports ----------


def document_type(raw: bytes) -> str:
    for signature, content_type in DOCUMENT_SIGNATURES:
        if raw.startswith(signature):
            return content_type
    raise InvalidError("Only PDF, JPG or PNG reports are allowed.")


def document_name(file_name: str | None, content_type: str) -> str:
    """A safe download name ending in the extension that matches the file's real type."""
    base = UNSAFE_FILENAME_CHARS.sub("", (file_name or "").rsplit("/", 1)[-1]).strip()
    stem = base.rsplit(".", 1)[0].strip() if "." in base else base
    return f"{(stem or 'medical-report')[:80]}.{DOCUMENT_EXTENSIONS[content_type]}"


async def add_document(session: AsyncSession, admin: User, profile_id: UUID, raw: bytes, file_name: str | None) -> DocumentOut:
    profile = await _get(session, profile_id)
    if not raw:
        raise InvalidError("The report file is empty.")
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise InvalidError("The report is larger than 1 MB. Upload a smaller PDF or photos of the pages.")
    content_type = document_type(raw)
    existing = await session.scalar(select(func.count()).select_from(MatrimonyDocument)
                                    .where(MatrimonyDocument.profile_id == profile.id))
    if existing >= DOCUMENT_LIMIT:
        raise InvalidError(f"At most {DOCUMENT_LIMIT} medical reports per profile.")
    document = MatrimonyDocument(profile_id=profile.id, file_name=document_name(file_name, content_type),
                                 content_type=content_type, data=raw, size_bytes=len(raw), created_by=admin.id, created_at=_now())
    session.add(document)
    profile.updated_at = _now()
    await session.commit()
    return DocumentOut(id=document.id, file_name=document.file_name, content_type=document.content_type,
                       size_bytes=document.size_bytes, created_at=document.created_at)


async def document_bytes(session: AsyncSession, document_id: UUID) -> tuple[bytes, str, str]:
    document = await session.get(MatrimonyDocument, document_id)
    if document is None:
        raise NotFoundError("Report not found")
    return document.data, document.content_type, document.file_name


async def delete_document(session: AsyncSession, document_id: UUID) -> None:
    document = await session.get(MatrimonyDocument, document_id)
    if document is None:
        raise NotFoundError("Report not found")
    await session.delete(document)
    await session.commit()


# ---------- matching ----------


def _pair(first: MatrimonyProfile, second: MatrimonyProfile) -> tuple[MatrimonyProfile, MatrimonyProfile]:
    if {first.gender, second.gender} != {"bride", "groom"}:
        raise InvalidError("Choose one manapen (bride) and one mappillai (groom).")
    return (first, second) if first.gender == "bride" else (second, first)


def _summary(other_id: UUID, result: dict) -> dict:
    porutham = result["parts"]["porutham"]
    return {"id": str(other_id), "score": result["score"], "verdict": result["verdict"], "age_gap": result["age_gap"],
            "porutham": f"{porutham['matched']}/{porutham['total']}" if porutham else None,
            "rajju_ok": porutham["rajju_ok"] if porutham else None, "warnings": result["warnings"]}


async def recommendations(session: AsyncSession, profile_id: UUID, limit: int) -> list[dict]:
    """Best active matches of the opposite gender, highest score first."""
    profile = await _get(session, profile_id)
    others = (await session.scalars(
        select(MatrimonyProfile).options(load_only(*[getattr(MatrimonyProfile, column) for column in PROFILE_COLUMNS]))
        .where(MatrimonyProfile.gender != profile.gender, MatrimonyProfile.status == "active")
    )).all()
    me, today = person(profile), _today()
    results = []
    for other in others:
        bride, groom = (me, person(other)) if profile.gender == "bride" else (person(other), me)
        results.append(_summary(other.id, rules.match(bride, groom, today)))
    results.sort(key=lambda item: (-item["score"], item["id"]))
    return results[:limit]


def _match_report(bride: dict, groom: dict, language: str) -> dict:
    result = rules.match(bride, groom, _today())
    return {"match": result,
            "porutham": rules.porutham_explained(bride, groom, language) if result["parts"]["porutham"] else None,
            "jathagam": rules.jathagam_summary(bride, groom)}


async def match_detail(session: AsyncSession, first_id: UUID, second_id: UUID, language: str) -> dict:
    bride, groom = _pair(await _get(session, first_id), await _get(session, second_id))
    proposal = await session.scalar(select(MatrimonyProposal).where(
        MatrimonyProposal.bride_id == bride.id, MatrimonyProposal.groom_id == groom.id))
    return {"bride_id": str(bride.id), "groom_id": str(groom.id), **_match_report(person(bride), person(groom), language),
            "proposal": _proposal_out(proposal).model_dump(mode="json") if proposal else None}


def _quick_person(data: PersonInput) -> dict:
    fields = data.model_dump()
    computed = rules.computed_horoscope(fields)
    merged = rules.merge_horoscope({key: fields.get(key) for key in HOROSCOPE_KEYS}, computed)
    if merged["nakshatra"] is None or merged["rasi"] is None:
        raise InvalidError("Could not work out the natchathiram from these birth details. Choose it directly.")
    return fields | merged


def quick_match(payload: QuickMatch) -> dict:
    bride, groom = _quick_person(payload.bride), _quick_person(payload.groom)
    keys = HOROSCOPE_KEYS + tuple(rules.DOSHAM_SOURCE.values())
    stars = {role: {key: details[key] for key in keys} for role, details in (("bride", bride), ("groom", groom))}
    return {**_match_report(bride, groom, payload.language), "stars": stars}


# ---------- proposals ----------


def _proposal_out(proposal: MatrimonyProposal) -> ProposalOut:
    return ProposalOut(id=proposal.id, bride_id=proposal.bride_id, groom_id=proposal.groom_id, stage=proposal.stage,
                       score=proposal.score, note=proposal.note, created_at=proposal.created_at, updated_at=proposal.updated_at)


async def list_proposals(session: AsyncSession) -> list[ProposalOut]:
    proposals = (await session.scalars(select(MatrimonyProposal).order_by(MatrimonyProposal.updated_at.desc()).limit(5000))).all()
    return [_proposal_out(proposal) for proposal in proposals]


async def create_proposal(session: AsyncSession, admin: User, payload: ProposalCreate) -> ProposalOut:
    bride, groom = _pair(await _get(session, payload.bride_id), await _get(session, payload.groom_id))
    if await session.scalar(select(MatrimonyProposal.id).where(MatrimonyProposal.bride_id == bride.id, MatrimonyProposal.groom_id == groom.id)):
        raise ConflictError(f"{code(bride)} and {code(groom)} are already in the proposals list.")
    score = rules.match(person(bride), person(groom), _today())["score"]
    proposal = MatrimonyProposal(bride_id=bride.id, groom_id=groom.id, score=score, note=payload.note, created_by=admin.id)
    session.add(proposal)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("This pair is already in the proposals list.") from exc
    await session.refresh(proposal)
    return _proposal_out(proposal)


async def update_proposal(session: AsyncSession, proposal_id: UUID, payload: ProposalUpdate) -> ProposalOut:
    proposal = await session.get(MatrimonyProposal, proposal_id)
    if proposal is None:
        raise NotFoundError("Proposal not found")
    changes = payload.model_dump(exclude_unset=True)
    if "note" in changes:
        proposal.note = changes["note"]
    if changes.get("stage"):
        proposal.stage = changes["stage"]
        status = STAGE_STATUS.get(proposal.stage)
        if status:
            for profile_id in (proposal.bride_id, proposal.groom_id):
                profile = await _get(session, profile_id)
                profile.status, profile.updated_at = status, _now()
    proposal.updated_at = _now()
    await session.commit()
    await session.refresh(proposal)
    return _proposal_out(proposal)


async def delete_proposal(session: AsyncSession, proposal_id: UUID) -> None:
    proposal = await session.get(MatrimonyProposal, proposal_id)
    if proposal is None:
        raise NotFoundError("Proposal not found")
    await session.delete(proposal)
    await session.commit()
