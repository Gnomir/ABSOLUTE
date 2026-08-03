
"""
Poincaré Disk Metric for Computational Event Horizon

Mathematical Foundation (Geometry Specialist Directive):
- Replaces artificial N ≥ 1023 threshold with natural hyperbolic boundary
- As N → ∞, R(N) → 1.0 (disk boundary = event horizon)
- Smooth compactification: no discontinuities

Formula: R(N) = tanh(log₂(N+1) / 10)

Properties:
- R(0) = 0 (center of disk)
- R(105) ≈ 0.588 (RUST_NATIVE boundary)
- R(1023) ≈ 0.762 (ASYMPTOTIC_CROSSOVER boundary)
- R(5×10⁹) ≈ 0.997 (deep WASM_LOG_TENSOR)
- R(7×10¹³) ≈ 0.9999 (WASM_UNLIMITED boundary)
- R(∞) → 1.0 (event horizon)

NOTE: The linear formula tanh(N/1023) collapses to 1.0 at N≈5000 (unusable
for routing at 5B+ qubits). Log formula preserves smooth separation at all scales.

This naturally maps qubit count to hyperbolic distance from disk center,
with the Computational Event Horizon at R = 1.0 (N → ∞).
"""

import math
from typing import Tuple


class PoincareDiskMetric:
    """
    Hyperbolic geometry metric for computational event horizon.
    
    Instead of hard threshold at N=1023, we use smooth hyperbolic
    mapping that naturally approaches the horizon as N → ∞.
    """
    
    LOG_SCALE = 10.0  # Divisor for log₂(N+1) → matches _engine_shared.py formula
    
    def __init__(self):
        self._cache = {}
    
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
            >>> metric.hyperbolic_radius(5_000_000_000)
            0.997...
        """
        if N in self._cache:
            return self._cache[N]

        # Log-scale formula: tanh(log₂(N+1)/10)
        # Matches api/routes/_engine_shared.py and avoids collapse at N>5000
        R = math.tanh(math.log2(max(N, 0) + 1) / self.LOG_SCALE)

        self._cache[N] = R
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
        Classify computational regime using hyperbolic geometry.

        Thresholds are for the log formula R(N) = tanh(log₂(N+1)/10):
            - "exact":        R < 0.52  (N ≤ 53 — IEEE 754 double precision)
            - "log_scalar":   0.52 ≤ R < 0.76  (53 < N ≤ 1023)
            - "hyperbolic":   0.76 ≤ R < 0.999  (1023 < N < ~10 000)
            - "event_horizon": R ≥ 0.999  (N ≫ 10 000)

        Returns:
            (regime_name, confidence)
        """
        R = self.hyperbolic_radius(N)

        if R < 0.52:   # N ≤ ~53 (fits in IEEE 754 double mantissa)
            return ("exact", 1.0 - R)
        elif R < 0.76:  # N ≤ 1023 (asymptotic crossover ceiling)
            return ("log_scalar", min(R, 1.0 - R))
        elif R < 0.999:  # N < ~10 000 (deep hyperbolic regime)
            return ("hyperbolic", R)
        else:
            return ("event_horizon", R)
    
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
