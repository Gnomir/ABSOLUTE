"""
Rate Limiting Middleware for A.B.S.O.L.U.T.E. API

SECURITY FIX #8 (April 14, 2026):
- ADDED: Per-tier rate limiting
- ADDED: Sliding window algorithm
- ADDED: Configurable limits per endpoint
- ADDED: Protection against DoS attacks

BUG #2/#3 FIX (April 16, 2026):
- CHANGED: request_log from unbounded dict to BoundedDict
- ADDED: Maximum 100,000 clients tracked (prevents memory exhaustion)
- ADDED: LRU eviction with 2-minute TTL

HARDENING (Session 65):
- ADDED: Lua atomic sliding window (EVAL replaces pipeline — no TOCTOU race)
- ADDED: Burst window (10s short window, prevents request flooding)
- ADDED: Adaptive penalty (escalating block for repeat offenders)
- ADDED: Per-endpoint strict limits (auth/register/login tighter)
- ADDED: Subnet aggregate tracking (/24 IPv4, /48 IPv6)

Author: Inventor Mironov Mykhailo Viktorovych
"""

import os
import time
import logging
import random
import re
from fastapi import Request
from fastapi.responses import JSONResponse

from utils.bounded_collections import BoundedDict
from utils.validators import get_real_client_ip

logger = logging.getLogger(__name__)


def _get_config():
    try:
        from api.db.config_manager import config_manager
        return config_manager
    except Exception:
        return None


def _authenticated_identity(request: Request) -> tuple[str, str] | None:
    """Cheap, fail-open JWT identity peek for rate-limit purposes only.

    K-175 (2026-08-29): the limiter used to key EVERYTHING off raw client
    IP with no notion of "this is a signed-in account," so an admin/tester
    clicking through a few tool tabs (multiple parallel apiClient calls per
    page, see medicine-portal) could trip the 10s burst window exactly like
    anonymous scraping would -- and because a dynamic/rotating IP means the
    same person looks like a "new" client to the raw-IP key, a plain IP
    allowlist (the fix first proposed) doesn't actually solve it. Identity
    solves it structurally: it travels with the account, not the network
    location.

    Returns (user_id, role) for a valid, non-revoked access_token cookie;
    None on anything else (missing/expired/revoked/malformed token, or any
    decode-layer hiccup) -- this must never raise. It is NOT a substitute
    for real route-level auth; routes still do their own
    Depends(get_current_user)/get_current_user_from_request() check
    independently, this is purely a rate-limit exemption signal.
    """
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        from api.middleware.jwt_auth import get_auth_manager
        payload = get_auth_manager().verify_token(token)
        return payload.get("sub", ""), payload.get("role", "")
    except Exception:
        return None


# ── Lua atomic sliding-window script ────────────────────────────────────────
# Single EVAL call — no TOCTOU race between ZREMRANGE/ZCARD/ZADD.
# Returns 1 (allowed) or 0 (blocked).
# KEYS[1] = rate-limit key
# ARGV[1] = now (float seconds as string)
# ARGV[2] = window_start (float seconds as string)
# ARGV[3] = max_requests (int as string)
# ARGV[4] = expire_seconds (int as string)
# ARGV[5] = unique member (to avoid member collision at same timestamp)
_LUA_SLIDING_WINDOW = """
local key          = KEYS[1]
local now          = tonumber(ARGV[1])
local window_start = tonumber(ARGV[2])
local max_req      = tonumber(ARGV[3])
local expire_s     = tonumber(ARGV[4])
local member       = ARGV[5]

redis.call('ZREMRANGEBYSCORE', key, '-inf', window_start)
local count = tonumber(redis.call('ZCARD', key))
if count < max_req then
    redis.call('ZADD', key, now, member)
    redis.call('EXPIRE', key, expire_s)
    return 1
else
    redis.call('EXPIRE', key, expire_s)
    return 0
end
"""

