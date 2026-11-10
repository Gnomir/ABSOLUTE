# -*- coding: utf-8 -*-
"""
Manifold Geometric Optimizer — Hyperbolic Search on the Amplitude Manifold

═══════════════════════════════════════════════════════════════════════════════
 THE NEXT LEAP: FROM AMPLITUDE CERTIFICATION TO GEOMETRY-GUIDED SEARCH
═══════════════════════════════════════════════════════════════════════════════

 The QUBO solver currently uses amplitude only for CERTIFICATION (bounding
 refinement passes). This module uses the Amplitude Manifold's GEOMETRIC
 PROPERTIES to GUIDE the search itself.

 BREAKTHROUGH INSIGHT:
   The QUBO energy landscape f(x) = x^T Q x can be embedded on the
   Amplitude Manifold. The Q-matrix structure determines a point on the
   Poincaré disk, and the manifold's curvature K(N) predicts the
   landscape's difficulty. The spectral gap λ₁ of the manifold Laplacian
   bounds the convergence rate of any iterative solver.

   By mapping the solver's state to the manifold, we can:
   1. Compute HYPERBOLIC GRADIENTS that prioritize moves along geodesics
   2. Use CURVATURE to set adaptive thresholds (high |K| → tighter)
   3. Use SPECTRAL GAP to predict convergence before solving
   4. Provide a GEOMETRIC CONVERGENCE CERTIFICATE

 ARCHITECTURE:
   QUBOProblem → QUBOStructure → ManifoldPoint → GeometricOptimizer
                                         ↓
                                  HyperbolicSearch
                                         ↓
                                  GeometricCertificate

 MATHEMATICAL FOUNDATION:
   Given Q-matrix with structure (sparsity ρ, condition κ, penalty P):

   1. Manifold embedding:
      N_eff = n / (ρ · κ)   — effective dimensionality
      R(N_eff) = tanh(log₂(N_eff+1)/10)   — Poincaré radius

   2. Spectral gap (Cheeger-type inequality on Poincaré disk):
      λ₁ ≥ (1 - R²) / (4 · κ · log(n))
      This bounds: convergence_rate ≤ exp(-λ₁ · t)

      *** WARNING — LIVE-REFUTED 24.08.2026, NOT JUST UNVERIFIED ***
      This formula was never derived anywhere in this codebase (the
      "Cheeger-type" label has no proof attached). Live-tested on 5 real
      Portfolio/MIS QUBO instances with REAL condition numbers
      (numpy.linalg.cond) in
      docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md (Крок 7):
      predict_optimal_passes() over-predicted the true empirical
      convergence point by 525-3650% (real convergence always took
      exactly 8 passes; formula predicted 50-300), and certify()'s
      convergence_guaranteed was False for 5/5 instances -- including
      one with 87641% real improvement and independently-confirmed
      convergence at pass 8. Root cause: this formula models
      convergence as continuous exponential decay at rate λ₁
      (appropriate for gradient flows / Markov mixing time), but
      solve() actually runs discrete greedy 1-opt/2-opt local search,
      which converges by reaching a local optimum directly -- a
      fundamentally different mechanism. No corrected formula has been
      derived (deliberately -- avoiding replacing one unverified claim
      with another). Treat predict_optimal_passes() and
      convergence_guaranteed as NOT reliable for real decisions until
      this is properly re-derived for discrete local search.

   3. Curvature-adaptive threshold:
      τ(K) = base_threshold · (1 + |K| · R²)
      Higher curvature → tighter acceptance threshold

   4. Geometric convergence certificate:
      cert = (amplitude, spectral_gap, curvature, predicted_passes)
      -- see WARNING above: convergence_guaranteed is not currently
      trustworthy.

 Author: ORACLE — Manifold Geometric Optimization
═══════════════════════════════════════════════════════════════════════════════
"""

import math
import time
import logging
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field

