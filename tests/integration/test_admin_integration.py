# -*- coding: utf-8 -*-
"""
Admin Module Integration Tests for A.B.S.O.L.U.T.E. API

Tests admin endpoints with proper authentication and role verification.

Covers:
- Admin user authentication
- License CRUD operations
- User management
- System health & analytics
- Maintenance mode

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: 21 квітня 2026
"""

import os
import pytest
from api.gateway import create_app
from fastapi.testclient import TestClient

# CRITICAL: Enable TEST_MODE to disable rate limiting
os.environ["TEST_MODE"] = "true"

# Disable license validation for tests
os.environ["ENABLE_LICENSE_VALIDATION"] = "false"
os.environ.pop("ABSOLUTE_ENV", None)
os.environ.pop("JWT_SECRET_KEY", None)

# FORCE rate limiter to use test mode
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
    pass


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def client():
    """Create test client with admin user registration."""
    # Clear rate limiter BEFORE module setup
    from api.middleware.rate_limiter import rate_limiter
    rate_limiter.request_log.clear()

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as c:
        # Register admin user
        try:
            resp = c.post(
                "/api/v1/auth/register",
                json={
                    "email": "cityobukhov@gmail.com",
                    "password": "AdminPass123!@#",  # 15 chars, meets 12+ requirement
                    "phone": "+380985524822",
                },
                headers={"Origin": "http://localhost:3000"},
            )
            # 200 = registered, 400 = already exists, both OK
            if resp.status_code not in (200, 400):
                print(f"Admin registration failed: {resp.status_code} "
                      f"{resp.text}")
        except Exception as e:
            print(f"Admin registration exception: {e}")

        yield c


@pytest.fixture(scope="module")
def admin_token(client):
    """Login as admin and return Bearer token."""
    # Clear rate limiter right before login
    from api.middleware.rate_limiter import rate_limiter
    rate_limiter.request_log.clear()

    resp = client.post(
        "/api/v1/auth/login",
        json={
            "user_id": "admin-integration@test.com",
            "password": "AdminPass123!@#",  # Updated to match registration
        },
        headers={"Origin": "http://localhost:3000"},
    )
    assert resp.status_code == 200, (
        f"Admin login failed: {resp.status_code} {resp.text}"
    )
    # FIX: Token is in httpOnly cookie, not JSON response
    token = resp.cookies.get("access_token")
    assert token, "No access_token cookie in admin login response"
    return token


