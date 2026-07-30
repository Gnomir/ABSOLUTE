
"""
Poincaré Disk Metric for Computational Event Horizon

Mathematical Foundation (Paper 09, §4.4 — Four-Tier Architecture):
- Replaces artificial N ≥ 1023 threshold with natural hyperbolic boundary
- As N → ∞, R(N) → 1.0 (disk boundary = event horizon)
- Smooth compactification: no discontinuities

Formula: R(N) = tanh(log₂(N+1) / 10)

Properties (Paper 09 Canonical, live-verified 2026-07-25):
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

NOTE: The linear formula tanh(N/1023) collapses to 1.0 at N≈5000 (unusable
for routing at 1Q+ qubits). Log formula preserves smooth separation at all scales.

This naturally maps qubit count to hyperbolic distance from disk center,
with the Computational Event Horizon at R = 1.0 (N → ∞).

CANONICAL MANTISSA-HORIZON BOUNDARY (fixed 2026-07-25 — single source of truth):
  The Tier 1/2 (Rust Native / Asymptotic Crossover) boundary is where
  k_raw(n) = pi/(4*theta_n) - 0.5 first exceeds float64's mantissa capacity
  2^53, i.e. Proposition 4 (Paper 09): n >= 2*(55 - log2(pi)) ~= 106.6970.
  The first INTEGER at/above that real crossing point is 107 (NOT 106 —
  a same-week audit found api/routes/_engine_shared.py had independently
  hardcoded 106, rounding the wrong direction, causing N=106 to be routed
  to the P=1.0 shortcut one integer too early even though N=106's k_raw
  is still safely representable, ~7.07e15 < 2^53). MANTISSA_HORIZON_N
  below is the ONE place this integer is defined; both the engine-dispatch
  layer (api/routes/_engine_shared.py) and the pure-math regime layer
  (core/log_scalar_regime.py) import it from here so they cannot drift
  apart again.
"""

import math
from typing import Tuple

# Canonical mantissa-horizon integer boundary — see module docstring above.
# Derivation: k_raw(n) > 2**53  <=>  n > 2*(55 - log2(pi))
MANTISSA_HORIZON_N: int = math.ceil(2.0 * (55.0 - math.log2(math.pi)))


class PoincareDiskMetric:
    """
    Hyperbolic geometry metric for computational event horizon.

    Instead of hard threshold at N=1023, we use smooth hyperbolic
    mapping that naturally approaches the horizon as N → ∞.
    """

    # Divisor for log₂(N+1) → matches _engine_shared.py formula
    LOG_SCALE = 10.0

    def __init__(self):
        # Deferred import (session 222 fix): the top-level utils/ package
        # and core/utils/ (a DIFFERENT package with the same trailing name)
        # can be resolved ambiguously depending on sys.path ordering when
        # this import happens at MODULE load time — if core/ is ever
        # searched before the project root, bare `import utils` can
        # resolve to core/utils/ instead, which re-executes core/utils/
        # __init__.py under a second module name while core.log_scalar_
        # regime (which imports THIS file) is still mid-initialization,
        # raising "cannot import name ... from partially initialized
        # module". Deferring to call time (after all modules in the
        # normal import chain have finished loading) avoids the
        # circularity entirely without depending on sys.path order.
        from utils.bounded_collections import BoundedDict

        # Bounded cache: max 10K entries, LRU eviction, no TTL (pure function)
        self._cache: BoundedDict = BoundedDict(
            max_size=10_000,
            eviction_policy="lru",
            ttl_seconds=None
        )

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
        cache_key = str(N)
        if cache_key in self._cache:
            return self._cache[cache_key]

        # Log-scale formula: tanh(log₂(N+1)/10)
        # Matches api/routes/_engine_shared.py and avoids collapse at N>5000
        R = math.tanh(math.log2(max(N, 0) + 1) / self.LOG_SCALE)

        self._cache[cache_key] = R
        return R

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
        Classify computational regime using hyperbolic geometry (Paper 09 Canonical).

        Four-tier architecture (Paper 09, §4.4, Algorithm 4):
            - "rust_native":      R < 0.588579   (N < 107 — Tier 1)
            - "asymptotic":       0.588579 ≤ R < 0.761594 (107 ≤ N ≤ 1023 — Tier 2)
            - "wasm_log_scalar":  0.761594 ≤ R < 0.996829 (1024 ≤ N ≤ 5×10⁹ — Tier 3)
            - "wasm_unlimited":   R ≥ 0.996829   (N > 5×10⁹ — Tier 4)

        Returns:
            (regime_name, confidence)
        """
        R = self.hyperbolic_radius(N)

        # Paper 09 boundaries — MANTISSA_HORIZON_N is the single canonical
        # source (see module docstring); do not re-hardcode 106/107 here.
        if N < MANTISSA_HORIZON_N:  # R < 0.588579
            return ("rust_native", 1.0 - R)
        elif N <= 1023:  # 0.588579 ≤ R ≤ 0.761594
            return ("asymptotic", min(R, 1.0 - R))
        elif N <= 5_000_000_000:  # 0.761594 ≤ R < 0.996829
            return ("wasm_log_scalar", R)
        else:  # R ≥ 0.996829
            return ("wasm_unlimited", R)

    def get_scaling_factor(self, N: int) -> float:
        """
        Compute natural scaling factor for numerical operations.

        Near horizon (R → 1), we need to scale operations to avoid
        IEEE 754 overflow. The scaling factor is:

        scale(N) = 1 / (1 - R(N)) = 1 / (1 - tanh(N/1023))

        This grows exponentially as N → ∞, naturally handling
        the transition to unlimited precision.

        Args:
            N: Number of qubits

        Returns:
            Scaling factor (≥ 1)
        """
        R = self.hyperbolic_radius(N)

        # Prevent division by zero
        if R > 0.999999:
            return 1e15  # Cap at reasonable limit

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
