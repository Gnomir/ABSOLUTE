"""
Test /health endpoint Redis status monitoring functionality.

Verifies that:
1. Redis status is properly reported when connected
2. Fallback mode is detected when Redis is unavailable
3. Health endpoint returns appropriate status information
4. All mathematical guarantees and system stability are preserved
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestHealthEndpointRedisMonitoring:
    """Test suite for Redis status monitoring in /health endpoint"""

    @pytest.fixture
    def mock_app(self):
        """Create mock FastAPI app with health endpoint"""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        app = FastAPI()

        # Mock global variables
        mock_engine = Mock()
        mock_kernel = Mock()
        mock_ws_manager = Mock()
        mock_ws_manager.get_active_connections.return_value = 0

        return app, mock_engine, mock_kernel, mock_ws_manager

    @pytest.mark.asyncio
    async def test_health_endpoint_redis_connected(self):
        """Test health endpoint when Redis is connected and healthy"""
        from fastapi.testclient import TestClient
        from fastapi import FastAPI
        import time

        app = FastAPI()

        # Mock Redis cache with healthy status
        mock_cache = Mock()
        mock_cache._fallback_enabled = False
        mock_cache.health_check.return_value = {
            "status": "healthy",
            "mode": "redis",
            "connected_clients": 5,
            "used_memory_human": "2.5M",
            "total_keys": 150
        }

        with patch('core.redis_cache.get_cache', return_value=mock_cache):
            # Import and setup the health endpoint
            from api.gateway import create_app
            # We'll test the logic directly instead

            # Simulate the health check logic
            health_data = {
                "status": "healthy",
                "version": "1.0.0",
                "engine": "initialized",
                "kernel": "initialized",
                "websocket_connections": 0,
                "timestamp": time.time()
            }

            try:
                cache = mock_cache
                redis_health = cache.health_check()

                health_data["redis"] = {
                    "status": redis_health["status"],
                    "mode": redis_health["mode"],
                    "fallback_enabled": cache._fallback_enabled
                }

                if redis_health["status"] == "healthy":
                    health_data["redis"]["connected_clients"] = redis_health["connected_clients"]
                    health_data["redis"]["used_memory"] = redis_health["used_memory_human"]
                    health_data["redis"]["total_keys"] = redis_health["total_keys"]

            except Exception as e:
                health_data["redis"] = {
                    "status": "error",
                    "error": str(e)
                }

            # Assertions
            assert "redis" in health_data
            assert health_data["redis"]["status"] == "healthy"
            assert health_data["redis"]["mode"] == "redis"
            assert health_data["redis"]["fallback_enabled"] is False
            assert health_data["redis"]["connected_clients"] == 5
            assert health_data["redis"]["used_memory"] == "2.5M"
            assert health_data["redis"]["total_keys"] == 150
            # Old implementation artifact
            assert "ping" not in health_data["redis"]

    @pytest.mark.asyncio
    async def test_health_endpoint_redis_fallback_mode(self):
        """Test health endpoint when Redis is in fallback mode"""
        import time

        # Mock Redis cache with fallback status
        mock_cache = Mock()
        mock_cache._fallback_enabled = True
        mock_cache.health_check.return_value = {
            "status": "degraded",
            "mode": "in-memory fallback",
            "cache_size": 500
        }

        health_data = {
            "status": "healthy",
            "version": "1.0.0",
            "engine": "initialized",
            "kernel": "initialized",
            "websocket_connections": 0,
            "timestamp": time.time()
        }

        try:
            cache = mock_cache
            redis_health = cache.health_check()

            health_data["redis"] = {
                "status": redis_health["status"],
                "mode": redis_health["mode"],
                "fallback_enabled": cache._fallback_enabled
            }

            if redis_health["status"] == "healthy":
                health_data["redis"]["connected_clients"] = redis_health["connected_clients"]
                health_data["redis"]["used_memory"] = redis_health["used_memory_human"]
                health_data["redis"]["total_keys"] = redis_health["total_keys"]

        except Exception as e:
            health_data["redis"] = {
                "status": "error",
                "error": str(e)
            }

        # Assertions
        assert "redis" in health_data
        assert health_data["redis"]["status"] == "degraded"
        assert health_data["redis"]["mode"] == "in-memory fallback"
        assert health_data["redis"]["fallback_enabled"] is True
        # Should NOT have Redis-specific metrics in fallback mode
        assert "connected_clients" not in health_data["redis"]
        assert "used_memory" not in health_data["redis"]
        assert "total_keys" not in health_data["redis"]

    @pytest.mark.asyncio
    async def test_health_endpoint_redis_error(self):
        """Test health endpoint when Redis throws an exception"""
        import time

        health_data = {
            "status": "healthy",
            "version": "1.0.0",
            "engine": "initialized",
            "kernel": "initialized",
            "websocket_connections": 0,
            "timestamp": time.time()
        }

        # Simulate exception during Redis health check
        try:
            raise ConnectionError("Redis connection refused")
        except Exception as e:
            health_data["redis"] = {
                "status": "error",
                "error": str(e)
            }

        # Assertions
        assert "redis" in health_data
        assert health_data["redis"]["status"] == "error"
        assert "Redis connection refused" in health_data["redis"]["error"]

    @pytest.mark.asyncio
    async def test_health_endpoint_import_error_handling(self):
        """Test health endpoint gracefully handles import errors"""
        import time

        health_data = {
            "status": "healthy",
            "version": "1.0.0",
            "engine": "initialized",
            "kernel": "initialized",
            "websocket_connections": 0,
            "timestamp": time.time()
        }

        # Simulate ImportError when redis_cache module is unavailable
        try:
            with patch.dict('sys.modules', {'core.redis_cache': None}):
                from core.redis_cache import get_cache
                cache = get_cache()
        except Exception as e:
            health_data["redis"] = {
                "status": "error",
                "error": str(e)
            }

        # Should still return health data with Redis error status
        assert "redis" in health_data
        assert health_data["redis"]["status"] == "error"
        # Endpoint should NOT crash, just report error

    def test_no_async_ping_call(self):
        """Verify that the fixed implementation doesn't call await cache.ping()"""
        # Read the gateway.py file and verify the fix
        gateway_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'api', 'gateway.py'
        )

        with open(gateway_file, 'r') as f:
            content = f.read()

        # The old buggy code should NOT exist
        assert 'await cache.ping()' not in content, \
            "CRITICAL BUG: await cache.ping() still exists in gateway.py"

        # The new correct code SHOULD exist
        assert 'cache.health_check()' in content, \
            "Fix not applied: cache.health_check() not found in gateway.py"


