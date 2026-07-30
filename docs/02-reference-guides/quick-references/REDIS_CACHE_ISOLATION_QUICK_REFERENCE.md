# Redis Cache Isolation - Quick Reference

## 🔑 HMAC Key Generation

```python
from core.redis_cache import get_cache

cache = get_cache()
isolated_key = cache.generate_isolated_key(
    tier="enterprise",
    license_key="ABS-ENT-2026-A1B2C3D4",
    purpose="engine_pref"
)
# Result: cache:enterprise:5f3a9b2c1d4e8f7a:engine_pref:ABS-ENT-2026-A1B2C3D4
```

## 📦 Cache Operations

```python
# Set with tier isolation
cache.set("my_key", {"data": "value"}, tier="enterprise")

# Get with tier isolation
value = cache.get("my_key", tier="enterprise")

# Tier-specific cache invalidation
def _evict_redis(license_key: str, tier: str = "enterprise"):
    isolated_key = cache.generate_isolated_key(tier, license_key, "engine_pref")
    cache.client.delete(isolated_key)
```

## 🚦 Rate Limiting

```python
from api.middleware.cache_rate_limiter import get_cache_rate_limiter

rate_limiter = get_cache_rate_limiter()

# Check before cache access
if not rate_limiter.check_access(license_key, tier):
    logger.warning("Rate limited, fallback to PostgreSQL")
    # Skip cache, use database directly
```

## 📊 Monitoring Metrics

```python
# Cache metrics
metrics = cache.get_isolation_metrics()
# {
#     "access_count_by_tier": {...},
#     "isolation_violations": 0,
#     "fallback_cache_sizes": {"enterprise": 5000, ...},
#     "total_fallback_entries": 15000
# }

# Rate limiter metrics
rl_metrics = rate_limiter.get_metrics()
# {
#     "total_requests": 10000,
#     "rate_limited_requests": 50,
#     "rate_limit_percentage": 0.5,
#     "active_licenses": 500
# }
```

## ⚙️ Configuration

### Environment Variables

```bash
# REQUIRED in production
CACHE_ISOLATION_SECRET=<32-byte-hex-key>

# Generate key:
python -c "import secrets; print(secrets.token_hex(32))"
```

### Tier Limits

| Tier | Cache Size | Rate Limit (ops/hr) |
|------|-----------|---------------------|
| Free | 1,000 | 100 |
| Starter | 2,000 | 1,000 |
| Professional | 5,000 | 10,000 |
| Enterprise | 10,000 | 100,000 |
| Unlimited | 20,000 | Unlimited |

## 🔍 Testing

```bash
# Run isolation tests
python test_cache_isolation.py
python test_cache_isolation_phases3_4.py

# Verify in code
from core.redis_cache import get_cache
cache = get_cache()
assert hasattr(cache, 'generate_isolated_key'), "HMAC key generation missing"
assert hasattr(cache, '_fallback_caches'), "Per-tier caches missing"
```

## 🛡️ Security Checklist

- [ ] `CACHE_ISOLATION_SECRET` set in production
- [ ] All cache operations use `tier` parameter
- [ ] Rate limiter integrated in middleware
- [ ] No hardcoded cache keys in codebase
- [ ] Metrics dashboard configured

## ⚠️ Common Mistakes

### ❌ WRONG: Predictable keys
```python
key = f"engine_pref:{license_key}"  # VULNERABLE to cache poisoning
```

### ✅ CORRECT: HMAC-isolated keys
```python
key = cache.generate_isolated_key(tier, license_key, "engine_pref")
```

### ❌ WRONG: Shared cache
```python
cache.set(key, value)  # NO tier isolation
```

### ✅ CORRECT: Per-tier cache
```python
cache.set(key, value, tier="enterprise")  # ISOLATED
```

## 📚 Documentation

- Full report: `REDIS_CACHE_ISOLATION_COMPLETE_REPORT_2026-05-19.md`
- Security analysis: `REDIS_CACHE_ISOLATION_SECURITY_REPORT_2026-05-19.md`
- Implementation: Phases 1-4 complete

## 🆘 Troubleshooting

### Error: CACHE_ISOLATION_SECRET required in production
```bash
# Solution: Set environment variable
export CACHE_ISOLATION_SECRET=$(python -c "import secrets; print(secrets.token_hex(32))")
```

### Cache not isolated between tiers
```python
# Check: Are you passing tier parameter?
cache.get(key, tier="enterprise")  # ✅ Required
cache.get(key)                     # ❌ Missing tier
```

### Rate limiting too aggressive
```python
# Adjust limits in: api/middleware/cache_rate_limiter.py
self._limits = {
    "free": 200,        # Increase from 100
    "starter": 2000,    # Increase from 1,000
    # ...
}
```
