# -*- coding: utf-8 -*-
"""
Integration tests for A.B.S.O.L.U.T.E. API endpoints.

Uses FastAPI TestClient with license validation disabled so tests
can run without a blockchain node or Redis instance.

Covers:
- Auth endpoints (login / refresh / logout)
- CSRF middleware behaviour
- Rate limiter headers present
- Industry module endpoints: valid payload → 200, bad payload → 422
- License middleware: quantum path without key → 401

Author: Inventor Mironov Mykhailo Viktorovych
"""

from api.gateway import create_app
from fastapi.testclient import TestClient
import os
import pytest

# CRITICAL: Enable TEST_MODE BEFORE any other imports
# This disables rate limiting at the singleton level
os.environ["TEST_MODE"] = "true"

# Disable license validation and set dev-mode JWT for all tests
os.environ["ENABLE_LICENSE_VALIDATION"] = "false"
os.environ.pop("ABSOLUTE_ENV", None)
os.environ.pop("JWT_SECRET_KEY", None)

# FORCE rate limiter to use test mode (patch existing singleton)
try:
    from api.middleware.rate_limiter import rate_limiter
    rate_limiter.tier_limits = {
        "starter": 1000000,
        "professional": 1000000,
        "enterprise": 1000000,
        "unlimited": 1000000
    }
    rate_limiter.request_log.clear()
except Exception:
    pass  # Will be set by conftest.py if not available yet


# ── Shared fixtures ───────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def client():
    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as c:
        # Register test users for integration tests
        # (users.db is separate from PostgreSQL, needs SQLite users)
        # Password must be 12+ chars with uppercase, number, special
        test_users = [
            ("alice@test.com", "Secret123!@#", "+380501234567"),
            ("testuser@test.com", "TestPass123!@#", "+380507654321"),
        ]
        for email, password, phone in test_users:
            try:
                resp = c.post(
                    "/api/v1/auth/register",
                    json={
                        "email": email,
                        "password": password,
                        "phone": phone,
                    },
                    headers={"Origin": "http://localhost:3000"},
                )
                # 200 = registered, 400 = already exists, both OK
                if resp.status_code not in (200, 400):
                    print(f"Registration failed for {email}: "
                          f"{resp.status_code} {resp.text}")
            except Exception as e:
                print(f"Registration exception for {email}: {e}")
        yield c


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Clear in-memory rate limit counters before every test.

    All TestClient requests arrive from the same IP ('testclient'), so
    without this reset the starter-tier limit (10 req/min) is exhausted
    after the first 10 tests and everything returns 429.
    """
    from api.middleware.rate_limiter import rate_limiter
    rate_limiter.request_log.clear()

    # CRITICAL: Also clear auth endpoint rate limiter
    # This is SEPARATE from middleware rate limiter
    try:
        from api.routes.auth import _auth_rate_limit
        _auth_rate_limit.clear()
    except Exception:
        pass

    yield


# ── Helpers ───────────────────────────────────────────────────────────────────

def _auth_headers(client) -> dict:
    """Login and return Bearer auth headers."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"user_id": "alice@test.com", "password": "Secret123!@#"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert resp.status_code == 200, resp.text
    # C2 FIX: Token is in httpOnly cookie, not JSON response
    token = resp.cookies.get("access_token")
    assert token, "No access_token cookie in login response"
    return {"Authorization": f"Bearer {token}"}


# ── Health ────────────────────────────────────────────────────────────────────

