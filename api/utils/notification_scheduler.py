"""
Scheduled proactive notifications — low-balance / subscription-expiry emails.

Closes the gap left by send_low_balance_alert / send_expiry_warning
(utils/email_service.py): both existed with correct content for a while but
were never triggered anywhere, because the trigger isn't a request — it's
"a client hasn't visited the site in days and their balance/subscription
quietly ran out." Nothing in the request/response cycle can catch that; it
needs a periodic background check.

Runs in-process via APScheduler, started from api/gateway.py's lifespan.
Dockerfile.prod runs 4 gunicorn workers, each importing (and therefore
starting) this scheduler independently — a Redis lock (SET NX) ensures only
one worker's timer actually executes a given run; the other three no-op.
If Redis is unavailable, all workers proceed anyway (best-effort duplicate
emails is a much smaller problem than silently sending none).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from core.redis_cache import get_cache

logger = logging.getLogger(__name__)

_CHECK_INTERVAL_HOURS = 6
_LOW_BALANCE_THRESHOLD = 100          # matches credit_manager.py's floor
_LOW_BALANCE_COOLDOWN_DAYS = 7        # don't re-alert the same low balance more than weekly
_EXPIRY_WARNING_WINDOW_DAYS = 7       # alert once a subscription is within this many days of expiring

_scheduler: AsyncIOScheduler | None = None


def _try_acquire_lock(name: str, ttl_seconds: int) -> bool:
    """Best-effort distributed lock. Returns True if this worker should run."""
    try:
        cache = get_cache()
        if cache.client is None:
            return True  # Redis unavailable — proceed rather than skip silently
        return bool(cache.client.set(f"scheduler_lock:{name}", "1", nx=True, ex=ttl_seconds))
    except Exception as e:
        logger.warning(f"notification_scheduler: lock acquisition failed ({e!r}), proceeding anyway")
        return True


async def check_low_balances() -> None:
    if not _try_acquire_lock("low_balance", ttl_seconds=_CHECK_INTERVAL_HOURS * 3600 - 60):
        return

    from utils.email_service import email_service

    try:
        async with AsyncSessionLocal() as session:
            rows = (await session.execute(text("""
                SELECT user_id, balance
                FROM credit_accounts
                WHERE balance < :threshold
                  AND (low_balance_alerted_at IS NULL
                       OR low_balance_alerted_at < NOW() - make_interval(days => :cooldown_days))
            """), {
                "threshold": _LOW_BALANCE_THRESHOLD,
                "cooldown_days": _LOW_BALANCE_COOLDOWN_DAYS,
            })).fetchall()

            for user_id, balance in rows:
                try:
                    await email_service.send_low_balance_alert(
                        to_email=user_id, balance=balance, threshold=_LOW_BALANCE_THRESHOLD,
                    )
                    await session.execute(
                        text("UPDATE credit_accounts SET low_balance_alerted_at = NOW() WHERE user_id = :uid"),
                        {"uid": user_id},
                    )
                except Exception as e:
                    logger.error(f"notification_scheduler: low-balance email failed for {user_id}: {e!r}")
            await session.commit()
            if rows:
                logger.info(f"notification_scheduler: sent {len(rows)} low-balance alert(s)")
    except Exception as e:
        logger.error(f"notification_scheduler: check_low_balances failed: {e!r}", exc_info=True)


async def check_expiring_subscriptions() -> None:
    if not _try_acquire_lock("expiry_warning", ttl_seconds=_CHECK_INTERVAL_HOURS * 3600 - 60):
        return

    from utils.email_service import email_service

    try:
        async with AsyncSessionLocal() as session:
            rows = (await session.execute(text("""
                SELECT user_id, current_period_end
                FROM subscriptions
                WHERE status = 'active'
                  AND current_period_end IS NOT NULL
                  AND current_period_end BETWEEN NOW() AND NOW() + INTERVAL '1 day' * :window_days
                  AND (expiry_alerted_for IS NULL OR expiry_alerted_for != current_period_end)
            """), {"window_days": _EXPIRY_WARNING_WINDOW_DAYS})).fetchall()

            for user_id, period_end in rows:
                try:
                    await email_service.send_expiry_warning(
                        to_email=user_id,
                        expires_at=period_end.isoformat(),
                        days_remaining=max(0, (period_end - datetime.now(timezone.utc)).days),
                    )
                    await session.execute(
                        text("UPDATE subscriptions SET expiry_alerted_for = :end WHERE user_id = :uid AND current_period_end = :end"),
                        {"uid": user_id, "end": period_end},
                    )
                except Exception as e:
                    logger.error(f"notification_scheduler: expiry email failed for {user_id}: {e!r}")
            await session.commit()
            if rows:
                logger.info(f"notification_scheduler: sent {len(rows)} expiry warning(s)")
    except Exception as e:
        logger.error(f"notification_scheduler: check_expiring_subscriptions failed: {e!r}", exc_info=True)


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(check_low_balances, "interval", hours=_CHECK_INTERVAL_HOURS,
                        id="check_low_balances", next_run_time=datetime.now())
    _scheduler.add_job(check_expiring_subscriptions, "interval", hours=_CHECK_INTERVAL_HOURS,
                        id="check_expiring_subscriptions", next_run_time=datetime.now())
    _scheduler.start()
    logger.info(f"notification_scheduler: started (every {_CHECK_INTERVAL_HOURS}h)")


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
