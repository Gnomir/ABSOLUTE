"""
A.B.S.O.L.U.T.E. License Validation Middleware
Integrates blockchain registry with quantum computing API

SECURITY FIX #2 (April 14, 2026):
- CHANGED: License validation ENABLED by default (was disabled!)
- ADDED: Cache eviction to prevent memory leaks (FIX #9)
- ADDED: Proper error handling and logging

BUG #2/#3 FIX (April 16, 2026):
- CHANGED: _license_cache from dict to BoundedDict
- ADDED: Strict 100,000 entry limit with LRU eviction
- ADDED: 1-hour TTL for automatic cleanup

Author: Inventor Mironov Mykhailo Viktorovych
Mission: License enforcement for quantum computations
"""

import os
import time
import logging
from typing import Dict, Optional, Tuple
from fastapi import Request
from fastapi.responses import JSONResponse

# BUG #2/#3 FIX: Import BoundedDict for memory safety
from utils.bounded_collections import BoundedDict
from utils.validators import get_real_client_ip

logger = logging.getLogger(__name__)

# Paths where a missing X-License-Key does NOT 401 — the route handler owns
# what "no license" means for its own domain (2026-08-03: Lab Assistant's
# free tier, api/routes/lab_assistant.py — credit-gated, manual-mode-only
# access with no license key at all). A key that IS present is still fully
# validated exactly like any other quantum path (see _is_quantum_endpoint —
# /api/v1/lab stays listed there too), so paid-tier behavior is unchanged.
# 2026-08-08: extended to the medicine-portal pharma/chemistry/compliance
# tools — same free/credit-tier pattern (_check_domain_license_or_credit in
# api/routes/_engine_shared.py), site tools were hard-401ing for every
# unlicensed user.
_OPTIONAL_LICENSE_PATHS = frozenset({
    "/api/v1/lab",
    "/api/v1/pharma-chem",
    "/api/v1/pharma",
    "/api/v1/chemistry",
    "/api/v1/compliance",
    # 2026-08-13: /reproducibility/verify-plate-layout uses the same
    # _gate_free_tier() pattern as /pharma/discovery/plate-layout (its
    # companion endpoint) -- without this entry, X-License-Key was not
    # honored on this new prefix and every call 401'd with "License
    # validation required" even with a real dev key, caught live while
    # verifying the deployed container.
    "/api/v1/reproducibility",
    # 2026-08-29 (K-172): genomics_pipeline.py's 4 handlers (optimize-codon,
    # rna-fold, crispr-screen, analyze) take no `Request` param at all and
    # never read request.state.license/tier -- pure O(1) computation, no
    # license-aware logic anywhere in the file. But this prefix was still in
    # `quantum_paths` below (mandatory-license) and absent from this optional
    # list, so every JWT-only free-tier user (the only kind real accounts
    # produce -- see engine_settings.py's K-171 fix, same root cause) got a
    # hard 401 "License key required" on all 4 tools. Caught live: curl with
    # a real JWT cookie, no X-License-Key, against the deployed container.
    "/api/v1/genomics",
    # 2026-08-29 (K-173): found in the same audit pass as K-172, same exact
    # pattern -- universal_cascade.py::universal_screen() takes a `Request`
    # param but only for resolve_account_id() (to find the caller's own
    # compound_library), never for request.state.license/tier (grepped: 0
    # hits). Every JWT-only free-tier user got the middleware's bare
    # "License key required" 401 on POST /universal-cascade/screen and
    # GET /universal-cascade/templates alike. Caught live the same way.
    "/api/v1/universal-cascade",
    # 2026-11-10 (ISS-090): sufficiency.py uses the same _gate_free_tier()
    # pattern. Without this entry the prefix is neither a quantum endpoint
    # nor optional, so the middleware returns early, request.state.license
    # is never set, and _gate_free_tier() sends EVERY caller down the
    # free-tier credit branch -- a valid X-License-Key got a 402 "credits
    # balance 0". Caught live via TestClient while closing level 2, and it
    # is the fourth occurrence of this exact class (reproducibility
    # 13.08.2026, K-172, K-173). The class is now guarded by
    # tests/unit/test_license_path_registration.py, which fails if any
    # route module calling _gate_free_tier has a prefix missing here.
    "/api/v1/sufficiency",
})


def _get_config():
    """Lazy import to avoid circular imports at module load time."""
    try:
        from api.db.config_manager import config_manager
        return config_manager
    except Exception:
        return None


class LicenseValidator:
    """
    License validation middleware for quantum API endpoints.
    Validates license keys against PostgreSQL / blockchain registry.
    """

    # Hardcoded defaults (used when ConfigManager / PG unavailable)
    _FAIL_WINDOW_SECS_DEFAULT   = 300
    _FAIL_MAX_ATTEMPTS_DEFAULT  = 20
    _FAIL_BLOCK_SECS_DEFAULT    = 300

    # ── Brute-force constants — read from ConfigManager at runtime ────────────
    @property
    def _FAIL_WINDOW_SECS(self) -> int:
        cfg = _get_config()
        return cfg.get_int("license.fail_window_secs", self._FAIL_WINDOW_SECS_DEFAULT) if cfg else self._FAIL_WINDOW_SECS_DEFAULT

    @property
    def _FAIL_MAX_ATTEMPTS(self) -> int:
        cfg = _get_config()
        return cfg.get_int("license.fail_max_attempts", self._FAIL_MAX_ATTEMPTS_DEFAULT) if cfg else self._FAIL_MAX_ATTEMPTS_DEFAULT

    @property
    def _FAIL_BLOCK_SECS(self) -> int:
        cfg = _get_config()
        return cfg.get_int("license.fail_block_secs", self._FAIL_BLOCK_SECS_DEFAULT) if cfg else self._FAIL_BLOCK_SECS_DEFAULT

    def __init__(self):
        """Initialize license validator"""
        # SECURITY FIX #2: ENABLED by default (was "false"!)
        self.enabled = os.getenv(
            "ENABLE_LICENSE_VALIDATION",
            "true"
        ).lower() == "true"

        cfg = _get_config()
        license_ttl   = cfg.get_int("cache.license_ttl_seconds",   3_600)   if cfg else 3_600
        license_max   = cfg.get_int("cache.max_license_entries",   100_000)  if cfg else 100_000
        fail_log_ttl  = cfg.get_int("cache.fail_log_ttl_seconds",  600)      if cfg else 600
        fail_log_max  = cfg.get_int("cache.max_fail_log_entries",  50_000)   if cfg else 50_000

        # BUG #2/#3 FIX: BoundedDict prevents memory exhaustion
        self._license_cache: BoundedDict = BoundedDict(
            max_size=license_max,
            eviction_policy="lru",
            ttl_seconds=license_ttl,
        )

        self._fail_log: BoundedDict = BoundedDict(
            max_size=fail_log_max,
            eviction_policy="lru",
            ttl_seconds=fail_log_ttl * 2,
        )

        # Redis client reference (lazy, set on first use)
        self._cache_mgr = None

    async def __call__(
        self,
        request: Request,
        call_next
    ):
        """
        Middleware to validate license on quantum API requests

        Args:
            request: FastAPI request object
            call_next: Next middleware/handler

        Returns:
            Response from next handler or error
        """
        # PRODUCTION SECURITY: License validation cannot be
        # disabled in production. Development mode requires
        # explicit license key for testing.
        if not self.enabled:
            # TEST_MODE bypass: when running integration tests with
            # license validation explicitly disabled, pass through ALL
            # requests rather than rejecting with 503. This allows
            # tests to exercise endpoint logic without a running
            # license server.
            test_mode = os.getenv("TEST_MODE", "").lower() == "true"
            if test_mode:
                # Set default license on request.state so downstream
                # code that reads request.state.license (e.g.
                # _check_license in compute routes) can still work
                # without a real license key in tests.
                request.state.license = {
                    "valid": True,
                    "tier": "unlimited",
                    "source": "test_mode_bypass",
                }
                request.state.license_key = request.headers.get(
                    "X-License-Key", "test-license-key"
                )
                return await call_next(request)

            # Allow passthrough for safe endpoints in dev mode
            safe_paths = (
                "/health", "/docs", "/openapi.json", "/redoc",
                "/api/v1/auth/", "/api/v1/benchmark/",
                "/api/v1/blockchain/health",
                # Industry endpoints (don't require license in dev mode)
                "/api/v1/government/",
                "/api/v1/pharma/", "/api/v1/roi/",
                "/api/v1/demo/", "/api/v1/kernel/",
                "/api/v1/chemistry", "/api/v1/pharma-chem",
                "/api/v1/universal-cascade/", "/api/v1/genomics/",
                "/api/v1/crypto/",
                # Admin endpoints (don't require license in dev mode)
                "/api/v1/admin/",
                # Billing endpoints
                "/api/v1/billing/",
                # Compute endpoints
                "/api/v1/compute/",
                # WebSocket endpoint
                "/ws/",
                # SDK telemetry — manages its own auth via X-License-Key
                "/api/v1/sdk/",
                # AI Training (hyperopt, nas, weight_opt, prune, curriculum)
                "/api/v1/ai/",
                "/api/v1/admin/ai/",
                # EU AI Act compliance endpoints
                "/api/v1/compliance/",
                # Compute history — user's own saved results
                "/api/v1/history/",
                # Developer Platform — key management (JWT) + sandbox (aqoe_* key)
                "/api/v1/developer/",
            )
            if any(request.url.path.startswith(p) for p in safe_paths):
                # CRITICAL: Set license state so _check_license() in routes works
                request.state.license = {
                    "valid": True,
                    "tier": "unlimited",
                    "source": "dev_mode_safe_path",
                }
                request.state.license_key = request.headers.get(
                    "X-License-Key", "dev-mode-key"
                )
                return await call_next(request)

            # Log warning for audit trail
            logger.warning(
                "License validation disabled - rejecting request. "
                "Enable with ENABLE_LICENSE_VALIDATION=true"
            )
            return JSONResponse(
                status_code=503,
                content={
                    "error": "License validation service disabled",
                    "message": (
                        "License validation must be enabled in production. "
                        "Set ENABLE_LICENSE_VALIDATION=true."
                    )
                }
            )

        path = request.url.path
        is_optional = any(path.startswith(p) for p in _OPTIONAL_LICENSE_PATHS)

        # Skip non-quantum, non-optional endpoints
        if not self._is_quantum_endpoint(path) and not is_optional:
            return await call_next(request)

        # Extract license key from header
        license_key = request.headers.get("X-License-Key")

        if not license_key:
            if is_optional:
                # No request.state.license set — route handler decides
                # (e.g. lab_assistant.py falls back to its credit-gated
                # free tier when request.state.license is absent).
                return await call_next(request)
            return JSONResponse(
                status_code=401,
                content={
                    "error": "License key required",
                    "message": (
                        "Please provide X-License-Key header "
                        "with your request"
                    )
                }
            )

        # Brute-force check before hitting the blockchain
        client_ip = self._extract_client_ip(request)
        if self._is_ip_blocked(client_ip):
            return JSONResponse(
                status_code=429,
                content={
                    "error": "Too many invalid license attempts",
                    "message": "Too many invalid license key attempts from this IP. Try again in 5 minutes.",
                },
                headers={"Retry-After": str(self._FAIL_BLOCK_SECS)},
            )

        # Check cache first
        if self._is_license_cached(license_key):
            # Add full license info to request state
            cached_data = self._license_cache[license_key]
            request.state.license = cached_data.get('license_info', {})
            request.state.license_key = license_key
            return await call_next(request)

        # Validate license against blockchain
        validation_result = await self._validate_license_blockchain(
            license_key, server_ip=client_ip
        )

        # CRIT-002 FIX: _validate_license_blockchain ALWAYS returns dict now
        # Defensive: if legacy code returns bare bool, normalize to dict
        if not isinstance(validation_result, dict):
            validation_result = {
                "valid": bool(validation_result),
                "tier": None,
                "source": "legacy_bool"
            }

        if not validation_result.get("valid"):
            self._record_fail(client_ip)
            return JSONResponse(
                status_code=403,
                content={
                    "error": "Invalid or expired license",
                    "message": (
                        "License key is not valid or has expired. "
                        "Please contact support."
                    )
                }
            )

        # validation_result is ALWAYS dict with {"valid", "tier", "source"}
        # Cache the valid license WITH full license info
        self._cache_license(license_key, validation_result)

        # Add full license info to request state (always a dict)
        request.state.license = validation_result
        request.state.license_key = license_key

        # Proceed with request
        return await call_next(request)

    @staticmethod
    def _extract_client_ip(request: Request) -> str:
        """Extract real client IP (trusted-proxy-aware, prevents spoofing)."""
        return get_real_client_ip(request)

    def _get_cache(self):
        """Lazy-init Redis cache manager."""
        if self._cache_mgr is None:
            try:
                from core.redis_cache import get_cache
                self._cache_mgr = get_cache()
            except Exception:
                pass
        return self._cache_mgr

    def _is_ip_blocked(self, ip: str) -> bool:
        """Return True if this IP has exceeded the failed-attempt threshold."""
        now = time.time()
        window_start = now - self._FAIL_WINDOW_SECS
        key = f"license_fail:{ip}"

        cache = self._get_cache()
        if cache is not None:
            try:
                count = cache.client.zcount(key, window_start, "+inf")
                return int(count) >= self._FAIL_MAX_ATTEMPTS
            except Exception:
                pass

        # In-memory fallback
        timestamps = self._fail_log.get(ip, [])
        recent = [t for t in timestamps if t > window_start]
        return len(recent) >= self._FAIL_MAX_ATTEMPTS

    def _record_fail(self, ip: str) -> None:
        """Record a failed license validation attempt for this IP."""
        now = time.time()
        key = f"license_fail:{ip}"

        cache = self._get_cache()
        if cache is not None:
            try:
                pipe = cache.client.pipeline()
                pipe.zadd(key, {str(now): now})
                pipe.zremrangebyscore(key, 0, now - self._FAIL_WINDOW_SECS)
                pipe.expire(key, self._FAIL_WINDOW_SECS * 2)
                pipe.execute()
                return
            except Exception:
                pass

        # In-memory fallback
        timestamps = self._fail_log.get(ip, [])
        timestamps.append(now)
        # Prune old entries
        self._fail_log[ip] = [t for t in timestamps if t >
                              now - self._FAIL_WINDOW_SECS]

    @staticmethod
    def _same_subnet(ip1: str, ip2: str) -> bool:
        """Allow /24 subnet match — covers dynamic IP changes within one network."""
        try:
            return ip1.split(".")[:3] == ip2.split(".")[:3]
        except Exception:
            return False

    def _is_quantum_endpoint(self, path: str) -> bool:
        """Check if endpoint requires license validation"""
        # Public endpoints within quantum path prefixes — no license required
        public_paths = [
            "/api/v1/benchmark/specs",            # static system info, freely accessible
            "/api/v1/benchmark/quick",            # quick perf check, freely accessible
            "/api/v1/benchmark/history",          # historical runs, read-only, freely accessible
            "/api/v1/dashboard/stats",            # aggregated stats, auth-gated by JWT
            "/api/v1/dashboard/activity",         # activity feed, auth-gated by JWT
            "/api/v1/engine-settings",            # engine preference — JWT-gated, not license-gated
            # K-322 (19.09.2026): resolves the caller's OWN license_key from
            # their JWT identity -- the entire point is it must work with NO
            # X-License-Key header (that's what it's recovering). "/api/v1/
            # license" itself stays in quantum_paths below (mandatory) for
            # every other /license/* endpoint -- this is a narrow, explicit
            # carve-out for this one path only, same pattern as
            # /engine-settings above.
            "/api/v1/license/my-key",
            "/api/v1/billing/credits/packages",   # public catalog, no auth needed
            "/api/v1/billing/credits/estimate",   # budget calculator, no auth needed
            "/api/v1/billing/credits/balance",    # JWT-gated, not license-gated
            "/api/v1/billing/credits/history",    # JWT-gated, not license-gated
            "/api/v1/billing/credits/purchase",   # JWT-gated, Stripe payment
            "/api/v1/billing/credits/promo",      # JWT-gated, promo code redemption
        ]
        if any(path.startswith(p) for p in public_paths):
            return False

        quantum_paths = [
            "/api/v1/optimize",
            "/api/v1/chemistry",
            "/api/v1/batch",
            "/api/v1/benchmark",
            "/api/v1/pharma",
            "/api/v1/government",
            "/api/v1/compute",
            "/api/v1/license",
            "/api/v1/ai/",
            "/api/v1/compliance/",
            "/api/v1/uit",
            "/api/v1/pharma-chem",
            "/api/v1/lab",
            "/api/v1/security",
            "/api/v1/module-config",
            "/api/v1/publish",
            "/api/v1/universal-cascade",
            "/api/v1/genomics",
            "/api/v1/crypto",
            # Found live 2026-08-03 via sdk-js live tests: these five domains
            # all have route handlers calling _check_domain_license()/
            # _check_license() (api/routes/_engine_shared.py), but were never
            # added here. Since this list gates whether the middleware even
            # attempts license validation, every call to a handler on these
            # paths that reaches its license check unconditionally 401'd
            # with "License validation required" — regardless of a valid
            # X-License-Key — because request.state.license was never set
            # (the `if not self._is_quantum_endpoint(path): return await
            # call_next(request)` passthrough above skips validation
            # entirely for unlisted paths).
            "/api/v1/climate",
            "/api/v1/math",
            "/api/v1/energy",
            "/api/v1/sovereign",
            "/api/v1/coalition",
            # 2026-08-22: found live while building a Postman collection
            # entry for POST /synergy/certified-nas -- a valid
            # X-License-Key was unconditionally rejected with "License
            # validation required" even though the key worked fine
            # against /api/v1/pharma/*. Same root cause and same bug
            # class as the 2026-08-03 fix above (this list gates whether
            # the middleware even attempts validation at all) -- synergy
            # routes call _check_license()/_check_verify_credits()
            # (api/routes/synergy.py) but were never added here.
            "/api/v1/synergy",
            # 2026-08-25 (K-123/K-125): same bug class again -- /dialogue
            # (api/routes/dialogue.py, AQUADialogueAgent) never appeared
            # here, so request.state.license_key was never set for it.
            # Unlike the entries above, dialogue.py's handlers didn't even
            # call a license check themselves, so the practical effect was
            # worse than a spurious 401: EVERY caller, licensed or not,
            # fell through to the same module-global agent singleton with
            # zero identity to key isolation on. Adding this path is step
            # 1 of that fix -- it makes request.state.license_key reliably
            # available so the handler can key per-caller state on it, and
            # rejects callers with no key at all instead of silently
            # sharing state with everyone else.
            "/api/v1/dialogue",
        ]

        return any(path.startswith(p) for p in quantum_paths)

    def _is_license_cached(self, license_key: str) -> bool:
        """
        Check if license is in cache.

        BUG #2/#3 FIX: BoundedDict handles TTL automatically.
        If entry expired, BoundedDict raises KeyError on access.
        """
        # BoundedDict will auto-expire entries based on TTL
        # Just check if key exists (expired keys auto-removed)
        return license_key in self._license_cache

    def invalidate_license(self, license_key: str) -> None:
        """
        Immediately remove a license from the middleware cache.

        Call this whenever a license is suspended or revoked so that the
        1-hour TTL window cannot be exploited as a grace period.
        Without this, a revoked license would remain valid for up to 1 hour.
        """
        try:
            del self._license_cache[license_key]
            logger.info("License cache invalidated: %s...", license_key[:8])
        except KeyError:
            pass  # Already evicted or never cached

    def _cache_license(
        self,
        license_key: str,
        validation_result: Optional[Dict] = None
    ):
        """
        Cache validated license with BoundedDict (automatic cleanup)

        BUG #2/#3 FIX: BoundedDict handles eviction automatically.
        No manual cleanup needed - TTL and max_size enforced.
        """
        # BoundedDict automatically:
        # 1. Enforces max_size=100,000
        # 2. Evicts LRU entries when full
        # 3. Expires entries after 1-hour TTL

        # CRIT-002 FIX: No longer need isinstance check - always dict
        cache_entry = {
            'timestamp': time.time(),
            'license_info': validation_result,
            'created_at': time.time()  # For TTL tracking
        }
        self._license_cache[license_key] = cache_entry

    async def _validate_license_postgres(
        self,
        license_key: str,
        server_ip: Optional[str] = None,
    ) -> Optional[Dict]:
        """
        Validate license against PostgreSQL database.

        Server IP binding:
          - First validation with a given license: records the server IP.
          - Subsequent validations: checks IP matches (exact or /24 subnet).

        Returns license info dict on success, None on failure.
        """
        from datetime import datetime, timezone
        try:
            from api.db.database import AsyncSessionLocal
            from api.db.models import License
            from sqlalchemy import select

            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(License).where(
                        License.license_key == license_key,
                        License.status == "active",
                    )
                )
                lic = result.scalar_one_or_none()
                if lic is None:
                    return None

                # Enforce expiry
                if lic.expires_at:
                    expires = lic.expires_at
                    if expires.tzinfo is None:
                        expires = expires.replace(tzinfo=timezone.utc)
                    if expires < datetime.now(timezone.utc):
                        logger.warning(
                            f"License expired: {license_key[:8]}...")
                        return None

                # ── Server IP binding via hardware_id column ──────────────
                if server_ip and server_ip != "unknown":
                    bound_ip = getattr(lic, "hardware_id", None)
                    if not bound_ip:
                        # First activation — bind this server's IP
                        try:
                            from sqlalchemy import update
                            await session.execute(
                                update(License)
                                .where(License.license_key == license_key)
                                .values(hardware_id=server_ip)
                            )
                            await session.commit()
                            logger.info(
                                f"License {license_key[:8]}… bound to "
                                f"server IP {server_ip}"
                            )
                        except Exception as e:
                            logger.warning(f"Could not bind server IP: {e}")
                    elif (bound_ip != server_ip and
                          not self._same_subnet(bound_ip, server_ip)):
                        logger.warning(
                            f"License {license_key[:8]}… IP mismatch: "
                            f"bound={bound_ip} request={server_ip}"
                        )
                        return {
                            "valid": False,
                            "tier": None,
                            "source": "postgres",
                            "reason": "server_ip_mismatch",
                        }

                tier_val = lic.plan_type.value if hasattr(
                    lic.plan_type, "value") else lic.plan_type
                tier_allowed = lic.tier_allowed if lic.tier_allowed is not None else []

                return {
                    "tier":           tier_val,
                    "valid":          True,
                    "status":         lic.status,
                    "source":         "postgres",
                    "server_ip":      server_ip,
                    # K-245 (06.09.2026): max_qubits/calls_per_day/etc. were
                    # NEVER read from this DB row before -- every domain
                    # license check (_check_domain_license in
                    # api/routes/_engine_shared.py) enforced a static
                    # per-tier dict instead, so an admin-set custom
                    # max_qubits on a License row (AdminLicenseCreate
                    # already accepted one) was silently ignored, and a
                    # "contract" tier's admin-configured limits could never
                    # be enforced at all. Now sourced from the actual row.
                    "max_qubits":     lic.max_qubits,
                    "calls_per_day":  getattr(lic, "calls_per_day", None),
                    "requests_per_minute": getattr(lic, "requests_per_minute", None),
                    "search_credits": getattr(lic, "search_credits", None),
                    "cert_credits":   getattr(lic, "cert_credits", None),
                    "allowed_tools":  getattr(lic, "allowed_tools", None),
                    "verify_credits": lic.verify_credits,
                    "max_n_elements": lic.max_n_elements,
                    "coalition_tier": lic.coalition_tier,
                    "chip_slots":     lic.chip_slots,
                    "tier_allowed":   tier_allowed,
                    "sovereign_mode": bool(lic.sovereign_mode),
                }
        except Exception as e:
            logger.warning(f"PostgreSQL license lookup failed: {e}")
            return None

    async def _validate_license_blockchain(
        self,
        license_key: str,
        server_ip: Optional[str] = None,
    ) -> dict:
        """
        Validate license against blockchain registry with PostgreSQL fallback.

        Priority:
          1. Polygon blockchain (production)
          2. PostgreSQL database (primary local store)

        Returns:
            ALWAYS a dict with structure:
            - {"valid": True, "tier": "starter", "source": "..."} on success
            - {"valid": False, "tier": None, "source": None} on failure
        """
        # ── Try blockchain first ────────────────────────────────────────────
        polygon_rpc = os.getenv("POLYGON_RPC_URL")
        if polygon_rpc:
            try:
                from license_server.blockchain_registry import BlockchainLicenseRegistry
                registry = BlockchainLicenseRegistry(
                    rpc_url=polygon_rpc,
                    private_key=os.getenv("POLYGON_PRIVATE_KEY"),
                    contract_address=os.getenv("LICENSE_REGISTRY_CONTRACT")
                )
                if registry.contract:
                    license_data = await registry.validate_license(license_key)
                    if (license_data.get("exists", False) and
                            license_data.get("status") == 0):
                        return {
                            "valid": True,
                            "tier": license_data.get("tier", "starter"),
                            "source": "blockchain",
                        }
                    return {
                        "valid": False,
                        "tier": None,
                        "source": "blockchain"
                    }
            except Exception as e:
                logger.error(
                    f"Blockchain validation error: {e}", exc_info=True)

        # ── PostgreSQL fallback ──────────────────────────────────────────────
        pg_result = await self._validate_license_postgres(
            license_key, server_ip=server_ip
        )
        if pg_result:
            if not pg_result.get("valid", True):
                reason = pg_result.get("reason", "validation_failed")
                logger.warning(
                    f"License DENIED for key '{license_key[:8]}…': {reason}"
                )
                return {"valid": False, "tier": None, "source": "postgres"}

            logger.debug(
                f"License '{license_key[:8]}…' validated via PostgreSQL "
                f"(tier={pg_result['tier']})"
            )
            return {
                "valid":          True,
                "tier":           pg_result["tier"],
                "source":         "postgres",
                "max_qubits":     pg_result.get("max_qubits"),
                "calls_per_day":  pg_result.get("calls_per_day"),
                "requests_per_minute": pg_result.get("requests_per_minute"),
                "search_credits": pg_result.get("search_credits"),
                "cert_credits":   pg_result.get("cert_credits"),
                "allowed_tools":  pg_result.get("allowed_tools"),
                "verify_credits": pg_result.get("verify_credits"),
                "max_n_elements": pg_result.get("max_n_elements"),
                "coalition_tier": pg_result.get("coalition_tier"),
                "chip_slots":     pg_result.get("chip_slots"),
                "tier_allowed":   pg_result.get("tier_allowed", []),
                "sovereign_mode": pg_result.get("sovereign_mode", False),
            }

        # ── Fail closed ──────────────────────────────────────────────────────
        logger.warning(
            f"License validation DENIED for key '{license_key[:8]}…': "
            f"not found in blockchain or PostgreSQL."
        )
        return {
            "valid": False,
            "tier": None,
            "source": None,
        }


# Create global middleware instance
license_validator = LicenseValidator()
