"""Optional automatic poster check with the OpenAI moderation API (free, accepts images).

Off unless OFFER_MODERATION_API_KEY is set. Network or provider errors never block a paid shop: the poster is published
with auto_check='error' so admins can look at it, and user reports still hide bad posters.
"""
import base64
import logging

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

BLOCKING_CATEGORIES = (
    "sexual", "sexual/minors", "violence/graphic", "hate", "hate/threatening", "harassment/threatening",
    "self-harm/instructions", "illicit/violent",
)


class PosterRejected(Exception):
    """The automatic check flagged the poster or its text."""


async def check_poster(settings: Settings, image: bytes, content_type: str, text: str) -> str:
    """'clean', 'skipped' (not configured) or 'error'; raises PosterRejected when flagged."""
    if not settings.offer_moderation_api_key:
        return "skipped"
    data_url = f"data:{content_type};base64,{base64.b64encode(image).decode()}"
    payload = {
        "model": settings.offer_moderation_model,
        "input": [{"type": "text", "text": text[:2000] or "offer"}, {"type": "image_url", "image_url": {"url": data_url}}],
    }
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(settings.offer_moderation_url, json=payload,
                                         headers={"Authorization": f"Bearer {settings.offer_moderation_api_key}"})
        response.raise_for_status()
        result = response.json()["results"][0]
        categories = result.get("categories") or {}
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("offer poster moderation unavailable: %s", type(exc).__name__)
        return "error"
    if any(categories.get(name) for name in BLOCKING_CATEGORIES):
        raise PosterRejected("This poster looks unsuitable (adult, violent or hateful content) and cannot be published.")
    return "clean"
