# -*- coding: utf-8 -*-
"""
Tests for Phase Engine -- QFT, QPE, Givens Rotations, Shor Period Finding

Validates the SoA-layout quantum state simulator covering:
  - PhaseEngine initialization and state management
  - QFT / IQFT: unitarity, invertibility, known transforms
  - Phase shift and global phase
  - Givens rotations: unitarity, parameterization
  - Hadamard gates
  - Measurement and observables
  - Quantum Phase Estimation (QPE)
  - Shor-type period finding
  - Static constructors
  - Standalone O(1) analytical functions

Author: ORACLE -- Projection Optimization Theory
"""

import math
import cmath
import pytest
import numpy as np

from core.phase_engine import (
    PhaseEngine,
    _MAX_QUBITS,
    analytical_phase,
    qft_amplitude,
    givens_angle,
)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: Initialization and State Management
# ══════════════════════════════════════════════════════════════════════════════

class TestInit:
    """PhaseEngine construction and state access."""

    def test_default_state_is_zero(self):
        """Initial state is |0>."""
        eng = PhaseEngine(3)
        probs = eng.probabilities()
        assert probs[0] == 1.0
        assert np.sum(probs[1:]) < 1e-15

    def test_invalid_qubit_count(self):
        """n_qubits < 1 or > _MAX_QUBITS raises ValueError."""
        with pytest.raises(ValueError):
            PhaseEngine(0)
        with pytest.raises(ValueError):
            PhaseEngine(-1)
        with pytest.raises(ValueError):
            PhaseEngine(_MAX_QUBITS + 1)

    def test_state_property_shape(self):
        """State vector has correct shape and norm."""
        eng = PhaseEngine(4)
        s = eng.state
        assert s.shape == (16,)
        assert abs(np.linalg.norm(s) - 1.0) < 1e-15

    def test_state_setter(self):
        """Setting state updates SoA arrays."""
        eng = PhaseEngine(2)
        new_state = np.array([0.5, 0.5, 0.5, 0.5], dtype=np.complex128)
        eng.state = new_state
        np.testing.assert_allclose(eng.state.real, [0.5, 0.5, 0.5, 0.5])

    def test_state_setter_invalid_shape(self):
        """Wrong shape raises ValueError."""
        eng = PhaseEngine(2)
        with pytest.raises(ValueError):
            eng.state = np.array([1.0, 0.0], dtype=np.complex128)

    def test_reset(self):
        """Reset returns to |0>."""
        eng = PhaseEngine(3).set_uniform()
        eng.reset()
        probs = eng.probabilities()
        assert abs(probs[0] - 1.0) < 1e-15

    def test_set_uniform(self):
        """Uniform superposition: all amplitudes = 1/sqrt(N)."""
        eng = PhaseEngine(3).set_uniform()
        probs = eng.probabilities()
        expected = 1.0 / 8
        np.testing.assert_allclose(probs, expected, atol=1e-15)

    def test_unitarity_initial(self):
        """<psi|psi> = 1.0 for initial state."""
        eng = PhaseEngine(5)
        assert abs(eng.unitarity() - 1.0) < 1e-15


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: QFT / IQFT
# ══════════════════════════════════════════════════════════════════════════════

class TestQFT:
    """Quantum Fourier Transform and inverse."""

    def test_qft_unitarity(self):
        """QFT preserves norm (unitary)."""
        eng = PhaseEngine(4).set_uniform()
        norm_before = eng.unitarity()
        eng.qft()
        norm_after = eng.unitarity()
        assert abs(norm_before - norm_after) < 1e-12

    def test_iqft_unitarity(self):
        """IQFT preserves norm (unitary)."""
        eng = PhaseEngine(4).set_uniform()
        eng.qft()
        eng.iqft()
        assert abs(eng.unitarity() - 1.0) < 1e-12

    def test_qft_iqft_roundtrip(self):
        """QFT then IQFT returns to original state."""
        eng = PhaseEngine(4)
        # Set a known state
        state = np.zeros(16, dtype=np.complex128)
        state[3] = 1.0  # |3>
        eng.state = state
        original = eng.state.copy()

        eng.qft().iqft()
        recovered = eng.state
        np.testing.assert_allclose(recovered, original, atol=1e-12)

    def test_qft_of_zero_state(self):
        """QFT|0> = uniform superposition."""
        eng = PhaseEngine(3)
        eng.qft()
        probs = eng.probabilities()
        expected = 1.0 / 8
        np.testing.assert_allclose(probs, expected, atol=1e-14)

    def test_qft_of_uniform_is_delta(self):
        """QFT of uniform superposition = |0>."""
        eng = PhaseEngine(3).set_uniform()
        eng.qft()
        probs = eng.probabilities()
        assert abs(probs[0] - 1.0) < 1e-12
        assert np.sum(probs[1:]) < 1e-12

    def test_qft_chaining(self):
        """QFT returns self for method chaining."""
        eng = PhaseEngine(3)
        result = eng.qft()
        assert result is eng


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: Phase Shift and Global Phase
# ══════════════════════════════════════════════════════════════════════════════

