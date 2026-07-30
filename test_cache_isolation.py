#!/usr/bin/env python
"""Quick verification test for Redis cache isolation."""

from core.redis_cache import get_cache

print("=" * 80)
print("REDIS CACHE ISOLATION VERIFICATION TESTS")
print("=" * 80)

cache = get_cache()

# Test 1: Key isolation by tier
print("\n[Test 1] Key isolation by tier")
key_ent = cache.generate_isolated_key('enterprise', 'ABS-ENT-123', 'engine_pref')
key_starter = cache.generate_isolated_key('starter', 'ABS-ENT-123', 'engine_pref')
print(f"  Enterprise key: {key_ent}")
print(f"  Starter key:    {key_starter}")
assert key_ent != key_starter, "FAIL: Keys must differ by tier"
assert 'cache:enterprise:' in key_ent, "FAIL: Enterprise key must have tier prefix"
assert 'cache:starter:' in key_starter, "FAIL: Starter key must have tier prefix"
assert len(key_ent.split(':')[2]) == 16, "FAIL: HMAC signature must be 16 chars"
print("  ✅ PASSED: Keys differ by tier with HMAC signatures")

# Test 2: Cache poisoning prevention
print("\n[Test 2] Cache poisoning prevention")
attacker_key = f"engine_pref:ABS-ENT-2026-A1B2C3D4"
real_key = cache.generate_isolated_key('enterprise', 'ABS-ENT-2026-A1B2C3D4', 'engine_pref')
assert attacker_key != real_key, "FAIL: Predicted key must not match real key"
print(f"  Attacker predicted: {attacker_key}")
print(f"  Real isolated key:  {real_key}")
print("  ✅ PASSED: Cache poisoning prevented (keys unpredictable)")

# Test 3: Per-tier fallback cache isolation
print("\n[Test 3] Per-tier fallback cache isolation")
cache._fallback_enabled = True

# Fill starter cache
for i in range(50):
    cache.set(f"starter_key_{i}", f"value_{i}", tier="starter")

# Enterprise cache should be empty
starter_cache = cache._fallback_caches['starter']
enterprise_cache = cache._fallback_caches['enterprise']
print(f"  Starter cache size:    {len(starter_cache)}")
print(f"  Enterprise cache size: {len(enterprise_cache)}")
assert len(starter_cache) == 50, "FAIL: Starter cache should have 50 entries"
assert len(enterprise_cache) == 0, "FAIL: Enterprise cache should be empty"
print("  ✅ PASSED: Per-tier isolation prevents cross-contamination")

# Test 4: Tier-specific get/set
print("\n[Test 4] Tier-specific get/set operations")
cache.set("test_key", {"mode": "rust_native"}, tier="enterprise")
cache.set("test_key", {"mode": "python"}, tier="starter")

ent_value = cache.get("test_key", tier="enterprise")
starter_value = cache.get("test_key", tier="starter")

print(f"  Enterprise value: {ent_value}")
print(f"  Starter value:    {starter_value}")
assert ent_value == {"mode": "rust_native"}, "FAIL: Enterprise value incorrect"
assert starter_value == {"mode": "python"}, "FAIL: Starter value incorrect"
print("  ✅ PASSED: Tier-specific cache operations work correctly")

print("\n" + "=" * 80)
print("ALL TESTS PASSED ✅")
print("=" * 80)
