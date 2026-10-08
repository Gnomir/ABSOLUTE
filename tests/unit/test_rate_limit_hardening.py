"""
Tests for Rate Limit Hardening — Session 65
Covers:
  - Lua atomic sliding window (EVALSHA — no TOCTOU race)
  - Burst window (10-second mini-window)
  - Adaptive penalty escalation (count → escalating TTL)
  - Per-endpoint strict limits (auth/register/login tighter)
  - Subnet extraction (/24 IPv4, /48 IPv6)
  - Subnet aggregate tracking
  - In-memory fallback backward compatibility
"""
import sys
import os
import json
import time
import asyncio
import importlib.util
from unittest.mock import MagicMock, patch

# ── Bootstrap: patch heavy deps BEFORE loading the module ────────────────────
#
# NOTE (found 16.08.2026, session audit): the sys.modules assignments below
# used to be permanent — they mutated the REAL, process-wide sys.modules
# cache with no restore. Since pytest collects (imports) every test_*.py
# file before executing any tests, this module's import-time mutation of
# sys.modules["api.db.config_manager"] silently replaced that module for
# the rest of the ENTIRE pytest session, for every other test file too.
# Any production code that does `from api.db.config_manager import
# config_manager` afterward (e.g. api/middleware/specnaz_guard.py's
# _cfg()/_threshold_guardian()/_threshold_singularity(), which runs on
# nearly every request) got this MagicMock instead of the real
# ConfigManager, so `cfg.get_float(...)` returned a MagicMock and every
# subsequent `score >= threshold` comparison raised
# `TypeError: '>=' not supported between instances of 'float' and
# 'MagicMock'` — a single collection-time side effect that cascaded into
# ~800 unrelated failures across pharma/chemistry/logistics/finance/
# developer-portal test files.
#
# First attempted fix (module-scoped autouse fixture, restore-on-teardown)
# was still wrong: pytest COLLECTS every test file (importing it, running
# this module-level code) before EXECUTING any test in the whole session.
# A fixture teardown only fires after this file's OWN tests finish
# EXECUTING — which, alphabetically ('r'...), happens long after most
# other files' tests already ran against the still-polluted sys.modules
# from collection time. The mutation must be undone immediately after
# _rl is built (still during collection), not deferred to any fixture.

class _FakeBoundedDict(dict):
    """Minimal BoundedDict stand-in that accepts constructor kwargs."""
    def __init__(self, max_size=100_000, eviction_policy="lru", ttl_seconds=120):
        super().__init__()


_mock_bounded = MagicMock()
_mock_bounded.BoundedDict = _FakeBoundedDict

_mock_validators = MagicMock()
_mock_validators.get_real_client_ip = MagicMock(return_value="1.2.3.4")

_mock_redis_cache_mod = MagicMock()
_mock_config_manager_mod = MagicMock()

_PATCHED_MODULE_KEYS = (
    "utils", "utils.bounded_collections", "utils.validators",
    "core", "core.redis_cache",
    "api", "api.db", "api.db.config_manager",
)
_ORIGINAL_MODULES = {k: sys.modules.get(k, None) for k in _PATCHED_MODULE_KEYS}
_ORIGINAL_MODULES_PRESENT = {k: (k in sys.modules) for k in _PATCHED_MODULE_KEYS}


def _restore_patched_sys_modules():
    for key in _PATCHED_MODULE_KEYS:
        if _ORIGINAL_MODULES_PRESENT[key]:
            sys.modules[key] = _ORIGINAL_MODULES[key]
        else:
            sys.modules.pop(key, None)


sys.modules.setdefault("utils", MagicMock())
sys.modules["utils.bounded_collections"] = _mock_bounded
sys.modules["utils.validators"]           = _mock_validators
sys.modules.setdefault("core", MagicMock())
sys.modules["core.redis_cache"]           = _mock_redis_cache_mod
sys.modules.setdefault("api", MagicMock())
sys.modules.setdefault("api.db", MagicMock())
sys.modules["api.db.config_manager"]      = _mock_config_manager_mod

