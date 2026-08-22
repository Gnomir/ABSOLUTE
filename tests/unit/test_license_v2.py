# -*- coding: utf-8 -*-
"""
Tests for api/utils/license_v2.py — INT-04 unified license model.

Covers:
- LicenseV2.from_state() — building from request.state.license
- Tier defaults for all 4 tiers
- check_and_consume_verify_credit() — Redis atomic decrement
- check_and_consume_chip_slot() — chip tier enforcement
- get_verify_quota() — quota status
- _check_verify_credits() in synergy.py — HTTP 429 on exhaustion
"""

import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "false")  # allow 429 test


# ── LicenseV2.from_state ─────────────────────────────────────────────────────

class TestLicenseV2FromState:
    def _build(self, tier="starter", **kw):
        from api.utils.license_v2 import LicenseV2
        base = {"tier": tier, "valid": True, "source": "sqlite"}
        base.update(kw)
        return LicenseV2.from_state(base)

    def test_starter_defaults(self):
        lic = self._build("starter")
        assert lic.max_qubits == 20_000
        assert lic.verify_credits == 100
        assert lic.max_n_elements == 1_000_000
        assert lic.coalition_tier == "none"
        assert lic.chip_slots == 0
        assert lic.tier_allowed == []
        assert lic.sovereign_mode is False

    def test_professional_defaults(self):
        lic = self._build("professional")
        assert lic.max_qubits == 200_000
        assert lic.verify_credits == 1_000
        assert lic.coalition_tier == "basic"
        assert lic.chip_slots == 5
        assert "A" in lic.tier_allowed

    def test_enterprise_defaults(self):
        lic = self._build("enterprise")
        assert lic.verify_credits == 10_000
        assert lic.coalition_tier == "specnaz"
        assert lic.chip_slots == 50
        assert lic.sovereign_mode is False

    def test_unlimited_defaults(self):
        lic = self._build("unlimited")
        assert lic.verify_credits == -1
        assert lic.chip_slots == -1
        assert lic.max_qubits == 1_000_000_000_000_000_000
        assert lic.sovereign_mode is True
        assert lic.coalition_tier == "specnaz"

    def test_custom_verify_credits_override(self):
        lic = self._build("starter", verify_credits=500)
        assert lic.verify_credits == 500

    def test_custom_chip_slots_override(self):
        lic = self._build("professional", chip_slots=20)
        assert lic.chip_slots == 20

    def test_unknown_tier_uses_starter_defaults(self):
        lic = self._build("nonexistent_tier")
        assert lic.verify_credits == 100
        assert lic.chip_slots == 0

    def test_null_db_columns_fall_back_to_tier_defaults(self):
        """2026-08-22 regression: the `licenses` table has no NOT NULL/
        DEFAULT on verify_credits/max_n_elements/coalition_tier/chip_slots
        -- confirmed live via psql that UNLIMITED-TEST-KEY-DEV's row has
        all four NULL, not absent. dict.get(key, default) only falls back
        when the KEY is absent, not when it's present with value None, so
        the old code returned None for all four here -- which then crashed
        check_and_consume_verify_credit()'s `license.verify_credits - 1`
        with "unsupported operand type(s) for -: 'NoneType' and 'int'" on
        every real call to a synergy endpoint. The tests above never catch
        this because they build dicts with the key simply absent, not
        present-with-None, which is the real shape a NULL DB column
        produces once loaded into a dict."""
        lic = self._build(
            "unlimited", verify_credits=None, max_n_elements=None,
            coalition_tier=None, chip_slots=None)
        assert lic.verify_credits == -1
        assert lic.max_n_elements == -1
        assert lic.coalition_tier == "specnaz"
        assert lic.chip_slots == -1

    def test_is_unlimited(self):
        from api.utils.license_v2 import LicenseV2
        lic = LicenseV2.from_state(
            {"tier": "unlimited", "valid": True, "source": "x"})
        assert lic.is_unlimited("verify_credits") is True
        assert lic.is_unlimited("chip_slots") is True

    def test_to_dict_has_all_fields(self):
        lic = self._build("starter")
        d = lic.to_dict()
        for key in ("tier", "verify_credits", "max_n_elements", "coalition_tier",
                    "chip_slots", "tier_allowed", "sovereign_mode"):
            assert key in d, f"missing {key}"


# ── check_and_consume_verify_credit ──────────────────────────────────────────

