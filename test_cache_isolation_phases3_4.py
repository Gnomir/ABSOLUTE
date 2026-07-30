#!/usr/bin/env python
"""Comprehensive test for Redis cache isolation Phases 3-4."""

from api.middleware.cache_rate_limiter import get_cache_rate_limiter
from core.redis_cache import get_cache

print("=" * 80)
print("PHASE 3-4: RATE LIMITING & MONITORING TESTS")
print("=" * 80)

# Test Phase 3: Rate Limiting
print("\n[Phase 3 Test 1] Rate limiter tier-specific limits")
rate_limiter = get_cache_rate_limiter()
rate_limiter.reset()  # Clean state

# Free tier: should allow 100 requests
free_allowed = 0
for i in range(150):
    if rate_limiter.check_access(f"FREE-{i % 10}", "free"):
        free_allowed += 1

print(f"  Free tier: {free_allowed}/150 allowed (limit: 100/hour)")
assert free_allowed == 100, f"FAIL: Free tier should allow exactly 100, got {free_allowed}"
print("  ✅ PASSED: Free tier rate limited correctly")

# Test unlimited tier: no limit
unlimited_allowed = 0
for i in range(200):
    if rate_limiter.check_access(f"ULT-{i % 10}", "unlimited"):
        unlimited_allowed += 1

print(f"  Unlimited tier: {unlimited_allowed}/200 allowed (no limit)")
assert unlimited_allowed == 200, f"FAIL: Unlimited tier should allow all, got {unlimited_allowed}"
print("  ✅ PASSED: Unlimited tier has no rate limit")

# Test Phase 3: Rate limiter metrics
print("\n[Phase 3 Test 2] Rate limiter metrics")
metrics = rate_limiter.get_metrics()
print(f"  Total requests: {metrics['total_requests']}")
print(f"  Rate limited: {metrics['rate_limited_requests']}")
print(f"  Rate limit %: {metrics['rate_limit_percentage']:.2f}%")
assert metrics['total_requests'] == 350, "FAIL: Total requests incorrect"
assert metrics['rate_limited_requests'] == 50, "FAIL: Rate limited count incorrect"
print("  ✅ PASSED: Rate limiter metrics accurate")

# Test Phase 4: Monitoring metrics
print("\n[Phase 4 Test 1] Cache isolation metrics")
cache = get_cache()
cache._fallback_enabled = True

# Populate different tier caches
cache.set("key1", "value1", tier="starter")
cache.set("key2", "value2", tier="enterprise")
cache.set("key3", "value3", tier="unlimited")

metrics = cache.get_isolation_metrics()
print(f"  Fallback cache sizes:")
for tier, size in metrics['fallback_cache_sizes'].items():
    print(f"    {tier}: {size}")

assert metrics['fallback_cache_sizes']['starter'] == 1, "FAIL: Starter cache size incorrect"
assert metrics['fallback_cache_sizes']['enterprise'] == 1, "FAIL: Enterprise cache size incorrect"
assert metrics['fallback_cache_sizes']['unlimited'] == 1, "FAIL: Unlimited cache size incorrect"
assert metrics['total_fallback_entries'] == 3, "FAIL: Total fallback entries incorrect"
print("  ✅ PASSED: Cache isolation metrics accurate")

# Test Phase 4: Per-tier isolation in metrics
print("\n[Phase 4 Test 2] Per-tier isolation verification")
# Fill starter cache to higher count
for i in range(20):
    cache.set(f"starter_key_{i}", f"value_{i}", tier="starter")

metrics = cache.get_isolation_metrics()
starter_size = metrics['fallback_cache_sizes']['starter']
enterprise_size = metrics['fallback_cache_sizes']['enterprise']

print(f"  Starter cache: {starter_size} entries")
print(f"  Enterprise cache: {enterprise_size} entries")
assert starter_size == 21, f"FAIL: Starter should have 21 entries, got {starter_size}"
assert enterprise_size == 1, f"FAIL: Enterprise should have 1 entry, got {enterprise_size}"
print("  ✅ PASSED: Per-tier isolation maintained in metrics")

print("\n" + "=" * 80)
print("ALL PHASE 3-4 TESTS PASSED ✅")
print("=" * 80)

print("\nSummary:")
print("  ✅ Phase 3: Rate limiting working correctly")
print("  ✅ Phase 4: Monitoring metrics accurate")
print("  ✅ Per-tier isolation maintained throughout")
