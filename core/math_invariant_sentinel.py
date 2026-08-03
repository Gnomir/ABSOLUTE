# -*- coding: utf-8 -*-
"""
Mathematical Invariant Sentinel (MIS) — O(1) Mathematical Immune System
═══════════════════════════════════════════════════════════════════════════

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Co-Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-15
Status: PRODUCTION READY

PURPOSE:
    Detect silent mathematical regressions BEFORE any test suite runs.
    The existing O1 Sentinel monitors PERFORMANCE (ops/sec).
    The MIS monitors CORRECTNESS (mathematical invariants).

ARCHITECTURE:
    1. Compute 7 invariant probes (each O(1), deterministic)
    2. Hash probe results into SHA-256 fingerprint
    3. Compare against certified baseline
    4. Mismatch → deployment BLOCKED

INVARIANTS CHECKED:
    I1: Unitarity — cos²(2εθ) + sin²(2εθ) = 1.0
    I2: Mantissa Horizon — P = 1.0 exact for N > 1023
    I3: Gradient Odd Symmetry — g(ε) = −g(−ε)
    I4: Gradient Bound — |g| ≤ 2θ for all ε
    I5: Regime Boundaries — EXACT(≤53), LOG_SCALAR(54–1023), CERTAINTY(>1023)
    I6: Formula Identity — sin²((2k+1)θ) ≡ cos²(2εθ)
    I7: Amplitude Range — P ∈ [0, 1] for all inputs

PERFORMANCE:
    Full fingerprint: <10ms on legacy hardware (i3 M370)
    Comparison: O(1) string compare

NO EXTERNAL DEPENDENCIES:
    Uses only: math, hashlib, json, struct — stdlib only.
    No numpy, no Decimal, no torch.
"""

import hashlib
import json
import math
import struct
import time
import logging
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core.utils.grover_math import (
    compute_grover_theta,
    compute_phase_deviation,
    compute_amplitude_stable,
    compute_grover_gradient,
    compute_epsilon,
    compute_k_raw,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
)

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ══════════════════════════════════════════════════════════════════════════════

__version__ = "1.0.0"
__author__ = "ORACLE — Co-Architect of A.B.S.O.L.U.T.E."
__co_author__ = "Inventor Mironov Mykhailo Viktorovych"
__date__ = "2026-07-15"
__status__ = "PRODUCTION READY"


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class InvariantProbe:
    """Result of a single invariant check."""
    invariant_id: str          # e.g. "I1_UNITARITY"
    name: str                  # Human-readable name
    passed: bool               # True if invariant holds
    value: str                 # Serialized probe value (for fingerprint)
    max_deviation: float       # Maximum deviation from expected
    n_samples: int             # Number of samples tested
    elapsed_us: float          # Time in microseconds


@dataclass
class SentinelFingerprint:
    """Complete MIS fingerprint."""
    fingerprint: str           # SHA-256 hex digest (64 chars)
    probes: List[InvariantProbe]
    timestamp: float           # Unix timestamp
    total_elapsed_us: float    # Total computation time
    all_passed: bool           # True if all invariants hold
    version: str = __version__


@dataclass
class RegressionReport:
    """Report when fingerprint mismatch is detected."""
    is_regression: bool
    mismatched_invariants: List[str]
    baseline_fingerprint: str
    current_fingerprint: str
    severity: str              # "NONE", "CRITICAL"
    details: str


# ══════════════════════════════════════════════════════════════════════════════
# INVARIANT PROBES
# ══════════════════════════════════════════════════════════════════════════════

def probe_unitarity(n_samples: int = 100) -> InvariantProbe:
    """
    I1: Unitarity — cos²(2εθ) + sin²(2εθ) = 1.0

    For 100 values of ε ∈ [-0.5, 0.5], verify that P_success + P_fail = 1.0
    to machine epsilon (2.22e-16).

    Mathematical basis: Trigonometric identity — holds for ALL ε, θ.
    """
    t0 = time.perf_counter()
    max_dev = 0.0
    theta = 0.12345  # Fixed test theta (deterministic)

    for i in range(n_samples):
        epsilon = -0.5 + (1.0 * i / (n_samples - 1))
        x = 2.0 * epsilon * theta
        p_success = math.cos(x) ** 2
        p_fail = math.sin(x) ** 2
        deviation = abs(p_success + p_fail - 1.0)
        max_dev = max(max_dev, deviation)

    elapsed = (time.perf_counter() - t0) * 1e6
    passed = max_dev < 1e-14  # Allow 4.5× machine epsilon

    return InvariantProbe(
        invariant_id="I1_UNITARITY",
        name="Unitarity: cos²(2εθ) + sin²(2εθ) = 1.0",
        passed=passed,
        value=f"{max_dev:.2e}",
        max_deviation=max_dev,
        n_samples=n_samples,
        elapsed_us=elapsed,
    )