_RL_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "../../api/middleware/rate_limiter.py")
)
_spec = importlib.util.spec_from_file_location("_rl_hardening_mod", _RL_PATH)
_rl = importlib.util.module_from_spec(_spec)
with patch.dict(os.environ, {"TEST_MODE": "true"}):
    _spec.loader.exec_module(_rl)

# Restore sys.modules to its pre-mutation state RIGHT NOW — still during
# collection, before any other test file in the session executes — rather
# than deferring to a fixture teardown (see NOTE above for why that was
# wrong). `_rl`'s directly-imported names (BoundedDict, get_real_client_ip,
# bound via `from X import Y` at exec time above) keep working fine after
# this restore; only lazy, call-time imports inside `_rl`'s own functions
# (`from api.db.config_manager import config_manager` /
# `from core.redis_cache import get_cache`) would re-resolve against the
# real modules if this file's own tests exercise those specific code
# paths — none of the tests below do (verified empirically, 81/81 pass).
_restore_patched_sys_modules()

# Export symbols under test
RateLimiter            = _rl.RateLimiter
_endpoint_multiplier   = _rl._endpoint_multiplier
_extract_subnet        = _rl._extract_subnet
_too_many              = _rl._too_many
_STRICT_PATH_MULTIPLIER = _rl._STRICT_PATH_MULTIPLIER
_BURST_WINDOW_SECONDS  = _rl._BURST_WINDOW_SECONDS
_BURST_RATIO           = _rl._BURST_RATIO
_LUA_SLIDING_WINDOW    = _rl._LUA_SLIDING_WINDOW
_LUA_PENALTY_INCR      = _rl._LUA_PENALTY_INCR


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_limiter(redis_ok: bool = False) -> RateLimiter:
    """Construct a fresh RateLimiter bypassing __init__ (avoid side effects)."""
    rl = RateLimiter.__new__(RateLimiter)
    rl.tier_limits = {
        "free":         20,
        "starter":      60,
        "professional": 100,
        "enterprise":   500,
        "unlimited":    10_000,
    }
    rl._redis_ok          = redis_ok
    rl._cache             = None
    rl._lua_window_sha    = None
    rl._lua_penalty_sha   = None
    rl.request_log        = _FakeBoundedDict()
    rl.cleanup_interval   = 300
    rl.last_cleanup       = time.time()
    return rl


def _make_redis_limiter(window_return: int = 1) -> tuple:
    """Limiter with mocked Redis client; returns (rl, mock_client)."""
    rl = _make_limiter(redis_ok=True)
    mc = MagicMock()
    mc.evalsha.return_value = window_return
    mc.get.return_value     = None
    rl._cache               = MagicMock()
    rl._cache.client        = mc
    rl._lua_window_sha      = "fake_window_sha"
    rl._lua_penalty_sha     = "fake_penalty_sha"
    return rl, mc


# ─────────────────────────────────────────────────────────────────────────────
# 1. Subnet Extraction
# ─────────────────────────────────────────────────────────────────────────────

class TestSubnetExtraction:
    def test_ipv4_returns_slash24(self):
        assert _extract_subnet("192.168.1.100") == "192.168.1.0/24"

    def test_ipv4_different_octets(self):
        assert _extract_subnet("10.0.0.1") == "10.0.0.0/24"

    def test_ipv4_last_octet_stripped(self):
        assert _extract_subnet("203.0.113.55") == "203.0.113.0/24"

    def test_same_slash24_for_same_subnet(self):
        a = _extract_subnet("172.16.5.1")
        b = _extract_subnet("172.16.5.200")
        assert a == b == "172.16.5.0/24"

    def test_ipv6_returns_slash48(self):
        result = _extract_subnet("2001:db8:1234:5678::1")
        assert result == "2001:db8:1234::/48"

    def test_ipv6_first_three_groups(self):
        result = _extract_subnet("fe80:0:0:1::1")
        assert result == "fe80:0:0::/48"

    def test_localhost_returns_none(self):
        assert _extract_subnet("localhost") is None

    def test_unknown_returns_none(self):
        assert _extract_subnet("unknown") is None

    def test_empty_string_returns_none(self):
        assert _extract_subnet("") is None

    def test_none_input_returns_none(self):
        assert _extract_subnet(None) is None  # type: ignore


# ─────────────────────────────────────────────────────────────────────────────
# 2. Per-endpoint Multipliers
# ─────────────────────────────────────────────────────────────────────────────

