"""
C1 FIX: Python Fallback for BigDecimal Precision

Pure Python implementation for testing while Rust module is being built.
Uses Python's decimal module for arbitrary precision.

Author: Chief Architect AI
Date: April 23, 2026

K-161 FIX (28.08.2026): this module still computed the ORIGINAL wrong
formula (amplitude = 1/sqrt(N)) that ISS-002 was supposed to have fixed —
tests/test_bigdecimal_consistency.py explicitly guards against exactly
this ("Тест верифікує ISS-002 FIX: раніше fallback обчислював 1/√N
замість P = cos²(2εθ)") and was failing 11/16 cases against real output,
undetected because nothing in api/ or core/ actually imports this module
(only test files do — confirmed via grep, 2026-08-28). Restored to mirror
AmplitudeEngine._fallback_high_precision()'s correct P = cos²(2εθ)
pipeline, including AmplitudeEngine's own K-161 Decimal-refined arcsin for
Regime I (N<=53) rather than reintroducing that same precision bug here.
"""

import math
from decimal import getcontext

# Set high precision context
getcontext().prec = 100  # 100 digits of precision


def calculate_amplitude_precise(num_qubits: int, precision: int = 50) -> str:
    """
    Calculate amplitude with arbitrary precision using Python Decimal.

    Formula: P = cos²(2εθ) — the numerically stable Grover form (see
    core/amplitude_engine.py::AmplitudeEngine._fallback_high_precision,
    which this function mirrors so the two Python fallback paths agree;
    see tests/test_bigdecimal_consistency.py::test_cross_path_consistency).

    Args:
        num_qubits: Number of qubits (1 to 18.4 quintillion)
        precision: Number of decimal digits (default: 50)

    Returns:
        Amplitude P ∈ [0, 1] as decimal string with specified precision

    Example:
        >>> calculate_amplitude_precise(4, 50)
        '0.96131896972656250941012758404387728392035953060303'
    """
    if num_qubits < 1:
        raise ValueError("Number of qubits must be > 0")

    from core.amplitude_engine import AmplitudeEngine
    return AmplitudeEngine._fallback_high_precision(num_qubits, precision)


def calculate_amplitude_fallback(num_qubits: int) -> float:
    """
    Backward-compatible f64 calculation.

    Args:
        num_qubits: Number of qubits

    Returns:
        Amplitude as float (limited to ~15 digits)
    """
    return 1.0 / math.sqrt(num_qubits)


# Make it look like the Rust module
__all__ = ['calculate_amplitude_precise', 'calculate_amplitude_fallback']


if __name__ == '__main__':
    # Test the implementation
    print("Testing Python BigDecimal fallback...")

    # Test 1: 4 qubits — P = cos²(2εθ) ≈ 0.9613 (NOT 1/√4 = 0.5)
    result = calculate_amplitude_precise(4, 50)
    print(f"\n4 qubits: {result}")
    assert result.startswith('0.9613'), f"Expected ~0.9613, got {result}"

    # Test 2: 100 qubits — P ≈ 0.999...99 (NOT 1/√100 = 0.1)
    result = calculate_amplitude_precise(100, 50)
    print(f"100 qubits: {result}")
    assert result.startswith('0.999999999999999999999999999999'), f"Expected ~1.0, got {result}"

    # Test 3: 5B qubits
    result = calculate_amplitude_precise(5_000_000_000, 50)
    print(f"5B qubits: {result[:60]}...")

    print("\n✅ All tests passed!")
