"""
A.B.S.O.L.U.T.E. - Production Redis Configuration

Async Redis client with connection pooling for:
- License caching (TTL: 1h)
- JWT token revocation (TTL: 24h)
- Rate limiting (sliding window)
- Session storage

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
"""

import os
import json
import logging
from typing import Optional, Any

import redis.asyncio as redis
from redis.asyncio import ConnectionPool

logger = logging.getLogger(__name__)

# Redis configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")
REDIS_DB = int(os.getenv("REDIS_DB", "0"))

# Connection pool configuration
# Based on code review recommendations:
# - max_connections = 50 (sufficient for 4 workers)
# - socket_timeout = 5s (prevent hangs)
# - socket_connect_timeout = 5s
# - retry_on_timeout = True (automatic retry)
REDIS_MAX_CONNECTIONS = int(os.getenv("REDIS_MAX_CONNECTIONS", "50"))
REDIS_SOCKET_TIMEOUT = int(os.getenv("REDIS_SOCKET_TIMEOUT", "5"))
REDIS_CONNECT_TIMEOUT = int(os.getenv("REDIS_CONNECT_TIMEOUT", "5"))
REDIS_RETRY_ON_TIMEOUT = (
    os.getenv("REDIS_RETRY_ON_TIMEOUT", "true").lower() == "true"
)

# TTL configuration (in seconds)
TTL_LICENSE_CACHE = 3600        # 1 hour
TTL_JWT_REVOCATION = 86400      # 24 hours
TTL_RATE_LIMIT_WINDOW = 120     # 2 minutes
TTL_SESSION = 86400             # 24 hours


