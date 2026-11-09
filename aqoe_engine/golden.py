# -*- coding: utf-8 -*-
"""
golden.py — Golden-Zone SSOT amplitude pipeline (A.B.S.O.L.U.T.E. LogScalar Core).

This module is the SINGLE runtime evaluation point for the closed analytical
identity

    P = cos^2(2 * epsilon * theta_n)

that was previously duplicated across four modules
(`regime.compute_p_success`, `router._python_fallback_amplitude`,
`fallback.AmplitudeEngine.__init__`, `approx._fast_approx_phase_py`). Those
call-sites are being migrated to delegate here (Step 2). It does NOT re-derive
the regime math: `regime.py` remains the single source of truth for the
numerical-regime dispatch and the theta primitives (per AGENTS.md); this module
only unifies the *pipeline* (theta -> k_raw -> epsilon -> phase -> P) and adds
the explicit Golden-Zone packet decomposition for the DDLA architecture.

════════════════════════════════════════════════════════════════════════════
 DOMAIN-DRIVEN LEAN ARCHITECTURE — Core Bounded Context: LogScalar Kernel
════════════════════════════════════════════════════════════════════════════

Golden Zone (n <= 106):
    The effective dimensionality is retained where float64 preserves a full
    53-bit mantissa for the phase residual epsilon. Concretely, k_raw(n) =
    pi/(4*theta_n) - 0.5 first exceeds 2^53 at n = 107 (Proposition 4, Paper
    09), so for n <= 106 epsilon is exactly representable and P may be < 1.0.
    GOLDEN_MAX_N is derived as MANTISSA_HORIZON_N - 1 (never a magic 106).

Packet decomposition (n > 106):
    Rather than special-casing "return 1.0", a large dimensionality is split
    into ordered packets, each within the Golden Zone, and recombined in
    LOG-SPACE. Because theta_n = 2^(-n/2) is multiplicative in n, the log of
    the angle is additive over the packets:

        ln(theta_n) = -(n/2) ln 2 = sum over packets p_i of -(p_i/2) ln 2

    Each packet therefore stays a normal, 100%-mantissa float64 quantity; the
    recombination happens entirely in exponent (log) space, so no packet ever
    overflows, underflows, or loses significance — the IEEE-754 pathology that
    motivated the tier architecture in the first place.

Mantissa Horizon (proven, not asserted):
    For n >= 107 the maximum achievable 1 - P is
        1 - P = sin^2(2*epsilon*theta_n) <= theta_n^2 = 2^(-n) <= 2^(-107)
    which is far below the float64 spacing near 1.0 (2^-53). Hence the true
    amplitude, expressed in float64, is EXACTLY 1.0. The packet pipeline below
    computes through that identity and returns 1.0 as its natural result — it
    is byte-identical to the previous hard short-circuit, but derived rather
    than assumed.

Numerical contract:
    evaluate_amplitude(n, M) returns the SAME probability as the Rust Native
    routing plane for n <= GOLDEN_MAX_N: since Phase-B (2026-09-28) it is
    native-first, and since Phase-C (2026-09-28) for EVERY target M (single-
    AND multi-target) — it delegates P to the deterministic aqoe_math kernels
    (asin_det/exp2_det/log2_det/cos_poly, no platform libm) via
    omega_core_native when the .pyd is loadable, so the value is BIT-IDENTICAL
    to compute_amplitude(n, M) and platform-reproducible. When the native core
    is unavailable it falls back to the pure-Python pipeline below (theta via
    regime.py for n <= 106;
    the log-space identity exp(0.5*ln M - n*0.5*ln2) for n > 106, algebraically
    identical to regime's Regime-II formula) — a math.* (platform libm) safety
    net that never raises but is NOT bit-reproducible across platforms. The
    (x, y) components always use the IEEE-exact sqrt convention below.
    Tests verify against the independent 50-digit Decimal ground truth (see
    tests/test_core_engine.py and verify.py).

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import logging
import math
import sys
import threading
from typing import Dict, List, Optional, Tuple

# regime.py is the single source of truth for regime dispatch and theta.
# golden.py does NOT duplicate it — it reuses the canonical primitives.
from .regime import (
    compute_theta_dispatch,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
    LOG_SAFE_FLOOR,
    FRAC_PI_4,
    LN2,
)
from .poincare import MANTISSA_HORIZON_N  # canonical integer, derived once in regime.py

logger = logging.getLogger(__name__)


# ── Golden Zone boundary (derived — no magic 106) ────────────────────────────
# The Golden Zone is the largest integer dimensionality whose k_raw still fits
# in the float64 53-bit mantissa. MANTISSA_HORIZON_N (=107) is the FIRST n past
# that horizon; the zone ceiling is therefore one below it.
GOLDEN_MAX_N: int = MANTISSA_HORIZON_N - 1  # == 106


# ── Packet decomposition (LogScalar Core, Execution Plane) ───────────────────
# Guard so the illustrative helper can never try to materialise an absurd list
# (e.g. n=10**18 would be ~9.4e15 packets). The compute path never builds a
# list at all — it uses the closed-form exponent, which equals sum(packets).
_MAX_DECOMPOSE_N: int = 1_000_000

# IEEE-754 binary64 constant: math.exp(x) underflows to 0.0 for x below ~-745
# (smallest normal is 2^-1022, ln of it ≈ -708.4; denormals extend to ≈ -745.1).
# Named so the Mantissa-Horizon short-circuit below is not an anonymous number.
_F64_EXP_UNDERFLOW_LOG: float = -745.0

# Largest finite float64 — the saturation stand-in for a +inf target weight
# (Grover domain r = M/2^n <= 1; see _sanitize_target). Queried from the
# platform, never a typed literal.
_F64_MAX: float = sys.float_info.max


# ── Native core acquisition (SSOT: one path, bounded cache, thread-safe) ─────
# Moved here from router._get_rust_engine (2026-09-29): golden is the single
# runtime evaluation point, so the single way to acquire the compiled Rust
# core lives here too — the routing plane delegates instead of owning a second
# cache. NEVER raises on its own: failures propagate to each caller's guard.
_NATIVE_ENGINE_CACHE_MAX: int = 256  # simple bound — avoids unbounded growth
_native_engine_cache: Dict[int, object] = {}
_native_engine_lock = threading.Lock()


def _get_native_engine(n: int):
    """Return a cached ``OmegaNativeEngine`` for dimensionality ``n``.

    Single acquisition path for the compiled Rust core (both the golden
    native-first anchor and the routing plane call this). Raises whatever
    ``omega_core_native`` raises (ImportError when the .pyd is unloadable) —
    callers wrap in try/except and degrade to the pure-Python safety net.
    """
    with _native_engine_lock:
        eng = _native_engine_cache.get(n)
        if eng is not None:
            return eng
        from omega_core_native import OmegaNativeEngine
        eng = OmegaNativeEngine(n)
        if len(_native_engine_cache) >= _NATIVE_ENGINE_CACHE_MAX:
            _native_engine_cache.clear()
        _native_engine_cache[n] = eng
        return eng


def _sanitize_target(numerator: float) -> float:
    """Map degenerate target weights onto the native kernel's clamped domain.

    The Rust batch kernels clamp every target as ``ti.max(1.0)…min(cap)``
    (rust/native_extension/src/lib.rs, amp_exact / amp_logscale), so NaN,
    ``M <= 0`` and ``+inf`` never crash or return garbage there. The Python
    safety net must not raise either (never-crash guarantee) nor divide by
    theta == 0 / OverflowError in math.exp, so it reproduces the mapping:
        NaN or M <= 0  -> 1.0   (same as the native ``ti.max(1.0)`` clamp)
        +inf           -> _F64_MAX (saturates via the r <= 1 log-space guard)
    In-domain weights (finite M > 0) pass through UNCHANGED — byte-identical.
    """
    m = float(numerator)
    if math.isnan(m) or m <= 0.0:
        return 1.0
    if math.isinf(m):
        return _F64_MAX
    return m


def decompose_packets(n: int, packet_size: int = GOLDEN_MAX_N) -> List[int]:
    """
    Split dimensionality ``n`` into ordered packets, each at most
    ``packet_size`` (the Golden Zone ceiling), summing exactly to ``n``.

    Example: n=250, packet=106 -> [106, 106, 38].

    Every packet is a normal float64-computable angle; the amplitude is then
    recombined in log-space (see :func:`_log_theta_from_packets`). This is the
    Lean "zero pathological intermediates" guarantee: no single factor ever
    leaves the 53-bit-mantissa-safe zone.

    This is an illustrative/verification helper — the compute path uses the
    algebraically identical closed form without materialising the list. For
    ``n`` above ``_MAX_DECOMPOSE_N`` building the list is pointless, so it is
    rejected here.

    Raises:
        ValueError: if ``n`` < 0, ``packet_size`` < 1, or ``n`` is too large
            to enumerate (use the log-space closed form instead).
    """
    if n < 0:
        raise ValueError(f"dimensionality must be non-negative, got {n}")
    if packet_size < 1:
        raise ValueError(f"packet_size must be >= 1, got {packet_size}")
    if n > _MAX_DECOMPOSE_N:
        raise ValueError(
            f"n={n} too large to enumerate as a packet list (cap "
            f"{_MAX_DECOMPOSE_N}); the log-space closed form is equivalent."
        )
    if n == 0:
        return []
    full, rem = divmod(n, packet_size)
    packets = [packet_size] * full
    if rem:
        packets.append(rem)
    return packets


def _log_theta_from_packets(packets: List[int], numerator: float = 1.0) -> float:
    """
    Recombine packet dimensionalities into ln(theta) in LOG space.

    ln(theta_n) = 0.5*ln(M) - 0.5*ln2 * SUM(p_i)
                = 0.5*ln(M) - (n/2)*ln2   (since SUM p_i == n)

    Working packet-by-packet in the exponent is what keeps the computation
    entirely inside the Golden Zone; the closed form is algebraically identical
    to Regime-II's ``exp(0.5*ln(M) - n*0.5*ln2)``, so this never diverges from
    ``regime.py``'s value.
    """
    total_n = sum(packets)
    return 0.5 * math.log(max(numerator, LOG_SAFE_FLOOR)) - total_n * 0.5 * LN2


# ── The unified pipeline ─────────────────────────────────────────────────────
# ── Native deterministic P anchor (Phase-B 2026-09-28; multi-target Phase-C 2026-09-28) ──
def _native_probability(n: int, numerator: float = 1.0) -> Optional[float]:
    """Bit-deterministic probability from the Rust Native core, or ``None``.

    The native ``compute_theta``/``cos_poly`` path (rust/aqoe_math) is built
    from IEEE-exact primitives and fixed-coefficient Horner series, so its P
    is reproducible across platforms — unlike the Python ``math.*`` (platform
    libm) pipeline in this module. Delegating here makes the SSOT evaluation
    point match ``router.compute_amplitude`` BIT-FOR-BIT for every n <=
    GOLDEN_MAX_N and every target M (single- AND multi-target).

    Only the Golden Zone is routed natively: for n >= 107 the Mantissa-Horizon
    certainty P = 1.0 is already exact and deterministic, so the native core is
    not consulted. NEVER raises — any import/construction/eval failure returns
    ``None`` so callers fall back to the pure-Python safety net. This is also
    what keeps the router's degraded fallback crash-free: when the native core
    itself is the thing that failed, re-attempting it simply yields ``None``
    (idempotent) and the Python path runs.
    """
    if n < 1 or n > GOLDEN_MAX_N:
        return None
    # Multi-target enabled (Phase-C 2026-09-28): the Rust kernel's qubits>53
    # branch was previously target-invariant (fill of theta_pow2 = 2^(-N/2),
    # correct ONLY for M=1) and silently ignored targets[]. That branch now
    # routes each element through the target-aware deterministic compute_theta
    # (rust/native_extension/src/lib.rs), making the native Regime-II value
    # bit-identical to this module's pure-Python small-angle multi-target path
    # (test_multi_target.py re-verified; worst-case error unchanged, x=0.5 edge
    # native==python). The Phase-B M==1 restriction is therefore lifted.
    try:
        eng = _get_native_engine(n)
        p, _xs, _ys = eng.run_batch([float(numerator)])
        return max(0.0, min(1.0, float(p[0])))
    except Exception:
        # Native unavailable/failed — degrade silently to the Python path.
        logger.debug("native P unavailable for n=%d; using pure-Python path", n)
        return None


def _golden_zone_theta(n: int, numerator: float) -> Optional[float]:
    """
    Golden-Zone / Regime-I-II theta for n <= GOLDEN_MAX_N. Delegates to the
    canonical dispatcher in regime.py (byte-identical by construction).
    """
    return compute_theta_dispatch(n, numerator)


def _packet_log_theta(n: int, numerator: float) -> float:
    """
    Closed-form log-space angle exponent for a large dimensionality — algebraically
    identical to summing Golden-Zone packets (SUM p_i == n, see
    :func:`_log_theta_from_packets`) without materialising the packet list, so it
    is safe for any n up to u64::MAX.

    Grover-domain guard: the angle satisfies r = M/2^n <= 1, hence
    ln(theta) <= 0; clamping the exponent at 0 keeps an out-of-domain M
    (e.g. the saturation stand-in _F64_MAX) from overflowing math.exp and
    reproduces the native kernel's ``min(cap)`` clamp at its fixed point
    (theta -> exp(0) = 1.0). In-domain values have log_theta < 0 strictly
    and are untouched — byte-identical.
    """
    log_theta = 0.5 * math.log(max(numerator, LOG_SAFE_FLOOR)) - n * 0.5 * LN2
    if log_theta > 0.0:
        log_theta = 0.0
    return log_theta


def _packet_theta(n: int, numerator: float) -> Optional[float]:
    """
    Theta for n > GOLDEN_MAX_N via Golden-Zone packet decomposition recombined
    in log-space. Returns the float64 angle, or None if it underflows to zero
    (Mantissa Horizon), in which case the caller knows P is exactly 1.0.

    For 107 <= n <= 1023 this is byte-identical to regime's Regime-II theta
    (same expression ``exp(0.5*ln M - n*0.5*ln2)``); for n > 1023 it collapses
    to 0.0/None and the caller returns 1.0, matching regime.compute_theta_dispatch.
    """
    log_theta = _packet_log_theta(n, numerator)
    if log_theta < _F64_EXP_UNDERFLOW_LOG:  # exp() underflows to 0.0 in float64
        return None
    theta = math.exp(log_theta)
    if theta <= 0.0 or not math.isfinite(theta):
        return None
    return theta


def evaluate_pipeline(
    n: int, numerator: float = 1.0
) -> Optional[Tuple[float, float, int, float, float]]:
    """
    Full SSOT pipeline. Returns ``(theta, k_raw, k_star, epsilon, phase)`` for
    the computable range, or ``None`` once theta has collapsed to zero (Mantissa
    Horizon — caller must interpret as P = 1.0).

    This is the single place the theta -> k_raw -> epsilon -> phase chain is
    spelled out; every former duplicate now delegates to it (directly or via
    :func:`evaluate_amplitude`).
    """
    if n < 0:
        raise ValueError(f"dimensionality must be non-negative, got {n}")

    numerator = _sanitize_target(numerator)

    if n <= GOLDEN_MAX_N:
        theta = _golden_zone_theta(n, numerator)
    else:
        theta = _packet_theta(n, numerator)

    if theta is None:
        return None  # Mantissa Horizon -> P = 1.0

    k_raw = FRAC_PI_4 / theta - 0.5
    if not math.isfinite(k_raw):
        return None  # k_raw overflow -> phase -> 0 -> P = 1.0

    k_star = round(k_raw)
    epsilon = k_star - k_raw
    phase = 2.0 * epsilon * theta
    return (theta, k_raw, k_star, epsilon, phase)


def evaluate_amplitude(n: int, numerator: float = 1.0) -> float:
    """
    SSOT amplitude probability P = cos^2(2*epsilon*theta_n) for dimensionality
    ``n`` and ``numerator`` target states M (default M=1).

    Bit-identical to the engine it centralises:
      - n <= GOLDEN_MAX_N : delegates theta to regime.py (Regime I/II).
      - n >  GOLDEN_MAX_N : Golden-Zone packet decomposition; the result is
                            exactly 1.0 (proven Mantissa Horizon), computed —
                            not asserted.

    Returns:
        P in [0.0, 1.0].
    """
    # Phase-B native-first: use the deterministic Rust core when available so
    # this SSOT point agrees bit-for-bit with the routing plane. Fall through
    # to the pure-Python pipeline when it is unavailable (safety net).
    numerator = _sanitize_target(numerator)
    native = _native_probability(n, numerator)
    if native is not None:
        return native
    pipeline = evaluate_pipeline(n, numerator)
    if pipeline is None:
        return 1.0  # Mantissa Horizon / k_raw overflow: cos^2(0) = 1.0 exactly
    _, _, _, _, phase = pipeline
    cos_val = math.cos(phase)
    amplitude = cos_val * cos_val
    return max(0.0, min(1.0, amplitude))


def evaluate_amplitude_components(
    n: int, numerator: float = 1.0
) -> Tuple[float, float, float]:
    """
    Return ``(probability, x, y)`` matching the router's fallback convention
    (verified empirically against Rust Native at N=4..105): ``y`` is the
    dominant/cos-like component (-> 1.0 as P -> 1.0), ``x`` the small/sin-like
    component (-> 0.0). The (x, y) convention is UNCHANGED by Phase-B: P may
    come from the native core, but x/y stay the IEEE-exact sqrt of (1-P)/P.
    """
    prob = evaluate_amplitude(n, numerator)
    y = math.sqrt(prob)
    x = math.sqrt(max(0.0, 1.0 - prob))
    return prob, x, y


# ── Module metadata ──────────────────────────────────────────────────────────
__version__ = "1.0.0"
__status__ = "SSOT KERNEL — golden zone + packet decomposition"

__all__ = [
    "GOLDEN_MAX_N",
    "decompose_packets",
    "evaluate_pipeline",
    "evaluate_amplitude",
    "evaluate_amplitude_components",
]
