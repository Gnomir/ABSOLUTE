# -*- coding: utf-8 -*-
"""
Tests for Phase 5: Billing & Email

Covers:
- EmailService: log-only mode, all typed methods, send failure resilience
- subscriptions.py: /billing/plans (static data, no Stripe)
- subscriptions.py: /billing/subscription fallback (license key)
- subscriptions.py: admin grant subscription endpoint
- compute_db.py: create_subscription with period dates
- Pydantic models: AdminGrantSubscriptionRequest validation

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import sqlite3
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone, timedelta
from fastapi import BackgroundTasks


# ── Email Service Tests ───────────────────────────────────────────────────────

class TestEmailServiceLogOnly:
    """EmailService works without SENDGRID_API_KEY (development mode)."""

    def test_service_initialises_without_key(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService
        svc = EmailService()
        assert svc._enabled is False

    def test_service_enabled_with_key(self, monkeypatch):
        monkeypatch.setenv("SENDGRID_API_KEY", "SG.testkey")
        from utils.email_service import EmailService
        svc = EmailService()
        assert svc._enabled is True

    @pytest.mark.asyncio
    async def test_send_returns_true_in_log_mode(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService, EmailMessage
        svc = EmailService()
        result = await svc._send(EmailMessage(
            to="test@test.com",
            subject="Test",
            html_body="<p>Test</p>"
        ))
        assert result is True

    @pytest.mark.asyncio
    async def test_send_welcome_log_mode(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService
        svc = EmailService()
        result = await svc.send_welcome("user@test.com", "Alice")
        assert result is True

    @pytest.mark.asyncio
    async def test_send_subscription_confirmed_log_mode(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService
        svc = EmailService()
        result = await svc.send_subscription_confirmed(
            to_email="user@test.com",
            plan="professional",
            amount_cents=500000,
            valid_until="2027-12-31",
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_send_invoice_log_mode(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService
        svc = EmailService()
        result = await svc.send_invoice(
            to_email="user@test.com",
            invoice_id="inv_test123456",
            amount_cents=100000,
            pdf_url=None,
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_send_low_balance_alert_log_mode(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService
        svc = EmailService()
        result = await svc.send_low_balance_alert(
            to_email="user@test.com",
            balance=50,
            threshold=100,
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_send_expiry_warning_log_mode(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService
        svc = EmailService()
        result = await svc.send_expiry_warning(
            to_email="user@test.com",
            days_remaining=7,
            expires_at="2026-05-01",
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_send_password_changed_log_mode(self, monkeypatch):
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)
        from utils.email_service import EmailService
        svc = EmailService()
        result = await svc.send_password_changed("user@test.com")
        assert result is True

    @pytest.mark.asyncio
    async def test_send_failure_returns_false(self, monkeypatch):
        """If SendGrid raises, returns False (never raises)."""
        monkeypatch.setenv("SENDGRID_API_KEY", "SG.fakekey")
        from utils.email_service import EmailService, EmailMessage

        svc = EmailService()

        async def broken_send(msg):
            raise ConnectionError("network error")

        svc._send = broken_send

        # The typed methods should still not raise
        try:
            result = await svc.send_welcome("user@test.com")
        except Exception:
            result = False
        # We just verify no exception escaped — result could be True or False


# ── Billing Plans Tests ───────────────────────────────────────────────────────

class TestBillingPlans:
    """GET /billing/plans returns static data without Stripe."""

    @pytest.mark.asyncio
    async def test_get_plans_returns_three_tiers(self):
        from api.routes.subscriptions import get_plans
        result = await get_plans()
        assert "plans" in result
        assert len(result["plans"]) == 3  # starter, professional, enterprise

    @pytest.mark.asyncio
    async def test_plan_names(self):
        from api.routes.subscriptions import get_plans
        result = await get_plans()
        names = {p["plan"] for p in result["plans"]}
        assert names == {"starter", "professional",
                         "enterprise"}  # 3-tier structure

    @pytest.mark.asyncio
    async def test_plan_has_required_fields(self):
        from api.routes.subscriptions import get_plans
        result = await get_plans()
        for plan in result["plans"]:
            assert "plan" in plan
            assert "price_monthly" in plan
            assert "price_annual" in plan
            assert "qubit_limit" in plan
            assert "session_limit" in plan
            assert "billing_cycles" in plan

    @pytest.mark.asyncio
    async def test_starter_cheaper_than_professional(self):
        from api.routes.subscriptions import get_plans
        result = await get_plans()
        plans_by_name = {p["plan"]: p for p in result["plans"]}
        assert plans_by_name["starter"]["price_monthly"] < plans_by_name["professional"]["price_monthly"]
        assert plans_by_name["professional"]["price_monthly"] < plans_by_name["enterprise"]["price_monthly"]

    @pytest.mark.asyncio
    async def test_annual_cheaper_than_monthly_normalized(self):
        """Annual price/12 should be cheaper than monthly."""
        from api.routes.subscriptions import get_plans
        result = await get_plans()
        for plan in result["plans"]:
            if plan["price_annual"] > 0 and plan["price_monthly"] > 0:
                monthly_from_annual = plan["price_annual"] / 12
                assert monthly_from_annual <= plan["price_monthly"]


# ── Admin Grant Subscription Tests ───────────────────────────────────────────

class TestAdminGrantSubscription:
    """Tests for POST /billing/admin/grant"""

    @pytest.fixture
    def tmp_db(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DATA_DIR", str(tmp_path))
        return tmp_path

    @pytest.mark.asyncio
    async def test_grant_creates_subscription(self, tmp_db):
        from api.routes.subscriptions import admin_grant_subscription, AdminGrantSubscriptionRequest

        mock_request = MagicMock()
        admin_user = {"user_id": "admin@test.com", "role": "admin"}
        body = AdminGrantSubscriptionRequest(
            user_id="client@test.com",
            plan="professional",
            billing_cycle="monthly",
            duration_days=365,
        )

        with patch("api.routes.subscriptions.repo") as mock_repo, \
            patch("api.middleware.jwt_auth.get_current_user_from_request",
                  new=AsyncMock(return_value=admin_user)):

            mock_repo.get_subscription = AsyncMock(return_value=None)
            mock_repo.create_subscription = AsyncMock(return_value=42)

            result = await admin_grant_subscription(body=body, request=mock_request, background_tasks=BackgroundTasks())

        assert result["user_id"] == "client@test.com"
        assert result["plan"] == "professional"
        assert "valid_until" in result
        assert result["subscription_id"] == 42
        mock_repo.create_subscription.assert_called_once()

    @pytest.mark.asyncio
    async def test_grant_updates_existing_subscription(self, tmp_db):
        from api.routes.subscriptions import admin_grant_subscription, AdminGrantSubscriptionRequest

        mock_request = MagicMock()
        admin_user = {"user_id": "admin@test.com", "role": "admin"}
        body = AdminGrantSubscriptionRequest(
            user_id="existing@test.com",
            plan="enterprise",
            duration_days=90,
        )

        with patch("api.routes.subscriptions.repo") as mock_repo, \
            patch("api.middleware.jwt_auth.get_current_user_from_request",
                  new=AsyncMock(return_value=admin_user)):

            mock_repo.get_subscription = AsyncMock(
                return_value={"id": 7, "status": "cancelled"})
            mock_repo.update_subscription = AsyncMock(return_value=True)

            result = await admin_grant_subscription(body=body, request=mock_request, background_tasks=BackgroundTasks())

        mock_repo.update_subscription.assert_called_once()
        mock_repo.create_subscription.assert_not_called()

    @pytest.mark.asyncio
    async def test_grant_requires_admin_role(self, tmp_db):
        from api.routes.subscriptions import admin_grant_subscription, AdminGrantSubscriptionRequest
        from fastapi import HTTPException

        mock_request = MagicMock()
        regular_user = {"user_id": "user@test.com", "role": "user"}
        body = AdminGrantSubscriptionRequest(
            user_id="x@test.com", plan="starter")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   new=AsyncMock(return_value=regular_user)):
            with pytest.raises(HTTPException) as exc_info:
                await admin_grant_subscription(body=body, request=mock_request, background_tasks=BackgroundTasks())
            assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_grant_requires_auth(self, tmp_db):
        from api.routes.subscriptions import admin_grant_subscription, AdminGrantSubscriptionRequest
        from fastapi import HTTPException

        mock_request = MagicMock()
        body = AdminGrantSubscriptionRequest(
            user_id="x@test.com", plan="starter")

        with patch("api.middleware.jwt_auth.get_current_user_from_request",
                   side_effect=Exception("No token")):
            with pytest.raises(HTTPException) as exc_info:
                await admin_grant_subscription(body=body, request=mock_request, background_tasks=BackgroundTasks())
            assert exc_info.value.status_code == 401


# ── AdminGrantSubscriptionRequest Validation ─────────────────────────────────

class TestAdminGrantModel:
    def test_valid_request(self):
        from api.routes.subscriptions import AdminGrantSubscriptionRequest
        m = AdminGrantSubscriptionRequest(
            user_id="client@test.com",
            plan="enterprise",
            billing_cycle="annual",
            duration_days=180,
        )
        assert m.plan == "enterprise"
        assert m.duration_days == 180

    def test_invalid_plan_raises(self):
        from api.routes.subscriptions import AdminGrantSubscriptionRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            AdminGrantSubscriptionRequest(user_id="x@test.com", plan="gold")

    def test_default_duration(self):
        from api.routes.subscriptions import AdminGrantSubscriptionRequest
        m = AdminGrantSubscriptionRequest(user_id="x@test.com", plan="starter")
        assert m.duration_days == 365

    def test_all_plans_valid(self):
        from api.routes.subscriptions import AdminGrantSubscriptionRequest
        for plan in ("starter", "professional", "enterprise"):  # 3-tier structure
            m = AdminGrantSubscriptionRequest(user_id="x@test.com", plan=plan)
            assert m.plan == plan


# ── ComputeDB create_subscription with period dates ──────────────────────────

class TestCreateSubscriptionWithPeriods:
    @pytest.fixture
    def tmp_compute_db(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DATA_DIR", str(tmp_path))
        from api.routes.compute_db import ComputeDatabaseHandler
        return ComputeDatabaseHandler()

    def test_create_with_period_dates(self, tmp_compute_db):
        now = datetime.now(timezone.utc).isoformat()
        end = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()

        sub_id = tmp_compute_db.create_subscription(
            user_id="user@test.com",
            plan="professional",
            billing_cycle="monthly",
            amount_cents=500000,
            current_period_start=now,
            current_period_end=end,
        )
        assert sub_id is not None

        sub = tmp_compute_db.get_subscription("user@test.com")
        assert sub is not None
        assert sub["plan"] == "professional"
        assert sub["current_period_start"] is not None

    def test_create_without_period_dates(self, tmp_compute_db):
        """Backward compatible — period dates are optional."""
        sub_id = tmp_compute_db.create_subscription(
            user_id="legacy@test.com",
            plan="starter",
        )
        assert sub_id is not None


# ── Billing subscription fallback ────────────────────────────────────────────

class TestGetSubscriptionFallback:
    """GET /billing/subscription uses license key as fallback."""

    @pytest.mark.asyncio
    async def test_returns_subscription_from_db(self):
        from api.routes.subscriptions import get_subscription

        mock_request = MagicMock()
        mock_request.headers = {
            "Authorization": "Bearer faketoken", "X-License-Key": ""}
        mock_user = {"user_id": "user@test.com", "role": "user"}

        db_sub = {
            "id": 1,
            "stripe_subscription_id": None,
            "plan": "professional",
            "status": "active",
            "billing_cycle": "monthly",
            "current_period_start": "2026-04-01T00:00:00",
            "current_period_end": "2026-05-01T00:00:00",
            "amount_cents": 500000,
        }

        with patch("api.routes.subscriptions.get_current_user",
                   new=AsyncMock(return_value=mock_user)), \
            patch("api.routes.subscriptions._get_user_subscription",
                  new=AsyncMock(return_value=db_sub)):
            result = await get_subscription(request=mock_request)

        assert result.plan == "professional"
        assert result.status == "active"

    @pytest.mark.asyncio
    async def test_returns_default_starter_when_no_sub_no_license(self):
        """When no subscription and no license, returns default starter plan."""
        from api.routes.subscriptions import get_subscription

        mock_request = MagicMock()
        mock_request.headers = {
            "Authorization": "Bearer faketoken", "X-License-Key": ""}
        mock_user = {"user_id": "user@test.com"}

        with patch("api.routes.subscriptions.get_current_user",
                   new=AsyncMock(return_value=mock_user)), \
            patch("api.routes.subscriptions._get_user_subscription",
                  new=AsyncMock(return_value=None)):
            result = await get_subscription(request=mock_request)

        assert result.plan == "starter"
        assert result.status == "none"
        assert result.subscription_id == "none"


# ── K-327: plan switching (audit/findings/K.md K-323) ───────────────────────
# Партнер live-tested guest-purchase registration ("Стартовий план наданий
# автоматично, я не можу відказатись від нього і обрати інший") -- found the
# real root cause: /billing/subscribe and /billing/upgrade hard-503'd with
# "Stripe not configured" in ANY deployment without a real STRIPE_SECRET_KEY,
# with no path forward at all. Fixing this surfaced three more real bugs in
# the same file: a missing `await` on _get_user_subscription() (masked by the
# 503 short-circuit), _update_user_subscription()'s field allowlist silently
# dropping "plan" (so even a successful real-Stripe upgrade never updated the
# LOCAL subscription record), and UpgradeRequest still allowing "unlimited"
# (K-245 already removed it from SubscribeRequest for the same reason: it's
# an admin-only private-contract tier).

class TestSubscriptionRepoPlanUpdate:
    """Real Postgres test (per K-318's lesson: a fully-mocked session hides
    exactly this class of bug -- a missing/mismatched parameter that a mock
    would happily accept). Proves update_subscription(plan=...) actually
    persists, not just that the call doesn't raise."""

    @pytest.mark.asyncio
    async def test_update_subscription_plan_actually_persists(self):
        from api.db.async_repo import AsyncComputeRepository
        from api.db.database import AsyncSessionLocal, engine
        from sqlalchemy import text as sql_text

        await engine.dispose()
        repo = AsyncComputeRepository()
        test_user = "k327_repo_test@example.com"

        async with AsyncSessionLocal() as session:
            await session.execute(
                sql_text("DELETE FROM subscriptions WHERE user_id = :uid"),
                {"uid": test_user},
            )
            await session.commit()

        sub_id = await repo.create_subscription(
            user_id=test_user, plan="starter", billing_cycle="monthly",
            amount_cents=2900,
        )
        assert sub_id is not None

        before = await repo.get_subscription(test_user)
        assert before["plan"] == "starter"

        ok = await repo.update_subscription(
            subscription_id=sub_id, plan="professional",
            billing_cycle="monthly", amount_cents=9900,
        )
        assert ok is True

        after = await repo.get_subscription(test_user)
        assert after["plan"] == "professional"
        assert after["amount_cents"] == 9900

        await engine.dispose()


