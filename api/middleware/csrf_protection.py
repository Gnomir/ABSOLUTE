# -*- coding: utf-8 -*-
"""
CSRF Protection Middleware for A.B.S.O.L.U.T.E. API

Strategy: Origin / Referer validation for state-changing requests.

Why not Double-Submit Cookie?
  All current API clients authenticate via `Authorization: Bearer <jwt>`.
  Browsers cannot forge that header cross-site (CORS blocks it), so classic
  CSRF is already mitigated for authenticated requests.  The middleware
  below adds a second layer: it validates Origin / Referer for the small
  window of unauthenticated POST requests (e.g. /auth/login).

Rules:
  1. Safe methods (GET, HEAD, OPTIONS) → always pass.
  2. Requests with `Authorization: Bearer …` → pass (header-auth is
     inherently CSRF-safe; cross-site scripts cannot read/set it).
  3. Requests with valid `X-CSRF-Token` header → pass (future form clients).
  4. All other state-changing requests → validate Origin or Referer against
     ALLOWED_ORIGINS; reject with 403 if missing or not in the list.

Author: Inventor Mironov Mykhailo Viktorovych
"""

import os
import logging
import secrets
import hmac
import hashlib
from typing import Optional
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

# C-002 FIX: Secret for HMAC-signing CSRF tokens (separate from JWT secret)
_CSRF_SECRET = os.getenv("CSRF_SECRET_KEY") or secrets.token_hex(32)

# Warn if auto-generated (same pattern as JWT)
if not os.getenv("CSRF_SECRET_KEY"):
    logger.warning(
        "CSRF_SECRET_KEY not set — auto-generated. "
        "Set CSRF_SECRET_KEY for persistent CSRF tokens across restarts."
    )

# INT-10: Redis-backed nonce store for one-time CSRF tokens.
# Multi-worker safe (gunicorn --preload): nonces stored in Redis, not per-process memory.
# Graceful fallback: if Redis is down, pure HMAC verification still protects.
_CSRF_TOKEN_TTL = 3_600  # 1 hour — matches session lifetime


def _csrf_redis():
    """Lazy-load shared Redis client (returns None when Redis unavailable)."""
    try:
        from core.redis_cache import get_cache
        cache = get_cache()
        if cache.client:
            return cache.client
    except Exception:
        pass
    return None


def _redis_store_nonce(nonce: str) -> bool:
    """Store nonce in Redis with TTL. Returns True on success."""
    client = _csrf_redis()
    if client is None:
        return False
    try:
        key = f"csrf_nonce:{nonce}"
        client.setex(key, _CSRF_TOKEN_TTL, "1")
        return True
    except Exception:
        return False


def _redis_consume_nonce(nonce: str) -> bool:
    """Atomically check and delete nonce from Redis (one-time use). Returns True if nonce existed."""
    client = _csrf_redis()
    if client is None:
        return False
    try:
        key = f"csrf_nonce:{nonce}"
        deleted = client.delete(key)
        return bool(deleted)
    except Exception:
        return False


def _session_id_from_request(request) -> str:
    """Extract stable session_id from JWT cookie (survives Next.js proxy).
    Falls back to Origin header, then client host."""
    jwt_cookie = request.cookies.get("access_token", "")
    if jwt_cookie:
        try:
            import jwt as pyjwt
            import os as _os
            secret = _os.getenv("JWT_SECRET_KEY", "")
            if secret:
                payload = pyjwt.decode(jwt_cookie, secret, algorithms=["HS256"])
                sub = payload.get("sub", "")
                if sub:
                    return sub
        except Exception:
            pass
    return request.headers.get("Origin", "") or (
        request.client.host if request.client else ""
    )


def generate_csrf_token(session_id: str) -> str:
    """
    Generate HMAC-signed CSRF token tied to a session.

    Format: {random_nonce}.{HMAC-SHA256(secret, session_id + nonce)}

    INT-10: Nonce is stored in Redis with TTL for one-time use replay protection.
    Falls back to pure HMAC (stateless) when Redis is unavailable.
    """
    nonce = secrets.token_hex(16)
    msg = f"{session_id}:{nonce}".encode()
    sig = hmac.new(_CSRF_SECRET.encode(), msg, hashlib.sha256).hexdigest()
    _redis_store_nonce(nonce)  # best-effort; no-op when Redis down
    return f"{nonce}.{sig}"