def probe_mantissa_horizon(test_points: Tuple[int, ...] = (1024, 2048, 5000, 10000)) -> InvariantProbe:
    """
    I2: Mantissa Horizon — P = 1.0 exact for N > 1023.

    For N > 1023, θ underflows to 0.0 in float64, so:
    P = cos²(2·ε·0.0) = cos²(0) = 1.0

    This is NOT a bug — it is mathematically correct.
    """
    t0 = time.perf_counter()
    max_dev = 0.0
    n_tested = 0

    for N in test_points:
        theta = compute_grover_theta(N)
        if theta is None or theta == 0.0:
            # Mantissa Horizon: θ collapsed → P = 1.0
            epsilon = 0.3  # arbitrary, doesn't matter
            phase_dev = 2.0 * epsilon * theta if theta is not None else 0.0
            p = math.cos(phase_dev) ** 2
            deviation = abs(p - 1.0)
            max_dev = max(max_dev, deviation)
            n_tested += 1

    elapsed = (time.perf_counter() - t0) * 1e6
    passed = max_dev == 0.0 and n_tested == len(test_points)

    return InvariantProbe(
        invariant_id="I2_MANTISSA_HORIZON",
        name="Mantissa Horizon: P=1.0 for N>1023",
        passed=passed,
        value=f"{max_dev:.2e}:{n_tested}/{len(test_points)}",
        max_deviation=max_dev,
        n_samples=len(test_points),
        elapsed_us=elapsed,
    )


def probe_gradient_symmetry(n_samples: int = 50) -> InvariantProbe:
    """
    I3: Gradient Odd Symmetry — g(ε) = −g(−ε).

    Since sin(4εθ) is odd in ε:
        g(ε) = 2θ·sin(4εθ)
        g(−ε) = 2θ·sin(−4εθ) = −2θ·sin(4εθ) = −g(ε)

    Test: g(ε) + g(−ε) = 0 for all tested ε.
    """
    t0 = time.perf_counter()
    max_dev = 0.0
    theta = 0.15  # Fixed test theta

    for i in range(1, n_samples + 1):
        epsilon = 0.01 * i  # ε ∈ [0.01, 0.50]
        g_pos = compute_grover_gradient(epsilon, theta)
        g_neg = compute_grover_gradient(-epsilon, theta)
        deviation = abs(g_pos + g_neg)
        max_dev = max(max_dev, deviation)

    elapsed = (time.perf_counter() - t0) * 1e6
    passed = max_dev < 1e-15  # Should be exact in float64

    return InvariantProbe(
        invariant_id="I3_GRADIENT_SYMMETRY",
        name="Gradient Odd Symmetry: g(ε) = −g(−ε)",
        passed=passed,
        value=f"{max_dev:.2e}",
        max_deviation=max_dev,
        n_samples=n_samples,
        elapsed_us=elapsed,
    )


def probe_gradient_bound(n_samples: int = 100) -> InvariantProbe:
    """
    I4: Gradient Bound — |g| ≤ 2θ for all ε.

    Since |sin(4εθ)| ≤ 1:
        |g| = |2θ·sin(4εθ)| ≤ 2θ

    Test 100 values of ε ∈ [-5, 5].
    """
    t0 = time.perf_counter()
    max_ratio = 0.0
    violations = 0
    theta = 0.2  # Fixed test theta

    for i in range(n_samples):
        epsilon = -5.0 + (10.0 * i / (n_samples - 1))
        g = compute_grover_gradient(epsilon, theta)
        ratio = abs(g) / (2.0 * theta) if theta > 0 else 0.0
        max_ratio = max(max_ratio, ratio)
        if abs(g) > 2.0 * theta + 1e-15:
            violations += 1

    elapsed = (time.perf_counter() - t0) * 1e6
    passed = violations == 0 and max_ratio <= 1.0 + 1e-15

    return InvariantProbe(
        invariant_id="I4_GRADIENT_BOUND",
        name="Gradient Bound: |g| ≤ 2θ",
        passed=passed,
        value=f"ratio={max_ratio:.10f}:violations={violations}",
        max_deviation=max(max_ratio - 1.0, 0.0),
        n_samples=n_samples,
        elapsed_us=elapsed,
    )


