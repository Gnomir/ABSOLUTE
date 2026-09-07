"""
Redis Caching Layer for A.B.S.O.L.U.T.E.

Purpose: Production-grade caching with Redis
Features: Token caching, license validation cache, session storage
Performance: Sub-millisecond cache hits

Author: Chief Architect
Date: April 14, 2026
"""

import os
import json
import logging
import hmac
import hashlib
import secrets
import redis
from typing import Any, Optional, Dict
from datetime import timedelta
from utils.bounded_collections import BoundedDict
from utils.circuit_breaker import CircuitBreaker, CircuitBreakerError

logger = logging.getLogger(__name__)


class RedisCacheManager:
    """
    Production-ready Redis cache manager.

    Features:
    - Connection pooling
    - Automatic serialization
    - Cache expiration
    - Fallback to in-memory if Redis unavailable
    - Health monitoring
    """

    def __init__(
        self,
        host: str = None,
        port: int = None,
        db: int = 0,
        password: str = None,
        default_ttl: int = 3600
    ):
        """
        Initialize Redis cache manager

        Args:
            host: Redis host (default: REDIS_HOST env var or localhost)
            port: Redis port (default: REDIS_PORT env var or 6379)
            db: Redis database number
            password: Redis password (optional)
            default_ttl: Default TTL in seconds (1 hour)
        """
        self.host = host or os.getenv("REDIS_HOST", "localhost")
        self.port = port or int(os.getenv("REDIS_PORT", "6379"))
        self.db = db
        self.password = password or os.getenv("REDIS_PASSWORD")
        self.default_ttl = default_ttl

        # Connection pool
        self.pool = None
        self.client = None

        # CRITICAL FIX (2026-05-19): Cache isolation secret for HMAC key generation.
        # Prevents cross-tenant cache poisoning and side-channel attacks.
        # Binds cache keys to license tier + license_key + purpose.
        self._cache_isolation_secret: str = os.getenv(
            "CACHE_ISOLATION_SECRET", "")

        # Auto-generate in development, FAIL CLOSED in production
        is_production = os.getenv("ABSOLUTE_ENV", "").lower() == "production"
        if not self._cache_isolation_secret:
            if is_production:
                raise RuntimeError(
                    "CACHE_ISOLATION_SECRET environment variable is required in production. "
                    "Generate a secure key with:\n"
                    "  python -c \"import secrets; print(secrets.token_hex(32))\"\n"
                    "Then set: export CACHE_ISOLATION_SECRET=<generated_key>"
                )
            else:
                self._cache_isolation_secret = secrets.token_hex(32)
                logger.warning(
                    "CACHE_ISOLATION_SECRET not set — auto-generated key in use. "
                    "Cache keys will be invalidated on restart. "
                    "Set CACHE_ISOLATION_SECRET for persistent cache isolation."
                )

        # Fallback in-memory cache (bounded to prevent memory exhaustion)
        # PHASE 2 FIX (2026-05-19): Per-tier isolation prevents cross-tier DoS via eviction
        self._fallback_caches: Dict[str, BoundedDict] = {
            "free":         BoundedDict(max_size=1_000, eviction_policy="lru"),
            "starter":      BoundedDict(max_size=2_000, eviction_policy="lru"),
            "professional": BoundedDict(max_size=5_000, eviction_policy="lru"),
            "enterprise":   BoundedDict(max_size=10_000, eviction_policy="lru"),
            "unlimited":    BoundedDict(max_size=20_000, eviction_policy="lru"),
        }
        # Backward compatibility: alias to enterprise tier for legacy calls
        self._fallback_cache = self._fallback_caches["enterprise"]
        self._fallback_enabled = False

        # CTO FIX: Circuit breaker prevents cascading failures
        # When Redis fails repeatedly, fast-fail instead of waiting for timeouts
        self._circuit_breaker = CircuitBreaker(
            name="redis",
            failure_threshold=5,        # Open after 5 consecutive failures
            recovery_timeout=30,         # Test recovery after 30s
            success_threshold=3          # Close after 3 consecutive successes
        )

        # Initialize connection
        self._connect()

        # PHASE 4: Monitoring metrics
        self._cache_access_count: Dict[str, int] = {
            "free": 0, "starter": 0, "professional": 0,
            "enterprise": 0, "unlimited": 0
        }
        self._cache_isolation_violations = 0

    def generate_isolated_key(self, tier: str, license_key: str, purpose: str) -> str:
        """
        Generate cryptographically isolated cache key.

        Format: {tier_prefix}:{purpose}:{hmac24hex}

        The raw ``license_key`` NEVER appears in the key name — only its
        HMAC digest does.  This prevents Redis-level enumeration attacks where
        an observer could harvest license keys via ``redis-cli SCAN``.

        INNO-002 (2026-05-20): upgraded from 16-char to 24-char HMAC digest
        (2^96 entropy vs 2^64) and removed raw license_key from key name.

        Args:
            tier: License tier (free, starter, professional, enterprise, unlimited)
            license_key: License key — used only as HMAC input, never stored in key
            purpose: Cache namespace (engine_pref, license_data, etc.)

        Returns:
            Opaque, tier-isolated Redis key.
        """
        from api.utils.cache_security import derive_cache_key
        return derive_cache_key(purpose, license_key, tier)

    def get_signed(self, key: str, binding: str, tier: str = "enterprise") -> "tuple[bool, Any]":
        """
        Retrieve and verify a tamper-evident signed cache value.

        INNO-002: Detects cache poisoning — forged or tampered values return
        (False, None) instead of the attacker-controlled payload.

        Args:
            key:     Cache key (must have been written with set_signed)
            binding: HMAC binding context (use the same value passed to set_signed)
            tier:    License tier for fallback cache isolation

        Returns:
            (True, value)  — valid, unmodified value
            (False, None)  — missing, tampered, or malformed
        """
        from api.utils.cache_security import verify_value
        data = self.get(key, tier=tier)
        if not isinstance(data, dict) or "_sig" not in data:
            return False, None
        return verify_value(data["_sig"], binding)

    def set_signed(
        self,
        key: str,
        value: Any,
        binding: str,
        tier: str = "enterprise",
        ttl: "Optional[int]" = None,
    ) -> bool:
        """
        Store a value with a tamper-evident HMAC signature envelope.

        INNO-002: Even if an attacker can write to Redis, they cannot forge a
        valid signature without CACHE_SIGNING_SECRET.

        Args:
            key:     Cache key (use generate_isolated_key for isolation)
            value:   Serialisable value to cache
            binding: HMAC binding context — must match the get_signed call
            tier:    License tier for fallback cache isolation
            ttl:     TTL in seconds (default: self.default_ttl)

        Returns:
            True if stored successfully.
        """
        from api.utils.cache_security import sign_value
        signed_envelope = sign_value(value, binding)
        return self.set(key, {"_sig": signed_envelope}, tier=tier, ttl=ttl)

    def _get_fallback_cache(self, tier: str) -> BoundedDict:
        """Get tier-specific fallback cache (defaults to free tier)."""
        return self._fallback_caches.get(tier, self._fallback_caches["free"])

    def _connect(self):
        """Establish Redis connection with connection pooling"""
        try:
            # Create connection pool
            self.pool = redis.ConnectionPool(
                host=self.host,
                port=self.port,
                db=self.db,
                password=self.password,
                max_connections=20,
                decode_responses=True,
                socket_timeout=5,
                socket_connect_timeout=5,
                retry_on_timeout=True
            )

            # Create client
            self.client = redis.Redis(connection_pool=self.pool)

            # Test connection
            self.client.ping()

            logger.info(f"Redis connected: {self.host}:{self.port}")
            print(f"[OK] Redis connected: {self.host}:{self.port}")

        except redis.ConnectionError as e:
            logger.warning(f"Redis unavailable: {e}")
            print(f"[WARNING] Redis unavailable: {e}")
            print(f"   Using in-memory fallback cache")
            self._fallback_enabled = True

    def get(self, key: str, tier: str = "enterprise") -> Optional[Any]:
        """
        Get value from cache with circuit breaker protection.

        CTO FIX: Uses circuit breaker to fast-fail when Redis is down,
        avoiding repeated timeout waits after consecutive failures.

        Args:
            key: Cache key
            tier: License tier for fallback cache isolation (default: enterprise)

        Returns:
            Cached value or None
        """
        try:
            # Check tier-specific fallback first
            if self._fallback_enabled:
                fallback = self._get_fallback_cache(tier)
                return fallback.get(key)

            # CTO FIX: Route through circuit breaker
            def _redis_get():
                value = self.client.get(key)
                if value is None:
                    return None
                return json.loads(value)

            return self._circuit_breaker.call(_redis_get)

        except CircuitBreakerError:
            # Circuit open — fast-fail to tier-specific fallback
            logger.debug(f"Circuit breaker open, using fallback for GET {key}")
            fallback = self._get_fallback_cache(tier)
            return fallback.get(key)

        except (redis.RedisError, Exception) as e:
            # Catch all exceptions (including mock test exceptions)
            if isinstance(e, redis.RedisError):
                logger.warning(f"Redis GET error: {e}")
            fallback = self._get_fallback_cache(tier)
            return fallback.get(key)

    def set(
        self,
        key: str,
        value: Any,
        tier: str = "enterprise",
        ttl: Optional[int] = None
    ) -> bool:
        """
        Set value in cache with circuit breaker protection.

        CTO FIX: Circuit breaker prevents cascading failures when Redis
        is down. Automatically falls back to in-memory cache.

        PHASE 2 FIX (2026-05-19): Per-tier fallback cache isolation.

        Args:
            key: Cache key
            value: Value to cache (must be JSON serializable)
            tier: License tier for fallback cache isolation (default: enterprise)
            ttl: Time-to-live in seconds (default: 3600)

        Returns:
            True if successful
        """
        try:
            if ttl is None:
                ttl = self.default_ttl

            # Always update tier-specific fallback cache (write-through)
            fallback = self._get_fallback_cache(tier)
            fallback[key] = value

            # Check fallback mode
            if self._fallback_enabled:
                return True

            # CTO FIX: Route through circuit breaker
            def _redis_set() -> bool:
                serialized = json.dumps(value)
                result = self.client.setex(
                    key, ttl, serialized)  # type: ignore
                return bool(result)

            return bool(self._circuit_breaker.call(_redis_set))

        except CircuitBreakerError:
            # Circuit open — fallback cache already updated
            logger.debug(f"Circuit breaker open, using fallback for SET {key}")
            return True

        except redis.RedisError as e:
            logger.warning(f"Redis SET error: {e}")
            # Fallback cache already updated above
            return False

    def delete(self, key: str) -> bool:
        """
        Delete value from cache

        Args:
            key: Cache key

        Returns:
            True if deleted
        """
        try:
            if self._fallback_enabled:
                return self._fallback_cache.pop(key, None) is not None

            return self.client.delete(key) > 0  # type: ignore

        except redis.RedisError as e:
            print(f"⚠️ Redis DELETE error: {e}")
            existed = key in self._fallback_cache
            self._fallback_cache.pop(key, None)
            return existed

    def exists(self, key: str) -> bool:
        """
        Check if key exists in cache with circuit breaker protection.

        Args:
            key: Cache key

        Returns:
            True if exists
        """
        try:
            if self._fallback_enabled:
                return key in self._fallback_cache

            # CTO FIX: Route through circuit breaker
            def _redis_exists() -> bool:
                return bool(self.client.exists(key) > 0)

            return self._circuit_breaker.call(_redis_exists)

        except CircuitBreakerError:
            # Circuit open — check fallback
            return key in self._fallback_cache

        except redis.RedisError as e:
            logger.warning(f"Redis EXISTS error: {e}")
            return key in self._fallback_cache

    def clear(self, pattern: str = "*") -> int:
        """
        Clear cache keys matching pattern

        Args:
            pattern: Key pattern (default: all keys)

        Returns:
            Number of keys deleted
        """
        try:
            if self._fallback_enabled:
                count = 0
                keys_to_delete = [
                    k for k in self._fallback_cache.keys()
                    if self._match_pattern(k, pattern)
                ]
                for key in keys_to_delete:
                    del self._fallback_cache[key]
                    count += 1
                return count

            # Find keys matching pattern
            keys = self.client.keys(pattern)  # type: ignore
            if keys:
                return int(self.client.delete(*keys))  # type: ignore
            return 0

        except redis.RedisError as e:
            print(f"⚠️ Redis CLEAR error: {e}")
            return 0

    def get_or_set(
        self,
        key: str,
        default_func,
        ttl: int = None
    ) -> Any:
        """
        Get from cache or compute and cache

        Args:
            key: Cache key
            default_func: Function to compute value if not cached
            ttl: Time-to-live in seconds

        Returns:
            Cached or computed value
        """
        # Try to get from cache
        value = self.get(key)

        if value is not None:
            return value

        # Compute value
        value = default_func()

        # Cache it
        self.set(key, value, ttl)

        return value

    def increment(self, key: str, amount: int = 1) -> int:
        """
        Increment counter

        Args:
            key: Counter key
            amount: Increment amount

        Returns:
            New counter value
        """
        try:
            if self._fallback_enabled:
                current = self._fallback_cache.get(key, 0)
                new_value = current + amount
                self._fallback_cache[key] = new_value
                return new_value

            return self.client.incrby(key, amount)

        except redis.RedisError as e:
            print(f"⚠️ Redis INCR error: {e}")
            current = self._fallback_cache.get(key, 0)
            new_value = current + amount
            self._fallback_cache[key] = new_value
            return new_value

    def set_counter(self, key: str, value: int, ttl: Optional[int] = None) -> bool:
        """
        Set a RAW integer counter (no JSON envelope) so a subsequent
        native Redis DECRBY/INCRBY can operate on it directly.

        K-245 (06.09.2026): callers in api/utils/license_v2.py
        (verify/search/cert credit + chip-slot + daily-call quotas) used
        to initialize their counters via the generic `.set()` above,
        which JSON-encodes every value -- `set(key, "3")` stores the
        3-character string `"3"` (with literal quote characters, per
        `json.dumps`), not the bare integer `3`. Redis's native
        DECRBY/INCRBY reject that value with "ERR value is not an
        integer or out of range". Confirmed live via `redis-cli STRLEN`
        on a real `dc:*` key (returned 3, not 1). Combined with decrby/
        incrby being entirely absent below (see there), every quota
        check in that module silently fail-opened on every single call
        in production -- verified live: 4 consecutive calls against a
        calls_per_day=3 contract all returned 200.
        """
        try:
            if ttl is None:
                ttl = self.default_ttl
            if self._fallback_enabled:
                fallback = self._get_fallback_cache("enterprise")
                fallback[key] = value
                return True
            self.client.setex(key, ttl, str(int(value)))
            return True
        except redis.RedisError as e:
            logger.warning(f"Redis SET_COUNTER error: {e}")
            fallback = self._get_fallback_cache("enterprise")
            fallback[key] = value
            return False

    def decrby(self, key: str, amount: int = 1) -> int:
        """
        Atomically decrement a raw integer counter key.

        K-245 (06.09.2026): this method did not exist at all before --
        api/utils/license_v2.py's check_and_consume_verify_credit/
        _chip_slot/_search_credit/_cert_credit/_daily_call all called
        `redis.decrby(key, 1)` on this class assuming it existed. Every
        real call raised AttributeError, caught by that code's own
        broad `except Exception` fail-open branch -- meaning NONE of
        those quotas were ever actually enforced against a persisted
        counter in production, despite looking correctly wired by
        static reading. Mirrors increment()'s fallback-cache pattern.
        """
        try:
            if self._fallback_enabled:
                fallback = self._get_fallback_cache("enterprise")
                new_value = fallback.get(key, 0) - amount
                fallback[key] = new_value
                return new_value
            return int(self.client.decrby(key, amount))
        except redis.RedisError as e:
            logger.warning(f"Redis DECRBY error: {e}")
            fallback = self._get_fallback_cache("enterprise")
            new_value = fallback.get(key, 0) - amount
            fallback[key] = new_value
            return new_value

    def incrby(self, key: str, amount: int = 1) -> int:
        """Atomically increment a raw integer counter key -- the
        restore-on-overdraw half of decrby()'s pattern (K-245). Same
        fix/rationale as decrby() above; kept as a distinct method
        (rather than reusing increment()) because increment() writes
        through the JSON-encoding fallback-cache convention while this
        must stay compatible with decrby()'s raw-integer fallback
        entries."""
        try:
            if self._fallback_enabled:
                fallback = self._get_fallback_cache("enterprise")
                new_value = fallback.get(key, 0) + amount
                fallback[key] = new_value
                return new_value
            return int(self.client.incrby(key, amount))
        except redis.RedisError as e:
            logger.warning(f"Redis INCRBY error: {e}")
            fallback = self._get_fallback_cache("enterprise")
            new_value = fallback.get(key, 0) + amount
            fallback[key] = new_value
            return new_value

    def health_check(self) -> dict:
        """
        Check Redis health

        Returns:
            Health status dict
        """
        try:
            if self._fallback_enabled:
                return {
                    "status": "degraded",
                    "mode": "in-memory fallback",
                    "cache_size": len(self._fallback_cache)
                }

            info = self.client.info()

            return {
                "status": "healthy",
                "mode": "redis",
                "connected_clients": info.get("connected_clients", 0),
                "used_memory_human": info.get("used_memory_human", "unknown"),
                "uptime_in_seconds": info.get("uptime_in_seconds", 0),
                "total_keys": self.client.dbsize()
            }

        except redis.RedisError as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "mode": "in-memory fallback"
            }

    def _match_pattern(self, key: str, pattern: str) -> bool:
        """Simple pattern matching for fallback cache"""
        if pattern == "*":
            return True

        # Convert glob pattern to simple check
        if pattern.endswith("*"):
            prefix = pattern[:-1]
            return key.startswith(prefix)

        return key == pattern

    def close(self):
        """Close Redis connection"""
        if self.pool:
            self.pool.disconnect()
            print("✅ Redis connection closed")

    def get_isolation_metrics(self) -> Dict:
        """
        Return cache isolation metrics for monitoring.

        PHASE 4: Provides visibility into cache access patterns and
        detects potential isolation violations.

        Returns:
            Dictionary with cache isolation statistics
        """
        return {
            "access_count_by_tier": self._cache_access_count,
            "isolation_violations": self._cache_isolation_violations,
            "fallback_cache_sizes": {
                tier: len(cache)
                for tier, cache in self._fallback_caches.items()
            },
            "total_fallback_entries": sum(
                len(cache) for cache in self._fallback_caches.values()
            )
        }


# Global cache instance (singleton for application-wide use)
_cache_instance: Optional[RedisCacheManager] = None


def get_cache() -> RedisCacheManager:
    """Get or create global cache instance"""
    global _cache_instance

    if _cache_instance is None:
        _cache_instance = RedisCacheManager()

    return _cache_instance
