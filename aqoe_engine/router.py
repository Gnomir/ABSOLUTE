"""
router.py — geometric engine routing (Poincaré Disk) for the AQOE amplitude engine.

Selects the execution engine via the Poincaré disk hyperbolic radius
R(N) = tanh(log2(N+1)/10) (Paper 09, §4.4). As of the LogScalar Core v2.0.1
DDLA pass the WASM Log-Scalar / WASM Unlimited Sovereign tiers are removed
from the routing plane: Rust Native serves the computational Golden Zone
(N < 107) and every N >= 107 collapses to the exact Mantissa-Horizon certainty
P = 1.0, with the pure-Python fallback guaranteed. (wasm_engine.py is retained
for direct/adapter use — only the routing through it was dropped.)

This is a deliberately minimal, ecosystem-independent extraction of the
routing logic that lives in api/routes/_engine_shared.py::_amplitude() in
the wider A.B.S.O.L.U.T.E. repository. Dropped on purpose: FastAPI request
objects, license-tier checks, Redis-backed circuit breakers, per-request
engine-override context vars — none of that belongs in a frozen, portable
math engine. Kept: the mathematical routing decision and the never-crash
fallback guarantee.

CORRECTNESS NOTE (HISTORICAL / reserved-tier audit trail): the WASM
Log-Scalar / WASM Unlimited Sovereign boundary (N=5,000,000,000 INCLUSIVE on
the log-tensor side; Paper 09 canonical u32/u64 parameter-width split) is NOT
part of the active routing plane as of v2.0.1 — it applies only to the reserved
wasm_engine.py bridge. It is documented here because the engine-dispatch
boundary that DID live in this file (the former independent
_MANTISSA_HORIZON_N=106 and the 5e9 exclusive comparison) was re-audited and
corrected on 2026-07-26 to match the source repo's same-day R(n)-unification
pass; the pure-Python fallback short-circuits to P=1.0 for qubits >= 107
(Mantissa Horizon) instead of computing with a meaningless placeholder theta.
The theta=None fix was carried over correctly from the source repository's
2026-07-24 commit 639ebdd. See README.md.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from .poincare import PoincareDiskMetric, MANTISSA_HORIZON_N as _MANTISSA_HORIZON_N
# SSOT amplitude pipeline (LogScalar Core): the theta -> k_raw -> epsilon ->
# cos^2(2*epsilon*theta) chain now lives in exactly one place, golden.py —
# including the single bounded native-core acquisition path (_get_native_engine).
from .golden import evaluate_amplitude_components, _get_native_engine

logger = logging.getLogger(__name__)

# ── Regime boundaries (Paper 09 §4.4, canonical) ────────────────────────────
# Named here as the qubit counts that define each Poincaré-radius threshold;
# the math-level regime constants (EXACT_THRESHOLD, MANTISSA_HORIZON_THRESHOLD,
# LOG_SCALE_THRESHOLD) live in regime.py — this module only needs the radius
# values derived from them for engine *selection*, not amplitude computation.
#
# CORRECTNESS FIX (2026-07-26): _MANTISSA_HORIZON_N was previously a SEPARATE
# hardcoded `= 106` here, independent of regime.py's own (correct) 107 —
# exactly the "two independently-hardcoded thresholds silently drift apart"
# failure mode audited and fixed in the source repo the same day. Now
# imported from poincare.py's single canonical MANTISSA_HORIZON_N (=107).
# LogScalar Core v2.0.1 (DDLA Step 3): the WASM Log-Scalar / WASM Unlimited
# Sovereign tiers are removed from the ROUTING plane. Every N >= 107 evaluates
# to the analytically exact Mantissa-Horizon limit P = 1.0 (Theorem 3, Paper
# 09) — in the LogScalar model the Golden-Zone packet decomposition collapses
# to the same float64 value (see golden.py) — so it is served by one
# deterministic certainty tier instead of dispatching to WASM. The
# wasm_engine.py module is retained for direct use (adapter diagnostics,
# standalone tests); compute_amplitude() simply never routes through it.
_metric = PoincareDiskMetric()
_R_RUST_ACCURACY = _metric.hyperbolic_radius(_MANTISSA_HORIZON_N)
# Raw-integer form of the SAME Rust-native/Mantissa-Horizon boundary. R(N) is
# strictly increasing and `_R_RUST_ACCURACY = R(MANTISSA_HORIZON_N)`, so
# `R(N) < _R_RUST_ACCURACY`  <=>  `N < MANTISSA_HORIZON_N` for every integer N.
# The two dispatch paths below are therefore provably equivalent in RESULT;
# they differ only in whether the Poincare hyperbolic-radius transcendental is
# evaluated. See `dispatch_engine` (in-kernel §1.2 Poincare-module switch).
_N_RUST_ACCURACY = _MANTISSA_HORIZON_N


@dataclass(frozen=True)
class AmplitudeResult:
    """Result of an amplitude computation: P = probability, (x, y) = amplitude components."""
    probability: float
    x: float
    y: float
    engine: str


def dispatch_engine(qubits: int, *, poincare_enabled: bool = True) -> str:
    """§1.2 in-kernel Poincare-module switch: pick the routing engine label.

    ``poincare_enabled=True`` (Logistics / default): classify by the Poincare
    disk hyperbolic radius ``R(N) = tanh(log2(N+1)/10)``.
    ``poincare_enabled=False`` (HFT / Zero-Bloat): classify by the raw integer
    Mantissa-Horizon threshold, *skipping the ``tanh``/``log2`` evaluation
    entirely* — the concrete latency win the requirements ask to force off.

    The returned label is IDENTICAL for both settings across all ``N`` (the
    radius is monotone, so ``R(N) < R(107)`` <=> ``N < 107``); only the work
    done to decide it differs. This makes the switch a genuine, compute-neutral
    control-plane guardrail, never a way to change an amplitude.
    """
    if poincare_enabled:
        R = _metric.hyperbolic_radius(qubits)
        return "rust_native" if R < _R_RUST_ACCURACY else "asymptotic_crossover"
    return "rust_native" if qubits < _N_RUST_ACCURACY else "asymptotic_crossover"


def engine_for_qubits(qubits: int, *, poincare_enabled: bool = True) -> str:
    """Return which engine label compute_amplitude() would use for `qubits`, without computing.

    LogScalar Core v2.0.1 (WASM routing removed): Rust Native serves the
    computational Golden Zone (N < 107); every N >= 107 collapses to the exact
    Mantissa-Horizon certainty P = 1.0, served by the asymptotic_crossover tier.
    """
    return dispatch_engine(qubits, poincare_enabled=poincare_enabled)


def _python_fallback_amplitude(qubits: int, target: float = 1.0) -> AmplitudeResult:
    """
    Guaranteed never-raising amplitude computation. Since Phase-B (2026-09-28)
    the golden pipeline it delegates to is native-first: when the compiled Rust
    core is loadable it returns the bit-deterministic native P, and this
    pure-Python path is the last-resort safety net that still runs (never
    raises) when the native core is unavailable — e.g. precisely when it is the
    thing that just failed. The never-crash guarantee is unchanged.

    Regime III (qubits > 1023, theta is None): returns the analytically
    exact asymptotic limit P=1.0 (Theorem 3, Paper 09 — Mantissa Horizon).
    Never substitutes a placeholder theta — that was the root cause of the
    audited bug (silently returning P=0.0 for large qubits) in the source
    repository's api/routes/_engine_shared.py before commit 639ebdd.

    Regime I/II (qubits <= 1023): theta is a real, finite value for the
    WHOLE range per Theorem 1. Uses the numerically STABLE cos²(2εθ)
    identity (compute_k_raw + compute_phase_deviation + compute_amplitude_stable)
    rather than the direct sin((2k+1)θ) form.

    SECOND BUG FOUND AND FIXED (2026-07-26, during stress-testing this
    port): after fixing theta=None above, this function still called
    compute_optimal_iterations(theta) + compute_amplitude_direct(k, theta)
    — the DIRECT, numerically UNSTABLE path, explicitly documented in
    grover_math.py as "WARNING: Only use for N <= 53". For qubits in
    [107,1023], the true k_raw exceeds compute_optimal_iterations()'s
    1e17 overflow cap (by design, for a completely different reason: that
    cap exists to protect against genuine float64 overflow, not to signal
    "safe to truncate"), so k got silently replaced with a meaningless
    GROVER_ITERATIONS_CAP=1e9 placeholder, then fed into sin((2k+1)theta)
    — producing garbage probabilities like 1.22e-132 instead of 1.0
    (caught by test_fallback_mantissa_horizon_returns_one_not_zero[500]
    and [1023] once theta stopped being None for that range). Fixed by
    computing k_raw/epsilon directly (Python's round() handles arbitrarily
    large floats natively, no artificial cap needed) and using the same
    stable cos²(2εθ) formula regime.py itself uses.
    """
    # SSOT delegation (LogScalar Core, Step 2): the theta -> k_raw -> epsilon
    # -> cos^2(2*epsilon*theta) pipeline and the (x, y) component convention
    # now live in exactly one place — golden.py. This is byte-identical to the
    # former inline implementation (verified across n=1..999 and M!=1 targets);
    # the Mantissa-Horizon P=1.0 short-circuit and the sqrt-based (x, y)
    # convention (y dominant/cos-like -> 1.0, x small/sin-like -> 0.0) are
    # reproduced inside golden.evaluate_amplitude_components. See the audit
    # history in the docstring above.
    #
    # TARGET DEFECT FIX (2026-09-29): this call previously dropped `target`
    # and evaluated with the M=1 default — so a degraded (native-failed)
    # compute_amplitude(qubits, target=M) silently returned the single-target
    # probability while the healthy native path returned the M-target one.
    # Degenerate M (NaN/<=0/+inf) is mapped onto the native clamped domain by
    # golden._sanitize_target, keeping this function's never-raise guarantee.
    prob, x, y = evaluate_amplitude_components(qubits, float(target))
    return AmplitudeResult(prob, x, y, "python_fallback")


# ── Rust Native engine — acquisition delegated to golden.py (SSOT) ─────────
# The bounded, thread-safe engine cache moved to golden._get_native_engine
# (2026-09-29): golden is the single runtime evaluation point, so exactly one
# module owns how the compiled Rust core is acquired. The routing plane below
# just consumes it.


# ── compute_amplitude — LogScalar Core routing plane ─────────────────────


def compute_amplitude(qubits: int, target: float = 1.0, *, poincare_enabled: bool = True) -> AmplitudeResult:
    """
    Compute Grover amplitude P = cos^2(2*eps*theta) for `qubits`.

    LogScalar Core v2.0.1 routing (the WASM tiers are removed from the routing
    plane; wasm_engine.py is retained for direct/adapter use only):

        N < 107 (R < R(107))  -> Rust Native    (real Golden-Zone computation);
                                 on failure the guaranteed pure-Python fallback
        N >= 107              -> asymptotic_crossover: the analytically exact
                                 Mantissa-Horizon limit P = 1.0 (Theorem 3,
                                 Paper 09). In the LogScalar model this is the
                                 Golden-Zone packet decomposition collapsing to
                                 1.0 in float64 — see golden.py.

    Args:
        qubits: dimensionality parameter N (>= 1). Not physical qubits —
            a mathematical dimensionality parameter (see package README).
        target: search target weight M (default 1.0 = single target).
        poincare_enabled: §1.2 in-kernel Poincare-module switch. ``True``
            (default, Logistics) classifies via the hyperbolic radius; ``False``
            (HFT / Zero-Bloat) classifies via the raw integer threshold, skipping
            the ``tanh``/``log2`` call. The dispatched engine and the returned
            amplitude are IDENTICAL either way — see :func:`dispatch_engine`.
            The Control Plane drives this from a Blueprint's domain via
            ``domain_policy.resolve_poincare_enabled``.

    Returns:
        AmplitudeResult(probability, x, y, engine)
    """
    if qubits < 1:
        raise ValueError("qubits must be >= 1")

    if dispatch_engine(qubits, poincare_enabled=poincare_enabled) == "rust_native":
        try:
            eng = _get_native_engine(qubits)
            p, xs, ys = eng.run_batch([target])
            return AmplitudeResult(float(p[0]), float(xs[0]), float(ys[0]), "rust_native")
        except Exception as e:
            logger.warning(
                "Rust Native failed for qubits=%d: %s — Python fallback", qubits, e)
            return _python_fallback_amplitude(qubits, target)

    # N >= 107: Mantissa Horizon / Golden-Zone packet decomposition collapses to
    # the exact float64 limit P = 1.0. No WASM dispatch (routing plane is pure).
    return AmplitudeResult(1.0, 0.0, 1.0, "asymptotic_crossover")
