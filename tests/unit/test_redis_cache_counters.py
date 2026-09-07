# -*- coding: utf-8 -*-
"""
Unit tests — core/redis_cache.py::RedisCacheManager.set_counter/decrby/incrby
(K-245, 06.09.2026).

These three methods did not exist before this fix. api/utils/license_v2.py's
check_and_consume_verify_credit/_chip_slot/_search_credit/_cert_credit/
_daily_call all called `redis.decrby(key, 1)` / `redis.incrby(key, 1)` on a
RedisCacheManager instance assuming those methods existed -- every real call
raised AttributeError, silently caught by that module's own fail-open
exception handler. Separately, the generic `.set()` JSON-encodes its value
(`set(key, "3")` stores the 3-character string `"3"`, not the bare integer
`3`), which even a working native Redis DECRBY would reject outright
("ERR value is not an integer or out of range") -- confirmed live via
`redis-cli STRLEN` on a real `dc:*` key (returned 3, not 1).

Forced into fallback mode (no live Redis needed) so these run anywhere.
"""
import pytest

from core.redis_cache import RedisCacheManager


@pytest.fixture
def cache():
    mgr = RedisCacheManager.__new__(RedisCacheManager)
    from utils.bounded_collections import BoundedDict
    mgr._fallback_caches = {
        "free": BoundedDict(max_size=100, eviction_policy="lru"),
        "enterprise": BoundedDict(max_size=100, eviction_policy="lru"),
    }
    mgr._fallback_cache = mgr._fallback_caches["enterprise"]
    mgr._fallback_enabled = True
    mgr.default_ttl = 3600
    mgr.client = None
    return mgr


class TestSetCounter:
    def test_set_counter_stores_raw_int(self, cache):
        assert cache.set_counter("k1", 5) is True
        assert cache._fallback_cache["k1"] == 5

    def test_set_counter_overwrites(self, cache):
        cache.set_counter("k1", 5)
        cache.set_counter("k1", 9)
        assert cache._fallback_cache["k1"] == 9


class TestDecrby:
    def test_decrby_decrements(self, cache):
        cache.set_counter("k1", 5)
        result = cache.decrby("k1", 1)
        assert result == 4
        assert cache._fallback_cache["k1"] == 4

    def test_decrby_can_go_negative(self, cache):
        """The caller (license_v2.py) is responsible for detecting <0 and
        restoring via incrby -- decrby itself must not clamp, or that
        restore-on-overdraw contract breaks."""
        cache.set_counter("k1", 0)
        result = cache.decrby("k1", 1)
        assert result == -1

    def test_decrby_missing_key_starts_from_zero(self, cache):
        result = cache.decrby("never-set", 1)
        assert result == -1


class TestIncrby:
    def test_incrby_increments(self, cache):
        cache.set_counter("k1", 5)
        result = cache.incrby("k1", 1)
        assert result == 6

    def test_incrby_restores_after_overdraw(self, cache):
        """The exact license_v2.py pattern: decrby below zero, then
        incrby back to restore the pre-decrement value."""
        cache.set_counter("k1", 0)
        after_decr = cache.decrby("k1", 1)
        assert after_decr == -1
        after_restore = cache.incrby("k1", 1)
        assert after_restore == 0


class TestCounterRoundTripThroughGet:
    def test_get_reads_back_raw_counter_value(self, cache):
        """.get() JSON-decodes; a bare int stored by set_counter must still
        round-trip correctly (json.loads("3") == 3, not a decode error)."""
        cache.set_counter("k1", 42)
        assert cache.get("k1") == 42
