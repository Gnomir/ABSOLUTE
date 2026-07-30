"""
Unit tests — Open AQOE Developer Platform: Partner Program

Tests:
  1.  GET /developer/partners/status — 404 when no application
  2.  POST /developer/partners/apply — creates application, returns 201
  3.  POST — created application has status "pending"
  4.  POST — application appears in status endpoint
  5.  POST — application has all required fields
  6.  POST — duplicate application → 409
  7.  POST — invalid partner_tier → 422
  8.  POST — company_name too short → 422
  9.  POST — website not http(s) → 422
  10. POST — use_case too short → 422
  11. POST — estimated_monthly_calls negative → 422
  12. POST — OEM tier succeeds
  13. POST — solution tier has 25% rev share
  14. DELETE after rejection allows re-apply (409 only for pending/approved)
  15. GET /developer/partners (admin) — lists all applications
  16. GET /developer/partners (non-admin) — 403
  17. PUT /developer/partners/{uid}/review approve — status becomes approved
  18. PUT /developer/partners/{uid}/review reject — status becomes rejected + reason
  19. PUT review — unknown user_id → 404
  20. PUT review (non-admin) — 403
  21. GET /developer/partners/status — auth required
  22. POST /developer/partners/apply — auth required
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture()
def authed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    import api.routes.developer as dev_mod
    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: {"user_id": "partner_user_1", "sub": "partner_user_1", "role": "user"}
    with TestClient(_app, raise_server_exceptions=False) as client:
        dev_mod._PARTNER_APPS.clear()
        yield client
    _app.dependency_overrides.clear()
    dev_mod._PARTNER_APPS.clear()


@pytest.fixture()
def admin_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user
    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: {"user_id": "admin_user", "sub": "admin_user", "role": "admin"}
    with TestClient(_app, raise_server_exceptions=False) as client:
        yield client
    _app.dependency_overrides.clear()


@pytest.fixture()
def app_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as client:
        yield client


def _valid_app(**kwargs):
    base = {
        "partner_tier": "integration",
        "company_name": "Acme Labs",
        "website": "https://acmelabs.com",
        "use_case": "We build drug discovery pipelines using AQOE O(1) screening.",
        "estimated_monthly_calls": 50000,
    }
    base.update(kwargs)
    return base


# ── 1–5: Basic CRUD ──────────────────────────────────────────────────────────

class TestPartnerBasic:
    def test_status_404_when_no_application(self, authed_client):
        resp = authed_client.get("/api/v1/developer/partners/status")
        assert resp.status_code == 404

    def test_apply_creates_application(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        assert resp.status_code == 201

    def test_apply_initial_status_is_pending(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        assert resp.json()["status"] == "pending"

    def test_apply_appears_in_status(self, authed_client):
        authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        resp = authed_client.get("/api/v1/developer/partners/status")
        assert resp.status_code == 200
        assert resp.json()["partner_tier"] == "integration"

    def test_apply_has_required_fields(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        data = resp.json()
        required = {"id", "partner_tier", "company_name", "website", "use_case",
                    "status", "benefits", "rev_share_pct", "created_at"}
        assert required <= set(data.keys())


# ── 6–13: Validation ─────────────────────────────────────────────────────────

class TestPartnerValidation:
    def test_duplicate_pending_returns_409(self, authed_client):
        authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        assert resp.status_code == 409

    def test_invalid_tier_returns_422(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(partner_tier="gold"))
        assert resp.status_code == 422

    def test_company_name_too_short_returns_422(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(company_name="X"))
        assert resp.status_code == 422

    def test_website_non_https_returns_422(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(website="ftp://acmelabs.com"))
        assert resp.status_code == 422

    def test_use_case_too_short_returns_422(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(use_case="too short"))
        assert resp.status_code == 422

    def test_negative_calls_returns_422(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(estimated_monthly_calls=-1))
        assert resp.status_code == 422

    def test_oem_tier_succeeds(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(partner_tier="oem"))
        assert resp.status_code == 201
        assert resp.json()["rev_share_pct"] == 30

    def test_solution_tier_rev_share_is_25(self, authed_client):
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(partner_tier="solution"))
        assert resp.json()["rev_share_pct"] == 25


# ── 14: Re-apply after rejection ─────────────────────────────────────────────

class TestPartnerReapply:
    def test_reapply_after_rejection_allowed(self, authed_client, admin_client):
        import api.routes.developer as dev_mod
        dev_mod._PARTNER_APPS.clear()
        authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        admin_client.put("/api/v1/developer/partners/partner_user_1/review",
                         json={"action": "reject", "reason": "Insufficient use case detail"})
        resp = authed_client.post("/api/v1/developer/partners/apply", json=_valid_app(company_name="Acme Labs v2"))
        assert resp.status_code == 201


# ── 15–20: Admin endpoints ────────────────────────────────────────────────────

class TestPartnerAdmin:
    def test_admin_list_all(self, authed_client, admin_client):
        import api.routes.developer as dev_mod
        dev_mod._PARTNER_APPS.clear()
        authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        resp = admin_client.get("/api/v1/developer/partners")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert len(data["applications"]) == 1

    def test_non_admin_list_returns_403(self, authed_client):
        resp = authed_client.get("/api/v1/developer/partners")
        assert resp.status_code == 403

    def test_admin_approve_sets_status(self, authed_client, admin_client):
        import api.routes.developer as dev_mod
        dev_mod._PARTNER_APPS.clear()
        authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        resp = admin_client.put("/api/v1/developer/partners/partner_user_1/review",
                                json={"action": "approve", "reason": ""})
        assert resp.status_code == 200
        assert resp.json()["status"] == "approved"

    def test_admin_reject_sets_status_and_reason(self, authed_client, admin_client):
        import api.routes.developer as dev_mod
        dev_mod._PARTNER_APPS.clear()
        authed_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        resp = admin_client.put("/api/v1/developer/partners/partner_user_1/review",
                                json={"action": "reject", "reason": "Too early stage"})
        assert resp.json()["status"] == "rejected"
        assert resp.json()["review_reason"] == "Too early stage"

    def test_admin_review_unknown_user_404(self, admin_client):
        resp = admin_client.put("/api/v1/developer/partners/nonexistent/review",
                                json={"action": "approve", "reason": ""})
        assert resp.status_code == 404

    def test_non_admin_review_returns_403(self, authed_client):
        resp = authed_client.put("/api/v1/developer/partners/partner_user_1/review",
                                 json={"action": "approve", "reason": ""})
        assert resp.status_code == 403


# ── 21–22: Auth ───────────────────────────────────────────────────────────────

class TestPartnerAuth:
    def test_status_requires_auth(self, app_client):
        resp = app_client.get("/api/v1/developer/partners/status")
        assert resp.status_code in (401, 403)

    def test_apply_requires_auth(self, app_client):
        resp = app_client.post("/api/v1/developer/partners/apply", json=_valid_app())
        assert resp.status_code in (401, 403)
