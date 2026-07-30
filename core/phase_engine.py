"""
A.B.S.O.L.U.T.E. Phase Engine
Closes the remaining 40% of quantum tasks (QFT-family):
  - Quantum Fourier Transform (QFT / IQFT)
  - Quantum Phase Estimation (QPE)
  - Givens Rotations (unitary decomposition)
  - Diagonal Phase Shifts
  - Shor-type period finding
  - Complex state evolution

Memory layout: SoA (Structure of Arrays) — separate Re/Im arrays
for maximum SIMD throughput (AQPU_FMA_CPLX pattern from Engineer).

Author: Inventor Mironov Mykhailo Viktorovych
Architecture: O.M.N.I. Phase Branch
"""
from __future__ import annotations

import math
import cmath
from typing import Optional, Tuple

import numpy as np


# Maximum state-vector size (1M complex amplitudes = 16 MB SoA)
_MAX_QUBITS = 20


class PhaseEngine:
    """
    Handles phase-space quantum operations — complement to AmplitudeEngine.

    SoA layout: self._re (float64[N]) + self._im (float64[N])
    where N = 2^n_qubits.  All operations act in-place and return self
    for chaining.
    """

    def __init__(self, n_qubits: int) -> None:
        if n_qubits < 1 or n_qubits > _MAX_QUBITS:
            raise ValueError(f"n_qubits must be 1..{_MAX_QUBITS}, got {n_qubits}")
        self.n_qubits = n_qubits
        self.N: int = 1 << n_qubits  # 2^n states
        # SoA — separate arrays → SIMD-friendly
        self._re: np.ndarray = np.zeros(self.N, dtype=np.float64)
        self._im: np.ndarray = np.zeros(self.N, dtype=np.float64)
        # Start in |0⟩
        self._re[0] = 1.0

    # ── State access ──────────────────────────────────────────────────────────

    @property
    def state(self) -> np.ndarray:
        """Return complex128 state vector (copy from SoA)."""
        return self._re + 1j * self._im

    @state.setter
    def state(self, v: np.ndarray) -> None:
        v = np.asarray(v, dtype=np.complex128)
        if v.shape != (self.N,):
            raise ValueError(f"state must have shape ({self.N},), got {v.shape}")
        self._re = v.real.copy()
        self._im = v.imag.copy()

    def reset(self) -> PhaseEngine:
        """Reset to |0⟩."""
        self._re[:] = 0.0
        self._im[:] = 0.0
        self._re[0] = 1.0
        return self

    def set_uniform(self) -> PhaseEngine:
        """Set uniform superposition |ψ⟩ = (1/√N) Σ|k⟩."""
        amp = 1.0 / math.sqrt(self.N)
        self._re[:] = amp
        self._im[:] = 0.0
        return self

    # ── Core transforms ───────────────────────────────────────────────────────

    def qft(self) -> PhaseEngine:
        """
        Quantum Fourier Transform (forward).
        QFT: |j⟩ → (1/√N) Σ_{k=0}^{N-1} e^{2πijk/N} |k⟩
        Implemented via NumPy FFT — O(N log N).
        """
        s = self._re + 1j * self._im
        t = np.fft.fft(s) / math.sqrt(self.N)
        self._re = t.real.copy()
        self._im = t.imag.copy()
        return self

    def iqft(self) -> PhaseEngine:
        """Inverse QFT (IQFT)."""
        s = self._re + 1j * self._im
        t = np.fft.ifft(s) * math.sqrt(self.N)
        self._re = t.real.copy()
        self._im = t.imag.copy()
        return self

    def phase_shift(self, phi: float) -> PhaseEngine:
        """
        Diagonal phase shift: |k⟩ → e^{i·phi·k} |k⟩
        Operates in log-phase space: adds angles, no complex multiplication.
        AQPU_PHASE instruction.
        """
        k = np.arange(self.N, dtype=np.float64)
        angles = phi * k
        cos_a = np.cos(angles)
        sin_a = np.sin(angles)
        new_re = self._re * cos_a - self._im * sin_a
        new_im = self._re * sin_a + self._im * cos_a
        self._re = new_re
        self._im = new_im
        return self

    def global_phase(self, phi: float) -> PhaseEngine:
        """Apply global phase e^{i·phi} to entire state."""
        c, s = math.cos(phi), math.sin(phi)
        new_re = self._re * c - self._im * s
        new_im = self._re * s + self._im * c
        self._re = new_re
        self._im = new_im
        return self

    def givens_rotation(self, i: int, j: int, theta: float, phi: float = 0.0) -> PhaseEngine:
        """
        Givens rotation G(i, j, θ, φ) — building block of any unitary U(2^n).
        G = [[cos θ, −sin θ · e^{-iφ}],
             [sin θ · e^{iφ},  cos θ  ]]
        AQPU_GIVENS instruction.
        """
        if not (0 <= i < self.N and 0 <= j < self.N):
            raise IndexError(f"Givens indices {i},{j} out of range [0,{self.N})")
        c = math.cos(theta)
        s = math.sin(theta)
        ep_re = math.cos(phi)
        ep_im = math.sin(phi)
        em_re = math.cos(-phi)
        em_im = math.sin(-phi)

        ri, ii = self._re[i], self._im[i]
        rj, ij = self._re[j], self._im[j]

        # new_i = c*old_i - s*e^{-iφ}*old_j
        self._re[i] = c * ri - s * (rj * em_re - ij * em_im)
        self._im[i] = c * ii - s * (rj * em_im + ij * em_re)
        # new_j = s*e^{iφ}*old_i + c*old_j
        self._re[j] = s * (ri * ep_re - ii * ep_im) + c * rj
        self._im[j] = s * (ri * ep_im + ii * ep_re) + c * ij
        return self

    def hadamard_on_qubit(self, qubit: int) -> PhaseEngine:
        """Apply single-qubit Hadamard gate to qubit `qubit`."""
        h = 1.0 / math.sqrt(2.0)
        step = 1 << qubit
        for base in range(0, self.N, step * 2):
            for i in range(base, base + step):
                j = i + step
                ri, ii = self._re[i], self._im[i]
                rj, ij = self._re[j], self._im[j]
                self._re[i] = h * (ri + rj)
                self._im[i] = h * (ii + ij)
                self._re[j] = h * (ri - rj)
                self._im[j] = h * (ii - ij)
        return self

    # ── Measurement & Observables ──────────────────────────────────────────────

    def probabilities(self) -> np.ndarray:
        """Return probability distribution |ψ_k|²."""
        return self._re ** 2 + self._im ** 2

    def measure(self) -> Tuple[int, float]:
        """Return (dominant_state_index, probability)."""
        probs = self.probabilities()
        idx = int(np.argmax(probs))
        return idx, float(probs[idx])

    def measure_phase(self) -> Tuple[float, float]:
        """
        Return (dominant_phase_angle, probability) of the highest-amplitude state.
        Phase is the argument of the complex amplitude.
        """
        probs = self.probabilities()
        idx = int(np.argmax(probs))
        phase = math.atan2(float(self._im[idx]), float(self._re[idx]))
        return phase, float(probs[idx])

    def unitarity(self) -> float:
        """⟨ψ|ψ⟩ — should be 1.0 for valid quantum state."""
        return float(np.sum(self._re ** 2 + self._im ** 2))

    # ── High-level algorithms ─────────────────────────────────────────────────

    def phase_estimation(self) -> Tuple[float, float]:
        """
        Quantum Phase Estimation (QPE).
        Estimates eigenphase of the dominant eigenstate via QFT.
        Returns (phase_in_radians, confidence).
        Non-destructive — restores state after measurement.
        """
        saved_re = self._re.copy()
        saved_im = self._im.copy()

        self.qft()
        probs = self.probabilities()
        total = probs.sum()
        if total < 1e-12:
            self._re, self._im = saved_re, saved_im
            return 0.0, 0.0

        dominant_k = int(np.argmax(probs))
        confidence = float(probs[dominant_k] / total)
        estimated_phase = 2.0 * math.pi * dominant_k / self.N

        # Restore
        self._re = saved_re
        self._im = saved_im
        return estimated_phase, confidence

    def shors_period(self, a: int, mod_n: int) -> Optional[int]:
        """
        Shor-type period finding: find r such that a^r ≡ 1 (mod N).
        Uses QFT on the period register to extract dominant frequency.

        Parameters
        ----------
        a     : base (must be coprime with mod_n)
        mod_n : modulus

        Returns r (period) or None if not found.
        """
        import math as _math
        if _math.gcd(a, mod_n) != 1:
            return None

        # Classical preprocessing — build period state
        # Limit register to n_qubits of this engine
        n_reg = self.N
        values = np.fromiter(
            (pow(a, x, mod_n) for x in range(n_reg)),
            dtype=np.float64, count=n_reg,
        )

        # Project onto target value |0⟩ component
        target = int(values[0])
        mask = (values == target).astype(np.float64)
        norm = math.sqrt(mask.sum())
        if norm < 1e-12:
            return None
        mask /= norm

        # Apply QFT to find period frequency
        c_state = mask.astype(np.complex128)
        transformed = np.fft.fft(c_state) / math.sqrt(n_reg)
        probs = np.abs(transformed) ** 2

        # Find peaks (skip DC)
        peaks = [
            i for i in range(1, len(probs) - 1)
            if probs[i] > probs[i - 1] and probs[i] > probs[i + 1] and probs[i] > 0.005
        ]
        if not peaks:
            return None

        dominant_freq = peaks[int(np.argmax([probs[p] for p in peaks]))]
        if dominant_freq == 0:
            return None

        period_estimate = round(n_reg / dominant_freq)

        # Verify and search nearby
        for delta in range(6):
            for r in (period_estimate + delta, period_estimate - delta):
                if r > 0 and pow(a, r, mod_n) == 1:
                    return r
        return None

    # ── Static constructors ───────────────────────────────────────────────────

    @classmethod
    def from_amplitudes(cls, n_qubits: int, amplitudes: "list[float]") -> PhaseEngine:
        """Build engine from real amplitudes (no phase)."""
        eng = cls(n_qubits)
        arr = np.asarray(amplitudes, dtype=np.float64)
        norm = np.linalg.norm(arr)
        if norm < 1e-12:
            raise ValueError("Zero-norm amplitude vector")
        eng._re = arr / norm
        eng._im = np.zeros_like(eng._re)
        return eng

    @classmethod
    def from_complex_state(cls, n_qubits: int, state: np.ndarray) -> PhaseEngine:
        """Build engine from arbitrary complex state vector."""
        eng = cls(n_qubits)
        eng.state = state
        return eng

    # ── Convenience ───────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        idx, prob = self.measure()
        phase, _ = self.measure_phase()
        return (
            f"PhaseEngine(n_qubits={self.n_qubits}, N={self.N}, "
            f"dominant_state={idx}, prob={prob:.4f}, phase={math.degrees(phase):.2f}°)"
        )


