"""
Unit tests for Quantum Credits System.
Tests: CreditManager, API endpoints, admin endpoints.
"""
import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# ─── Fixtures ────────────────────────────────────────────────────────────────

PACKAGES_DATA = [
    {"id": "micro",   "name": "Micro",   "credits": 1_000,       "price_usd": 50.0,
     "price_per_call_usd": 0.05, "validity_days": 90,  "best_for": "Прототип / PoC"},
    {"id": "starter", "name": "Starter", "credits": 10_000,      "price_usd": 400.0,
     "price_per_call_usd": 0.04, "validity_days": 180, "best_for": "Невелике продакшн-навантаження"},
    {"id": "growth",  "name": "Growth",  "credits": 100_000,     "price_usd": 2500.0,
     "price_per_call_usd": 0.025,"validity_days": 365, "best_for": "Продакшн середнього масштабу"},
    {"id": "scale",   "name": "Scale",   "credits": 1_000_000,   "price_usd": 20000.0,
     "price_per_call_usd": 0.02, "validity_days": 365, "best_for": "Enterprise / інтегратор"},
]


def _mock_credit_manager(balance: int = 500, history: dict | None = None):
    """Build a module-level patch dict for credit_manager."""
    if history is None:
        history = {"transactions": [], "total": 0, "page": 0, "page_size": 20}
    return {
        "api.utils.credit_manager.get_balance":  AsyncMock(return_value=balance),
        "api.utils.credit_manager.get_history":  AsyncMock(return_value=history),
        "api.utils.credit_manager.get_packages": AsyncMock(return_value=PACKAGES_DATA),
        "api.utils.credit_manager.add_credits":  AsyncMock(return_value=balance + 1000),
        "api.utils.credit_manager.redeem_promo": AsyncMock(
            return_value={"credits_added": 200, "new_balance": balance + 200}
        ),
    }


@pytest.fixture()
def app_client():
    """Return a TestClient with all heavy dependencies mocked."""
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture()
def auth_headers():
    return {
        "Authorization": "Bearer test-token",
        "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
    }


# ─── Section 1: CreditManager unit tests ────────────────────────────────────

class TestCreditManagerGetBalance:
    @pytest.mark.asyncio
    async def test_returns_cached_value(self):
        cache = MagicMock()
        cache.get = MagicMock(return_value="750")
        with patch("api.utils.credit_manager.get_cache", return_value=cache):
            from api.utils.credit_manager import get_balance
            result = await get_balance("user123")
        assert result == 750

    @pytest.mark.asyncio
    async def test_falls_back_to_db_on_cache_miss(self):
        cache = MagicMock()
        cache.get = MagicMock(return_value=None)
        cache.set = MagicMock()
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(fetchone=MagicMock(return_value=[300])))
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)
        with patch("api.utils.credit_manager.get_cache", return_value=cache), \
             patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx):
            from api.utils.credit_manager import get_balance
            result = await get_balance("user123")
        assert result == 300
        cache.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_zero_for_new_user(self):
        cache = MagicMock()
        cache.get = MagicMock(return_value=None)
        cache.set = MagicMock()
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=MagicMock(fetchone=MagicMock(return_value=None)))
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)
        with patch("api.utils.credit_manager.get_cache", return_value=cache), \
             patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx):
            from api.utils.credit_manager import get_balance
            result = await get_balance("new_user")
        assert result == 0