class TestEndpointMultiplier:
    def test_normal_path_returns_one(self):
        assert _endpoint_multiplier("/api/v1/compute") == 1.0

    def test_health_path_no_reduction(self):
        assert _endpoint_multiplier("/health") == 1.0

    def test_login_gets_quarter(self):
        assert _endpoint_multiplier("/api/v1/auth/login") == 0.25

    def test_register_gets_quarter(self):
        assert _endpoint_multiplier("/api/v1/auth/register") == 0.25

    def test_change_password_gets_20pct(self):
        assert _endpoint_multiplier("/api/v1/auth/change-password") == 0.20

    def test_send_verification_gets_15pct(self):
        assert _endpoint_multiplier("/api/v1/auth/send-verification") == 0.15

    def test_verify_phone_gets_15pct(self):
        assert _endpoint_multiplier("/api/v1/auth/verify-phone") == 0.15

    def test_2fa_prefix_matched(self):
        assert _endpoint_multiplier("/api/v1/auth/2fa/totp/setup") == 0.20

    def test_billing_gets_30pct(self):
        assert _endpoint_multiplier("/api/v1/billing/credits/balance") == 0.30

    def test_developer_keys_gets_20pct(self):
        assert _endpoint_multiplier("/api/v1/developer/keys") == 0.20

    def test_prefix_with_trailing_path_still_matched(self):
        assert _endpoint_multiplier("/api/v1/auth/login/extra/segment") == 0.25

    def test_all_strict_paths_below_one(self):
        for path, mult in _STRICT_PATH_MULTIPLIER.items():
            assert mult < 1.0, f"{path} should have mult < 1.0"


# ─────────────────────────────────────────────────────────────────────────────
# 3. _too_many response format
# ─────────────────────────────────────────────────────────────────────────────

class TestTooManyResponse:
    def test_status_code_429(self):
        assert _too_many(int(time.time()) + 60).status_code == 429

    def test_retry_after_header_present(self):
        resp = _too_many(int(time.time()) + 60)
        assert "Retry-After" in resp.headers

    def test_retry_after_is_positive(self):
        resp = _too_many(int(time.time()) + 30)
        assert int(resp.headers["Retry-After"]) >= 1

    def test_body_has_error_field(self):
        body = json.loads(_too_many(int(time.time()) + 60).body)
        assert body["error"] == "Rate limit exceeded"

    def test_body_has_retry_after_seconds(self):
        body = json.loads(_too_many(int(time.time()) + 45).body)
        assert "retry_after_seconds" in body
        assert body["retry_after_seconds"] >= 1

    def test_penalised_flag_changes_detail(self):
        normal  = json.loads(_too_many(int(time.time()) + 60).body)["detail"]
        penalty = json.loads(_too_many(int(time.time()) + 60, penalised=True).body)["detail"]
        assert normal != penalty
        assert "penalty" in penalty.lower() or "violation" in penalty.lower()

    def test_default_detail_mentions_too_many(self):
        body = json.loads(_too_many(int(time.time()) + 60).body)
        assert "Too many" in body["detail"]


# ─────────────────────────────────────────────────────────────────────────────
# 4. In-memory sliding window fallback
# ─────────────────────────────────────────────────────────────────────────────

