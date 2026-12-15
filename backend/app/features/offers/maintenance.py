"""Hourly Namma Ooru Offers housekeeping: delete ended posters (after the keep window) and abandoned checkouts."""
import asyncio
import logging

from app.db.session import SessionLocal
from app.features.offers.service import purge

logger = logging.getLogger(__name__)
INTERVAL_SECONDS = 3600


async def run_offer_cleanup() -> None:
    if SessionLocal is None:
        return
    while True:
        try:
            async with SessionLocal() as session:
                offers, packs = await purge(session)
            if offers or packs:
                logger.info("offer cleanup removed %s ended posters and %s unpaid checkouts", offers, packs)
        except Exception:  # noqa: BLE001 - housekeeping must never stop the app; the next run retries.
            logger.exception("offer cleanup failed")
        await asyncio.sleep(INTERVAL_SECONDS)