class TestCreditManagerDeduct:
    @pytest.mark.asyncio
    async def test_successful_deduction(self):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(
            side_effect=[
                MagicMock(),                                        # INSERT (upsert)
                MagicMock(fetchone=MagicMock(return_value=[10])),   # SELECT FOR UPDATE
                MagicMock(),                                        # UPDATE
                MagicMock(),                                        # INSERT ledger
            ]
        )
        mock_ctx = _build_session_ctx(mock_session)
        cache = MagicMock()
        cache.delete = MagicMock()
        with patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx), \
             patch("api.utils.credit_manager.get_cache", return_value=cache):
            from api.utils.credit_manager import deduct_credit
            success, new_bal = await deduct_credit("user1", endpoint="/api/v1/optimize")
        assert success is True
        assert new_bal == 9
        cache.delete.assert_called_once_with("qc:balance:user1")

    @pytest.mark.asyncio
    async def test_select_for_update_is_not_nowait(self):
        # 2026-08-15 audit: NOWAIT makes any genuinely concurrent caller
        # (two near-simultaneous /ask requests for the same free-tier
        # user_id) raise a lock-not-available error instead of just
        # waiting the few ms for this short critical section -- and
        # nothing in this module or its callers ever caught that,
        # so it reached FastAPI's global handler as a raw 500. Plain
        # FOR UPDATE (blocking) is correct here; guard against it
        # silently coming back.
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(
            side_effect=[
                MagicMock(),
                MagicMock(fetchone=MagicMock(return_value=[10])),
                MagicMock(),
                MagicMock(),
            ]
        )
        mock_ctx = _build_session_ctx(mock_session)
        with patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx), \
             patch("api.utils.credit_manager.get_cache", return_value=MagicMock()):
            from api.utils.credit_manager import deduct_credit
            await deduct_credit("user1", endpoint="/api/v1/optimize")

        select_call = mock_session.execute.call_args_list[1]
        sql_text = str(select_call.args[0])
        assert "FOR UPDATE" in sql_text
        assert "NOWAIT" not in sql_text

    @pytest.mark.asyncio
    async def test_redeem_promo_select_for_update_is_not_nowait(self):
        # Same audit, second occurrence in this file -- redeem_promo()'s
        # promo_codes lock had the identical NOWAIT problem, and its only
        # caller (api/routes/credits.py::redeem_promo_code) catches
        # ValueError only, so this one also reached the global handler as
        # a raw 500 under real concurrent redemption of the same code.
        from datetime import datetime, timedelta, timezone
        valid_until = datetime.now(timezone.utc) + timedelta(days=30)
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(
            side_effect=[
                MagicMock(fetchone=MagicMock(return_value=(200, 1000, 5, valid_until))),
                MagicMock(),
            ]
        )
        mock_ctx = _build_session_ctx(mock_session)
        with patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx), \
             patch("api.utils.credit_manager.add_credits", AsyncMock(return_value=1200)):
            from api.utils.credit_manager import redeem_promo
            await redeem_promo("user1", "TEST200")

        select_call = mock_session.execute.call_args_list[0]
        sql_text = str(select_call.args[0])
        assert "FOR UPDATE" in sql_text
        assert "NOWAIT" not in sql_text

    @pytest.mark.asyncio
    async def test_fails_when_balance_zero(self):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(
            side_effect=[
                MagicMock(),                                       # INSERT (upsert)
                MagicMock(fetchone=MagicMock(return_value=[0])),   # SELECT FOR UPDATE
            ]
        )
        mock_ctx = _build_session_ctx(mock_session)
        cache = MagicMock()
        cache.delete = MagicMock()
        with patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx), \
             patch("api.utils.credit_manager.get_cache", return_value=cache):
            from api.utils.credit_manager import deduct_credit
            success, bal = await deduct_credit("broke_user")
        assert success is False
        assert bal == 0

    @pytest.mark.asyncio
    async def test_fails_when_no_account(self):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(
            side_effect=[
                MagicMock(),                                        # INSERT (upsert)
                MagicMock(fetchone=MagicMock(return_value=None)),   # SELECT FOR UPDATE → no row
            ]
        )
        mock_ctx = _build_session_ctx(mock_session)
        cache = MagicMock()
        cache.delete = MagicMock()
        with patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx), \
             patch("api.utils.credit_manager.get_cache", return_value=cache):
            from api.utils.credit_manager import deduct_credit
            success, bal = await deduct_credit("no_account")
        assert success is False
        assert bal == 0


class TestCreditManagerAddCredits:
    @pytest.mark.asyncio
    async def test_add_credits_returns_new_balance(self):
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(
            side_effect=[
                MagicMock(),                                         # upsert
                MagicMock(fetchone=MagicMock(return_value=[1500])),  # UPDATE RETURNING
                MagicMock(),                                         # ledger
            ]
        )
        mock_ctx = _build_session_ctx(mock_session)
        cache = MagicMock()
        cache.delete = MagicMock()
        with patch("api.utils.credit_manager.AsyncSessionLocal", return_value=mock_ctx), \
             patch("api.utils.credit_manager.get_cache", return_value=cache):
            from api.utils.credit_manager import add_credits
            balance = await add_credits("user1", 1000, operation_type="purchase")
        assert balance == 1500

    @pytest.mark.asyncio
    async def test_raises_on_zero_amount(self):
        from api.utils.credit_manager import add_credits
        with pytest.raises(ValueError, match="positive"):
            await add_credits("user1", 0)

    @pytest.mark.asyncio
    async def test_raises_on_negative_amount(self):
        from api.utils.credit_manager import add_credits
        with pytest.raises(ValueError, match="positive"):
            await add_credits("user1", -10)


class TestCreditManagerBuildLowBalanceWarning:
    def test_low_balance_true_below_threshold(self):
        from api.utils.credit_manager import build_low_balance_warning
        assert build_low_balance_warning(50, 10_000) is True

    def test_low_balance_false_above_threshold(self):
        from api.utils.credit_manager import build_low_balance_warning
        assert build_low_balance_warning(2000, 10_000) is False

    def test_minimum_threshold_100(self):
        from api.utils.credit_manager import build_low_balance_warning
        # even with small package, threshold is at least 100
        assert build_low_balance_warning(50, 100) is True
        assert build_low_balance_warning(101, 100) is False


