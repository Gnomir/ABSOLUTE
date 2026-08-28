"""
verify_pharma_amplitude_identity.py — arbitrary-precision Decimal testing tool
for the O(1) amplitude oracle behind pharma screening (api/routes/pharma_discovery.py).

Партнер (28.08.2026): "спробуємо застосувати бібліотеку довільної точки
десимал, як тестовий інструмент, створимо тотожність" — this script builds
and checks that identity directly, for the exact qubit values pharma
screening actually uses (see pharma_discovery.py's DiscoveryResult
docstring, 2026-08-12 note: qubits defaults to 1023, with amp(1)=0.7071,
amp(3)=0.972, amp(10)=0.9997, amp(1023)=1.0 already spot-checked there).

THE IDENTITY (docs/ARCHITECTURE.md): sin²((2k+1)θ) = cos²(2εθ)
  θ     = Grover rotation angle,      sin(θ) = sqrt(M / 2^N)
  k     = round(π/(4θ) - 0.5)         optimal iteration count
  ε     = k - (π/(4θ) - 0.5)          rounding overshoot, ∈ [-0.5, 0.5]

The production code (core/utils/grover_math.py::compute_amplitude_stable)
computes ONLY the right-hand side (cos² of a tiny angle) specifically to
avoid catastrophic cancellation in the left-hand side (sin² of a huge
angle, (2k+1)θ ≈ π/2, computed from a k that can have hundreds of decimal
digits for large N). This script is the first place in the codebase that
independently computes BOTH sides at matching arbitrary precision and
checks they actually agree — existing Decimal tests (test_bigdecimal_
consistency.py) only check that cos²(2εθ) computed via 3 different code
paths (Rust/Python fallback/omega_core_native_fallback) agree with EACH
OTHER, never against the original sin²((2k+1)θ) form the identity claims
to equal.

Independence discipline: every Decimal primitive below (sin, cos, arcsin,
pi) is implemented fresh in this file via Taylor series / Newton's method,
NOT imported from core/amplitude_engine.py::AmplitudeEngine._decimal_cos —
reusing the code under test would make this a tautology, not a check.

Run:
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/verify_pharma_amplitude_identity.py
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from decimal import Decimal, getcontext, ROUND_HALF_EVEN
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("TEST_MODE", "true")  # avoid competing WASM pre-warm (docs/ARCHITECTURE.md)

from api.routes._engine_shared import _amplitude  # noqa: E402
from core.math_bridge import F64_DECIMAL_TOLERANCE  # noqa: E402
from core.amplitude_engine import AmplitudeEngine  # noqa: E402


# ── Independent Decimal primitives (Taylor series / Newton's method) ────────

def _dec_pi(prec: int) -> Decimal:
    """π via Machin's formula: π = 16·arctan(1/5) - 4·arctan(1/239)."""
    getcontext().prec = prec + 15

    def _arctan(x: Decimal) -> Decimal:
        x2 = x * x
        term = x
        total = x
        n = 1
        while True:
            term *= -x2
            n += 2
            delta = term / n
            total += delta
            if abs(delta) < Decimal(10) ** (-(prec + 10)):
                break
        return total

    pi = 16 * _arctan(Decimal(1) / 5) - 4 * _arctan(Decimal(1) / 239)
    return +pi


def _dec_sin(x: Decimal, prec: int) -> Decimal:
    """sin(x) via Taylor series: x - x^3/3! + x^5/5! - ..."""
    getcontext().prec = prec + 15
    term = x
    total = x
    x2 = x * x
    n = 1
    while True:
        term *= -x2 / ((n + 1) * (n + 2))
        total += term
        n += 2
        if abs(term) < Decimal(10) ** (-(prec + 10)):
            break
    return +total


def _dec_cos(x: Decimal, prec: int) -> Decimal:
    """cos(x) via Taylor series: 1 - x^2/2! + x^4/4! - ..."""
    getcontext().prec = prec + 15
    term = Decimal(1)
    total = Decimal(1)
    x2 = x * x
    n = 0
    while True:
        term *= -x2 / ((n + 1) * (n + 2))
        total += term
        n += 2
        if abs(term) < Decimal(10) ** (-(prec + 10)):
            break
    return +total