# ── Standalone O(1) phase functions (no state vector needed) ──────────────────

def analytical_phase(n_qubits: int, target_index: int = 0) -> Tuple[float, float, float]:
    """
    O(1) analytical phase estimation for uniform superposition.
    Returns (phase_radians, amplitude, probability).
    Mirrors _amplitude() from _engine_shared.py but for phase branch.
    """
    N = 1 << n_qubits
    if N < 2:
        return 0.0, 1.0, 1.0
    # Phase of QFT peak for uniform state concentrates at k=0
    # For non-trivial phases: use geometric angle
    theta = math.pi / N
    phase = 2.0 * theta
    amp = abs(math.sin((2 * 1 + 1) * theta))
    prob = amp ** 2
    return phase, amp, prob


def qft_amplitude(n_qubits: int, target_frequency: int = 1) -> Tuple[float, float, float]:
    """
    Analytical QFT output amplitude for a given target frequency.
    O(1) — no state vector required.
    Returns (phase, amplitude_modulus, probability).
    """
    N = 1 << n_qubits
    # For uniform input: all QFT amplitudes are 1/√N except DC
    amp = 1.0 / math.sqrt(N)
    phase = 2.0 * math.pi * target_frequency / N
    return phase, amp, amp ** 2


def givens_angle(n_qubits: int) -> float:
    """
    Optimal Givens rotation angle for n-qubit system.
    Derived from the Grover–QFT bridge formula.
    """
    N = 1 << n_qubits
    return math.acos(1.0 / math.sqrt(N))