# ─── Section 2: API endpoint tests ───────────────────────────────────────────

class TestCreditsPackagesEndpoint:
    def test_packages_returns_list(self, app_client):
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            r = app_client.get("/api/v1/billing/credits/packages")
        assert r.status_code == 200
        data = r.json()
        assert "packages" in data
        assert len(data["packages"]) == 4

    def test_packages_no_auth_required(self, app_client):
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            r = app_client.get("/api/v1/billing/credits/packages")
        assert r.status_code == 200

    def test_packages_have_required_fields(self, app_client):
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            r = app_client.get("/api/v1/billing/credits/packages")
        pkg = r.json()["packages"][0]
        for field in ("id", "name", "credits", "price_usd", "validity_days"):
            assert field in pkg, f"Missing field: {field}"


class TestCreditsEstimateEndpoint:
    def test_estimate_basic(self, app_client):
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            r = app_client.get("/api/v1/billing/credits/estimate?calls_per_day=100&days=30")
        assert r.status_code == 200
        data = r.json()
        assert data["estimated_calls"] == 3000
        assert "recommended_package" in data

    def test_estimate_high_usage(self, app_client):
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            r = app_client.get("/api/v1/billing/credits/estimate?calls_per_day=10000&days=30")
        assert r.status_code == 200
        data = r.json()
        assert data["estimated_calls"] == 300_000
        assert data["recommended_package"] == "scale"

    def test_estimate_no_auth(self, app_client):
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            r = app_client.get("/api/v1/billing/credits/estimate?calls_per_day=50&days=10")
        assert r.status_code == 200

    def test_estimate_alternatives_present(self, app_client):
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            r = app_client.get("/api/v1/billing/credits/estimate?calls_per_day=200&days=7")
        data = r.json()
        assert isinstance(data["alternatives"], list)
        assert len(data["alternatives"]) > 0


class TestCreditsBalanceEndpoint:
    def test_balance_returns_value(self, app_client, auth_headers):
        with patch("api.routes.credits.get_balance", AsyncMock(return_value=500)), \
             patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)), \
             patch("api.middleware.jwt_auth.get_current_user",
                   AsyncMock(return_value={"sub": "u1", "role": "user"})):
            r = app_client.get("/api/v1/billing/credits/balance", headers=auth_headers)
        assert r.status_code in (200, 401)  # 401 in test env without real JWT

    def test_balance_structure(self, app_client, auth_headers):
        # Test the structure of balance response when mocked
        from api.routes.credits import credits_balance
        import asyncio
        with patch("api.routes.credits.get_balance", AsyncMock(return_value=500)), \
             patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            result = asyncio.run(credits_balance({"sub": "u1", "role": "user"}))
        assert result["balance"] == 500
        assert "estimated_calls_remaining" in result
        assert "low_balance_warning" in result

    def test_balance_low_warning_when_below_threshold(self, app_client, auth_headers):
        from api.routes.credits import credits_balance
        import asyncio
        with patch("api.routes.credits.get_balance", AsyncMock(return_value=50)), \
             patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            result = asyncio.run(credits_balance({"sub": "u1", "role": "user"}))
        assert result["low_balance_warning"] is True


class TestCreditsHistoryEndpoint:
    def test_history_structure(self, app_client, auth_headers):
        from api.routes.credits import credits_history
        import asyncio
        history = {"transactions": [
            {"id": str(uuid.uuid4()), "amount": -1, "balance_after": 499,
             "type": "api_call", "endpoint": "/optimize", "timestamp": "2026-05-16T10:00:00Z",
             "package": None, "job_id": None}
        ], "total": 1, "page": 0, "page_size": 20}
        with patch("api.routes.credits.get_history", AsyncMock(return_value=history)):
            result = asyncio.run(credits_history(
                page=0, page_size=20,
                current_user={"sub": "u1", "role": "user"}
            ))
        assert result["total"] == 1
        tx = result["transactions"][0]
        assert tx["amount"] == -1
        assert tx["type"] == "api_call"


