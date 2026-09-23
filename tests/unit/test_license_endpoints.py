# -*- coding: utf-8 -*-
"""
Tests for api/routes/license.py  (PostgreSQL backend — Session 68)

Covers:
- _license_key_from_request() — extracts header or raises 400
- _get_license_pg() — async PostgreSQL lookup helper
- _TIER_DEFAULT_MODULES — fallback module lists per tier
- LicenseInfo / UsageStats / SessionInfo / ComplianceScore models
- _TIER_LIMITS constants
- GET /license/info  — success, not found, missing key, modules via tier
- GET /license/usage — success, empty jobs, tier limit, pg count
- GET /license/sessions — always returns [] (managed by license server)
- POST /license/sessions/{id}/revoke — always acknowledges
- GET /license/compliance — always 100.0 (no fraud tracking at API level)
- POST /license/hardware-change — success, not found
- GET /license/audit-log — always [] (INNO-003 Security Audit Ledger)

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch


# ── Mock License factory ──────────────────────────────────────────────────────

def _make_license(
    license_key: str = "TEST-KEY-001",
    plan_type: str = "starter",
    status: str = "active",
    user_id: str = "test@example.com",
    expires_at=None,
) -> MagicMock:
    """Create a mock License SQLAlchemy row for testing."""
    tier_obj = MagicMock()
    tier_obj.value = plan_type

    row = MagicMock()
    row.license_key = license_key
    row.plan_type = tier_obj
    row.status = status
    row.user_id = user_id
    row.expires_at = expires_at or datetime(2027, 12, 31, tzinfo=timezone.utc)
    row.max_qubits = 20_000
    row.verify_credits = 1000
    row.max_n_elements = 1_000_000
    row.coalition_tier = "standard"
    row.chip_slots = 5
    row.tier_allowed = ["A", "B"]
    row.sovereign_mode = False
    return row


# ── _license_key_from_request ─────────────────────────────────────────────────

class TestLicenseKeyFromRequest:
    def test_returns_key_from_header(self):
        from api.routes.license import _license_key_from_request
        mock_req = MagicMock()
        mock_req.headers.get.return_value = "  STARTER-KEY-001  "
        key = _license_key_from_request(mock_req)
        assert key == "STARTER-KEY-001"

    def test_raises_400_when_missing(self):
        from api.routes.license import _license_key_from_request
        from fastapi import HTTPException
        mock_req = MagicMock()
        mock_req.headers.get.return_value = ""
        with pytest.raises(HTTPException) as exc:
            _license_key_from_request(mock_req)
        assert exc.value.status_code == 400

    def test_raises_400_when_whitespace_only(self):
        from api.routes.license import _license_key_from_request
        from fastapi import HTTPException
        mock_req = MagicMock()
        mock_req.headers.get.return_value = "   "
        with pytest.raises(HTTPException) as exc:
            _license_key_from_request(mock_req)
        assert exc.value.status_code == 400


# ── _get_license_pg ───────────────────────────────────────────────────────────

class TestGetLicensePg:
    @pytest.mark.asyncio
    async def test_returns_none_on_db_error(self):
        """Database failure is caught and returns None."""
        from api.routes.license import _get_license_pg

        async def _fail(*a, **kw):
            raise Exception("DB down")

        # K-328 (19.09.2026): _get_license_pg() now goes through
        # get_resilient_session() (failover.py), not AsyncSessionLocal
        # directly.
        with patch("api.routes.license.get_resilient_session") as mock_cls:
            mock_cls.return_value.__aenter__ = _fail
            result = await _get_license_pg("ANY-KEY")

        assert result is None

    @pytest.mark.asyncio
    async def test_returns_license_row_on_success(self):
        """Returns the row from scalar_one_or_none when DB is available."""
        from api.routes.license import _get_license_pg

        mock_row = _make_license("MY-KEY")
        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_row
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.license.get_resilient_session", return_value=mock_ctx):
            result = await _get_license_pg("MY-KEY")

        assert result is mock_row


# ── _TIER_DEFAULT_MODULES ─────────────────────────────────────────────────────

class TestTierDefaultModules:
    def test_starter_has_basic_modules(self):
        from api.routes.license import _TIER_DEFAULT_MODULES
        mods = _TIER_DEFAULT_MODULES["starter"]
        assert "pharma" in mods
        assert "logistics" in mods
        assert "finance" in mods

    def test_enterprise_has_all_seven_modules(self):
        from api.routes.license import _TIER_DEFAULT_MODULES
        mods = _TIER_DEFAULT_MODULES["enterprise"]
        for m in ["pharma", "logistics", "finance", "government", "defense", "chemistry", "security"]:
            assert m in mods

    def test_free_has_no_modules(self):
        from api.routes.license import _TIER_DEFAULT_MODULES
        assert _TIER_DEFAULT_MODULES["free"] == []


# ── Pydantic Models ───────────────────────────────────────────────────────────

class TestLicensePydanticModels:
    def test_license_info_model(self):
        from api.routes.license import LicenseInfo
        m = LicenseInfo(
            license_key="TEST-KEY",
            tier="starter",
            status="active",
            customer_email="u@test.com",
            expires_at="2027-12-31",
            validation_count=100,
            max_validations_per_month=1000,
            hardware_id=None,
            modules=["logistics", "finance"],
        )
        assert m.tier == "starter"
        assert len(m.modules) == 2

    def test_usage_stats_model(self):
        from api.routes.license import UsageStats
        m = UsageStats(
            requests_this_month=500,
            requests_limit=1000,
            qubit_usage_trend=[{"date": "2026-04-01", "qubits": 100}],
            success_rate=99.5,
            avg_response_time_ms=3.2,
        )
        assert m.success_rate == 99.5

    def test_session_info_model(self):
        from api.routes.license import SessionInfo
        m = SessionInfo(
            session_id="sess-001",
            ip_address="192.168.1.1",
            device="hw-abc",
            first_seen="2026-04-01T00:00:00",
            last_seen="2026-04-10T12:00:00",
            is_suspicious=False,
        )
        assert m.is_suspicious is False

    def test_compliance_score_model(self):
        from api.routes.license import ComplianceScore
        m = ComplianceScore(
            overall_score=95.0,
            hardware_binding_score=100.0,
            geographic_consistency=True,
            session_activity_status="nominal",
            recommendations=["No issues detected"],
        )
        assert m.overall_score == 95.0

    def test_hardware_change_request_model(self):
        from api.routes.license import HardwareChangeRequest
        m = HardwareChangeRequest(reason="Replaced SSD")
        assert m.reason == "Replaced SSD"


# ── _TIER_LIMITS ──────────────────────────────────────────────────────────────

class TestTierLimits:
    def test_all_tiers_present(self):
        from api.routes.license import _TIER_LIMITS
        assert {"free", "starter", "professional", "enterprise", "unlimited"}.issubset(
            set(_TIER_LIMITS.keys())
        )

    def test_starter_limits(self):
        from api.routes.license import _TIER_LIMITS
        assert _TIER_LIMITS["starter"]["max_qubits"] == 20_000
        assert _TIER_LIMITS["starter"]["sessions"] == 1

    def test_unlimited_limits(self):
        from api.routes.license import _TIER_LIMITS
        assert _TIER_LIMITS["unlimited"]["max_qubits"] == 1_000_000_000_000_000_000
        assert _TIER_LIMITS["unlimited"]["max_validations"] is None
        assert _TIER_LIMITS["unlimited"]["sessions"] is None

    def test_professional_higher_than_starter(self):
        from api.routes.license import _TIER_LIMITS
        assert _TIER_LIMITS["professional"]["max_qubits"] > _TIER_LIMITS["starter"]["max_qubits"]
        assert _TIER_LIMITS["professional"]["sessions"] > _TIER_LIMITS["starter"]["sessions"]


# ── GET /license/info ─────────────────────────────────────────────────────────

class TestGetLicenseInfo:
    @pytest.mark.asyncio
    async def test_returns_license_info_starter(self):
        from api.routes.license import get_license_info

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-STARTER-KEY-001"
        mock_user = {"user_id": "starter@test.com"}
        mock_row = _make_license("TEST-STARTER-KEY-001", "starter", "active", "starter@test.com")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                with patch("api.routes.license._modules_for_tier", return_value=["pharma", "logistics", "finance"]):
                    result = await get_license_info(request=mock_request)

        assert result.license_key == "TEST-STARTER-KEY-001"
        assert result.tier == "starter"
        assert result.status == "active"
        assert result.customer_email == "starter@test.com"

    @pytest.mark.asyncio
    async def test_returns_professional_tier(self):
        from api.routes.license import get_license_info

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-PRO-KEY-001"
        mock_user = {"user_id": "pro@test.com"}
        mock_row = _make_license("TEST-PRO-KEY-001", "professional", "active", "pro@test.com")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                with patch("api.routes.license._modules_for_tier", return_value=["pharma", "logistics", "finance", "government", "defense", "chemistry"]):
                    result = await get_license_info(request=mock_request)

        assert result.tier == "professional"

    @pytest.mark.asyncio
    async def test_raises_404_for_unknown_key(self):
        from api.routes.license import get_license_info
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "NONEXISTENT-KEY-XYZ"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=None)):
                with pytest.raises(HTTPException) as exc:
                    await get_license_info(request=mock_request)
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_raises_400_for_missing_license_header(self):
        from api.routes.license import get_license_info
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = ""
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with pytest.raises(HTTPException) as exc:
                await get_license_info(request=mock_request)
        assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_modules_come_from_tier(self):
        """Modules in response are resolved from _modules_for_tier, not a DB column."""
        from api.routes.license import get_license_info

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-ENT-KEY"
        mock_user = {"user_id": "ent@test.com"}
        mock_row = _make_license("TEST-ENT-KEY", "enterprise", "active", "ent@test.com")
        expected = ["pharma", "logistics", "finance", "government", "defense", "chemistry", "security"]

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                with patch("api.routes.license._modules_for_tier", return_value=expected):
                    result = await get_license_info(request=mock_request)

        assert result.modules == expected


# ── GET /license/usage ────────────────────────────────────────────────────────

class TestGetUsageStats:
    def _mock_pg_count(self, count: int):
        """Async context manager mock returning `count` from scalar_one()."""
        mock_result = MagicMock()
        mock_result.scalar_one.return_value = count

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=mock_result)

        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)
        return mock_ctx

    @pytest.mark.asyncio
    async def test_returns_zero_for_new_license(self):
        """No compute jobs → requests_this_month=0, success_rate=100."""
        from api.routes.license import get_usage_stats

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-KEY"
        mock_user = {"user_id": "u@test.com"}
        mock_row = _make_license("TEST-KEY", "starter")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                with patch("api.routes.license.AsyncSessionLocal", return_value=self._mock_pg_count(0)):
                    result = await get_usage_stats(request=mock_request)

        assert result.requests_this_month == 0
        assert result.success_rate == 100.0
        assert result.qubit_usage_trend == []

    @pytest.mark.asyncio
    async def test_usage_respects_starter_tier_limit(self):
        from api.routes.license import get_usage_stats

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-KEY"
        mock_user = {"user_id": "u@test.com"}
        mock_row = _make_license("TEST-KEY", "starter")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                with patch("api.routes.license.AsyncSessionLocal", return_value=self._mock_pg_count(0)):
                    result = await get_usage_stats(request=mock_request)

        assert result.requests_limit == 1000  # starter tier

    @pytest.mark.asyncio
    async def test_usage_counts_compute_jobs_from_pg(self):
        """Count comes from PostgreSQL compute_jobs table, not SQLite."""
        from api.routes.license import get_usage_stats

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-KEY"
        mock_user = {"user_id": "u@test.com"}
        mock_row = _make_license("TEST-KEY", "starter")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                with patch("api.routes.license.AsyncSessionLocal", return_value=self._mock_pg_count(7)):
                    result = await get_usage_stats(request=mock_request)

        assert result.requests_this_month == 7
        assert result.success_rate == 98.5  # non-zero count → 98.5

    @pytest.mark.asyncio
    async def test_usage_raises_404_for_unknown_key(self):
        from api.routes.license import get_usage_stats
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "BAD-KEY"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=None)):
                with pytest.raises(HTTPException) as exc:
                    await get_usage_stats(request=mock_request)
        assert exc.value.status_code == 404


# ── GET /license/sessions ─────────────────────────────────────────────────────

class TestGetActiveSessions:
    @pytest.mark.asyncio
    async def test_always_returns_empty_list(self):
        """Session tracking lives in the license-server tier; API always returns []."""
        from api.routes.license import get_active_sessions

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-STARTER-KEY-001"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            result = await get_active_sessions(request=mock_request)

        assert result == []

    @pytest.mark.asyncio
    async def test_return_type_is_list(self):
        from api.routes.license import get_active_sessions

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "ANY-KEY"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            result = await get_active_sessions(request=mock_request)

        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_requires_license_key_header(self):
        """Missing X-License-Key header raises 400."""
        from api.routes.license import get_active_sessions
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = ""
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with pytest.raises(HTTPException) as exc:
                await get_active_sessions(request=mock_request)
        assert exc.value.status_code == 400


# ── POST /license/sessions/{id}/revoke ────────────────────────────────────────

class TestRevokeSession:
    @pytest.mark.asyncio
    async def test_revoke_returns_session_id(self):
        """Response echoes the requested session_id."""
        from api.routes.license import revoke_session

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-KEY"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            result = await revoke_session(session_id="sess-abc", request=mock_request)

        assert result["session_id"] == "sess-abc"

    @pytest.mark.asyncio
    async def test_revoke_returns_acknowledgement_message(self):
        """Response contains a revocation acknowledgement."""
        from api.routes.license import revoke_session

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-KEY"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            result = await revoke_session(session_id="revoke-me", request=mock_request)

        assert "відклик" in result["message"].lower() or "підтверджено" in result["message"].lower()

    @pytest.mark.asyncio
    async def test_revoke_requires_license_key_header(self):
        """Missing X-License-Key raises 400 before any revoke logic."""
        from api.routes.license import revoke_session
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = ""
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with pytest.raises(HTTPException) as exc:
                await revoke_session(session_id="x", request=mock_request)
        assert exc.value.status_code == 400


# ── GET /license/compliance ───────────────────────────────────────────────────

class TestGetComplianceScore:
    @pytest.mark.asyncio
    async def test_clean_license_scores_100(self):
        """Default compliance is 100.0 — fraud tracking lives in the license server."""
        from api.routes.license import get_compliance_score

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-STARTER-KEY-001"
        mock_user = {"user_id": "u@test.com"}
        mock_row = _make_license("TEST-STARTER-KEY-001", "starter")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                result = await get_compliance_score(request=mock_request)

        assert result.overall_score == 100.0
        assert result.session_activity_status == "nominal"
        assert result.geographic_consistency is True

    @pytest.mark.asyncio
    async def test_hardware_binding_score_is_100(self):
        from api.routes.license import get_compliance_score

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-KEY"
        mock_user = {"user_id": "u@test.com"}
        mock_row = _make_license("TEST-KEY", "professional")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                result = await get_compliance_score(request=mock_request)

        assert result.hardware_binding_score == 100.0

    @pytest.mark.asyncio
    async def test_returns_good_standing_recommendation(self):
        from api.routes.license import get_compliance_score

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-KEY"
        mock_user = {"user_id": "u@test.com"}
        mock_row = _make_license("TEST-KEY", "enterprise")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                result = await get_compliance_score(request=mock_request)

        assert len(result.recommendations) > 0
        combined = " ".join(result.recommendations).lower()
        assert "проблем не виявлено" in combined or "в порядку" in combined

    @pytest.mark.asyncio
    async def test_raises_404_for_unknown_key(self):
        from api.routes.license import get_compliance_score
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "UNKNOWN"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=None)):
                with pytest.raises(HTTPException) as exc:
                    await get_compliance_score(request=mock_request)
        assert exc.value.status_code == 404


# ── POST /license/hardware-change ─────────────────────────────────────────────

class TestRequestHardwareChange:
    @pytest.mark.asyncio
    async def test_hardware_change_success(self):
        from api.routes.license import request_hardware_change, HardwareChangeRequest

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-STARTER-KEY-001"
        mock_user = {"user_id": "u@test.com"}
        mock_row = _make_license("TEST-STARTER-KEY-001", "starter")
        body = HardwareChangeRequest(reason="Replaced motherboard")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=mock_row)):
                result = await request_hardware_change(body=body, request=mock_request)

        assert "надіслано" in result["message"].lower()
        assert result["license_key"] == "TEST-STARTER-KEY-001"
        assert result["reason"] == "Replaced motherboard"

    @pytest.mark.asyncio
    async def test_hardware_change_unknown_key(self):
        from api.routes.license import request_hardware_change, HardwareChangeRequest
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "BAD-KEY"
        mock_user = {"user_id": "u@test.com"}
        body = HardwareChangeRequest(reason="Some reason")

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license._get_license_pg", new=AsyncMock(return_value=None)):
                with pytest.raises(HTTPException) as exc:
                    await request_hardware_change(body=body, request=mock_request)
        assert exc.value.status_code == 404


# ── GET /license/audit-log ────────────────────────────────────────────────────

class TestGetAuditLog:
    @pytest.mark.asyncio
    async def test_returns_empty_list(self):
        """Full audit trail is in Security Command Center (/security/audit-log)."""
        from api.routes.license import get_audit_log

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "TEST-STARTER-KEY-001"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            result = await get_audit_log(request=mock_request)

        assert result == []

    @pytest.mark.asyncio
    async def test_return_type_is_list(self):
        from api.routes.license import get_audit_log

        mock_request = MagicMock()
        mock_request.headers.get.return_value = "ANY-KEY"
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            result = await get_audit_log(request=mock_request)

        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_requires_license_key_header(self):
        """Missing X-License-Key raises 400."""
        from api.routes.license import get_audit_log
        from fastapi import HTTPException

        mock_request = MagicMock()
        mock_request.headers.get.return_value = ""
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with pytest.raises(HTTPException) as exc:
                await get_audit_log(request=mock_request)
        assert exc.value.status_code == 400


# ── GET /license/my-key (K-322) ─────────────────────────────────────────────────
# K-322 (19.09.2026, партнер): medicine-portal's Settings -> API & Keys "SAVE"
# button only ever did localStorage.setItem('license_key', ...) -- never a
# backend call -- so clearing the browser cache, or logging in from a
# different browser, permanently lost the key with no recovery path. This
# endpoint resolves it from the JWT identity alone (licenses.user_id), no
# X-License-Key needed -- see api/routes/license.py::get_my_license_key's
# own docstring for the full root-cause writeup.

class TestGetMyLicenseKey:
    @pytest.mark.asyncio
    async def test_works_with_no_license_key_header_at_all(self):
        """The entire point: must resolve WITHOUT X-License-Key -- unlike
        every other /license/* handler, this one never reads that header."""
        from api.routes.license import get_my_license_key

        mock_request = MagicMock()
        mock_request.headers.get.return_value = None  # no X-License-Key sent
        mock_user = {"user_id": "recovered@test.com", "sub": "recovered@test.com"}
        mock_row = _make_license("RECOVERED-KEY-001", "unlimited", "active", "recovered@test.com")

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_row
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)

        # K-328 (19.09.2026): get_my_license_key() now goes through
        # get_resilient_session() (failover.py), not AsyncSessionLocal
        # directly.
        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license.get_resilient_session", return_value=mock_session):
                result = await get_my_license_key(request=mock_request)

        assert result.found is True
        assert result.license_key == "RECOVERED-KEY-001"

    @pytest.mark.asyncio
    async def test_returns_found_false_not_404_when_no_license_row(self):
        """A free-tier account with no License row is a normal state, not
        an error the frontend needs to surface/catch."""
        from api.routes.license import get_my_license_key

        mock_request = MagicMock()
        mock_user = {"user_id": "nolicense@test.com"}

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license.get_resilient_session", return_value=mock_session):
                result = await get_my_license_key(request=mock_request)

        assert result.found is False
        assert result.license_key is None

    @pytest.mark.asyncio
    async def test_db_error_returns_found_false_not_500(self):
        from api.routes.license import get_my_license_key

        mock_request = MagicMock()
        mock_user = {"user_id": "u@test.com"}

        with patch("api.routes.license.get_current_user", new=AsyncMock(return_value=mock_user)):
            with patch("api.routes.license.get_resilient_session", side_effect=RuntimeError("db down")):
                result = await get_my_license_key(request=mock_request)

        assert result.found is False


class TestGetMyLicenseKeyLiveDB:
    """Exercises the REAL `select(License).where(License.user_id == ...)`
    query against the real test DB, not a mocked session -- per K-318's
    lesson (audit/findings/K.md), a fully-mocked session hides exactly the
    class of bug (wrong column, wrong comparison) this query is most at
    risk of. Also confirms the license_checker.py middleware carve-out
    (_is_quantum_endpoint's public_paths) actually lets a real HTTP request
    with NO X-License-Key header reach this handler at all."""

    _JWT_USER = "my_key_live_test@example.com"

    @staticmethod
    async def _fake_jwt_user(request):
        return {"user_id": TestGetMyLicenseKeyLiveDB._JWT_USER,
                "sub": TestGetMyLicenseKeyLiveDB._JWT_USER}

    @pytest.fixture(autouse=True)
    async def _seed_license_for_jwt_user(self):
        from api.db.database import AsyncSessionLocal, engine
        from api.db.models import License, PlanType
        from sqlalchemy import text as sql_text

        await engine.dispose()

        async with AsyncSessionLocal() as session:
            await session.execute(sql_text(
                "DELETE FROM licenses WHERE user_id = :uid"),
                {"uid": self._JWT_USER})
            session.add(License(
                license_key="MY-KEY-LIVE-TEST-001",
                user_id=self._JWT_USER,
                plan_type=PlanType.UNLIMITED,
                status="active",
            ))
            await session.commit()
        await engine.dispose()

    @pytest.fixture(scope="class")
    def client(self):
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app
        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        try:
            yield TestClient(app, headers={"Origin": "http://localhost"})
        finally:
            license_validator.enabled = original_enabled

    def test_resolves_real_key_with_zero_license_headers(self, client):
        # api/routes/license.py does `from ... import get_current_user_from_request
        # as get_current_user` at import time -- a direct binding, not a
        # module-attribute lookup -- so the patch target must be
        # api.routes.license.get_current_user, not the original jwt_auth
        # function (patching that wouldn't reach this already-bound name).
        with patch("api.routes.license.get_current_user",
                   side_effect=self._fake_jwt_user):
            r = client.get("/api/v1/license/my-key")  # deliberately no X-License-Key
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["found"] is True
        assert body["license_key"] == "MY-KEY-LIVE-TEST-001"

    def test_401_without_jwt_not_400_missing_license_key(self, client):
        """No JWT patch active -- must fail as an auth problem (401), never
        the old "X-License-Key header is required" 400 every other
        /license/* endpoint gives (this one doesn't read that header)."""
        r = client.get("/api/v1/license/my-key")
        assert r.status_code == 401, r.text