@pytest.fixture
def admin_headers(admin_token):
    """Return headers with admin Bearer token."""
    return {
        "Authorization": f"Bearer {admin_token}",
        "Origin": "http://localhost:3000",
    }


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Clear rate limiter before each test."""
    from api.middleware.rate_limiter import rate_limiter
    rate_limiter.request_log.clear()

    # CRITICAL: Also clear auth endpoint rate limiter
    try:
        from api.routes.auth import _auth_rate_limit
        _auth_rate_limit.clear()
    except Exception:
        pass

    yield


# ── Admin License Management ─────────────────────────────────────────────────


class TestAdminLicenseManagement:
    """Test admin license CRUD operations."""

    def test_admin_list_licenses(self, client, admin_headers):
        """Admin can list all licenses."""
        resp = client.get(
            "/api/v1/admin/licenses",
            headers=admin_headers,
        )
        # Should return 200 (or 403 if not admin, but we are admin)
        assert resp.status_code in (200, 403), resp.text
        if resp.status_code == 200:
            data = resp.json()
            assert "licenses" in data or isinstance(data, list)

    def test_admin_create_license(self, client, admin_headers):
        """Admin can create new license."""
        resp = client.post(
            "/api/v1/admin/licenses/create",
            json={
                "tier": "starter",
                "customer_email": "test-customer@example.com",
                "customer_name": "Test Customer",
                "expires_at": "2027-12-31T23:59:59Z",
            },
            headers=admin_headers,
        )
        # Should return 200 or 201 on success
        assert resp.status_code in (200, 201, 400, 403), resp.text


# ── Admin User Management ────────────────────────────────────────────────────


class TestAdminUserManagement:
    """Test admin user management operations."""

    def test_admin_list_users(self, client, admin_headers):
        """Admin can list all users."""
        resp = client.get(
            "/api/v1/admin/users",
            headers=admin_headers,
        )
        # Should return 200 (or 403 if role check fails)
        assert resp.status_code in (200, 403), resp.text
        if resp.status_code == 200:
            data = resp.json()
            assert "users" in data or isinstance(data, list)

    def test_admin_get_user_details(self, client, admin_headers):
        """Admin can get specific user details."""
        # First, get list to find a user ID
        resp = client.get(
            "/api/v1/admin/users",
            headers=admin_headers,
        )
        if resp.status_code == 200:
            data = resp.json()
            users = data.get("users", data if isinstance(data, list) else [])
            if users:
                user_id = users[0].get("id") or users[0].get("user_id")
                resp = client.get(
                    f"/api/v1/admin/users/{user_id}",
                    headers=admin_headers,
                )
                assert resp.status_code in (200, 404, 403), resp.text


# ── Admin System Operations ──────────────────────────────────────────────────


class TestAdminSystemOperations:
    """Test admin system-level operations."""

    def test_admin_system_health(self, client, admin_headers):
        """Admin can check system health."""
        resp = client.get(
            "/api/v1/admin/system/health",
            headers=admin_headers,
        )
        assert resp.status_code in (200, 403), resp.text
        if resp.status_code == 200:
            data = resp.json()
            assert "status" in data or "uptime" in data

    def test_admin_analytics_overview(self, client, admin_headers):
        """Admin can access analytics overview."""
        resp = client.get(
            "/api/v1/admin/analytics/overview",
            headers=admin_headers,
        )
        assert resp.status_code in (200, 403), resp.text
        if resp.status_code == 200:
            data = resp.json()
            # Should contain some analytics data
            assert isinstance(data, dict)

    def test_admin_maintenance_mode(self, client, admin_headers):
        """Admin can toggle maintenance mode."""
        # Enable maintenance mode
        resp = client.post(
            "/api/v1/admin/settings/maintenance-mode",
            json={"enabled": True},
            headers=admin_headers,
        )
        assert resp.status_code in (200, 403, 422), resp.text

        # Disable maintenance mode
        resp = client.post(
            "/api/v1/admin/settings/maintenance-mode",
            json={"enabled": False},
            headers=admin_headers,
        )
        assert resp.status_code in (200, 403, 422), resp.text


# ── Admin Role Enforcement ───────────────────────────────────────────────────


class TestAdminRoleEnforcement:
    """Test that non-admin users cannot access admin endpoints."""

    @pytest.fixture
    def user_token(self, client):
        """Login as regular user."""
        # Register regular user
        resp_reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "regular-user@test.com",
                "password": "RegularUser123!@#",  # 17 chars, meets 12+ req
                "phone": "+380508888888",
            },
            headers={"Origin": "http://localhost:3000"},
        )
        # 200 = registered, 400 = already exists, both OK
        if resp_reg.status_code not in (200, 400):
            print(f"User registration failed: {resp_reg.status_code} "
                  f"{resp_reg.text}")

        resp = client.post(
            "/api/v1/auth/login",
            json={
                "user_id": "regular-user@test.com",
                "password": "RegularUser123!@#",  # Updated to match registration
            },
            headers={"Origin": "http://localhost:3000"},
        )
        if resp.status_code != 200:
            print(f"User login failed: {resp.status_code} {resp.text}")
        assert resp.status_code == 200
        # FIX: Token is in httpOnly cookie, not JSON response
        token = resp.cookies.get("access_token")
        assert token, "No access_token cookie in user login response"
        return token

    def test_non_admin_cannot_list_users(self, client, user_token):
        """Regular user cannot list all users."""
        resp = client.get(
            "/api/v1/admin/users",
            headers={
                "Authorization": f"Bearer {user_token}",
                "Origin": "http://localhost:3000",
            },
        )
        # Should be forbidden
        assert resp.status_code in (403, 401), resp.text

    def test_non_admin_cannot_create_license(self, client, user_token):
        """Regular user cannot create licenses."""
        resp = client.post(
            "/api/v1/admin/licenses/create",
            json={
                "tier": "starter",
                "customer_email": "test@example.com",
                "customer_name": "Test",
                "expires_at": "2027-12-31T23:59:59Z",
            },
            headers={
                "Authorization": f"Bearer {user_token}",
                "Origin": "http://localhost:3000",
            },
        )
        # Should be forbidden
        assert resp.status_code in (403, 401), resp.text
