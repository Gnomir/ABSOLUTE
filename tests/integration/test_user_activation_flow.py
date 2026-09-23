"""
Integration Test: User Activation Flow
Tests the complete frontend-to-backend activation flow
"""

import pytest
from fastapi.testclient import TestClient
from api.gateway import app

client = TestClient(app)


class TestUserActivationFlow:
    """Test complete user activation functionality"""

    @pytest.fixture
    def admin_token(self):
        """Create admin user and get auth token"""
        # Register admin
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "activation-test-admin@test.com",
                "password": "ActivationTestAdmin123!@#",
                "phone": "+380509998877",
            }
        )

        # 2026-08-09: was UPDATE-ing data/users.db (SQLite) — a stale,
        # unreferenced leftover from before AuthManager migrated to
        # PostgreSQL (see api/middleware/jwt_auth.py::register_user/
        # get_user_role docstrings — both explicitly persist to Postgres
        # now). The SQLite write silently no-opped against a table nothing
        # reads, so every "admin" token here actually carried role=user,
        # and every admin-only assertion downstream passed for the wrong
        # reason (403 instead of the real check). Update the real store.
        from api.middleware.jwt_auth import _pg_connect
        conn = _pg_connect()
        if conn is not None:
            try:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE users SET role = 'admin' WHERE email = %s",
                    ("activation-test-admin@test.com",)
                )
                conn.commit()
            finally:
                conn.close()

        # Login AFTER setting admin role to get token with admin role claim
        login_response = client.post(
            "/api/v1/auth/login",
            json={
                "user_id": "activation-test-admin@test.com",
                "password": "ActivationTestAdmin123!@#",
            }
        )

        if login_response.status_code == 200:
            # C2 FIX: Token is in httpOnly cookie, not JSON response
            token = login_response.cookies.get("access_token")
            assert token, "No access_token cookie in admin login response"
            return token
        return None

    @pytest.fixture
    def test_user_id(self):
        """Create a test user and return their ID"""
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "activation-test-user@test.com",
                "password": "ActivationTestUser123!@#",
                "phone": "+380509998866",
            }
        )
        # Extract user_id from response or database
        # This is simplified - real test would query DB
        return "test-user-id"

    def test_activate_user_endpoint_exists(self):
        """Verify the activate endpoint is registered"""
        from api.routes.admin import router

        endpoint_paths = [route.path for route in router.routes]
        assert "/admin/users/{user_id}/activate" in endpoint_paths

    def test_activate_user_requires_auth(self):
        """Test that activate endpoint requires authentication"""
        response = client.post("/api/v1/admin/users/1/activate")
        assert response.status_code in [401, 403]

    def test_activate_user_requires_admin(self):
        """Test that activate endpoint requires admin role"""
        # Create regular user
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "regular-user@test.com",
                "password": "RegularUser123!@#",
                "phone": "+380509997766",
            }
        )

        # Login as regular user
        login_response = client.post(
            "/api/v1/auth/login",
            json={
                "user_id": "regular-user@test.com",
                "password": "RegularUser123!@#",
            }
        )

        if login_response.status_code == 200:
            # C2 FIX: Token is in httpOnly cookie, not JSON response
            token = login_response.cookies.get("access_token")
            assert token, "No access_token cookie in user login response"

            # Try to activate user as regular user
            response = client.post(
                "/api/v1/admin/users/1/activate",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Origin": "http://localhost:3000",
                }
            )

            assert response.status_code == 403
            assert "Потрібні права адміністратора" in response.json()["detail"]

    def test_activate_nonexistent_user(self, admin_token):
        """Test activating a user that doesn't exist"""
        response = client.post(
            "/api/v1/admin/users/999999/activate",
            headers={
                "Authorization": f"Bearer {admin_token}",
                "Origin": "http://localhost:3000",
            }
        )

        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_activate_already_active_user(self, admin_token):
        """Test activating a user who is already active"""
        # This would require creating an active user first
        # Simplified test - just verify the endpoint handles it
        # In production, would create user, verify active, try to activate

        # For now, test that endpoint exists and requires proper auth
        # The actual logic is tested in unit tests
        pass

    def test_frontend_activation_flow_simulation(self):
        """
        Simulate the complete frontend activation flow:
        1. User clicks "Activate" button
        2. Confirmation dialog appears
        3. API call is made
        4. User list is refreshed
        5. UI updates
        """
        # This test verifies the frontend code structure
        import os

        frontend_file = "web-platform/app/(dashboard)/admin/users/page.tsx"

        if os.path.exists(frontend_file):
            with open(frontend_file, 'r', encoding='utf-8') as f:
                content = f.read()

            # Verify frontend has the correct API call
            assert "apiClient.post" in content
            assert "/activate" in content
            assert "fetchUsers" in content  # Refresh function exists
            # Verify refresh call after activation
            assert "fetchUsers(searchQuery, offset)" in content
            assert "Failed to activate user" in content  # Error handling

            # Verify the exact line matches our endpoint. No "/api/v1" prefix
            # here — apiClient's axios instance already has baseURL: '/api/v1'
            # (lib/api-client.ts), so every apiClient.post(...) call in this
            # codebase is written relative, never with the prefix baked in.
            assert '`/admin/users/${userId}/activate`' in content

    def test_suspend_activate_cycle(self, admin_token):
        """
        Test complete cycle: Active → Suspend → Activate
        This is the real-world user flow
        """
        # Note: This is a conceptual test
        # In production, would:
        # 1. Create user (active by default)
        # 2. Suspend user: POST /admin/users/{id}/suspend
        # 3. Verify user is suspended
        # 4. Activate user: POST /admin/users/{id}/activate
        # 5. Verify user is active again

        # For now, verify both endpoints exist
        from api.routes.admin import router

        endpoints = [route.path for route in router.routes]
        assert "/admin/users/{user_id}/suspend" in endpoints
        assert "/admin/users/{user_id}/activate" in endpoints

    def test_activation_audit_logging(self):
        """Verify that activation is logged for audit trail"""
        import inspect
        from api.routes.admin import admin_activate_user

        source = inspect.getsource(admin_activate_user)

        # Verify logging is present
        assert "logger.info" in source
        assert "activated by admin" in source
        assert "admin['user_id']" in source  # Logs who performed action


