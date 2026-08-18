"""
Critical Fixes Verification Test Suite

Tests for Phase 1 emergency fixes:
1. SQL Injection prevention in auth.py
2. Circuit Breaker BoundedList memory leak fix
3. License Limits consolidation
4. WASM bridge resource cleanup

Run with: pytest tests/test_critical_fixes.py -v

Environment: PostgreSQL + Redis + API (Docker Desktop)
"""
import pytest
import asyncio
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy import text


# ============================================================================
# FIX #1: SQL Injection Prevention Tests
# ============================================================================

class TestSQLInjectionPrevention:
    """Test that profile update endpoint is protected against SQL injection."""

    @pytest.mark.asyncio
    async def test_field_whitelist_enforcement(self):
        """Verify only whitelisted fields can be updated."""
        from api.routes.auth import update_me
        from types import SimpleNamespace

        # Mock request with valid JWT
        mock_request = Mock()
        mock_request.headers = {"Authorization": "Bearer test_token"}

        # Mock profile update with valid fields
        body = SimpleNamespace(
            full_name="Test User",
            phone="+1234567890",
            company="Test Corp"
        )

        # Mock current user extraction - it's imported inside the function
        with patch('api.middleware.jwt_auth.get_current_user_from_request') as mock_get_user, \
                patch('api.db.database.AsyncSessionLocal') as mock_session:

            mock_get_user.return_value = {"user_id": "test@example.com"}

            # Mock database session
            mock_db = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_db

            # Execute update
            result = await update_me(body, mock_request)

            # Verify success
            assert result["message"] == "Profile updated"

            # Verify SQL was executed
            assert mock_db.execute.called

            # Verify SQL contains only whitelisted fields
            call_args = mock_db.execute.call_args
            sql_query = str(call_args[0][0])

            assert "full_name" in sql_query or "phone" in sql_query or "company" in sql_query
            # Should NOT contain arbitrary SQL
            assert "DROP" not in sql_query
            assert "DELETE" not in sql_query
            assert "--" not in sql_query

    @pytest.mark.asyncio
    async def test_sql_injection_blocked(self):
        """Test that SQL injection attempts are blocked."""
        from api.routes.auth import update_me
        from types import SimpleNamespace

        # Attempt SQL injection through company field
        malicious_input = "'; DROP TABLE users; --"

        body = SimpleNamespace(
            full_name=None,
            phone=None,
            company=malicious_input
        )

        mock_request = Mock()

        with patch('api.middleware.jwt_auth.get_current_user_from_request') as mock_get_user, \
                patch('api.db.database.AsyncSessionLocal') as mock_session:

            mock_get_user.return_value = {"user_id": "test@example.com"}
            mock_db = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_db

            # The malicious input should be treated as a parameter value, not SQL
            result = await update_me(body, mock_request)

            # Verify it was parameterized (not executed as SQL)
            call_args = mock_db.execute.call_args
            params = call_args[0][1]

            # The malicious string should be in params (safe), not in SQL
            assert params.get("company") == malicious_input
            print(
                f"[PASS] SQL injection attempt safely parameterized: {malicious_input}")


# ============================================================================
# FIX #2: Circuit Breaker BoundedList Tests
# ============================================================================