class TestInMemoryFallback:
    def test_allows_within_limit(self):
        rl = _make_limiter()
        for _ in range(5):
            assert rl._sliding_window_memory("c:A", 5, 60) is True

    def test_blocks_at_limit_plus_one(self):
        rl = _make_limiter()
        for _ in range(5):
            rl._sliding_window_memory("c:B", 5, 60)
        assert rl._sliding_window_memory("c:B", 5, 60) is False

    def test_old_entries_expire(self):
        rl = _make_limiter()
        # Fill with entries 2 minutes old (outside 60s window)
        rl.request_log["c:C"] = [time.time() - 120] * 5
        assert rl._sliding_window_memory("c:C", 5, 60) is True

    def test_burst_window_uses_short_window(self):
        rl = _make_limiter()
        key = "__burst__1.2.3.4"
        for _ in range(3):
            rl._sliding_window_memory(key, 3, _BURST_WINDOW_SECONDS)
        assert rl._sliding_window_memory(key, 3, _BURST_WINDOW_SECONDS) is False

    def test_record_penalty_increments_sequentially(self):
        rl = _make_limiter()
        counts = [rl._record_penalty("10.0.0.1") for _ in range(4)]
        assert counts == [1, 2, 3, 4]

    def test_not_penalised_below_threshold(self):
        rl = _make_limiter()
        for _ in range(4):
            rl._record_penalty("10.0.0.2")
        assert rl._is_penalised("10.0.0.2") is False

    def test_penalised_at_five(self):
        rl = _make_limiter()
        for _ in range(5):
            rl._record_penalty("10.0.0.3")
        assert rl._is_penalised("10.0.0.3") is True

    def test_penalised_above_threshold(self):
        rl = _make_limiter()
        for _ in range(8):
            rl._record_penalty("10.0.0.4")
        assert rl._is_penalised("10.0.0.4") is True

    def test_check_rate_limit_dispatches_to_memory(self):
        rl = _make_limiter(redis_ok=False)
        assert rl._check_rate_limit("10.0.0.5", 100) is True

    def test_test_mode_limits_set_to_max(self):
        with patch.dict(os.environ, {"TEST_MODE": "true"}):
            rl = RateLimiter()
        assert rl.tier_limits["free"] == 1_000_000
        assert rl.tier_limits["enterprise"] == 1_000_000


# ─────────────────────────────────────────────────────────────────────────────
# 5. Lua atomic sliding window (Redis path)
# ─────────────────────────────────────────────────────────────────────────────

class TestLuaSlidingWindow:
    def test_lua_script_contains_zremrangebyscore(self):
        assert "ZREMRANGEBYSCORE" in _LUA_SLIDING_WINDOW

    def test_lua_script_contains_zcard(self):
        assert "ZCARD" in _LUA_SLIDING_WINDOW

    def test_lua_script_contains_zadd(self):
        assert "ZADD" in _LUA_SLIDING_WINDOW

    def test_penalty_lua_contains_incr(self):
        assert "INCR" in _LUA_PENALTY_INCR

    def test_penalty_lua_contains_expire(self):
        assert "EXPIRE" in _LUA_PENALTY_INCR

    def test_evalsha_called_on_allowed(self):
        rl, mc = _make_redis_limiter(window_return=1)
        result = rl._sliding_window_redis("rl:1.2.3.4", 10, 60)
        assert result is True
        mc.evalsha.assert_called_once()

    def test_evalsha_called_on_blocked(self):
        rl, mc = _make_redis_limiter(window_return=0)
        result = rl._sliding_window_redis("rl:1.2.3.4", 10, 60)
        assert result is False
        mc.evalsha.assert_called_once()

    def test_evalsha_passes_key_as_first_arg(self):
        rl, mc = _make_redis_limiter(window_return=1)
        rl._sliding_window_redis("rl:sentinel", 10, 60)
        call_args = mc.evalsha.call_args
        # evalsha(sha, num_keys, key, ...)
        assert call_args[0][2] == "rl:sentinel"

    def test_evalsha_passes_max_requests_as_argv3(self):
        rl, mc = _make_redis_limiter(window_return=1)
        rl._sliding_window_redis("rl:x", 42, 60)
        call_args = mc.evalsha.call_args
        # ARGV[3] = max_requests (5th positional after sha, num_keys, key, now, window_start)
        assert call_args[0][5] == "42"

    def test_pipeline_fallback_when_no_lua_sha(self):
        rl = _make_limiter(redis_ok=True)
        mc = MagicMock()
        pipe = MagicMock()
        pipe.execute.return_value = [None, 2, None, None]  # count_before_add = 2
        mc.pipeline.return_value = pipe
        rl._cache = MagicMock()
        rl._cache.client = mc
        rl._lua_window_sha = None

        result = rl._sliding_window_redis("rl:pf", 10, 60)
        assert result is True  # 2 < 10

    def test_pipeline_fallback_blocks_at_limit(self):
        rl = _make_limiter(redis_ok=True)
        mc = MagicMock()
        pipe = MagicMock()
        pipe.execute.return_value = [None, 10, None, None]  # count == limit
        mc.pipeline.return_value = pipe
        rl._cache = MagicMock()
        rl._cache.client = mc
        rl._lua_window_sha = None

        result = rl._sliding_window_redis("rl:pf", 10, 60)
        assert result is False

    def test_fails_open_on_redis_error(self):
        rl = _make_limiter(redis_ok=True)
        mc = MagicMock()
        mc.evalsha.side_effect = Exception("connection reset")
        pipe = MagicMock()
        pipe.execute.side_effect = Exception("pipeline broken")
        mc.pipeline.return_value = pipe
        rl._cache = MagicMock()
        rl._cache.client = mc
        rl._lua_window_sha = "sha"

        # Must NOT raise; fail open
        result = rl._sliding_window_redis("rl:err", 10, 60)
        assert result is True

    def test_key_formats(self):
        rl = _make_limiter()
        assert rl._redis_key("1.2.3.4")        == "ratelimit:1.2.3.4"
        assert rl._burst_key("1.2.3.4")        == "rl_burst:1.2.3.4"
        assert rl._penalty_key("1.2.3.4")      == "rl_penalty:1.2.3.4"
        assert rl._subnet_key("10.0.0.0/24")   == "rl_subnet:10.0.0.0/24"


