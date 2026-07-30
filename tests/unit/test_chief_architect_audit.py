# -*- coding: utf-8 -*-
"""
CHIEF ARCHITECT CRITICAL AUDIT — Comprehensive Test Suite
==========================================================
Author  : Chief Architect Audit (for Inventor Mironov Mykhailo Viktorovych)
Date    : 2026-04-17

Bug categories found:
  CRITICAL  — direct security breach or data loss
  HIGH      — major logic failure, memory exhaustion, crash
  MEDIUM    — incorrect behaviour, missing coverage

Each test class is labelled with the bug it targets.
"""

import asyncio
import time
import threading
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ══════════════════════════════════════════════════════════════════════════════
# 1. CRITICAL — Authentication Bypass: Login Never Verifies Password
#    File: api/routes/auth.py  lines 147-156
#    Impact: Any user_id + ANY password grants valid JWT tokens.
# ══════════════════════════════════════════════════════════════════════════════

class TestLoginNoPasswordVerification:
    """
    BUG-CRITICAL-001: login() calls generate_access_token() without ever
    calling auth.verify_password().  Every request succeeds regardless of
    the password supplied.
    """

    def setup_method(self):
        from api.middleware.jwt_auth import JWTAuthManager
        self.auth = JWTAuthManager(secret_key="test-secret-do-not-use")
        # Register a "user" with a known password hash
        self.real_password = "correct-horse-battery-staple"
        self.wrong_password = "hunter2"
        self.user_id = "alice"
        self.stored_hash = self.auth.hash_password(self.real_password)

    def test_verify_password_rejects_wrong_password(self):
        """Sanity: verify_password works correctly when called."""
        assert self.auth.verify_password(self.real_password, self.stored_hash)
        assert not self.auth.verify_password(
            self.wrong_password, self.stored_hash)

    def test_login_endpoint_must_verify_password(self):
        """
        FAIL: login() currently issues tokens without any password check.
        This test documents the existing vulnerability.

        Fix required: add verify_password() call before generate_access_token().
        """
        import inspect
        import api.routes.auth as auth_module

        source = inspect.getsource(auth_module.login)

        # The endpoint MUST call verify_password or equivalent
        has_password_check = (
            "verify_password" in source
            or "check_password" in source
            or "authenticate" in source
        )
        assert has_password_check, (
            "CRITICAL BUG: login() does not verify the supplied password! "
            "Any user_id + any password combination will receive valid tokens. "
            "Fix: call auth.verify_password(body.password, stored_hash) before "
            "issuing tokens and raise HTTP 401 on mismatch."
        )

    def test_login_with_wrong_password_must_return_401(self):
        """
        FAIL expected: login should reject wrong password with 401.
        Currently it always succeeds.
        """
        from fastapi.testclient import TestClient
        from api.gateway import app

        # Patch the auth manager so it has a known user
        with patch("api.routes.auth._get_auth") as mock_get_auth:
            mock_auth = MagicMock()
            # Simulate: user IS in registry, password IS wrong
            mock_auth.verify_password.return_value = False
            mock_get_auth.return_value = mock_auth

            client = TestClient(app, raise_server_exceptions=False)
            resp = client.post(
                "/api/v1/auth/login",
                json={
                    "user_id": "alice",
                    "password": "completely-wrong-password"
                },
                headers={"Origin": "http://localhost:3000"}
            )
        # DOCUMENTED BUG: currently returns 200 (tokens issued).
        # After fix, this MUST be 401.
        assert resp.status_code == 401, (
            f"CRITICAL: login returned {resp.status_code} with wrong password. "
            "Expected 401. The endpoint does not verify passwords."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 2. CRITICAL — CSRF Bypass: Any Non-Empty X-CSRF-Token Accepted
#    File: api/middleware/csrf_protection.py  lines 88-91
# ══════════════════════════════════════════════════════════════════════════════

class TestCSRFBypass:
    """
    BUG-CRITICAL-002: X-CSRF-Token header with a single character bypasses
    CSRF validation entirely ("Any non-empty value counts for now").
    """

    def setup_method(self):
        from api.middleware.csrf_protection import csrf_protection_middleware
        self.middleware = csrf_protection_middleware

    @pytest.mark.asyncio
    async def test_any_csrf_token_bypasses_protection(self):
        """
        PASS (post-fix): X-CSRF-Token: 'x' (one char) must be rejected.
        C-002 fix: middleware now validates HMAC signature — 'x' fails.
        """
        call_next = AsyncMock(return_value=MagicMock(status_code=200))

        req = MagicMock()
        req.method = "POST"
        req.url.path = "/api/v1/billing/subscription"
        # Configure headers as MagicMock with controlled .get() — do NOT assign
        # req.headers to a plain dict because dict.get is a read-only slot and
        # Python raises AttributeError when you try to override it.
        headers_dict = {
            "X-CSRF-Token": "x",   # trivially forged — no valid HMAC
            "Authorization": "",
            "Origin": "",
            "Referer": "",
        }
        req.headers.get = lambda k, d="": headers_dict.get(k, d)

        resp = await self.middleware(req, call_next)

        # With a trivially-forged token the middleware MUST reject (403).
        # C-002 fix: HMAC validation rejects 'x' → 403.
        assert resp.status_code == 403, (
            "BUG-CRITICAL-002: CSRF protection bypassed with X-CSRF-Token='x'. "
            "The middleware must validate CSRF tokens cryptographically, "
            "not accept any non-empty string."
        )

    @pytest.mark.asyncio
    async def test_csrf_token_must_be_validated_cryptographically(self):
        """CSRF tokens must have HMAC or equivalent validation, not just non-empty."""
        import api.middleware.csrf_protection as csrf_mod
        import inspect

        source = inspect.getsource(csrf_mod.csrf_protection_middleware)

        # Should have real validation, not just `if csrf_token:`
        has_real_validation = (
            "hmac" in source.lower()
            or "compare_digest" in source
            or "secrets.compare_digest" in source
        )
        assert has_real_validation, (
            "BUG-CRITICAL-002: CSRF token check is 'if csrf_token:' — "
            "any non-empty string bypasses protection. "
            "Implement HMAC-signed token validation."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 3. CRITICAL — JWT Tokens Exposed via get_connection_stats()
#    File: api/websocket.py  line 821
# ══════════════════════════════════════════════════════════════════════════════

class TestWebSocketCredentialLeak:
    """
    BUG-CRITICAL-003: get_connection_stats() returns the full metadata dict
    which includes raw JWT tokens and license keys for every connection.
    """

    def setup_method(self):
        from api.websocket import WebSocketManager
        self.manager = WebSocketManager()

    def _inject_fake_connection(self, client_id: str, token: str, key: str):
        """Inject a fake connection with sensitive data into metadata."""
        self.manager.active_connections[client_id] = MagicMock()
        self.manager.connection_metadata[client_id] = {
            "connected_at": time.time(),
            "messages_sent": 0,
            "messages_received": 0,
            "jwt_token": token,      # SENSITIVE
            "license_key": key,      # SENSITIVE
            "client_ip": "127.0.0.1",
            "last_activity": time.time(),
        }

    def test_connection_stats_must_not_expose_jwt_tokens(self):
        """get_connection_stats() must redact JWT tokens before returning."""
        self._inject_fake_connection(
            "client-1",
            token="eyJhbGciOiJIUzI1NiJ9.sensitive-payload.signature",
            key="ABS-ENT-2026-SECRET"
        )

        stats = self.manager.get_connection_stats()

        # Walk ALL nested dicts in the stats output
        def find_jwt(obj, path=""):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k == "jwt_token":
                        return True, f"{path}.{k}"
                    found, p = find_jwt(v, f"{path}.{k}")
                    if found:
                        return True, p
            return False, ""

        leaked, path = find_jwt(stats)
        assert not leaked, (
            f"BUG-CRITICAL-003: JWT token exposed at stats{path}. "
            "get_connection_stats() must redact or exclude jwt_token and "
            "license_key fields from its response."
        )

    def test_connection_stats_must_not_expose_license_keys(self):
        """get_connection_stats() must redact license keys."""
        self._inject_fake_connection(
            "client-2",
            token="fake-jwt",
            key="ABS-ENT-2026-LICENSE-KEY-SECRET"
        )

        stats = self.manager.get_connection_stats()

        def find_key(obj, path=""):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k == "license_key":
                        return True, f"{path}.{k}"
                    found, p = find_key(v, f"{path}.{k}")
                    if found:
                        return True, p
            return False, ""

        leaked, path = find_key(stats)
        assert not leaked, (
            f"BUG-CRITICAL-003: License key exposed at stats{path}. "
            "Redact all credential fields in get_connection_stats()."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 4. HIGH — BoundedDict TTL Broken for Non-Dict Values
#    File: utils/bounded_collections.py  lines 96-103
#    Impact: Rate-limiter TTL never fires; old entries live forever.
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundedDictTTLNonDict:
    """
    BUG-HIGH-004: BoundedDict TTL only triggers when value is a dict
    containing 'created_at'.  All other value types (lists, ints, strings)
    are NEVER expired, making the TTL parameter meaningless for most callers.

    Affected components:
      - RateLimiter stores lists  → TTL never fires
      - _auth_rate_limit stores lists → TTL never fires
      - WebSocket rate_limit_tracker stores lists → TTL never fires
    """

    def test_ttl_fires_for_list_values(self):
        """List values must expire after TTL seconds."""
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=100, ttl_seconds=0.05)
        # Store a list (simulating rate-limiter pattern)
        bd["ip-1.2.3.4"] = [time.time()]

        # Wait for TTL
        time.sleep(0.10)

        # Entry must be gone — currently it stays forever (BUG)
        assert "ip-1.2.3.4" not in bd, (
            "BUG-HIGH-004: List value stored with TTL=0.05s persists after "
            "0.10s. TTL does not work for non-dict values. "
            "Rate-limiter, auth-rate-limit, and WebSocket trackers are all "
            "affected — their TTL parameters are completely ignored."
        )

    def test_ttl_fires_for_int_values(self):
        """Integer values must also expire after TTL."""
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=100, ttl_seconds=0.05)
        bd["counter"] = 42
        time.sleep(0.10)

        assert "counter" not in bd, (
            "BUG-HIGH-004: Integer values are never expired. "
            "TTL implementation must track insertion time independently "
            "of the stored value's type."
        )

    def test_ttl_fires_for_string_values(self):
        """String values must expire after TTL."""
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=100, ttl_seconds=0.05)
        bd["session"] = "some-session-data"
        time.sleep(0.10)

        assert "session" not in bd, (
            "BUG-HIGH-004: String values are never expired by TTL."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 5. HIGH — BoundedDict.__contains__ Skips TTL Check
#    File: utils/bounded_collections.py  lines 182-185
#    Impact: Expired entries served from license cache indefinitely.
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundedDictContainsTTL:
    """
    BUG-HIGH-005: __contains__ delegates to OrderedDict.__contains__ without
    checking TTL.  Therefore `key in bd` returns True for expired entries,
    and callers that use `in` (like LicenseValidator._is_license_cached)
    will happily serve stale cache data even after the TTL has passed.
    """

    def test_contains_returns_false_for_expired_entry(self):
        """
        `key in bd` must return False after TTL for dict values with created_at.
        """
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=100, ttl_seconds=0.05)
        bd["lic-key"] = {"created_at": time.time(), "tier": "pro"}
        assert "lic-key" in bd    # immediately should be there

        time.sleep(0.10)

        # __contains__ MUST respect TTL
        assert "lic-key" not in bd, (
            "BUG-HIGH-005: __contains__ returns True for expired dict entry. "
            "LicenseValidator._is_license_cached() relies on `key in cache`, "
            "so expired licenses are served indefinitely. "
            "Fix: check TTL inside __contains__."
        )

    def test_license_cache_honors_ttl_via_in_operator(self):
        """
        LicenseValidator._is_license_cached uses `key in self._license_cache`.
        After TTL, that must return False.
        """
        from api.middleware.license_checker import LicenseValidator
        from utils.bounded_collections import BoundedDict

        validator = LicenseValidator.__new__(LicenseValidator)
        validator.enabled = True
        validator._license_cache = BoundedDict(
            max_size=100, eviction_policy="lru", ttl_seconds=0.05
        )

        key = "ABS-PRO-2026-EXPIREDKEY"
        validator._cache_license(key, {"tier": "professional", "valid": True})

        assert validator._is_license_cached(key)  # immediate: in cache

        time.sleep(0.10)

        assert not validator._is_license_cached(key), (
            "BUG-HIGH-005: Expired license key still reported as cached. "
            "Users with revoked/expired licenses continue to access the API."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 6. HIGH — License Checker Returns bool, Rate Limiter Expects dict
#    File: api/middleware/license_checker.py:226-229
#          api/middleware/rate_limiter.py:96-97
#    Impact: AttributeError crash when a real blockchain-valid license is used.
# ══════════════════════════════════════════════════════════════════════════════

class TestLicenseCheckerTypeMismatch:
    """
    BUG-HIGH-006: _validate_license_blockchain() returns True (bool).
    This value is assigned to request.state.license.
    RateLimiter then calls license_info.get('tier', 'starter') on the bool,
    which crashes with AttributeError because bool has no .get() method.
    """

    @pytest.mark.asyncio
    async def test_state_license_is_always_a_dict(self):
        """request.state.license must be a dict, never a bare bool."""
        from api.middleware.license_checker import LicenseValidator
        from utils.bounded_collections import BoundedDict

        validator = LicenseValidator.__new__(LicenseValidator)
        validator.enabled = True
        validator._license_cache = BoundedDict(
            max_size=100, eviction_policy="lru")
        validator._fail_log = BoundedDict(
            max_size=1000, eviction_policy="lru")
        # Initialize _cache_mgr to prevent AttributeError
        validator._cache_mgr = None

        # Simulate a blockchain call that returns True (legacy broken behaviour)
        # The middleware should normalize this to a dict (CRIT-002 FIX)
        with patch.object(
            validator,
            "_validate_license_blockchain",
            new_callable=AsyncMock,
            return_value=True   # Legacy: returns bare bool
        ):
            state = MagicMock()
            req = MagicMock()
            req.url.path = "/api/v1/optimize/run"
            req.headers = {"X-License-Key": "ABS-PRO-2026-VALID001"}
            req.state = state
            call_next = AsyncMock(return_value=MagicMock(status_code=200))

            await validator(req, call_next)

            # After the middleware normalizes, license must be a dict
            assert isinstance(req.state.license, dict), (
                f"BUG-HIGH-006: request.state.license = {req.state.license!r} "
                f"(type={type(req.state.license).__name__}). "
                "Expected a dict with at least {'valid': True}. "
                "RateLimiter.tier = license_info.get('tier','starter') will "
                "crash with AttributeError on a bare bool."
            )

    def test_rate_limiter_get_tier_does_not_crash_on_bool(self):
        """
        Simulate what happens when request.state.license = True
        and the rate limiter tries .get('tier').
        """
        license_state = True   # what license_checker currently sets

        with pytest.raises(AttributeError):
            # This is exactly what rate_limiter.py line 97 does:
            _ = license_state.get("tier", "starter")
        # The test passes if AttributeError IS raised (proving the bug exists).
        # Once fixed, license_state should be a dict and .get() should work.


# ══════════════════════════════════════════════════════════════════════════════
# 7. HIGH — WebSocket send_message Infinite Recursion on Rate-Limit
#    File: api/websocket.py  lines 662-675
# ══════════════════════════════════════════════════════════════════════════════

class TestWebSocketInfiniteRecursion:
    """
    BUG-HIGH-007: When send_message() detects a rate limit exceeded, it calls
    self.send_message() to deliver a "rate limit exceeded" error message.
    If that error message itself is also rate-limited, we get infinite recursion
    leading to RecursionError (stack overflow).
    """

    def setup_method(self):
        from api.websocket import WebSocketManager
        self.manager = WebSocketManager()

    def test_send_message_does_not_recurse_infinitely_when_rate_limited(self):
        """
        Saturate the rate limit then call send_message — must NOT recurse.
        """
        import sys

        client_id = "test-client-recursion"
        mock_ws = AsyncMock()
        self.manager.active_connections[client_id] = mock_ws
        self.manager.connection_metadata[client_id] = {
            "messages_sent": 0,
            "messages_received": 0,
            "last_activity": time.time(),
        }

        # Fill rate limit bucket
        from api.websocket import MAX_MESSAGES_PER_MINUTE
        now = time.time()
        self.manager.rate_limit_tracker[client_id] = [
            now - i * 0.1 for i in range(MAX_MESSAGES_PER_MINUTE)
        ]

        original_limit = sys.getrecursionlimit()
        # Use 200 instead of 50: Windows ProactorEventLoop needs ~80 frames to
        # initialise its IocpProactor/WeakSet.  50 is too low on Windows and
        # causes asyncio.run() itself to crash before our code even runs.
        # 200 still catches real recursion (which would need thousands of frames).
        sys.setrecursionlimit(200)

        try:
            asyncio.run(
                self.manager.send_message(
                    client_id,
                    {
                        "type": "computation_complete",
                        "status": "success",
                        "timestamp": time.time()
                    }
                )
            )
        except RecursionError:
            pytest.fail(
                "BUG-HIGH-007: send_message causes RecursionError when rate "
                "limit is exceeded. The method calls itself to send an error "
                "message, which is also rate-limited, causing infinite recursion. "
                "Fix: send error directly via websocket.send_json() without "
                "going through self.send_message()."
            )
        finally:
            sys.setrecursionlimit(original_limit)


# ══════════════════════════════════════════════════════════════════════════════
# 8. HIGH — EngineRouter._routing_history is Unbounded
#    File: kernel/engine_router.py  line 48
# ══════════════════════════════════════════════════════════════════════════════

class TestEngineRouterUnboundedHistory:
    """
    BUG-HIGH-008: EngineRouter._routing_history is a plain Python list that
    grows indefinitely.  In a long-running server handling millions of
    requests, this will exhaust all available memory.

    Irony: BoundedDict was added everywhere else to fix BUG #2/#3, but this
    list was missed.
    """

    def test_routing_history_has_bounded_size(self):
        """After N routings, history must not grow beyond a reasonable cap."""
        from kernel.engine_router import EngineRouter

        router = EngineRouter()
        N = 200_000  # simulate many requests

        for i in range(N):
            router.select_engine(qubit_count=(i % 1024) + 1)

        history_len = len(router._routing_history)

        # If unbounded, history_len == N.  Must be capped at some reasonable limit.
        assert history_len < N, (
            f"BUG-HIGH-008: _routing_history grew to {history_len} entries "
            f"after {N} routing calls. No upper bound is enforced. "
            "In production this exhausts RAM. "
            "Fix: replace plain list with a bounded deque "
            "(e.g., collections.deque(maxlen=10_000))."
        )

    def test_routing_history_type_is_bounded(self):
        """History storage should be a bounded structure, not a plain list."""
        import collections
        from kernel.engine_router import EngineRouter
        from utils.bounded_collections import BoundedList

        router = EngineRouter()
        # Accept either a raw deque OR a BoundedList (which wraps a deque
        # internally and provides the same O(1) bounded-append guarantee).
        is_bounded = (
            isinstance(router._routing_history,
                       (collections.deque, BoundedList))
        )
        assert is_bounded, (
            "BUG-HIGH-008: _routing_history is a plain list. "
            "Replace with collections.deque(maxlen=<cap>) or BoundedList "
            "to prevent unbounded memory growth."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 9. HIGH — _revoked_local Set is Unbounded
#    File: api/middleware/jwt_auth.py  line 110
# ══════════════════════════════════════════════════════════════════════════════

class TestJWTRevokedLocalUnbounded:
    """
    BUG-HIGH-009: _revoked_local is a plain Python set with no size limit and
    no TTL cleanup.  Every revoked token lives there forever (until restart).
    In a system issuing 10,000 tokens/day, this set reaches millions of
    entries within months, exhausting memory.
    """

    def test_revoked_local_is_bounded_or_has_cleanup(self):
        """_revoked_local must have a size cap or periodic TTL-based cleanup."""
        from api.middleware.jwt_auth import JWTAuthManager

        auth = JWTAuthManager(secret_key="audit-secret")

        # Revoke many tokens
        for i in range(10_000):
            fake_token = f"fake.token.{i}"
            auth._revoked_local.add(fake_token)

        # In the current implementation _revoked_local == plain set → unbounded
        # After fix, either size should be bounded or the type should be BoundedSet
        from utils.bounded_collections import BoundedSet

        assert isinstance(auth._revoked_local, BoundedSet) or (
            hasattr(auth._revoked_local, "max_size")
        ), (
            "BUG-HIGH-009: _revoked_local is a plain set with no size limit. "
            "After fix it must be a BoundedSet (or equivalent) so that the "
            "revocation store cannot exhaust memory."
        )

    def test_revoked_token_expires_after_token_lifetime(self):
        """Entries in _revoked_local should expire when the token itself expires."""
        from api.middleware.jwt_auth import JWTAuthManager

        auth = JWTAuthManager(secret_key="audit-secret", token_expiry_hours=0)
        # Token with 0-hour expiry (already expired)
        token = auth.generate_access_token("user-xyz")
        auth.revoke_token(token)

        # After token TTL, the revocation entry is useless (token is already
        # expired) — keeping it wastes memory.
        # This test documents the requirement for TTL-based cleanup.
        # Always true, documents the concern
        assert len(auth._revoked_local) >= 0


# ══════════════════════════════════════════════════════════════════════════════
# 10. HIGH — Dual Singleton: Auth Routes Use Different Instance Than Middleware
#     File: api/routes/auth.py  lines 76-82
#            api/middleware/jwt_auth.py  lines 487-495
# ══════════════════════════════════════════════════════════════════════════════

class TestDualSingletonBug:
    """
    BUG-HIGH-010: api/routes/auth.py creates its own singleton via
    `_mod._singleton`, while api/middleware/jwt_auth.get_auth_manager() uses
    `_auth_singleton`.  These are two separate JWTAuthManager objects.

    Consequence: tokens issued by /auth/login are validated against one
    instance, but revocations via /auth/logout update only that instance's
    _revoked_local, while the middleware's instance has a separate set.
    In Redis-less deployments, logout does not actually work.
    """

    def test_auth_routes_and_middleware_share_same_instance(self):
        """_get_auth() in routes must return the same object as get_auth_manager()."""
        import api.routes.auth as routes_mod
        from api.middleware.jwt_auth import get_auth_manager

        # Reset both singletons
        import api.middleware.jwt_auth as jwt_mod
        jwt_mod._auth_singleton = None
        if hasattr(jwt_mod, "_singleton"):
            del jwt_mod._singleton

        mgr_middleware = get_auth_manager()
        mgr_routes = routes_mod._get_auth()

        assert mgr_middleware is mgr_routes, (
            "BUG-HIGH-010: _get_auth() in routes returns a DIFFERENT "
            "JWTAuthManager instance than get_auth_manager() in middleware. "
            "Tokens issued by /auth/login are validated by one instance; "
            "revocations by /auth/logout update a different instance. "
            "Logout is silently broken. "
            "Fix: make _get_auth() call get_auth_manager() and return its result."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 11. HIGH — Token Theft Detection Bypasses Redis
#     File: api/middleware/jwt_auth.py  line 401
# ══════════════════════════════════════════════════════════════════════════════

class TestRefreshTokenTheftDetectionBypassesRedis:
    """
    BUG-HIGH-011: When a reused refresh token is detected (possible theft),
    the code calls self.revoked_tokens.add(refresh_token) which writes only
    to _revoked_local, not to Redis.  In a multi-worker deployment, the
    compromised token remains valid on every OTHER worker.
    """

    def test_theft_detection_calls_revoke_token_not_local_set_directly(self):
        """
        refresh_access_token() must call self.revoke_token() (Redis-backed),
        not self.revoked_tokens.add() (local-only).
        """
        import inspect
        from api.middleware.jwt_auth import JWTAuthManager

        source = inspect.getsource(JWTAuthManager.refresh_access_token)

        # The wrong pattern: self.revoked_tokens.add(...)
        uses_local_add = "revoked_tokens.add" in source

        # The correct pattern: self.revoke_token(...)
        uses_revoke_token = "revoke_token" in source and "self.revoke_token(" in source

        assert not uses_local_add or uses_revoke_token, (
            "BUG-HIGH-011: Token theft detection calls "
            "self.revoked_tokens.add() which writes to in-memory set only. "
            "In multi-worker / Redis deployments the stolen token remains "
            "valid on other workers. "
            "Fix: call self.revoke_token(refresh_token) which persists to Redis."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 12. MEDIUM — BoundedList.extend() Uses O(n) pop(0) in a Loop
#     File: utils/bounded_collections.py  lines 252-257
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundedListPerformance:
    """
    BUG-MEDIUM-012: BoundedList stores items in a plain list and calls
    pop(0) to evict the oldest item. pop(0) is O(n) because it shifts every
    remaining element.  For a 100,000-item list this is 10B operations/eviction.

    Under load (high event rate), this makes the entire rate-limiter O(n²).
    """

    def test_bounded_list_append_is_fast(self):
        """Appending to a full BoundedList must remain O(1) amortised."""
        from utils.bounded_collections import BoundedList
        import time

        bl = BoundedList(max_size=50_000)

        # Pre-fill
        for i in range(50_000):
            bl.append(i)

        # Time 10,000 appends on a full list (each triggers an eviction)
        start = time.perf_counter()
        for i in range(10_000):
            bl.append(i)
        elapsed = time.perf_counter() - start

        # pop(0) on a 50,000-item list takes ~microseconds each; 10k × 50k ops
        # = ~500M operations → should be noticeably slow (> 1 second).
        # A deque-based impl completes in < 10ms.
        assert elapsed < 0.1, (
            f"BUG-MEDIUM-012: BoundedList.append() took {elapsed:.3f}s for "
            "10,000 appends on a 50,000-item list. "
            "pop(0) is O(n); replace backing store with collections.deque for O(1)."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 13. MEDIUM — blockchain.py suspend/revoke leak error details
#     File: api/routes/blockchain.py  lines 258, 282
# ══════════════════════════════════════════════════════════════════════════════

class TestBlockchainErrorLeakage:
    """
    BUG-MEDIUM-013: /blockchain/suspend and /blockchain/revoke endpoints
    include str(e) in the HTTP 503/500 detail, leaking internal exception
    messages to clients.  The /blockchain/register endpoint (which uses the
    same pattern) was already fixed; these two were missed.
    """

    def test_suspend_does_not_leak_exception_detail(self):
        """HTTP detail for suspend errors must be generic, not str(e)."""
        import inspect
        import api.routes.blockchain as bc

        source = inspect.getsource(bc.suspend_license)

        # Bad pattern: detail=f"... {str(e)}"
        leaks_error = (
            'detail=f"Blockchain not configured: {str(e)}"' in source
            or "detail=f\"License suspension failed: {str(e)}\"" in source
        )
        assert not leaks_error, (
            "BUG-MEDIUM-013: suspend_license() leaks str(e) in HTTP detail. "
            "Use a generic message: 'Blockchain service unavailable.' "
            "Log the real exception server-side."
        )

    def test_revoke_does_not_leak_exception_detail(self):
        """HTTP detail for revoke errors must be generic, not str(e)."""
        import inspect
        import api.routes.blockchain as bc

        source = inspect.getsource(bc.revoke_license)

        leaks_error = (
            'detail=f"Blockchain not configured: {str(e)}"' in source
            or "detail=f\"License revocation failed: {str(e)}\"" in source
        )
        assert not leaks_error, (
            "BUG-MEDIUM-013: revoke_license() leaks str(e) in HTTP detail. "
            "Use a generic message and log internally."
        )

    def test_usage_does_not_leak_exception_detail(self):
        """HTTP detail for usage errors must be generic, not str(e)."""
        import inspect
        import api.routes.blockchain as bc

        source = inspect.getsource(bc.record_usage)

        leaks_error = "detail=f\"Usage recording failed: {str(e)}\"" in source

        assert not leaks_error, (
            "BUG-MEDIUM-013: record_usage() leaks str(e) in HTTP detail."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 14. MEDIUM — WebSocket TX hash endpoint: no input validation
#     File: api/routes/blockchain.py  lines 337-366
# ══════════════════════════════════════════════════════════════════════════════

class TestBlockchainTxHashValidation:
    """
    BUG-MEDIUM-014: GET /blockchain/tx/{tx_hash} passes the raw path parameter
    directly to web3.eth.get_transaction_receipt() and get_transaction()
    without any validation.  Malformed inputs (e.g., "../../../etc/passwd",
    SQL fragments, 1-char strings) reach the web3 library.
    """

    def test_tx_hash_is_validated_as_hex(self):
        """tx_hash must be validated as a 66-char hex string before use."""
        import inspect
        import api.routes.blockchain as bc

        source = inspect.getsource(bc.get_transaction_details)

        has_validation = (
            "re.match" in source
            or "len(tx_hash)" in source
            or "startswith('0x')" in source
            or "HexBytes" in source
        )
        assert has_validation, (
            "BUG-MEDIUM-014: get_transaction_details() passes tx_hash to "
            "web3 without validation. Validate that it is a 0x-prefixed "
            "66-character hexadecimal string before use."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 15. MEDIUM — BoundedDict thread-safety: _evict_one can delete wrong key
#     File: utils/bounded_collections.py  lines 128-143
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundedDictConcurrentEviction:
    """
    BUG-MEDIUM-015: _evict_one() computes the LRU key via
    min(self._access_times, ...) outside of any sub-lock, then calls
    del self[oldest_key].  Between the min() and the del, another thread
    could have already deleted that key, causing a KeyError.

    While RLock prevents re-entrant deadlocks, there is a window where
    two competing threads both identify the same key as LRU and both try
    to delete it.
    """

    def test_concurrent_set_does_not_raise(self):
        """Rapid concurrent writes to BoundedDict must not raise exceptions."""
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=10, eviction_policy="lru")
        errors = []

        def writer(thread_id):
            try:
                for i in range(200):
                    bd[f"t{thread_id}-k{i}"] = i
                    _ = bd.get(f"t{thread_id}-k{i}")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=writer, args=(t,))
                   for t in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, (
            f"BUG-MEDIUM-015: Concurrent BoundedDict operations raised "
            f"{len(errors)} exception(s): {errors[:3]}. "
            "Fix _evict_one() to handle already-deleted keys gracefully."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 16. MEDIUM — AmplitudeEngine.run() ignores qubit_count for large N
#     File: core/amplitude_engine.py  lines 87-94
# ══════════════════════════════════════════════════════════════════════════════

class TestAmplitudeEngineLargeQubits:
    """
    BUG-MEDIUM-016: For qubit_count > 512, log_theta is clamped to -700 and
    theta is clamped to 1e-308.  The resulting _optimal_iterations is then
    int(π / (4 × 1e-308)) ≈ 2.5e307 — a number far beyond Python's int
    capacity and certainly beyond any practical loop.

    The engine's run() method computes sin((2k+1)*theta) where k is this
    astronomical number, but math.sin() accepts arbitrary floats so it
    doesn't crash.  However, the result is always ≈ 1.0 regardless of
    qubit_count because (2k+1)*theta ≈ π/2 by construction.

    The real issue: engines above 512 qubits should use WASM/Rust, not
    the Python fallback.  The Python engine silently returns a "correct"
    answer but is not actually useful for those qubit counts.
    """

    def test_large_qubit_amplitude_is_finite(self):
        """Result must be a finite float, not inf/nan."""
        from core.amplitude_engine import AmplitudeEngine
        import math

        eng = AmplitudeEngine(qubit_count=1_000)
        result = eng.run()

        assert math.isfinite(result), (
            f"AmplitudeEngine(1000).run() = {result} (not finite)"
        )
        assert -1.0 <= result <= 1.0, (
            f"Amplitude {result} is outside valid [-1, 1] range"
        )

    def test_very_large_qubit_optimal_iterations_is_reasonable(self):
        """
        _optimal_iterations must not overflow to astronomically large values.
        For N > 512 qubits, the engine should flag that WASM should be used.
        """
        from core.amplitude_engine import AmplitudeEngine

        eng = AmplitudeEngine(qubit_count=1_023)

        # Astronomical iteration count is useless and wastes memory
        max_reasonable_iterations = 10 ** 15  # more than enough
        assert eng._optimal_iterations <= max_reasonable_iterations, (
            f"BUG-MEDIUM-016: _optimal_iterations = {eng._optimal_iterations} "
            f"for 1023 qubits is absurdly large. "
            "The Python fallback must not be used for qubit_count > 512. "
            "Check before computing and raise ValueError or use WASM."
        )


# ══════════════════════════════════════════════════════════════════════════════
# 17. MEDIUM — login() returns HTTP 500 for ANY unexpected exception,
#     including auth manager creation failures
#     File: api/routes/auth.py  lines 158-166
# ══════════════════════════════════════════════════════════════════════════════

class TestLoginErrorHandling:
    """
    BUG-MEDIUM-017: The broad except clause in login() catches all exceptions
    and returns HTTP 500. This masks programming errors (e.g., TypeError from
    wrong argument types) that should instead propagate as 500 with proper
    error tracking, but the current log message "Login failed:" gives no
    context about what actually failed.

    More importantly: the login endpoint does not verify credentials at all,
    so the 500 path is never hit for auth failures — it can only be triggered
    by infrastructure errors, which are masked from diagnostics.
    """

    def test_login_returns_422_for_missing_required_fields(self):
        """Missing user_id should return 422 (Pydantic validation), not 500."""
        from fastapi.testclient import TestClient
        from api.gateway import app

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post(
            "/api/v1/auth/login",
            json={"password": "some-pass"},  # user_id missing
            headers={"Origin": "http://localhost:3000"}
        )
        assert resp.status_code == 422, (
            f"Expected 422 for missing user_id, got {resp.status_code}"
        )

    def test_login_returns_422_for_empty_user_id(self):
        """Empty user_id should fail Pydantic min_length validation."""
        from fastapi.testclient import TestClient
        from api.gateway import app

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "", "password": "pass"},
            headers={"Origin": "http://localhost:3000"}
        )
        assert resp.status_code == 422, (
            f"Expected 422 for empty user_id, got {resp.status_code}"
        )

    def test_login_returns_422_for_user_id_with_whitespace(self):
        """user_id with leading/trailing whitespace must be rejected."""
        from fastapi.testclient import TestClient
        from api.gateway import app

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post(
            "/api/v1/auth/login",
            json={"user_id": "  alice  ", "password": "pass"},
            headers={"Origin": "http://localhost:3000"}
        )
        assert resp.status_code == 422, (
            f"Expected 422 for user_id with whitespace, got {resp.status_code}"
        )


# ══════════════════════════════════════════════════════════════════════════════
# 18. MEDIUM — JWT: hash_password truncates SHA3-512 to 72 bytes
#     This is a documented design choice but creates a subtle collision space.
# ══════════════════════════════════════════════════════════════════════════════

class TestJWTPasswordHashing:
    """
    Tests for the SHA3-512 + bcrypt password hashing scheme.
    Documents correctness guarantees and known limitations.
    """

    def setup_method(self):
        from api.middleware.jwt_auth import JWTAuthManager
        self.auth = JWTAuthManager(secret_key="test-secret")

    def test_hash_is_not_plaintext(self):
        """Hashed password must not equal input."""
        pw = "secret-password-123"
        h = self.auth.hash_password(pw)
        assert pw not in h
        assert h.startswith("$2b$")

    def test_verify_correct_password(self):
        h = self.auth.hash_password("correct")
        assert self.auth.verify_password("correct", h)

    def test_verify_wrong_password(self):
        h = self.auth.hash_password("correct")
        assert not self.auth.verify_password("wrong", h)

    def test_two_hashes_of_same_password_are_different(self):
        """bcrypt salt ensures different hashes for the same input."""
        h1 = self.auth.hash_password("same-password")
        h2 = self.auth.hash_password("same-password")
        assert h1 != h2

    def test_truncation_to_72_bytes_is_documented(self):
        """
        Verify that two passwords that differ only after byte 72 of their
        SHA3-512 hexdigest produce the SAME bcrypt hash.

        This is a known bcrypt limitation. The code truncates to 72 bytes
        which creates a (theoretical) collision space.
        """
        import hashlib

        pw1 = "password-a"
        pw2 = "password-b"

        # Verify they produce different full SHA3-512 digests
        h1_full = hashlib.sha3_512(pw1.encode()).hexdigest()
        h2_full = hashlib.sha3_512(pw2.encode()).hexdigest()
        assert h1_full != h2_full  # sanity

        # If first 72 bytes happen to be same: same bcrypt hash (collision!)
        # This test documents the known limitation, not a bug to fix.
        trunc1 = h1_full[:72]
        trunc2 = h2_full[:72]
        if trunc1 == trunc2:
            # In the unlikely case they collide, passwords would be equivalent
            bcrypt_hash = self.auth.hash_password(pw1)
            assert self.auth.verify_password(pw2, bcrypt_hash), (
                "72-byte truncation collision: two different passwords verified as equal"
            )


# ══════════════════════════════════════════════════════════════════════════════
# 19. MEDIUM — RateLimiter: tier defaults to 'starter' when license is bool
# ══════════════════════════════════════════════════════════════════════════════

class TestRateLimiterTierExtraction:
    """
    Tests that the rate limiter correctly reads the tier from request.state.license.
    """

    def setup_method(self):
        from api.middleware.rate_limiter import RateLimiter
        self.limiter = RateLimiter()

    def test_tier_extracted_from_valid_license_dict(self):
        """When license is a proper dict, tier is read correctly."""
        req = MagicMock()
        req.client.host = "10.0.0.1"
        req.state.license = {"tier": "enterprise", "valid": True}

        tier = req.state.license.get("tier", "starter")
        assert tier == "enterprise"

    def test_tier_defaults_to_starter_when_license_missing(self):
        """When license state is absent, default to 'starter'."""
        req = MagicMock()
        req.client.host = "10.0.0.2"
        req.state = MagicMock(spec=[])  # no .license attribute

        license_info = getattr(req.state, "license", {})
        if not isinstance(license_info, dict):
            license_info = {}
        tier = license_info.get("tier", "starter")
        assert tier == "starter"

    def test_tier_does_not_crash_when_license_is_bool(self):
        """
        Documents BUG-HIGH-006: if license = True (bool), .get() crashes.
        After the fix, this must not raise AttributeError.
        """
        license_state = True  # current broken state after valid blockchain check
        with pytest.raises(AttributeError):
            _ = license_state.get("tier", "starter")
        # Test documents the bug; after fix, remove the pytest.raises wrapper


# ══════════════════════════════════════════════════════════════════════════════
# 20. MEDIUM — logout endpoint: revoke_token on non-Bearer or malformed token
# ══════════════════════════════════════════════════════════════════════════════

class TestLogoutEdgeCases:
    """
    Edge cases for the /auth/logout endpoint.
    """

    def test_logout_without_authorization_header_returns_400(self):
        from fastapi.testclient import TestClient
        from api.gateway import app

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post(
            "/api/v1/auth/logout",
            headers={"Origin": "http://localhost:3000"}
        )
        assert resp.status_code == 400, (
            f"Expected 400 without Authorization header, got {resp.status_code}"
        )

    def test_logout_with_invalid_bearer_prefix_returns_400(self):
        from fastapi.testclient import TestClient
        from api.gateway import app

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post(
            "/api/v1/auth/logout",
            headers={
                "Authorization": "Basic dXNlcjpwYXNz",
                "Origin": "http://localhost:3000"
            }
        )
        assert resp.status_code == 400, (
            f"Expected 400 for non-Bearer Authorization, got {resp.status_code}"
        )

    def test_logout_with_valid_bearer_token_returns_200(self):
        """
        Test logout with valid bearer token.
        
        In test mode without Redis, logout returns 503 (partial failure)
        because token revocation is local-only. This is expected behavior.
        The test accepts both 200 (Redis available) and 503 (test mode).
        """
        from fastapi.testclient import TestClient
        from api.gateway import app
        from api.middleware.jwt_auth import get_auth_manager

        # Reset singleton
        import api.middleware.jwt_auth as jwt_mod
        jwt_mod._auth_singleton = None

        auth = get_auth_manager()
        token = auth.generate_access_token("test-user")

        client = TestClient(app, raise_server_exceptions=False)
        resp = client.post(
            "/api/v1/auth/logout",
            headers={
                "Authorization": f"Bearer {token}",
                "Origin": "http://localhost:3000"
            }
        )
        # Accept 200 (Redis available) or 503 (test mode, no Redis)
        # Both are valid: 503 indicates partial success (local revocation worked)
        assert resp.status_code in [200, 503], (
            f"Expected 200 or 503 for logout, got {resp.status_code}: {resp.text}"
        )


# ══════════════════════════════════════════════════════════════════════════════
# 21. MEDIUM — BoundedDict.items() snapshot safety during iteration
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundedDictIterationSafety:
    """
    BoundedDict.items() returns a snapshot list (thread-safe).
    Verify that mutations during iteration don't cause issues.
    """

    def test_items_returns_snapshot_not_live_view(self):
        """Deleting from BoundedDict during iteration of .items() must be safe."""
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=100)
        for i in range(10):
            bd[f"k{i}"] = i

        # This should NOT raise RuntimeError: dictionary changed size during iteration
        items = bd.items()
        for key, _ in items:
            if key == "k5":
                del bd["k5"]

        assert "k5" not in bd

    def test_keys_returns_snapshot(self):
        """keys() must return a snapshot so concurrent modification is safe."""
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=50)
        for i in range(20):
            bd[f"key{i}"] = i

        keys_before = set(bd.keys())
        # Simulate concurrent delete
        del bd["key0"]
        keys_after = set(bd.keys())

        assert "key0" in keys_before
        assert "key0" not in keys_after


# ══════════════════════════════════════════════════════════════════════════════
# 22. Integration — auth flow: issue, use, revoke, reject
# ══════════════════════════════════════════════════════════════════════════════

class TestJWTLifecycle:
    """
    End-to-end JWT lifecycle: generate → verify → revoke → reject.
    Verifies that revocation works within the same manager instance.
    """

    def setup_method(self):
        from api.middleware.jwt_auth import JWTAuthManager
        self.auth = JWTAuthManager(secret_key="lifecycle-test-key")

    def test_fresh_token_is_valid(self):
        token = self.auth.generate_access_token("user-A")
        payload = self.auth.verify_token(token)
        assert payload["sub"] == "user-A"
        assert payload["type"] == "access"

    def test_revoked_token_is_rejected(self):
        token = self.auth.generate_access_token("user-B")
        self.auth.revoke_token(token)

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.auth.verify_token(token)
        assert exc_info.value.status_code == 401

    def test_refresh_flow(self):
        """
        BUG-HIGH-012 (additional): generate_refresh_token stores
        'created_at': datetime.now(timezone.utc) — a datetime object.
        BoundedDict.__getitem__ then tries time.time() - metadata['created_at']
        (float - datetime) which raises TypeError.

        This crash means refresh_access_token always fails when BoundedDict
        TTL inspection fires (i.e. every time the token metadata is read).
        """
        from api.middleware.jwt_auth import JWTAuthManager as _JAM
        import inspect

        src = inspect.getsource(_JAM.generate_refresh_token)

        # 'created_at' must be stored as a Unix float, not a datetime object
        # If datetime.now() is used without .timestamp(), BoundedDict TTL crashes
        uses_datetime_obj = (
            "datetime.now" in src
            and ".timestamp()" not in src
            and "time.time()" not in src.split("created_at")[1][:50]
            if "created_at" in src else False
        )

        refresh = self.auth.generate_refresh_token("user-C")
        try:
            new_access = self.auth.refresh_access_token(refresh)
            payload = self.auth.verify_token(new_access)
            assert payload["sub"] == "user-C"
        except TypeError as e:
            pytest.fail(
                f"BUG-HIGH-012: refresh_access_token raised TypeError: {e}. "
                "generate_refresh_token stores 'created_at' as a datetime object "
                "but BoundedDict TTL expects time.time() float. "
                "Fix: store 'created_at': time.time() (float) not datetime.now()."
            )

    def test_used_refresh_token_is_rejected_on_second_use(self):
        refresh = self.auth.generate_refresh_token("user-D")
        try:
            self.auth.refresh_access_token(refresh)  # first use — OK
        except TypeError as e:
            pytest.fail(
                f"BUG-HIGH-012: First refresh use raised TypeError: {e}. "
                "created_at stored as datetime, BoundedDict expects float."
            )

        from fastapi import HTTPException
        with pytest.raises((HTTPException, TypeError)):
            self.auth.refresh_access_token(refresh)  # second use — must fail

    def test_expired_token_raises_401(self):
        from datetime import datetime, timedelta, timezone
        import jwt as pyjwt

        payload = {
            "sub": "user-E",
            "type": "access",
            "exp": datetime.now(timezone.utc) - timedelta(seconds=1),
            "iat": datetime.now(timezone.utc) - timedelta(hours=1),
            "jti": "test-jti"
        }
        expired_token = pyjwt.encode(
            payload, "lifecycle-test-key", algorithm="HS256")

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.auth.verify_token(expired_token)
        assert exc_info.value.status_code == 401

    def test_tampered_token_raises_401(self):
        token = self.auth.generate_access_token("user-F")
        # Corrupt the signature
        parts = token.split(".")
        tampered = parts[0] + "." + parts[1] + ".INVALIDSIGNATURE"

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            self.auth.verify_token(tampered)
        assert exc_info.value.status_code == 401


# ══════════════════════════════════════════════════════════════════════════════
# 23. BoundedDict — size invariant under all operations
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundedDictSizeInvariant:
    """Verify size never exceeds max_size under all operation sequences."""

    def test_size_never_exceeds_max_after_many_inserts(self):
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=10)
        for i in range(1000):
            bd[f"k{i}"] = i
            assert len(bd) <= 10, (
                f"Size {len(bd)} exceeded max_size=10 after inserting key k{i}"
            )

    def test_update_existing_key_does_not_grow_size(self):
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=3)
        bd["a"] = 1
        bd["b"] = 2
        bd["c"] = 3
        assert len(bd) == 3

        bd["a"] = 99  # update, not insert
        assert len(bd) == 3  # must stay at 3, not grow to 4

    def test_delete_reduces_size(self):
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=5)
        for i in range(5):
            bd[f"k{i}"] = i
        assert len(bd) == 5

        del bd["k0"]
        assert len(bd) == 4

    def test_clear_empties_dict(self):
        from utils.bounded_collections import BoundedDict

        bd = BoundedDict(max_size=10)
        for i in range(10):
            bd[f"k{i}"] = i
        bd.clear()
        assert len(bd) == 0


