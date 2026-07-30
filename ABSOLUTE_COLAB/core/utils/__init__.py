# -*- coding: utf-8 -*-
"""
Core mathematical utilities for Grover's algorithm.

Provides single source of truth for:
- Grover angle computation (θ)
- Phase deviation (2εθ)
- Optimal iterations (k)
- Numerically stable amplitude forms
- Gradient computations
"""

from .grover_math import (
    compute_grover_theta,
    compute_phase_deviation,
    compute_k_raw,
    compute_optimal_iterations,
    compute_amplitude_stable,
    compute_grover_gradient,
    compute_epsilon,
    compute_amplitude_direct,
    compute_amplitude,
    compute_theta_simple,
    validate_theta,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
    UNDERFLOW_VALUE,
    GROVER_ITERATIONS_CAP,
)

__all__ = [
    "compute_grover_theta",
    "compute_phase_deviation",
    "compute_k_raw",
    "compute_optimal_iterations",
    "compute_amplitude_stable",
    "compute_grover_gradient",
    "compute_epsilon",
    "compute_amplitude_direct",
    "compute_amplitude",
    "compute_theta_simple",
    "validate_theta",
    "EXACT_THRESHOLD",
    "LOG_SCALE_THRESHOLD",
    "UNDERFLOW_VALUE",
    "GROVER_ITERATIONS_CAP",
]