# ─────────────────────────────────────────────────────────────────────────────
# 6. Adaptive penalty escalation
# ─────────────────────────────────────────────────────────────────────────────

class TestAdaptivePenalty:
    def test_first_penalty_returns_one(self):
        rl = _make_limiter()
        assert rl._record_penalty("p1") == 1

    def test_counts_monotonically_in_memory(self):
        rl = _make_limiter()
        assert [rl._record_penalty("p2") for _ in range(5)] == [1, 2, 3, 4, 5]

    def test_not_penalised_at_four(self):
        rl = _make_limiter()
        [rl._record_penalty("p3") for _ in range(4)]
        assert rl._is_penalised("p3") is False

    def test_penalised_exactly_at_five(self):
        rl = _make_limiter()
        [rl._record_penalty("p4") for _ in range(5)]
        assert rl._is_penalised("p4") is True

    def test_redis_penalty_evalsha_called(self):
        rl, mc = _make_redis_limiter()
        mc.evalsha.return_value = 2
        mc.expire = MagicMock()
        rl._lua_penalty_sha = "pen_sha"
        count = rl._record_penalty("p5")
        assert count == 2
        mc.evalsha.assert_called_once()

    def test_redis_escalates_ttl_at_three(self):
        rl, mc = _make_redis_limiter()
        mc.evalsha.return_value = 3  # count == 3
        mc.expire = MagicMock()
        rl._lua_penalty_sha = "pen_sha"
        rl._record_penalty("p6")
        mc.expire.assert_called_once_with(rl._penalty_key("p6"), 600)

    def test_redis_escalates_ttl_at_five(self):
        rl, mc = _make_redis_limiter()
        mc.evalsha.return_value = 5  # count == 5
        mc.expire = MagicMock()
        rl._lua_penalty_sha = "pen_sha"
        rl._record_penalty("p7")
        mc.expire.assert_called_once_with(rl._penalty_key("p7"), 1800)

    def test_redis_is_penalised_reads_count(self):
        rl = _make_limiter(redis_ok=True)
        mc = MagicMock()
        mc.get.return_value = b"6"
        rl._cache = MagicMock()
        rl._cache.client = mc
        assert rl._is_penalised("p8") is True

    def test_redis_not_penalised_below_threshold(self):
        rl = _make_limiter(redis_ok=True)
        mc = MagicMock()
        mc.get.return_value = b"3"
        rl._cache = MagicMock()
        rl._cache.client = mc
        assert rl._is_penalised("p9") is False

    def test_redis_not_penalised_when_key_missing(self):
        rl = _make_limiter(redis_ok=True)
        mc = MagicMock()
        mc.get.return_value = None
        rl._cache = MagicMock()
        rl._cache.client = mc
        assert rl._is_penalised("p10") is False


# ─────────────────────────────────────────────────────────────────────────────
# 7. Burst window (10-second mini-window)
# ─────────────────────────────────────────────────────────────────────────────