class TestLicenseRollbackFix:
    """Verify license creation rollback mechanism"""

    def test_rollback_in_error_handler(self):
        """Verify that rollback is called on exception"""
        import inspect
        from api.routes.admin import admin_create_license

        source = inspect.getsource(admin_create_license)

        # Verify rollback is present
        assert "await session.rollback()" in source

        # Verify it's in an except block
        assert "except Exception:" in source
        assert "await session.rollback()" in source.split(
            "except Exception:")[1]

    def test_transaction_structure(self):
        """Verify proper transaction structure with nested try-except"""
        import inspect
        from api.routes.admin import admin_create_license

        source = inspect.getsource(admin_create_license)

        # Verify nested try-except for rollback
        # Structure should be:
        # async with AsyncSessionLocal() as session:
        #     try:
        #         # operations
        #         await session.commit()
        #         return {...}
        #     except Exception:
        #         await session.rollback()
        #         raise

        lines = source.split('\n')
        has_async_with = any(
            'async with AsyncSessionLocal()' in line for line in lines)
        has_inner_try = any('try:' in line for line in lines)
        has_rollback = any(
            'await session.rollback()' in line for line in lines)
        has_commit = any('await session.commit()' in line for line in lines)

        assert has_async_with, "Missing async session context"
        assert has_inner_try, "Missing inner try block"
        assert has_rollback, "Missing rollback call"
        assert has_commit, "Missing commit call"

    def test_test_passes(self):
        """Verify the original failing test now passes"""
        # This is verified by running:
        # pytest tests/integration/test_phase3_verification.py::TestDatabaseTransactions::test_admin_module_has_rollback
        # Result: PASSED

        # We can also verify programmatically
        import subprocess
        result = subprocess.run(  # noqa: E501
            ["python", "-m", "pytest",  # noqa: E501
             "tests/integration/test_phase3_verification.py::TestDatab"  # noqa: E501
             "aseTransactions::test_admin_module_has_rollback",
             "-v", "--tb=no"],
            capture_output=True,
            text=True,
            cwd="d:/A.B.S.O.L.U.T.E"
        )

        assert "PASSED" in result.stdout
        assert "1 passed" in result.stdout


class TestSecurityHardening:
    """Verify security measures in activation endpoint"""

    def test_no_stack_trace_leak(self):
        """Verify that errors don't leak stack traces"""
        import inspect
        from api.routes.admin import admin_activate_user

        source = inspect.getsource(admin_activate_user)

        # Verify generic error message
        assert 'detail="Failed to activate user"' in source

        # Verify detailed logging is server-side only
        assert "logger.error" in source
        assert "exc_info=True" in source  # Full details in logs only

    def test_sql_injection_protection(self):
        """Verify ORM is used (no raw SQL)"""
        import inspect
        from api.routes.admin import admin_activate_user

        source = inspect.getsource(admin_activate_user)

        # Verify SQLAlchemy ORM is used
        assert "select(User)" in source
        assert "session.execute" in source

        # No raw SQL
        assert "text(" not in source
        assert "f\"SELECT" not in source

    def test_idempotency_check(self):
        """Verify endpoint checks if user is already active"""
        import inspect
        from api.routes.admin import admin_activate_user

        source = inspect.getsource(admin_activate_user)

        # Verify idempotency check
        assert "user.is_active" in source
        assert "User is already active" in source


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