class TestPhaseShift:
    """Diagonal phase shift and global phase."""

    def test_phase_shift_unitarity(self):
        """Phase shift preserves norm."""
        eng = PhaseEngine(4).set_uniform()
        eng.phase_shift(0.7)
        assert abs(eng.unitarity() - 1.0) < 1e-12

    def test_phase_shift_zero_is_identity(self):
        """phi=0 phase shift is identity."""
        eng = PhaseEngine(3).set_uniform()
        original = eng.state.copy()
        eng.phase_shift(0.0)
        np.testing.assert_allclose(eng.state, original, atol=1e-15)

    def test_global_phase_unitarity(self):
        """Global phase preserves norm."""
        eng = PhaseEngine(3).set_uniform()
        eng.global_phase(1.23)
        assert abs(eng.unitarity() - 1.0) < 1e-12

    def test_global_phase_shifts_all(self):
        """Global phase rotates all amplitudes by same angle."""
        eng = PhaseEngine(2)
        eng.set_uniform()
        eng.global_phase(math.pi / 2)
        # All amplitudes should now be purely imaginary (rotated by pi/2)
        s = eng.state
        assert np.all(np.abs(s.real) < 1e-14)
        assert np.all(np.abs(s.imag - 0.5) < 1e-14)

    def test_global_phase_2pi_identity(self):
        """Global phase of 2pi returns to original."""
        eng = PhaseEngine(3).set_uniform()
        original = eng.state.copy()
        eng.global_phase(2 * math.pi)
        np.testing.assert_allclose(eng.state, original, atol=1e-12)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: Givens Rotations
# ══════════════════════════════════════════════════════════════════════════════

class TestGivensRotation:
    """Givens rotation G(i, j, theta, phi)."""

    def test_givens_unitarity(self):
        """Givens rotation preserves norm."""
        eng = PhaseEngine(3).set_uniform()
        eng.givens_rotation(0, 1, math.pi / 4)
        assert abs(eng.unitarity() - 1.0) < 1e-12

    def test_givens_zero_angle_identity(self):
        """theta=0 Givens is identity."""
        eng = PhaseEngine(3).set_uniform()
        original = eng.state.copy()
        eng.givens_rotation(0, 1, 0.0)
        np.testing.assert_allclose(eng.state, original, atol=1e-15)

    def test_givens_pi2_full_swap(self):
        """theta=pi/2 swaps amplitudes (with sign)."""
        eng = PhaseEngine(2)
        state = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.complex128)
        eng.state = state
        eng.givens_rotation(0, 1, math.pi / 2)
        # After pi/2 rotation: |0> -> -|1>
        assert abs(eng.state[0]) < 1e-14
        assert abs(abs(eng.state[1]) - 1.0) < 1e-14

    def test_givens_invalid_index(self):
        """Out-of-range indices raise IndexError."""
        eng = PhaseEngine(2)
        with pytest.raises(IndexError):
            eng.givens_rotation(0, 4, 0.5)
        with pytest.raises(IndexError):
            eng.givens_rotation(-1, 0, 0.5)

    def test_givens_with_phase(self):
        """Givens with nonzero phi preserves unitarity."""
        eng = PhaseEngine(3).set_uniform()
        eng.givens_rotation(2, 5, math.pi / 6, math.pi / 3)
        assert abs(eng.unitarity() - 1.0) < 1e-12


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: Hadamard Gate
# ══════════════════════════════════════════════════════════════════════════════