# Adaptive penalty Lua script — atomically increments the 429-hit counter.
# Returns the new count.
# KEYS[1] = penalty key
# ARGV[1] = expire_seconds
_LUA_PENALTY_INCR = """
local key    = KEYS[1]
local expire = tonumber(ARGV[1])
local cnt    = redis.call('INCR', key)
redis.call('EXPIRE', key, expire)
return cnt
"""

# ── Per-endpoint strict limits (requests / minute, multiplier on default) ───
# Applied BEFORE tier limits — whichever is more restrictive wins.
_STRICT_PATH_MULTIPLIER: dict[str, float] = {
    "/api/v1/auth/login":          0.25,   # 25% of tier limit
    "/api/v1/auth/register":       0.25,
    "/api/v1/auth/change-password": 0.20,
    "/api/v1/auth/send-verification": 0.15,
    "/api/v1/auth/verify-phone":   0.15,
    "/api/v1/auth/2fa/":           0.20,
    "/api/v1/billing/":            0.30,
    "/api/v1/developer/keys":      0.20,
}

# Burst window: requests allowed per 10-second mini-window
# = max(2, floor(tier_limit * BURST_RATIO))
_BURST_WINDOW_SECONDS = 10
_BURST_RATIO = 0.35  # burst limit = 35% of minute limit in 10 seconds


