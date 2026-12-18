"""Sends the daily "new offers near you" app notification once per India date, at PUSH_DIGEST_HOUR_IST."""
import asyncio
import logging
from datetime import datetime, timezone

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.features.notifications import fcm, rules, service

logger = logging.getLogger(__name__)
CHECK_SECONDS = 300


async def run_daily_digest() -> None:
    settings = get_settings()
    if SessionLocal is None or fcm.config_problem(settings):
        if SessionLocal is not None:
            logger.info("daily offer notifications are off: %s", fcm.config_problem(settings))
        return
    while True:
        try:
            now = datetime.now(timezone.utc)
            today = rules.india_date(now)
            if rules.digest_due(now, settings.push_digest_hour_ist):
                async with SessionLocal() as session:
                    if not await service.digest_sent(session, today):
                        sender = fcm.get_sender(settings)
                        await sender.check()
                        if await service.claim_digest(session, today):
                            districts, offers = await service.send_digest(session, sender, settings, now)
                            logger.info("daily offer notification: %s new offers in %s districts", offers, districts)
        except Exception:  # noqa: BLE001 - must never stop the app; the next check retries (until the day is claimed).
            logger.exception("daily offer notification failed")
        await asyncio.sleep(CHECK_SECONDS)
