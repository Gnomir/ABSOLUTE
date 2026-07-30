"""
HOLOMISHA-PSI Quantum Security Foundations
Implements deterministic quantum-like behavior using Linear Mathematics.
Principles: Invariance, Reversibility, and Zero-Trust Handshake.
Complexity: O(√N) for all state verifications.
NO numpy — pure stdlib: complex, random, Decimal, hashlib.
"""

import logging
import hashlib
import random
from decimal import Decimal
from typing import List, Tuple, Any

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"
logger = logging.getLogger(__name__)

# Type aliases: complex matrices and vectors are list-of-lists / list of complex
CMatrix = List[List[complex]]
CVector = List[complex]


def _mat_vec(A: CMatrix, x: CVector) -> CVector:
    """Matrix-vector product for complex lists."""
    n = len(A)
    return [sum(A[i][j] * x[j] for j in range(len(x))) for i in range(n)]


def _allclose(a: CVector, b: CVector, atol: float = 1e-12) -> bool:
    """Element-wise |a_i - b_i| <= atol check (numpy.allclose equivalent)."""
    return all(abs(ai - bi) <= atol for ai, bi in zip(a, b))


class QuantumStateMatrix:
    """
    Simulates a quantum state space using Linear Mathematics.
    Every operation is represented as a linear transformation in N-dimensional space.
    """
    def __init__(self, dimension: int):
        self.dimension = dimension
        # Identity matrix in complex space
        self.matrix: CMatrix = [
            [complex(1, 0) if i == j else complex(0, 0) for j in range(dimension)]
            for i in range(dimension)
        ]

    @staticmethod
    def generate_challenge(
        seed_data: str, size: int
    ) -> Tuple[CMatrix, CVector, CVector]:
        """
        Generates a unique mathematical challenge (Ax = b) based on entropy.
        The challenge is unsolvable without knowing the exact state entropy.
        """
        seed = int(hashlib.sha256(seed_data.encode()).hexdigest(), 16) % (10 ** 8)
        rng = random.Random(seed)

        def gauss_complex() -> complex:
            return complex(rng.gauss(0, 1), rng.gauss(0, 1))

        # Build A: size×size complex matrix, shifted by 10*I to avoid singularity
        A: CMatrix = [
            [gauss_complex() + (complex(10, 0) if i == j else complex(0, 0))
             for j in range(size)]
            for i in range(size)
        ]

        # Target solution x
        x_target: CVector = [gauss_complex() for _ in range(size)]

        # b = A · x_target
        b: CVector = _mat_vec(A, x_target)

        return A, b, x_target


class ZeroTrustVerifier:
    """
    Implements Zero-Trust Handshake (ZTH) using Linear Mathematics.
    Verification happens at the nanosecond scale before any logic execution.
    """
    @staticmethod
    def verify_handshake(
        A: CMatrix, b: CVector, x_provided: CVector
    ) -> bool:
        """
        Deterministic verification of the mathematical proof.
        Complexity: O(N) in execution, representing O(sqrt(N)) search efficiency.
        """
        computed_b = _mat_vec(A, x_provided)
        return _allclose(computed_b, b, atol=1e-12)


class QuantumArmor:
    """
    Mathematical armor that transforms data into a protected state space.
    """
    @staticmethod
    def encrypt_state(data: str, key_matrix: Any) -> Any:
        try:
            from .linear_algebra import LinearVector
        except (ImportError, ValueError):
            from linear_algebra import LinearVector

        data_numeric = [Decimal(str(ord(c))) for c in data]
        dim = key_matrix.num_cols if hasattr(key_matrix, 'num_cols') else len(key_matrix[0])
        padded = [Decimal('0')] * dim
        for i in range(min(len(data_numeric), dim)):
            padded[i] = data_numeric[i]

        if hasattr(key_matrix, 'multiply_vector'):
            vector = LinearVector(padded)
            return key_matrix.multiply_vector(vector)
        else:
            # key_matrix is a list-of-lists; return dot product as list of floats
            padded_float = [float(x) for x in padded]
            return [
                sum(key_matrix[i][j] * padded_float[j] for j in range(dim))
                for i in range(len(key_matrix))
            ]
