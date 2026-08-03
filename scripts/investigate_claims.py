# -*- coding: utf-8 -*-
"""Investigate Horner claim 2 and O(1) claim 7"""
from core.log_scalar_regime import _horner_arcsin_sqrt_over_sqrt, _HORNER_COEFFS
import math
import time

print("=== CLAIM 2 INVESTIGATION: Horner N=53 ===")
for n in [10, 20, 30, 53]:
    h = _horner_arcsin_sqrt_over_sqrt(n)
    x = math.sqrt(1.0 / 2**n)
    t = math.asin(x)
    print(f"N={n}: horner={h:.15e}  arcsin(x)={t:.15e}  x={x:.15e}")
    print(f"       horner/arcsin(x)={h/t:.15f}")
    print(f"       horner/x={h/x:.15f}  arcsin(x)/x={t/x:.15f}")
    print()

print("HORNER_COEFFS (first 5):", _HORNER_COEFFS[:5])
print("Function name says 'arcsin_sqrt_over_sqrt' = arcsin(sqrt(1/2^N)) / sqrt(1/2^N)")
print()

# So horner returns the RATIO arcsin(x)/x, not arcsin(x) itself!
# To get theta we need: theta = horner_result * x
print("=== CORRECTED: theta = horner(N) * sqrt(1/2^N) ===")
for n in [10, 20, 30, 53]:
    h = _horner_arcsin_sqrt_over_sqrt(n)
    x = math.sqrt(1.0 / 2**n)
    theta_h = h * x
    theta_t = math.asin(x)
    err = abs(theta_h - theta_t)
    print(
        f"N={n}: theta_horner={theta_h:.15e}  theta_truth={theta_t:.15e}  |err|={err:.2e}")

print()
print("=== CLAIM 7 INVESTIGATION: O(1) complexity ===")
print("Running 3 rounds with warmup...")
# Warmup
for _ in range(5000):
    from core.log_scalar_regime import compute_p_success
    compute_p_success(100, 0.01)

for trial in range(3):
    times = []
    for n in [10, 100, 1000]:
        t0 = time.perf_counter()
        for _ in range(50000):
            compute_p_success(n, 0.01)
        t1 = time.perf_counter()
        times.append((t1 - t0) / 50000 * 1e6)
    variation = (max(times) - min(times)) / max(times) * 100
    print(
        f"  Trial {trial+1}: N=10:{times[0]:.2f}us N=100:{times[1]:.2f}us N=1000:{times[2]:.2f}us var={variation:.1f}%")
