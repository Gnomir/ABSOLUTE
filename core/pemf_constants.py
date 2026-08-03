# -*- coding: utf-8 -*-
"""
PEMF Canonical Constants — Single Source of Truth

All mathematical constants for the Projected Energy Manifold Framework
are defined here. NO other module should define its own values.

Mathematical Foundation:
    P(x) = e^{-βH(x)} · cos²(α · π/2 · d_norm)

Where:
    α = PEMF_ALPHA (feasibility sensitivity)
    β = PEMF_BETA (energy coupling)
    d_norm = d(x, Ω_valid) / d_max

Author: ORACLE — System Audit Fix #1
"""

import math

# ══════════════════════════════════════════════════════════════════════════════
# FEASIBILITY SENSITIVITY (α)
# ══════════════════════════════════════════════════════════════════════════════
#
# Controls how strongly feasibility violations reduce the amplitude P(x).
#
# P = cos²(α · π/2 · d_norm)
#
# When d_norm = 0 (feasible): P = cos²(0) = 1.0
# When d_norm = 1 (max violation): P = cos²(α · π/2)
#
# α = 1.0: gentle — P = 0 at max violation
# α = 5.0: strong — P oscillates, harsh penalty (RECOMMENDED)
# α = 10.0: very harsh — multiple oscillations
#
# CANONICAL VALUE: 5.0
# Rationale: Strong penalty ensures infeasible solutions are clearly
# distinguished from feasible ones. Matches the coupled_fixpoint.py
# original implementation.

PEMF_ALPHA = 5.0

# ══════════════════════════════════════════════════════════════════════════════
# ENERGY COUPLING (β)
# ══════════════════════════════════════════════════════════════════════════════
#
# Controls how strongly energy affects the coupled score.
#
# energy_term = e^{-β · max(0, H(x))}
#
# β = 0.01: gentle — energy has mild effect
# β = 0.1: moderate
# β = 1.0: strong — high energy severely penalized
#
# CANONICAL VALUE: 0.01
# Rationale: Feasibility is the primary concern (hard constraint).
# Energy is secondary (optimization within feasible manifold).

PEMF_BETA = 0.01

# ══════════════════════════════════════════════════════════════════════════════
# FEASIBILITY WEIGHTS (CVRP)
# ══════════════════════════════════════════════════════════════════════════════
#
# Weights for computing d(x, Ω_valid) for CVRP:
#   d = w_U · U + w_D · D + w_C · C + w_P · P + E/Q
#
# These define the "geometry" of the feasibility manifold.

FEASIBILITY_WEIGHT_UNVISITED = 3.0      # most critical: customer not served
FEASIBILITY_WEIGHT_DUPLICATE = 2.0      # important: customer served twice
FEASIBILITY_WEIGHT_CAPACITY = 2.0       # important: truck overloaded
FEASIBILITY_WEIGHT_POSITION = 1.0       # structural: two customers at same slot

# ══════════════════════════════════════════════════════════════════════════════
# CONVERGENCE PARAMETERS
# ══════════════════════════════════════════════════════════════════════════════

PEMF_MAX_ITERATIONS = 50                # max fixed-point iterations
PEMF_LOCAL_SEARCH_PASSES = 10           # max 1-opt passes per L(x)
PEMF_CONVERGENCE_THRESHOLD = 1e-6       # score stability threshold

# ══════════════════════════════════════════════════════════════════════════════
# CANONICAL AMPLITUDE FUNCTION
# ══════════════════════════════════════════════════════════════════════════════


def compute_pemf_amplitude(
    feasibility_distance: float,
    n_variables: int,
    energy: float = 0.0,
    alpha: float = PEMF_ALPHA,
    beta: float = PEMF_BETA,
) -> float:
    """
    Canonical coupled energy-feasibility amplitude.

    P(x) = e^{-β·max(0,H)} · cos²(α · π/2 · d_norm)

    This is the SINGLE source of truth for amplitude computation.
    All modules MUST use this function or match its output exactly.

    Args:
        feasibility_distance: d(x, Ω_valid) ≥ 0
        n_variables: problem size (for d_max normalization)
        energy: H(x) = QUBO energy
        alpha: feasibility sensitivity (default: PEMF_ALPHA = 5.0)
        beta: energy coupling (default: PEMF_BETA = 0.01)

    Returns:
        P(x) ∈ [0, 1] — coupled amplitude
    """
    # Energy term: e^{-β·max(0,H)}
    energy_term = math.exp(-beta * max(0.0, energy))

    # Feasibility term: cos²(α · π/2 · d_norm)
    d_max = max(n_variables / 3.0, 1.0)
    d_norm = min(1.0, feasibility_distance / d_max)
    feasibility_term = math.cos(alpha * (math.pi / 2.0) * d_norm) ** 2

    return energy_term * feasibility_term


def compute_feasibility_only_amplitude(
    feasibility_distance: float,
    n_variables: int,
    alpha: float = PEMF_ALPHA,
) -> float:
    """
    Feasibility-only amplitude (ignores energy).

    P(x) = cos²(α · π/2 · d_norm)

    Use when energy is not relevant (e.g., pure feasibility certification).
    """
    d_max = max(n_variables / 3.0, 1.0)
    d_norm = min(1.0, feasibility_distance / d_max)
    return math.cos(alpha * (math.pi / 2.0) * d_norm) ** 2


# ══════════════════════════════════════════════════════════════════════════════
# ACCELERATED AMPLITUDE (Three-Engine Stack)
# ══════════════════════════════════════════════════════════════════════════════

_pemf_bridge = None


def _get_bridge():
    """Lazily initialize the PEMF Engine Bridge singleton."""
    global _pemf_bridge
    if _pemf_bridge is None:
        from core.pemf_engine_bridge import PEMFEngineBridge
        _pemf_bridge = PEMFEngineBridge()
    return _pemf_bridge


def compute_pemf_amplitude_accelerated(
    feasibility_distance: float,
    n_variables: int,
    energy: float = 0.0,
    alpha: float = PEMF_ALPHA,
    beta: float = PEMF_BETA,
) -> float:
    """
    Accelerated PEMF amplitude via three-engine stack.

    Delegates to Rust Native / WASM Log-Scalar / WASM Unlimited
    based on Poincaré disk routing.  Falls back to compute_pemf_amplitude()
    if engines are unavailable.

    This function is the accelerated counterpart of compute_pemf_amplitude().
    Existing callers should continue using compute_pemf_amplitude() for
    backward compatibility.  New code paths may opt in via this function.
    """
    try:
        return _get_bridge().compute_amplitude(
            feasibility_distance, n_variables, energy, alpha, beta
        )
    except Exception:
        # Emergency fallback to pure Python (same as engine router)
        return compute_pemf_amplitude(
            feasibility_distance, n_variables, energy, alpha, beta
        )