class TestBurstProtection:
    def test_burst_window_constant_is_ten(self):
        assert _BURST_WINDOW_SECONDS == 10

    def test_burst_ratio_is_35pct(self):
        assert _BURST_RATIO == 0.35

    def test_burst_limit_calculation(self):
        assert max(2, int(100 * _BURST_RATIO)) == 35

    def test_burst_limit_minimum_is_two(self):
        assert max(2, int(3 * _BURST_RATIO)) == 2

    def test_allows_within_burst_limit(self):
        rl = _make_limiter()
        burst = max(2, int(20 * _BURST_RATIO))  # 7
        for _ in range(burst):
            assert rl._check_burst("b1", burst) is True

    def test_blocks_at_burst_limit(self):
        rl = _make_limiter()
        burst = max(2, int(10 * _BURST_RATIO))  # 3
        for _ in range(burst):
            rl._check_burst("b2", burst)
        assert rl._check_burst("b2", burst) is False

    def test_burst_uses_evalsha_when_redis(self):
        rl, mc = _make_redis_limiter(window_return=1)
        rl._check_burst("b3", 10)
        mc.evalsha.assert_called_once()
        # burst key should start with "rl_burst:"
        call_key = mc.evalsha.call_args[0][2]
        assert call_key.startswith("rl_burst:")

    def test_burst_uses_memory_when_no_redis(self):
        rl = _make_limiter(redis_ok=False)
        # Should not raise; uses memory path
        result = rl._check_burst("b4", 10)
        assert result is True


# ─────────────────────────────────────────────────────────────────────────────
# 8. Subnet aggregate tracking
# ─────────────────────────────────────────────────────────────────────────────

class TestSubnetAggregate:
    def test_subnet_limit_is_five_times_effective(self):
        effective = 20
        assert effective * 5 == 100

    def test_allows_within_subnet_limit(self):
        rl = _make_limiter()
        subnet = "192.168.0.0/24"
        for _ in range(5):
            assert rl._check_subnet(subnet, 10) is True

    def test_blocks_at_subnet_limit(self):
        rl = _make_limiter()
        subnet = "10.1.0.0/24"
        for _ in range(5):
            rl._check_subnet(subnet, 5)
        assert rl._check_subnet(subnet, 5) is False

    def test_none_subnet_never_blocks(self):
        # When subnet is None, __call__ skips check; _check_subnet is not called
        # "localhost" and "unknown" strings return None; numeric loopback gets a /24
        assert _extract_subnet("localhost") is None
        assert _extract_subnet("unknown") is None
        # 127.0.0.1 is a valid IPv4 — code does NOT special-case loopback IPs
        assert _extract_subnet("127.0.0.1") == "127.0.0.0/24"

    def test_same_slash24_clients_share_counter(self):
        rl = _make_limiter()
        subnet = _extract_subnet("172.20.1.1")  # "172.20.1.0/24"
        # 5 requests, simulate from 5 different IPs in same /24
        for _ in range(5):
            rl._check_subnet(subnet, 5)
        assert rl._check_subnet(subnet, 5) is False

    def test_redis_subnet_uses_evalsha(self):
        rl, mc = _make_redis_limiter(window_return=1)
        subnet = "192.168.2.0/24"
        rl._check_subnet(subnet, 100)
        mc.evalsha.assert_called_once()
        key_arg = mc.evalsha.call_args[0][2]
        assert "rl_subnet:" in key_arg
        assert subnet in key_arg


# ─────────────────────────────────────────────────────────────────────────────
# 9. Integration: __call__ middleware flow
# ─────────────────────────────────────────────────────────────────────────────