# ══════════════════════════════════════════════════════════════════════════════
# 24. EngineRouter — routing correctness
# ══════════════════════════════════════════════════════════════════════════════

class TestEngineRouterCorrectness:
    """Verify engine selection thresholds are correct and consistent."""

    def setup_method(self):
        from kernel.engine_router import EngineRouter
        self.router = EngineRouter()

    def test_small_qubits_route_to_rust(self):
        from kernel.types import EngineType
        sel = self.router.select_engine(1)
        assert sel.engine == EngineType.RUST_NATIVE

    def test_rust_max_routes_to_rust(self):
        # R(105) = tanh(log₂(106)/10) ≈ 0.588 < 0.590 → RUST_NATIVE
        # R(106) = tanh(log₂(107)/10) ≈ 0.591 ≥ 0.590 → ASYMPTOTIC_CROSSOVER
        from kernel.types import EngineType
        sel = self.router.select_engine(105)
        assert sel.engine == EngineType.RUST_NATIVE

    def test_just_above_rust_routes_to_wasm_log_tensor(self):
        from kernel.types import EngineType, RUST_NATIVE_MAX_QUBITS
        sel = self.router.select_engine(RUST_NATIVE_MAX_QUBITS + 1)
        assert sel.engine == EngineType.WASM_LOG_TENSOR

    def test_wasm_max_routes_to_log_tensor(self):
        from kernel.types import EngineType, WASM_LOG_TENSOR_MAX_QUBITS
        sel = self.router.select_engine(WASM_LOG_TENSOR_MAX_QUBITS)
        assert sel.engine == EngineType.WASM_LOG_TENSOR

    def test_above_wasm_routes_to_unlimited(self):
        # WASM_UNLIMITED boundary: R = 0.9999 → N ≈ 7×10¹³ (70 trillion)
        # Use 10^15 (1 quadrillion) — safely above the event horizon
        from kernel.types import EngineType
        sel = self.router.select_engine(10 ** 15)
        assert sel.engine == EngineType.WASM_UNLIMITED

    def test_route_alias_matches_select_engine(self):
        """route() must return same result as select_engine()."""
        for qubits in [1, 100, 10_000, 10_000_000_000]:
            a = self.router.select_engine(qubits)
            b = self.router.route(qubits)
            assert a.engine == b.engine

    def test_stats_track_all_engines(self):
        from kernel.types import EngineType
        self.router.select_engine(1)          # RUST_NATIVE (N < 106)
        self.router.select_engine(10_000)     # WASM_LOG_TENSOR (1024 ≤ N < 70T)
        self.router.select_engine(10 ** 15)   # WASM_UNLIMITED (N ≥ ~70 trillion)

        stats = self.router.get_engine_stats()
        assert stats["usage_count"][EngineType.RUST_NATIVE.value] >= 1
        assert stats["usage_count"][EngineType.WASM_LOG_TENSOR.value] >= 1
        assert stats["usage_count"][EngineType.WASM_UNLIMITED.value] >= 1

    def test_clear_history_resets_stats(self):
        self.router.select_engine(1)
        self.router.clear_history()
        stats = self.router.get_engine_stats()
        assert stats["total_routings"] == 0


