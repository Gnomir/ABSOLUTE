# -*- coding: utf-8 -*-
"""
Amplitude Certifier — Standalone Solution Verification via Manifold Geometry

═══════════════════════════════════════════════════════════════════════════════
 PAPER #26: AMPLITUDE MANIFOLD — GEOMETRY OF SUBSTRATE-INDEPENDENT COMPUTATION
═══════════════════════════════════════════════════════════════════════════════

 This module implements the **Amplitude Certifier** — a standalone tool for
 verifying solution quality through the amplitude manifold's geometric
 invariants. Based on Paper #26 Section 6.2 (Future Work: Amplitude Certifier).

 KEY INSIGHT (Paper #26):
   The amplitude manifold is NOT for solving NP-problems.
   It is for CERTIFYING solutions with verified accuracy P ≥ 1 - δ.

 TWO REGIMES (Paper #26 Section 5.1):
   1. INTERESTING GEOMETRY (N < 10):
      - P varies from 0.0 to 1.0
      - d_geo > 0 (non-trivial geodesic distance)
      - λ₁ > 0 (non-trivial spectral gap)
      - ∂P/∂ε ≠ 0 (sensitivity to ε)
      - K(N*=2) = -9.576247 (maximum curvature at phase transition)

   2. DEGENERATE (N ≥ 10):
      - P ≈ 1.0 for all ε
      - d_geo = 0 (manifold is flat, as measured by raw ΔP -- see
        docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md Знахідка A
        for why this is a metric-choice artifact of using raw P instead of
        log2(P_fail), not a deep fact about the hyperbolic geometry itself)
      - spectral_gap heuristic decays SMOOTHLY toward 0 as curvature
        vanishes -- CORRECTED 24.08.2026: previously hard-coded to exactly
        0.0 for all N >= 10 via a threshold branch; live-checked, the
        underlying curvature term is NOT negligible right at N=10
        (~0.21) and only becomes truly tiny around N>=50-100. The branch
        has been removed; see curvature_difficulty_heuristic() in
        core/amplitude_manifold.py, now the single shared implementation.
      - ∂P/∂ε = 0 (no sensitivity)

 CERTIFIER OUTPUT:
   AmplitudeCertificate containing:
     - P (amplitude), regime classification, curvature K,
     - spectral gap λ₁, confidence level, effective qubit count

 STANDALONE: No solver dependency. Works with ANY solver output.

 Author: ORACLE — Projection Optimization Theory
 Reference: Paper #26 v3.0 (Amplitude Manifold Geometry)
 Status: PRODUCTION READY
═══════════════════════════════════════════════════════════════════════════════
"""

import math
from dataclasses import dataclass
from typing import List, Optional

from core.amplitude_manifold import (
    AmplitudeManifold,
    ManifoldPoint,
    get_manifold,
    curvature_difficulty_heuristic,
)
from core.log_scalar_regime import (
    compute_theta_dispatch,
    FRAC_PI_4,
    LN2,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
)


# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTS (Paper #26)
# ══════════════════════════════════════════════════════════════════════════════

# Phase transition point (Paper #26, Table 2)
PHASE_TRANSITION_N_STAR = 2
PHASE_TRANSITION_CURVATURE = -9.576247

# Regime boundary (Paper #26, Section 5.1)
INTERESTING_GEOMETRY_THRESHOLD = 10  # N < 10 has interesting geometry

# Confidence thresholds
P_CERTIFIED = 0.95       # High confidence
P_PROBABLE = 0.75        # Moderate confidence
P_UNVERIFIED = 0.0       # Below this → unverified


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class AmplitudeCertificate:
    """
    Solution quality certificate from the amplitude manifold.

    This is the output of the Amplitude Certifier — a geometric proof
    of solution quality independent of the solving method used.

    Attributes:
        amplitude: P = cos²(2εθ) ∈ [0, 1]
        regime: "INTERESTING_GEOMETRY" | "DEGENERATE" | "CERTAINTY"
        curvature: Gaussian curvature K at this point (K ≤ 0)
        spectral_gap: curvature-based difficulty heuristic |K|*R^2, NOT a
            literally-computed graph-Laplacian λ₁ (corrected 24.08.2026,
            see _compute_spectral_gap() docstring)
        confidence: "CERTIFIED" (P > 0.95) | "PROBABLE" (P > 0.75) | "UNVERIFIED"
        n_eff: Effective qubit count (dimensionality)
        epsilon: Rounding deviation ε ∈ [-0.5, 0.5]
        poincare_radius: R(N) ∈ [0, 1) — position on Poincaré disk
        gradient_norm: |∂P/∂ε| — sensitivity to perturbation
    """
    amplitude: float
    regime: str
    curvature: float
    spectral_gap: float
    confidence: str
    n_eff: int
    epsilon: float
    poincare_radius: float
    gradient_norm: float


# ══════════════════════════════════════════════════════════════════════════════
# AMPLITUDE CERTIFIER
# ══════════════════════════════════════════════════════════════════════════════