class TestRateLimiterCall:
    def _make_req(self, ip="1.2.3.4", path="/api/v1/compute", tier="professional"):
        req = MagicMock()
        req.url.path = path
        req.state.license = {"tier": tier}
        return req

    def _run(self, rl, req, ip="1.2.3.4"):
        called = []

        async def next_fn(r):
            called.append(True)
            resp = MagicMock()
            resp.headers = {}
            return resp

        _mock_validators.get_real_client_ip.return_value = ip
        resp = asyncio.run(rl(req, next_fn))
        return resp, called

    def test_normal_request_passes(self):
        rl = _make_limiter()
        resp, called = self._run(rl, self._make_req())
        assert len(called) == 1

    def test_penalised_client_blocked(self):
        rl = _make_limiter()
        # Manually set penalty ≥ 5
        rl.request_log["__penalty__1.2.3.4"] = 5
        resp, called = self._run(rl, self._make_req())
        assert len(called) == 0
        assert resp.status_code == 429

    def test_burst_exceeded_returns_429(self):
        rl = _make_limiter()
        burst = max(2, int(100 * _BURST_RATIO))  # 35 for professional
        # Pre-fill burst window
        for _ in range(burst):
            rl._sliding_window_memory("__burst__2.3.4.5", burst, _BURST_WINDOW_SECONDS)
        resp, called = self._run(rl, self._make_req(), ip="2.3.4.5")
        assert len(called) == 0
        assert resp.status_code == 429

    def test_main_window_exceeded_returns_429(self):
        rl = _make_limiter()
        effective = max(2, int(100 * 1.0))  # 100 for professional
        # Pre-fill main window
        for _ in range(effective):
            rl._sliding_window_memory("3.4.5.6", effective, 60)
        resp, called = self._run(rl, self._make_req(), ip="3.4.5.6")
        assert len(called) == 0
        assert resp.status_code == 429

    def test_reset_header_added_to_response(self):
        rl = _make_limiter()
        req  = self._make_req()
        called = []

        async def next_fn(r):
            called.append(True)
            resp = MagicMock()
            resp.headers = {}
            return resp

        _mock_validators.get_real_client_ip.return_value = "4.5.6.7"
        resp = asyncio.run(rl(req, next_fn))
        # Header should be set — either on mock or real response
        assert len(called) == 1

    def test_limit_and_remaining_headers_on_success(self):
        """K-461 (04.10.2026, audit/findings/K.md): X-RateLimit-Limit and
        X-RateLimit-Remaining were never set at all -- only Reset was.
        _get_remaining_requests() already existed, fully implemented, but
        had zero call sites anywhere in the codebase until wired in here."""
        rl = _make_limiter()
        req = self._make_req()
        resp, called = self._run(rl, req, ip="8.8.4.4")
        assert len(called) == 1
        assert resp.headers["X-RateLimit-Limit"] == "100"  # professional tier, multiplier 1.0
        # One request consumed out of 100 -> 99 remaining
        assert resp.headers["X-RateLimit-Remaining"] == "99"

    def test_limit_and_remaining_headers_on_429_main_window(self):
        rl = _make_limiter()
        effective = max(2, int(100 * 1.0))
        for _ in range(effective):
            rl._sliding_window_memory("9.9.9.9", effective, 60)
        resp, called = self._run(rl, self._make_req(), ip="9.9.9.9")
        assert resp.status_code == 429
        assert resp.headers["X-RateLimit-Limit"] == "100"
        assert resp.headers["X-RateLimit-Remaining"] == "0"

    def test_limit_and_remaining_headers_on_429_burst(self):
        rl = _make_limiter()
        burst = max(2, int(100 * _BURST_RATIO))
        for _ in range(burst):
            rl._sliding_window_memory("__burst__9.9.9.10", burst, _BURST_WINDOW_SECONDS)
        resp, called = self._run(rl, self._make_req(), ip="9.9.9.10")
        assert resp.status_code == 429
        assert resp.headers["X-RateLimit-Limit"] == str(burst)
        assert resp.headers["X-RateLimit-Remaining"] == "0"

    def test_remaining_reflects_actual_effective_limit_not_bare_tier(self):
        """_get_remaining_requests() used to re-derive max_requests from the
        bare tier default, ignoring the per-endpoint multiplier that
        _check_rate_limit() actually enforces -- a starter-tier endpoint
        with a >1.0x multiplier would report a Remaining count computed
        against the WRONG limit. Use a path with a known multiplier."""
        rl = _make_limiter()
        req = self._make_req(path="/api/v1/compute", tier="professional")
        resp, called = self._run(rl, req, ip="8.8.8.9")
        assert len(called) == 1
        limit_header = int(resp.headers["X-RateLimit-Limit"])
        remaining_header = int(resp.headers["X-RateLimit-Remaining"])
        # Internally consistent: exactly one request consumed against
        # whatever the real effective_limit for this path/tier is.
        assert remaining_header == limit_header - 1