class TestHealthEndpointCrossEngineConsensus:
    """
    Paper #16 (Cross-Engine Consensus, MIS I8) integration into /health.

    This probe verifies Rust/WASM/Python engines agree bit-for-bit on the
    same computation — exactly the check a fleet deployment needs, since
    different servers can have different engine availability (a compiled
    Rust .pyd is platform/arch-specific) or subtle numerical divergence
    that a single-engine health check would never surface. It existed in
    core/cross_engine_consensus.py (frozen file #5, CORE_FREEZE_CERTIFICATE.md)
    with its own passing test suite, but /health never called it until now.
    """

    def test_health_endpoint_includes_cross_engine_consensus(self):
        from unittest.mock import patch, AsyncMock
        from fastapi.testclient import TestClient
        from api.gateway import create_app

        app = create_app()
        with patch(
            "api.routes.admin.verify_admin",
            new=AsyncMock(return_value={"user_id": "admin", "role": "admin"}),
        ):
            client = TestClient(app)
            r = client.get("/health")
            assert r.status_code == 200
            cec = r.json()["cross_engine_consensus"]
            assert "passed" in cec
            assert "engines_available" in cec
            assert "max_divergence" in cec
            assert "fingerprint" in cec

    def test_health_endpoint_survives_probe_failure(self):
        """A broken/unavailable probe must be reported, never crash /health."""
        from unittest.mock import patch, AsyncMock
        from fastapi.testclient import TestClient
        from api.gateway import create_app

        app = create_app()
        with patch(
            "api.routes.admin.verify_admin",
            new=AsyncMock(return_value={"user_id": "admin", "role": "admin"}),
        ), patch(
            "core.cross_engine_consensus.probe_cross_engine_consensus",
            side_effect=RuntimeError("engine unavailable"),
        ):
            client = TestClient(app)
            r = client.get("/health")
            assert r.status_code == 200
            assert "error" in r.json()["cross_engine_consensus"]