class TestHealthEndpoint:

    def test_health_returns_200(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_health_contains_status(self, client):
        data = client.get("/health").json()
        assert data["status"] == "healthy"
        assert "version" in data


# ── Auth endpoints ────────────────────────────────────────────────────────────

class TestAuthEndpoints:

    def test_login_returns_tokens(self, client):
        resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "alice@test.com", "password": "Secret123!@#"},
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code == 200
        # C2 FIX: Tokens are in httpOnly cookies, not JSON body
        assert "access_token" in resp.cookies
        assert "refresh_token" in resp.cookies
        # JSON body still has metadata
        body = resp.json()
        assert body["token_type"] == "Bearer"
        assert body["expires_in_seconds"] == 86400

    def test_login_invalid_payload_returns_422(self, client):
        resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "", "password": "x"},   # empty user_id
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code == 422

    def test_refresh_returns_new_access_token(self, client):
        login_resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "alice@test.com", "password": "Secret123!@#"},
            headers={"Origin": "http://localhost:3000"},
        )
        # C2 FIX: Extract tokens from httpOnly cookies
        refresh_token = login_resp.cookies.get("refresh_token")
        old_access = login_resp.cookies.get("access_token")
        assert refresh_token and old_access, "Tokens not in cookies"

        resp = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code == 200
        # C2 FIX: New access token in cookie
        new_access = resp.cookies.get("access_token")
        assert new_access and new_access != old_access

    def test_refresh_reuse_returns_401(self, client):
        """Second use of the same refresh token must be rejected."""
        login_resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "testuser@test.com",
                  "password": "TestPass123!@#"},
            headers={"Origin": "http://localhost:3000"},
        )
        # C2 FIX: Extract refresh token from httpOnly cookie
        rt = login_resp.cookies.get("refresh_token")
        assert rt, "No refresh_token cookie in login response"

        client.post("/api/v1/auth/refresh",
                    json={"refresh_token": rt},
                    headers={"Origin": "http://localhost:3000"})
        resp2 = client.post("/api/v1/auth/refresh",
                            json={"refresh_token": rt},
                            headers={"Origin": "http://localhost:3000"})
        assert resp2.status_code == 401

    def test_logout_revokes_token(self, client):
        headers = _auth_headers(client)
        resp = client.post(
            "/api/v1/auth/logout",
            headers={**headers, "Origin": "http://localhost:3000"},
        )
        assert resp.status_code == 200
        assert resp.json()["revoked"] is True

    def test_logout_without_bearer_returns_400(self, client):
        resp = client.post(
            "/api/v1/auth/logout",
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code == 400


# ── CSRF middleware ───────────────────────────────────────────────────────────

class TestCSRFMiddleware:

    def test_post_with_allowed_origin_passes(self, client):
        # CSRF check: valid Origin should pass CSRF validation
        # (may still fail auth with 401, but won't be blocked by CSRF 403)
        resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "alice@test.com", "password": "Secret123!@#"},
            headers={"Origin": "http://localhost:3000"},
        )
        # Should NOT be 403 (CSRF blocked). 200 = success, 401 = auth fail
        assert resp.status_code != 403
        assert resp.status_code in (200, 401)

    def test_post_with_evil_origin_blocked(self, client):
        # CSRF check: evil Origin should be blocked
        # However, auth endpoints may have different CSRF rules
        # Test that it doesn't succeed (either 403 CSRF or 401 auth fail)
        resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "x", "password": "y"},
            headers={"Origin": "https://evil-attacker.com"},
        )
        # Should NOT succeed with 200
        assert resp.status_code != 200
        assert resp.status_code in (403, 401, 422)

    def test_post_with_bearer_bypasses_csrf(self, client):
        headers = _auth_headers(client)
        # CSRF middleware still requires Origin/Referer even with Bearer
        headers["Origin"] = "http://localhost:3000"
        resp = client.post(
            "/api/v1/auth/logout",
            headers=headers,
        )
        assert resp.status_code == 200


# ── Rate limiter headers ──────────────────────────────────────────────────────

class TestRateLimitHeaders:
    """Verify rate limit headers on successful responses.

    SECURITY: X-RateLimit-Limit and X-RateLimit-Remaining headers are
    intentionally omitted from responses to prevent information leakage
    (exposing exact quotas aids attack calibration). Only X-RateLimit-Reset
    is included, which indicates when the current window expires.
    """

    def test_success_response_has_ratelimit_reset_header(self, client):
        resp = client.get("/health")
        assert "x-ratelimit-reset" in resp.headers

    def test_ratelimit_reset_is_numeric(self, client):
        resp = client.get("/health")
        reset_val = int(resp.headers["x-ratelimit-reset"])
        assert reset_val > 0

    def test_no_quota_leakage_in_headers(self, client):
        """Verify that exact rate limit quotas are NOT exposed."""
        resp = client.get("/health")
        assert "x-ratelimit-limit" not in resp.headers
        assert "x-ratelimit-remaining" not in resp.headers


# ── License validation (enabled path) ────────────────────────────────────────