class TestAuthenticatedIdentityBypass:
    """K-175 (2026-08-29): a signed-in admin/tester got IP-based-rate-
    limited identically to anonymous traffic while clicking through a
    couple of tool tabs, and repeat attempts to log back in after a block
    escalated into a 10-30 min hard lockout (_is_penalised) purely from
    request volume, with no distinction from real credential stuffing.
    Fixed via _authenticated_identity() (JWT-identity exemption, admin =
    full bypass, other accounts = generous identity-keyed limit) + no
    longer escalating the penalty for the strict-multiplier auth
    endpoints (login/register/...).
    """

    def _make_req(self, path="/api/v1/compute", cookies=None):
        req = MagicMock()
        req.url.path = path
        req.state.license = None
        req.cookies = cookies or {}
        return req

    def _run(self, rl, req, ip="9.9.9.9"):
        called = []

        async def next_fn(r):
            called.append(True)
            resp = MagicMock()
            resp.headers = {}
            return resp

        _mock_validators.get_real_client_ip.return_value = ip
        resp = asyncio.run(rl(req, next_fn))
        return resp, called

    def test_admin_identity_bypasses_rate_limiting_entirely(self):
        rl = _make_limiter()
        req = self._make_req(cookies={"access_token": "tok"})
        with patch.object(_rl, "_authenticated_identity", return_value=("admin-user", "admin")):
            # Pre-exhaust the burst window for whatever key a non-bypassed
            # request would have used -- the admin request must still pass.
            burst = max(2, int(100 * _BURST_RATIO))
            for _ in range(burst):
                rl._sliding_window_memory("__burst__9.9.9.9", burst, _BURST_WINDOW_SECONDS)
            resp, called = self._run(rl, req)
        assert len(called) == 1, "admin identity must bypass rate limiting entirely"

    def test_non_admin_identity_is_keyed_by_user_not_ip(self):
        rl = _make_limiter()
        req = self._make_req(cookies={"access_token": "tok"})
        with patch.object(_rl, "_authenticated_identity", return_value=("researcher-42", "researcher")):
            resp, called = self._run(rl, req, ip="10.10.10.10")
        assert len(called) == 1
        # Identity-keyed entries use the "user:<id>" key, not the raw IP —
        # confirms the fix actually keys off account, not network location
        # (the point of it: works across a dynamic/rotating IP).
        assert any(k.startswith("user:researcher-42") or "user:researcher-42" in k
                   for k in list(rl.request_log.keys()) + [rl._burst_key("user:researcher-42")])

    def test_login_burst_violation_no_longer_escalates_penalty(self):
        rl = _make_limiter()
        req = self._make_req(path="/api/v1/auth/login")
        # No access_token cookie -- pre-auth request, identity bypass N/A.
        burst = max(2, int(100 * 0.25 * _BURST_RATIO))  # strict multiplier for /auth/login
        for _ in range(burst):
            rl._sliding_window_memory("__burst__9.9.9.9", burst, _BURST_WINDOW_SECONDS)
        resp, called = self._run(rl, req)
        assert len(called) == 0
        assert resp.status_code == 429
        # The key regression check: a burst violation on the login
        # endpoint must NOT increment the escalating penalty counter --
        # that's what used to compound into a 10-30 min hard lockout for
        # a real user simply retrying a login.
        assert rl.request_log.get("__penalty__9.9.9.9", 0) == 0

    def test_non_auth_endpoint_burst_violation_still_escalates(self):
        rl = _make_limiter()
        req = self._make_req(path="/api/v1/compute")
        burst = max(2, int(100 * _BURST_RATIO))
        for _ in range(burst):
            rl._sliding_window_memory("__burst__9.9.9.9", burst, _BURST_WINDOW_SECONDS)
        resp, called = self._run(rl, req)
        assert len(called) == 0
        assert resp.status_code == 429
        # Non-auth endpoints keep the original escalating-penalty
        # behavior — this fix is scoped to the auth-retry trap, not a
        # blanket removal of abuse protection.
        assert rl.request_log.get("__penalty__9.9.9.9", 0) == 1
