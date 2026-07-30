"""
Circuit Breaker Pattern for External Dependencies

Purpose: Prevent cascading failures when Redis/database become unavailable.
Implements the Circuit Breaker pattern with three states:
  - CLOSED: Normal operation, requests flow through
  - OPEN: Service unavailable, fast-fail without attempting connection
  - HALF_OPEN: Testing if service recovered, limited requests allowed

Author: CTO A.B.S.O.L.U.T.E.
Date: May 10, 2026
Classification: ULTRA-SECRET
"""

import threading
import time
import logging
from typing import Optional, Callable, Any
from enum import Enum

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"          # Normal operation
    OPEN = "open"              # Service unavailable, fast-fail
    HALF_OPEN = "half_open"    # Testing recovery


class CircuitBreakerError(Exception):
    """Raised when circuit breaker is open and request is rejected."""
    pass


class CircuitBreaker:
    """
    Circuit breaker for external service dependencies (Redis, DB, etc.).

    State Transitions:
    CLOSED → OPEN: After `failure_threshold` consecutive failures
    OPEN → HALF_OPEN: After `recovery_timeout` seconds
    HALF_OPEN → CLOSED: After `success_threshold` consecutive successes
    HALF_OPEN → OPEN: On any failure

    Usage:
        breaker = CircuitBreaker(
            name="redis",
            failure_threshold=5,
            recovery_timeout=30,
            success_threshold=3
        )

        try:
            result = breaker.call(redis_client.get, "key")
        except CircuitBreakerError:
            # Fast-failed, use fallback
            result = fallback_value
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: int = 30,
        success_threshold: int = 3
    ):
        """
        Initialize circuit breaker.

        Args:
            name: Identifier for logging/monitoring
            failure_threshold: Consecutive failures before opening circuit
            recovery_timeout: Seconds to wait before testing recovery
            success_threshold: Consecutive successes to close circuit
        """
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.success_threshold = success_threshold

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None
        self._lock = threading.RLock()

        logger.info(
            f"CircuitBreaker '{name}' initialized: "
            f"failure_threshold={failure_threshold}, "
            f"recovery_timeout={recovery_timeout}s"
        )

    @property
    def state(self) -> CircuitState:
        """Get current circuit state (thread-safe)."""
        with self._lock:
            self._check_state_transition()
            return self._state

    def _check_state_transition(self):
        """
        Check if state should transition (must be called with lock held).

        OPEN → HALF_OPEN: If recovery_timeout has elapsed
        """
        if self._state == CircuitState.OPEN and self._last_failure_time:
            elapsed = time.time() - self._last_failure_time
            if elapsed >= self.recovery_timeout:
                logger.info(
                    f"CircuitBreaker '{self.name}': "
                    f"OPEN → HALF_OPEN (recovery timeout elapsed)"
                )
                self._state = CircuitState.HALF_OPEN
                self._success_count = 0

    def call(self, func: Callable, *args, **kwargs) -> Any:
        """
        Execute function through circuit breaker.

        Args:
            func: Function to execute
            *args: Positional arguments
            **kwargs: Keyword arguments

        Returns:
            Function result

        Raises:
            CircuitBreakerError: If circuit is open
            Exception: If function raises and circuit allows execution
        """
        with self._lock:
            self._check_state_transition()

            if self._state == CircuitState.OPEN:
                logger.warning(
                    f"CircuitBreaker '{self.name}': "
                    f"OPEN — rejecting request (fast-fail)"
                )
                raise CircuitBreakerError(
                    f"Circuit breaker '{self.name}' is open — "
                    f"service unavailable"
                )

            # CLOSED or HALF_OPEN: attempt execution
            try:
                result = func(*args, **kwargs)
                self._on_success()
                return result

            except Exception as e:
                self._on_failure()
                raise

    def _on_success(self):
        """Record successful execution (must be called with lock held)."""
        if self._state == CircuitState.HALF_OPEN:
            self._success_count += 1
            if self._success_count >= self.success_threshold:
                logger.info(
                    f"CircuitBreaker '{self.name}': "
                    f"HALF_OPEN → CLOSED (recovery confirmed)"
                )
                self._state = CircuitState.CLOSED
                self._failure_count = 0
                self._success_count = 0

        elif self._state == CircuitState.CLOSED:
            # Reset failure count on success
            self._failure_count = 0

    def _on_failure(self):
        """Record failed execution (must be called with lock held)."""
        self._failure_count += 1
        self._last_failure_time = time.time()

        if self._state == CircuitState.HALF_OPEN:
            # Any failure in HALF_OPEN → back to OPEN
            logger.warning(
                f"CircuitBreaker '{self.name}': "
                f"HALF_OPEN → OPEN (recovery test failed)"
            )
            self._state = CircuitState.OPEN

        elif self._state == CircuitState.CLOSED:
            if self._failure_count >= self.failure_threshold:
                logger.error(
                    f"CircuitBreaker '{self.name}': "
                    f"CLOSED → OPEN (failure threshold reached: "
                    f"{self._failure_count})"
                )
                self._state = CircuitState.OPEN

    def reset(self):
        """Manually reset circuit breaker to CLOSED state."""
        with self._lock:
            logger.info(
                f"CircuitBreaker '{self.name}': manual reset to CLOSED"
            )
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._success_count = 0
            self._last_failure_time = None

    def get_stats(self) -> dict:
        """Get circuit breaker statistics."""
        with self._lock:
            return {
                "name": self.name,
                "state": self._state.value,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "last_failure_time": self._last_failure_time,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout,
                "success_threshold": self.success_threshold
            }


# Import threading at module level