class TestCheckAndConsumeVerifyCredit:
    def _make_lic(self, tier="starter", credits=50):
        from api.utils.license_v2 import LicenseV2
        return LicenseV2.from_state({"tier": tier, "valid": True,
                                     "source": "test", "verify_credits": credits})

    @pytest.mark.asyncio
    async def test_unlimited_always_allowed(self):
        from api.utils.license_v2 import check_and_consume_verify_credit
        lic = self._make_lic("unlimited", -1)
        lic.verify_credits = -1
        allowed, remaining = await check_and_consume_verify_credit("key-u", lic)
        assert allowed is True
        assert remaining == -1

    @pytest.mark.asyncio
    async def test_zero_credits_denied(self):
        from api.utils.license_v2 import check_and_consume_verify_credit
        lic = self._make_lic(credits=0)
        allowed, remaining = await check_and_consume_verify_credit("key-zero", lic)
        assert allowed is False
        assert remaining == 0

    @pytest.mark.asyncio
    async def test_redis_decrement_success(self):
        from api.utils.license_v2 import check_and_consume_verify_credit

        mock_redis = MagicMock()
        mock_redis.get.return_value = "10"
        mock_redis.decrby.return_value = 9

        with patch("api.utils.license_v2._get_redis", return_value=mock_redis):
            lic = self._make_lic(credits=10)
            allowed, remaining = await check_and_consume_verify_credit("key-r", lic)

        assert allowed is True
        assert remaining == 9
        mock_redis.decrby.assert_called_once_with(
            pytest.approx(mock_redis.decrby.call_args[0][0]), 1
        )

    @pytest.mark.asyncio
    async def test_redis_decrement_goes_negative_denied(self):
        from api.utils.license_v2 import check_and_consume_verify_credit

        mock_redis = MagicMock()
        mock_redis.get.return_value = "1"
        mock_redis.decrby.return_value = -1  # gone negative
        mock_redis.incrby.return_value = 0

        with patch("api.utils.license_v2._get_redis", return_value=mock_redis):
            lic = self._make_lic(credits=1)
            allowed, remaining = await check_and_consume_verify_credit("key-neg", lic)

        assert allowed is False
        assert remaining == 0
        mock_redis.incrby.assert_called_once()  # restored

    @pytest.mark.asyncio
    async def test_no_redis_fallback_allows(self):
        from api.utils.license_v2 import check_and_consume_verify_credit
        with patch("api.utils.license_v2._get_redis", return_value=None):
            lic = self._make_lic(credits=5)
            allowed, remaining = await check_and_consume_verify_credit("key-nored", lic)
        assert allowed is True

    @pytest.mark.asyncio
    async def test_redis_init_when_key_missing(self):
        """If Redis key doesn't exist, should initialize from license credits."""
        from api.utils.license_v2 import check_and_consume_verify_credit

        mock_redis = MagicMock()
        mock_redis.get.return_value = None  # key missing
        mock_redis.set.return_value = True
        mock_redis.decrby.return_value = 49

        with patch("api.utils.license_v2._get_redis", return_value=mock_redis):
            lic = self._make_lic(credits=50)
            allowed, remaining = await check_and_consume_verify_credit("key-init", lic)

        assert allowed is True
        mock_redis.set.assert_called_once()  # initialized


# ── check_and_consume_chip_slot ───────────────────────────────────────────────

class TestCheckAndConsumeChipSlot:
    def _make_lic(self, chip_slots=5, tier_allowed=None):
        from api.utils.license_v2 import LicenseV2
        base = {
            "tier": "professional", "valid": True, "source": "test",
            "chip_slots": chip_slots,
            "tier_allowed": tier_allowed or ["A"],
        }
        return LicenseV2.from_state(base)

    @pytest.mark.asyncio
    async def test_zero_slots_denied(self):
        from api.utils.license_v2 import check_and_consume_chip_slot
        lic = self._make_lic(chip_slots=0)
        allowed, remaining, reason = await check_and_consume_chip_slot("k", lic, "A")
        assert allowed is False
        assert "no_chip_slots" in reason

    @pytest.mark.asyncio
    async def test_tier_not_allowed(self):
        from api.utils.license_v2 import check_and_consume_chip_slot
        lic = self._make_lic(chip_slots=5, tier_allowed=["A"])
        allowed, remaining, reason = await check_and_consume_chip_slot("k", lic, "B")
        assert allowed is False
        assert "not_allowed" in reason

    @pytest.mark.asyncio
    async def test_unlimited_always_allowed(self):
        from api.utils.license_v2 import check_and_consume_chip_slot, LicenseV2
        lic = LicenseV2.from_state({"tier": "unlimited", "valid": True, "source": "x",
                                    "chip_slots": -1, "tier_allowed": ["A", "B", "C"]})
        allowed, remaining, reason = await check_and_consume_chip_slot("k-u", lic, "C")
        assert allowed is True
        assert remaining == -1

    @pytest.mark.asyncio
    async def test_redis_decrement_success(self):
        from api.utils.license_v2 import check_and_consume_chip_slot
        mock_redis = MagicMock()
        mock_redis.get.return_value = "5"
        mock_redis.decrby.return_value = 4

        with patch("api.utils.license_v2._get_redis", return_value=mock_redis):
            lic = self._make_lic(chip_slots=5)
            allowed, remaining, reason = await check_and_consume_chip_slot("k-cs", lic, "A")

        assert allowed is True
        assert remaining == 4


