"""
test_stripe_connect.py — Unit tests for Stripe Connect Partner Payout Pipeline
===============================================================================
Tests call route functions directly (bypassing HTTP/JWT), same pattern as
test_aqoe_marketplace.py.

Tests:
  TestStripeConnectRegistration  (7)  — link / overwrite / validation
  TestStripeConnectStatus        (6)  — connected/not-connected / fields
  TestStripeDisconnect           (4)  — unlink / 404 / reconnect
  TestAdminPayoutList            (5)  — admin only / fields
  TestAdminTriggerTransfer       (8)  — no-Stripe stub / with-Stripe / 404 / 409
  TestPartnerPayoutHistory       (5)  — empty / populated / totals

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import api.routes.stripe_connect as sc_module
from api.routes.stripe_connect import (
    stripe_connect_account,
    stripe_connect_status,
    stripe_connect_disconnect,
    partner_payout_history,
    admin_list_payouts,
    admin_trigger_transfer,
    StripeConnectRequest,
)

# ── Mock users ────────────────────────────────────────────────────────────────

_PARTNER = {"user_id": "partner_001", "role": "user"}
_PARTNER2 = {"user_id": "partner_002", "role": "user"}
_ADMIN   = {"user_id": "admin_001",   "role": "admin"}
_NOAUTH  = {"user_id": "noauth_user", "role": "user"}

VALID_ID = "acct_1TestStripeAccountXY"

# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _reset():
    sc_module._connect_accounts.clear()
    sc_module._transfer_log.clear()
    yield
    sc_module._connect_accounts.clear()
    sc_module._transfer_log.clear()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _connect(user=_PARTNER, account_id=VALID_ID):
    return stripe_connect_account(
        body=StripeConnectRequest(stripe_account_id=account_id),
        current_user=user,
    )


def _inject_payout(payout_id="pay_001", partner_id="partner_001",
                   amount_usd=75.0, status="pending"):
    from api.routes.aqoe_marketplace import _payout_requests  # type: ignore
    _payout_requests[payout_id] = {
        "payout_id":     payout_id,
        "partner_id":    partner_id,
        "amount_usd":    amount_usd,
        "payout_method": "stripe",
        "status":        status,
        "created_at":    "2026-06-09T00:00:00+00:00",
    }
    return payout_id


@pytest.fixture(autouse=True)
def _clear_marketplace():
    yield
    try:
        from api.routes.aqoe_marketplace import _payout_requests  # type: ignore
        keys = [k for k in _payout_requests if k.startswith("pay_test")]
        for k in keys:
            del _payout_requests[k]
    except ImportError:
        pass


# ── TestStripeConnectRegistration ─────────────────────────────────────────────

class TestStripeConnectRegistration:
    def test_returns_connected_true(self):
        result = _connect()
        assert result["connected"] is True

    def test_stripe_account_id_in_response(self):
        result = _connect()
        assert result["stripe_account_id"] == VALID_ID

    def test_payouts_enabled_true(self):
        result = _connect()
        assert result["payouts_enabled"] is True

    def test_non_acct_prefix_raises_validation_error(self):
        with pytest.raises(ValidationError):
            StripeConnectRequest(stripe_account_id="bad_id_no_prefix")

    def test_empty_account_id_raises_validation_error(self):
        with pytest.raises(ValidationError):
            StripeConnectRequest(stripe_account_id="")

    def test_reconnect_overwrites_existing(self):
        _connect(account_id=VALID_ID)
        new_id = "acct_2NewAccountZZ99999"
        _connect(account_id=new_id)
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["stripe_account_id"] == new_id

    def test_different_partners_stored_independently(self):
        _connect(user=_PARTNER,  account_id=VALID_ID)
        _connect(user=_PARTNER2, account_id="acct_PartnerTwoXXXXXXX")
        s1 = stripe_connect_status(current_user=_PARTNER)
        s2 = stripe_connect_status(current_user=_PARTNER2)
        assert s1["stripe_account_id"] != s2["stripe_account_id"]


# ── TestStripeConnectStatus ───────────────────────────────────────────────────

class TestStripeConnectStatus:
    def test_not_connected_returns_false(self):
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["connected"] is False

    def test_connected_returns_true(self):
        _connect()
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["connected"] is True

    def test_account_id_present_after_connect(self):
        _connect()
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["stripe_account_id"] == VALID_ID

    def test_transfers_count_zero_initially(self):
        _connect()
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["transfers_count"] == 0

    def test_total_transferred_zero_initially(self):
        _connect()
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["total_transferred_usd"] == 0.0

    def test_connected_at_present(self):
        _connect()
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["connected_at"] is not None


# ── TestStripeDisconnect ──────────────────────────────────────────────────────

class TestStripeDisconnect:
    def test_disconnect_returns_connected_false(self):
        _connect()
        result = stripe_connect_disconnect(current_user=_PARTNER)
        assert result["connected"] is False

    def test_status_false_after_disconnect(self):
        _connect()
        stripe_connect_disconnect(current_user=_PARTNER)
        status = stripe_connect_status(current_user=_PARTNER)
        assert status["connected"] is False

    def test_disconnect_not_connected_raises_404(self):
        with pytest.raises(HTTPException) as exc:
            stripe_connect_disconnect(current_user=_PARTNER)
        assert exc.value.status_code == 404

    def test_reconnect_after_disconnect_works(self):
        _connect()
        stripe_connect_disconnect(current_user=_PARTNER)
        result = _connect()
        assert result["connected"] is True


# ── TestAdminPayoutList ───────────────────────────────────────────────────────

class TestAdminPayoutList:
    def test_admin_can_list(self):
        result = admin_list_payouts(current_user=_ADMIN)
        assert "payouts" in result

    def test_non_admin_raises_403(self):
        with pytest.raises(HTTPException) as exc:
            admin_list_payouts(current_user=_PARTNER)
        assert exc.value.status_code == 403

    def test_response_has_total(self):
        result = admin_list_payouts(current_user=_ADMIN)
        assert "total" in result

    def test_total_is_int(self):
        result = admin_list_payouts(current_user=_ADMIN)
        assert isinstance(result["total"], int)

    def test_payouts_is_list(self):
        result = admin_list_payouts(current_user=_ADMIN)
        assert isinstance(result["payouts"], list)


# ── TestAdminTriggerTransfer ──────────────────────────────────────────────────

class TestAdminTriggerTransfer:
    def test_non_admin_raises_403(self):
        with pytest.raises(HTTPException) as exc:
            admin_trigger_transfer("fake_id", current_user=_PARTNER)
        assert exc.value.status_code == 403

    def test_unknown_payout_raises_404(self):
        with pytest.raises(HTTPException) as exc:
            admin_trigger_transfer("nonexistent_payout_zz", current_user=_ADMIN)
        assert exc.value.status_code == 404

    def test_no_stripe_account_returns_pending_transfer(self):
        pid = _inject_payout("pay_test_001", "partner_001", 75.0, "pending")
        result = admin_trigger_transfer(pid, current_user=_ADMIN)
        assert result["status"] == "pending_transfer"

    def test_with_stripe_account_returns_paid(self):
        _connect(user=_PARTNER, account_id=VALID_ID)
        pid = _inject_payout("pay_test_002", "partner_001", 100.0, "pending")
        result = admin_trigger_transfer(pid, current_user=_ADMIN)
        assert result["status"] == "paid"

    def test_transfer_has_integrity_hash_16_chars(self):
        pid = _inject_payout("pay_test_003", "partner_001", 60.0, "pending")
        result = admin_trigger_transfer(pid, current_user=_ADMIN)
        assert len(result["integrity_hash"]) == 16

    def test_transfer_recorded_in_log(self):
        pid = _inject_payout("pay_test_004", "partner_001", 55.0, "pending")
        admin_trigger_transfer(pid, current_user=_ADMIN)
        assert any(t["payout_id"] == pid for t in sc_module._transfer_log)

    def test_already_paid_raises_409(self):
        pid = _inject_payout("pay_test_005", "partner_001", 80.0, "paid")
        with pytest.raises(HTTPException) as exc:
            admin_trigger_transfer(pid, current_user=_ADMIN)
        assert exc.value.status_code == 409

    def test_result_has_all_required_fields(self):
        pid = _inject_payout("pay_test_006", "partner_001", 70.0, "pending")
        result = admin_trigger_transfer(pid, current_user=_ADMIN)
        for field in ("transfer_id", "payout_id", "partner_id",
                      "stripe_transfer_id", "amount_usd", "status",
                      "is_stub", "integrity_hash", "created_at"):
            assert field in result, f"Missing: {field}"


# ── TestPartnerPayoutHistory ──────────────────────────────────────────────────

class TestPartnerPayoutHistory:
    def test_empty_history_initially(self):
        result = partner_payout_history(current_user=_PARTNER)
        assert result["transfer_count"] == 0

    def test_history_has_required_keys(self):
        result = partner_payout_history(current_user=_PARTNER)
        for key in ("partner_id", "transfers", "total_paid_usd", "transfer_count"):
            assert key in result

    def test_total_paid_zero_initially(self):
        result = partner_payout_history(current_user=_PARTNER)
        assert result["total_paid_usd"] == 0.0

    def test_history_reflects_injected_transfer(self):
        sc_module._transfer_log.append({
            "transfer_id": "tr_history_01",
            "payout_id": "p_01",
            "partner_id": "partner_001",
            "stripe_transfer_id": "stub_xxx",
            "amount_usd": 90.0,
            "status": "paid",
            "is_stub": True,
            "integrity_hash": "abc1234567890abc",
            "created_at": "2026-06-09T00:00:00+00:00",
        })
        result = partner_payout_history(current_user=_PARTNER)
        assert result["transfer_count"] == 1
        assert result["total_paid_usd"] == 90.0

    def test_only_own_transfers_returned(self):
        sc_module._transfer_log.append({
            "transfer_id": "tr_other",
            "payout_id": "p_other",
            "partner_id": "partner_002",
            "stripe_transfer_id": "stub_yyy",
            "amount_usd": 50.0,
            "status": "paid",
            "is_stub": True,
            "integrity_hash": "def0123456789def",
            "created_at": "2026-06-09T00:00:00+00:00",
        })
        result = partner_payout_history(current_user=_PARTNER)
        assert result["transfer_count"] == 0