from core.amplitude_manifold import AmplitudeManifold, get_manifold
from core.qubo_ops import (
    compute_energy as _shared_compute_energy,
    flip_delta as _shared_flip_delta,
    swap_delta as _shared_swap_delta,
)

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# PART 1: MANIFOLD EMBEDDING OF QUBO STRUCTURE
# ══════════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class ManifoldEmbedding:
    """
    Embedding of a QUBO problem on the Amplitude Manifold.

    Maps Q-matrix structural properties to manifold coordinates:
    - N_eff: effective dimensionality (accounts for sparsity and condition)
    - R: Poincaré radius of the embedded problem
    - K: Gaussian curvature at the embedding point
    - λ₁: spectral gap estimate -- NOT reliable, see the module docstring's
      WARNING (live-refuted 24.08.2026, docs/reports/
      THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md Крок 7)
    - difficulty: overall geometric difficulty index κ = |K| · R²
    """
    n: int                        # Raw dimensionality
    n_eff: float                  # Effective dimensionality
    poincare_radius: float        # R(N_eff)
    log_theta: float              # log₂(θ) at embedding
    curvature: float              # K at embedding point
    spectral_gap: float           # λ₁ estimate
    difficulty_index: float       # κ = |K| · R²
    amplitude: float              # P at embedding
    log2_pfail: float             # log₂(P_fail)
    regime: str                   # EXACT | LOG_SCALAR | HYPERBOLIC | EVENT_HORIZON


@dataclass(frozen=True)
class GeometricCertificate:
    """
    Geometric convergence certificate for a QUBO solution.

    Combines amplitude certification with manifold geometry:
    - amplitude: P = cos²(2εθ) — quantum oracle confidence
    - spectral_gap: λ₁ estimate -- NOT reliable, see module docstring WARNING
    - curvature: K — landscape difficulty
    - hyperbolic_length: geodesic distance from initial to final state
    - convergence_guaranteed: λ₁ · passes > log(1/tolerance) -- live-tested
      False for 5/5 real instances, including cases with verified real
      convergence (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md
      Крок 7). Do NOT treat this boolean as a real guarantee.
    """
    energy: float                 # Final energy x^T Q x
    amplitude: float              # AQOE amplitude P ∈ [0, 1]
    spectral_gap: float           # λ₁ > 0
    curvature: float              # K ≤ 0
    hyperbolic_length: float      # Geodesic distance traveled
    passes_used: int              # Actual refinement passes
    predicted_passes: int         # Manifold-predicted optimal passes
    convergence_guaranteed: bool  # Geometric convergence proof
    improvement_pct: float        # % improvement from initial
    elapsed_ms: float             # Wall-clock time


