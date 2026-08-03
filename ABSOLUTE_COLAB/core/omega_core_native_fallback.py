"""
C1 FIX: Python Fallback for BigDecimal Precision

Pure Python implementation for testing while Rust module is being built.
Uses Python's decimal module for arbitrary precision.

Author: Chief Architect AI
Date: April 23, 2026
"""

from decimal import Decimal, getcontext, ROUND_HALF_UP
import math

# Set high precision context
getcontext().prec = 100  # 100 digits of precision


def calculate_amplitude_precise(num_qubits: int, precision: int = 50) -> str:
    """
    Calculate amplitude with arbitrary precision using Python Decimal.

    Formula: amplitude = 1 / sqrt(num_qubits)

    Args:
        num_qubits: Number of qubits (1 to 18.4 quintillion)
        precision: Number of decimal digits (default: 50)

    Returns:
        Amplitude as decimal string with specified precision

    Example:
        >>> calculate_amplitude_precise(4, 50)
        '0.50000000000000000000000000000000000000000000000000'
    """
    if num_qubits < 1:
        raise ValueError("Number of qubits must be > 0")

    # Use Python Decimal for arbitrary precision
    n = Decimal(num_qubits)

    # Calculate sqrt using Decimal
    sqrt_n = n.sqrt()

    # Calculate 1 / sqrt(n)
    amplitude = Decimal(1) / sqrt_n

    # Round to specified precision
    # Create quantize target: 0.000...001 (precision zeros after decimal)
    quantize_str = '0.' + '0' * (precision - 1) + '1'
    quantize_target = Decimal(quantize_str)

    result = amplitude.quantize(quantize_target, rounding=ROUND_HALF_UP)

    return str(result)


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

    # Test 1: 4 qubits (should be 0.5)
    result = calculate_amplitude_precise(4, 50)
    print(f"\n4 qubits: {result}")
    assert result.startswith('0.5'), f"Expected 0.5, got {result}"

    # Test 2: 100 qubits (should be 0.1)
    result = calculate_amplitude_precise(100, 50)
    print(f"100 qubits: {result}")
    assert result.startswith('0.1'), f"Expected 0.1, got {result}"

    # Test 3: 5B qubits
    result = calculate_amplitude_precise(5_000_000_000, 50)
    print(f"5B qubits: {result[:60]}...")

    print("\n✅ All tests passed!")