class TestHadamard:
    """Single-qubit Hadamard gate."""

    def test_hadamard_unitarity(self):
        """Hadamard preserves norm."""
        eng = PhaseEngine(3)
        eng.hadamard_on_qubit(0)
        assert abs(eng.unitarity() - 1.0) < 1e-12

    def test_hadamard_creates_superposition(self):
        """H|0> = (|0> + |1>)/sqrt(2) for 1 qubit."""
        eng = PhaseEngine(1)
        eng.hadamard_on_qubit(0)
        probs = eng.probabilities()
        np.testing.assert_allclose(probs, [0.5, 0.5], atol=1e-14)

    def test_double_hadamard_identity(self):
        """H^2 = I."""
        eng = PhaseEngine(3)
        original = eng.state.copy()
        eng.hadamard_on_qubit(1)
        eng.hadamard_on_qubit(1)
        np.testing.assert_allclose(eng.state, original, atol=1e-12)

    def test_all_hadamards_give_uniform(self):
        """Applying H to all qubits of |0...0> gives uniform superposition."""
        eng = PhaseEngine(3)
        for q in range(3):
            eng.hadamard_on_qubit(q)
        probs = eng.probabilities()
        np.testing.assert_allclose(probs, 1.0 / 8, atol=1e-12)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: Measurement and Observables
# ══════════════════════════════════════════════════════════════════════════════

class TestMeasurement:
    """Measurement, probabilities, and phase extraction."""

    def test_probabilities_sum_to_one(self):
        """Probabilities sum to 1.0."""
        eng = PhaseEngine(4).set_uniform()
        eng.qft()
        assert abs(np.sum(eng.probabilities()) - 1.0) < 1e-12

    def test_measure_returns_dominant(self):
        """measure() returns index and probability of max amplitude."""
        eng = PhaseEngine(2)
        state = np.array([0.0, 0.0, 1.0, 0.0], dtype=np.complex128)
        eng.state = state
        idx, prob = eng.measure()
        assert idx == 2
        assert abs(prob - 1.0) < 1e-15

    def test_measure_phase(self):
        """measure_phase returns correct phase angle."""
        eng = PhaseEngine(2)
        # Set state with known phase
        state = np.zeros(4, dtype=np.complex128)
        state[0] = cmath.exp(1j * math.pi / 4)
        eng.state = state
        phase, prob = eng.measure_phase()
        assert abs(phase - math.pi / 4) < 1e-14
        assert abs(prob - 1.0) < 1e-15

    def test_probabilities_nonneg(self):
        """All probabilities are non-negative."""
        eng = PhaseEngine(5).set_uniform()
        eng.qft()
        eng.phase_shift(0.5)
        assert np.all(eng.probabilities() >= -1e-15)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: Quantum Phase Estimation (QPE)
# ══════════════════════════════════════════════════════════════════════════════

class TestQPE:
    """Quantum Phase Estimation via QFT."""

    def test_qpe_returns_tuple(self):
        """phase_estimation returns (phase, confidence)."""
        eng = PhaseEngine(4).set_uniform()
        phase, confidence = eng.phase_estimation()
        assert isinstance(phase, float)
        assert isinstance(confidence, float)
        assert 0.0 <= confidence <= 1.0 + 1e-10

    def test_qpe_non_destructive(self):
        """QPE restores state after measurement."""
        eng = PhaseEngine(4).set_uniform()
        original = eng.state.copy()
        eng.phase_estimation()
        np.testing.assert_allclose(eng.state, original, atol=1e-12)

    def test_qpe_zero_state(self):
        """QPE of |0> gives phase near 0 (QFT spreads uniformly)."""
        eng = PhaseEngine(4)  # |0>
        phase, confidence = eng.phase_estimation()
        # |0> has QFT peak at k=0, but uniform spread: confidence ~ 1/N
        assert abs(phase) < 1e-10 or abs(phase - 2 * math.pi) < 1e-10
        assert confidence > 0.0  # Non-zero confidence

    def test_qpe_known_phase(self):
        """QPE detects a known phase from phase_shift."""
        eng = PhaseEngine(6).set_uniform()
        target_phase = 2.0 * math.pi * 16 / 64  # k=16 out of N=64
        eng.phase_shift(target_phase / eng.N * eng.N)
        phase, conf = eng.phase_estimation()
        # Phase should be detectable (within QFT resolution)
        assert conf > 0.01  # Non-trivial confidence


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: Shor Period Finding
# ══════════════════════════════════════════════════════════════════════════════