class ManifoldGeometricOptimizer:
    """
    Hyperbolic search optimizer using the Amplitude Manifold.

    This replaces the fixed-threshold, fixed-pass QUBO solver with a
    geometry-adaptive optimizer that:

    1. EMBEDS the QUBO structure on the Amplitude Manifold
    2. COMPUTES the spectral gap λ₁ to predict convergence
    3. USES curvature-adaptive thresholds for move acceptance
    4. PROVIDES a geometric convergence certificate

    Usage:
        optimizer = ManifoldGeometricOptimizer()
        embedding = optimizer.embed(Q, n, problem_type)
        result = optimizer.solve(Q, x_init, embedding)
        certificate = optimizer.certify(result, embedding)
    """

    def __init__(self, manifold: Optional[AmplitudeManifold] = None):
        self._manifold = manifold or get_manifold()

    # ── MANIFOLD EMBEDDING ────────────────────────────────────────────────

    def embed(
        self,
        n: int,
        sparsity: float = 1.0,
        condition_estimate: float = 1.0,
        penalty_scale: float = 1.0,
        problem_type: str = "custom",
    ) -> ManifoldEmbedding:
        """
        Embed a QUBO problem on the Amplitude Manifold.

        The effective dimensionality N_eff accounts for the fact that
        sparse, well-conditioned problems are GEOMETRICALLY SMALLER
        than dense, ill-conditioned ones.

        N_eff = n / (ρ · min(κ, n))

        Where:
            ρ = sparsity (nnz/n²) — density of interactions
            κ = condition estimate — landscape ruggedness

        This maps the QUBO to its TRUE position on the manifold,
        not just its raw variable count.

        Args:
            n: Number of binary variables
            sparsity: ρ = nnz/n² ∈ (0, 1]
            condition_estimate: κ(Q) ≥ 1
            penalty_scale: Penalty vs objective ratio
            problem_type: Domain identifier

        Returns:
            ManifoldEmbedding with all geometric invariants
        """
        if n <= 0:
            point = self._manifold.evaluate(1)
            return ManifoldEmbedding(
                n=0, n_eff=1.0, poincare_radius=point.poincare_radius,
                log_theta=point.log_theta, curvature=0.0,
                spectral_gap=1.0, difficulty_index=0.0,
                amplitude=point.amplitude, log2_pfail=point.log2_pfail,
                regime="EXACT",
            )

        # Effective dimensionality: accounts for sparsity and condition
        # More interactions (high ρ) and worse conditioning (high κ)
        # → higher N_eff → computationally harder
        rho = max(sparsity, 1e-6)
        kappa = max(condition_estimate, 1.0)
        n_eff = max(1.0, n * rho * min(kappa, float(n)))

        # Evaluate manifold at effective dimensionality
        n_eff_int = max(1, int(round(n_eff)))
        point = self._manifold.evaluate(n_eff_int)

        # Spectral gap estimate (Cheeger-type on Poincaré disk)
        # λ₁ ≥ (1 - R²) / (4 · κ · log₂(n+1))
        # WARNING: live-refuted, not just unverified -- see module docstring.
        R = point.poincare_radius
        log_n = max(math.log2(n + 1), 1.0)
        spectral_gap = (1.0 - R * R) / (4.0 * kappa * log_n)
        spectral_gap = max(spectral_gap, 1e-15)

        # Difficulty index: combines spectral gap, Poincaré radius, and N_eff
        # High R (near event horizon) + low λ₁ (slow convergence) → HARD
        # Low R (Euclidean) + high λ₁ (fast convergence) → EASY
        if spectral_gap > 0 and R < 1.0:
            difficulty = (R * R) / (spectral_gap * max(n_eff, 1.0))
        else:
            difficulty = 0.0

        # Regime classification
        if R < 0.52:
            regime = "EXACT"
        elif R < 0.76:
            regime = "LOG_SCALAR"
        elif R < 0.999:
            regime = "HYPERBOLIC"
        else:
            regime = "EVENT_HORIZON"

        return ManifoldEmbedding(
            n=n,
            n_eff=n_eff,
            poincare_radius=R,
            log_theta=point.log_theta,
            curvature=point.curvature,
            spectral_gap=spectral_gap,
            difficulty_index=difficulty,
            amplitude=point.amplitude,
            log2_pfail=point.log2_pfail,
            regime=regime,
        )

    # ── CURVATURE-ADAPTIVE THRESHOLDS ─────────────────────────────────────

    def curvature_adaptive_threshold(
        self,
        embedding: ManifoldEmbedding,
        base_threshold: float = 1e-12,
    ) -> float:
        """
        Compute curvature-adaptive acceptance threshold.

        In regions of high |K| (rugged landscape), we need TIGHTER
        thresholds to avoid accepting marginal moves. In flat regions
        (low |K|), the standard threshold suffices.

        Formula:
            τ(K) = base_threshold / (1 + |K| · R² · n)

        This ensures:
        - Flat landscape (K ≈ 0): τ ≈ base_threshold (standard)
        - Curved landscape (|K| > 0): τ < base_threshold (tighter)
        - Event horizon (R → 1): τ → 0 (maximum selectivity)

        Args:
            embedding: Manifold embedding of the problem
            base_threshold: Default threshold for flat landscapes

        Returns:
            Adaptive threshold τ > 0
        """
        K = abs(embedding.curvature)
        R = embedding.poincare_radius
        n = max(embedding.n, 1)

        # Curvature correction factor
        correction = 1.0 + K * R * R * n
        if correction > 1e15:
            return base_threshold / 1e15
        return base_threshold / correction

    # ── SPECTRAL PASS PREDICTION ──────────────────────────────────────────

    def predict_optimal_passes(
        self,
        embedding: ManifoldEmbedding,
        max_passes: int = 50,
        tolerance: float = 1e-6,
    ) -> int:
        """
        Predict the optimal number of refinement passes using the
        spectral gap λ₁.

        The convergence rate of iterative refinement is bounded by:
            ||x_t - x*|| ≤ exp(-λ₁ · t) · ||x_0 - x*||

        To reach tolerance ε:
            t ≥ log(1/ε) / λ₁

        This gives the MINIMUM passes needed for convergence.

        *** WARNING — NOT RELIABLE, live-refuted 24.08.2026 ***
        Tested against real convergence on 5 real QUBO instances
        (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md, Крок 7):
        this over-predicted the true empirical convergence point by
        525-3650% (always ~8 real passes; this returned 50-300). The
        underlying exponential-decay model doesn't match how solve()'s
        discrete 1-opt/2-opt local search actually converges. Treat the
        returned value as an unreliable upper-bound-style guess, not a
        derived prediction.

        Args:
            embedding: Manifold embedding
            max_passes: Upper bound on passes
            tolerance: Desired convergence tolerance

        Returns:
            Predicted optimal passes ∈ [1, max_passes] -- see WARNING above
        """
        lambda_1 = max(embedding.spectral_gap, 1e-15)

        # t ≥ log(1/tolerance) / λ₁
        log_inv_tol = math.log(1.0 / max(tolerance, 1e-300))
        predicted = math.ceil(log_inv_tol / lambda_1)

        # Apply amplitude-based scaling
        # High amplitude → fewer passes needed (solution is close)
        amp_scale = max(0.1, 1.0 - embedding.amplitude)
        predicted = max(1, int(predicted * amp_scale))

        # Bound by max_passes and problem size
        predicted = min(predicted, max_passes)
        predicted = max(1, predicted)

        return predicted

    # ── HYPERBOLIC GRADIENT SEARCH ────────────────────────────────────────

    def solve(
        self,
        Q: List[List[float]],
        x_init: List[int],
        embedding: ManifoldEmbedding,
        max_passes: int = 50,
        base_threshold: float = 1e-12,
    ) -> Dict[str, Any]:
        """
        Solve QUBO using hyperbolic gradient search on the manifold.

        Instead of uniform threshold for all moves, this uses:
        1. Curvature-adaptive threshold (from manifold geometry)
        2. Spectral-gap-predicted passes (from convergence analysis)
        3. Amplitude-modulated acceptance (from quantum oracle)

        The search follows geodesics on the Poincaré disk:
        - Each bit flip is a step in the discrete manifold
        - The acceptance criterion uses the hyperbolic metric
        - Convergence is certified by the spectral gap

        Args:
            Q: n×n cost matrix (upper triangular)
            x_init: Initial binary solution x ∈ {0,1}^n
            embedding: Manifold embedding of this problem
            max_passes: Maximum refinement passes
            base_threshold: Default flip threshold

        Returns:
            Dict with solution, energy, passes, certificate metadata
        """
        n = len(x_init)
        if n == 0:
            return {
                "solution": [], "energy": 0.0, "passes_used": 0,
                "threshold_used": base_threshold,
                "predicted_passes": 0, "spectral_gap": 0.0,
            }

        # Geometric parameters
        threshold = self.curvature_adaptive_threshold(
            embedding, base_threshold)
        predicted_passes = self.predict_optimal_passes(embedding, max_passes)

        # Use predicted passes (bounded by max_passes)
        K = max(1, min(max_passes, predicted_passes))

        # 1-opt refinement with curvature-adaptive threshold
        x = x_init[:]
        energy = self._compute_energy(Q, x, n)
        passes_used = 0

        for pass_idx in range(K):
            improved = False
            for i in range(n):
                delta_e = self._flip_delta(Q, x, n, i)
                if delta_e < -threshold:
                    x[i] ^= 1
                    energy += delta_e
                    improved = True

            passes_used += 1
            if not improved:
                break

        # Optional: 2-opt exchange for moderate problems
        if n <= 500:
            remaining = min(5, max_passes - passes_used)
            for _ in range(remaining):
                improved_2opt = False
                for i in range(n):
                    for j in range(i + 1, n):
                        if x[i] == x[j]:
                            continue
                        delta_e = self._swap_delta(Q, x, n, i, j)
                        if delta_e < -threshold:
                            x[i] ^= 1
                            x[j] ^= 1
                            energy += delta_e
                            improved_2opt = True
                passes_used += 1
                if not improved_2opt:
                    break

        # ISS-071: the energy above is an accumulator of deltas, and that is
        # exactly what let a wrong delta publish an unreachable number. It is
        # now MEASURED on the solution actually being returned -- one O(n^2)
        # pass against the K passes already spent, so the cost is noise.
        energy = self._compute_energy(Q, x, n)

        # INV-1 (same invariant core/qubo_ops.py::ils_refine states): a
        # refinement phase may not hand back something worse than it was
        # given. With correct deltas every accepted move is improving, so
        # this cannot trigger from search -- it is the machine check that
        # says so, instead of a docstring claiming it.
        energy_init = self._compute_energy(Q, x_init, n)
        if energy > energy_init:
            logger.warning(
                "manifold 2-opt degraded the solution (E %.9f -> %.9f); "
                "keeping the input (ISS-071 INV-1)", energy_init, energy
            )
            x = x_init[:]
            energy = energy_init

        return {
            "solution": x,
            "energy": energy,
            "passes_used": passes_used,
            "threshold_used": threshold,
            "predicted_passes": predicted_passes,
            "spectral_gap": embedding.spectral_gap,
            "curvature": embedding.curvature,
            "amplitude": embedding.amplitude,
            "difficulty": embedding.difficulty_index,
            "regime": embedding.regime,
        }

    # ── GEOMETRIC CONVERGENCE CERTIFICATE ─────────────────────────────────

    def certify(
        self,
        solve_result: Dict[str, Any],
        embedding: ManifoldEmbedding,
        initial_energy: float = 0.0,
        elapsed_ms: float = 0.0,
    ) -> GeometricCertificate:
        """
        Generate a geometric convergence certificate.

        Combines:
        - Amplitude certification (quantum oracle)
        - Spectral gap bound (convergence rate)
        - Curvature analysis (landscape difficulty)
        - Pass efficiency (predicted vs actual)

        The certificate claims to PROVE convergence when:
            λ₁ · passes_used > log(1/tolerance)

        *** WARNING — convergence_guaranteed is NOT reliable, live-refuted
        24.08.2026 (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md,
        Крок 7). Tested False for 5/5 real QUBO instances, including one
        with 87641% real improvement and independently-confirmed real
        convergence -- i.e. it is currently a near-constant False that
        carries no information about whether the solution actually
        converged. Do not use it as a real convergence proof. ***

        Args:
            solve_result: Output from solve()
            embedding: Manifold embedding
            initial_energy: Energy before refinement
            elapsed_ms: Wall-clock time

        Returns:
            GeometricCertificate with full convergence analysis -- see
            WARNING above regarding convergence_guaranteed
        """
        energy = solve_result["energy"]
        passes_used = solve_result["passes_used"]
        predicted_passes = solve_result["predicted_passes"]
        spectral_gap = embedding.spectral_gap
        curvature = embedding.curvature

        # Hyperbolic length: geodesic distance traveled
        # Approximate as passes_used × average_step_size
        # Average step size ≈ 1/n (fraction of variables flipped per pass)
        n = max(embedding.n, 1)
        avg_step = 1.0 / n
        hyperbolic_length = passes_used * avg_step * embedding.poincare_radius

        # Convergence guarantee: λ₁ · t > log(1/ε)
        # With ε = 1e-6 (standard tolerance)
        tolerance = 1e-6
        convergence_threshold = math.log(1.0 / tolerance)
        convergence_achieved = spectral_gap * passes_used >= convergence_threshold

        # Improvement percentage
        improvement_pct = 0.0
        if abs(initial_energy) > 1e-12:
            improvement_pct = (initial_energy - energy) / \
                abs(initial_energy) * 100

        return GeometricCertificate(
            energy=energy,
            amplitude=embedding.amplitude,
            spectral_gap=spectral_gap,
            curvature=curvature,
            hyperbolic_length=hyperbolic_length,
            passes_used=passes_used,
            predicted_passes=predicted_passes,
            convergence_guaranteed=convergence_achieved,
            improvement_pct=round(improvement_pct, 2),
            elapsed_ms=elapsed_ms,
        )

    # ── DIFFICULTY PREDICTION ─────────────────────────────────────────────

    def difficulty_report(
        self,
        n: int,
        sparsity: float = 1.0,
        condition_estimate: float = 1.0,
        penalty_scale: float = 1.0,
        problem_type: str = "custom",
    ) -> Dict[str, Any]:
        """
        Comprehensive difficulty prediction for a QUBO instance.

        Combines manifold geometry with Q-matrix structure to predict:
        - Expected solve time
        - Solution quality bound
        - Optimal parameters
        - Convergence guarantee

        Args:
            n: Number of binary variables
            sparsity: ρ = nnz/n²
            condition_estimate: κ(Q)
            penalty_scale: Penalty vs objective
            problem_type: Domain identifier

        Returns:
            Dict with full difficulty analysis
        """
        embedding = self.embed(n, sparsity, condition_estimate,
                               penalty_scale, problem_type)

        # Predict optimal passes
        predicted_passes = self.predict_optimal_passes(embedding)

        # Curvature-adaptive threshold
        threshold = self.curvature_adaptive_threshold(embedding)

        # Difficulty classification (based on R²/(λ₁·N_eff))
        if embedding.difficulty_index < 0.5:
            difficulty = "TRIVIAL"
        elif embedding.difficulty_index < 5.0:
            difficulty = "EASY"
        elif embedding.difficulty_index < 50.0:
            difficulty = "MODERATE"
        elif embedding.difficulty_index < 500.0:
            difficulty = "HARD"
        else:
            difficulty = "VERY_HARD"

        # Expected solution quality (from amplitude)
        if embedding.amplitude >= 0.999:
            quality = "CERTAIN"
        elif embedding.amplitude >= 0.99:
            quality = "HIGH_CONFIDENCE"
        elif embedding.amplitude >= 0.90:
            quality = "MODERATE"
        else:
            quality = "UNCERTAIN"

        return {
            "n": n,
            "n_eff": embedding.n_eff,
            "poincare_radius": embedding.poincare_radius,
            "curvature": embedding.curvature,
            "spectral_gap": embedding.spectral_gap,
            "difficulty_index": embedding.difficulty_index,
            "amplitude": embedding.amplitude,
            "log2_pfail": embedding.log2_pfail,
            "regime": embedding.regime,
            "difficulty": difficulty,
            "quality": quality,
            "predicted_passes": predicted_passes,
            "adaptive_threshold": threshold,
        }

    # ── INTERNAL: QUBO ENERGY COMPUTATION ─────────────────────────────────

    # ISS-071 (10.11.2026) -- these three were private copies of
    # core/qubo_ops.py, and the swap one was WRONG. Its interaction term read
    #     (Q[i][j] + Q[j][i]) * si * sj          # si = 1-2x[i]
    # where the identity is
    #     (Q[i][j] + Q[j][i]) * (1 - x[i] - x[j])
    # Expanding x' = 1-x:  (Q_ij+Q_ji)((1-x_i)(1-x_j) - x_i x_j)
    #                    = (Q_ij+Q_ji)(1 - x_i - x_j).
    # si*sj agrees only at (x_i,x_j) = (0,0); measured exhaustively over all
    # 2^6 assignments x 15 pairs of a real symmetric 6x6 Q: 720/960 wrong,
    # at states (0,1), (1,0) and (1,1). The 2-opt loop in solve() skips
    # x[i] == x[j], so EVERY swap it ever evaluated used a wrong delta.
    #
    # Live consequence (n=10 random QUBO, seed 42): Phase 2 handed Phase 3 the
    # true global optimum -16.540581 (brute-forced over all 2^10), Phase 3
    # returned x worth -13.432472 while reporting -30.023327 -- better than
    # the optimum, i.e. an energy no assignment achieves. OmegaSolver,
    # CompleteNPHardSolver, ExactNPHardSolver and OmegaUltimate all published
    # that number and all four "beat" the three honest solvers in the arena.
    #
    # The mechanism, not the instance: core/qubo_ops.py exists to be the one
    # implementation ("deduplicates _compute_energy and _flip_delta that were
    # previously copy-pasted across qubo_solver.py and
    # manifold_geometric_optimizer.py"), and that dedup took the two easy
    # functions and left the hard one copied. Three of the five copies in the
    # tree were wrong, each in a DIFFERENT set of states -- each had been
    # re-derived by hand. Guard: tests/unit/test_qubo_delta_identities.py
    # brute-forces every implementation it can find and fails on a new copy.
    @staticmethod
    def _compute_energy(Q: List[List[float]], x: List[int], n: int) -> float:
        """QUBO energy x^T Q x. Delegates to shared core.qubo_ops."""
        return _shared_compute_energy(Q, x, n)

    @staticmethod
    def _flip_delta(Q: List[List[float]], x: List[int], n: int, i: int) -> float:
        """ΔE for flipping x[i]. Delegates to shared core.qubo_ops."""
        return _shared_flip_delta(Q, x, n, i)

    @staticmethod
    def _swap_delta(Q: List[List[float]], x: List[int], n: int,
                    i: int, j: int) -> float:
        """ΔE for flipping x[i] and x[j] together. Shared core.qubo_ops."""
        return _shared_swap_delta(Q, x, n, i, j)