def _dec_arcsin(s: Decimal, prec: int) -> Decimal:
    """
    arcsin(s) via Newton's method on f(theta) = sin(theta) - s,
    theta_{n+1} = theta_n - (sin(theta_n) - s) / cos(theta_n).
    Seeded from the float64 asin (good to ~15 digits) then refined to
    full Decimal precision — independent of AmplitudeEngine's own
    float-seeded-then-never-refined Regime I shortcut (see FINDING below).
    """
    getcontext().prec = prec + 15
    theta = Decimal(repr(math.asin(min(1.0, max(-1.0, float(s))))))
    for _ in range(6):  # quadratic convergence: 6 iters is overkill even for prec~1200
        theta = theta - (_dec_sin(theta, prec) - s) / _dec_cos(theta, prec)
    return +theta


# ── Mirror of core/utils/grover_math.py, at Decimal precision ───────────────

class IdentityResult(NamedTuple):
    n_qubits: int
    regime: str
    prec_digits: int
    theta: str
    k_star: int
    epsilon: str
    p_cos_2eps_theta: str      # production formula (stable form)
    p_sin_2k1_theta: str       # naive form the identity claims equals it
    identity_abs_diff: str
    identity_holds: bool
    live_engine: str
    live_probability: float
    live_vs_decimal_abs_diff: float
    live_matches_decimal: bool
    claimed_precision_digits_matched: int


def verify_identity_at(n_qubits: int) -> IdentityResult:
    # k has roughly (n_qubits/2)*log10(2) ≈ 0.15*n_qubits decimal digits;
    # (2k+1)*theta needs that many digits of headroom just to represent k
    # exactly, on top of the requested working precision.
    prec = max(60, n_qubits + 80)
    getcontext().prec = prec + 20

    if n_qubits <= 53:
        regime = "regime_I_exact_arcsin"
        r = Decimal(1) / (Decimal(2) ** n_qubits)
        theta = _dec_arcsin(r.sqrt(), prec)
    elif n_qubits <= 1023:
        regime = "regime_II_log_scale"
        ln2 = Decimal(2).ln()
        theta = (Decimal("-0.5") * Decimal(n_qubits) * ln2).exp()
    else:
        raise ValueError("Regime III (N>1023) returns P=1.0 by convention, no identity to check here")

    pi = _dec_pi(prec)
    k_raw = pi / (4 * theta) - Decimal("0.5")
    k_star = int(k_raw.to_integral_value(rounding=ROUND_HALF_EVEN))

    eps = Decimal(k_star) - k_raw
    if eps < Decimal("-0.5"):
        eps = Decimal("-0.5")
    elif eps > Decimal("0.5"):
        eps = Decimal("0.5")

    phase_small = 2 * eps * theta
    p_cos = _dec_cos(phase_small, prec) ** 2

    phase_big = (2 * k_star + 1) * theta
    p_sin = _dec_sin(phase_big, prec) ** 2

    diff = abs(p_cos - p_sin)
    # Loose-but-meaningful bar: identity should hold far beyond f64 precision.
    identity_holds = diff < Decimal(10) ** (-(min(prec, 100) - 10))

    # _amplitude() returns `prob` directly as P (see its docstring:
    # "Returns: (probability, x_amplitude, y_amplitude, engine_label)") —
    # this IS the same quantity as p_cos/p_sin, no need to re-derive from x/y.
    live_p, _live_x, _live_y, live_engine = _amplitude(n_qubits)
    live_delta = float(abs(Decimal(repr(live_p)) - p_cos))
    live_matches = live_delta < F64_DECIMAL_TOLERANCE

    # Does the codebase's OWN "arbitrary precision" fallback
    # (AmplitudeEngine._fallback_high_precision, claimed via its `precision`
    # param) actually deliver that many correct digits, checked against this
    # script's independently-derived p_cos? For Regime I it seeds theta from
    # a single float64 math.asin() call and never refines it in Decimal
    # space — so its output can equal the float64 answer to ~15-17 digits
    # and then silently diverge, despite the string having 50 digits.
    # Numeric comparison, not string-prefix comparison: existing_str can be
    # "1.0000...0" while p_cos is "0.99999...9" (same value at 500+ digit
    # precision, different textual representation) — a naive character walk
    # would misreport that as a total mismatch.
    claimed_prec = 50
    existing_str = AmplitudeEngine._fallback_high_precision(n_qubits, claimed_prec)
    existing_dec = Decimal(existing_str)
    prec_diff = abs(existing_dec - p_cos)
    if prec_diff == 0:
        claimed_precision_digits_matched = claimed_prec
    else:
        claimed_precision_digits_matched = max(0, min(claimed_prec, int(-prec_diff.log10())))

    return IdentityResult(
        n_qubits=n_qubits,
        regime=regime,
        prec_digits=prec,
        theta=str(theta)[:40],
        k_star=k_star,
        epsilon=str(eps)[:25],
        p_cos_2eps_theta=str(p_cos)[:45],
        p_sin_2k1_theta=str(p_sin)[:45],
        identity_abs_diff=str(diff),
        identity_holds=identity_holds,
        live_engine=live_engine,
        live_probability=live_p,
        live_vs_decimal_abs_diff=live_delta,
        live_matches_decimal=live_matches,
        claimed_precision_digits_matched=claimed_precision_digits_matched,
    )