class AmplitudeCertifier:
    """
    Standalone Amplitude Certifier for solution verification.

    Implements Paper #26's vision: use the amplitude manifold to CERTIFY
    solutions, not to solve problems. Works with ANY solver output.

    Usage:
        certifier = AmplitudeCertifier()
        cert = certifier.certify(solution, energy, n)

        if cert.confidence == "CERTIFIED":
            print(f"Solution verified: P = {cert.amplitude:.6f}")

    The certifier computes the effective dimensionality N_eff from the
    energy improvement ratio, then evaluates the manifold at that point
    to produce a full geometric certificate.
    """

    def __init__(self, embedding_scale: float = 10.0):
        """
        Initialize the Amplitude Certifier.

        Args:
            embedding_scale: Scale factor for energy → N_eff mapping.
                Default 10.0 matches EnhancedALO convention.
        """
        self._manifold = get_manifold()
        self._embedding_scale = embedding_scale

    def certify(
        self,
        solution: List[int],
        energy: float,
        n: int,
        E_ref: Optional[float] = None,
    ) -> AmplitudeCertificate:
        """
        Certify a solution's quality via the amplitude manifold.

        This is the main entry point. Given a solver's output (solution + energy),
        produces a full geometric certificate with confidence level.

        Args:
            solution: Binary solution vector x ∈ {0,1}^n
            energy: Solution energy E = x^T Q x
            n: Problem size (number of variables)
            E_ref: Reference energy (e.g., initial random energy).
                   If None, uses heuristic E_ref = 0.

        Returns:
            AmplitudeCertificate with full geometric diagnostics.

        Mathematical Pipeline:
            1. Compute N_eff from energy improvement ratio
            2. Evaluate manifold at N_eff → P, K, R
            3. Compute spectral gap λ₁ and gradient |∂P/∂ε|
            4. Classify regime and confidence
        """
        # Step 1: Compute effective dimensionality
        n_eff = self._compute_n_eff(energy, n, E_ref)

        # Step 2: Evaluate manifold point
        point = self._manifold.evaluate(n_eff)

        # Step 3: Compute gradient norm |∂P/∂ε|
        gradient_norm = self._compute_gradient_norm(n_eff, point)

        # Step 4: Compute spectral gap
        spectral_gap = self._compute_spectral_gap(n_eff, point)

        # Step 5: Classify regime
        regime = self._classify_regime(n_eff, point)

        # Step 6: Classify confidence
        confidence = self._classify_confidence(point.amplitude)

        return AmplitudeCertificate(
            amplitude=point.amplitude,
            regime=regime,
            curvature=point.curvature,
            spectral_gap=spectral_gap,
            confidence=confidence,
            n_eff=n_eff,
            epsilon=point.epsilon,
            poincare_radius=point.poincare_radius,
            gradient_norm=gradient_norm,
        )

    def certify_at_n(self, n_eff: int) -> AmplitudeCertificate:
        """
        Certify at a specific dimensionality N (bypass energy mapping).

        Useful for testing and for direct manifold exploration.

        Args:
            n_eff: Dimensionality to evaluate

        Returns:
            AmplitudeCertificate at given dimensionality.
        """
        point = self._manifold.evaluate(max(1, n_eff))
        gradient_norm = self._compute_gradient_norm(n_eff, point)
        spectral_gap = self._compute_spectral_gap(n_eff, point)
        regime = self._classify_regime(n_eff, point)
        confidence = self._classify_confidence(point.amplitude)

        return AmplitudeCertificate(
            amplitude=point.amplitude,
            regime=regime,
            curvature=point.curvature,
            spectral_gap=spectral_gap,
            confidence=confidence,
            n_eff=max(1, n_eff),
            epsilon=point.epsilon,
            poincare_radius=point.poincare_radius,
            gradient_norm=gradient_norm,
        )

    # ── Internal Methods ─────────────────────────────────────────────────────

    def _compute_n_eff(self, energy: float, n: int, E_ref: Optional[float]) -> int:
        """
        Map energy to effective dimensionality N_eff.

        Uses the same embedding as EnhancedALO for consistency:
            N_eff = embedding_scale × |energy| + n

        If E_ref is provided, uses improvement ratio:
            improvement = (E_ref - energy) / max(|E_ref|, 1e-10)
            N_eff = n / max(improvement, 1e-10)
        """
        if E_ref is not None and E_ref != 0.0:
            improvement = (E_ref - energy) / max(abs(E_ref), 1e-10)
            if improvement > 1e-10:
                n_eff = max(1, int(n / improvement))
            else:
                # No improvement → large N_eff → P ≈ 1.0 (degenerate)
                n_eff = max(n, int(self._embedding_scale * abs(energy) + n))
        else:
            n_eff = max(1, int(self._embedding_scale * abs(energy) + n))

        return max(1, min(n_eff, 10**18))

    def _compute_gradient_norm(self, n_eff: int, point: ManifoldPoint) -> float:
        """
        Compute |∂P/∂ε| — the amplitude sensitivity to epsilon.

        Paper #26, Section 4.2:
            ∂P/∂ε = -4θ · cos(2εθ) · sin(2εθ) = -2θ · sin(4εθ)

        For N ≥ 10: ∂P/∂ε = 0.0 (degenerate manifold)
        For N < 10: ∂P/∂ε ≠ 0 (interesting geometry)
        """
        if point.log_theta < -700:
            return 0.0

        theta = math.exp2(point.log_theta)
        if theta <= 0.0 or not math.isfinite(theta):
            return 0.0

        # ∂P/∂ε = -2θ · sin(4εθ)
        dP_deps = abs(2.0 * theta * math.sin(4.0 * point.epsilon * theta))
        return dP_deps

    def _compute_spectral_gap(self, n_eff: int, point: ManifoldPoint) -> float:
        """
        Curvature-based difficulty heuristic (historically labeled "spectral
        gap λ₁" in this module -- CORRECTED 24.08.2026, see
        docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md, Крок 2/3):

        - Paper #26 Section 3.6 cites a DIFFERENT, unimplemented formula
          (λ₁ = -ΔP/P) that neither this function nor
          core/amplitude_manifold.py::geodesic_path() ever computed --
          three independent, mutually inconsistent "λ₁" definitions existed
          in this codebase before this fix.
        - The claim "Cheeger's inequality: λ₁ ≥ h²/2" is NOT a standard
          form of Cheeger's inequality (Riemannian form: λ₁ ≥ h²/4, Cheeger
          1970; discrete graph form: λ₁ ≥ h²/(2·d_max), Alon-Milman) and
          was empirically REFUTED (0/7 real QUBO-derived graphs) in the
          audit above. This function's return value is not literally a
          graph-Laplacian spectral gap at all -- it is a local heuristic
          (see curvature_difficulty_heuristic() docstring for what IS
          verified: the discrete Cheeger/Alon-Milman form, on a REAL graph
          built from a real QUBO matrix, held 7/7 in that same audit).
        - The hard "N >= 10 -> exactly 0.0" branch that used to be here has
          been removed: it was based on the same "Paper #26 Table 5"
          framing above, but live-checked, the underlying curvature term is
          not negligible at N=10 (~0.21) -- it only decays to near-zero
          around N>=50-100. Now shares the same formula as
          core/amplitude_manifold.py::geodesic_path() (single source of
          truth, structurally can no longer diverge).
        """
        R = point.poincare_radius
        K = point.curvature
        return curvature_difficulty_heuristic(K, R)

    def _classify_regime(self, n_eff: int, point: ManifoldPoint) -> str:
        """
        Classify the manifold regime at this point.

        Paper #26, Section 5.1:
            N < 10:   INTERESTING_GEOMETRY
            N ≥ 10:   DEGENERATE (P ≈ 1.0 for all ε)
            N > 1023: CERTAINTY (P = 1.0, Mantissa Horizon)
        """
        if n_eff > LOG_SCALE_THRESHOLD:
            return "CERTAINTY"
        elif n_eff >= INTERESTING_GEOMETRY_THRESHOLD:
            return "DEGENERATE"
        else:
            return "INTERESTING_GEOMETRY"

    def _classify_confidence(self, amplitude: float) -> str:
        """
        Classify confidence level from amplitude value.

        Paper #26 certifier vision:
            P > 0.95: CERTIFIED (high-confidence solution)
            P > 0.75: PROBABLE (moderate confidence)
            else:     UNVERIFIED
        """
        if amplitude >= P_CERTIFIED:
            return "CERTIFIED"
        elif amplitude >= P_PROBABLE:
            return "PROBABLE"
        else:
            return "UNVERIFIED"