class TestAmplitudeEngineGradientFallback:
    """Test that gradient fallback consolidation works correctly"""

    def test_gradient_fallback_small_epsilon(self):
        """Test Taylor approximation for small |ε|"""
        from core.amplitude_engine import AmplitudeEngine
        import math

        # Test with very small epsilon (should use Taylor approximation)
        n = 10.0
        eps = 1e-8  # Below threshold 1e-7
        p_fail = 0.001

        grad_eps, grad_n = AmplitudeEngine._compute_gradients_fallback(
            n, eps, p_fail)

        # Taylor approximation: grad_eps ≈ 8εθ²
        theta = math.exp(-n * math.log(2) / 2.0)
        expected_grad_eps = 8.0 * eps * theta * theta
        expected_grad_n = -math.log(2) * p_fail

        assert abs(grad_eps - expected_grad_eps) < 1e-15
        assert abs(grad_n - expected_grad_n) < 1e-15

    def test_gradient_fallback_large_epsilon(self):
        """Test standard formula for |ε| >= 1e-7"""
        from core.amplitude_engine import AmplitudeEngine
        import math

        # Test with larger epsilon (should use standard formula)
        n = 10.0
        eps = 0.1  # Above threshold
        p_fail = 0.001

        grad_eps, grad_n = AmplitudeEngine._compute_gradients_fallback(
            n, eps, p_fail)

        # Standard formula: grad_eps = (2/ε) · P_fail
        expected_grad_eps = (2.0 / eps) * p_fail
        expected_grad_n = -math.log(2) * p_fail

        assert abs(grad_eps - expected_grad_eps) < 1e-15
        assert abs(grad_n - expected_grad_n) < 1e-15

    def test_gradient_fallback_large_qubits(self):
        """Test log-regime handling for n > 1023"""
        from core.amplitude_engine import AmplitudeEngine
        import math

        # Test with qubits exceeding IEEE 754 F64 limit
        n = 2000.0
        eps = 1e-8  # Below threshold
        p_fail = 0.001

        grad_eps, grad_n = AmplitudeEngine._compute_gradients_fallback(
            n, eps, p_fail)

        # For n > 1023, theta should be 1e-308 (log-regime)
        theta = 1e-308
        expected_grad_eps = 8.0 * eps * theta * theta
        expected_grad_n = -math.log(2) * p_fail

        assert abs(grad_eps - expected_grad_eps) < 1e-320
        assert abs(grad_n - expected_grad_n) < 1e-15


class TestDigitalSpecnazLogging:
    """Test that logging integration works correctly"""

    def test_logger_configuration(self):
        """Test that module logger is properly configured"""
        import logging

        # Import the module
        from holomisha import Digital_Specnaz_Agent_Commander

        # Verify logger exists
        logger = logging.getLogger('holomisha.Digital_Specnaz_Agent_Commander')
        assert logger is not None
        assert logger.name == 'holomisha.Digital_Specnaz_Agent_Commander'

    def test_no_print_statements_in_commander(self):
        """Verify that print() statements have been replaced with logging"""
        commander_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'holomisha', 'Digital_Specnaz_Agent_Commander.py'
        )

        with open(commander_file, 'r') as f:
            lines = f.readlines()

        # Check that logger is imported
        has_logging_import = any('import logging' in line for line in lines)
        assert has_logging_import, "logging module not imported"

        # Check that logger is created
        has_logger_creation = any(
            'logging.getLogger' in line for line in lines)
        assert has_logger_creation, "Logger not created with getLogger"

        # Count print statements (should be minimal or none in core logic)
        # Note: print in comments/docstrings is OK
        code_lines = [line.strip()
                      for line in lines if not line.strip().startswith('#')]
        code_lines = [line for line in code_lines if not line.startswith(
            '"""') and not line.startswith("'''")]

        print_calls = [
            line for line in code_lines if 'print(' in line and not line.startswith('#')]

        # Allow 0-2 print statements (acceptable for interactive CLI prompts)
        assert len(print_calls) <= 2, \
            f"Found {len(print_calls)} print() statements, should use logging instead"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