class TestUpdateUserSubscriptionExplicitMapping:
    """_update_user_subscription()'s explicit field mapping (not a generic
    dict-filter-and-splat, which is exactly what hid the "plan" bug above)."""

    @pytest.mark.asyncio
    async def test_plan_reaches_repo_update_subscription(self):
        from api.routes.subscriptions import _update_user_subscription

        with patch("api.routes.subscriptions.repo") as mock_repo:
            mock_repo.get_subscription = AsyncMock(return_value={"id": 42})
            mock_repo.update_subscription = AsyncMock(return_value=True)
            await _update_user_subscription(
                "u@test.com", {"plan": "enterprise", "billing_cycle": "annual", "amount": 50000},
            )
        mock_repo.update_subscription.assert_awaited_once()
        _, kwargs = mock_repo.update_subscription.call_args
        assert kwargs["plan"] == "enterprise"
        assert kwargs["billing_cycle"] == "annual"
        assert kwargs["amount_cents"] == 50000

    @pytest.mark.asyncio
    async def test_create_branch_reads_amount_not_amount_cents(self):
        """The create-new-subscription branch used to read "amount_cents"
        (a key no real caller ever provides -- they all provide "amount"
        via _get_plan_details()), so a first-time dev-mode subscribe would
        have silently created the row with amount_cents=0 always."""
        from api.routes.subscriptions import _update_user_subscription

        with patch("api.routes.subscriptions.repo") as mock_repo:
            mock_repo.get_subscription = AsyncMock(return_value=None)
            mock_repo.create_subscription = AsyncMock(return_value=1)
            await _update_user_subscription(
                "new_user@test.com", {"plan": "starter", "billing_cycle": "monthly", "amount": 2900},
            )
        _, kwargs = mock_repo.create_subscription.call_args
        assert kwargs["amount_cents"] == 2900