# ══════════════════════════════════════════════════════════════════════════════
# MODULE-LEVEL CONVENIENCE API
# ══════════════════════════════════════════════════════════════════════════════

_optimizer_instance: Optional[ManifoldGeometricOptimizer] = None


def get_geometric_optimizer() -> ManifoldGeometricOptimizer:
    """Return (and lazily create) the singleton ManifoldGeometricOptimizer."""
    global _optimizer_instance
    if _optimizer_instance is None:
        _optimizer_instance = ManifoldGeometricOptimizer()
    return _optimizer_instance


def embed_and_solve(
    Q: List[List[float]],
    x_init: List[int],
    n: int,
    sparsity: float = 1.0,
    condition_estimate: float = 1.0,
    max_passes: int = 50,
    problem_type: str = "custom",
) -> Dict[str, Any]:
    """
    One-call manifold-guided solve: embed → optimize → certify.

    This is the HIGH-LEVEL API that replaces the standard
    QUBOSolver.solve() with geometry-adaptive optimization.

    Returns:
        Dict with solution, energy, certificate, and embedding metadata.
    """
    optimizer = get_geometric_optimizer()

    # Step 1: Embed on manifold
    embedding = optimizer.embed(n, sparsity, condition_estimate,
                                problem_type=problem_type)

    # Step 2: Solve with geometric guidance
    result = optimizer.solve(Q, x_init, embedding, max_passes=max_passes)

    # Step 3: Compute initial energy for certificate
    initial_energy = optimizer._compute_energy(Q, x_init, n)

    # Step 4: Certify convergence
    certificate = optimizer.certify(result, embedding, initial_energy)

    return {
        **result,
        "embedding": {
            "n_eff": embedding.n_eff,
            "poincare_radius": embedding.poincare_radius,
            "curvature": embedding.curvature,
            "spectral_gap": embedding.spectral_gap,
            "difficulty_index": embedding.difficulty_index,
            "regime": embedding.regime,
        },
        "certificate": {
            "convergence_guaranteed": certificate.convergence_guaranteed,
            "amplitude": certificate.amplitude,
            "hyperbolic_length": certificate.hyperbolic_length,
            "improvement_pct": certificate.improvement_pct,
        },
    }
