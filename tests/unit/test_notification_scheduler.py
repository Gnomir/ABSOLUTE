"""
Tests for api/utils/notification_scheduler.py — the scheduled low-balance /
subscription-expiry email checks.

Regression coverage for the underlying bug this closes: send_low_balance_alert
and send_expiry_warning (utils/email_service.py) existed with correct content
but were never triggered by anything — nothing in the request/response cycle
can catch "a client's balance quietly ran out while they weren't looking."
These tests exercise the real DB queries (Postgres), not mocked SQL, matching
this project's convention of catching bugs mocks would hide.
"""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest

from api.middleware.jwt_auth import _pg_connect


def _pg_available() -> bool:
    conn = _pg_connect()
    if conn is None:
        return False
    conn.close()
    return True


# loop_scope="module": api/db/database.py's async engine is a module-level
# singleton whose connection pool caches open connections across calls. The
# project's default is function-scoped event loops per test — a connection
# opened on one test's loop, reused by SQLAlchemy's pool on the next test's
# (different) loop, fails unpredictably (confirmed live: sometimes a clean
# "attached to a different loop" error, sometimes a raw proactor
# AttributeError, sometimes a multi-minute hang). Sharing one loop across
# this file's tests keeps every connection consistent with the loop that
# opened it.
pytestmark = [
    pytest.mark.skipif(not _pg_available(), reason="requires real Postgres (DB_PASSWORD)"),
    pytest.mark.asyncio(loop_scope="module"),
]


@pytest.fixture
def credit_account():
    """Insert a throwaway credit_accounts row, yield its user_id, clean up after."""
    user_id = f"sched_test_{uuid.uuid4().hex[:10]}@example.com"
    conn = _pg_connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO credit_accounts (user_id, balance) VALUES (%s, %s)",
            (user_id, 50),
        )
        conn.commit()
    finally:
        conn.close()

    yield user_id

    conn = _pg_connect()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM credit_accounts WHERE user_id = %s", (user_id,))
        conn.commit()
    finally:
        conn.close()


@pytest.fixture
def subscription():
    """Insert a throwaway subscriptions row expiring in 3 days, yield its user_id."""
    user_id = f"sched_sub_{uuid.uuid4().hex[:10]}@example.com"
    period_end = datetime.now(timezone.utc) + timedelta(days=3)
    conn = _pg_connect()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO subscriptions (user_id, plan, status, current_period_end) "
            "VALUES (%s, 'starter', 'active', %s) RETURNING id",
            (user_id, period_end),
        )
        sub_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    yield user_id, sub_id, period_end

    conn = _pg_connect()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM subscriptions WHERE id = %s", (sub_id,))
        conn.commit()
    finally:
        conn.close()


def _no_lock_contention():
    """Patch out the Redis lock so tests don't depend on/collide with a shared key."""
    return patch("api.utils.notification_scheduler._try_acquire_lock", return_value=True)


class TestCheckLowBalances:

    async def test_sends_alert_for_balance_under_threshold(self, credit_account):
        from api.utils import notification_scheduler as sched

        mock_email = AsyncMock(return_value=True)
        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_low_balance_alert", mock_email):
            await sched.check_low_balances()

        mock_email.assert_called_once()
        assert mock_email.call_args.kwargs["to_email"] == credit_account
        assert mock_email.call_args.kwargs["balance"] == 50

    async def test_marks_alerted_at_to_prevent_immediate_resend(self, credit_account):
        from api.utils import notification_scheduler as sched

        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_low_balance_alert", AsyncMock(return_value=True)):
            await sched.check_low_balances()

        conn = _pg_connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT low_balance_alerted_at FROM credit_accounts WHERE user_id = %s",
                (credit_account,),
            )
            row = cur.fetchone()
        finally:
            conn.close()
        assert row[0] is not None

        # Second run within the cooldown window must not re-send
        mock_email_2 = AsyncMock(return_value=True)
        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_low_balance_alert", mock_email_2):
            await sched.check_low_balances()
        mock_email_2.assert_not_called()

    async def test_no_alert_when_balance_above_threshold(self, credit_account):
        from api.utils import notification_scheduler as sched

        conn = _pg_connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE credit_accounts SET balance = 999999 WHERE user_id = %s",
                (credit_account,),
            )
            conn.commit()
        finally:
            conn.close()

        mock_email = AsyncMock(return_value=True)
        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_low_balance_alert", mock_email):
            await sched.check_low_balances()
        mock_email.assert_not_called()


class TestCheckExpiringSubscriptions:

    async def test_sends_warning_for_subscription_expiring_soon(self, subscription):
        user_id, sub_id, period_end = subscription
        from api.utils import notification_scheduler as sched

        mock_email = AsyncMock(return_value=True)
        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_expiry_warning", mock_email):
            await sched.check_expiring_subscriptions()

        mock_email.assert_called_once()
        assert mock_email.call_args.kwargs["to_email"] == user_id
        assert 0 <= mock_email.call_args.kwargs["days_remaining"] <= 3

    async def test_marks_alerted_for_to_prevent_immediate_resend(self, subscription):
        user_id, sub_id, period_end = subscription
        from api.utils import notification_scheduler as sched

        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_expiry_warning", AsyncMock(return_value=True)):
            await sched.check_expiring_subscriptions()

        mock_email_2 = AsyncMock(return_value=True)
        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_expiry_warning", mock_email_2):
            await sched.check_expiring_subscriptions()
        mock_email_2.assert_not_called()

    async def test_no_warning_when_far_from_expiry(self, subscription):
        user_id, sub_id, period_end = subscription
        conn = _pg_connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE subscriptions SET current_period_end = %s WHERE id = %s",
                (datetime.now(timezone.utc) + timedelta(days=60), sub_id),
            )
            conn.commit()
        finally:
            conn.close()

        from api.utils import notification_scheduler as sched
        mock_email = AsyncMock(return_value=True)
        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_expiry_warning", mock_email):
            await sched.check_expiring_subscriptions()
        mock_email.assert_not_called()

    async def test_renewal_re_arms_the_alert(self, subscription):
        """A renewal changes current_period_end — expiry_alerted_for should
        no longer match, so the (new) upcoming expiry can alert again."""
        user_id, sub_id, period_end = subscription
        from api.utils import notification_scheduler as sched

        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_expiry_warning", AsyncMock(return_value=True)):
            await sched.check_expiring_subscriptions()

        # Simulate renewal: push expiry out, then back into the warning window
        conn = _pg_connect()
        try:
            cur = conn.cursor()
            new_end = datetime.now(timezone.utc) + timedelta(days=2)
            cur.execute(
                "UPDATE subscriptions SET current_period_end = %s WHERE id = %s",
                (new_end, sub_id),
            )
            conn.commit()
        finally:
            conn.close()

        mock_email_2 = AsyncMock(return_value=True)
        with _no_lock_contention(), \
             patch("utils.email_service.email_service.send_expiry_warning", mock_email_2):
            await sched.check_expiring_subscriptions()
        mock_email_2.assert_called_once()


class TestLockGuard:

    async def test_skips_run_when_lock_not_acquired(self, credit_account):
        from api.utils import notification_scheduler as sched

        mock_email = AsyncMock(return_value=True)
        with patch("api.utils.notification_scheduler._try_acquire_lock", return_value=False), \
             patch("utils.email_service.email_service.send_low_balance_alert", mock_email):
            await sched.check_low_balances()
        mock_email.assert_not_called()
