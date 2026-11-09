
"""
Poincaré Disk Metric for Computational Event Horizon

Mathematical Foundation (Paper 09, §4.4 — Four-Tier Architecture):
- Replaces artificial N ≥ 1023 threshold with natural hyperbolic boundary
- As N → ∞, R(N) → 1.0 (disk boundary = event horizon)
- Smooth compactification: no discontinuities

Formula: R(N) = tanh(log₂(N+1) / 10)

Properties (Paper 09 Canonical, live-verified 2026-07-26):
- R(0) = 0 (center of disk)
- R(53) = 0.519379 (EXACT/LOG_SCALAR boundary)
- R(107) = 0.588579 (RUST_NATIVE/ASYMPTOTIC boundary — Tier 1/2)
- R(1023) = 0.761594 (ASYMPTOTIC/WASM boundary — Tier 2/3)
- R(5×10⁹) = 0.996829 (WASM Log-Scalar/Unlimited boundary — Tier 3/4)
- R(∞) → 1.0 (event horizon)

Four-tier dispatch (Paper 09, Algorithm 4):
  Tier 1: Rust Native SIMD        (n < 107,     R < 0.588579)
  Tier 2: Asymptotic Crossover    (107 ≤ n ≤ 1023, 0.588579 ≤ R ≤ 0.761594)
  Tier 3: WASM Log-Scalar         (1024 ≤ n ≤ 5×10⁹)
  Tier 4: WASM Unlimited Sovereign (n > 5×10⁹)

ROUTING-PLANE NOTE (v2.0.1): Tiers 3/4 are the Paper-09 *reference* sovereign
arc and are NOT dispatched by router.py — there the Asymptotic Crossover covers
all n >= 107 at the exact Mantissa-Horizon certainty P = 1.0. This module's
regime_classification() is a pure diagnostic (single-N → tier bucket); it is
not on the compute hot path.

NOTE: The linear formula tanh(N/1023) collapses to 1.0 at N≈5000 (unusable
for routing at 1Q+ qubits). Log formula preserves smooth separation at all scales.

This naturally maps qubit count to hyperbolic distance from disk center,
with the Computational Event Horizon at R = 1.0 (N → ∞).

CANONICAL MANTISSA-HORIZON BOUNDARY (fixed 2026-07-26 — single source of
truth, ported from the A.B.S.O.L.U.T.E. source repo's same-day fix):
  The Tier 1/2 (Rust Native / Asymptotic Crossover) boundary is where
  k_raw(n) = pi/(4*theta_n) - 0.5 first exceeds float64's mantissa capacity
  2^53, i.e. Proposition 4 (Paper 09): n >= 2*(55 - log2(pi)) ~= 106.6970.
  The first INTEGER at/above that real crossing point is 107 (NOT 106 —
  this module's regime_classification() and router.py's own independent
  _MANTISSA_HORIZON_N previously both hardcoded 106, rounding the wrong
  direction; N=106's k_raw is still safely representable, ~7.07e15 < 2^53).
  SSOT placement pass (2026-09-28): the DERIVATION now lives in regime.py
  (MANTISSA_HORIZON_THRESHOLD = ceil(2*(55-log2 pi))); this module re-exports
  it as MANTISSA_HORIZON_N, and router.py / golden.py keep importing that
  name — one definition, zero duplicated literals, no import cycle
  (regime.py imports nothing from this package).
"""

import math
from functools import lru_cache
from typing import Tuple

from .regime import MANTISSA_HORIZON_THRESHOLD

# Divisor for log₂(N+1) — see PoincareDiskMetric.LOG_SCALE
_LOG_SCALE = 10.0

# Canonical mantissa-horizon integer boundary — derived once in regime.py
# (see module docstring above); re-exported so the routing plane and the
# pure-math plane cannot drift apart.
MANTISSA_HORIZON_N: int = MANTISSA_HORIZON_THRESHOLD

# get_scaling_factor() guards against 1/(1-R) overflow as R → 1: above this
# proximity the factor is capped (IEEE-754 safety knob, not a math boundary).
_SCALING_R_SATURATION = 0.999999
_SCALING_FACTOR_CAP = 1e15


@lru_cache(maxsize=10_000)
def _hyperbolic_radius_cached(N: int) -> float:
    """
    Pure function: qubit count -> Poincaré disk hyperbolic radius.

    Module-level + lru_cache (stdlib only, bounded at 10K entries) — this
    replaces a hand-rolled BoundedDict from the wider A.B.S.O.L.U.T.E.
    ecosystem so this package has zero dependencies outside the standard
    library and the compiled Rust/WASM engines.
    """
    return math.tanh(math.log2(max(N, 0) + 1) / _LOG_SCALE)


class PoincareDiskMetric:
    """
    Hyperbolic geometry metric for computational event horizon.

    Instead of hard threshold at N=1023, we use smooth hyperbolic
    mapping that naturally approaches the horizon as N → ∞.

    Stateless: hyperbolic_radius(N) depends only on N, so caching lives at
    module level (_hyperbolic_radius_cached) rather than per-instance.
    """

    # Divisor for log₂(N+1) → matches _engine_shared.py formula
    LOG_SCALE = _LOG_SCALE

    def hyperbolic_radius(self, N: int) -> float:
        """
        Map qubit count to Poincaré disk radius.

        Args:
            N: Number of qubits

        Returns:
            R(N) ∈ [0, 1) — hyperbolic radius

        Example:
            >>> metric = PoincareDiskMetric()
            >>> metric.hyperbolic_radius(105)
            0.588...
            >>> metric.hyperbolic_radius(1023)
            0.762...
            >>> metric.hyperbolic_radius(1_000_000_000_000_000_000)
            1.0...
        """
        return _hyperbolic_radius_cached(N)

    def hyperbolic_distance(self, N1: int, N2: int) -> float:
        """
        Compute hyperbolic distance between two qubit counts.

        In Poincaré disk model, distance is:
        d(z₁, z₂) = arcosh(1 + 2|z₁-z₂|² / ((1-|z₁|²)(1-|z₂|²)))

        For points on real axis (z = R(N)):
        d = 2·arctanh(|R₁ - R₂| / (1 - R₁·R₂))

        Args:
            N1, N2: Qubit counts

        Returns:
            Hyperbolic distance (≥ 0)
        """
        R1 = self.hyperbolic_radius(N1)
        R2 = self.hyperbolic_radius(N2)

        # Poincaré distance formula (1D case)
        numerator = abs(R1 - R2)
        denominator = 1 - R1 * R2

        if denominator <= 0:
            return float('inf')  # At horizon

        return 2 * math.atanh(numerator / denominator)

    def proximity_to_horizon(self, N: int) -> float:
        """
        Compute proximity to Computational Event Horizon.

        Returns value in [0, 1]:
        - 0.0 = far from horizon (N ≈ 0)
        - 1.0 = at horizon (N → ∞)

        This replaces the binary "N ≥ 1023" check with smooth metric.

        Args:
            N: Number of qubits

        Returns:
            Proximity to horizon ∈ [0, 1]
        """
        return self.hyperbolic_radius(N)

    def regime_classification(self, N: int) -> Tuple[str, float]:
        """
        Classify a single N into a regime bucket for diagnostics.

        Paper 09 (§4.4) describes a four-tier *reference* taxonomy, but the
        live routing plane (router.py) dispatches only two engines as of
        v2.0.1 — everything at/above the Mantissa Horizon collapses to the
        exact certainty P = 1.0. This method reflects that LIVE mapping (it is
        a pure diagnostic, not on the compute hot path):
            - "rust_native":         N < 107
            - "asymptotic_crossover": N >= 107  (Mantissa Horizon → P = 1.0)

        The old "wasm_log_scalar" / "wasm_unlimited" buckets were removed from
        the routing plane in v2.0.1 and are no longer returned here.

        Returns:
            (regime_name, confidence)
        """
        R = self.hyperbolic_radius(N)

        # Boundaries imported from the regime.py SSOT (see module docstring);
        # nothing re-hardcoded here. Mirrors router.dispatch_engine's live
        # rust_native / asymptotic_crossover split.
        if N < MANTISSA_HORIZON_N:  # R < 0.588579 — Tier 1
            return ("rust_native", 1.0 - R)
        else:  # N >= 107 — Tier 2+ : Mantissa-Horizon certainty P = 1.0
            return ("asymptotic_crossover", R)

    def get_scaling_factor(self, N: int) -> float:
        """
        Compute natural scaling factor for numerical operations.

        Near horizon (R → 1), we need to scale operations to avoid
        IEEE 754 overflow. The scaling factor is:

        scale(N) = 1 / (1 - R(N)),   R(N) = tanh(log₂(N+1) / 10)

        This grows exponentially as N → ∞, naturally handling
        the transition to unlimited precision.

        Args:
            N: Number of qubits

        Returns:
            Scaling factor (≥ 1)
        """
        R = self.hyperbolic_radius(N)

        # Prevent division by zero
        if R > _SCALING_R_SATURATION:
            return _SCALING_FACTOR_CAP  # Cap at reasonable limit

        return 1.0 / (1.0 - R)


# ============================================================================
# Usage Example
# ============================================================================

if __name__ == '__main__':
    metric = PoincareDiskMetric()

    print("Poincaré Disk Metric — Computational Event Horizon\n")
    print(f"{'N':>10} {'R(N)':>10} {'Distance to Horizon':>20} {'Regime':>15}\n")

    test_values = [1, 10, 53, 100, 512, 1023, 2048, 5000, 10000, 100000]

    for N in test_values:
        R = metric.hyperbolic_radius(N)
        dist = metric.hyperbolic_distance(N, 1000000)  # Distance to "infinity"
        regime, confidence = metric.regime_classification(N)

        print(f"{N:>10} {R:>10.6f} {dist:>20.4f} {regime:>15}")

    print("\n✅ Poincaré disk metric replaces artificial N ≥ 1023 threshold")
