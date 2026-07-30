"""
Unit tests — Open AQOE Developer Platform: Billing

Tests:
  1.  GET /developer/billing — returns 200
  2.  GET /developer/billing — requires auth
  3.  GET /developer/billing — has all required keys
  4.  GET /developer/billing — tier is valid
  5.  GET /developer/billing — tier_label is non-empty
  6.  GET /developer/billing — monthly_price_usd >= 0
  7.  GET /developer/billing — calls_this_month > 0
  8.  GET /developer/billing — calls_included > 0
  9.  GET /developer/billing — overage_rate_per_1k > 0
  10. GET /developer/billing — estimated_bill_usd >= monthly_price_usd
  11. GET /developer/billing — next_billing_date is present
  12. GET /developer/billing — invoices is a list
  13. GET /developer/billing — invoices have required fields
  14. GET /developer/billing — invoice status is valid
  15. GET /developer/billing — invoice amount_cents >= 0
  16. GET /developer/billing — payment_method is present
  17. GET /developer/billing — can_upgrade is bool
  18. GET /developer/billing — can_downgrade is bool
  19. GET /developer/billing — starter cannot downgrade
  20. _estimate_monthly_cost: within included → base price only
  21. _estimate_monthly_cost: overage → base + overage
  22. _estimate_monthly_cost: starter free tier
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

_USER_A = {"user_id": "billing_user_a", "sub": "billing_user_a", "role": "user"}
_USER_B = {"user_id": "billing_user_b", "sub": "billing_user_b", "role": "user"}


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _USER_A

    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


_VALID_TIERS    = {"starter", "professional", "enterprise"}
_VALID_STATUSES = {"paid", "pending", "overdue", "cancelled"}
_REQUIRED_KEYS  = {
    "tier", "tier_label", "monthly_price_usd",
    "calls_this_month", "calls_included", "overage_rate_per_1k",
    "estimated_bill_usd", "next_billing_date",
    "invoices", "payment_method", "can_upgrade", "can_downgrade",
}
_INVOICE_KEYS = {"id", "period", "amount_cents", "status", "issued"}


class TestBillingEndpoint:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/billing").status_code == 200

    def test_requires_auth(self, unauthed_client):
        r = unauthed_client.get("/api/v1/developer/billing")
        assert r.status_code in (401, 403)

    def test_has_required_keys(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert _REQUIRED_KEYS <= set(data.keys())

    def test_tier_valid(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["tier"] in _VALID_TIERS

    def test_tier_label_non_empty(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["tier_label"]

    def test_monthly_price_non_negative(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["monthly_price_usd"] >= 0.0

    def test_calls_this_month_positive(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["calls_this_month"] > 0

    def test_calls_included_positive(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["calls_included"] > 0

    def test_overage_rate_positive(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["overage_rate_per_1k"] > 0.0

    def test_estimated_bill_gte_base(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["estimated_bill_usd"] >= data["monthly_price_usd"]

    def test_next_billing_date_present(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["next_billing_date"]

    def test_invoices_is_list(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert isinstance(data["invoices"], list)

    def test_invoices_have_required_fields(self, client):
        data = client.get("/api/v1/developer/billing").json()
        for inv in data["invoices"]:
            assert _INVOICE_KEYS <= set(inv.keys())

    def test_invoice_status_valid(self, client):
        data = client.get("/api/v1/developer/billing").json()
        for inv in data["invoices"]:
            assert inv["status"] in _VALID_STATUSES

    def test_invoice_amount_cents_non_negative(self, client):
        data = client.get("/api/v1/developer/billing").json()
        for inv in data["invoices"]:
            assert inv["amount_cents"] >= 0

    def test_payment_method_present(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert data["payment_method"]

    def test_can_upgrade_is_bool(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert isinstance(data["can_upgrade"], bool)

    def test_can_downgrade_is_bool(self, client):
        data = client.get("/api/v1/developer/billing").json()
        assert isinstance(data["can_downgrade"], bool)

    def test_starter_cannot_downgrade(self, client):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.gateway import create_app
        from api.middleware.jwt_auth import get_current_user
        import api.routes.developer as dev_mod

        # Find a user_id that maps to starter tier
        for uid in [f"test_u_{i}" for i in range(50)]:
            if dev_mod._billing_tier_from_user(uid) == "starter":
                _app2 = create_app()
                _app2.dependency_overrides[get_current_user] = lambda u=uid: {"user_id": u, "sub": u, "role": "user"}
                with TestClient(_app2, raise_server_exceptions=False) as c2:
                    data = c2.get("/api/v1/developer/billing").json()
                    assert data["can_downgrade"] is False
                return
        pytest.skip("No starter-tier user_id found in test range")


class TestBillingHelpers:
    def test_within_included_no_overage(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _estimate_monthly_cost
        # professional: 1M included, $99 base
        cost = _estimate_monthly_cost("professional", 500_000)
        assert cost == 99.0

    def test_overage_adds_to_base(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _estimate_monthly_cost
        # professional: 1M included, $0.50 per 1K overage; 1001K calls → 1K overage → $0.50
        cost = _estimate_monthly_cost("professional", 1_001_000)
        assert abs(cost - 99.50) < 0.01

    def test_starter_free_tier(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _estimate_monthly_cost
        # starter: $0 base, 10K included — 5K calls → no overage
        cost = _estimate_monthly_cost("starter", 5_000)
        assert cost == 0.0