class RateLimiter:
    """
    Hardened rate limiter with:
      - Lua atomic sliding window (no TOCTOU)
      - Burst protection (10s mini-window)
      - Adaptive penalty (escalating block for repeat offenders)
      - Per-endpoint strict limits (auth routes)
      - Subnet aggregate tracking (/24 IPv4, /48 IPv6)
      - In-memory fallback (single-worker safety net)
    """

    # K-245 (06.09.2026): starter/professional/enterprise/unlimited now
    # read from api.utils.license_v2._TIER_DEFAULTS_V2 -- the canonical
    # tier-limits source (a live audit, K-244, found this dict, PLANS in
    # subscriptions.py, and _engine_shared.py's build_license_tiers() had
    # independently drifted). "free" stays local: it's the JWT-session
    # credit-gated tier (api/utils/credit_manager.py), never a License row,
    # so it has no entry in _TIER_DEFAULTS_V2. An unrecognized tier (e.g. an
    # unconfigured "contract" license) falls back to 10 rpm via
    # tier_limits.get(tier, 10) below -- no explicit entry needed here.
    #
    # Import is lazy + fail-soft (not a top-level `from api.utils.license_v2
    # import ...`): tests/unit/test_rate_limit_hardening.py deliberately
    # loads this file via importlib.util.spec_from_file_location with
    # sys.modules["api"] stubbed to a bare MagicMock (to avoid pulling in
    # the full app for an isolated unit test) -- a top-level absolute
    # import broke that isolation with "No module named 'api.utils'; 'api'
    # is not a package". The hardcoded values below are the fallback used
    # in exactly that situation; production always has a real `api` package.
    try:
        from api.utils.license_v2 import _TIER_DEFAULTS_V2 as _license_tiers
        _TIER_DEFAULTS = {
            "free":         20,
            **{
                tier: _license_tiers[tier]["requests_per_minute"]
                for tier in ("starter", "professional", "enterprise", "unlimited")
            },
        }
    except Exception:
        _TIER_DEFAULTS = {
            "free":         20,
            "starter":      60,
            "professional": 100,
            "enterprise":   500,
            "unlimited":    10_000,
        }

    def __init__(self):
        if os.getenv("TEST_MODE") == "true":
            logger.info("TEST MODE: Rate limiting disabled for integration tests")
            self.tier_limits = {k: 1_000_000 for k in self._TIER_DEFAULTS}
        else:
            self.tier_limits = self._load_tier_limits()

        self._init_backend()

    def _load_tier_limits(self) -> dict:
        cfg = _get_config()
        if cfg is None:
            return dict(self._TIER_DEFAULTS)
        return {
            tier: cfg.get_int(f"rate_limits.{tier}", default)
            for tier, default in self._TIER_DEFAULTS.items()
        }

    def _init_backend(self) -> None:
        try:
            from core.redis_cache import get_cache
            self._cache = get_cache()
            self._redis_ok = not self._cache._fallback_enabled
        except Exception:
            self._cache = None
            self._redis_ok = False

        # Pre-load Lua scripts if Redis is available (sha1 caching via SCRIPT LOAD)
        self._lua_window_sha: str | None = None
        self._lua_penalty_sha: str | None = None
        if self._redis_ok:
            try:
                self._lua_window_sha  = self._cache.client.script_load(_LUA_SLIDING_WINDOW)
                self._lua_penalty_sha = self._cache.client.script_load(_LUA_PENALTY_INCR)
                logger.info("RateLimiter: Lua scripts loaded (atomic sliding window + adaptive penalty)")
            except Exception as exc:
                logger.warning("RateLimiter: Lua script_load failed (%s) — falling back to pipeline", exc)

        if self._redis_ok:
            logger.info("RateLimiter: Redis backend active (multi-worker safe)")
        else:
            logger.warning(
                "RateLimiter: Redis unavailable — using in-memory fallback. "
                "Rate limits are NOT shared across workers."
            )

        self.request_log: BoundedDict = BoundedDict(
            max_size=100_000,
            eviction_policy="lru",
            ttl_seconds=120,
        )
        self.cleanup_interval = 300
        self.last_cleanup = time.time()

    def reload_limits(self) -> None:
        """Reload tier limits from ConfigManager (call after config update)."""
        if os.getenv("TEST_MODE") != "true":
            self.tier_limits = self._load_tier_limits()
            logger.info("RateLimiter: tier limits reloaded from config")
        self._init_backend()

    # ── Public middleware entry ────────────────────────────────────────────

    async def __call__(self, request: Request, call_next):
        # K-175: authenticated identity exempts/relaxes limiting -- see
        # _authenticated_identity()'s docstring for why (dynamic IPs make a
        # pure IP-allowlist unworkable; identity-based trust doesn't have
        # that problem). Admin accounts are trusted operators actively
        # QAing the platform, not the population this defense targets.
        identity = _authenticated_identity(request)
        if identity and identity[1] == "admin":
            return await call_next(request)

        if identity:
            client_id = f"user:{identity[0]}"
            subnet_id = None  # identity-keyed, no IP subnet to aggregate
            tier = "enterprise"  # generous default for any signed-in account
        else:
            client_id = get_real_client_ip(request)
            subnet_id = _extract_subnet(client_id)
            license_info = getattr(request.state, 'license', None)
            tier = license_info.get('tier', 'starter') if license_info else 'professional'

        path = request.url.path

        # Compute effective limit after per-endpoint multiplier
        base_limit = self.tier_limits.get(tier, 10)
        multiplier = _endpoint_multiplier(path)
        effective_limit = max(2, int(base_limit * multiplier))

        reset_ts = self._get_reset_timestamp(client_id)

        # 1. Adaptive penalty check — block known repeat offenders early
        if self._is_penalised(client_id):
            logger.warning("RateLimiter: adaptive block for repeat offender %s", client_id)
            return _too_many(reset_ts, penalised=True, limit=effective_limit)

        # 2. Subnet aggregate check (prevent distributed /24 flood)
        if subnet_id and not self._check_subnet(subnet_id, effective_limit * 5):
            logger.warning("RateLimiter: subnet %s exceeded aggregate limit", subnet_id)
            return _too_many(reset_ts, limit=effective_limit * 5)

        # K-175: the strict-multiplier auth endpoints (login/register/...)
        # can't use the identity bypass above -- you don't have a token yet
        # when you're trying to get one. They still get throttled below
        # (burst + minute windows), but no longer feed the ESCALATING
        # penalty: a legitimate user retrying a few times after a typo or a
        # blocked window used to compound into the 10-30min hard block
        # (_is_penalised, 3 hits -> 600s, 5 hits -> 1800s) purely from
        # volume, with no distinction from an actual credential-stuffing
        # attempt -- "повторна спроба входу... доступ неможливий навіть
        # для адміністратора" (K-175). The window-based throttle alone
        # still slows a real attacker; it just stops compounding into a
        # standing lockout for a real user who was simply retrying.
        escalates = not any(path.startswith(p) for p in _STRICT_PATH_MULTIPLIER)

        # 3. Burst window (10-second mini-window)
        burst_limit = max(2, int(effective_limit * _BURST_RATIO))
        if not self._check_burst(client_id, burst_limit):
            logger.warning("RateLimiter: burst limit hit for %s (%s/10s)", client_id, burst_limit)
            if escalates:
                self._record_penalty(client_id)
            return _too_many(min(reset_ts, int(time.time()) + _BURST_WINDOW_SECONDS), limit=burst_limit)

        # 4. Main sliding window (1-minute)
        if not self._check_rate_limit(client_id, effective_limit):
            logger.warning("RateLimiter: minute limit exceeded for %s (tier=%s, limit=%d)", client_id, tier, effective_limit)
            if escalates:
                self._record_penalty(client_id)
            return _too_many(reset_ts, limit=effective_limit)

        try:
            response = await call_next(request)
        except Exception:
            raise

        try:
            response.headers["X-RateLimit-Reset"] = str(reset_ts)
            response.headers["X-RateLimit-Limit"] = str(effective_limit)
            # K-461 (04.10.2026, audit/findings/K.md): _get_remaining_requests()
            # already existed, fully implemented (Redis + in-memory fallback),
            # but had zero call sites anywhere in the codebase -- the same
            # "orphaned helper, never wired in" pattern documented elsewhere
            # in this project. Wired in here against effective_limit (the
            # actual per-endpoint-multiplied limit enforced above), not the
            # bare tier default.
            remaining = self._get_remaining_requests(client_id, effective_limit)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
        except Exception:
            logger.debug("Failed to set rate-limit headers", exc_info=True)

        return response

    # ── Adaptive penalty ─────────────────────────────────────────────────

    def _penalty_key(self, client_id: str) -> str:
        return f"rl_penalty:{client_id}"

    def _record_penalty(self, client_id: str) -> int:
        """Increment 429 counter; returns new count. Escalates TTL on repeat."""
        if self._redis_ok and self._lua_penalty_sha:
            try:
                count = self._cache.client.evalsha(
                    self._lua_penalty_sha,
                    1,
                    self._penalty_key(client_id),
                    str(300),  # 5-minute rolling window
                )
                count = int(count)
                # Escalate: after 3 hits → extend block to 10 min; after 5 → 30 min
                if count >= 5:
                    self._cache.client.expire(self._penalty_key(client_id), 1800)
                elif count >= 3:
                    self._cache.client.expire(self._penalty_key(client_id), 600)
                return count
            except Exception as exc:
                logger.debug("RateLimiter: penalty record error: %s", exc)
        elif self._redis_ok:
            try:
                key = self._penalty_key(client_id)
                count = int(self._cache.client.incr(key) or 0)
                self._cache.client.expire(key, 300)
                return count
            except Exception:
                pass
        # In-memory fallback
        entry = self.request_log.get(f"__penalty__{client_id}") or 0
        count = entry + 1
        self.request_log[f"__penalty__{client_id}"] = count
        return count

    def _is_penalised(self, client_id: str) -> bool:
        """Return True if client should be hard-blocked due to repeat offences."""
        if self._redis_ok:
            try:
                val = self._cache.client.get(self._penalty_key(client_id))
                if val and int(val) >= 5:
                    return True
            except Exception:
                pass
        else:
            count = self.request_log.get(f"__penalty__{client_id}") or 0
            if count >= 5:
                return True
        return False

    # ── Burst window (10-second mini-window) ────────────────────────────

    def _burst_key(self, client_id: str) -> str:
        return f"rl_burst:{client_id}"

    def _check_burst(self, client_id: str, burst_limit: int) -> bool:
        if self._redis_ok:
            return self._sliding_window_redis(
                self._burst_key(client_id),
                burst_limit,
                window_seconds=_BURST_WINDOW_SECONDS,
            )
        return self._sliding_window_memory(
            f"__burst__{client_id}",
            burst_limit,
            window_seconds=_BURST_WINDOW_SECONDS,
        )

    # ── Subnet aggregate tracking (/24 IPv4, /48 IPv6) ──────────────────

    def _subnet_key(self, subnet_id: str) -> str:
        return f"rl_subnet:{subnet_id}"

    def _check_subnet(self, subnet_id: str, subnet_limit: int) -> bool:
        if self._redis_ok:
            return self._sliding_window_redis(
                self._subnet_key(subnet_id),
                subnet_limit,
                window_seconds=60,
            )
        return self._sliding_window_memory(
            f"__subnet__{subnet_id}",
            subnet_limit,
            window_seconds=60,
        )

    # ── Main sliding window ──────────────────────────────────────────────

    def _redis_key(self, client_id: str) -> str:
        return f"ratelimit:{client_id}"

    def _check_rate_limit_redis(self, client_id: str, max_requests: int) -> bool:
        return self._sliding_window_redis(
            self._redis_key(client_id),
            max_requests,
            window_seconds=60,
        )

    def _sliding_window_redis(
        self, key: str, max_requests: int, window_seconds: int
    ) -> bool:
        """
        Atomic sliding window via Lua EVAL.
        Falls back to pipeline if Lua not available.
        """
        now = time.time()
        window_start = now - window_seconds
        expire_s = window_seconds * 2
        member = f"{time.time_ns()}:{random.getrandbits(20)}"

        if self._lua_window_sha:
            try:
                result = self._cache.client.evalsha(
                    self._lua_window_sha,
                    1,
                    key,
                    str(now),
                    str(window_start),
                    str(max_requests),
                    str(expire_s),
                    member,
                )
                return int(result) == 1
            except Exception as exc:
                logger.debug("RateLimiter: Lua evalsha failed (%s), using pipeline fallback", exc)

        # Pipeline fallback (less atomic but still correct under normal load)
        try:
            pipe = self._cache.client.pipeline()
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.zcard(key)
            pipe.zadd(key, {member: now})
            pipe.expire(key, expire_s)
            results = pipe.execute()
            count_before_add = results[1]
            return int(count_before_add) < max_requests
        except Exception as exc:
            logger.warning("RateLimiter: Redis sliding window failed: %s", exc)
            return True  # fail open

    def _get_remaining_redis(self, client_id: str, max_requests: int) -> int:
        try:
            window_start = time.time() - 60.0
            count = self._cache.client.zcount(
                self._redis_key(client_id), window_start, "+inf"
            )
            return max(0, max_requests - int(count))
        except Exception:
            return max_requests

    # ── In-memory fallback ────────────────────────────────────────────────

    def _sliding_window_memory(
        self, key: str, max_requests: int, window_seconds: int
    ) -> bool:
        now = time.time()
        window_start = now - window_seconds
        log = self.request_log.get(key) or []
        log = [ts for ts in log if ts > window_start]
        if len(log) >= max_requests:
            self.request_log[key] = log
            return False
        log.append(now)
        self.request_log[key] = log
        self._cleanup_if_needed()
        return True

    def _check_rate_limit_memory(self, client_id: str, max_requests: int) -> bool:
        return self._sliding_window_memory(client_id, max_requests, 60)

    def _get_remaining_memory(self, client_id: str, max_requests: int) -> int:
        now = time.time()
        window_start = now - 60.0
        log = self.request_log.get(client_id) or []
        recent = [ts for ts in log if ts > window_start]
        return max(0, max_requests - len(recent))

    # ── Public dispatch ──────────────────────────────────────────────────

    def _check_rate_limit(self, client_id: str, max_requests: int) -> bool:
        if self._redis_ok:
            return self._check_rate_limit_redis(client_id, max_requests)
        return self._check_rate_limit_memory(client_id, max_requests)

    def _get_remaining_requests(self, client_id: str, max_requests: int) -> int:
        """Remaining requests in the current 1-minute window, against the
        same `max_requests` actually enforced by `_check_rate_limit()` for
        this call (the per-endpoint-multiplied `effective_limit`, not the
        bare tier default) -- so the X-RateLimit-Remaining header this
        feeds never disagrees with what was actually enforced."""
        if self._redis_ok:
            return self._get_remaining_redis(client_id, max_requests)
        return self._get_remaining_memory(client_id, max_requests)

    def _get_reset_timestamp(self, client_id: str) -> int:
        now = time.time()
        window_start = now - 60.0
        if self._redis_ok:
            try:
                entries = self._cache.client.zrangebyscore(
                    self._redis_key(client_id), window_start, "+inf",
                    start=0, num=1, withscores=True
                )
                if entries:
                    return int(entries[0][1]) + 60
            except Exception:
                pass
        else:
            log = self.request_log.get(client_id) or []
            recent = [ts for ts in log if ts > window_start]
            if recent:
                return int(min(recent)) + 60
        return int(now) + 60

    def _cleanup_if_needed(self):
        now = time.time()
        if (now - self.last_cleanup) < self.cleanup_interval:
            return
        logger.info("Cleaning up rate limiter request logs")
        empty = [k for k, v in self.request_log.items() if not v]
        for k in empty:
            del self.request_log[k]
        self.last_cleanup = now


