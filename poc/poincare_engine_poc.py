"""
Poincaré Disk Engine — Geometric Engine Selection (Phase 10-F R&D)

⚠ NOTE: This file is a PROOF-OF-CONCEPT for Phase 10-F research.
  Production engine selection uses core/poincare_disk_metric.py which
  implements the correct logarithmic formula (see below).

PRODUCTION FORMULA (core/poincare_disk_metric.py, May 19 2026):
  R(N) = tanh(log₂(N+1) / log₂(1024))  — universal, no discontinuities
  Event horizon at N ≈ 805 trillion (R=0.9999)

THIS FILE's formula (exponential decay, research only):
  R(N) = 1 − e^{−N / C}    where C ≈ 1023 (Rust Native qubit ceiling)

  Problem with this formula: it saturates quickly.
  R(1023) = 1 − e^{−1} ≈ 0.632  (only 63% of disk used for entire Rust range)
  R(10000) ≈ 1 − e^{−9.77} ≈ 0.999943  (event horizon at N≈10K, too early)

  The logarithmic formula in poincare_disk_metric.py correctly places
  the event horizon at N≈805 trillion.

Zone mapping used in THIS FILE:
  R < 0.632   → "rust_native"    (N ≤ 1023,  Euclidean interior)
  R < 0.9999  → "wasm_log"       (N ≤ ~10K,  intermediate zone)
  R ≥ 0.9999  → "wasm_unlimited" (N > ~10K,  near boundary)
  R → 1.0     → log₂(P_fail)     (Mantissa Horizon = geometric disk boundary)

Quality metric:
  q(R) = 1 − R  — "distance to Mantissa Horizon"
  q = 1.0 → perfect precision (N=0, center of disk)
  q → 0.0 → at the boundary (N → ∞, float64 limit)

Hyperbolic distance in Poincaré disk:
  d(a, b) = acosh(1 + 2·|a−b|² / ((1−|a|²)·(1−|b|²)))

This is a proof-of-concept for Phase 10-F only. Do not use for production routing.
"""
from __future__ import annotations

import math
from typing import Literal

EngineLabel = Literal["rust_native", "wasm_log", "wasm_unlimited", "log2_pfail"]

# Scaling constant: Rust Native ceiling in qubits
_C: float = 1023.0

# Poincaré radius thresholds (pre-computed from N thresholds)
_R_RUST_MAX:      float = 1.0 - math.exp(-1_023.0 / _C)         # ≈ 0.6321
_R_WASM_LOG_MAX:  float = 1.0 - math.exp(-5_000_000_000.0 / _C) # ≈ 1.0 (effectively)
_R_MANTISSA_HORIZON: float = 0.9999                               # practical boundary


def poincare_radius(n: int, C: float = _C) -> float:
    """
    Map qubit count N to Poincaré disk radius R ∈ [0, 1).

    R(N) = 1 − exp(−N / C)

    Properties:
      R(0)    = 0.0  — center of disk (zero-dimensional, trivial)
      R(C)    ≈ 0.632 — e-folding point (Rust Native ceiling)
      R(∞)    → 1.0 — disk boundary (Mantissa Horizon)
    """
    if n <= 0:
        return 0.0
    val = 1.0 - math.exp(-n / C)
    return min(val, 1.0 - 1e-15)  # never reach exactly 1.0 in float64


def engine_from_radius(R: float) -> EngineLabel:
    """
    Select engine label from Poincaré disk radius.

    Geometrically: smaller R = closer to disk center = lower N = faster engine.
    """
    if R < 0.0 or R >= 1.0:
        raise ValueError(f"R must be in [0, 1), got {R}")
    if R < _R_RUST_MAX:
        return "rust_native"
    if R < _R_MANTISSA_HORIZON:
        return "wasm_log"
    return "wasm_unlimited"


def engine_from_n(n: int, C: float = _C) -> EngineLabel:
    """
    Poincaré-based engine selection for qubit count N.

    Equivalent to current if/else threshold routing, but derived from
    the hyperbolic geometry of the Grover state space.
    """
    R = poincare_radius(n, C)
    return engine_from_radius(R)


def quality_metric(R: float) -> float:
    """
    Quality metric q(R) = 1 − R ∈ (0, 1].

    Interpretation:
      q = 1.0  → R = 0, N = 0, perfect precision (trivial case)
      q ≈ 0.37 → R ≈ 0.63, N = C = 1023 (Rust Native e-folding point)
      q → 0.0  → R → 1, Mantissa Horizon (float64 limit)

    Can be interpreted as "distance from the Mantissa Horizon boundary"
    in the Poincaré disk metric sense.
    """
    if R < 0.0 or R >= 1.0:
        raise ValueError(f"R must be in [0, 1), got {R}")
    return 1.0 - R


def quality_from_n(n: int, C: float = _C) -> float:
    """Quality metric q ∈ (0, 1] directly from qubit count N."""
    return quality_metric(poincare_radius(n, C))


def hyperbolic_distance(R_a: float, R_b: float) -> float:
    """
    Poincaré disk distance between two radii (both on the real axis, θ=0).

    d(a, b) = acosh(1 + 2·|a−b|² / ((1−a²)·(1−b²)))

    For points on the real axis of the disk, this simplifies from the
    full 2D formula since there is no angular component.

    Returns: hyperbolic distance ≥ 0
             d → ∞ as either point approaches the boundary (R → 1)
    """
    if not (0.0 <= R_a < 1.0 and 0.0 <= R_b < 1.0):
        raise ValueError(f"Both radii must be in [0, 1), got {R_a}, {R_b}")
    diff_sq = (R_a - R_b) ** 2
    denom = (1.0 - R_a ** 2) * (1.0 - R_b ** 2)
    if denom <= 0.0:
        return math.inf
    arg = 1.0 + 2.0 * diff_sq / denom
    return math.acosh(arg)


def engine_distance(n1: int, n2: int, C: float = _C) -> float:
    """
    Hyperbolic distance between two qubit counts in the Poincaré disk.

    Larger distance = more different computational regimes.
    Useful for deciding whether two problem instances need different engines.
    """
    R1 = poincare_radius(n1, C)
    R2 = poincare_radius(n2, C)
    return hyperbolic_distance(R1, R2)


def horizon_distance(n: int, C: float = _C) -> float:
    """
    Hyperbolic distance from N to the Mantissa Horizon boundary (R=1).

    Approximated as d(R(N), R_MAX) where R_MAX = 1 - 1e-15.

    d → 0 as N → ∞ (approaching the boundary)
    d → ∞ as N → 0 (far from the boundary)
    """
    R = poincare_radius(n, C)
    R_boundary = 1.0 - 1e-15
    return hyperbolic_distance(R, R_boundary)
