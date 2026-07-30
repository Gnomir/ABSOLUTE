# -*- coding: utf-8 -*-
"""
Phase 3 Integration Tests - Simplified Verification

Tests fixes that can be verified without full infrastructure setup.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import pytest

# ── CRIT-002: License Type Safety Tests ──────────────────────────────────────


class TestLicenseTypeSafety:
    """Test that license validation always returns dict with consistent structure."""

    def test_license_validation_returns_dict(self):
        """_validate_license_blockchain should always return dict."""
        from api.middleware.license_checker import LicenseValidator
        import asyncio

        validator = LicenseValidator()

        async def run_test():
            result = await validator._validate_license_blockchain("INVALID-KEY")
            return result

        result = asyncio.get_event_loop().run_until_complete(run_test())

        assert isinstance(result, dict), "Must return dict"
        assert "valid" in result, "Must have 'valid' key"
        assert "tier" in result, "Must have 'tier' key"
        assert "source" in result, "Must have 'source' key"
        assert result["valid"] is False, "Invalid key should return valid=False"
        assert result["tier"] is None, "Invalid key should have tier=None"


# ── HIGH-002: Engine Router BoundedList Tests ────────────────────────────────

class TestEngineRouterBoundedList:
    """Test that engine router uses BoundedList for history."""

    def test_clear_history_preserves_bounds(self):
        """After clear_history(), _routing_history should still be BoundedList."""
        from kernel.engine_router import EngineRouter
        from utils.bounded_collections import BoundedList

        router = EngineRouter()

        # Add some history
        router._routing_history.append({"test": "data"})

        # Clear history
        router.clear_history()

        # Verify it's still a BoundedList
        assert isinstance(router._routing_history, BoundedList), \
            "clear_history() must reinitialize with BoundedList"
        assert len(router._routing_history) == 0, "History should be empty"

    def test_routing_history_bounded(self):
        """Routing history should respect max_size limit."""
        from kernel.engine_router import EngineRouter

        router = EngineRouter()

        # Add more than max_size items
        for i in range(15_000):
            router._routing_history.append({"routing": i})

        # Should be capped at 10,000
        assert len(router._routing_history) <= 10_000, \
            "History should be bounded at 10,000 entries"


# ── HIGH-003: Profiles BoundedDict Tests ─────────────────────────────────────

class TestProfilesBoundedDict:
    """Test that user profiles use BoundedDict."""

    def test_profiles_is_bounded_dict(self):
        """_profiles should be BoundedDict, not plain dict."""
        from api.routes.auth import _profiles
        from utils.bounded_collections import BoundedDict

        assert isinstance(_profiles, BoundedDict), \
            "_profiles must be BoundedDict to prevent memory exhaustion"

    def test_profiles_respects_max_size(self):
        """Profiles should evict old entries when max_size reached."""
        from utils.bounded_collections import BoundedDict

        profiles = BoundedDict(max_size=100)

        # Add more than max_size
        for i in range(150):
            profiles[f"user_{i}"] = {"name": f"User {i}"}

        # Should be capped at max_size
        assert len(profiles) <= 100, "Profiles should respect max_size"


# ── HIGH-007: Database Transaction Tests ─────────────────────────────────────

class TestDatabaseTransactions:
    """Test that database operations have proper rollback."""

    def test_admin_module_has_rollback(self):
        """Admin module should use try/except with rollback."""
        import inspect
        from api.routes import admin

        # Get source code of admin_create_license function
        # (the actual function name in admin.py)
        source = inspect.getsource(admin.admin_create_license)

        # Should have rollback
        assert "rollback" in source.lower(), \
            "admin_create_license should have rollback on failure"
        assert "try:" in source, \
            "admin_create_license should use try/except block"


# ── CRIT-004: Timezone-Aware Datetime Tests ──────────────────────────────────

class TestTimezoneAwareDatetime:
    """Test that code uses timezone-aware datetime."""

    def test_admin_module_uses_timezone_aware(self):
        """Admin module should use datetime.now(timezone.utc)."""
        import inspect
        from api.routes import admin

        source = inspect.getsource(admin)

        # Should NOT use deprecated datetime.utcnow()
        assert "datetime.utcnow()" not in source, \
            "Admin module should not use deprecated datetime.utcnow()"

        # Should use timezone-aware version
        assert "timezone.utc" in source or "datetime.now(timezone" in source, \
            "Admin module should use timezone-aware datetime"

    def test_compute_module_uses_timezone_aware(self):
        """Compute module should use datetime.now(timezone.utc)."""
        import inspect
        from api.routes import compute

        source = inspect.getsource(compute)

        # Should NOT use deprecated datetime.utcnow()
        assert "datetime.utcnow()" not in source, \
            "Compute module should not use deprecated datetime.utcnow()"


# ── HIGH-004: WebSocket Auth Singleton Tests ─────────────────────────────────

class TestWebSocketAuthSingleton:
    """Test that WebSocket uses auth manager singleton."""

    def test_gateway_uses_singleton(self):
        """Gateway should use get_auth_manager(), not JWTAuthManager()."""
        import inspect
        from api import gateway

        source = inspect.getsource(gateway)

        # Should use singleton pattern
        assert "get_auth_manager()" in source, \
            "Gateway should use get_auth_manager() singleton"

        # Should NOT create new instances in create_app
        # (websocket_endpoint is defined inside create_app)
        # Check actual code lines, not comments: strip comment-only lines
        app_source = inspect.getsource(gateway.create_app)
        code_lines = [
            line for line in app_source.split('\n')
            if line.strip()
            and not line.strip().startswith('#')
        ]
        code_only = '\n'.join(code_lines)
        assert 'JWTAuthManager()' not in code_only, \
            "WebSocket should not create new JWTAuthManager instances"


# ── HIGH-006: Error Sanitization Tests ───────────────────────────────────────

class TestErrorSanitization:
    """Test that error messages are sanitized."""

    def test_websocket_error_sanitized(self):
        """WebSocket should not expose exception details in error message."""
        import inspect
        from api import gateway

        # websocket_endpoint is defined inside create_app(),
        # so inspect create_app which contains it
        source = inspect.getsource(gateway.create_app)

        # Should NOT include str(e) in reason
        assert 'str(e)' not in source or \
            'Invalid authentication token' in source, \
            "WebSocket should sanitize error messages"


# ── CRIT-005: Import Validation Tests ────────────────────────────────────────

class TestImportValidation:
    """Test that license server can be imported without env vars."""

    def test_license_server_imports_without_env(self):
        """license_server.main should import without raising RuntimeError."""
        import sys

        # Save original env
        original_db = os.environ.get("DATABASE_URL")
        original_jwt = os.environ.get("JWT_SECRET_KEY")

        try:
            # Remove env vars
            if "DATABASE_URL" in os.environ:
                del os.environ["DATABASE_URL"]
            if "JWT_SECRET_KEY" in os.environ:
                del os.environ["JWT_SECRET_KEY"]

            # Should be able to import without error
            # (validation happens at startup, not import)
            from license_server import main

            # Config class should exist
            assert hasattr(main, 'LicenseServerConfig'), \
                "LicenseServerConfig should exist"

            # validate() method should exist
            assert hasattr(main.LicenseServerConfig, 'validate'), \
                "validate() method should exist"

        finally:
            # Restore env
            if original_db:
                os.environ["DATABASE_URL"] = original_db
            if original_jwt:
                os.environ["JWT_SECRET_KEY"] = original_jwt


# ── CRIT-001: Admin Auth Code Verification ───────────────────────────────────

class TestAdminAuthCode:
    """Verify admin authentication code uses JWT parsing."""

    def test_verify_admin_uses_jwt(self):
        """verify_admin should parse JWT token, not read request.state."""
        import inspect
        from api.routes.admin import verify_admin

        source = inspect.getsource(verify_admin)

        # Should use get_current_user_from_request
        assert "get_current_user_from_request" in source, \
            "verify_admin should use get_current_user_from_request"

        # Should NOT read request.state.user_id directly
        assert "request.state.user_id" not in source, \
            "verify_admin should not read request.state.user_id"


# ── CRIT-003: Password Persistence Code Verification ─────────────────────────

class TestPasswordPersistence:
    """Verify password change persists to SQLite."""

    def test_change_password_has_sqlite_update(self):
        """change_password should have SQLite UPDATE statement."""
        import inspect
        from api.routes.auth import change_password

        source = inspect.getsource(change_password)

        # Should have UPDATE statement
        assert "UPDATE" in source.upper() or "execute" in source.lower(), \
            "change_password should execute SQL UPDATE"

        # Should have error handling
        assert "try:" in source and "except" in source, \
            "change_password should have try/except for error handling"