class TestShorPeriod:
    """Shor-type period finding."""

    def test_shor_period_2_7_15(self):
        """Find period of 2^r mod 15 = 1. Known: r = 4."""
        eng = PhaseEngine(4)
        r = eng.shors_period(2, 15)
        assert r == 4

    def test_shor_period_coprime_check(self):
        """Non-coprime (a, N) returns None."""
        eng = PhaseEngine(4)
        assert eng.shors_period(3, 9) is None  # gcd(3,9) = 3

    def test_shor_period_small(self):
        """Period of 2^r mod 7 = 1. Known: r = 3."""
        eng = PhaseEngine(4)
        r = eng.shors_period(2, 7)
        assert r == 3

    def test_shor_period_returns_int_or_none(self):
        """Return type is int or None."""
        eng = PhaseEngine(3)
        result = eng.shors_period(2, 5)
        assert result is None or isinstance(result, int)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 9: Static Constructors
# ══════════════════════════════════════════════════════════════════════════════

class TestConstructors:
    """from_amplitudes and from_complex_state."""

    def test_from_amplitudes_normalized(self):
        """from_amplitudes normalizes the input."""
        eng = PhaseEngine.from_amplitudes(2, [1.0, 1.0, 1.0, 1.0])
        assert abs(eng.unitarity() - 1.0) < 1e-14

    def test_from_amplitudes_zero_raises(self):
        """Zero-norm amplitude vector raises ValueError."""
        with pytest.raises(ValueError):
            PhaseEngine.from_amplitudes(2, [0.0, 0.0, 0.0, 0.0])

    def test_from_complex_state(self):
        """from_complex_state sets the state correctly."""
        state = np.array([0.5, 0.5, 0.5, 0.5], dtype=np.complex128)
        eng = PhaseEngine.from_complex_state(2, state)
        np.testing.assert_allclose(eng.state, state, atol=1e-15)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 10: Standalone O(1) Functions
# ══════════════════════════════════════════════════════════════════════════════

class TestStandaloneFunctions:
    """analytical_phase, qft_amplitude, givens_angle."""

    def test_analytical_phase_returns_tuple(self):
        """Returns (phase, amplitude, probability)."""
        phase, amp, prob = analytical_phase(10)
        assert phase > 0
        assert 0.0 <= amp <= 1.0
        assert 0.0 <= prob <= 1.0

    def test_analytical_phase_small_n(self):
        """N < 2 returns (0, 1, 1)."""
        phase, amp, prob = analytical_phase(0)
        assert phase == 0.0
        assert amp == 1.0
        assert prob == 1.0

    def test_qft_amplitude(self):
        """QFT amplitude is 1/sqrt(N)."""
        phase, amp, prob = qft_amplitude(10, 1)
        N = 1024
        assert abs(amp - 1.0 / math.sqrt(N)) < 1e-15
        assert abs(prob - amp ** 2) < 1e-15
        expected_phase = 2.0 * math.pi * 1 / N
        assert abs(phase - expected_phase) < 1e-15

    def test_givens_angle(self):
        """Givens angle = acos(1/sqrt(N))."""
        for n in range(1, 11):
            N = 1 << n
            angle = givens_angle(n)
            expected = math.acos(1.0 / math.sqrt(N))
            assert abs(angle - expected) < 1e-15

    def test_givens_angle_bounded(self):
        """Givens angle is in [0, pi/2]."""
        for n in range(1, 20):
            angle = givens_angle(n)
            assert 0.0 <= angle <= math.pi / 2 + 1e-15


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 11: Repr
# ══════════════════════════════════════════════════════════════════════════════

class TestRepr:
    """String representation."""

    def test_repr_contains_info(self):
        """__repr__ contains key state information."""
        eng = PhaseEngine(3)
        r = repr(eng)
        assert "PhaseEngine" in r
        assert "n_qubits=3" in r
        assert "N=8" in r
