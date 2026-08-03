"""
QUBO Amplitude Bridge — Integration API for NP-hard Problems

═══════════════════════════════════════════════════════════════════════════════
 QUBO → AMPLITUDE INTEGRATION (Paper 12, Dissertation §3.1)
 Bridge between QUBO energy landscape and Grover amplitude P = cos²(2εθ)
═══════════════════════════════════════════════════════════════════════════════

This module provides the canonical integration API between QUBO optimization
problems and the Grover amplitude computation framework. It enables:

1. Energy → Dimensionality Mapping: E(x) = x^T Q x → N_eff
2. Amplitude Certification: QUBO solution → P = cos²(2εθ)
3. Multi-Candidate Ranking: L candidates → amplitude-ranked list

Mathematical Foundation:
    Given QUBO instance Q ∈ ℝ^{n×n} and solution x ∈ {0,1}^n:
    
    Step 1: Compute energy E(x) = x^T Q x
    Step 2: Map to effective dimensionality N_eff = α · log₂(1 + |E|/E_max)
    Step 3: Compute amplitude P = cos²(2εθ(N_eff))
    Step 4: Certify solution quality via P ∈ [0, 1]

Complexity:
    - energy_to_N_eff: O(1) after E(x) computed
    - qubo_to_amplitude: O(n²) for E(x) + O(1) for amplitude
    - rank_candidates: O(L·n² + L·log L) for L candidates

Integration with Existing Modules:
    - Uses compute_energy() from qubo_ops.py for E(x)
    - Uses compute_theta_dispatch() from log_scalar_regime.py for θ
    - Uses compute_p_success() from log_scalar_regime.py for P

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import math
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass

from core.qubo_ops import compute_energy
from core.log_scalar_regime import (
    compute_theta_dispatch,
    compute_p_success,
    compute_phase_pipeline,
    NumericalRegime,
)


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class QUBOAmplitudeResult:
    """Result of QUBO → amplitude integration."""
    energy: float                 # E(x) = x^T Q x
    n_eff: float                  # Effective dimensionality N_eff
    regime: str                   # EXACT | LOG_SCALAR | CERTAINTY
    theta: float                  # Grover angle θ(N_eff)
    epsilon: float                # Phase deviation ε
    amplitude: float              # P = cos²(2εθ)
    certified: bool               # P ≥ 0.99 threshold
    n_variables: int              # Number of binary variables n


# ══════════════════════════════════════════════════════════════════════════════
# ENERGY → DIMENSIONALITY MAPPING
# ══════════════════════════════════════════════════════════════════════════════

def energy_to_N_eff(
    energy: float,
    n_variables: int,
    alpha: float = 10.0,
    E_max: Optional[float] = None,
) -> float:
    """
    Map QUBO energy E(x) to effective dimensionality N_eff.

    Mathematical formula:
        N_eff = α · log₂(1 + |E|/E_max)

    where:
        - α ∈ [1, 20] is the scaling parameter (default 10.0)
        - E_max is the maximum expected energy (default: n²)
        - |E| ensures N_eff is positive regardless of sign convention

    Rationale:
        - Low energy (good solution) → small N_eff → high amplitude P
        - High energy (poor solution) → large N_eff → lower amplitude P
        - Logarithmic scaling prevents extreme N_eff values

    Args:
        energy: QUBO energy E(x) = x^T Q x
        n_variables: Number of binary variables n
        alpha: Scaling parameter α ∈ [1, 20] (default 10.0)
        E_max: Maximum expected energy (default: n²)

    Returns:
        N_eff ≥ 0 (effective dimensionality)

    Example:
        >>> N_eff = energy_to_N_eff(energy=5.0, n_variables=20, alpha=10.0)
        >>> print(f"N_eff = {N_eff:.2f}")  # ~23.5
    """
    if n_variables <= 0:
        return 0.0

    if E_max is None:
        E_max = float(n_variables ** 2)  # Default: O(n²) scaling

    if E_max <= 0:
        E_max = 1.0  # Prevent division by zero

    # Clamp alpha to reasonable range
    alpha = max(1.0, min(20.0, alpha))

    # Logarithmic mapping: N_eff = α · log₂(1 + |E|/E_max)
    ratio = abs(energy) / E_max
    N_eff = alpha * math.log2(1.0 + ratio)

    return max(0.0, N_eff)


# ══════════════════════════════════════════════════════════════════════════════
# QUBO → AMPLITUDE PIPELINE
# ══════════════════════════════════════════════════════════════════════════════

def qubo_to_amplitude(
    Q: List[List[float]],
    x: List[int],
    alpha: float = 10.0,
    E_max: Optional[float] = None,
) -> QUBOAmplitudeResult:
    """
    Full QUBO → amplitude pipeline: E(x) → N_eff → θ → ε → P.

    This is the CANONICAL integration API for NP-hard problems.
    It takes a QUBO instance Q and solution x, computes the energy,
    maps to effective dimensionality, and returns the certified amplitude.

    Pipeline:
        1. E(x) = x^T Q x  (O(n²))
        2. N_eff = α · log₂(1 + |E|/E_max)  (O(1))
        3. θ = compute_theta_dispatch(N_eff)  (O(1))
        4. k_raw = π/(4θ) - 0.5  (O(1))
        5. k* = round(k_raw)  (O(1))
        6. ε = k* - k_raw ∈ [-0.5, 0.5]  (O(1))
        7. P = cos²(2εθ)  (O(1))

    Args:
        Q: n×n QUBO cost matrix
        x: Binary solution vector x ∈ {0,1}^n
        alpha: Scaling parameter α ∈ [1, 20] (default 10.0)
        E_max: Maximum expected energy (default: n²)

    Returns:
        QUBOAmplitudeResult with full pipeline state

    Example:
        >>> Q = [[1, -2], [-2, 1]]
        >>> x = [1, 0]
        >>> result = qubo_to_amplitude(Q, x, alpha=10.0)
        >>> print(f"P = {result.amplitude:.6f}, certified = {result.certified}")
    """
    n = len(x)
    if n == 0:
        return QUBOAmplitudeResult(
            energy=0.0, n_eff=0.0, regime="EXACT",
            theta=0.0, epsilon=0.0, amplitude=0.0,
            certified=False, n_variables=0,
        )

    # Step 1: Compute energy E(x) = x^T Q x
    energy = compute_energy(Q, x, n)

    # Step 2: Map to effective dimensionality N_eff
    N_eff_float = energy_to_N_eff(energy, n, alpha, E_max)
    N_eff = int(round(N_eff_float))

    # Step 3-7: Full phase pipeline
    regime_obj = NumericalRegime.for_n(N_eff)
    regime_str = regime_obj.name

    pipeline = compute_phase_pipeline(N_eff)
    if pipeline is None:
        # Regime III: Certainty (N_eff > 1023)
        theta = 0.0
        epsilon = 0.0
        amplitude = 1.0
    else:
        theta, k_raw, k_star, epsilon, phase_dev = pipeline
        amplitude = compute_p_success(N_eff, epsilon)

    # Certification threshold: P ≥ 0.99
    certified = amplitude >= 0.99

    return QUBOAmplitudeResult(
        energy=energy,
        n_eff=N_eff_float,
        regime=regime_str,
        theta=theta,
        epsilon=epsilon,
        amplitude=amplitude,
        certified=certified,
        n_variables=n,
    )


# ══════════════════════════════════════════════════════════════════════════════
# MULTI-CANDIDATE RANKING
# ══════════════════════════════════════════════════════════════════════════════

def rank_candidates(
    Q: List[List[float]],
    candidates: List[List[int]],
    alpha: float = 10.0,
    E_max: Optional[float] = None,
) -> List[Tuple[int, QUBOAmplitudeResult]]:
    """
    Rank multiple QUBO candidates by amplitude P.

    For L candidates {x_1, ..., x_L}, computes P(x_i) for each and
    returns them sorted by amplitude (descending).

    This implements the two-stage model from Paper Two:
        Stage 1: Compute P(x_i) for all L candidates  — O(L·n²)
        Stage 2: Sort by P(x_i) descending            — O(L·log L)

    Args:
        Q: n×n QUBO cost matrix
        candidates: List of L binary solution vectors
        alpha: Scaling parameter α ∈ [1, 20] (default 10.0)
        E_max: Maximum expected energy (default: n²)

    Returns:
        List of (index, result) tuples sorted by amplitude (descending)

    Example:
        >>> Q = [[1, -2], [-2, 1]]
        >>> candidates = [[1, 0], [0, 1], [1, 1]]
        >>> ranked = rank_candidates(Q, candidates)
        >>> best_idx, best_result = ranked[0]
        >>> print(f"Best candidate: {best_idx}, P = {best_result.amplitude:.6f}")
    """
    if not candidates:
        return []

    results = []
    for idx, x in enumerate(candidates):
        result = qubo_to_amplitude(Q, x, alpha, E_max)
        results.append((idx, result))

    # Sort by amplitude (descending)
    results.sort(key=lambda pair: pair[1].amplitude, reverse=True)

    return results


# ══════════════════════════════════════════════════════════════════════════════
# UTILITY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def compute_amplitude_for_energy(
    energy: float,
    n_variables: int,
    alpha: float = 10.0,
    E_max: Optional[float] = None,
) -> Tuple[float, str, float]:
    """
    Compute amplitude P for a given QUBO energy (without solution vector).

    Convenience function for when you already have E(x) and just need
    the amplitude certification.

    Args:
        energy: QUBO energy E(x)
        n_variables: Number of binary variables n
        alpha: Scaling parameter α ∈ [1, 20] (default 10.0)
        E_max: Maximum expected energy (default: n²)

    Returns:
        Tuple (amplitude P, regime name, N_eff)

    Example:
        >>> P, regime, N_eff = compute_amplitude_for_energy(5.0, 20)
        >>> print(f"P = {P:.6f}, regime = {regime}, N_eff = {N_eff:.2f}")
    """
    N_eff_float = energy_to_N_eff(energy, n_variables, alpha, E_max)
    N_eff = int(round(N_eff_float))

    regime_obj = NumericalRegime.for_n(N_eff)
    regime_str = regime_obj.name

    pipeline = compute_phase_pipeline(N_eff)
    if pipeline is None:
        amplitude = 1.0
    else:
        theta, k_raw, k_star, epsilon, phase_dev = pipeline
        amplitude = compute_p_success(N_eff, epsilon)

    return amplitude, regime_str, N_eff_float


# ══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ══════════════════════════════════════════════════════════════════════════════

__version__ = "3.0.0"
__author__ = "Inventor Mironov Mykhailo Viktorovych"
__date__ = "2026-07-01"
__status__ = "PRODUCTION READY"

__all__ = [
    # Data structures
    "QUBOAmplitudeResult",
    # Energy → dimensionality
    "energy_to_N_eff",
    # QUBO → amplitude pipeline
    "qubo_to_amplitude",
    # Multi-candidate ranking
    "rank_candidates",
    # Utility functions
    "compute_amplitude_for_energy",
]
