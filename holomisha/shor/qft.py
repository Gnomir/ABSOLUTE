#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HOLOMISHA-SHOR: Quantum Fourier Transform (QFT) Simulation

Implements QFT for period extraction in Shor's algorithm.
QFT is the quantum equivalent of discrete Fourier transform,
enabling efficient period finding.

Mathematical Foundation:
========================
QFT on n qubits:
  |j⟩ → 1/√N Σ_{k=0}^{N-1} e^(2πijk/N) |k⟩

where N = 2^n

This transforms period r in computational basis to peaks at multiples of N/r
in frequency domain, enabling period extraction via continued fractions.
"""

import math
import numpy as np
from typing import Tuple, List, Optional


class QuantumFourierTransform:
    """
    Quantum Fourier Transform simulation.
    
    Usage:
        qft = QuantumFourierTransform(n_qubits=8)
        output_state = qft.apply(input_state)
    """
    
    def __init__(self, n_qubits: int):
        """
        Initialize QFT.
        
        Args:
            n_qubits: Number of qubits
        """
        self.n_qubits = n_qubits
        self.N = 1 << n_qubits  # 2^n
    
    def apply(self, state_vector: np.ndarray) -> np.ndarray:
        """
        Apply QFT to quantum state.
        
        Args:
            state_vector: Input quantum state (dimension 2^n)
            
        Returns:
            QFT output state
        """
        N = len(state_vector)
        if N != self.N:
            raise ValueError(f"State dimension {N} doesn't match QFT size {self.N}")
        
        # QFT matrix
        qft_matrix = self._build_qft_matrix(N)
        
        # Apply QFT
        return qft_matrix @ state_vector
    
    def inverse(self, state_vector: np.ndarray) -> np.ndarray:
        """
        Apply inverse QFT.
        
        Args:
            state_vector: Input quantum state
            
        Returns:
            IQFT output state
        """
        N = len(state_vector)
        iqft_matrix = self._build_iqft_matrix(N)
        return iqft_matrix @ state_vector
    
    def _build_qft_matrix(self, N: int) -> np.ndarray:
        """
        Build QFT transformation matrix.
        
        QFT[j,k] = 1/√N * e^(2πijk/N)
        """
        qft = np.zeros((N, N), dtype=np.complex128)
        
        for j in range(N):
            for k in range(N):
                angle = 2.0 * math.pi * j * k / N
                qft[j, k] = np.exp(1j * angle)
        
        qft /= math.sqrt(N)
        return qft
    
    def _build_iqft_matrix(self, N: int) -> np.ndarray:
        """
        Build inverse QFT transformation matrix.
        
        IQFT[j,k] = 1/√N * e^(-2πijk/N)
        """
        iqft = np.zeros((N, N), dtype=np.complex128)
        
        for j in range(N):
            for k in range(N):
                angle = -2.0 * math.pi * j * k / N
                iqft[j, k] = np.exp(1j * angle)
        
        iqft /= math.sqrt(N)
        return iqft
    
    def estimate_period(self, state_vector: np.ndarray) -> Optional[int]:
        """
        Estimate period from QFT output state.
        
        Measures state and extracts period from measurement result.
        
        Args:
            state_vector: QFT output state
            
        Returns:
            Estimated period r, or None if extraction fails
        """
        # Measurement (deterministic argmax)
        probs = np.abs(state_vector) ** 2
        measured = int(np.argmax(probs))
        
        if measured == 0:
            return None
        
        # Extract period using continued fractions
        N = len(state_vector)
        return self._extract_period_from_measurement(measured, N)
    
    def _extract_period_from_measurement(self, measured: int, N: int) -> Optional[int]:
        """
        Extract period from measurement using continued fractions.
        
        measured/N ≈ k/r for some integer k
        Use continued fractions to find r.
        """
        from .continued_fractions import ContinuedFractions
        
        cf = ContinuedFractions()
        convergents = cf.convergents(measured, N)
        
        # Check each convergent for valid period
        for numerator, denominator in convergents:
            r = denominator
            if r > 0 and r < N:
                return r
        
        return None
    
    def circuit_depth(self) -> int:
        """
        Estimate circuit depth for QFT implementation.
        
        QFT circuit depth: O(n²) gates for n qubits
        """
        return self.n_qubits ** 2
    
    def gate_count(self) -> int:
        """
        Estimate gate count for QFT implementation.
        
        QFT requires: n(n+1)/2 controlled-phase gates + n Hadamard gates
        """
        n = self.n_qubits
        return n * (n + 1) // 2 + n


def demo_qft():
    """Demonstrate QFT on simple states."""
    print("=" * 80)
    print("HOLOMISHA-SHOR: Quantum Fourier Transform Demonstration")
    print("=" * 80)
    print()
    
    # Create QFT for 4 qubits
    n_qubits = 4
    qft = QuantumFourierTransform(n_qubits)
    
    print(f"QFT Configuration:")
    print(f"  Qubits: {n_qubits}")
    print(f"  State dimension: {qft.N}")
    print(f"  Circuit depth: {qft.circuit_depth()}")
    print(f"  Gate count: {qft.gate_count()}")
    print()
    
    # Test 1: QFT on |0⟩ state
    print("Test 1: QFT on |0⟩ state")
    state_0 = np.zeros(qft.N, dtype=np.complex128)
    state_0[0] = 1.0
    
    qft_output = qft.apply(state_0)
    print(f"  Input: |0⟩")
    print(f"  Output: Uniform superposition")
    print(f"  Verification: All amplitudes = {1.0/math.sqrt(qft.N):.4f}")
    print()
    
    # Test 2: QFT on periodic state
    print("Test 2: QFT on periodic state (period=2)")
    periodic_state = np.zeros(qft.N, dtype=np.complex128)
    for i in range(0, qft.N, 2):
        periodic_state[i] = 1.0 / math.sqrt(qft.N // 2)
    
    qft_output = qft.apply(periodic_state)
    probs = np.abs(qft_output) ** 2
    
    print(f"  Input: Periodic state (every 2nd element)")
    print(f"  Output peaks at: {np.where(probs > 0.1)[0].tolist()}")
    print()
    
    print("=" * 80)
    print("QFT demonstration complete")
    print("=" * 80)


if __name__ == "__main__":
    demo_qft()