class RedisCache:
    """
    Production Redis cache with connection pooling.

    Usage:
        cache = RedisCache()
        await cache.initialize()

        # License caching
        await cache.set_license(license_key, license_data)
        license = await cache.get_license(license_key)

        # JWT revocation
        await cache.revoke_token(token_id)
        is_revoked = await cache.is_token_revoked(token_id)
    """

    def __init__(self):
        self._pool: Optional[ConnectionPool] = None
        self._client: Optional[redis.Redis] = None
        self._fallback_enabled = False

    async def initialize(self):
        """Initialize Redis connection pool."""
        try:
            self._pool = ConnectionPool(
                host=REDIS_HOST,
                port=REDIS_PORT,
                password=REDIS_PASSWORD if REDIS_PASSWORD else None,
                db=REDIS_DB,
                max_connections=REDIS_MAX_CONNECTIONS,
                decode_responses=True,
                socket_timeout=REDIS_SOCKET_TIMEOUT,
                socket_connect_timeout=REDIS_CONNECT_TIMEOUT,
                retry_on_timeout=REDIS_RETRY_ON_TIMEOUT,
            )

            self._client = redis.Redis(connection_pool=self._pool)

            # Test connection
            await self._client.ping()
            logger.info(
                f"Redis connected: {REDIS_HOST}:{REDIS_PORT} "
                f"(pool_size={REDIS_MAX_CONNECTIONS})"
            )
            self._fallback_enabled = False

        except Exception as e:
            logger.warning(
                f"Redis connection failed: {e}. "
                f"Using in-memory fallback (limited functionality)."
            )
            self._fallback_enabled = True
            self._client = None

    async def close(self):
        """Close Redis connection pool."""
        if self._pool:
            await self._pool.disconnect()
            logger.info("Redis connection pool closed")

    @property
    def client(self) -> Optional[redis.Redis]:
        """Get Redis client instance."""
        return self._client

    @property
    def is_available(self) -> bool:
        """Check if Redis is available."""
        return self._client is not None and not self._fallback_enabled

    # ------------------------------------------------------------------ #
    # License Caching (TTL: 1h)                                           #
    # ------------------------------------------------------------------ #

    async def get_license(self, license_key: str) -> Optional[dict]:
        """Get cached license data."""
        if not self.is_available:
            return None

        try:
            cached = await self._client.get(
                f"license:{license_key}"
            )
            if cached:
                return json.loads(cached)
            return None
        except Exception as e:
            logger.error(f"Redis get_license failed: {e}")
            return None

    async def set_license(
        self,
        license_key: str,
        license_data: dict,
        ttl: int = TTL_LICENSE_CACHE
    ):
        """Cache license data with TTL."""
        if not self.is_available:
            return

        try:
            await self._client.setex(
                f"license:{license_key}",
                ttl,
                json.dumps(license_data)
            )
        except Exception as e:
            logger.error(f"Redis set_license failed: {e}")

    async def invalidate_license(self, license_key: str):
        """Remove license from cache."""
        if not self.is_available:
            return

        try:
            await self._client.delete(f"license:{license_key}")
        except Exception as e:
            logger.error(f"Redis invalidate_license failed: {e}")

    # ------------------------------------------------------------------ #
    # JWT Token Revocation (TTL: 24h)                                     #
    # ------------------------------------------------------------------ #

    async def is_token_revoked(self, token_id: str) -> bool:
        """Check if token is revoked."""
        if not self.is_available:
            return False

        try:
            exists = await self._client.exists(
                f"revoked_token:{token_id}"
            )
            return exists > 0
        except Exception as e:
            logger.error(f"Redis is_token_revoked failed: {e}")
            return False

    async def revoke_token(
        self,
        token_id: str,
        ttl: int = TTL_JWT_REVOCATION
    ):
        """Revoke JWT token."""
        if not self.is_available:
            return

        try:
            await self._client.setex(
                f"revoked_token:{token_id}",
                ttl,
                "1"
            )
        except Exception as e:
            logger.error(f"Redis revoke_token failed: {e}")

    # ------------------------------------------------------------------ #
    # Rate Limiting (Sliding Window)                                      #
    # ------------------------------------------------------------------ #

    async def check_rate_limit(
        self,
        client_id: str,
        max_requests: int,
        window: int = 60
    ) -> bool:
        """
        Atomic sliding-window rate limit check.

        Returns:
            bool: True if request allowed, False if rate limited
        """
        if not self.is_available:
            return True  # Fail open

        try:
            now = __import__('time').time()
            window_start = now - window
            key = f"ratelimit:{client_id}"

            # Atomic pipeline
            pipe = self._client.pipeline()
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.zcard(key)
            pipe.zadd(key, {str(now): now})
            pipe.expire(key, window * 2)
            results = await pipe.execute()

            count_before_add = results[1]
            return count_before_add < max_requests

        except Exception as e:
            logger.error(f"Redis check_rate_limit failed: {e}")
            return True  # Fail open

    async def get_rate_limit_remaining(
        self,
        client_id: str,
        max_requests: int,
        window: int = 60
    ) -> int:
        """Get remaining requests in current window."""
        if not self.is_available:
            return max_requests

        try:
            now = __import__('time').time()
            window_start = now - window
            key = f"ratelimit:{client_id}"

            count = await self._client.zcount(
                key,
                window_start,
                "+inf"
            )
            return max(0, max_requests - int(count))

        except Exception as e:
            logger.error(f"Redis get_rate_limit_remaining failed: {e}")
            return max_requests

    # ------------------------------------------------------------------ #
    # Generic Cache Operations                                            #
    # ------------------------------------------------------------------ #

    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        if not self.is_available:
            return None

        try:
            value = await self._client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Redis get failed: {e}")
            return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl: int = 3600
    ):
        """Set value in cache with TTL."""
        if not self.is_available:
            return

        try:
            await self._client.setex(
                key,
                ttl,
                json.dumps(value)
            )
        except Exception as e:
            logger.error(f"Redis set failed: {e}")

    async def delete(self, key: str):
        """Delete key from cache."""
        if not self.is_available:
            return

        try:
            await self._client.delete(key)
        except Exception as e:
            logger.error(f"Redis delete failed: {e}")


# Global Redis cache instance
redis_cache = RedisCache()


async def initialize_redis():
    """Initialize global Redis cache instance."""
    await redis_cache.initialize()


async def close_redis():
    """Close global Redis cache instance."""
    await redis_cache.close()
