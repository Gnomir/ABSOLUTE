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
    
    def __init__(self, config: Optional[RateLimitConfig] = None):
        self.config = config or RateLimitConfig()
        self.clients: Dict[str, ClientInfo] = defaultdict(
            lambda: ClientInfo(ip_address="")
        )
    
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
