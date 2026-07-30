"""
Circuit Breaker Integration Tests

Tests the Redis circuit breaker pattern under various failure scenarios.

Author: CTO A.B.S.O.L.U.T.E.
Date: May 10, 2026
Classification: ULTRA-SECRET
"""

import pytest
import time
import threading
from unittest.mock import Mock, patch, MagicMock

from utils.circuit_breaker import CircuitBreaker, CircuitBreakerError, CircuitState


class TestCircuitBreaker:
    """Test circuit breaker state transitions and behavior."""

    def test_initial_state_closed(self):
        """Circuit breaker starts in CLOSED state."""
        cb = CircuitBreaker(name="test", failure_threshold=3)
        assert cb.state == CircuitState.CLOSED

    def test_closed_to_open_after_failures(self):
        """Circuit opens after reaching failure threshold."""
        cb = CircuitBreaker(
            name="test", failure_threshold=3, recovery_timeout=1)

        # Simulate 3 consecutive failures
        for _ in range(3):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Circuit should be OPEN
        assert cb.state == CircuitState.OPEN

    def test_open_rejects_requests(self):
        """OPEN circuit rejects all requests immediately."""
        cb = CircuitBreaker(
            name="test", failure_threshold=1, recovery_timeout=10)

        # Trigger failure to open circuit
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert cb.state == CircuitState.OPEN

        # Next request should be rejected immediately
        with pytest.raises(CircuitBreakerError) as exc_info:
            cb.call(lambda: "success")

        assert "circuit breaker" in str(exc_info.value).lower()
        assert "open" in str(exc_info.value).lower()

    def test_open_to_half_open_after_timeout(self):
        """Circuit transitions to HALF_OPEN after recovery timeout."""
        cb = CircuitBreaker(
            name="test", failure_threshold=1, recovery_timeout=0.1)

        # Open circuit
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert cb.state == CircuitState.OPEN

        # Wait for recovery timeout
        time.sleep(0.15)

        # Should transition to HALF_OPEN on next check
        assert cb.state == CircuitState.HALF_OPEN

    def test_half_open_to_closed_after_successes(self):
        """Circuit closes after successful requests in HALF_OPEN."""
        cb = CircuitBreaker(
            name="test",
            failure_threshold=1,
            recovery_timeout=0.1,
            success_threshold=2
        )

        # Open circuit
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Wait for recovery
        time.sleep(0.15)
        assert cb.state == CircuitState.HALF_OPEN

        # 2 successful calls should close circuit
        result1 = cb.call(lambda: "success1")
        assert result1 == "success1"
        assert cb.state == CircuitState.HALF_OPEN  # Not yet

        result2 = cb.call(lambda: "success2")
        assert result2 == "success2"
        assert cb.state == CircuitState.CLOSED  # Now closed!

    def test_half_open_to_open_on_failure(self):
        """Any failure in HALF_OPEN sends circuit back to OPEN."""
        cb = CircuitBreaker(
            name="test",
            failure_threshold=1,
            recovery_timeout=0.1,
            success_threshold=3
        )

        # Open circuit
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Wait for recovery
        time.sleep(0.15)
        assert cb.state == CircuitState.HALF_OPEN

        # One success, then failure
        cb.call(lambda: "success")
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail again")))

        # Should be back to OPEN
        assert cb.state == CircuitState.OPEN

    def test_manual_reset(self):
        """Manual reset returns circuit to CLOSED state."""
        cb = CircuitBreaker(
            name="test", failure_threshold=1, recovery_timeout=10)

        # Open circuit
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert cb.state == CircuitState.OPEN

        # Manual reset
        cb.reset()
        assert cb.state == CircuitState.CLOSED
        assert cb._failure_count == 0

    def test_get_stats(self):
        """Circuit breaker provides accurate statistics."""
        cb = CircuitBreaker(
            name="redis",
            failure_threshold=5,
            recovery_timeout=30,
            success_threshold=3
        )

        stats = cb.get_stats()

        assert stats["name"] == "redis"
        assert stats["state"] == "closed"
        assert stats["failure_threshold"] == 5
        assert stats["recovery_timeout"] == 30
        assert stats["success_threshold"] == 3
        assert stats["failure_count"] == 0

    def test_thread_safety(self):
        """Circuit breaker is thread-safe under concurrent access."""
        cb = CircuitBreaker(
            name="test", failure_threshold=100, recovery_timeout=1)
        errors = []

        def worker():
            try:
                for _ in range(50):
                    cb.call(lambda: "success")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Should have no errors
        assert len(errors) == 0
        assert cb.state == CircuitState.CLOSED


class TestRedisCircuitBreakerIntegration:
    """Test Redis cache with circuit breaker integration."""

    @patch('core.redis_cache.redis.Redis')
    def test_redis_get_with_circuit_breaker(self, mock_redis_class):
        """Redis GET routes through circuit breaker."""
        from core.redis_cache import RedisCacheManager

        # Mock successful Redis connection
        mock_client = Mock()
        mock_client.ping.return_value = True
        mock_redis_class.return_value = mock_client

        cache = RedisCacheManager(host="localhost", port=6379)

        # Successful GET
        mock_client.get.return_value = '{"data": "value"}'
        result = cache.get("test_key")

        assert result == {"data": "value"}
        mock_client.get.assert_called_once()

    @patch('core.redis_cache.redis.Redis')
    def test_redis_fails_opens_circuit(self, mock_redis_class):
        """Repeated Redis failures open circuit breaker."""
        from core.redis_cache import RedisCacheManager

        # Mock successful connection
        mock_client = Mock()
        mock_client.ping.return_value = True
        mock_redis_class.return_value = mock_client

        cache = RedisCacheManager(host="localhost", port=6379)

        # Simulate 5 consecutive Redis failures
        mock_client.get.side_effect = Exception("Redis down")

        for _ in range(5):
            cache.get("test_key")  # Should fallback to in-memory

        # Circuit should now be OPEN
        assert cache._circuit_breaker.state == CircuitState.OPEN

        # Next call should fast-fail (no Redis attempt)
        mock_client.get.reset_mock()
        result = cache.get("test_key")

        # Should use fallback without calling Redis
        # (circuit breaker rejected the call)
        assert result is None  # Fallback cache miss


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