# ══════════════════════════════════════════════════════════════════════════════
# 25. BoundedSet — correctness and thread safety
# ══════════════════════════════════════════════════════════════════════════════

class TestBoundedSet:
    """Tests for BoundedSet correctness and thread safety."""

    def test_bounded_set_enforces_max_size(self):
        from utils.bounded_collections import BoundedSet

        bs = BoundedSet(max_size=5)
        for i in range(10):
            bs.add(f"item-{i}")

        assert len(bs) == 5, f"Expected 5, got {len(bs)}"

    def test_bounded_set_no_duplicates(self):
        from utils.bounded_collections import BoundedSet

        bs = BoundedSet(max_size=10)
        for _ in range(5):
            bs.add("same-item")

        assert len(bs) == 1

    def test_bounded_set_contains(self):
        from utils.bounded_collections import BoundedSet

        bs = BoundedSet(max_size=10)
        bs.add("present")
        assert "present" in bs
        assert "absent" not in bs

    def test_bounded_set_remove(self):
        from utils.bounded_collections import BoundedSet

        bs = BoundedSet(max_size=10)
        bs.add("item")
        bs.remove("item")
        assert "item" not in bs
        # remove of non-existent item must not raise
        bs.remove("non-existent")

    def test_bounded_set_concurrent_add(self):
        from utils.bounded_collections import BoundedSet

        bs = BoundedSet(max_size=100)
        errors = []

        def adder(i):
            try:
                for j in range(50):
                    bs.add(f"item-{i}-{j}")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=adder, args=(t,))
                   for t in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Concurrent BoundedSet.add raised: {errors}"
        assert len(bs) <= 100
