# Circuit Breaker Configuration - Quick Reference

## 📊 Current Configuration (FIXED)

```python
_CB_MAX_FAILURES = 100_000      # Failures in window (was 50)
_CB_WINDOW_SECONDS = 60         # 60-second sliding window
_CB_COOLDOWN_SECS = 10          # 10-second cooldown before HALF_OPEN
_CB_HALF_OPEN_PROBES = 3        # 3 successful probes to close circuit
```

## 🎯 Error Rate Tolerance

| Metric | Value |
|--------|-------|
| System throughput | 363.6M ops/sec |
| Failures allowed | 100,000 per 60s |
| Error rate tolerance | 0.0005% (1 in 200K ops) |
| Improvement vs old | **2,000× more tolerant** |

## 🔧 Environment Variable Overrides

```bash
# Emergency tuning (no code changes required)
export ABSOLUTE_CB_WASM_MAX_FAILURES=200000    # Increase threshold
export ABSOLUTE_CB_WASM_WINDOW_SECONDS=120     # Longer window
export ABSOLUTE_CB_WASM_COOLDOWN_SECS=30       # Longer cooldown
export ABSOLUTE_CB_HALF_OPEN_PROBES=5          # More probes
```

## ⚖️ Weighted Failure System

### When to Use Which Weight

```python
# Bulk operation timeout (transient slowness)
cb.record_failure(weight=0.1)

# Partial failure (some results returned)
cb.record_failure(weight=0.5)

# Hard crash (engine segfault, OOM)
cb.record_failure(weight=1.0)
```

### Example: 10M Compound Screening

```python
# Expected: ~10,000 transient timeouts
for _ in range(10_000):
    cb.record_failure(weight=0.1)

# Weighted sum: 1,000
# Threshold: 100,000
# Result: ✅ Circuit stays CLOSED (1% of threshold)
```

## 🚨 When Circuit Opens

### Triggers

- **100,000 weighted failures** in 60-second window
- Example scenarios:
  - 100K hard crashes (weight=1.0)
  - 1M bulk timeouts (weight=0.1)
  - Mix: 50K crashes + 500K timeouts

### Behavior

1. **CLOSED → OPEN:** All requests rejected immediately
2. **OPEN → HALF_OPEN:** After 10-second cooldown
3. **HALF_OPEN → CLOSED:** After 3 successful probes
4. **HALF_OPEN → OPEN:** On any failure (back to cooldown)

## 📈 Monitoring

### Check Circuit State

```python
from api.routes._engine_shared import _cb_wasm_log, _cb_wasm_unlimited

# Check state
if _cb_wasm_log.is_open():
    print("⚠️ WASM Log circuit is OPEN")
else:
    print("✅ WASM Log circuit is healthy")

# Get detailed stats
print(f"Max failures: {_cb_wasm_log.max_failures:,}")
print(f"Weighted failures: {sum(w for _, w in _cb_wasm_log._weighted_failures):,.1f}")
print(f"State: {_cb_wasm_log._state}")
```

### Prometheus Metrics

```prometheus
# Circuit breaker state
engine_circuit_breaker_state{engine="wasm_log_tensor"} 0  # 0=CLOSED

# Failure counts
engine_circuit_breaker_failures{engine="wasm_log_tensor"} 1234
```

## 🆘 Troubleshooting

### Problem: Circuit opens during bulk operations

**Solution:** Verify weighted failures are being used:
```python
# ❌ WRONG: All timeouts count as hard crashes
cb.record_failure()  # weight=1.0 default

# ✅ CORRECT: Bulk timeouts have reduced weight
cb.record_failure(weight=0.1)
```

### Problem: Circuit never opens despite real issues

**Solution:** Check if threshold is too high:
```bash
# Temporarily lower threshold for debugging
export ABSOLUTE_CB_WASM_MAX_FAILURES=10000
```

### Problem: Circuit stays OPEN too long

**Solution:** Adjust cooldown:
```bash
# Reduce cooldown from 10s to 5s
export ABSOLUTE_CB_WASM_COOLDOWN_SECS=5
```

## 📚 Documentation

- Full fix report: `CIRCUIT_BREAKER_GRANULARITY_FIX_2026-05-19.md`
- Test file: `test_circuit_breaker_granularity.py`
- Implementation: `api/routes/_engine_shared.py` (lines 248-420)

## ⚠️ Common Mistakes

### ❌ Setting threshold too low

```python
# WRONG: Back to old broken config
_CB_MAX_FAILURES = 50  # Causes self-inflicted DoS!
```

### ❌ Not using weighted failures

```python
# WRONG: Bulk timeouts count same as crashes
for timeout in bulk_timeouts:
    cb.record_failure()  # weight=1.0

# CORRECT: Bulk timeouts have reduced impact
for timeout in bulk_timeouts:
    cb.record_failure(weight=0.1)
```

### ❌ Manual reset without investigation

```python
# WRONG: Reset without understanding root cause
cb.reset()

# CORRECT: Investigate first, then reset
print(f"Weighted failures: {sum(w for _, w in cb._weighted_failures)}")
# ... investigate logs ...
cb.reset()  # Now safe to reset
```

## 🎓 Best Practices

1. **Always use weighted failures** for bulk operations
2. **Monitor circuit state** in production dashboards
3. **Set alerts** at 80% of threshold (80,000 weighted failures)
4. **Test bulk operations** with realistic failure rates
5. **Document** any threshold changes with justification

---

**Last Updated:** May 19, 2026  
**Reviewed By:** Chief Architect  
**Next Review:** Q3 2026 (per-tier circuit breakers)