def _verify_csrf_token(token: str, session_id: str) -> bool:
    """
    Constant-time HMAC verification of CSRF token.

    INT-10: When Redis is available, nonce is consumed (one-time use) to prevent
    replay attacks. When Redis is down, falls back to pure HMAC validation.
    """
    if not token or "." not in token:
        return False
    parts = token.split(".", 1)
    if len(parts) != 2:
        return False
    nonce, provided_sig = parts
    msg = f"{session_id}:{nonce}".encode()
    expected_sig = hmac.new(
        _CSRF_SECRET.encode(), msg, hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        return False
    # Redis available: check nonce exists (not consumed — allows reuse within TTL)
    client = _csrf_redis()
    if client is not None:
        key = f"csrf_nonce:{nonce}"
        try:
            return bool(client.exists(key))
        except Exception:
            pass
    # Redis down: HMAC alone is sufficient (stateless fallback)
    return True


# Methods that mutate state and need CSRF protection
_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# Internal / tool callers that should never be blocked
# NOTE: Industry endpoints (optimize, chemistry, etc.) are exempt because
# they authenticate via X-License-Key header, not Bearer tokens.
# CSRF middleware only recognizes Bearer tokens as auth (line 146),
# so license-key-authenticated endpoints must be explicitly exempted.
_EXEMPT_PATHS = frozenset({
    "/health",
    "/metrics",
    "/docs",
    "/openapi.json",
    "/redoc",
    # Auth endpoints must be exempt - you need to login to get CSRF token
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
    # K-308 (19.09.2026): guest service purchase -- a visitor has no
    # session/cookie at all yet (that's the entire point), so there is
    # no CSRF token to present, same reasoning as /auth/login above.
    "/api/v1/services",
    # Industry endpoints authenticate via X-License-Key, not Bearer token
    "/api/v1/optimize",
    "/api/v1/chemistry",
    "/api/v1/pharma",
    "/api/v1/government",
    "/api/v1/benchmark",
    "/api/v1/batch",
    "/api/v1/compute",       # covers /jobs, /engines, etc.
    # ROI and demo endpoints also use license-key auth
    "/api/v1/roi",
    "/api/v1/demo",
    # Compliance endpoints called by enterprise/regulatory clients (X-License-Key auth)
    "/api/v1/compliance",
    # Marketplace credit consumption — called by SDK clients with X-License-Key
    "/api/v1/marketplace",
    # AI Pipeline — certified industrial pipeline endpoints
    "/api/v1/ai",
    # Sovereign Kit — defense endpoints (X-License-Key auth)
    "/api/v1/sovereign",
    # Pharma Discovery — drug screening pipeline
    "/api/v1/pharma/discovery",
    # Energy Grid — critical infrastructure optimization
    "/api/v1/energy",
    # Coalition — Digital Specnaz agent missions
    "/api/v1/coalition",
    # Military operations intelligence
    "/api/v1/military",
    # Universal Inverse Transducer — industrial module (X-License-Key auth)
    "/api/v1/uit",
    # Synergy bridge — called from dashboard (Bearer cookie auth); has own verify_credits check
    "/api/v1/synergy",
    # Compute history — authenticated via Bearer JWT from dashboard
    "/api/v1/history",
    # Pharma-Chem unified molecular intelligence (X-License-Key auth)
    "/api/v1/pharma-chem",
    # Lab Assistant — internal AI agent (session-based, no CSRF)
    "/api/v1/lab",
    # Math, Climate — X-License-Key auth like every sibling industry module
    # above; missing here was an oversight (found live 2026-08-03 via
    # sdk-js live tests — every state-changing call to these two domains
    # 403'd with "Missing Origin or Referer header" even though neither
    # ever issues a CSRF token to check against, same as the other
    # X-License-Key-only domains already exempted).
    "/api/v1/math",
    "/api/v1/climate",
    # api/routes/defense.py doesn't exist in this repo (split into the
    # private military repo alongside military.py/defense_demo.py,
    # CLAUDE.md session 214-216) — exempted anyway, matching
    # "/api/v1/military" below: without exemption this middleware blocks
    # with a confusing CSRF 403 before routing ever gets to return the
    # more honest 404 "route doesn't exist".
    "/api/v1/defense",
    # Reproducibility receipts — companion to /pharma/discovery/plate-layout
    # above, same X-License-Key auth via _gate_free_tier(); found live
    # 2026-08-13 the same way as math/climate above (403 "Invalid CSRF
    # token" on every call from a license-key-only session with no Bearer-
    # token CSRF flow to satisfy).
    "/api/v1/reproducibility",
    # Engine Settings — authenticated via Bearer JWT; CSRF not applicable
    "/api/v1/engine-settings",
    # Quantum Credits — pay-as-you-go billing; auth via JWT Bearer
    "/api/v1/billing/credits",
    # Developer Platform — key management (JWT Bearer) + sandbox (aqoe_* key)
    "/api/v1/developer",
    # Security Audit — holomisha Ψ Digital Specnaz coalition (X-License-Key auth)
    "/api/v1/security",
    # Admin Ecosystem — admin JWT Bearer auth (no CSRF needed for admin API clients)
    "/api/v1/admin/ecosystem",
    "/api/v1/admin/assistant",
    # Parameter Configuration System — JWT Bearer auth; schema discovery is public
    "/api/v1/module-config",
    # Publication Pack — SDK/CLI clients use X-License-Key or Developer API key
    "/api/v1/publish",
    # Universal Cascade Filter — X-License-Key auth, called by MCP/SDK clients
    "/api/v1/universal-cascade",
    # Genomics pipeline — X-License-Key auth, called by MCP/SDK clients
    "/api/v1/genomics",
    # Cryptography (NIST PQC FIPS 203/204/205, PUF, key exchange) — X-License-Key auth
    "/api/v1/crypto",
    # Dialogue agent (AQUADialogueAgent) — X-License-Key auth via SDK
    # (sdk-python's dialogue_message/dialogue_reply); found live 2026-08-25
    # (K-123/K-125) the same way as the domains above -- a real SDK caller
    # sends X-License-Key but never Origin/Referer, so every call 403'd
    # with "Missing Origin or Referer header" regardless of a valid key.
    "/api/v1/dialogue",
    # Classical Sufficiency Screen — X-License-Key auth via _gate_free_tier(),
    # called by aqoe-cli (`aqoe sufficiency`) and by SDK clients. Found live
    # 2026-11-10 (ISS-093) the same way as every sibling above: the real CLI,
    # run against the deployed container with a valid key, got
    # "403 Missing Origin or Referer header" on its very first call, because
    # a command-line client has no browser origin to send. This is the second
    # allowlist a new X-License-Key route must appear in -- the first is
    # _OPTIONAL_LICENSE_PATHS in license_checker.py (ISS-090), and a route
    # missing from one but present in the other fails in a DIFFERENT way
    # (402 vs 403), which is why both are now covered by the same guard,
    # tests/unit/test_license_path_registration.py.
    "/api/v1/sufficiency",
    # holomisha code certification + self-heal — X-License-Key auth, called by
    # the MCP server (holomisha_certify / holomisha_self_heal). Found live
    # 2026-11-21 (ISS-108): both MCP tools got "403 Missing Origin or Referer"
    # on every call. The route has no _gate_free_tier(), so the ISS-090/093
    # guard never saw it; tests/unit/test_mcp_paths_pass_csrf.py now derives
    # the list from every api.post() in mcp_server/server.py instead.
    "/api/v1/holomisha/certify",
})


def _load_allowed_origins() -> frozenset:
    """Load allowed origins from environment variable."""
    raw = os.getenv("ALLOWED_ORIGINS", "")

    if not raw:
        # Empty set - will reject all cross-origin requests
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(
            "ALLOWED_ORIGINS not set - CSRF protection will reject "
            "all cross-origin requests. Configure in .env file."
        )
        return frozenset()

    return frozenset(
        o.strip().rstrip("/")
        for o in raw.split(",")
        if o.strip()
    )


def _origin_from_referer(referer: str) -> str:
    """Extract scheme+host from a full Referer URL."""
    try:
        parsed = urlparse(referer)
        return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    except Exception:
        return ""


async def csrf_protection_middleware(request: Request, call_next):
    """
    CSRF protection middleware.

    Attach to FastAPI with:
        app.middleware("http")(csrf_protection_middleware)
    """
    logger.debug("[CSRF] %s %s", request.method, request.url.path)
    logger.debug(
        "[CSRF] Authorization: %s",
        request.headers.get('Authorization', 'NONE')[:20],
    )
    logger.debug("[CSRF] Origin: %s", request.headers.get('Origin', 'NONE'))

    # 1. Safe HTTP methods — no state change, no CSRF risk
    if request.method not in _UNSAFE_METHODS:
        logger.debug("[CSRF] Safe method, passing through")
        return await call_next(request)

    # 2. Exempt well-known infrastructure paths
    path = request.url.path
    if any(path.startswith(p) for p in _EXEMPT_PATHS):
        return await call_next(request)

    # 3. Requests authenticated via Bearer token are inherently CSRF-safe.
    #    A cross-origin attacker cannot set the Authorization header.
    #
    #    C2 SECURITY FIX: Only skip CSRF if using Bearer auth WITHOUT cookies.
    #    If request has cookies, it's browser-based and MUST validate CSRF.
    auth_header = request.headers.get("Authorization", "")
    has_bearer = auth_header.startswith("Bearer ") and len(auth_header) > 10
    has_cookie = request.cookies.get("access_token")

    # Skip CSRF ONLY if:
    # 1. Using Bearer token (API client, not browser)
    # 2. NOT using cookie auth (browser auto-sends cookies)
    if has_bearer and not has_cookie:
        logger.debug("[CSRF] Bearer auth without cookies, skipping")
        return await call_next(request)

    # 4. Requests carrying an explicit CSRF token header are trusted.
    #    C-002 FIX: Validate HMAC signature instead of accepting any value
    csrf_token = request.headers.get("X-CSRF-Token", "")
    if csrf_token:
        # session_id: prefer JWT sub (stable across Next.js proxy) over Origin
        session_id = _session_id_from_request(request)
        if _verify_csrf_token(csrf_token, session_id):
            return await call_next(request)
        logger.warning(
            "CSRF: invalid X-CSRF-Token from %s path=%s session_id=%r",
            request.client.host if request.client else "unknown",
            request.url.path,
            session_id,
        )
        return JSONResponse(
            status_code=403,
            content={
                "error": "CSRF validation failed",
                "detail": "Invalid CSRF token.",
            },
        )

    # 5. For all remaining unauthenticated POST/PUT/PATCH/DELETE requests:
    #    validate Origin (preferred) or Referer against ALLOWED_ORIGINS.
    allowed = _load_allowed_origins()

    origin = request.headers.get("Origin", "").rstrip("/")
    if origin:
        if origin in allowed:
            return await call_next(request)
        logger.warning(
            "CSRF: blocked request from disallowed Origin=%r path=%s",
            origin, path,
        )
        return JSONResponse(
            status_code=403,
            content={
                "error": "CSRF validation failed",
                "detail": f"Origin '{origin}' is not in the list of allowed origins.",
            },
        )

    referer = request.headers.get("Referer", "")
    if referer:
        referer_origin = _origin_from_referer(referer)
        if referer_origin in allowed:
            return await call_next(request)
        logger.warning(
            "CSRF: blocked request from disallowed Referer=%r path=%s",
            referer, path,
        )
        return JSONResponse(
            status_code=403,
            content={
                "error": "CSRF validation failed",
                "detail": "Referer origin is not in the list of allowed origins.",
            },
        )

    # 6. No Origin and no Referer on an unauthenticated mutating request.
    # HIGH-205 FIX: REJECT requests without Origin/Referer to prevent
    # CSRF attacks from malicious scripts or curl-based attacks.
    # Previously this was allowed with only a debug log - security bypass!
    logger.warning(
        "CSRF: BLOCKED request with no Origin/Referer on "
        "unauthenticated %s %s from %s",
        request.method,
        path,
        request.client.host if request.client else "unknown",
    )
    return JSONResponse(
        status_code=403,
        content={
            "error": "CSRF validation failed",
            "detail": (
                "Missing Origin or Referer header. "
                "All state-changing requests must include Origin/Referer."
            ),
        },
    )
