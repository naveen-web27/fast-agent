"""Customer shortlist links: expiring, revocable links a broker sends to a family, and the shortlist ZIP download.

The master link (one per shortlist) carries a random token; only its SHA-256 is stored. Each profile inside the shortlist has a
key derived from that stored hash, so the broker can rebuild the per-profile WhatsApp links and the key stops working as soon as
the master link is revoked or expires (every profile route checks the parent share).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import re
import secrets
import zipfile
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.matrimony import rules, service
from app.features.matrimony.schemas import (PublicShare, SharedPhoto, SharedProfile, ShareCreate, ShareCreated, ShareItemOut,
                                            ShareOut)
from app.models.matrimony import MatrimonyPhoto, MatrimonyProfile, MatrimonyShare, MatrimonyShareItem
from app.models.user import User

TOKEN_BYTES = 32
CONTENT_EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
UNSAFE_FILENAME_CHARS = re.compile(r"[\\/:*?\"<>|\x00-\x1f]+")
RESTRICTIONS = (
    "Phone numbers, WhatsApp and email are hidden.",
    "Birth place, birth time and full address are hidden; only district and state are shown.",
    "Photos and jathagam (horoscope) pages are shown.",
    "The bureau can stop this link at any time, and the profile links stop working with it.",
)


class LinkClosedError(Exception):
    """The link exists but has expired, been revoked, or reached its view limit."""


def profile_key(token_hash: str, profile_id: UUID) -> str:
    digest = hmac.new(token_hash.encode(), str(profile_id).encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def key_matches(token_hash: str, profile_id: UUID, key: str) -> bool:
    return hmac.compare_digest(profile_key(token_hash, profile_id), key)


def share_status(share: MatrimonyShare, now: datetime) -> str:
    if share.revoked_at is not None:
        return "revoked"
    if share.expires_at <= now:
        return "expired"
    if share.view_limit is not None and share.view_count >= share.view_limit:
        return "view_limit"
    return "active"


def archive_folder(profile: MatrimonyProfile) -> str:
    name = UNSAFE_FILENAME_CHARS.sub("", profile.full_name).strip()[:40]
    return f"{service.code(profile)} {name}".strip()


def archive_file(kind: str, number: int, content_type: str) -> str:
    label = "photo" if kind == "photo" else "jathagam"
    return f"{label}-{number}.{CONTENT_EXTENSIONS.get(content_type, 'bin')}"


async def _share(session: AsyncSession, share_id: UUID) -> MatrimonyShare:
    share = await session.get(MatrimonyShare, share_id)
    if share is None:
        raise service.NotFoundError("Link not found")
    return share


async def _by_token(session: AsyncSession, token: str) -> MatrimonyShare:
    share = await session.scalar(select(MatrimonyShare).where(MatrimonyShare.token_hash == service._hash(token)))
    if share is None:
        raise service.NotFoundError("Link not found")
    return share


def _ensure_open(share: MatrimonyShare, now: datetime) -> None:
    if share.revoked_at is not None:
        raise LinkClosedError("This link has been stopped by the bureau. Please ask for a new one.")
    if share.expires_at <= now:
        raise LinkClosedError("This link has expired. Please ask the bureau for a new one.")


async def _share_out(session: AsyncSession, share_id: UUID) -> ShareOut:
    share = await _share(session, share_id)
    rows = (await session.execute(
        select(MatrimonyShareItem, MatrimonyProfile)
        .join(MatrimonyProfile, MatrimonyProfile.id == MatrimonyShareItem.profile_id)
        .where(MatrimonyShareItem.share_id == share.id)
        .order_by(MatrimonyProfile.profile_no)
    )).all()
    items = [ShareItemOut(profile_id=profile.id, code=service.code(profile), full_name=profile.full_name,
                          revoked=item.revoked_at is not None, key=profile_key(share.token_hash, profile.id))
             for item, profile in rows]
    return ShareOut(id=share.id, status=share_status(share, service._now()), created_at=share.created_at,
                    expires_at=share.expires_at, view_limit=share.view_limit, view_count=share.view_count,
                    last_viewed_at=share.last_viewed_at, items=items)


async def create_share(session: AsyncSession, admin: User, profile_id: UUID, payload: ShareCreate) -> ShareCreated:
    anchor = await session.get(MatrimonyProfile, profile_id)
    if anchor is None:
        raise service.NotFoundError("Profile not found")
    ids = list(dict.fromkeys(payload.profile_ids))
    profiles = (await session.scalars(select(MatrimonyProfile).where(MatrimonyProfile.id.in_(ids)))).all()
    if len(profiles) != len(ids):
        raise service.NotFoundError("One of the profiles was not found")
    for profile in profiles:
        if profile.gender == anchor.gender:
            raise service.InvalidError("A shortlist must contain profiles of the opposite gender to the registered profile.")
        if profile.status != "active":
            raise service.InvalidError(f"{service.code(profile)} is not verified and active, so it can't be shared.")
    token = secrets.token_urlsafe(TOKEN_BYTES)
    now = service._now()
    share = MatrimonyShare(anchor_profile_id=profile_id, token_hash=service._hash(token), expires_at=now + timedelta(days=payload.days),
                           view_limit=payload.view_limit, created_by=admin.id, created_at=now)
    session.add(share)
    await session.flush()
    session.add_all(MatrimonyShareItem(share_id=share.id, profile_id=profile.id) for profile in profiles)
    await session.commit()
    out = await _share_out(session, share.id)
    return ShareCreated(**out.model_dump(), token=token, link=f"/pages/thirumana-shortlist.html?t={token}")


async def list_shares(session: AsyncSession, profile_id: UUID) -> list[ShareOut]:
    ids = (await session.scalars(select(MatrimonyShare.id).where(MatrimonyShare.anchor_profile_id == profile_id)
                                 .order_by(MatrimonyShare.created_at.desc()))).all()
    return [await _share_out(session, share_id) for share_id in ids]


async def revoke_share(session: AsyncSession, share_id: UUID) -> None:
    share = await _share(session, share_id)
    if share.revoked_at is None:
        share.revoked_at = service._now()
        await session.commit()


async def revoke_item(session: AsyncSession, share_id: UUID, profile_id: UUID) -> None:
    item = await session.get(MatrimonyShareItem, (share_id, profile_id))
    if item is None:
        raise service.NotFoundError("Profile is not in this shortlist")
    if item.revoked_at is None:
        item.revoked_at = service._now()
        await session.commit()


def _visible_profiles(share_id: UUID):
    return (select(MatrimonyProfile)
            .join(MatrimonyShareItem, MatrimonyShareItem.profile_id == MatrimonyProfile.id)
            .where(MatrimonyShareItem.share_id == share_id, MatrimonyShareItem.revoked_at.is_(None),
                   MatrimonyProfile.status == "active")
            .order_by(MatrimonyProfile.profile_no))


def _shared(profile: MatrimonyProfile, photos: list, key: str) -> SharedProfile:
    """Build the customer view from an explicit whitelist of fields."""
    return SharedProfile(
        profile_id=profile.id, code=service.code(profile), full_name=profile.full_name,
        age=rules.age_on(profile.date_of_birth, service._today()), gender=profile.gender, height_cm=profile.height_cm,
        marital_status=profile.marital_status, religion=profile.religion, caste=profile.caste, sub_caste=profile.sub_caste,
        mother_tongue=profile.mother_tongue, education=profile.education, occupation=profile.occupation,
        employment_type=profile.employment_type, father_name=profile.father_name, father_occupation=profile.father_occupation,
        mother_name=profile.mother_name, mother_occupation=profile.mother_occupation, family_type=profile.family_type,
        district=profile.district, state=profile.state, country=profile.country, rasi=profile.rasi, nakshatra=profile.nakshatra,
        pada=profile.pada, lagnam=profile.lagnam, chevvai_dosham=profile.chevvai_dosham,
        rahu_ketu_dosham=profile.rahu_ketu_dosham, photos=[SharedPhoto(id=photo.id, kind=photo.kind) for photo in photos],
        share_key=key,
    )


async def master_view(session: AsyncSession, token: str) -> PublicShare:
    """Opening the master link counts as one view."""
    share = await _by_token(session, token)
    now = service._now()
    _ensure_open(share, now)
    if share.view_limit is not None and share.view_count >= share.view_limit:
        raise LinkClosedError("This link has reached its view limit. Please ask the bureau for a new one.")
    profiles = (await session.scalars(_visible_profiles(share.id))).all()
    photos = await service._photos_for(session, [profile.id for profile in profiles])
    out = PublicShare(share_id=share.id, expires_at=share.expires_at,
                      profiles=[_shared(profile, photos.get(profile.id, []), profile_key(share.token_hash, profile.id))
                                for profile in profiles])
    share.view_count += 1
    share.last_viewed_at = now
    await session.commit()
    return out


async def _keyed_access(session: AsyncSession, share_id: UUID, profile_id: UUID, key: str) -> tuple[MatrimonyShare, MatrimonyProfile]:
    share = await _share(session, share_id)
    profile = await session.get(MatrimonyProfile, profile_id)
    item = await session.get(MatrimonyShareItem, (share_id, profile_id))
    if profile is None or item is None or not key_matches(share.token_hash, profile_id, key):
        raise service.NotFoundError("Link not found")
    _ensure_open(share, service._now())
    if item.revoked_at is not None or profile.status != "active":
        raise LinkClosedError("This profile is no longer available in this shortlist.")
    return share, profile


async def profile_view(session: AsyncSession, share_id: UUID, profile_id: UUID, key: str) -> SharedProfile:
    share, profile = await _keyed_access(session, share_id, profile_id, key)
    photos = await service._photos_for(session, [profile.id])
    return _shared(profile, photos.get(profile.id, []), key)


async def photo_by_token(session: AsyncSession, token: str, photo_id: UUID, thumb: bool) -> tuple[bytes, str]:
    share = await _by_token(session, token)
    _ensure_open(share, service._now())
    allowed = await session.scalar(
        select(MatrimonyPhoto.id)
        .join(MatrimonyShareItem, MatrimonyShareItem.profile_id == MatrimonyPhoto.profile_id)
        .join(MatrimonyProfile, MatrimonyProfile.id == MatrimonyPhoto.profile_id)
        .where(MatrimonyPhoto.id == photo_id, MatrimonyShareItem.share_id == share.id,
               MatrimonyShareItem.revoked_at.is_(None), MatrimonyProfile.status == "active")
    )
    if allowed is None:
        raise service.NotFoundError("Photo not found")
    return await service.photo_bytes(session, photo_id, thumb)


async def photo_by_key(session: AsyncSession, share_id: UUID, profile_id: UUID, key: str, photo_id: UUID,
                       thumb: bool) -> tuple[bytes, str]:
    await _keyed_access(session, share_id, profile_id, key)
    photo = await session.get(MatrimonyPhoto, photo_id)
    if photo is None or photo.profile_id != profile_id:
        raise service.NotFoundError("Photo not found")
    return await service.photo_bytes(session, photo_id, thumb)


async def shortlist_zip(session: AsyncSession, profile_ids: list[UUID]) -> tuple[bytes, str]:
    """One folder per profile holding its photos and jathagam pages."""
    ids = list(dict.fromkeys(profile_ids))
    profiles = {profile.id: profile for profile in (await session.scalars(
        select(MatrimonyProfile).where(MatrimonyProfile.id.in_(ids)))).all()}
    if len(profiles) != len(ids):
        raise service.NotFoundError("One of the profiles was not found")
    photos = (await session.scalars(
        select(MatrimonyPhoto).where(MatrimonyPhoto.profile_id.in_(ids))
        .order_by(MatrimonyPhoto.profile_id, MatrimonyPhoto.kind, MatrimonyPhoto.position, MatrimonyPhoto.created_at))).all()
    counters: dict[tuple[UUID, str], int] = {}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for photo in photos:
            slot = (photo.profile_id, photo.kind)
            counters[slot] = counters.get(slot, 0) + 1
            folder = archive_folder(profiles[photo.profile_id])
            archive.writestr(f"{folder}/{archive_file(photo.kind, counters[slot], photo.content_type)}", photo.data)
    return buffer.getvalue(), f"thirumana-shortlist-{service._today():%Y%m%d}.zip"