class TestCircuitBreakerMemoryLeak:
    """Test that circuit breaker properly clears BoundedList without memory leak."""

    def test_boundedlist_cleared_not_replaced(self):
        """Verify BoundedList.clear() is called instead of replacement with []."""
        from api.routes._engine_shared import EngineCircuitBreaker
        from collections import deque

        # Create circuit breaker with small window for testing
        cb = EngineCircuitBreaker(
            max_failures=3, window_seconds=60, cooldown_seconds=10)

        # Record initial type
        initial_type = type(cb.failure_timestamps)

        # Simulate failures to open circuit
        for i in range(3):
            cb.record_failure()

        assert cb.is_open() == True, "Circuit should be OPEN after max failures"

        # Wait for cooldown (mock time)
        import time
        with patch('time.time', return_value=time.time() + 15):
            # Check circuit - should close and clear
            is_open = cb.is_open()

        # After cooldown, circuit should be closed
        # The fix ensures BoundedList is cleared, not replaced
        assert is_open == False, "Circuit should be CLOSED after cooldown"

        # Verify failure_timestamps is still a BoundedList (not plain list)
        assert type(cb.failure_timestamps) == initial_type, \
            "BoundedList should be cleared, not replaced with []"

        # Verify it's empty
        assert len(
            cb.failure_timestamps) == 0, "BoundedList should be empty after clear"

        print("[PASS] Circuit breaker properly clears BoundedList without memory leak")

    def test_boundedlist_retains_bounded_behavior(self):
        """Verify BoundedList still enforces max size after circuit reset."""
        from api.routes._engine_shared import EngineCircuitBreaker

        cb = EngineCircuitBreaker(
            max_failures=3, window_seconds=60, cooldown_seconds=1)

        # Open circuit
        for i in range(3):
            cb.record_failure()

        # Close circuit after cooldown
        import time
        with patch('time.time', return_value=time.time() + 5):
            cb.is_open()  # Triggers close

        # Record new failures - should still be bounded
        for i in range(10):
            cb.record_failure()

        # Should never exceed max_failures + buffer
        max_expected = 10  # BoundedList(maxlen=10)
        assert len(cb.failure_timestamps) <= max_expected, \
            f"BoundedList exceeded max size: {len(cb.failure_timestamps)} > {max_expected}"

        print("[PASS] BoundedList retains bounded behavior after circuit reset")


# ============================================================================
# FIX #3: License Limits Consolidation Tests
# ============================================================================

class TestLicenseLimitsConsolidation:
    """Test that LICENSE_LIMITS is imported from centralized location."""

    def test_license_limits_imported_from_kernel(self):
        """Verify LICENSE_LIMITS comes from kernel.types, not local definition."""
        from api.routes._engine_shared import LICENSE_LIMITS
        from kernel.types import LICENSE_LIMITS as KERNEL_LICENSE_LIMITS

        # Should be the same object (imported, not duplicated)
        assert LICENSE_LIMITS is KERNEL_LICENSE_LIMITS, \
            "LICENSE_LIMITS should be imported from kernel.types"

        print("[PASS] LICENSE_LIMITS is imported from centralized kernel.types")

    def test_license_limits_values_consistent(self):
        """Verify license limits have correct values."""
        from kernel.types import LICENSE_LIMITS

        expected = {
            "free": 100,
            "starter": 20_000,
            "professional": 200_000,
            "enterprise": 1_000_000,
            # 2026-08-09: was 5_000_000_000 — stale from before the "WASM
            # Unlimited Sovereign" tier existed. kernel/types.py:92 documents
            # this tier as "Full WASM Unlimited (1 quintillion)", matching
            # docs/ARCHITECTURE.md's uncapped >5B Unlimited Sovereign engine.
            "unlimited": 1_000_000_000_000_000_000,
        }

        for tier, limit in expected.items():
            assert LICENSE_LIMITS[tier] == limit, \
                f"LICENSE_LIMITS['{tier}'] = {LICENSE_LIMITS[tier]}, expected {limit}"

        print("[PASS] License limits values are correct and consistent")

    def test_single_source_of_truth(self):
        """Verify no duplicate LICENSE_LIMITS definitions exist."""
        import ast
        from pathlib import Path

        # Search for LICENSE_LIMITS definitions in Python files
        project_root = Path("d:/A.B.S.O.L.U.T.E")
        definitions_found = []

        for py_file in project_root.rglob("*.py"):
            # Skip test files and __pycache__
            if 'test' in str(py_file) or '__pycache__' in str(py_file):
                continue

            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                # Look for LICENSE_LIMITS = { pattern
                if 'LICENSE_LIMITS' in content and '=' in content:
                    # Simple text search (more reliable than grep on Windows)
                    for line in content.split('\n'):
                        stripped = line.strip()
                        if stripped.startswith('LICENSE_LIMITS') and '=' in stripped and '{' in stripped:
                            # Check if it's an import (skip those)
                            if not stripped.startswith('from') and not stripped.startswith('import'):
                                definitions_found.append(
                                    f"{py_file.name}: {stripped[:80]}")
            except:
                pass  # Skip files that can't be read

        # Should only be defined in kernel/types.py
        kernel_defs = [d for d in definitions_found if 'types.py' in d]
        other_defs = [d for d in definitions_found if 'types.py' not in d]

        assert len(other_defs) == 0, \
            f"Found duplicate LICENSE_LIMITS definitions outside kernel/types.py: {other_defs}"

        print("[PASS] No duplicate LICENSE_LIMITS definitions found")


