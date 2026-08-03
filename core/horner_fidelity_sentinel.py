# -*- coding: utf-8 -*-
"""
Horner Polynomial Fidelity Sentinel — Coefficient Integrity Protection
═══════════════════════════════════════════════════════════════════════════

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Co-Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-15
Status: PRODUCTION READY

PURPOSE:
    Protect the 7-term Horner minimax polynomial coefficients that
    define Regime I (EXACT) of the log-scalar architecture.

    These coefficients are the MATHEMATICAL INPUT to the entire
    amplitude computation for N ≤ 53. If someone changes even one
    coefficient, the EXACT regime produces wrong θ values, cascading
    into wrong P_success across the entire system.

THE POLYNOMIAL:
    f(x) = arcsin(√x)/√x ≈ a₀ + x·(a₁ + x·(a₂ + ... + x·a₆))

    Coefficients (exact rational from Taylor series):
        aₙ = C(2n,n) / (4ⁿ · (2n+1))

    a₀ = 1          = C(0,0)/(4⁰·1)
    a₁ = 1/6        = C(2,1)/(4¹·3)
    a₂ = 3/40       = C(4,2)/(4²·5)
    a₃ = 5/112      = C(6,3)/(4³·7)
    a₄ = 35/1152    = C(8,4)/(4⁴·9)
    a₅ = 63/2816    = C(10,5)/(4⁵·11)
    a₆ = 231/13312  = C(12,6)/(4⁶·13)

THREE-LAYER PROTECTION:
    1. Coefficient Fingerprint: SHA-256 of stored _HORNER_COEFFS
    2. Polynomial vs Truth: max|f_Horner(x) - arcsin(√x)/√x| over domain
    3. Rational Identity: verify aₙ = C(2n,n)/(4ⁿ·(2n+1)) exactly

DEFENSE LAYER:
    This is a NEW TYPE of sentinel — it protects mathematical INPUTS
    (polynomial coefficients), not outputs (like MIS I1-I7).

NO EXTERNAL DEPENDENCIES:
    Uses only: math, hashlib, json — stdlib only.
"""

import math
import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

__version__ = "1.0.0"
__author__ = "ORACLE — Co-Architect of A.B.S.O.L.U.T.E."
__co_author__ = "Inventor Mironov Mykhailo Viktorovych"
__date__ = "2026-07-15"
__status__ = "PRODUCTION READY"


# ══════════════════════════════════════════════════════════════════════════════
# RATIONAL COEFFICIENT DERIVATION
# ══════════════════════════════════════════════════════════════════════════════

def _binomial_coefficient(n: int, k: int) -> int:
    """Compute C(n, k) exactly using integer arithmetic."""
    if k < 0 or k > n:
        return 0
    if k == 0 or k == n:
        return 1
    k = min(k, n - k)
    result = 1
    for i in range(k):
        result = result * (n - i) // (i + 1)
    return result


def compute_exact_rational_coefficient(n: int) -> Tuple[int, int]:
    """
    Compute the exact rational coefficient aₙ = C(2n,n) / (4ⁿ · (2n+1)).

    Returns:
        (numerator, denominator) tuple
    """
    numerator = _binomial_coefficient(2 * n, n)
    denominator = (4 ** n) * (2 * n + 1)
    return (numerator, denominator)


def compute_exact_rational_float(n: int) -> float:
    """Compute exact rational coefficient as float64."""
    num, den = compute_exact_rational_coefficient(n)
    return num / den


# Canonical exact coefficients (Taylor series of arcsin(√x)/√x)
EXACT_RATIONAL_COEFFS = tuple(
    compute_exact_rational_float(n) for n in range(7)
)


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 1: COEFFICIENT FINGERPRINT
# ══════════════════════════════════════════════════════════════════════════════

def fingerprint_coefficients(coeffs: Tuple[float, ...] = None) -> str:
    """
    SHA-256 fingerprint of Horner polynomial coefficients.

    Hashes all 7 coefficients at full float64 precision.
    Any change in any coefficient → different fingerprint.

    Args:
        coeffs: Tuple of 7 float coefficients (default: from log_scalar_regime)

    Returns:
        64-character hex SHA-256 fingerprint
    """
    if coeffs is None:
        from core.log_scalar_regime import _HORNER_COEFFS
        coeffs = _HORNER_COEFFS

    # Deterministic payload: each coefficient at full repr precision
    parts = [f"a{i}={repr(c)}" for i, c in enumerate(coeffs)]
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_coefficient_identity(coeffs: Tuple[float, ...] = None) -> Dict:
    """
    Verify stored coefficients match exact rational derivation.

    Checks that each stored coefficient equals C(2n,n)/(4ⁿ·(2n+1)).

    Returns:
        Dict with per-coefficient verification results
    """
    if coeffs is None:
        from core.log_scalar_regime import _HORNER_COEFFS
        coeffs = _HORNER_COEFFS

    results = []
    all_match = True

    for n in range(7):
        stored = coeffs[n]
        exact = EXACT_RATIONAL_COEFFS[n]
        num, den = compute_exact_rational_coefficient(n)

        # Float comparison (should be exact since both computed same way)
        match = stored == exact
        # Relative error (should be 0 or < machine epsilon)
        rel_error = abs(stored - exact) / abs(exact) if exact != 0 else 0.0

        if not match:
            all_match = False

        results.append({
            "index": n,
            "stored": stored,
            "exact": exact,
            "rational": f"{num}/{den}",
            "match": match,
            "relative_error": rel_error,
        })

    return {
        "all_match": all_match,
        "coefficients": results,
        "n_coefficients": len(coeffs),
    }


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 2: POLYNOMIAL VS TRUTH
# ══════════════════════════════════════════════════════════════════════════════

def evaluate_horner(x: float, coeffs: Tuple[float, ...] = None) -> float:
    """
    Evaluate Horner polynomial: f(x) = a₀ + x·(a₁ + x·(a₂ + ...))

    Args:
        x: Input value
        coeffs: 7 coefficients (default: from log_scalar_regime)

    Returns:
        f(x) ≈ arcsin(√x)/√x
    """
    if coeffs is None:
        from core.log_scalar_regime import _HORNER_COEFFS
        coeffs = _HORNER_COEFFS

    a0, a1, a2, a3, a4, a5, a6 = coeffs
    return a0 + x * (a1 + x * (a2 + x * (a3 + x * (a4 + x * (a5 + x * a6)))))


def true_arcsin_sqrt_over_sqrt(x: float) -> float:
    """Compute arcsin(√x)/√x using math.asin (truth reference)."""
    if x <= 0:
        return 1.0
    sqrt_x = math.sqrt(x)
    return math.asin(sqrt_x) / sqrt_x


def verify_polynomial_accuracy(
    n_points: int = 1000,
    x_max: float = 0.5,
    coeffs: Tuple[float, ...] = None,
) -> Dict:
    """
    Verify Horner polynomial accuracy vs true arcsin across domain.

    Tests n_points uniformly spaced in [1e-16, x_max].

    Returns:
        Dict with max error, mean error, all-within-bound flag
    """
    if coeffs is None:
        from core.log_scalar_regime import _HORNER_COEFFS
        coeffs = _HORNER_COEFFS

    errors = []
    x_values = []

    for i in range(n_points):
        # Logarithmic spacing for better coverage near x=0
        if i == 0:
            x = 1e-16
        else:
            x = 10 ** (math.log10(1e-16) + i *
                       (math.log10(x_max) - math.log10(1e-16)) / n_points)

        horner_val = evaluate_horner(x, coeffs)
        truth_val = true_arcsin_sqrt_over_sqrt(x)

        if truth_val > 0:
            rel_error = abs(horner_val - truth_val) / truth_val
        else:
            rel_error = abs(horner_val - truth_val)

        errors.append(rel_error)
        x_values.append(x)

    max_error = max(errors)
    mean_error = sum(errors) / len(errors)

    # Error bound from theory: x⁷ · C(14,7)/(4⁷·15)
    theoretical_bound = (x_max ** 7) * \
        _binomial_coefficient(14, 7) / ((4 ** 7) * 15)

    return {
        "n_points": n_points,
        "x_range": (1e-16, x_max),
        "max_relative_error": max_error,
        "mean_relative_error": mean_error,
        "theoretical_bound_at_xmax": theoretical_bound,
        "within_bound": max_error < theoretical_bound * 10,  # Allow 10x margin
        "errors": errors,
        "x_values": x_values,
    }


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 3: RATIONAL IDENTITY VERIFICATION
# ══════════════════════════════════════════════════════════════════════════════

def verify_rational_identity() -> Dict:
    """
    Verify that the Taylor series formula aₙ = C(2n,n)/(4ⁿ·(2n+1))
    produces correct coefficients.

    This is a mathematical PROOF CHECK: the formula must produce
    the exact same values as stored in _HORNER_COEFFS.

    Returns:
        Dict with verification results
    """
    from core.log_scalar_regime import _HORNER_COEFFS

    results = []
    all_valid = True

    for n in range(7):
        num, den = compute_exact_rational_coefficient(n)
        stored = _HORNER_COEFFS[n]
        derived = num / den

        # These should be IDENTICAL (same computation path)
        identical = stored == derived

        if not identical:
            all_valid = False

        results.append({
            "n": n,
            "formula": f"C({2*n},{n})/(4^{n}·{2*n+1})",
            "numerator": num,
            "denominator": den,
            "derived_float": derived,
            "stored_float": stored,
            "identical": identical,
        })

    return {
        "all_valid": all_valid,
        "n_terms": 7,
        "formula": "aₙ = C(2n,n) / (4ⁿ · (2n+1))",
        "results": results,
    }


# ══════════════════════════════════════════════════════════════════════════════
# FULL FIDELITY CHECK
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class HornerFidelityReport:
    """Complete Horner polynomial fidelity report."""
    passed: bool
    fingerprint: str
    coefficients_match: bool
    polynomial_accurate: bool
    rational_identity_valid: bool
    max_error: float
    details: str


def check_horner_fidelity(
    baseline_path: str = "benchmarks/horner_baseline.json",
) -> HornerFidelityReport:
    """
    Full Horner polynomial fidelity check — all 3 layers.

    Args:
        baseline_path: Path to saved coefficient baseline

    Returns:
        HornerFidelityReport with pass/fail
    """
    # Layer 1: Coefficient fingerprint
    fp = fingerprint_coefficients()

    # Layer 2: Polynomial accuracy
    poly_result = verify_polynomial_accuracy()

    # Layer 3: Rational identity
    rational_result = verify_rational_identity()

    # Check against baseline
    violations = []
    bp = Path(baseline_path)
    if bp.exists():
        try:
            data = json.loads(bp.read_text(encoding="utf-8"))
            baseline_fp = data.get("fingerprint", "")
            if fp != baseline_fp:
                violations.append(
                    f"Coefficient fingerprint mismatch: "
                    f"baseline={baseline_fp[:16]}... current={fp[:16]}..."
                )
        except Exception as e:
            logger.warning(f"Failed to load Horner baseline: {e}")

    if not rational_result["all_valid"]:
        violations.append("Rational identity verification FAILED")

    if not poly_result["within_bound"]:
        violations.append(
            f"Polynomial error exceeds bound: "
            f"max={poly_result['max_relative_error']:.2e}, "
            f"bound={poly_result['theoretical_bound_at_xmax']:.2e}"
        )

    passed = len(violations) == 0

    return HornerFidelityReport(
        passed=passed,
        fingerprint=fp,
        coefficients_match=rational_result["all_valid"],
        polynomial_accurate=poly_result["within_bound"],
        rational_identity_valid=rational_result["all_valid"],
        max_error=poly_result["max_relative_error"],
        details=(
            f"Horner fidelity intact: fp={fp[:16]}..., "
            f"max_err={poly_result['max_relative_error']:.2e}"
            if passed else
            f"HORNER FIDELITY VIOLATION: {'; '.join(violations)}"
        ),
    )


def save_horner_baseline(
    path: str = "benchmarks/horner_baseline.json",
) -> str:
    """Save current Horner coefficients as certified baseline."""
    fp = fingerprint_coefficients()
    filepath = Path(path)
    filepath.parent.mkdir(parents=True, exist_ok=True)

    from core.log_scalar_regime import _HORNER_COEFFS

    data = {
        "fingerprint": fp,
        "version": __version__,
        "n_terms": len(_HORNER_COEFFS),
        "coefficients": list(_HORNER_COEFFS),
        "formula": "aₙ = C(2n,n) / (4ⁿ · (2n+1))",
        "description": (
            "7-term Horner minimax polynomial for arcsin(√x)/√x. "
            "Used in Regime I (EXACT, N ≤ 53) of log-scalar architecture."
        ),
    }
    filepath.write_text(json.dumps(data, indent=2), encoding="utf-8")
    logger.info(f"Horner baseline saved: {filepath}")
    return fp


# ══════════════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════════════

def main():
    """CLI interface for Horner Polynomial Fidelity Sentinel."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Horner Polynomial Fidelity Sentinel"
    )
    parser.add_argument(
        "command",
        choices=["check", "create-baseline", "fingerprint", "verify"],
        help="Command to execute",
    )
    parser.add_argument(
        "--baseline",
        type=str,
        default="benchmarks/horner_baseline.json",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO,
                        format="%(levelname)s: %(message)s")

    if args.command == "fingerprint":
        fp = fingerprint_coefficients()
        print(f"Horner Coefficient Fingerprint: {fp}")

    elif args.command == "verify":
        result = verify_rational_identity()
        if result["all_valid"]:
            print("[PASS] All 7 coefficients match rational derivation")
        else:
            print("[FAIL] Rational identity verification failed!")
            for r in result["results"]:
                if not r["identical"]:
                    print(
                        f"  a{r['n']}: stored={r['stored_float']}, derived={r['derived_float']}")
            sys.exit(1)

    elif args.command == "create-baseline":
        fp = save_horner_baseline(args.baseline)
        print(f"[PASS] Horner baseline created: {fp[:16]}...")

    elif args.command == "check":
        report = check_horner_fidelity(args.baseline)
        if report.passed:
            print(f"[PASS] {report.details}")
        else:
            print(f"[FAIL] {report.details}")
            sys.exit(1)


if __name__ == "__main__":
    main()