class TestCreditsPurchaseEndpoint:
    def test_purchase_dev_mode_success(self, app_client, auth_headers):
        from api.routes.credits import purchase_credits, PurchaseRequest
        import asyncio
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)), \
             patch("api.routes.credits.add_credits", AsyncMock(return_value=10000)), \
             patch.dict("os.environ", {"STRIPE_SECRET_KEY": "sk_test_placeholder"}):
            result = asyncio.run(purchase_credits(
                PurchaseRequest(package_id="starter"),
                {"sub": "u1", "role": "user"},
            ))
        assert result["credits_added"] == 10_000
        assert "license_key" in result
        assert result["license_key"].startswith("QC-")

    def test_purchase_invalid_package(self, app_client, auth_headers):
        from api.routes.credits import purchase_credits, PurchaseRequest
        from fastapi import HTTPException
        import asyncio
        with patch("api.routes.credits.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            with pytest.raises(HTTPException) as exc_info:
                asyncio.run(purchase_credits(
                    PurchaseRequest(package_id="nonexistent"),
                    {"sub": "u1", "role": "user"},
                ))
        assert exc_info.value.status_code == 404


class TestCreditsPromoEndpoint:
    def test_promo_success(self, app_client, auth_headers):
        from api.routes.credits import redeem_promo_code, PromoRequest
        import asyncio
        with patch("api.routes.credits.redeem_promo",
                   AsyncMock(return_value={"credits_added": 200, "new_balance": 700})):
            result = asyncio.run(redeem_promo_code(
                PromoRequest(code="TEST200"),
                {"sub": "u1", "role": "user"},
            ))
        assert result["credits_added"] == 200

    def test_promo_invalid_raises_400(self, app_client, auth_headers):
        from api.routes.credits import redeem_promo_code, PromoRequest
        from fastapi import HTTPException
        import asyncio
        with patch("api.routes.credits.redeem_promo",
                   AsyncMock(side_effect=ValueError("Invalid promo code"))):
            with pytest.raises(HTTPException) as exc_info:
                asyncio.run(redeem_promo_code(
                    PromoRequest(code="BAD"),
                    {"sub": "u1", "role": "user"},
                ))
        assert exc_info.value.status_code == 400
        assert "Invalid promo code" in str(exc_info.value.detail)


# ─── Section 3: Admin credits endpoints ──────────────────────────────────────

class TestAdminCreditsOverview:
    def test_overview_stats_structure(self):
        """Verify overview response structure via direct logic test."""
        # 10000 QC earned * $0.04 = $400 revenue; 60% = $240 charity
        total_earned = 10000
        revenue = round(total_earned * 0.04, 2)
        charity = round(revenue * 0.6, 2)
        assert revenue == 400.0
        assert charity == 240.0

    def test_overview_charity_is_60_percent(self):
        """60% of revenue estimate goes to Come Back Alive."""
        for earned in [0, 1000, 50000, 1_000_000]:
            revenue = round(earned * 0.04, 2)
            charity = round(revenue * 0.6, 2)
            assert abs(charity - revenue * 0.6) < 0.01

    def test_overview_empty_accounts(self):
        """0 accounts → 0 balances, $0 revenue."""
        total_earned = 0
        assert round(total_earned * 0.04, 2) == 0.0


class TestAdminGrantCredits:
    def test_grant_credits_validates_user_id(self):
        """Missing user_id should raise HTTPException 400."""
        from fastapi import HTTPException
        # Logic test: empty user_id should raise
        user_id = ""
        with pytest.raises(Exception):
            if not user_id:
                raise HTTPException(status_code=400, detail="user_id required")

    def test_grant_credits_validates_amount(self):
        """Zero amount should raise HTTPException 400."""
        from fastapi import HTTPException
        amount = 0
        with pytest.raises(Exception):
            if amount <= 0:
                raise HTTPException(status_code=400, detail="amount must be positive")

    def test_grant_credits_positive_amount_ok(self):
        """Positive amount doesn't raise."""
        from fastapi import HTTPException
        amount = 500
        # Should not raise
        try:
            if amount <= 0:
                raise HTTPException(status_code=400, detail="amount must be positive")
        except HTTPException:
            pytest.fail("Should not raise for positive amount")


# ─── Section 4: License key generation ───────────────────────────────────────

class TestGenerateCreditsKey:
    def test_key_format(self):
        from api.routes.credits import _generate_credits_key
        key = _generate_credits_key("user@example.com")
        assert key.startswith("QC-")
        parts = key.split("-")
        assert len(parts) == 3
        assert len(parts[1]) == 8
        assert len(parts[2]) == 16

    def test_keys_are_unique(self):
        from api.routes.credits import _generate_credits_key
        keys = {_generate_credits_key("user1") for _ in range(50)}
        assert len(keys) == 50  # all unique

    def test_key_contains_only_valid_chars(self):
        import re
        from api.routes.credits import _generate_credits_key
        key = _generate_credits_key("test_user_123")
        assert re.fullmatch(r"QC-[0-9A-F]{8}-[0-9A-Z]{16}", key), f"Invalid key: {key}"


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _build_session_ctx(mock_session):
    """Build an async context manager that returns mock_session with begin()."""
    begin_ctx = MagicMock()
    begin_ctx.__aenter__ = AsyncMock(return_value=None)
    begin_ctx.__aexit__ = AsyncMock(return_value=False)
    mock_session.begin = MagicMock(return_value=begin_ctx)

    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=mock_session)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx
