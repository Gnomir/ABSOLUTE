# -*- coding: utf-8 -*-
"""
Unit tests for License Checker Middleware
(api/middleware/license_checker.py)

Covers:
- _is_quantum_endpoint() — all industry module paths recognised
- License header absent → 401
- License present → passes through (no blockchain call in unit tests)
- Cache behaviour (hit / miss)

Author: Inventor Mironov Mykhailo Viktorovych
"""

import time
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ── Helpers ──────────────────────────────────────────────────────────────────

def _make_request(path: str, license_key: str | None = None,
                  cached_license: dict | None = None):
    req = MagicMock()
    req.url.path = path
    req.headers = {}
    if license_key:
        req.headers = {"X-License-Key": license_key}
    req.state = MagicMock()
    req.state.license = cached_license or {}
    req.state.license_key = license_key
    return req


# ── _is_quantum_endpoint ─────────────────────────────────────────────────────

class TestIsQuantumEndpoint:

    def setup_method(self):
        from api.middleware.license_checker import LicenseValidator
        self.validator = LicenseValidator.__new__(LicenseValidator)
        self.validator.enabled = True
        self.validator._license_cache = {}
        self.validator._cache_ttl = 3600
        self.validator._max_cache_size = 100_000

    # ── Paths that MUST require a license ────────────────────────────────────

    @pytest.mark.parametrize("path", [
        "/api/v1/optimize",
        "/api/v1/optimize/run",
        "/api/v1/chemistry",
        "/api/v1/batch",
        "/api/v1/benchmark",
        "/api/v1/logistics",
        "/api/v1/logistics/route",
        "/api/v1/logistics/fleet",
        "/api/v1/finance",
        "/api/v1/finance/portfolio",
        "/api/v1/defense",
        "/api/v1/defense/trajectory",
        "/api/v1/pharma",
        "/api/v1/pharma/compound",
        "/api/v1/government",
        "/api/v1/government/budget",
        "/api/v1/government/audit",
        "/api/v1/government/urban",
        "/api/v1/government/emergency",
    ])
    def test_quantum_paths_require_license(self, path):
        assert self.validator._is_quantum_endpoint(path), \
            f"Expected {path!r} to be recognised as a quantum endpoint"

    # ── Paths that must NOT require a license ─────────────────────────────────

    @pytest.mark.parametrize("path", [
        "/health",
        "/metrics",
        "/docs",
        "/openapi.json",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/demo",
        "/api/v1/blockchain/status",
        "/",
    ])
    def test_non_quantum_paths_skip_license(self, path):
        assert not self.validator._is_quantum_endpoint(path), \
            f"Expected {path!r} NOT to require a license"


# ── Middleware call behaviour ─────────────────────────────────────────────────

class TestLicenseMiddlewareCall:

    def setup_method(self):
        from api.middleware.license_checker import LicenseValidator
        from utils.bounded_collections import BoundedDict
        self.validator = LicenseValidator.__new__(LicenseValidator)
        self.validator.enabled = True
        # Use real BoundedDict (with 1-hour TTL) so TTL logic works in tests
        self.validator._license_cache = BoundedDict(
            max_size=100_000, eviction_policy="lru", ttl_seconds=3600
        )
        self.validator._cache_ttl = 3600
        self.validator._max_cache_size = 100_000
        # FIX: Initialize _cache_mgr to None (normally done in __init__)
        self.validator._cache_mgr = None
        # Initialize brute-force protection
        self.validator._fail_log = BoundedDict(
            max_size=50_000, eviction_policy="lru", ttl_seconds=600
        )

    def _run(self, coro):
        return asyncio.run(coro)

    def test_non_quantum_path_skips_validation(self):
        """Non-quantum paths pass through without license check."""
        req = _make_request("/health")
        call_next = AsyncMock(return_value=MagicMock(status_code=200))
        resp = self._run(self.validator(req, call_next))
        call_next.assert_called_once()
        assert resp.status_code == 200

    def test_missing_license_key_returns_401(self):
        """Quantum path without X-License-Key header → 401."""
        req = _make_request("/api/v1/government/budget", license_key=None)
        call_next = AsyncMock()
        resp = self._run(self.validator(req, call_next))
        assert resp.status_code == 401
        call_next.assert_not_called()

    def test_missing_license_key_on_logistics_returns_401(self):
        """Newly added logistics path without license → 401."""
        req = _make_request("/api/v1/logistics/route", license_key=None)
        call_next = AsyncMock()
        resp = self._run(self.validator(req, call_next))
        assert resp.status_code == 401

    def test_cached_license_passes_through(self):
        """Valid cached license bypasses blockchain and proceeds."""
        key = "ABS-PRO-2026-AABBCCDD"
        # Use _cache_license to properly populate BoundedDict (sets _insert_times)
        self.validator._cache_license(
            key, {"tier": "professional", "valid": True})
        req = _make_request("/api/v1/finance/portfolio", license_key=key)
        call_next = AsyncMock(return_value=MagicMock(status_code=200))
        resp = self._run(self.validator(req, call_next))
        call_next.assert_called_once()
        assert resp.status_code == 200

    def test_expired_cache_entry_not_used(self):
        """Expired cache entry falls through to blockchain (returns 403 if
        blockchain unavailable — expected in unit tests)."""
        key = "ABS-STR-2026-EXPIRED0"
        # Insert the key, then advance time to simulate TTL expiry
        self.validator._cache_license(key, {"tier": "starter", "valid": True})
        req = _make_request("/api/v1/government/audit", license_key=key)
        call_next = AsyncMock()
        # Patch time so BoundedDict reports the key as expired (past 1h TTL)
        with patch('utils.bounded_collections.time') as mock_time:
            mock_time.time.return_value = time.time() + 7201
            # Blockchain unreachable in unit tests → _validate_license_blockchain
            # returns False → 403
            resp = self._run(self.validator(req, call_next))
        assert resp.status_code in (401, 403)
        call_next.assert_not_called()

    def test_disabled_validator_returns_503(self):
        """When ENABLE_LICENSE_VALIDATION=false, returns 503 (fail closed)."""
        self.validator.enabled = False
        # Use a quantum path NOT in safe_paths to trigger 503
        req = _make_request(
            "/api/v1/chemistry", license_key=None
        )
        call_next = AsyncMock(return_value=MagicMock(status_code=200))
        # Patch TEST_MODE to False to ensure we don't bypass 503

        def mock_getenv(key, default=''):
            return 'false' if key == 'TEST_MODE' else default

        with patch('os.getenv', side_effect=mock_getenv):
            resp = self._run(self.validator(req, call_next))
        # Security fix: disabled validation returns 503
        assert resp.status_code == 503
        call_next.assert_not_called()


# ── Cache mechanics ───────────────────────────────────────────────────────────

class TestLicenseCache:

    def setup_method(self):
        from api.middleware.license_checker import LicenseValidator
        self.validator = LicenseValidator.__new__(LicenseValidator)
        self.validator.enabled = True
        self.validator._license_cache = {}
        self.validator._cache_ttl = 3600
        self.validator._max_cache_size = 100_000

    def test_cache_hit_within_ttl(self):
        key = "ABS-ENT-2026-CACHEHIT"
        self.validator._license_cache[key] = {
            "timestamp": time.time() - 10,  # 10 seconds ago
            "license_info": {},
        }
        assert self.validator._is_license_cached(key)

    def test_cache_miss_after_ttl(self):
        """After TTL expires, BoundedDict reports cache miss."""
        from utils.bounded_collections import BoundedDict
        # Create a real BoundedDict with 1-second TTL for this test
        self.validator._license_cache = BoundedDict(
            max_size=100_000, eviction_policy="lru", ttl_seconds=1
        )
        key = "ABS-ENT-2026-MISS0000"
        self.validator._cache_license(key, {"tier": "starter", "valid": True})
        # Advance time past TTL using mock
        with patch('utils.bounded_collections.time') as mock_time:
            mock_time.time.return_value = time.time() + 3601
            assert not self.validator._is_license_cached(key)

    def test_cache_miss_for_unknown_key(self):
        assert not self.validator._is_license_cached("ABS-UNK-2026-UNKNOWN0")

    def test_cache_stores_license_info(self):
        key = "ABS-PRO-2026-STORE001"
        self.validator._cache_license(
            key, {"tier": "professional", "valid": True})
        assert key in self.validator._license_cache
        entry = self.validator._license_cache[key]
        assert entry["license_info"]["tier"] == "professional"
        assert "timestamp" in entry
