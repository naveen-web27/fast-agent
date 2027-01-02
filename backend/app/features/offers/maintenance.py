"""Hourly Namma Ooru Offers housekeeping: delete ended posters/videos (after the keep window), old banners and abandoned
checkouts."""
import asyncio
import logging

from app.db.session import SessionLocal
from app.features.auth import login_service
from app.features.offers import analytics, analytics_service, bot_service
from app.features.offers.service import classify_unsorted_offers, purge

logger = logging.getLogger(__name__)
INTERVAL_SECONDS = 3600


async def run_offer_cleanup() -> None:
    if SessionLocal is None:
        return
    while True:
        try:
            async with SessionLocal() as session:
                removed = await purge(session)
            async with SessionLocal() as session:
                removed["old sign-in codes and sessions"] = await login_service.purge(session)
            async with SessionLocal() as session:
                removed["old chatbot messages and idle contacts"] = await bot_service.purge(session)
            async with SessionLocal() as session:
                classified = await classify_unsorted_offers(session)
            if classified:
                logger.info("offer deal types detected for %s offers", classified)
            if any(removed.values()):
                logger.info("offer cleanup removed %s", ", ".join(f"{count} {name}" for name, count in removed.items() if count))
        except Exception:  # noqa: BLE001 - housekeeping must never stop the app; the next run retries.
            logger.exception("offer cleanup failed")
        await asyncio.sleep(INTERVAL_SECONDS)


async def run_stats_flush() -> None:
    """Writes buffered analytics (views, opens, calls, searches) every FLUSH_SECONDS."""
    if SessionLocal is None:
        return
    while True:
        await asyncio.sleep(analytics.FLUSH_SECONDS)
        try:
            await analytics_service.flush(SessionLocal)
        except Exception:  # noqa: BLE001 - counts stay in the buffer and the next run retries.
            logger.exception("offer stats flush failed")
        if analytics.BUFFER.dropped:
            logger.warning("offer stats buffer full: dropped %s events", analytics.BUFFER.dropped)
            analytics.BUFFER.dropped = 0


async def flush_stats_now() -> None:
    """On shutdown (a normal deploy): write what is buffered so no counts are lost."""
    if SessionLocal is None:
        return
    try:
        await analytics_service.flush(SessionLocal)
    except Exception:  # noqa: BLE001
        logger.exception("offer stats final flush failed")
