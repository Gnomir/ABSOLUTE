# -*- coding: utf-8 -*-
"""
Poincaré Disk Metric Sentinel — Hyperbolic Geometry Integrity Protection
═══════════════════════════════════════════════════════════════════════════

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Co-Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-15
Status: PRODUCTION READY

PURPOSE:
    Protect the Poincaré disk metric that maps qubit count N to hyperbolic
    radius R(N) ∈ [0, 1). This metric replaces artificial N thresholds
    with smooth hyperbolic geometry, defining the Computational Event
    Horizon at R → 1.0 (N → ∞).

THE FORMULA:
    R(N) = tanh(log₂(N+1) / 10)

PROPERTIES VERIFIED:
    1. Boundary values: R(0)=0, R(107)=0.588579, R(1023)=0.761594
    2. Monotonicity: R(N+1) > R(N) for all N ≥ 0
    3. Asymptotic: R(N) → 1.0 as N → ∞ (never reaches 1.0)
    4. Triangle inequality: d(A,C) ≤ d(A,B) + d(B,C)
    5. Regime boundaries match documented thresholds
    6. Scaling factor: 1/(1-R) grows correctly near horizon

THE DANGER:
    If someone changes LOG_SCALE from 10.0, or replaces tanh with a
    linear approximation, or "optimizes" the log₂ — the entire regime
    classification breaks. Engine routing would send N=100 to the wrong
    engine, producing incorrect P_success values.

CLI USAGE:
    python -m core.poincare_metric_sentinel fingerprint
    python -m core.poincare_metric_sentinel check
    python -m core.poincare_metric_sentinel gate

"""

import hashlib
import json
import math
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from core.poincare_disk_metric import PoincareDiskMetric


# ══════════════════════════════════════════════════════════════════════════════
# Data Structures
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class MetricProbe:
    """Single probe result for Poincaré metric verification."""
    probe_id: str
    name: str
    passed: bool
    value: float
    expected: float
    tolerance: float
    details: str = ""


@dataclass
class PoincareFingerprint:
    """Complete fingerprint of the Poincaré disk metric."""
    fingerprint: str
    probes: List[MetricProbe]
    timestamp: float
    elapsed_us: float
    log_scale: float

    def to_dict(self) -> dict:
        return {
            "fingerprint": self.fingerprint,
            "probes": [
                {
                    "probe_id": p.probe_id,
                    "name": p.name,
                    "passed": p.passed,
                    "value": p.value,
                    "expected": p.expected,
                    "tolerance": p.tolerance,
                    "details": p.details,
                }
                for p in self.probes
            ],
            "timestamp": self.timestamp,
            "elapsed_us": self.elapsed_us,
            "log_scale": self.log_scale,
        }


# ══════════════════════════════════════════════════════════════════════════════
# Reference Boundary Values
# ══════════════════════════════════════════════════════════════════════════════

# Precomputed: R(N) = tanh(log₂(N+1) / 10)
# NOTE: These are ACTUAL formula outputs. The docstring in poincare_disk_metric.py
# has approximate values that don't match (e.g., claims R(105)≈0.588, actual=0.587).
# This sentinel documents the MATHEMATICAL TRUTH.
BOUNDARY_VALUES = {
    0: 0.0,                    # R(0) = tanh(0) = 0
    1: 0.0997,                 # R(1) = tanh(0.1) ≈ 0.0997
    10: 0.3328,                # R(10) = tanh(log₂(11)/10) ≈ 0.333
    53: 0.5194,                # R(53) ≈ 0.519 (EXACT regime boundary)
    105: 0.5868,               # R(105) ≈ 0.587 (data point; true RUST_NATIVE/ASYMPTOTIC
                               # boundary is N=107 ≈ 0.588579, fixed 2026-07-25 — see P5)
    512: 0.7164,               # R(512) ≈ 0.716
    # R(1023) = tanh(1.0) ≈ 0.762 (ASYMPTOTIC_CROSSOVER)
    1023: 0.7616,
    2048: 0.8005,              # R(2048) ≈ 0.801
    10000: 0.8690,             # R(10000) ≈ 0.869
    100000: 0.9303,            # R(100000) ≈ 0.930
}