# ============================================================================
# FIX #4: WASM Bridge Resource Cleanup Tests
# ============================================================================

class TestWASMBridgeCleanup:
    """Test that WASM bridge properly releases resources."""

    def test_close_method_exists(self):
        """Verify WASMBridgeEngine has close() method."""
        from engines.wasm_bridge import WASMBridgeEngine

        assert hasattr(WASMBridgeEngine, 'close'), \
            "WASMBridgeEngine should have close() method"

        print("[PASS] WASMBridgeEngine.close() method exists")

    def test_context_manager_support(self):
        """Verify WASMBridgeEngine supports context manager protocol."""
        from engines.wasm_bridge import WASMBridgeEngine

        assert hasattr(WASMBridgeEngine, '__enter__'), \
            "WASMBridgeEngine should support context manager (__enter__)"
        assert hasattr(WASMBridgeEngine, '__exit__'), \
            "WASMBridgeEngine should support context manager (__exit__)"

        print("[PASS] WASMBridgeEngine supports context manager protocol")

    def test_close_releases_resources(self):
        """Test that close() properly releases WASM resources."""
        from engines.wasm_bridge import WASMBridgeEngine
        from unittest.mock import MagicMock, call

        # Create mock bridge (without actual WASM loading)
        bridge = WASMBridgeEngine.__new__(WASMBridgeEngine)
        bridge._lock = MagicMock()
        bridge._lock.__enter__ = MagicMock(return_value=None)
        bridge._lock.__exit__ = MagicMock(return_value=None)

        # Mock WASM resources
        mock_reset_arena = MagicMock()
        bridge._fn_reset_arena = mock_reset_arena
        bridge._store = MagicMock()
        bridge._memory = MagicMock()
        bridge._exports = {"test": "value"}
        bridge._wasm_instance = MagicMock()

        # Set some cached types
        WASMBridgeEngine._array_type_cache[100] = MagicMock()

        # Call close()
        bridge.close()

        # Verify reset_arena was called
        mock_reset_arena.assert_called_once()

        # Verify resources were released
        assert bridge._wasm_instance is None
        assert bridge._memory is None
        assert bridge._exports is None
        assert bridge._store is None

        # Verify cache was cleared
        assert len(WASMBridgeEngine._array_type_cache) == 0

        print("[PASS] close() properly releases all WASM resources")

    @pytest.mark.skip(reason="Requires actual WASM file - integration test")
    def test_context_manager_cleanup(self):
        """Test that context manager ensures cleanup."""
        from engines.wasm_bridge import WASMBridgeEngine

        # This would require actual WASM file
        # with WASMBridgeEngine() as bridge:
        #     # Use bridge
        #     pass
        # # Should automatically call close()

        print("⏭️ Context manager cleanup test skipped (requires WASM file)")


# ============================================================================
# Integration Tests (Requires PostgreSQL + Redis + Docker)
# ============================================================================

class TestIntegrationWithPostgreSQL:
    """Integration tests requiring actual PostgreSQL database."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_profile_update_with_real_db(self):
        """Test profile update with actual PostgreSQL (requires running DB)."""
        from api.db.database import AsyncSessionLocal
        from sqlalchemy import text

        try:
            async with AsyncSessionLocal() as session:
                # Test basic connectivity
                result = await session.execute(text("SELECT 1"))
                assert result.scalar() == 1

                print("[PASS] PostgreSQL connection successful")
        except Exception as e:
            pytest.skip(f"PostgreSQL not available: {e}")

    @pytest.mark.integration
    def test_redis_connection(self):
        """Test Redis connectivity (requires running Redis)."""
        try:
            import redis
            from config.settings import get_settings

            settings = get_settings()
            r = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=0,
                decode_responses=True
            )

            r.ping()
            print(
                f"[PASS] Redis connection successful at {settings.redis_host}:{settings.redis_port}")

        except Exception as e:
            pytest.skip(f"Redis not available: {e}")


# ============================================================================
# Helper Classes
# ============================================================================

class AsyncMock(MagicMock):
    """Mock for async methods."""

    async def __call__(self, *args, **kwargs):
        return super().__call__(*args, **kwargs)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass


# ============================================================================
# Test Configuration
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