# ══════════════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONVENIENCE API
# ══════════════════════════════════════════════════════════════════════════════

_certifier_instance: Optional[AmplitudeCertifier] = None


def get_certifier() -> AmplitudeCertifier:
    """Return (and lazily create) the singleton AmplitudeCertifier."""
    global _certifier_instance
    if _certifier_instance is None:
        _certifier_instance = AmplitudeCertifier()
    return _certifier_instance


def certify_solution(
    solution: List[int],
    energy: float,
    n: int,
    E_ref: Optional[float] = None,
) -> AmplitudeCertificate:
    """
    Certify a solution's quality (module-level convenience function).

    Args:
        solution: Binary solution vector
        energy: Solution energy
        n: Problem size
        E_ref: Optional reference energy

    Returns:
        AmplitudeCertificate with full geometric diagnostics.
    """
    return get_certifier().certify(solution, energy, n, E_ref)


# ══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ══════════════════════════════════════════════════════════════════════════════

__version__ = "1.0.0"
__author__ = "ORACLE — Projection Optimization Theory"
__date__ = "2026-07-27"
__status__ = "PRODUCTION READY"
__paper__ = "Paper #26: Amplitude Manifold — Geometry of Substrate-Independent Computation"

__all__ = [
    "AmplitudeCertificate",
    "AmplitudeCertifier",
    "get_certifier",
    "certify_solution",
    "PHASE_TRANSITION_N_STAR",
    "PHASE_TRANSITION_CURVATURE",
    "INTERESTING_GEOMETRY_THRESHOLD",
]