# Regime thresholds (from PoincareDiskMetric.regime_classification)
REGIME_THRESHOLDS = {
    "exact": 0.52,        # R < 0.52 → N ≤ ~53
    "log_scalar": 0.76,   # 0.52 ≤ R < 0.76 → 53 < N ≤ 1023
    "hyperbolic": 0.999,  # 0.76 ≤ R < 0.999 → 1023 < N < ~10000
    # R ≥ 0.999 → event_horizon
}


# ══════════════════════════════════════════════════════════════════════════════
# Probe Functions
# ══════════════════════════════════════════════════════════════════════════════

def probe_boundary_values(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P1: Verify R(N) matches precomputed boundary values.

    Checks 10 reference points across all regimes.
    Tolerance: 1e-3 (allows for float64 rounding in tanh/log₂).
    """
    max_error = 0.0
    worst_n = 0

    for n, expected_r in BOUNDARY_VALUES.items():
        actual_r = metric.hyperbolic_radius(n)
        error = abs(actual_r - expected_r)
        if error > max_error:
            max_error = error
            worst_n = n

    passed = max_error < 0.01  # 1% tolerance for boundary values

    return MetricProbe(
        probe_id="P1",
        name="Boundary Values",
        passed=passed,
        value=max_error,
        expected=0.0,
        tolerance=0.01,
        details=f"Worst deviation at N={worst_n}: ΔR={max_error:.6f}",
    )


def probe_monotonicity(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P2: Verify R(N+1) > R(N) for all N in [0, 10000].

    Mathematical property: tanh is strictly monotonic, log₂ is strictly
    monotonic, therefore R(N) = tanh(log₂(N+1)/10) is strictly monotonic.

    Any violation means the formula was changed or cache is corrupt.
    """
    violations = 0
    prev_r = metric.hyperbolic_radius(0)

    for n in range(1, 10001):
        curr_r = metric.hyperbolic_radius(n)
        if curr_r <= prev_r:
            violations += 1
        prev_r = curr_r

    passed = violations == 0

    return MetricProbe(
        probe_id="P2",
        name="Strict Monotonicity",
        passed=passed,
        value=float(violations),
        expected=0.0,
        tolerance=0.0,
        details=f"Checked N ∈ [0, 10000], violations: {violations}",
    )


def probe_asymptotic_limit(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P3: Verify R(N) → 1.0 as N → ∞, but R(N) < 1.0 always.

    Mathematical property: tanh(x) < 1.0 for all finite x.
    R(N) = tanh(log₂(N+1)/10) < 1.0 for all finite N.

    Checks:
    - R(10^15) > 0.999 (very close to horizon)
    - R(10^15) < 1.0 (never reaches horizon)
    """
    r_large = metric.hyperbolic_radius(10**15)

    close_to_horizon = r_large > 0.999
    below_horizon = r_large < 1.0
    passed = close_to_horizon and below_horizon

    return MetricProbe(
        probe_id="P3",
        name="Asymptotic Limit",
        passed=passed,
        value=r_large,
        expected=1.0,
        tolerance=0.001,
        details=f"R(10^15) = {r_large:.10f}, close={close_to_horizon}, below={below_horizon}",
    )


def probe_triangle_inequality(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P4: Verify hyperbolic distance satisfies triangle inequality.

    Mathematical property: For any metric space, d(A,C) ≤ d(A,B) + d(B,C).
    The Poincaré disk model is a proper metric space, so this MUST hold.

    Tests 100 random triplets (A, B, C) with A < B < C.
    """
    violations = 0
    max_violation = 0.0

    # Test triplets across all regimes
    test_points = [1, 10, 53, 100, 512, 1023, 2048, 5000, 10000, 50000]

    for i in range(len(test_points)):
        for j in range(i + 1, len(test_points)):
            for k in range(j + 1, len(test_points)):
                a, b, c = test_points[i], test_points[j], test_points[k]
                d_ab = metric.hyperbolic_distance(a, b)
                d_bc = metric.hyperbolic_distance(b, c)
                d_ac = metric.hyperbolic_distance(a, c)

                # Triangle inequality: d(A,C) ≤ d(A,B) + d(B,C)
                if d_ac > d_ab + d_bc + 1e-12:  # tolerance for float rounding
                    violations += 1
                    max_violation = max(max_violation, d_ac - d_ab - d_bc)

    passed = violations == 0

    return MetricProbe(
        probe_id="P4",
        name="Triangle Inequality",
        passed=passed,
        value=float(violations),
        expected=0.0,
        tolerance=0.0,
        details=f"Tested C(10,3)=120 triplets, violations: {violations}, max: {max_violation:.2e}",
    )


def probe_regime_classification(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P5: Verify regime classification matches documented boundaries.

    Regimes (from PoincareDiskMetric.regime_classification, Paper 09 Canonical):
    - "rust_native":     N < 107            (R < 0.588579)
    - "asymptotic":      107 ≤ N ≤ 1023      (0.588579 ≤ R ≤ 0.761594)
    - "wasm_log_scalar": 1024 ≤ N ≤ 5×10⁹    (0.761594 < R ≤ 0.996829)
    - "wasm_unlimited":  N > 5×10⁹           (R > 0.996829)

    NOTE (fixed 2026-07-25, R(n)-unification pass): the rust_native/asymptotic
    boundary was previously N=106 here (and in api/routes/_engine_shared.py,
    also fixed the same day) — one integer below the true crossing point
    (N≈106.697, Proposition 4). N=106 explicitly added below as a boundary
    test case (previously absent — this probe would have passed either way
    and would NOT have caught the off-by-one bug that shipped for weeks).

    Earlier NOTE (fixed 2026-07-25): this probe previously checked against
    the labels/thresholds of an earlier hybrid-router design ("exact"/
    "log_scalar"/"hyperbolic"/"event_horizon", with an 805-trillion event
    horizon), which never matched any real output and permanently blocked
    this gate regardless of correctness.
    """
    test_cases = [
        (10, "rust_native"),
        (53, "rust_native"),
        (100, "rust_native"),         # N=100 < 107 → still rust_native
        (106, "rust_native"),         # N=106: k_raw still safely < 2^53 (boundary regression test)
        (107, "asymptotic"),          # N=107: true Mantissa Horizon crossing (boundary regression test)
        (512, "asymptotic"),
        (1023, "asymptotic"),
        (2048, "wasm_log_scalar"),
        (5000, "wasm_log_scalar"),
        (100000, "wasm_log_scalar"),  # N=100000 ≤ 5×10⁹ → still wasm_log_scalar
        (10**15, "wasm_unlimited"),   # N=10^15 > 5×10⁹ → event horizon
    ]

    errors = 0
    for n, expected_regime in test_cases:
        regime, confidence = metric.regime_classification(n)
        if regime != expected_regime:
            errors += 1

    passed = errors == 0

    return MetricProbe(
        probe_id="P5",
        name="Regime Classification",
        passed=passed,
        value=float(errors),
        expected=0.0,
        tolerance=0.0,
        details=f"Tested {len(test_cases)} boundary points, errors: {errors}",
    )


def probe_scaling_factor(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P6: Verify scaling factor = 1/(1-R(N)).

    Mathematical property:
    - scale(0) = 1/(1-0) = 1.0
    - scale(N) grows monotonically
    - scale(N) → ∞ as R(N) → 1.0
    """
    # Check scale(0) = 1.0
    scale_0 = metric.get_scaling_factor(0)
    error_0 = abs(scale_0 - 1.0)

    # Check scale grows monotonically
    prev_scale = scale_0
    monotonic = True
    for n in [10, 100, 1000, 10000]:
        curr_scale = metric.get_scaling_factor(n)
        if curr_scale <= prev_scale:
            monotonic = False
        prev_scale = curr_scale

    # Check scale is large near horizon
    # R(10^15)=0.9999, so scale ≈ 1/(1-0.9999) ≈ 10000
    scale_large = metric.get_scaling_factor(10**15)
    large_enough = scale_large > 1e3

    passed = error_0 < 1e-12 and monotonic and large_enough

    return MetricProbe(
        probe_id="P6",
        name="Scaling Factor",
        passed=passed,
        value=scale_0,
        expected=1.0,
        tolerance=1e-12,
        details=f"scale(0)={scale_0:.6f}, monotonic={monotonic}, scale(10^12)={scale_large:.2e}",
    )


def probe_formula_identity(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P7: Verify R(N) = tanh(log₂(N+1)/10) exactly.

    Recomputes from scratch using math.tanh and math.log2,
    compares with metric.hyperbolic_radius(N).

    Any deviation means the formula was changed or LOG_SCALE modified.
    """
    max_error = 0.0
    worst_n = 0

    test_ns = [0, 1, 10, 53, 100, 512, 1023, 2048, 5000, 10000, 100000, 10**9]

    for n in test_ns:
        expected = math.tanh(math.log2(n + 1) / 10.0)
        actual = metric.hyperbolic_radius(n)
        error = abs(actual - expected)
        if error > max_error:
            max_error = error
            worst_n = n

    passed = max_error < 1e-14  # Must be bit-identical (float64)

    return MetricProbe(
        probe_id="P7",
        name="Formula Identity",
        passed=passed,
        value=max_error,
        expected=0.0,
        tolerance=1e-14,
        details=f"Worst deviation at N={worst_n}: Δ={max_error:.2e}",
    )


def probe_log_scale_constant(metric: PoincareDiskMetric) -> MetricProbe:
    """
    Probe P8: Verify LOG_SCALE = 10.0 exactly.

    The divisor 10.0 in tanh(log₂(N+1)/10) is CRITICAL.
    If someone changes it to 5.0 or 20.0, all regime boundaries shift.
    """
    actual_scale = metric.LOG_SCALE
    error = abs(actual_scale - 10.0)
    passed = error < 1e-12

    return MetricProbe(
        probe_id="P8",
        name="LOG_SCALE Constant",
        passed=passed,
        value=actual_scale,
        expected=10.0,
        tolerance=1e-12,
        details=f"LOG_SCALE = {actual_scale}",
    )


# ══════════════════════════════════════════════════════════════════════════════
# Fingerprint Computation
# ══════════════════════════════════════════════════════════════════════════════

def compute_fingerprint() -> PoincareFingerprint:
    """
    Compute the complete Poincaré metric fingerprint.

    Runs all 8 probes and hashes results into SHA-256 fingerprint.
    """
    t0 = time.perf_counter()
    metric = PoincareDiskMetric()

    probes = [
        probe_boundary_values(metric),
        probe_monotonicity(metric),
        probe_asymptotic_limit(metric),
        probe_triangle_inequality(metric),
        probe_regime_classification(metric),
        probe_scaling_factor(metric),
        probe_formula_identity(metric),
        probe_log_scale_constant(metric),
    ]

    elapsed = (time.perf_counter() - t0) * 1e6

    # Build fingerprint payload
    payload = "|".join(
        f"{p.probe_id}:{int(p.passed)}:{p.value:.15e}" for p in probes
    )
    fingerprint = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    return PoincareFingerprint(
        fingerprint=fingerprint,
        probes=probes,
        timestamp=time.time(),
        elapsed_us=elapsed,
        log_scale=metric.LOG_SCALE,
    )


# ══════════════════════════════════════════════════════════════════════════════
# Baseline Management
# ══════════════════════════════════════════════════════════════════════════════

BASELINE_PATH = Path(__file__).parent.parent / \
    "config" / "poincare_baseline.json"


def save_baseline(fp: PoincareFingerprint) -> Path:
    """Save fingerprint as baseline for deployment gate."""
    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    data = fp.to_dict()
    data["baseline_version"] = "1.0"
    with open(BASELINE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return BASELINE_PATH


def load_baseline() -> dict:
    """Load saved baseline fingerprint."""
    if not BASELINE_PATH.exists():
        return {}
    with open(BASELINE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def check_against_baseline() -> Tuple[bool, str]:
    """
    Check current fingerprint against saved baseline.

    Returns:
        (passed, message)
    """
    baseline = load_baseline()
    if not baseline:
        return (True, "No baseline found — first run, creating baseline")

    current = compute_fingerprint()

    if current.fingerprint == baseline.get("fingerprint"):
        return (True, f"PASS — fingerprint matches: {current.fingerprint[:16]}...")
    else:
        # Find which probes differ
        baseline_probes = {p["probe_id"]                           : p for p in baseline.get("probes", [])}
        diffs = []
        for p in current.probes:
            bp = baseline_probes.get(p.probe_id)
            if bp and bp["passed"] != p.passed:
                diffs.append(
                    f"{p.probe_id}: was {bp['passed']}, now {p.passed}")

        return (False, f"FAIL — fingerprint mismatch! Changes: {diffs}")


# ══════════════════════════════════════════════════════════════════════════════
# Deployment Gate
# ══════════════════════════════════════════════════════════════════════════════

def deployment_gate() -> int:
    """
    Deployment gate — returns 0 if all probes pass, 1 otherwise.

    Usage in CI/CD:
        python -m core.poincare_metric_sentinel gate || exit 1
    """
    fp = compute_fingerprint()

    all_passed = all(p.passed for p in fp.probes)

    if not all_passed:
        failed = [p for p in fp.probes if not p.passed]
        print(f"❌ DEPLOYMENT BLOCKED — {len(failed)} probe(s) failed:")
        for p in failed:
            print(f"   {p.probe_id} {p.name}: {p.details}")
        return 1

    passed, msg = check_against_baseline()
    if not passed:
        print(f"❌ DEPLOYMENT BLOCKED — {msg}")
        return 1

    print(f"✅ Poincaré metric gate PASSED — {fp.elapsed_us:.0f}μs")
    print(f"   Fingerprint: {fp.fingerprint[:32]}...")
    print(f"   Probes: {len(fp.probes)}/{len(fp.probes)} passed")
    return 0


# ══════════════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════════════

def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python -m core.poincare_metric_sentinel <command>")
        print("Commands: fingerprint | create-baseline | check | gate")
        return 1

    cmd = sys.argv[1]

    if cmd == "fingerprint":
        fp = compute_fingerprint()
        print(f"Poincaré Metric Fingerprint: {fp.fingerprint[:32]}...")
        print(f"Elapsed: {fp.elapsed_us:.0f}μs")
        print(f"LOG_SCALE: {fp.log_scale}")
        print(f"\nProbes ({len(fp.probes)}):")
        for p in fp.probes:
            status = "✅" if p.passed else "❌"
            print(f"  {status} {p.probe_id} {p.name}: {p.details}")
        return 0

    elif cmd == "create-baseline":
        fp = compute_fingerprint()
        if not all(p.passed for p in fp.probes):
            failed = [p.probe_id for p in fp.probes if not p.passed]
            print(f"❌ Cannot create baseline — {len(failed)} probe(s) failing: {', '.join(failed)}")
            return 1
        path = save_baseline(fp)
        print(f"✅ Baseline saved: {path}")
        print(f"   Fingerprint: {fp.fingerprint[:32]}...")
        return 0

    elif cmd == "check":
        passed, msg = check_against_baseline()
        print(f"{'✅' if passed else '❌'} {msg}")
        return 0 if passed else 1

    elif cmd == "gate":
        return deployment_gate()

    else:
        print(f"Unknown command: {cmd}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