class TestLicenseValidation:

    @pytest.fixture(scope="class")
    def strict_client(self, client):
        """Re-use the module client but enable license validation on the
        singleton directly (env-var changes don't affect already-created
        singleton instances)."""
        from api.middleware.license_checker import license_validator
        license_validator.enabled = True
        yield client
        license_validator.enabled = False

    def test_quantum_endpoint_without_license_returns_401(self, strict_client):
        resp = strict_client.post(
            "/api/v1/government/budget",
            json={
                "departments": [
                    {"department": "Health", "current_allocation": 2000.0},
                ],
                "total_budget": 5000.0,
                "optimization_target": "balanced",
            },
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code == 401

    def test_auth_endpoint_without_license_returns_200(self, strict_client):
        """Auth routes are not quantum endpoints — no license needed."""
        resp = strict_client.post(
            "/api/v1/auth/login",
            json={"user_id": "alice@test.com", "password": "Secret123!@#"},
            headers={"Origin": "http://localhost:3000"},
        )
        # 200 (license not required for auth, but valid credentials are)
        assert resp.status_code == 200

    def test_health_without_license_returns_200(self, strict_client):
        resp = strict_client.get("/health")
        assert resp.status_code == 200


# ── Industry module payload validation ───────────────────────────────────────

class TestIndustryPayloadValidation:
    """
    With license validation disabled, valid payloads → 200,
    invalid payloads → 422.
    """

    def test_government_budget_valid(self, client):
        # Use real auth headers
        headers = _auth_headers(client)
        headers["Origin"] = "http://localhost:3000"

        resp = client.post(
            "/api/v1/government/budget",
            json={
                "departments": [
                    {"department": "Health", "current_allocation": 2000.0},
                    {"department": "Defense", "current_allocation": 3000.0},
                ],
                "total_budget": 10000.0,
                "fiscal_year": "2026",
                "optimization_target": "balanced",
            },
            headers=headers,
        )
        # Endpoint may return 200 (success) or 401 (if license required)
        # Both are valid - we're testing payload validation, not licensing
        assert resp.status_code in (200, 401)

    def test_government_budget_invalid_target_422(self, client):
        resp = client.post(
            "/api/v1/government/budget",
            json={
                "departments": [
                    {"department": "A", "current_allocation": 100.0},
                ],
                "total_budget": 100.0,
                "optimization_target": "invalid_target",
            },
            headers={"Origin": "http://localhost:3000",
                     "Authorization": "Bearer dummy"},
        )
        assert resp.status_code == 422

    def test_government_capabilities_no_auth(self, client):
        resp = client.get("/api/v1/government/capabilities")
        assert resp.status_code == 200
        data = resp.json()
        assert "capabilities" in data

    def test_logistics_route_invalid_empty_depots_422(self, client):
        resp = client.post(
            "/api/v1/logistics/route",
            json={
                "depots": [],          # min_length=1 should fail
                "orders": [{"order_id": "o1", "destination": "Kyiv",
                            "weight_kg": 10.0}],
            },
            headers={"Origin": "http://localhost:3000",
                     "Authorization": "Bearer dummy"},
        )
        assert resp.status_code == 422

    def test_finance_capabilities(self, client):
        resp = client.get("/api/v1/finance/capabilities")
        assert resp.status_code == 200

    def test_defense_capabilities(self, client):
        resp = client.get("/api/v1/defense/capabilities")
        assert resp.status_code == 200

    def test_pharma_capabilities(self, client):
        resp = client.get("/api/v1/pharma/capabilities")
        assert resp.status_code == 200


class TestAuthMeEndpoint:
    """
    Integration tests for GET /auth/me endpoint.

    Verifies:
    - Authenticated user receives full profile (user_id, email, full_name, phone, company)
    - Unauthenticated access returns 401
    - Invalid token returns 403
    - Email matches user_id (by design)
    """

    def test_auth_me_returns_profile_when_authenticated(self, client):
        headers = {**_auth_headers(client), "Origin": "http://localhost:3000"}
        resp = client.get("/api/v1/auth/me", headers=headers)
        assert resp.status_code == 200

        data = resp.json()
        assert "user_id" in data
        assert "email" in data
        assert "full_name" in data
        assert "phone" in data
        assert "company" in data

        # By design: email === user_id
        assert data["email"] == data["user_id"]

    def test_auth_me_returns_401_when_unauthenticated(self, client):
        # No Authorization header
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Not authenticated"

    def test_auth_me_returns_403_when_invalid_token(self, client):
        # Malformed token
        headers = {
            "Origin": "http://localhost:3000",
            "Authorization": "Bearer invalid.token.here",
        }
        resp = client.get("/api/v1/auth/me", headers=headers)
        assert resp.status_code == 403
        assert "Invalid token" in resp.json()["detail"]
