"""
Developer API Key Authentication — Open AQOE Developer Platform

Authenticates requests that carry an aqoe_live_* or aqoe_test_* key
via the Authorization header (Bearer) or X-API-Key header.

Lookup order:
  1. Redis cache (TTL 30 s) — avoids a DB round-trip on every request
  2. PostgreSQL developer_api_keys table (on cache miss)

Sets on request.state after successful auth:
  developer_key_id  — UUID of the matched key record
  developer_user_id — owner email / user identifier
  developer_tier    — free | developer | startup | scale | enterprise
  is_sandbox        — True when environment == "test"
  dev_key_env       — "live" | "test"

If the path does not require developer-key auth the middleware is a no-op.
JWT-authenticated routes remain unaffected.

Author: CTO / Lead Systems Architect
"""

import hashlib
import logging
import secrets
import time
from typing import Optional

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

# Paths that require a developer API key (prefix match)
_DEV_KEY_PATHS = ("/api/v1/developer/sandbox",)

# Paths that are managed by developer-key routes but use JWT instead
_DEV_JWT_PATHS = ("/api/v1/developer/keys",)

# Public exception within _DEV_KEY_PATHS: the sandbox catalog itself
# (api/routes/developer.py::sandbox_responses()) is deliberately public --
# it is what lets a prospective developer see what's available BEFORE
# they have a key, and its own handler never calls _require_dev_key().
# Without this exclusion, the blanket "/api/v1/developer/sandbox" prefix
# match below 401s it too, pre-empting the handler before its code ever
# runs (found live 2026-09-23, audit/findings/K.md K-405/K-408).
_DEV_KEY_PUBLIC_EXCEPTIONS = ("/api/v1/developer/sandbox/responses",)

# Tier → (calls/min, calls/day)
_TIER_LIMITS = {
    "free":       (10,     1_000),
    "developer":  (100,   10_000),
    "startup":    (1_000, 100_000),
    "scale":      (10_000, 0),       # 0 = unlimited
    "enterprise": (10_000, 0),
}


def _hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


def _extract_raw_key(request: Request) -> Optional[str]:
    """Pull the raw key from Authorization: Bearer or X-API-Key header."""
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer aqoe_"):
        return auth[7:]
    x_api = request.headers.get("X-API-Key", "")
    if x_api.startswith("aqoe_"):
        return x_api
    return None


def _needs_dev_auth(path: str) -> bool:
    if any(path == p or path.startswith(p + "/") for p in _DEV_KEY_PUBLIC_EXCEPTIONS):
        return False
    return any(path.startswith(p) for p in _DEV_KEY_PATHS)


async def _lookup_key(raw_key: str) -> Optional[dict]:
    """Return key metadata dict or None if invalid/revoked."""
    key_hash = _hash_key(raw_key)

    # 1. Redis cache
    try:
        from api.db.redis_cache import get_redis
        redis = await get_redis()
        if redis:
            cached = await redis.get(f"devkey:{key_hash}")
            if cached:
                import json
                return json.loads(cached)
    except Exception:
        pass

    # 2. PostgreSQL
    try:
        from api.db.database import AsyncSessionLocal
        from api.db.models import DeveloperApiKey
        from sqlalchemy import select
        async with AsyncSessionLocal() as session:
            row = await session.execute(
                select(DeveloperApiKey).where(
                    DeveloperApiKey.key_hash == key_hash,
                    DeveloperApiKey.is_active.is_(True),
                )
            )
            key_obj = row.scalars().first()
            if not key_obj:
                return None

            # Check expiry
            if key_obj.expires_at:
                from datetime import datetime, timezone
                if datetime.now(timezone.utc) > key_obj.expires_at:
                    return None

            meta = {
                "key_id":   str(key_obj.id),
                "user_id":  key_obj.user_id,
                "tier":     key_obj.tier,
                "env":      key_obj.environment,
                "rpm":      key_obj.rate_limit_per_min,
                "daily":    key_obj.daily_call_limit,
            }

            # Write back to Redis (TTL 30 s)
            try:
                import json
                if redis:
                    await redis.setex(f"devkey:{key_hash}", 30, json.dumps(meta))
            except Exception:
                pass

            # Update last_used_at asynchronously (best-effort)
            try:
                from datetime import datetime, timezone
                key_obj.last_used_at = datetime.now(timezone.utc)
                key_obj.calls_total = (key_obj.calls_total or 0) + 1
                await session.commit()
            except Exception:
                pass

            return meta
    except Exception as exc:
        logger.warning("Developer key DB lookup failed: %s", exc)
        return None


async def _check_rate_limit(key_id: str, rpm: int) -> bool:
    """Sliding-window rate limit via Redis. Returns True if allowed."""
    if rpm <= 0:
        return True
    try:
        from api.db.redis_cache import get_redis
        redis = await get_redis()
        if not redis:
            return True  # No Redis → allow (fail open for dev)
        now = time.time()
        window_start = now - 60
        redis_key = f"devkey_rl:{key_id}"
        pipe = redis.pipeline()
        pipe.zremrangebyscore(redis_key, 0, window_start)
        pipe.zadd(redis_key, {str(now): now})
        pipe.zcard(redis_key)
        pipe.expire(redis_key, 61)
        results = await pipe.execute()
        current = results[2]
        return current <= rpm
    except Exception:
        return True  # fail open


async def resolve_developer_key_identity(request: Request) -> Optional[dict]:
    """Soft, non-blocking developer-key resolution — usable from ANY route,
    not just the hard-gated sandbox paths below.

    Returns the same metadata dict as the sandbox middleware's internal
    lookup (key_id/user_id/tier/env/rpm/daily) if the request carries a
    valid, active `aqoe_live_*`/`aqoe_test_*` key, or None if absent/invalid
    — callers decide what "no identity" means for them, this never raises
    or blocks. Used by org_manager.resolve_account_id() as a fallback
    identity source when no JWT is present, so that MCP-server / third-party
    agent calls authenticated with a client's own personal developer key can
    resolve to that client's account (same key_hash lookup the sandbox path
    already trusts — not an arbitrary client-supplied user_id claim).
    """
    raw_key = _extract_raw_key(request)
    if not raw_key:
        return None
    return await _lookup_key(raw_key)


async def developer_key_middleware(request: Request, call_next):
    """FastAPI middleware — authenticates aqoe_* keys on sandbox paths."""
    path = request.url.path

    if not _needs_dev_auth(path):
        return await call_next(request)

    raw_key = _extract_raw_key(request)
    if not raw_key:
        return JSONResponse(
            status_code=401,
            content={
                "error": "developer_key_required",
                "detail": (
                    "Pass your AQOE API key via "
                    "'Authorization: Bearer aqoe_live_...' "
                    "or 'X-API-Key: aqoe_live_...'"
                ),
            },
        )

    meta = await _lookup_key(raw_key)
    if not meta:
        return JSONResponse(
            status_code=401,
            content={
                "error": "invalid_developer_key",
                "detail": "Developer key not found, revoked, or expired.",
            },
        )

    # Rate limit
    allowed = await _check_rate_limit(meta["key_id"], meta["rpm"])
    if not allowed:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": "60"},
            content={
                "error": "rate_limit_exceeded",
                "detail": f"Rate limit: {meta['rpm']} calls/minute for {meta['tier']} tier.",
            },
        )

    # Inject state
    request.state.developer_key_id = meta["key_id"]
    request.state.developer_user_id = meta["user_id"]
    request.state.developer_tier = meta["tier"]
    request.state.is_sandbox = meta["env"] == "test"
    request.state.dev_key_env = meta["env"]

    return await call_next(request)