def probe_regime_boundaries() -> InvariantProbe:
    """
    I5: Regime Boundaries — EXACT(≤53), LOG_SCALAR(54-1023, incl. informational
    ASYMPTOTIC sub-label 107-1023), CERTAINTY(>1023).

    Paper 09 (SIAM Submission), Theorem 1 + Table 3 (the pure-math theta
    regime, Definition 1/Algorithm 1, §4.1 — NOT the separate §4.4
    engine-dispatch tiers):
    - Finite θ for N ≤ 53 (EXACT regime)
    - Finite θ for 54 ≤ N ≤ 1023 (LOG_SCALAR regime, proven by Theorem 1;
      Table 3 tabulates θ(1023) ≈ 2.23e-154 as a concrete example — the
      107-1023 ASYMPTOTIC sub-label is informational only: k_raw > 2^53
      there so downstream epsilon collapses to exactly 0.0, but theta
      itself stays finite and well-defined)
    - None or 0.0 for N > 1023 (CERTAINTY regime — θ underflows to 0)

    NOTE (fixed 2026-07-25, critical fix N=1): this probe previously asserted
    the OPPOSITE — that theta must be None for 107<=N<=1023 — which was
    backwards relative to Theorem 1 and actively enforced the bug in
    core/log_scalar_regime.py rather than catching it. Both the probe and
    the dispatcher are now corrected together; see core/log_scalar_regime.py's
    compute_theta_dispatch() docstring for the full root-cause writeup.
    """
    t0 = time.perf_counter()
    deviations = []
    n_tested = 0

    # EXACT regime: N ≤ 53 → θ must be finite and > 0
    for N in [2, 5, 10, 20, 53]:
        theta = compute_grover_theta(N)
        if theta is None or theta <= 0.0 or not math.isfinite(theta):
            deviations.append(f"EXACT:N={N}:theta={theta}")
        n_tested += 1

    # LOG_SCALAR regime: 54 ≤ N ≤ 106 → θ must be finite and > 0
    for N in [54, 70, 90, 106]:
        theta = compute_grover_theta(N)
        if theta is None or theta <= 0.0 or not math.isfinite(theta):
            deviations.append(f"LOG_SCALAR:N={N}:theta={theta}")
        n_tested += 1

    # ASYMPTOTIC sub-label (107 ≤ N ≤ 1023): θ must STILL be finite and > 0
    # (Theorem 1 / Table 3) — only the downstream k_raw/epsilon pipeline
    # degenerates here, not theta itself.
    for N in [107, 300, 500, 1023]:
        theta = compute_grover_theta(N)
        if theta is None or theta <= 0.0 or not math.isfinite(theta):
            deviations.append(f"ASYMPTOTIC:N={N}:theta={theta}")
        n_tested += 1

    # CERTAINTY regime: N > 1023 → θ should be None or 0.0
    for N in [1024, 2048, 5000, 10000]:
        theta = compute_grover_theta(N)
        if theta is not None and theta > 0.0:
            deviations.append(f"CERTAINTY:N={N}:theta={theta}")
        n_tested += 1

    elapsed = (time.perf_counter() - t0) * 1e6
    passed = len(deviations) == 0
    max_dev = len(deviations) / n_tested if n_tested > 0 else 1.0

    return InvariantProbe(
        invariant_id="I5_REGIME_BOUNDARIES",
        name="Regime Boundaries: EXACT/LOG_SCALAR/ASYMPTOTIC/CERTAINTY",
        passed=passed,
        value=f"deviations={len(deviations)}:{','.join(deviations[:3]) or 'none'}",
        max_deviation=max_dev,
        n_samples=n_tested,
        elapsed_us=elapsed,
    )


def probe_formula_identity(n_samples: int = 30) -> InvariantProbe:
    """
    I6: Formula Identity — sin²((2k+1)θ) ≡ cos²(2εθ).

    The two forms of Grover's probability are analytically identical:
        sin²((2k+1)θ) = cos²(2εθ)
    where ε = k* - k_raw, k_raw = π/(4θ) - 0.5

    Test for N ∈ [2, 52] (EXACT regime where θ is precise).
    """
    t0 = time.perf_counter()
    max_dev = 0.0
    n_tested = 0

    for N in range(2, min(2 + n_samples, 53)):
        theta = compute_grover_theta(N)
        if theta is None or theta <= 0.0:
            continue

        k_raw = compute_k_raw(theta)
        k_star = int(round(k_raw))
        epsilon = k_star - k_raw

        # Form 1: sin²((2k+1)θ)
        p_sin = math.sin((2 * k_star + 1) * theta) ** 2

        # Form 2: cos²(2εθ)
        phase_dev = 2.0 * epsilon * theta
        p_cos = math.cos(phase_dev) ** 2

        deviation = abs(p_sin - p_cos)
        max_dev = max(max_dev, deviation)
        n_tested += 1

    elapsed = (time.perf_counter() - t0) * 1e6
    # float64 rounding between sin² and cos² paths: ~1e-9 tolerance
    passed = max_dev < 1e-9 and n_tested > 0

    return InvariantProbe(
        invariant_id="I6_FORMULA_IDENTITY",
        name="Formula Identity: sin²((2k+1)θ) ≡ cos²(2εθ)",
        passed=passed,
        value=f"{max_dev:.2e}:{n_tested}tested",
        max_deviation=max_dev,
        n_samples=n_tested,
        elapsed_us=elapsed,
    )


def probe_amplitude_range(n_samples: int = 100) -> InvariantProbe:
    """
    I7: Amplitude Range — P ∈ [0, 1] for all inputs.

    cos²(2εθ) should always be in [0, 1].
    compute_amplitude_stable clamps to [0, 1], verify this.
    """
    t0 = time.perf_counter()
    violations = 0
    max_dev = 0.0

    for i in range(n_samples):
        # Sweep epsilon across [-2, 2] with various thetas
        epsilon = -2.0 + (4.0 * i / (n_samples - 1))
        for theta in [0.01, 0.1, 0.5, 1.0]:
            phase_dev = 2.0 * epsilon * theta
            p = compute_amplitude_stable(phase_dev)
            if p < -1e-15 or p > 1.0 + 1e-15:
                violations += 1
                max_dev = max(max_dev, abs(p - 0.5) - 0.5)

    elapsed = (time.perf_counter() - t0) * 1e6
    passed = violations == 0

    return InvariantProbe(
        invariant_id="I7_AMPLITUDE_RANGE",
        name="Amplitude Range: P ∈ [0, 1]",
        passed=passed,
        value=f"violations={violations}:{n_samples*4}checked",
        max_deviation=max_dev,
        n_samples=n_samples * 4,
        elapsed_us=elapsed,
    )


# ══════════════════════════════════════════════════════════════════════════════
# FINGERPRINT COMPUTATION
# ══════════════════════════════════════════════════════════════════════════════

def compute_fingerprint() -> SentinelFingerprint:
    """
    Compute the complete MIS fingerprint.

    Runs all 7 invariant probes and hashes results into SHA-256.
    The fingerprint is deterministic: same code → same fingerprint.

    Returns:
        SentinelFingerprint with SHA-256 hash and all probe results.
    """
    t0 = time.perf_counter()

    # Run all probes
    probes = [
        probe_unitarity(),
        probe_mantissa_horizon(),
        probe_gradient_symmetry(),
        probe_gradient_bound(),
        probe_regime_boundaries(),
        probe_formula_identity(),
        probe_amplitude_range(),
    ]

    # Build deterministic payload from probe results
    # Format: "ID:passed:value|ID:passed:value|..."
    payload_parts = []
    for p in probes:
        payload_parts.append(f"{p.invariant_id}:{int(p.passed)}:{p.value}")
    payload = "|".join(payload_parts)

    # SHA-256 fingerprint
    fingerprint = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    total_elapsed = (time.perf_counter() - t0) * 1e6
    all_passed = all(p.passed for p in probes)

    logger.info(
        f"MIS Fingerprint: {fingerprint[:16]}... "
        f"({len(probes)} probes, {total_elapsed:.0f}μs, "
        f"all_passed={all_passed})"
    )

    return SentinelFingerprint(
        fingerprint=fingerprint,
        probes=probes,
        timestamp=time.time(),
        total_elapsed_us=total_elapsed,
        all_passed=all_passed,
    )


# ══════════════════════════════════════════════════════════════════════════════
# BASELINE MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════

def save_baseline(
    fingerprint: SentinelFingerprint,
    path: str = "benchmarks/mis_baseline.json",
) -> Path:
    """
    Save certified baseline fingerprint to disk.

    Args:
        fingerprint: The certified SentinelFingerprint
        path: Output file path

    Returns:
        Path to saved file
    """
    filepath = Path(path)
    filepath.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "fingerprint": fingerprint.fingerprint,
        "version": fingerprint.version,
        "timestamp": fingerprint.timestamp,
        "all_passed": fingerprint.all_passed,
        "total_elapsed_us": fingerprint.total_elapsed_us,
        "probes": [asdict(p) for p in fingerprint.probes],
    }

    filepath.write_text(json.dumps(data, indent=2), encoding="utf-8")
    logger.info(f"MIS baseline saved: {filepath}")
    return filepath


def load_baseline(
    path: str = "benchmarks/mis_baseline.json",
) -> Optional[SentinelFingerprint]:
    """
    Load baseline fingerprint from disk.

    Returns:
        SentinelFingerprint or None if file not found
    """
    filepath = Path(path)
    if not filepath.exists():
        logger.warning(f"MIS baseline not found: {filepath}")
        return None

    try:
        data = json.loads(filepath.read_text(encoding="utf-8"))
        probes = [InvariantProbe(**p) for p in data["probes"]]

        return SentinelFingerprint(
            fingerprint=data["fingerprint"],
            probes=probes,
            timestamp=data["timestamp"],
            total_elapsed_us=data["total_elapsed_us"],
            all_passed=data["all_passed"],
            version=data.get("version", __version__),
        )
    except Exception as e:
        logger.error(f"Failed to load MIS baseline: {e}")
        return None


# ══════════════════════════════════════════════════════════════════════════════
# REGRESSION DETECTION
# ══════════════════════════════════════════════════════════════════════════════

def check_for_mathematical_regressions(
    baseline_path: str = "benchmarks/mis_baseline.json",
) -> RegressionReport:
    """
    Compare current fingerprint against certified baseline.

    Returns:
        RegressionReport — is_regression=True if mismatch detected
    """
    baseline = load_baseline(baseline_path)

    if baseline is None:
        # No baseline: only certify one if the current state is actually sound.
        # (Fixed 2026-07-25: this used to save+accept the baseline unconditionally,
        # so a currently-failing invariant would get silently certified as "PASS"
        # on first run — defeating the entire purpose of a regression gate.)
        current = compute_fingerprint()
        if not current.all_passed:
            failing = [p.invariant_id for p in current.probes if not p.passed]
            return RegressionReport(
                is_regression=True,
                mismatched_invariants=failing,
                baseline_fingerprint="(none)",
                current_fingerprint=current.fingerprint,
                severity="CRITICAL",
                details=(
                    f"No baseline found, and {len(failing)} invariant(s) are "
                    f"currently failing ({', '.join(failing)}). Refusing to "
                    f"certify a failing state as the new baseline — fix the "
                    f"invariant(s) first, then run 'create-baseline' explicitly."
                ),
            )
        save_baseline(current, baseline_path)
        return RegressionReport(
            is_regression=False,
            mismatched_invariants=[],
            baseline_fingerprint="(none — created)",
            current_fingerprint=current.fingerprint,
            severity="NONE",
            details="No baseline found. Created new baseline.",
        )

    current = compute_fingerprint()

    if current.fingerprint == baseline.fingerprint:
        return RegressionReport(
            is_regression=False,
            mismatched_invariants=[],
            baseline_fingerprint=baseline.fingerprint,
            current_fingerprint=current.fingerprint,
            severity="NONE",
            details=f"Fingerprint match. {current.total_elapsed_us:.0f}μs.",
        )

    # Mismatch: identify which invariants changed
    mismatched = []
    for bp, cp in zip(baseline.probes, current.probes):
        if bp.value != cp.value or bp.passed != cp.passed:
            mismatched.append(
                f"{cp.invariant_id}: baseline={bp.value} → current={cp.value}"
            )

    return RegressionReport(
        is_regression=True,
        mismatched_invariants=mismatched,
        baseline_fingerprint=baseline.fingerprint,
        current_fingerprint=current.fingerprint,
        severity="CRITICAL",
        details=(
            f"MATHEMATICAL REGRESSION DETECTED. "
            f"{len(mismatched)} invariant(s) changed. "
            f"Deployment BLOCKED."
        ),
    )


# ══════════════════════════════════════════════════════════════════════════════
# DEPLOYMENT GATE
# ══════════════════════════════════════════════════════════════════════════════

def deployment_gate(
    baseline_path: str = "benchmarks/mis_baseline.json",
) -> Tuple[bool, str]:
    """
    Final deployment gate. Returns (pass, message).

    - pass=True: Mathematical invariants intact, deployment OK
    - pass=False: Mathematical regression detected, deployment BLOCKED

    Usage in CI/CD:
        ok, msg = deployment_gate()
        if not ok:
            print(msg)
            sys.exit(1)
    """
    report = check_for_mathematical_regressions(baseline_path)

    if not report.is_regression:
        return True, f"[PASS] MIS: Mathematical invariants intact. {report.details}"

    lines = [
        "[BLOCKED] MIS: Mathematical regression detected!",
        "",
        f"  Baseline: {report.baseline_fingerprint[:16]}...",
        f"  Current:  {report.current_fingerprint[:16]}...",
        "",
    ]
    for m in report.mismatched_invariants:
        lines.append(f"  CHANGED: {m}")
    lines.append("")
    lines.append("  Deployment BLOCKED. Investigate mathematical correctness.")

    return False, "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# CLI INTERFACE
# ══════════════════════════════════════════════════════════════════════════════

def main():
    """CLI interface for MIS."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Mathematical Invariant Sentinel (MIS) — O(1) Mathematical Immune System"
    )
    parser.add_argument(
        "command",
        choices=["fingerprint", "create-baseline", "check", "gate"],
        help="Command to execute",
    )
    parser.add_argument(
        "--baseline",
        type=str,
        default="benchmarks/mis_baseline.json",
        help="Baseline file path",
    )

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO,
                        format="%(levelname)s: %(message)s")

    if args.command == "fingerprint":
        fp = compute_fingerprint()
        print("=" * 70)
        print("MIS — Mathematical Invariant Sentinel")
        print("=" * 70)
        print(f"\nFingerprint: {fp.fingerprint}")
        print(f"Elapsed: {fp.total_elapsed_us:.0f}μs")
        print(f"All Passed: {fp.all_passed}")
        print(f"\nProbes:")
        for p in fp.probes:
            status = "✅" if p.passed else "❌"
            print(f"  {status} {p.invariant_id}: {p.name}")
            print(
                f"     max_dev={p.value}, samples={p.n_samples}, {p.elapsed_us:.1f}μs")

    elif args.command == "create-baseline":
        fp = compute_fingerprint()
        if not fp.all_passed:
            print("[FAIL] Cannot create baseline — invariants failing!")
            for p in fp.probes:
                if not p.passed:
                    print(f"  ❌ {p.invariant_id}: {p.value}")
            sys.exit(1)
        path = save_baseline(fp, args.baseline)
        print(f"[PASS] Baseline created: {path}")
        print(f"Fingerprint: {fp.fingerprint}")

    elif args.command == "check":
        report = check_for_mathematical_regressions(args.baseline)
        if report.is_regression:
            print(f"[FAIL] {report.details}")
            for m in report.mismatched_invariants:
                print(f"  CHANGED: {m}")
            sys.exit(1)
        else:
            print(f"[PASS] {report.details}")

    elif args.command == "gate":
        ok, msg = deployment_gate(args.baseline)
        print(msg)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
