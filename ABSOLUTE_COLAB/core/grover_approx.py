"""
grover_approx.py — fast_approx_phase() + precision_report() for large N

INT-08: O(1) phase approximation safe for any N (N > 1023 uses log-scale).
Standalone pure-Python module — imports: math, struct, hashlib only.
No numpy. No Decimal. No ML libraries.

Rust path: tries omega_core_native.fast_approx_phase / py_precision_report
           first; falls back to pure Python if extension not compiled.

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

from core.utils.grover_math import (
    compute_grover_theta,
    compute_k_raw,
    compute_phase_deviation,
    compute_amplitude_stable,
    EXACT_THRESHOLD as MATH_EXACT_THRESHOLD,
)

# ── Constants ─────────────────────────────────────────────────────────────────

_F64_EPSILON = 2.220446049250313e-16   # IEEE 754 double machine epsilon
_LOG2 = math.log(2)
_PI_OVER_4 = math.pi / 4.0
_PI_OVER_2 = math.pi / 2.0

# Qubit thresholds (must match CLAUDE.md / _engine_shared.py)
_EXACT_THRESHOLD = 53          # above this: log-scale phase
_ROUNDING_THRESHOLD = 26          # float64 rounding risk starts here
_RUST_MAX_QUBITS = 1_023       # Rust Native Engine limit
_WASM_MAX_QUBITS = 5_000_000_000  # WASM Log-Scalar Engine limit

# log₂(P_fail) thresholds
# Above this N, k_raw > 2^53 so eps underflows to 0.0 in float64 → use -N bound
_LOG2_PFAIL_EXACT_LIMIT = 106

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

    # ── θ computation using centralized utility ──────────────────────────────
    theta = compute_grover_theta(n_qubits, numerator=target)

    if theta is None or theta <= 0.0 or not math.isfinite(theta):
        # θ underflow (N ≫ 1000): cos²(0) = 1.0 exactly
        return 1.0

    # ── P = cos²(2ε·θ) using centralized utilities ───────────────────────────
    k_raw = compute_k_raw(theta)

    if not math.isfinite(k_raw) or k_raw < 0.0:
        # θ so small that π/(4θ) overflows → amplitude = 1.0
        return 1.0

    k = round(k_raw)
    eps = k - k_raw          # overshoot ∈ [-0.5, 0.5]
    phase_dev = compute_phase_deviation(eps, theta)
    return compute_amplitude_stable(phase_dev)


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

    # For N > _LOG2_PFAIL_EXACT_LIMIT: k_raw > 2^53 → eps = 0 in float64 (wrong).
    # Use worst-case upper bound: P_fail ≤ 4·0.25·2^(-N) = 2^(-N)
    # → log₂(P_fail) ≤ -N
    if n_qubits > _LOG2_PFAIL_EXACT_LIMIT:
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
    Returns ε = k − k_raw ∈ [-0.5, 0.5] for N ≤ _LOG2_PFAIL_EXACT_LIMIT.
    Returns float('nan') for N > _LOG2_PFAIL_EXACT_LIMIT (indeterminate).
    """
    if n_qubits > _LOG2_PFAIL_EXACT_LIMIT or n_qubits <= 0:
        return float("nan")

    if n_qubits <= _EXACT_THRESHOLD:
        v_s = math.ldexp(1.0, n_qubits)
        r = max(0.0, min(1.0, target / v_s))
        if r <= 0.0:
            return 0.0
        theta = math.asin(math.sqrt(r))
    else:
        log_theta = 0.5 * math.log(max(target, 1e-300)) - \
            n_qubits * 0.5 * _LOG2
        theta = math.exp(log_theta)

    if theta <= 0.0 or not math.isfinite(theta):
        return 0.0

    k_raw = _PI_OVER_4 / theta - 0.5
    if not math.isfinite(k_raw):
        return float("nan")
    return round(k_raw) - k_raw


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
        engine                 — rust_native / wasm_log_tensor / wasm_unlimited_sovereign
        phase_method           — exact_asin / log_scale_f64 / wasm_log_tensor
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
                    value - recomputed) <= tol * 10
            except Exception:
                recomputed = float("nan")
                consistent = False
            result["recomputed_amplitude"] = recomputed
            result["phase_consistent"] = consistent

            # Add log2_pfail, k_star, eps_q31 (Phase 10-A extension)
            if "log2_pfail" not in result:
                result["log2_pfail"] = _fast_log2_pfail_py(n_qubits, 1.0)
            if "k_star" not in result or "eps_q31" not in result:
                eps_val = epsilon_from_n(n_qubits, 1.0)
                if math.isfinite(eps_val):
                    if n_qubits <= _EXACT_THRESHOLD:
                        _vs = math.ldexp(1.0, n_qubits)
                        _theta = math.asin(
                            math.sqrt(max(0.0, min(1.0, 1.0 / _vs))))
                    else:
                        _theta = math.exp(-n_qubits * 0.5 * _LOG2)
                    _k_raw = _PI_OVER_4 / _theta - 0.5 if _theta > 0 else 0.0
                    result["k_star"] = int(
                        round(_k_raw)) if math.isfinite(_k_raw) else 0
                    result["eps_q31"] = int(round(eps_val * (2 ** 31)))
                else:
                    result["k_star"] = 0
                    result["eps_q31"] = 0

            return result
        except Exception:
            pass
    return _precision_report_py(value, n_qubits)


