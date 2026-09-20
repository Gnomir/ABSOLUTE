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
        success_threshold: int = 3,
        on_recovered: Optional[Callable[[], None]] = None,
        redis_client_factory: Optional[Callable[[], Any]] = None,
    ):
        """
        Initialize circuit breaker.

        Args:
            name: Identifier for logging/monitoring
            failure_threshold: Consecutive failures before opening circuit
            recovery_timeout: Seconds to wait before testing recovery
            success_threshold: Consecutive successes to close circuit
            on_recovered: Optional callback fired exactly once, at the
                HALF_OPEN -> CLOSED transition (the only real "service is
                back" moment -- OPEN never jumps straight to CLOSED, it
                always passes through HALF_OPEN first). K-328 (19.09.2026,
                audit/findings/K.md) uses this on the shared `postgresql`
                breaker to trigger the failover mirror's recovery sync
                event-driven, not on a timer. Called synchronously, under
                the lock, so it must be fast/non-blocking (e.g. schedule
                an asyncio task, don't await real work here) -- any
                exception it raises is caught and logged, never allowed
                to break the breaker's own state transition.
            redis_client_factory: K-335 (20.09.2026, audit/findings/K.md).
                Optional zero-arg callable returning a redis-py client
                (e.g. `lambda: core.redis_cache.get_cache().client`).
                When given, state/counters are shared via Redis instead
                of staying local to one process -- closes the gap K-328
                documented: Dockerfile.prod runs 4 independent gunicorn
                workers, each with its own Python process and therefore
                its own otherwise-unrelated in-memory breaker, so up to
                ~4x failure_threshold real failures could occur before
                every worker started routing to the SQLite mirror. Falls
                back to plain in-memory behavior (unchanged from before
                this parameter existed) whenever the factory returns None
                or raises -- the same best-effort degradation already
                established for notification_scheduler.py's cross-worker
                lock. Leave unset for breakers that must NOT depend on
                Redis, e.g. the `redis` breaker itself (storing Redis's
                own health state IN Redis would be circular).
        """
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.success_threshold = success_threshold
        self.on_recovered = on_recovered
        self._redis_client_factory = redis_client_factory
        self._redis_key = f"circuitbreaker:{name}"

        self.__state = CircuitState.CLOSED
        self.__failure_count = 0
        self.__success_count = 0
        self.__last_failure_time: Optional[float] = None
        self._lock = threading.RLock()

        logger.info(
            f"CircuitBreaker '{name}' initialized: "
            f"failure_threshold={failure_threshold}, "
            f"recovery_timeout={recovery_timeout}s"
            + (", Redis-shared across workers" if redis_client_factory else "")
        )

    # ── K-335: Redis-backed shared state (best-effort, see redis_client_factory
    # above) ─────────────────────────────────────────────────────────────────

    def _redis(self):
        """Best-effort client resolution -- never raises, callers treat
        None exactly like "Redis unavailable right now", degrading to
        this breaker's local cache for that one operation."""
        if self._redis_client_factory is None:
            return None
        try:
            return self._redis_client_factory()
        except Exception:
            return None

    def _redis_load(self) -> None:
        """Refresh the local cache from Redis (single HGETALL). Any
        failure leaves the existing local cache untouched -- a Redis
        blip degrades this one read to per-process state, not a crash."""
        client = self._redis()
        if client is None:
            return
        try:
            data = client.hgetall(self._redis_key)
        except Exception:
            return
        if not data:
            return

        def _d(v):
            return v.decode() if isinstance(v, bytes) else v

        data = {_d(k): _d(v) for k, v in data.items()}
        if data.get("state"):
            try:
                self.__state = CircuitState(data["state"])
            except ValueError:
                pass
        if data.get("failure_count") not in (None, ""):
            self.__failure_count = int(data["failure_count"])
        if data.get("success_count") not in (None, ""):
            self.__success_count = int(data["success_count"])
        if data.get("last_failure_time"):
            self.__last_failure_time = float(data["last_failure_time"])

    def _redis_save(self, **fields) -> None:
        """Best-effort write-through of absolute (not incremental)
        values -- safe as a plain HSET since nothing here accumulates."""
        client = self._redis()
        if client is None:
            return
        mapping = {}
        for k, v in fields.items():
            if v is None:
                mapping[k] = ""
            elif isinstance(v, CircuitState):
                mapping[k] = v.value
            else:
                mapping[k] = str(v)
        try:
            client.hset(self._redis_key, mapping=mapping)
        except Exception:
            pass

    def _redis_incr_failure_count(self) -> int:
        """Atomic HINCRBY -- returns the true, globally-correct count
        across every worker sharing this key, not a locally-computed
        `+1` that could lose a concurrent worker's own increment. Falls
        back to a local `+1` (best-effort, not atomic) only when Redis
        itself is unreachable for this specific call."""
        client = self._redis()
        if client is not None:
            try:
                new_val = int(client.hincrby(self._redis_key, "failure_count", 1))
                self.__failure_count = new_val
                return new_val
            except Exception:
                pass
        self.__failure_count += 1
        return self.__failure_count

    def _redis_incr_success_count(self) -> int:
        """Same as _redis_incr_failure_count(), for success_count."""
        client = self._redis()
        if client is not None:
            try:
                new_val = int(client.hincrby(self._redis_key, "success_count", 1))
                self.__success_count = new_val
                return new_val
            except Exception:
                pass
        self.__success_count += 1
        return self.__success_count

    @property
    def _state(self) -> CircuitState:
        # The one place that refreshes from Redis: every public method
        # (state/.call()/record_success()/record_failure()/get_stats())
        # reads self._state first thing, under the lock, so one HGETALL
        # here keeps failure_count/success_count/last_failure_time fresh
        # too for the rest of that same call without extra round trips.
        self._redis_load()
        return self.__state

    @_state.setter
    def _state(self, value: CircuitState) -> None:
        self.__state = value
        self._redis_save(state=value)

    @property
    def _failure_count(self) -> int:
        return self.__failure_count

    @_failure_count.setter
    def _failure_count(self, value: int) -> None:
        self.__failure_count = value
        self._redis_save(failure_count=value)

    @property
    def _success_count(self) -> int:
        return self.__success_count

    @_success_count.setter
    def _success_count(self, value: int) -> None:
        self.__success_count = value
        self._redis_save(success_count=value)

    @property
    def _last_failure_time(self) -> Optional[float]:
        return self.__last_failure_time

    @_last_failure_time.setter
    def _last_failure_time(self, value: Optional[float]) -> None:
        self.__last_failure_time = value
        self._redis_save(last_failure_time=value)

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

    def record_success(self) -> None:
        """Public, lock-safe entry point for callers that manage their own
        try/except around a call instead of using .call() -- e.g.
        api/db/database.py::get_db() and api/db/failover.py::
        get_resilient_session() (K-328, 19.09.2026, audit/findings/K.md).

        Found live: get_db() has called this exact method name since it
        was written, but no public record_success()/record_failure() ever
        existed on this class (only the private _on_success()/_on_failure(),
        meant to be called under .call()'s own lock) -- every request that
        went through Depends(get_db) hit AttributeError here, AFTER its own
        DB work had already committed successfully, turning a real success
        into a 500 for the caller.
        """
        with self._lock:
            self._check_state_transition()
            self._on_success()

    def record_failure(self) -> None:
        """Public, lock-safe counterpart to record_success() -- see its
        docstring for the same root-cause writeup."""
        with self._lock:
            self._check_state_transition()
            self._on_failure()

    def _on_success(self):
        """Record successful execution (must be called with lock held)."""
        if self._state == CircuitState.HALF_OPEN:
            # K-335: atomic HINCRBY when Redis-backed, not a plain += 1 --
            # a locally-computed increment could lose another worker's
            # own concurrent success under the shared key.
            self._redis_incr_success_count()
            if self._success_count >= self.success_threshold:
                logger.info(
                    f"CircuitBreaker '{self.name}': "
                    f"HALF_OPEN → CLOSED (recovery confirmed)"
                )
                self._state = CircuitState.CLOSED
                self._failure_count = 0
                self._success_count = 0
                if self.on_recovered is not None:
                    try:
                        self.on_recovered()
                    except Exception:
                        logger.exception(
                            f"CircuitBreaker '{self.name}': on_recovered callback failed"
                        )

        elif self._state == CircuitState.CLOSED:
            # Reset failure count on success
            self._failure_count = 0

    def _on_failure(self):
        """Record failed execution (must be called with lock held)."""
        # K-335: atomic HINCRBY when Redis-backed -- see _on_success()'s
        # own comment for why a plain += 1 is unsafe here.
        self._redis_incr_failure_count()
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