# ── get_verify_quota ──────────────────────────────────────────────────────────

class TestGetVerifyQuota:
    @pytest.mark.asyncio
    async def test_unlimited_returns_unlimited(self):
        from api.utils.license_v2 import get_verify_quota, LicenseV2
        lic = LicenseV2.from_state(
            {"tier": "unlimited", "valid": True, "source": "x"})
        quota = await get_verify_quota("key-u", lic)
        assert quota["unlimited"] is True
        assert quota["verify_credits_remaining"] == -1

    @pytest.mark.asyncio
    async def test_redis_value_returned(self):
        from api.utils.license_v2 import get_verify_quota, LicenseV2
        mock_redis = MagicMock()
        mock_redis.get.return_value = "42"

        with patch("api.utils.license_v2._get_redis", return_value=mock_redis):
            lic = LicenseV2.from_state({"tier": "starter", "valid": True,
                                        "source": "x", "verify_credits": 100})
            quota = await get_verify_quota("key-q", lic)

        assert quota["verify_credits_remaining"] == 42
        assert quota["source"] == "redis"

    @pytest.mark.asyncio
    async def test_no_redis_fallback_to_license(self):
        from api.utils.license_v2 import get_verify_quota, LicenseV2
        with patch("api.utils.license_v2._get_redis", return_value=None):
            lic = LicenseV2.from_state({"tier": "starter", "valid": True,
                                        "source": "x", "verify_credits": 77})
            quota = await get_verify_quota("key-nr", lic)

        assert quota["verify_credits_remaining"] == 77
        assert quota["source"] == "license_object"


# ── _check_verify_credits in synergy.py ───────────────────────────────────────

class TestCheckVerifyCreditsInSynergy:
    @pytest.mark.asyncio
    async def test_test_mode_bypasses_check(self):
        """TEST_MODE=true should bypass the credit check."""
        from api.routes.synergy import _check_verify_credits
        mock_req = MagicMock()
        mock_req.state = MagicMock()
        mock_req.state.license = {"tier": "starter", "valid": True, "source": "x",
                                  "verify_credits": 0}
        with patch.dict(os.environ, {"TEST_MODE": "true"}):
            # Should NOT raise HTTPException even with 0 credits
            await _check_verify_credits(mock_req, "test-key")

    @pytest.mark.asyncio
    async def test_unlimited_tier_no_check(self):
        from api.routes.synergy import _check_verify_credits
        mock_req = MagicMock()
        mock_req.state.license = {
            "tier": "unlimited", "valid": True, "source": "x"}

        with patch.dict(os.environ, {"TEST_MODE": "false"}):
            # Should NOT raise — unlimited tier skips Redis check
            await _check_verify_credits(mock_req, "key-unlim")

    @pytest.mark.asyncio
    async def test_exhausted_credits_raises_429(self):
        from api.routes.synergy import _check_verify_credits
        from fastapi import HTTPException

        mock_req = MagicMock()
        mock_req.state.license = {"tier": "starter", "valid": True, "source": "x",
                                  "verify_credits": 5}

        with patch.dict(os.environ, {"TEST_MODE": "false"}), \
            patch("api.utils.license_v2.check_and_consume_verify_credit",
                  new_callable=AsyncMock, return_value=(False, 0)):
            with pytest.raises(HTTPException) as exc_info:
                await _check_verify_credits(mock_req, "key-exh")

        assert exc_info.value.status_code == 429
        assert "verify_credits" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_available_credits_passes(self):
        from api.routes.synergy import _check_verify_credits

        mock_req = MagicMock()
        mock_req.state.license = {"tier": "starter", "valid": True, "source": "x",
                                  "verify_credits": 50}

        with patch.dict(os.environ, {"TEST_MODE": "false"}), \
            patch("api.utils.license_v2.check_and_consume_verify_credit",
                  new_callable=AsyncMock, return_value=(True, 49)):
            # Should NOT raise
            await _check_verify_credits(mock_req, "key-ok")
