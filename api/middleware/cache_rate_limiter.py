"""
Cache Access Rate Limiter

Purpose: Prevent cache enumeration attacks and side-channel timing attacks
by rate-limiting cache access operations per license.

Security: CRITICAL - Prevents attackers from enumerating active licenses
via cache hit/miss timing analysis.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: May 19, 2026
"""

import time
import threading
import logging
from typing import Dict, List
from utils.bounded_collections import BoundedDict

logger = logging.getLogger(__name__)


class CacheAccessRateLimiter:
    """
    Rate limit cache access per license to prevent enumeration attacks.

    Implements sliding window rate limiting with per-tier quotas:
    - Free: 100 cache ops/hour
    - Starter: 1,000 cache ops/hour
    - Professional: 10,000 cache ops/hour
    - Enterprise: 100,000 cache ops/hour
    - Unlimited: No limit

    Uses BoundedDict with TTL to automatically clean up old entries.
    """

    def __init__(self):
        """Initialize rate limiter with tier-specific limits."""
        # Per-tier rate limits (operations per hour)
        self._limits: Dict[str, int] = {
            "free": 100,           # 100 cache ops/hour
            "starter": 1_000,      # 1,000 cache ops/hour
            "professional": 10_000,
            "enterprise": 100_000,
            "unlimited": -1        # Unlimited (no rate limiting)
        }

        self._window = 3600  # 1 hour sliding window

        # Per-license access log: {license_key: [timestamp1, timestamp2, ...]}
        # BoundedDict with 2-hour TTL ensures automatic cleanup
        self._access_log: BoundedDict = BoundedDict(
            max_size=100_000,
            eviction_policy="lru",
            ttl_seconds=7200  # 2 hours (2× window for safety)
        )
        self._lock = threading.Lock()

        # Metrics
        self._total_requests = 0
        self._rate_limited_requests = 0

    def check_access(self, license_key: str, tier: str) -> bool:
        """
        Check if license has exceeded cache access rate limit.

        Args:
            license_key: License key to check
            tier: License tier (free, starter, professional, enterprise, unlimited)

        Returns:
            True if access allowed, False if rate limited
        """
        max_ops = self._limits.get(tier, 100)

        # Unlimited tier: no rate limiting
        if max_ops == -1:
            return True

        now = time.time()

        with self._lock:
            self._total_requests += 1

            # Initialize access log for new license
            if license_key not in self._access_log:
                self._access_log[license_key] = []

            # Filter to current sliding window
            self._access_log[license_key] = [
                ts for ts in self._access_log[license_key]
                if now - ts < self._window
            ]

            # Check if limit exceeded
            if len(self._access_log[license_key]) >= max_ops:
                self._rate_limited_requests += 1
                logger.warning(
                    f"Cache access rate limit exceeded: "
                    f"license={license_key}, tier={tier}, "
                    f"ops={len(self._access_log[license_key])}/{max_ops}"
                )
                return False

            # Record access
            self._access_log[license_key].append(now)
            return True

    def get_metrics(self) -> Dict:
        """
        Get rate limiter metrics for monitoring.

        Returns:
            Dictionary with rate limiter statistics
        """
        with self._lock:
            return {
                "total_requests": self._total_requests,
                "rate_limited_requests": self._rate_limited_requests,
                "rate_limit_percentage": (
                    (self._rate_limited_requests / self._total_requests * 100)
                    if self._total_requests > 0
                    else 0.0
                ),
                "active_licenses": len(self._access_log),
                "tier_limits": self._limits
            }

    def reset(self):
        """Reset rate limiter state (for testing)."""
        with self._lock:
            self._access_log.clear()
            self._total_requests = 0
            self._rate_limited_requests = 0


# Global singleton instance
_rate_limiter: CacheAccessRateLimiter = None


def get_cache_rate_limiter() -> CacheAccessRateLimiter:
    """Get or create global cache rate limiter singleton."""
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = CacheAccessRateLimiter()
    return _rate_limiter
