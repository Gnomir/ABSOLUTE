# -*- coding: utf-8 -*-
"""Quick validation report for domain implementations."""
from core.domain_implementations import (
    run_full_validation, ALL_DOMAINS, compute_amplitude_universal, compute_regime
)

r = run_full_validation()
s = r["summary"]

print("=" * 72)
print("  POT FRAMEWORK — FULL CROSS-DOMAIN VALIDATION REPORT")
print("=" * 72)
print(f"\n  STATUS: {r['status']}")
print(f"  Theorems validated: {', '.join(r['theorems_validated'])}")
print(f"  Axioms verified:    {', '.join(r['axioms_verified'])}")
print(f"  Domains covered:    {r['domains_covered']}")

print("\n" + "-" * 72)
print("  1. O(1) AMPLITUDE COMPUTATION (Theorem T3)")
print("-" * 72)
o1 = s["o1_amplitude"]
print(f"  PASS: {o1['pass']}  |  Max/Min ratio: {o1['max_min_ratio']:.1f}x")
for x in o1["results"]:
    print(
        f"    {x['domain']:42s} N={x['n']:>12,d}  {x['regime']:12s}  {x['time_us']:.2f} us")

print("\n" + "-" * 72)
print("  2. MATHEMATICAL CERTAINTY (Theorem T4, Axiom A8)")
print("-" * 72)
cert = s["mathematical_certainty"]
print(f"  PASS: {cert['pass']}")
for x in cert["results"]:
    marker = " <-- CERTAINTY" if x["n"] > 1023 else ""
    print(
        f"    N={x['n']:>12,d}  eps={x['epsilon']:5.2f}  A={x['amplitude']}{marker}")

print("\n" + "-" * 72)
print("  3. THREE NUMERICAL REGIMES (Theorem T6, Axiom A8)")
print("-" * 72)
reg = s["three_regimes"]
print(f"  PASS: {reg['pass']}")
for k, v in reg["regimes"].items():
    print(
        f"    {k:12s}  N={v['n']:>6d}  regime={v['regime']:12s}  A={v['amplitude']:.10f}")
for k, v in reg["boundaries"].items():
    print(f"    boundary {k}: delta={v['delta']:.6f}")

print("\n" + "-" * 72)
print("  4. O(sqrt(N)) SYSTEM COMPLEXITY (Theorem T9)")
print("-" * 72)
osqrt = s["osqrt_complexity"]
print(f"  PASS: {osqrt['pass']}")
for x in osqrt["results"]:
    print(f"    N={x['n']:>10,d}  k*={x['k_star']:>6d}  "
          f"time={x['total_time_us']:.1f}us  "
          f"per_iter={x['time_per_iter_us']:.2f}us  "
          f"speedup={x['speedup_vs_brute']:.0f}x")

print("\n" + "-" * 72)
print("  5. DOMAIN UNIVERSALITY (Theorem T14)")
print("-" * 72)
uni = s["domain_universality"]
print(f"  PASS: {uni['pass']}  |  Domains tested: {uni['domains_tested']}")
for x in uni["results"]:
    print(f"    {x['domain']:42s}  A(good)={x['amplitude_good']:.6f}  "
          f"A(bad)={x['amplitude_bad']:.6f}  {x['regime']}")

print("\n" + "-" * 72)
print("  6. AMPLITUDE-GUIDED CONVERGENCE (Theorem T13)")
print("-" * 72)
conv = s["amplitude_guided_convergence"]
print(f"  PASS: {conv['pass']}")
for x in conv["results"]:
    amps = " -> ".join(
        f"{a:.4f}" for a in x["amplitudes_at_decreasing_epsilon"])
    print(f"    {x['domain']:42s}  monotone={x['monotone']}  [{amps}]")

print("\n" + "-" * 72)
print("  7. PRACTICAL-SCALE DISCRIMINATION (N=30, EXACT regime)")
print("-" * 72)
prac = s["practical_discrimination"]
print(
    f"  PASS: {prac['pass']}  |  N={prac['n_test']}  regime={prac['regime']}")
for x in prac["results"]:
    print(f"    {x['domain']:42s}  eps_g={x['epsilon_good']:+.4f}  "
          f"eps_b={x['epsilon_bad']:+.4f}  "
          f"A(g)={x['amplitude_good']:.6f}  A(b)={x['amplitude_bad']:.6f}  "
          f"gap={x['gap']:+.6f}  ok={x['discriminates']}")

print("\n" + "=" * 72)
print("  ALL VALIDATIONS COMPLETE")
print("=" * 72)