# ── Helpers ──────────────────────────────────────────────────────────────────

def _endpoint_multiplier(path: str) -> float:
    """Return the rate-limit multiplier for the given path (1.0 = no change)."""
    for prefix, mult in _STRICT_PATH_MULTIPLIER.items():
        if path.startswith(prefix):
            return mult
    return 1.0


_IPV4_RE = re.compile(r'^(\d{1,3}\.\d{1,3}\.\d{1,3})\.\d{1,3}$')
_IPV6_RE = re.compile(r'^([0-9a-f:]+:[0-9a-f:]+:[0-9a-f:]+):', re.IGNORECASE)


def _extract_subnet(ip: str) -> str | None:
    """Return the /24 (IPv4) or /48 (IPv6) subnet identifier for aggregate tracking."""
    if not ip or ip in ('unknown', 'localhost'):
        return None
    m = _IPV4_RE.match(ip)
    if m:
        return m.group(1) + '.0/24'
    # IPv6 — use first 3 groups (48 bits)
    if ':' in ip:
        parts = ip.split(':')
        if len(parts) >= 3:
            return ':'.join(parts[:3]) + '::/48'
    return None


def _too_many(reset_ts: int, penalised: bool = False, limit: int = 0) -> JSONResponse:
    retry_after = max(1, reset_ts - int(time.time()))
    detail = "Adaptive penalty block — multiple violations detected." if penalised else "Too many requests. Please try again later."
    headers = {
        "Retry-After": str(retry_after),
        "X-RateLimit-Reset": str(reset_ts),
        "X-RateLimit-Remaining": "0",
    }
    if limit:
        headers["X-RateLimit-Limit"] = str(limit)
    return JSONResponse(
        status_code=429,
        content={
            "error": "Rate limit exceeded",
            "detail": detail,
            "retry_after_seconds": retry_after,
        },
        headers=headers,
    )


# Global singleton
rate_limiter = RateLimiter()
