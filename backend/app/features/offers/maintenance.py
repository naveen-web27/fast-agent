"""Hourly Namma Ooru Offers housekeeping: delete ended posters/videos (after the keep window), old banners and abandoned
checkouts."""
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
                removed = await purge(session)
            if any(removed.values()):
                logger.info("offer cleanup removed %s", ", ".join(f"{count} {name}" for name, count in removed.items() if count))
        except Exception:  # noqa: BLE001 - housekeeping must never stop the app; the next run retries.
            logger.exception("offer cleanup failed")
        await asyncio.sleep(INTERVAL_SECONDS)
