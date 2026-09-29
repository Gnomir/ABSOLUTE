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

_TEST_USER_ID = "partner_user_1"


def _clear_partner_apps() -> None:
    """K-442 (30.09.2026): applications now live in a real DB table
    (developer_partner_applications), not the removed _PARTNER_APPS dict
    -- delete all rows to give each test the same clean-slate isolation
    the old dict.clear() provided.

    Uses a plain sync psycopg2 connection (mirroring api/middleware/
    jwt_auth.py::_pg_connect()'s exact pattern) rather than the async
    AsyncSessionLocal engine: an asyncio.run() call here would spin up a
    brand-new event loop independent of the one TestClient's ASGI
    lifespan already bound the async connection pool to, corrupting it
    ("Future ... attached to a different loop") -- live-reproduced while
    writing this fix. Sync psycopg2 has no event loop to collide with."""
    import os
    password = os.environ.get("DB_PASSWORD", "")
    if not password:
        return  # SQLite dev fallback -- table is fresh per test DB file anyway
    import psycopg2
    conn = psycopg2.connect(
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ.get("DB_NAME", "absolute"),
        user=os.environ.get("DB_USER", "absolute"),
        password=password,
        connect_timeout=5,
    )
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM developer_partner_applications")
        conn.commit()
    finally:
        conn.close()


def _as_user(app, user_id: str = _TEST_USER_ID) -> None:
    from api.middleware.jwt_auth import get_current_user
    app.dependency_overrides[get_current_user] = lambda u=user_id: {"user_id": u, "sub": u, "role": "user"}


def _as_admin(app) -> None:
    from api.middleware.jwt_auth import get_current_user
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "admin_user", "sub": "admin_user", "role": "admin"}


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture()
def client():
    """K-442 (30.09.2026): a single shared app/TestClient for the whole
    test, with the caller's identity swapped via _as_user()/_as_admin()
    as needed -- NOT two separate create_app() instances (the previous
    authed_client/admin_client pair). Once the partner endpoints started
    doing real async DB I/O (they used to be a pure in-memory dict), two
    independent create_app() calls used inside the same test corrupted
    api/db/database.py's module-level singleton AsyncEngine's connection
    pool ("got Future ... attached to a different loop") -- each
    TestClient's ASGI lifespan binds that already-created engine to its
    own event loop, and a second TestClient in the same test binds it
    again to a DIFFERENT loop. Not a production concern (one gunicorn
    worker = one app = one loop, always) -- purely a same-process,
    multi-app test artifact, live-reproduced while writing this fix."""
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    _as_user(_app)
    with TestClient(_app, raise_server_exceptions=False) as c:
        _clear_partner_apps()
        yield c
    _app.dependency_overrides.clear()
    _clear_partner_apps()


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
    def test_status_404_when_no_application(self, client):
        resp = client.get("/api/v1/developer/partners/status")
        assert resp.status_code == 404

    def test_apply_creates_application(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app())
        assert resp.status_code == 201

    def test_apply_initial_status_is_pending(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app())
        assert resp.json()["status"] == "pending"

    def test_apply_appears_in_status(self, client):
        client.post("/api/v1/developer/partners/apply", json=_valid_app())
        resp = client.get("/api/v1/developer/partners/status")
        assert resp.status_code == 200
        assert resp.json()["partner_tier"] == "integration"

    def test_apply_has_required_fields(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app())
        data = resp.json()
        required = {"id", "partner_tier", "company_name", "website", "use_case",
                    "status", "benefits", "rev_share_pct", "created_at"}
        assert required <= set(data.keys())


# ── 6–13: Validation ─────────────────────────────────────────────────────────

class TestPartnerValidation:
    def test_duplicate_pending_returns_409(self, client):
        client.post("/api/v1/developer/partners/apply", json=_valid_app())
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app())
        assert resp.status_code == 409

    def test_invalid_tier_returns_422(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(partner_tier="gold"))
        assert resp.status_code == 422

    def test_company_name_too_short_returns_422(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(company_name="X"))
        assert resp.status_code == 422

    def test_website_non_https_returns_422(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(website="ftp://acmelabs.com"))
        assert resp.status_code == 422

    def test_use_case_too_short_returns_422(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(use_case="too short"))
        assert resp.status_code == 422

    def test_negative_calls_returns_422(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(estimated_monthly_calls=-1))
        assert resp.status_code == 422

    def test_oem_tier_succeeds(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(partner_tier="oem"))
        assert resp.status_code == 201
        assert resp.json()["rev_share_pct"] == 30

    def test_solution_tier_rev_share_is_25(self, client):
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(partner_tier="solution"))
        assert resp.json()["rev_share_pct"] == 25


# ── 14: Re-apply after rejection ─────────────────────────────────────────────

class TestPartnerReapply:
    def test_reapply_after_rejection_allowed(self, client):
        client.post("/api/v1/developer/partners/apply", json=_valid_app())
        _as_admin(client.app)
        client.put(f"/api/v1/developer/partners/{_TEST_USER_ID}/review",
                  json={"action": "reject", "reason": "Insufficient use case detail"})
        _as_user(client.app)
        resp = client.post("/api/v1/developer/partners/apply", json=_valid_app(company_name="Acme Labs v2"))
        assert resp.status_code == 201


# ── 15–20: Admin endpoints ────────────────────────────────────────────────────

class TestPartnerAdmin:
    def test_admin_list_all(self, client):
        client.post("/api/v1/developer/partners/apply", json=_valid_app())
        _as_admin(client.app)
        resp = client.get("/api/v1/developer/partners")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert len(data["applications"]) == 1

    def test_non_admin_list_returns_403(self, client):
        resp = client.get("/api/v1/developer/partners")
        assert resp.status_code == 403

    def test_admin_approve_sets_status(self, client):
        client.post("/api/v1/developer/partners/apply", json=_valid_app())
        _as_admin(client.app)
        resp = client.put(f"/api/v1/developer/partners/{_TEST_USER_ID}/review",
                          json={"action": "approve", "reason": ""})
        assert resp.status_code == 200
        assert resp.json()["status"] == "approved"

    def test_admin_reject_sets_status_and_reason(self, client):
        client.post("/api/v1/developer/partners/apply", json=_valid_app())
        _as_admin(client.app)
        resp = client.put(f"/api/v1/developer/partners/{_TEST_USER_ID}/review",
                          json={"action": "reject", "reason": "Too early stage"})
        assert resp.json()["status"] == "rejected"
        assert resp.json()["review_reason"] == "Too early stage"

    def test_admin_review_unknown_user_404(self, client):
        _as_admin(client.app)
        resp = client.put("/api/v1/developer/partners/nonexistent/review",
                          json={"action": "approve", "reason": ""})
        assert resp.status_code == 404

    def test_non_admin_review_returns_403(self, client):
        resp = client.put(f"/api/v1/developer/partners/{_TEST_USER_ID}/review",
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