def _precision_report_py(value: float, n_qubits: int) -> Dict[str, Any]:
    # Engine selection
    if n_qubits <= _RUST_MAX_QUBITS:
        engine = "rust_native"
    elif n_qubits <= _WASM_MAX_QUBITS:
        engine = "wasm_log_tensor"
    else:
        engine = "wasm_unlimited_sovereign"

    # Phase method
    if n_qubits <= _EXACT_THRESHOLD:
        phase_method = "exact_asin"
    elif n_qubits <= _RUST_MAX_QUBITS:
        phase_method = "log_scale_f64"
    else:
        phase_method = "wasm_log_tensor"

    has_rounding_risk = n_qubits >= _ROUNDING_THRESHOLD
    overflow_risk = n_qubits > _RUST_MAX_QUBITS

    # Precision tier + tolerance
    if n_qubits <= _ROUNDING_THRESHOLD:
        tier, eff_digits, tol = "exact",  15, _TOL_EXACT
    elif n_qubits <= _EXACT_THRESHOLD:
        tier, eff_digits, tol = "high",   12, _TOL_HIGH
    elif n_qubits <= _RUST_MAX_QUBITS:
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
        scale = max(1.0, n_qubits / _EXACT_THRESHOLD)
        rel_err = _F64_EPSILON * scale
        abs_err = rel_err * abs(value) if abs(value) > 0 else rel_err
        value_repr = repr(value)
        ieee754_hex = float.hex(value)

    # Cross-check with recomputed amplitude
    try:
        recomputed = _fast_approx_phase_py(n_qubits, 1.0)
        if math.isfinite(value):
            consistent = abs(value - recomputed) <= tol * 10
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
    try:
        eps_val = epsilon_from_n(n_qubits, 1.0)
        if math.isfinite(eps_val):
            # θ computation (same as _fast_approx_phase_py)
            if n_qubits <= _EXACT_THRESHOLD:
                _vs = math.ldexp(1.0, n_qubits)
                _theta = math.asin(math.sqrt(max(0.0, min(1.0, 1.0 / _vs))))
            else:
                _lt = -n_qubits * 0.5 * _LOG2
                _theta = math.exp(_lt)
            _k_raw = _PI_OVER_4 / _theta - 0.5 if _theta > 0 else 0.0
            k_star = int(round(_k_raw)) if math.isfinite(_k_raw) else 0
            eps_q31 = int(round(eps_val * (2 ** 31)))
        else:
            k_star = 0
            eps_q31 = 0
    except Exception:
        k_star = 0
        eps_q31 = 0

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
        "k_star":                    k_star,
        "eps_q31":                   eps_q31,
        "_source":                   "python",
    }