# Real screening-relevant N: 1/3/10 are the spot-checked values in
# pharma_discovery.py's DiscoveryResult docstring; 53/54 is the Regime I/II
# boundary; 106/107 is the Mantissa Horizon boundary (docs/ARCHITECTURE.md);
# 1023 is DiscoveryRequest.qubits' actual default AND the benchmark
# endpoint's hardcoded value (pharma_discovery.py lines 1193/1210).
SCREENING_QUBIT_VALUES = [1, 3, 10, 53, 54, 100, 106, 107, 500, 1023]


def main() -> None:
    print("=" * 100)
    print("PHARMA AMPLITUDE IDENTITY VERIFICATION — sin²((2k+1)θ) ?= cos²(2εθ)")
    print("Independent Decimal implementation (own Taylor sin/cos/arcsin/pi), not core/amplitude_engine.py")
    print("=" * 100)

    results = []
    t0 = time.perf_counter()
    for n in SCREENING_QUBIT_VALUES:
        r = verify_identity_at(n)
        results.append(r)
        ident_mark = "OK" if r.identity_holds else "FAIL"
        live_mark = "OK" if r.live_matches_decimal else "FAIL"
        precmark = "OK" if r.claimed_precision_digits_matched >= 49 else "SHORT"
        print(
            f"N={n:>5}  [{r.regime:<22}]  prec={r.prec_digits:>5}d  "
            f"identity[{ident_mark}] diff={r.identity_abs_diff[:12]:<12}  "
            f"live[{live_mark}] engine={r.live_engine:<28} "
            f"P_live={r.live_probability:.15f}  delta={r.live_vs_decimal_abs_diff:.2e}  "
            f"fallback_50digit_claim[{precmark}]={r.claimed_precision_digits_matched}/50"
        )
    elapsed = time.perf_counter() - t0

    all_identity_ok = all(r.identity_holds for r in results)
    all_live_ok = all(r.live_matches_decimal for r in results)

    print("-" * 100)
    print(f"Elapsed: {elapsed:.2f}s over {len(results)} qubit values")
    print(f"Identity sin²((2k+1)θ) == cos²(2εθ) holds for ALL tested N: {all_identity_ok}")
    print(f"Live routed _amplitude() matches Decimal ground truth for ALL tested N: {all_live_ok}")
    short_regime_I = [r for r in results if r.regime == "regime_I_exact_arcsin" and r.claimed_precision_digits_matched < 49]
    if short_regime_I:
        ns = ", ".join(str(r.n_qubits) for r in short_regime_I)
        digits = ", ".join(str(r.claimed_precision_digits_matched) for r in short_regime_I)
        print(
            f"FINDING: AmplitudeEngine._fallback_high_precision(N, 50) claims 50-digit "
            f"precision but only matches this script's independent Decimal ground truth "
            f"for {digits} digits at N={ns} — Regime I (N<=53) seeds theta from a single "
            f"float64 math.asin() call, never refined in Decimal space. Not a production-"
            f"path bug (live _amplitude() above matches to float64 tolerance regardless), "
            f"but the 50-digit precision claim itself is false for N<=53."
        )

    out_path = Path(__file__).resolve().parent.parent / "experiments" / "pharma_amplitude_identity_result.json"
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(
        json.dumps(
            {
                "identity": "sin((2k+1)*theta)^2 == cos(2*eps*theta)^2",
                "context": "pharma_discovery.py O(1) amplitude oracle, independent Decimal cross-check",
                "elapsed_seconds": elapsed,
                "all_identity_holds": all_identity_ok,
                "all_live_matches_decimal": all_live_ok,
                "results": [r._asdict() for r in results],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Report written: {out_path}")

    if not all_identity_ok or not all_live_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