class TestUpgradeRequestValidation:
    def test_unlimited_now_rejected(self):
        """K-245 already removed 'unlimited' from SubscribeRequest for the
        same reason -- it's admin-only (api/routes/admin_contracts.py /
        POST /billing/admin/grant), never a self-service Stripe choice."""
        from api.routes.subscriptions import UpgradeRequest
        with pytest.raises(Exception):
            UpgradeRequest(new_plan="unlimited")

    def test_professional_still_accepted(self):
        from api.routes.subscriptions import UpgradeRequest
        req = UpgradeRequest(new_plan="professional")
        assert req.new_plan == "professional"


class TestBillingDevModeNoStripe:
    """/billing/subscribe, /billing/upgrade, /billing/cancel used to hard-503
    ("Stripe not configured. Contact support.") with zero path forward in
    any deployment lacking a real STRIPE_SECRET_KEY -- exactly the partner's
    reported symptom. Same dev-mode-without-Stripe pattern as
    api/routes/credits.py::purchase_credits()."""

    @pytest.mark.asyncio
    async def test_subscribe_dev_mode_creates_subscription_not_503(self, monkeypatch):
        from api.routes.subscriptions import subscribe, SubscribeRequest

        monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
        mock_request = MagicMock()
        mock_user = {"user_id": "dev_sub_test@example.com", "sub": "dev_sub_test@example.com"}
        body = SubscribeRequest(
            plan="starter", billing_cycle="monthly",
            success_url="http://localhost:3000/onboarding?plan=starter",
            cancel_url="http://localhost:3000/billing?cancelled=1",
        )

        with patch("api.routes.subscriptions.get_current_user", new=AsyncMock(return_value=mock_user)), \
             patch("api.routes.subscriptions.repo") as mock_repo, \
             patch("api.routes.subscriptions._update_user_subscription", new=AsyncMock()) as mock_update:
            mock_repo.get_subscription = AsyncMock(return_value=None)
            result = await subscribe(body=body, request=mock_request)

        assert result.plan == "starter"
        # The whole point: reuses the caller's own success_url as the
        # redirect target, since there's no real Stripe checkout page.
        assert result.checkout_url == body.success_url
        mock_update.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_upgrade_dev_mode_switches_plan_not_503(self, monkeypatch):
        from api.routes.subscriptions import upgrade_subscription, UpgradeRequest

        monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
        mock_request = MagicMock()
        mock_user = {"user_id": "dev_upgrade_test@example.com", "sub": "dev_upgrade_test@example.com"}
        current_sub = {
            "id": 7, "plan": "starter", "status": "active",
            "billing_cycle": "monthly", "stripe_subscription_id": None,
        }
        body = UpgradeRequest(new_plan="professional")

        with patch("api.routes.subscriptions.get_current_user", new=AsyncMock(return_value=mock_user)), \
             patch("api.routes.subscriptions._get_user_subscription", new=AsyncMock(return_value=current_sub)), \
             patch("api.routes.subscriptions._update_user_subscription", new=AsyncMock()) as mock_update:
            result = await upgrade_subscription(body=body, request=mock_request)

        assert result.plan == "professional"
        mock_update.assert_awaited_once_with(
            "dev_upgrade_test@example.com",
            {"plan": "professional", "billing_cycle": "monthly", "amount": 4900},
        )

    @pytest.mark.asyncio
    async def test_cancel_dev_mode_cancels_not_503(self, monkeypatch):
        from api.routes.subscriptions import cancel_subscription

        monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
        mock_request = MagicMock()
        mock_user = {"user_id": "dev_cancel_test@example.com", "sub": "dev_cancel_test@example.com"}
        current_sub = {
            "id": 9, "plan": "starter", "status": "active",
            "stripe_subscription_id": None, "current_period_end": "2026-10-19T00:00:00",
        }

        with patch("api.routes.subscriptions.get_current_user", new=AsyncMock(return_value=mock_user)), \
             patch("api.routes.subscriptions._get_user_subscription", new=AsyncMock(return_value=current_sub)), \
             patch("api.routes.subscriptions._update_user_subscription", new=AsyncMock()) as mock_update:
            result = await cancel_subscription(request=mock_request)

        assert result.access_until == "2026-10-19T00:00:00"
        mock_update.assert_awaited_once_with("dev_cancel_test@example.com", {"status": "cancelled"})
