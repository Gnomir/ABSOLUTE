# -*- coding: utf-8 -*-
"""
Shared test utilities for Grover algorithm computations.

This module provides centralized helper functions for test stubs across
the entire test suite, eliminating duplicate implementations.

All functions use the canonical implementations from core.utils.grover_math
to ensure consistency with production code.
"""

import math
from typing import Tuple


def grover_amplitude_stub(qubits: int, target: float = 1.0) -> Tuple[float, float, float, str]:
    """
    Deterministic Grover amplitude calculation for test stubs.
    
    This is the centralized replacement for the 7 identical stub functions
    that were previously duplicated across test modules.
    
    Args:
        qubits: Number of qubits (will be clamped to minimum 2)
        target: Target amplitude (default: 1.0)
    
    Returns:
        Tuple of (probability, amplitude, shadow_amplitude, engine_name)
        - probability: P = amp² (success probability)
        - amplitude: A = sin((2k+1)θ) (amplitude)
        - shadow_amplitude: √(1 - amp²) (orthogonal component)
        - engine_name: Always "python_fallback" for test stubs
    
    Mathematical Formula:
        θ = arcsin(1/√N) where N = max(qubits, 2)
        k = π/(4θ) (optimal iterations)
        A = sin((2k+1)θ)
        P = A²
    
    Examples:
        >>> prob, amp, shadow, engine = grover_amplitude_stub(10)
        >>> assert 0.0 <= prob <= 1.0
        >>> assert engine == "python_fallback"
    """
    from core.utils.grover_math import compute_theta_simple, compute_optimal_iterations
    
    n = max(qubits, 2)
    theta = compute_theta_simple(n)
    k = compute_optimal_iterations(theta)
    
    # Compute amplitude using direct form: sin((2k+1)θ)
    amp = math.sin((2 * k + 1) * theta)
    
    # Probability = amplitude²
    prob = amp ** 2
    
    # Shadow amplitude (orthogonal component)
    shadow = math.sqrt(max(0.0, 1.0 - amp ** 2))
    
    return prob, amp, shadow, "python_fallback"


def grover_theta_expected(qubits: int, use_power_of_2: bool = True) -> float:
    """
    Compute expected theta value for test validation.
    
    Args:
        qubits: Number of qubits
        use_power_of_2: If True, compute θ = arcsin(1/√(2^N))
                       If False, compute θ = arcsin(1/√N)
    
    Returns:
        Expected theta value for validation
    
    Examples:
        >>> theta = grover_theta_expected(10, use_power_of_2=True)
        >>> expected = math.asin(1.0 / math.sqrt(2 ** 10))
        >>> assert abs(theta - expected) < 1e-15
    """
    from core.utils.grover_math import compute_grover_theta, compute_theta_simple
    
    if use_power_of_2:
        # Standard Grover: θ = arcsin(1/√(2^N))
        return compute_grover_theta(qubits)
    else:
        # Simplified variant: θ = arcsin(1/√N)
        return compute_theta_simple(qubits)


def grover_k_expected(theta: float) -> int:
    """
    Compute expected optimal iterations for test validation.
    
    Args:
        theta: Grover angle θ
    
    Returns:
        Expected optimal iteration count k = π/(4θ)
    
    Examples:
        >>> theta = 0.0308  # N=10
        >>> k = grover_k_expected(theta)
        >>> expected = int(math.pi / (4.0 * theta))
        >>> assert k == expected
    """
    from core.utils.grover_math import compute_optimal_iterations
    
    return compute_optimal_iterations(theta)
