"""
A.B.S.O.L.U.T.E. License Server - Rate Limiting Middleware

Production-grade rate limiting to prevent:
- Brute force attacks
- API abuse
- Denial of service
- License key enumeration

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import time
from typing import Dict, Optional
from collections import defaultdict
from dataclasses import dataclass, field


@dataclass
class RateLimitConfig:
    """Rate limiting configuration - CVE-2026-008 Fixed"""
    # CVE-2026-008: Reduced from 1000 to prevent abuse
    max_requests: int = 100  # Maximum requests per window
    window_seconds: int = 60  # Time window in seconds
    block_duration: int = 3600  # Block duration (1 hour) - CVE-2026-008
    
    # Ultra-secret paradigm protection - CVE-2026-008
    max_failed_attempts: int = 5  # Reduced from 10 - CVE-2026-008
    suspicious_threshold: int = 50  # Reduced from 500 - CVE-2026-008


@dataclass
class ClientInfo:
    """Track client request patterns"""
    ip_address: str
    requests: list = field(default_factory=list)
    failed_attempts: int = 0
    blocked_until: float = 0
    is_suspicious: bool = False


class AdaptiveRateLimiter:
    """
    Advanced rate limiting with adaptive thresholds
    
    Features:
    - Sliding window algorithm
    - IP-based tracking
    - Failed attempt tracking
    - Automatic blocking
    - Suspicious activity detection
    """
    
    def __init__(
        self,
        config: Optional[RateLimitConfig] = None,
        redis_client=None,
    ):
        """
        ISS-061 (10.11.2026): `redis_client` was missing entirely, so this
        limiter only ever had the per-process in-memory counters below.
        That is not a rate limit for a multi-worker deployment: with the 4
        gunicorn workers this project ships (`Dockerfile.prod`), each worker
        kept its own `self.clients` dict, so a client got `max_requests` per
        worker — 4x the configured ceiling — and an IP blocked on one worker
        stayed free on the other three. The same applies to the
        brute-force lockout in `record_failed_attempt`.

        `tests/unit/test_license_security.py::TestRateLimiting` asserted the
        Redis-backed constructor and the two async methods, and failed on
        the constructor signature, so nothing surfaced the gap. Note the
        sibling middleware in the main app (`api/middleware/rate_limiter.py`)
        already uses a Redis sliding window — this package was the one left
        behind.

        `redis_client=None` keeps the in-memory path, which stays correct
        for single-process use and for local development. Which backend
        actually served a decision is reported in the result dict as
        `backend`, so a caller can never mistake one for the other.
        """
        self.config = config or RateLimitConfig()
        self.redis_client = redis_client
        self.clients: Dict[str, ClientInfo] = defaultdict(
            lambda: ClientInfo(ip_address="")
        )

    # ── Async / Redis-backed path ────────────────────────────────────────────

    def _keys(self, client_ip: str):
        return (
            f"ls:rl:win:{client_ip}",      # sorted set of request timestamps
            f"ls:rl:blocked:{client_ip}",  # block marker with TTL
            f"ls:rl:fails:{client_ip}",    # failed-attempt counter
        )

    async def check_rate_limit_async(self, client_ip: str) -> Dict:
        """Shared-state rate check (Redis sliding window).

        Falls back to the in-memory path when no Redis client was given or
        Redis is unreachable. The fallback is reported, not hidden: the
        result's `backend` field says `"redis"` or `"memory"`, because a
        caller that believes it has a cluster-wide limit while running on
        per-process counters is exactly the failure this method exists to
        remove.
        """
        if self.redis_client is None:
            result = self.check_rate_limit(client_ip)
            result["backend"] = "memory"
            return result

        win_key, blocked_key, _ = self._keys(client_ip)
        now = time.time()
        try:
            blocked_ttl = await self.redis_client.ttl(blocked_key)
            if blocked_ttl and blocked_ttl > 0:
                return {
                    "allowed": False,
                    "reason": "blocked",
                    "retry_after": float(blocked_ttl),
                    "message": f"IP blocked for {blocked_ttl} seconds",
                    "backend": "redis",
                }

            window_start = now - self.config.window_seconds
            async with self.redis_client.pipeline(transaction=True) as pipe:
                pipe.zremrangebyscore(win_key, 0, window_start)
                pipe.zadd(win_key, {f"{now:.6f}": now})
                pipe.zcard(win_key)
                pipe.expire(win_key, self.config.window_seconds)
                _, _, count, _ = await pipe.execute()

            count = int(count)
            if count > self.config.max_requests:
                await self.redis_client.setex(
                    blocked_key, self.config.block_duration, "1"
                )
                await self.redis_client.delete(win_key)
                return {
                    "allowed": False,
                    "reason": "rate_limit_exceeded",
                    "retry_after": float(self.config.block_duration),
                    "message": "Rate limit exceeded. IP blocked.",
                    "backend": "redis",
                }

            return {
                "allowed": True,
                "remaining_requests": self.config.max_requests - count,
                "window_reset": now + self.config.window_seconds,
                "is_suspicious": count >= self.config.suspicious_threshold,
                "backend": "redis",
            }
        except Exception as exc:  # Redis down / wrong client type
            result = self.check_rate_limit(client_ip)
            result["backend"] = "memory"
            result["redis_error"] = f"{type(exc).__name__}: {exc}"
            return result

    async def record_failed_attempt_async(self, client_ip: str) -> Dict:
        """Shared-state brute-force counter (atomic INCR + TTL).

        Same fallback contract as `check_rate_limit_async`.
        """
        if self.redis_client is None:
            result = self.record_failed_attempt(client_ip)
            result["backend"] = "memory"
            return result

        _, blocked_key, fails_key = self._keys(client_ip)
        try:
            fails = int(await self.redis_client.incr(fails_key))
            if fails == 1:
                await self.redis_client.expire(
                    fails_key, self.config.block_duration
                )

            if fails >= self.config.max_failed_attempts:
                await self.redis_client.setex(
                    blocked_key, self.config.block_duration, "1"
                )
                await self.redis_client.delete(fails_key)
                return {
                    "allowed": False,
                    "reason": "too_many_failures",
                    "message": "Too many failed attempts. IP blocked.",
                    "backend": "redis",
                }

            return {
                "allowed": True,
                "remaining_attempts": self.config.max_failed_attempts - fails,
                "backend": "redis",
            }
        except Exception as exc:
            result = self.record_failed_attempt(client_ip)
            result["backend"] = "memory"
            result["redis_error"] = f"{type(exc).__name__}: {exc}"
            return result


    def check_rate_limit(self, client_ip: str) -> Dict:
        """
        Check if request is within rate limits
        
        Returns:
            Dict with allowed status and metadata
        """
        now = time.time()
        client = self.clients[client_ip]
        client.ip_address = client_ip
        
        # Check if currently blocked
        if now < client.blocked_until:
            remaining = client.blocked_until - now
            return {
                "allowed": False,
                "reason": "blocked",
                "retry_after": remaining,
                "message": f"IP blocked for {remaining:.0f} seconds"
            }
        
        # Clean old requests outside window
        window_start = now - self.config.window_seconds
        client.requests = [
            req_time for req_time in client.requests
            if req_time > window_start
        ]
        
        # Check if limit exceeded
        if len(client.requests) >= self.config.max_requests:
            # Block the IP
            client.blocked_until = now + self.config.block_duration
            client.requests = []
            
            return {
                "allowed": False,
                "reason": "rate_limit_exceeded",
                "retry_after": self.config.block_duration,
                "message": "Rate limit exceeded. IP blocked."
            }
        
        # Suspicious activity detection
        if len(client.requests) >= self.config.suspicious_threshold:
            client.is_suspicious = True
        
        # Allow request
        client.requests.append(now)
        
        return {
            "allowed": True,
            "remaining_requests": self.config.max_requests - len(client.requests),
            "window_reset": window_start + self.config.window_seconds,
            "is_suspicious": client.is_suspicious
        }
    
    def record_failed_attempt(self, client_ip: str) -> Dict:
        """Record failed license validation attempt"""
        client = self.clients[client_ip]
        client.failed_attempts += 1
        
        # Auto-block after too many failures
        if client.failed_attempts >= self.config.max_failed_attempts:
            client.blocked_until = time.time() + self.config.block_duration
            client.failed_attempts = 0
            
            return {
                "allowed": False,
                "reason": "too_many_failures",
                "message": "Too many failed attempts. IP blocked."
            }
        
        return {
            "allowed": True,
            "remaining_attempts": self.config.max_failed_attempts - client.failed_attempts
        }
    
    def reset_client(self, client_ip: str):
        """Reset client tracking (after successful validation)"""
        if client_ip in self.clients:
            client = self.clients[client_ip]
            client.failed_attempts = 0
            client.is_suspicious = False
            client.requests = []
    
    def get_client_stats(self, client_ip: str) -> Dict:
        """Get statistics for a specific client"""
        client = self.clients.get(client_ip)
        if not client:
            return {"exists": False}
        
        now = time.time()
        window_start = now - self.config.window_seconds
        recent_requests = [r for r in client.requests if r > window_start]
        
        return {
            "exists": True,
            "ip_address": client_ip,
            "recent_requests": len(recent_requests),
            "failed_attempts": client.failed_attempts,
            "is_blocked": now < client.blocked_until,
            "blocked_until": client.blocked_until if now < client.blocked_until else None,
            "is_suspicious": client.is_suspicious
        }
    
    def cleanup_old_entries(self):
        """Remove old client entries to prevent memory bloat"""
        now = time.time()
        cutoff = now - (self.config.window_seconds * 2)
        
        to_remove = []
        for ip, client in self.clients.items():
            # Remove if no recent activity and not blocked
            if not client.requests and now > client.blocked_until:
                to_remove.append(ip)
            # Remove if all requests are old
            elif client.requests and max(client.requests) < cutoff:
                to_remove.append(ip)
        
        for ip in to_remove:
            del self.clients[ip]
        
        return len(to_remove)


# Global rate limiter instance
rate_limiter = AdaptiveRateLimiter()


def rate_limit_decorator(max_requests: int = 100, window_seconds: int = 60):
    """
    Decorator for rate limiting API endpoints
    
    Usage:
        @rate_limit_decorator(max_requests=100, window_seconds=60)
        async def validate_license(request):
            ...
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Extract client IP from request
            # This will be integrated with FastAPI
            client_ip = kwargs.get('client_ip', 'unknown')
            
            limiter = AdaptiveRateLimiter(
                config=RateLimitConfig(
                    max_requests=max_requests,
                    window_seconds=window_seconds
                )
            )
            
            result = limiter.check_rate_limit(client_ip)
            
            if not result["allowed"]:
                return {
                    "error": "rate_limit_exceeded",
                    "message": result["message"],
                    "retry_after": result["retry_after"]
                }
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator
