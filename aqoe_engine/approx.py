"""
grover_approx.py — fast_approx_phase() + precision_report() for large N

INT-08: O(1) phase approximation safe for any N (N > 1023 uses log-scale).
Standalone pure-Python module — imports: math, struct, hashlib only.
No numpy. No Decimal. No ML libraries.

Rust path: tries omega_core_native.fast_approx_phase / py_precision_report
           first; falls back to pure Python if extension not compiled.

Poincaré disk routing (LogScalar Core v2.0.1 — WASM removed from the routing plane):
  R(N) < R(107)   → Rust Native          (N <= 106, Golden Zone) — real computation
  R(N) >= R(107)  → asymptotic_crossover (N >= 107) — direct P=1.0 (Mantissa Horizon)
  Rust failure on N <= 106 → guaranteed pure-Python fallback (golden.py)

Measured throughput — authoritative & reproducible via `python benchmark.py`
(benchmark_results.json; Windows/AMD64, CPython 3.11.6, 12 cores):
  Rust Native, single scalar call (batch=1):     ~0.40M ops/sec (peak ~0.45M)
  Rust Native, batched run_batch (batch=10000):  ~178M ops/sec (peak ~192M)
  Python/golden certainty path (N >= 107):        ~1.2M ops/sec
NB: older "1.33B / 122M / 271M / 500M ops/sec" figures that appeared here came
from a separate cli_bench.rs Rust-side harness and were never reproducible
through this package — superseded by the measured numbers above.

Asymptotic Crossover (Mantissa Horizon N=107):
  For 107 ≤ N ≤ 1023, optimal Grover k > 2^53 (f64 mantissa capacity).
  Rust fast_pow2 + LUT produces Phase Aliasing — random angle with no
  Grover meaning.  The mathematically correct limit P=1.0 is returned
  directly, bypassing the aliasing computation. (N=106 is still Golden
  Zone — evaluated at full float64; its cos²(2εθ) rounds to exactly 1.0,
  byte-identical with golden.py / regime.py / the Rust kernels.)

Core formula: P = cos²(2ε·θ_N)
  where θ_N = arcsin(1/√2^N), k = round(π/(4θ) - 0.5), ε = k - k_raw

  This is the exact identity sin²((2k+1)θ) = cos²(2εθ), derived from the
  geometric fact that the Grover angle is π/2 + 2εθ.  Computing cos of the
  tiny deviation 2εθ avoids catastrophic cancellation when angle ≈ π/2.

Two computational regimes for θ_N:
  N ≤ 53:       exact   θ = asin(√(target / 2^N))  — full f64 precision
  N > 53:       log-scale θ = exp(0.5·ln(target) − N·ln2/2) — avoids overflow

  When θ underflows to 0 (N ≫ 1023), phase_dev → 0 and cos²(0) = 1.0
  exactly — the correct Mantissa Horizon limit, with no special-casing.

Used by:
  api/routes/synergy.py    — _run_amplitude_verification() payload
  core/math_bridge.py      — build_verify_request() enhanced metadata
  up-cli/src/spi_ring/ring.py — _build_ring_verify_payload() rounding_risk

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import math
import struct
from typing import Any, Dict, Optional

from .grover_math import (
    compute_grover_theta,
    compute_k_raw,
    compute_phase_deviation,
    EXACT_THRESHOLD as MATH_EXACT_THRESHOLD,
)
# SSOT amplitude pipeline (LogScalar Core): the theta -> k_raw -> epsilon ->
# cos^2(2*epsilon*theta) chain now lives in exactly one place, golden.py.
from .golden import (
    evaluate_amplitude as _golden_evaluate_amplitude,
    evaluate_pipeline as _golden_evaluate_pipeline,
    GOLDEN_MAX_N,
)
# Regime boundaries are IMPORTED from the regime.py SSOT — this module must
# never re-derive 53/107/1023/5e9 locally (the former local copies were a
# silent cross-language drift vector, removed in the 2026-09-28 audit pass).
from .regime import LOG_SCALE_THRESHOLD, MANTISSA_HORIZON_THRESHOLD
# Engine-selection SSOT: the Poincare router decides the tier (LogScalar Core
# v2.0.1 — WASM removed from the routing plane, so precision_report must not
# re-derive a divergent, now-stale engine heuristic).
from .router import engine_for_qubits

# ── Constants ─────────────────────────────────────────────────────────────────

_F64_EPSILON = 2.220446049250313e-16   # IEEE 754 double machine epsilon
# (former _LOG2 / _PI_OVER_4 local copies retired 2026-09-29 with the inline
#  theta -> k_raw re-derivations: the pipeline now reads FRAC_PI_4/LN2 from
#  the regime.py SSOT via golden.evaluate_pipeline.)

# Qubit thresholds are IMPORTED from the regime.py / golden.py SSOT:
#   EXACT 53   -> MATH_EXACT_THRESHOLD
#   Horizon 107 -> MANTISSA_HORIZON_THRESHOLD
#   Log cap 1023 -> LOG_SCALE_THRESHOLD
#   Golden 106  -> GOLDEN_MAX_N (derived there, never typed here)
# Only this module's own precision-report heuristic stays local:
_ROUNDING_THRESHOLD = 26          # float64 rounding risk starts here

# phase_consistent band = recommended_tolerance × this factor (INT-08).
_CONSISTENCY_BAND_FACTOR = 10

# Recommended tolerances by precision tier
_TOL_EXACT = 1e-9
_TOL_HIGH = 1e-9
_TOL_MEDIUM = 1e-6
_TOL_LOW = 1e-3


# ── Try Rust extension ────────────────────────────────────────────────────────

_rust_fast_approx_phase: Optional[Any] = None
_rust_precision_report:  Optional[Any] = None

try:
    import omega_core_native as _native
    _rust_fast_approx_phase = getattr(_native, "fast_approx_phase",  None)
    _rust_precision_report = getattr(_native, "py_precision_report", None)
except ImportError:
    pass


# ── fast_approx_phase ─────────────────────────────────────────────────────────

def fast_approx_phase(n_qubits: int, target: float = 1.0) -> float:
    """
    O(1) Grover amplitude for any N — numerically stable cos²(2ε·θ) formula.

    Uses the identity sin²((2k+1)θ) = cos²(2εθ) where ε = k − k_raw.
    Computing cos of the tiny angle 2εθ avoids catastrophic cancellation
    that arises when computing sin of the large angle (2k+1)θ ≈ π/2.

    Poincaré disk routing (Paper #9, §4.4):
      R(N) < 0.588579  → Rust Native SIMD        (N < 107)
      0.588579 ≤ R ≤ 0.761594 → Asymptotic Crossover (107 ≤ N ≤ 1023)
      R > 0.761594     → Python / WASM            (N > 1023)

    θ computation:
      N ≤ 53:  θ = asin(√(target / 2^N))      — exact f64
      N > 53:  θ = exp(0.5·ln(target) − N·ln2/2) — log-scale, overflow-safe
      θ → 0:  cos²(0) = 1.0 naturally (Mantissa Horizon limit, no if/else)

    Args:
        n_qubits: AQPU qubit dimensionality parameter (≥1)
        target:   search target weight (default 1.0 = single-target)

    Returns:
        Grover probability ∈ [0.0, 1.0]
    """
    # ── Asymptotic Crossover (Paper #9, §4.4, Mantissa Horizon) ──────────
    # For 107 ≤ N ≤ 1023: k_raw > 2^53 → ε underflows in float64 → P = 1.0
    # exactly. Returned directly (no nontrivial compute; ~1.2M ops/sec via the
    # Python path — see benchmark_results.json). N = 106 (GOLDEN_MAX_N) is NOT
    # short-circuited: it computes through golden/Rust and rounds to the same
    # 1.0 — boundary parity is pinned by tests (test_cross_engine_boundary_parity).
    if MANTISSA_HORIZON_THRESHOLD <= n_qubits <= LOG_SCALE_THRESHOLD:
        return 1.0

    if _rust_fast_approx_phase is not None:
        try:
            return float(_rust_fast_approx_phase(n_qubits, target))
        except Exception:
            pass
    return _fast_approx_phase_py(n_qubits, target)


_rust_fast_log2_pfail: Optional[Any] = None
try:
    if _rust_fast_approx_phase is not None:
        import omega_core_native as _native2
        _rust_fast_log2_pfail = getattr(_native2, "fast_log2_pfail", None)
except Exception:
    pass


def _fast_approx_phase_py(n_qubits: int, target: float = 1.0) -> float:
    if n_qubits <= 0:
        return 0.0
    if not math.isfinite(target):
        return 1.0 if target > 0 else 0.0
    if target <= 0.0:
        return 0.0

    # SSOT delegation (LogScalar Core, Step 2): the theta -> k_raw -> epsilon
    # -> cos^2 pipeline now lives in golden.py. The guards above (n<=0, and
    # non-finite / non-positive target) are preserved here; for the remaining
    # domain (n>=1, finite target>0) golden is byte-identical to the former
    # inline path (verified across n=1..999 for targets
    # {1.0, 0.5, 2.0, 3.0, 10.0, 0.25, 1e-3, 7.0}).
    return _golden_evaluate_amplitude(n_qubits, target)


# ── fast_log2_pfail ───────────────────────────────────────────────────────────

def fast_log2_pfail(n_qubits: int, target: float = 1.0) -> float:
    """
    log₂(P_fail) where P_fail = 1 − P_success = sin²(2εθ).

    Preserves full precision for any N as a float64 exponent — the key insight
    that eliminates BigDecimal/Level-3 and restores true O(1) by Turing.

    Regimes:
      N ≤ 106:  exact ε computable (k_raw < 2^53) → 2·log₂|sin(2εθ)|
      N > 106:  ε underflows in float64 → worst-case upper bound  −N
      N > 1023: Mantissa Horizon, P_fail ≤ 2^(-N)  → −N

    Returns:
        float  log₂(P_fail) ≤ 0.
        -inf   if P_fail = 0 (ε = 0, perfect iteration count).
        −N     worst-case upper bound when ε is indeterminate.
    """
    if _rust_fast_log2_pfail is not None:
        try:
            return float(_rust_fast_log2_pfail(n_qubits, target))
        except Exception:
            pass
    return _fast_log2_pfail_py(n_qubits, target)


def _fast_log2_pfail_py(n_qubits: int, target: float = 1.0) -> float:
    if n_qubits <= 0:
        return float("-inf")
    if not math.isfinite(target) or target <= 0.0:
        return float("-inf")

    # For N > GOLDEN_MAX_N: k_raw > 2^53 → eps = 0 in float64 (wrong).
    # Use worst-case upper bound: P_fail ≤ 4·0.25·2^(-N) = 2^(-N)
    # → log₂(P_fail) ≤ -N
    if n_qubits > GOLDEN_MAX_N:
        return float(-n_qubits)

    # ── θ computation (exact regime N ≤ 106) ─────────────────────────────────
    # Use centralized theta computation
    theta = compute_grover_theta(n_qubits, numerator=target)

    if theta is None or theta <= 0.0 or not math.isfinite(theta):
        return float("-inf")

    # Use centralized k_raw computation
    k_raw = compute_k_raw(theta)
    if not math.isfinite(k_raw) or k_raw < 0.0:
        # k_raw overflow → we are in the large-N regime, use -N bound
        return float(-n_qubits)

    k = round(k_raw)
    eps = k - k_raw          # ε ∈ [-0.5, 0.5]
    # Use centralized phase deviation computation
    phase_dev = compute_phase_deviation(eps, theta)

    if phase_dev == 0.0:
        # ε = 0: P_fail = sin²(0) = 0 exactly → log₂(0) = -∞
        return float("-inf")

    sin_val = math.sin(phase_dev)
    if sin_val == 0.0:
        return float("-inf")

    # log₂(P_fail) = log₂(sin²(2εθ)) = 2·log₂|sin(2εθ)|
    return 2.0 * math.log2(abs(sin_val))


def epsilon_from_n(n_qubits: int, target: float = 1.0) -> float:
    """
    Returns ε = k − k_raw ∈ [-0.5, 0.5] for N ≤ GOLDEN_MAX_N.
    Returns float('nan') for N > GOLDEN_MAX_N (indeterminate).

    SSOT delegation (2026-09-29): this used to re-derive theta -> k_raw ->
    round inline (one of four such copies in the codebase). The epsilon now
    comes straight from golden.evaluate_pipeline — the single place the chain
    is spelled out — so there is no second implementation left to drift.
    """
    if n_qubits > GOLDEN_MAX_N or n_qubits <= 0:
        return float("nan")
    pipeline = _golden_evaluate_pipeline(n_qubits, target)
    if pipeline is None:
        return float("nan")
    return pipeline[3]


# ── k_star / eps_q31 (shared by both precision_report planes) ───────────────

def _kstar_eps_q31(n_qubits: int) -> tuple:
    """k* and ε·2^31 read from the golden SSOT pipeline (0, 0 outside the
    determinate range N < 1 or N > GOLDEN_MAX_N).

    Both precision_report planes used to recompute theta -> k_raw a second
    time inline (even though epsilon_from_n had just done it); one pipeline
    call now feeds both fields — nothing left to drift apart.
    """
    if n_qubits < 1 or n_qubits > GOLDEN_MAX_N:
        return 0, 0
    pipeline = _golden_evaluate_pipeline(n_qubits, 1.0)
    if pipeline is None:
        return 0, 0
    _theta, _k_raw, k_star, epsilon, _phase = pipeline
    return int(k_star), int(round(epsilon * (2 ** 31)))


# ── precision_report ──────────────────────────────────────────────────────────

def precision_report(value: float, n_qubits: int) -> Dict[str, Any]:
    """
    Enhanced precision analysis for a given amplitude + qubit count.

    INT-08: Extends math_bridge.precision_report() with engine selection,
    phase computation method, effective decimal digits, error bounds,
    and precision tier. Used by holomisha bridge (INT-01) and UP CLI (INT-07).

    Args:
        value:    amplitude from A.B.S.O.L.U.T.E. computation
        n_qubits: qubit dimensionality parameter

    Returns:
        engine                 — rust_native / asymptotic_crossover (router SSOT)
        phase_method           — exact_asin / log_scale_f64 / mantissa_horizon
        effective_decimal_digits — realistic f64 precision at this N
        recommended_tolerance  — float, for Decimal boundary crossing
        has_rounding_risk      — bool (N ≥ ROUNDING_THRESHOLD = 26)
        overflow_risk          — bool (2^N overflows f64, N > 1023)
        absolute_error_bound   — worst-case |computed − true|
        relative_error         — scaled by f64 epsilon
        precision_tier         — "exact" / "high" / "medium" / "low"
        value_repr             — repr(value) canonical string
        ieee754_hex            — float.hex() for audit
        recomputed_amplitude   — fast_approx_phase(n_qubits) cross-check
        phase_consistent       — bool: |value − recomputed| ≤ tolerance × 10
    """
    if _rust_precision_report is not None:
        try:
            import json as _json
            result = _json.loads(_rust_precision_report(n_qubits, value))
            result["_source"] = "rust_native"

            # Fix ieee754_hex: Rust returns 0x… raw bits; tests expect float.hex() format
            if math.isfinite(value):
                result["ieee754_hex"] = float.hex(value)
                # Absolute error bound must be inf for non-finite values (handled below)
            else:
                result["absolute_error_bound"] = float("inf")
                result["relative_error"] = float("inf")
                result["value_repr"] = "NaN" if math.isnan(
                    value) else ("Inf" if value > 0 else "-Inf")
                result["ieee754_hex"] = "nan"

            # Add recomputed_amplitude + phase_consistent (not in Rust JSON)
            try:
                tol = result.get("recommended_tolerance", _TOL_MEDIUM)
                recomputed = _fast_approx_phase_py(n_qubits, 1.0)
                consistent = math.isfinite(value) and abs(
                    value - recomputed) <= tol * _CONSISTENCY_BAND_FACTOR
            except Exception:
                recomputed = float("nan")
                consistent = False
            result["recomputed_amplitude"] = recomputed
            result["phase_consistent"] = consistent

            # Add log2_pfail, k_star, eps_q31 (Phase 10-A extension)
            if "log2_pfail" not in result:
                result["log2_pfail"] = _fast_log2_pfail_py(n_qubits, 1.0)
            if "k_star" not in result or "eps_q31" not in result:
                result["k_star"], result["eps_q31"] = _kstar_eps_q31(n_qubits)

            return result
        except Exception:
            pass
    return _precision_report_py(value, n_qubits)


def _precision_report_py(value: float, n_qubits: int) -> Dict[str, Any]:
    # Engine selection — delegate to the SSOT router. LogScalar Core v2.0.1:
    # the wasm_log_tensor / wasm_unlimited_sovereign report tiers no longer
    # exist (WASM removed from the routing plane); N >= 107 is now the single
    # asymptotic_crossover certainty tier (P = 1.0).
    engine = engine_for_qubits(n_qubits)

    # Phase method
    if n_qubits <= MATH_EXACT_THRESHOLD:
        phase_method = "exact_asin"            # Regime I: exact asin (N <= 53)
    elif n_qubits <= GOLDEN_MAX_N:
        phase_method = "log_scale_f64"         # Regime II: Golden Zone log-scale
    else:
        phase_method = "mantissa_horizon"      # N >= 107: P = 1.0 certainty

    has_rounding_risk = n_qubits >= _ROUNDING_THRESHOLD
    overflow_risk = n_qubits > LOG_SCALE_THRESHOLD

    # Precision tier + tolerance
    if n_qubits <= _ROUNDING_THRESHOLD:
        tier, eff_digits, tol = "exact",  15, _TOL_EXACT
    elif n_qubits <= MATH_EXACT_THRESHOLD:
        tier, eff_digits, tol = "high",   12, _TOL_HIGH
    elif n_qubits <= LOG_SCALE_THRESHOLD:
        tier, eff_digits, tol = "medium",  9, _TOL_MEDIUM
    else:
        tier, eff_digits, tol = "low",     6, _TOL_LOW

    # Error bounds
    if not math.isfinite(value):
        abs_err = float("inf")
        rel_err = float("inf")
        value_repr = "NaN" if math.isnan(value) else (
            "Inf" if value > 0 else "-Inf")
        ieee754_hex = "nan"
    else:
        # Relative error grows with N as log-scale approximation degrades
        scale = max(1.0, n_qubits / MATH_EXACT_THRESHOLD)
        rel_err = _F64_EPSILON * scale
        abs_err = rel_err * abs(value) if abs(value) > 0 else rel_err
        value_repr = repr(value)
        ieee754_hex = float.hex(value)

    # Cross-check with recomputed amplitude
    try:
        recomputed = _fast_approx_phase_py(n_qubits, 1.0)
        if math.isfinite(value):
            consistent = abs(value - recomputed) <= tol * _CONSISTENCY_BAND_FACTOR
        else:
            consistent = False
    except Exception:
        recomputed = float("nan")
        consistent = False

    # log₂(P_fail) — exact for N≤106, upper-bound (-N) for larger N
    try:
        log2_pfail = _fast_log2_pfail_py(n_qubits, 1.0)
    except Exception:
        log2_pfail = float(-n_qubits)

    # k_star and eps_q31 for arch-independent verification (INT-08 extension)
    result_k_star, result_eps_q31 = _kstar_eps_q31(n_qubits)

    return {
        "n_qubits":                  n_qubits,
        "engine":                    engine,
        "phase_method":              phase_method,
        "effective_decimal_digits":  eff_digits,
        "recommended_tolerance":     tol,
        "has_rounding_risk":         has_rounding_risk,
        "overflow_risk":             overflow_risk,
        "absolute_error_bound":      abs_err,
        "relative_error":            rel_err,
        "precision_tier":            tier,
        "value_repr":                value_repr,
        "ieee754_hex":               ieee754_hex,
        "recomputed_amplitude":      recomputed,
        "phase_consistent":          consistent,
        "log2_pfail":                log2_pfail,
        "k_star":                    result_k_star,
        "eps_q31":                   result_eps_q31,
        "_source":                   "python",
    }
