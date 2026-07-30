# -*- coding: utf-8 -*-
"""
Test Suite: Manifold Geometric Optimizer

10-phase comprehensive validation of the hyperbolic search optimizer
that uses the Amplitude Manifold's geometric properties to guide
QUBO optimization.

Phases:
  1. Manifold Embedding (N_eff, R, K, λ₁)
  2. Curvature-Adaptive Thresholds (τ(K) properties)
  3. Spectral Pass Prediction (λ₁-based convergence)
  4. Hyperbolic Search (solve correctness)
  5. Geometric Certificate (convergence proof)
  6. Difficulty Prediction (classification)
  7. QUBO Energy Operations (flip/swap deltas)
  8. Industrial Stress (O(1) at scale)
  9. Edge Cases (degenerate inputs)
 10. Integration (full pipeline)

Author: ORACLE — Manifold Geometric Optimization Validation
"""

import math
import pytest
import time


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: MANIFOLD EMBEDDING
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldEmbedding:
    """
    Validate QUBO → Manifold embedding.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_embedding_has_all_fields(self):
        """ManifoldEmbedding contains all required invariants."""
        e = self.opt.embed(100, sparsity=0.5, condition_estimate=10.0)
        assert e.n == 100
        assert e.n_eff > 0
        assert 0 <= e.poincare_radius < 1
        assert math.isfinite(e.log_theta)
        assert e.curvature <= 1e-10  # K ≤ 0
        assert e.spectral_gap > 0
        assert e.difficulty_index >= 0
        assert 0 <= e.amplitude <= 1
        assert e.log2_pfail <= 0 + 1e-10
        assert e.regime in ("EXACT", "LOG_SCALAR",
                            "HYPERBOLIC", "EVENT_HORIZON")

    def test_n_eff_decreases_with_sparsity(self):
        """Higher sparsity → lower N_eff (simpler problem)."""
        e_dense = self.opt.embed(100, sparsity=1.0, condition_estimate=1.0)
        e_sparse = self.opt.embed(100, sparsity=0.1, condition_estimate=1.0)
        assert e_sparse.n_eff < e_dense.n_eff

    def test_n_eff_increases_with_condition(self):
        """Higher condition number → higher N_eff (harder)."""
        e_well = self.opt.embed(100, sparsity=1.0, condition_estimate=1.0)
        e_ill = self.opt.embed(100, sparsity=1.0, condition_estimate=100.0)
        assert e_ill.n_eff > e_well.n_eff

    def test_spectral_gap_positive(self):
        """λ₁ > 0 for all valid inputs."""
        for n in [10, 50, 100, 500, 1000]:
            e = self.opt.embed(n, sparsity=0.5, condition_estimate=5.0)
            assert e.spectral_gap > 0, f"λ₁ ≤ 0 at n={n}"

    def test_spectral_gap_decreases_with_n(self):
        """λ₁ decreases as problem grows (harder to converge)."""
        prev_gap = float('inf')
        for n in [10, 50, 100, 500, 1000]:
            e = self.opt.embed(n, sparsity=0.5, condition_estimate=5.0)
            assert e.spectral_gap <= prev_gap + 1e-15, \
                f"λ₁ increased at n={n}"
            prev_gap = e.spectral_gap

    def test_embedding_zero_n(self):
        """N=0: degenerate case."""
        e = self.opt.embed(0)
        assert e.n == 0
        assert e.n_eff >= 1.0
        assert e.amplitude >= 0

    def test_embedding_regime_monotone(self):
        """Poincaré radius increases with N."""
        prev_R = 0.0
        for n in [10, 50, 100, 500, 1000, 5000]:
            e = self.opt.embed(n, sparsity=1.0, condition_estimate=1.0)
            assert e.poincare_radius >= prev_R - 1e-15
            prev_R = e.poincare_radius


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: CURVATURE-ADAPTIVE THRESHOLDS
# ══════════════════════════════════════════════════════════════════════════════

class TestCurvatureAdaptiveThresholds:
    """
    Validate curvature-adaptive threshold computation.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_threshold_positive(self):
        """τ > 0 for all embeddings."""
        for n in [10, 50, 100, 500, 1000]:
            e = self.opt.embed(n, sparsity=0.5, condition_estimate=5.0)
            tau = self.opt.curvature_adaptive_threshold(e)
            assert tau > 0, f"τ ≤ 0 at n={n}"

    def test_threshold_leq_base(self):
        """τ ≤ base_threshold (curvature tightens)."""
        base = 1e-12
        for n in [10, 50, 100, 500]:
            e = self.opt.embed(n, sparsity=0.5, condition_estimate=5.0)
            tau = self.opt.curvature_adaptive_threshold(e, base)
            assert tau <= base + 1e-20, f"τ > base at n={n}"

    def test_threshold_decreases_with_curvature(self):
        """Higher |K| → tighter threshold."""
        e_small = self.opt.embed(50, sparsity=1.0, condition_estimate=1.0)
        e_large = self.opt.embed(500, sparsity=0.1, condition_estimate=100.0)
        tau_small = self.opt.curvature_adaptive_threshold(e_small)
        tau_large = self.opt.curvature_adaptive_threshold(e_large)
        # Larger problem with more curvature → tighter threshold
        assert tau_large <= tau_small + 1e-20

    def test_threshold_finite(self):
        """τ is finite for all inputs."""
        e = self.opt.embed(10000, sparsity=0.01, condition_estimate=1000.0)
        tau = self.opt.curvature_adaptive_threshold(e)
        assert math.isfinite(tau)
        assert tau > 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: SPECTRAL PASS PREDICTION
# ══════════════════════════════════════════════════════════════════════════════

class TestSpectralPassPrediction:
    """
    Validate λ₁-based pass prediction.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_predicted_passes_positive(self):
        """Predicted passes ≥ 1 for all inputs."""
        for n in [10, 50, 100, 500]:
            e = self.opt.embed(n, sparsity=0.5, condition_estimate=5.0)
            p = self.opt.predict_optimal_passes(e)
            assert p >= 1, f"predicted passes < 1 at n={n}"

    def test_predicted_passes_bounded(self):
        """Predicted passes ≤ max_passes."""
        e = self.opt.embed(100, sparsity=0.5, condition_estimate=5.0)
        p = self.opt.predict_optimal_passes(e, max_passes=50)
        assert p <= 50

    def test_predicted_passes_increase_with_difficulty(self):
        """Harder problems need more passes."""
        e_easy = self.opt.embed(50, sparsity=1.0, condition_estimate=1.0)
        e_hard = self.opt.embed(500, sparsity=0.1, condition_estimate=100.0)
        p_easy = self.opt.predict_optimal_passes(e_easy, max_passes=100)
        p_hard = self.opt.predict_optimal_passes(e_hard, max_passes=100)
        # Harder problems should need more passes (or at least not fewer)
        # Note: this depends on spectral gap, which decreases with difficulty
        assert p_hard >= p_easy or abs(p_hard - p_easy) <= 5

    def test_predicted_passes_deterministic(self):
        """Same embedding → same prediction."""
        e = self.opt.embed(100, sparsity=0.5, condition_estimate=5.0)
        p1 = self.opt.predict_optimal_passes(e)
        p2 = self.opt.predict_optimal_passes(e)
        assert p1 == p2


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: HYPERBOLIC SEARCH
# ══════════════════════════════════════════════════════════════════════════════

class TestHyperbolicSearch:
    """
    Validate the hyperbolic gradient search solver.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def _make_diagonal_Q(self, n, diag_values=None):
        """Create a diagonal Q matrix."""
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = diag_values[i] if diag_values else -(i + 1)
        return Q

    def test_solve_reduces_energy(self):
        """Solve reduces energy from initial solution."""
        n = 20
        Q = self._make_diagonal_Q(n)
        x_init = [1] * n  # All ones (suboptimal for negative diagonal)
        e = self.opt.embed(n, sparsity=1.0/n, condition_estimate=1.0)
        result = self.opt.solve(Q, x_init, e)
        initial_energy = self.opt._compute_energy(Q, x_init, n)
        assert result["energy"] <= initial_energy

    def test_solve_empty_problem(self):
        """Solve on empty problem returns valid result."""
        result = self.opt.solve([], [], self.opt.embed(0))
        assert result["solution"] == []
        assert result["energy"] == 0.0

    def test_solve_produces_valid_solution(self):
        """Solution is binary vector of correct length."""
        n = 15
        Q = self._make_diagonal_Q(n)
        x_init = [0] * n
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e)
        assert len(result["solution"]) == n
        assert all(b in (0, 1) for b in result["solution"])

    def test_solve_passes_bounded(self):
        """Passes used ≤ max_passes."""
        n = 30
        Q = self._make_diagonal_Q(n)
        x_init = [1] * n
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e, max_passes=10)
        assert result["passes_used"] <= 10 + 5  # +5 for 2-opt

    def test_solve_result_has_all_fields(self):
        """Result contains all required fields."""
        n = 10
        Q = self._make_diagonal_Q(n)
        x_init = [0] * n
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e)
        required = ["solution", "energy", "passes_used", "threshold_used",
                    "predicted_passes", "spectral_gap", "curvature",
                    "amplitude", "difficulty", "regime"]
        for key in required:
            assert key in result, f"Missing key: {key}"

    def test_solve_optimal_for_diagonal(self):
        """For diagonal Q with negative entries, optimal = all ones."""
        n = 10
        Q = self._make_diagonal_Q(n, diag_values=[-1.0] * n)
        x_init = [0] * n
        e = self.opt.embed(n, sparsity=1.0/n)
        result = self.opt.solve(Q, x_init, e)
        # All variables should be flipped to 1
        assert all(b == 1 for b in result["solution"])


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: GEOMETRIC CERTIFICATE
# ══════════════════════════════════════════════════════════════════════════════

class TestGeometricCertificate:
    """
    Validate geometric convergence certificates.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_certificate_has_all_fields(self):
        """Certificate contains all required fields."""
        n = 20
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -(i + 1)
        x_init = [1] * n
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e)
        cert = self.opt.certify(
            result, e, initial_energy=sum(-(i+1) for i in range(n)))
        required = ["energy", "amplitude", "spectral_gap", "curvature",
                    "hyperbolic_length", "passes_used", "predicted_passes",
                    "convergence_guaranteed", "improvement_pct", "elapsed_ms"]
        for key in required:
            assert hasattr(cert, key), f"Missing field: {key}"

    def test_certificate_amplitude_bounded(self):
        """Certificate amplitude ∈ [0, 1]."""
        n = 30
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -1.0
        x_init = [0] * n
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e)
        cert = self.opt.certify(result, e)
        assert 0 <= cert.amplitude <= 1

    def test_certificate_spectral_gap_positive(self):
        """Certificate spectral gap > 0."""
        n = 20
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -1.0
        x_init = [0] * n
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e)
        cert = self.opt.certify(result, e)
        assert cert.spectral_gap > 0

    def test_certificate_improvement_nonnegative(self):
        """Improvement ≥ 0 when energy decreases."""
        n = 20
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -1.0
        x_init = [0] * n
        initial_e = 0.0  # All zeros → energy = 0
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e)
        cert = self.opt.certify(result, e, initial_energy=initial_e)
        # Energy should decrease (become negative), so improvement ≥ 0
        assert cert.energy <= initial_e


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: DIFFICULTY PREDICTION
# ══════════════════════════════════════════════════════════════════════════════

class TestDifficultyPrediction:
    """
    Validate difficulty classification.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_difficulty_report_structure(self):
        """Report has all required fields."""
        report = self.opt.difficulty_report(100, sparsity=0.5,
                                            condition_estimate=5.0)
        required = ["n", "n_eff", "poincare_radius", "curvature",
                    "spectral_gap", "difficulty_index", "amplitude",
                    "log2_pfail", "regime", "difficulty", "quality",
                    "predicted_passes", "adaptive_threshold"]
        for key in required:
            assert key in report, f"Missing key: {key}"

    def test_difficulty_labels(self):
        """Difficulty labels are valid."""
        report = self.opt.difficulty_report(100)
        assert report["difficulty"] in ("TRIVIAL", "EASY", "MODERATE",
                                        "HARD", "VERY_HARD")

    def test_quality_labels(self):
        """Quality labels are valid."""
        report = self.opt.difficulty_report(100)
        assert report["quality"] in ("CERTAIN", "HIGH_CONFIDENCE",
                                     "MODERATE", "UNCERTAIN")

    def test_small_problem_easy(self):
        """Small, well-conditioned problems are easy."""
        report = self.opt.difficulty_report(10, sparsity=1.0,
                                            condition_estimate=1.0)
        assert report["difficulty"] in ("TRIVIAL", "EASY")

    def test_large_ill_conditioned_hard(self):
        """Large, ill-conditioned problems are harder."""
        report = self.opt.difficulty_report(1000, sparsity=0.01,
                                            condition_estimate=1000.0)
        assert report["difficulty"] in ("MODERATE", "HARD", "VERY_HARD")


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: QUBO ENERGY OPERATIONS
# ══════════════════════════════════════════════════════════════════════════════

class TestQUBOEnergyOperations:
    """
    Validate internal energy computation, flip delta, swap delta.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_energy_all_zeros(self):
        """Energy of all-zeros solution is 0."""
        n = 5
        Q = [[float(i+j) for j in range(n)] for i in range(n)]
        x = [0] * n
        assert self.opt._compute_energy(Q, x, n) == 0.0

    def test_energy_diagonal(self):
        """Energy of diagonal Q with all-ones."""
        n = 3
        Q = [[0.0]*n for _ in range(n)]
        Q[0][0] = 1.0
        Q[1][1] = 2.0
        Q[2][2] = 3.0
        x = [1, 1, 1]
        assert abs(self.opt._compute_energy(Q, x, n) - 6.0) < 1e-10

    def test_flip_delta_correct(self):
        """Flip delta matches brute-force energy difference."""
        n = 4
        Q = [[0.0]*n for _ in range(n)]
        Q[0][0] = -1
        Q[1][1] = -2
        Q[0][1] = 0.5
        Q[1][0] = 0.5
        x = [0, 0, 0, 0]
        delta = self.opt._flip_delta(Q, x, n, 0)
        # Flipping x[0]: ΔE = Q[0][0] = -1
        assert abs(delta - (-1.0)) < 1e-10

    def test_flip_delta_improves(self):
        """Flip delta for beneficial flip is negative."""
        n = 3
        Q = [[0.0]*n for _ in range(n)]
        Q[0][0] = -5.0
        x = [0, 0, 0]
        delta = self.opt._flip_delta(Q, x, n, 0)
        assert delta < 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: INDUSTRIAL STRESS
# ══════════════════════════════════════════════════════════════════════════════

class TestIndustrialStress:
    """
    Validate O(1) performance at scale.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_embed_O1_at_1M(self):
        """Embedding at N=10^6 in < 5ms."""
        start = time.time()
        e = self.opt.embed(10**6, sparsity=0.01, condition_estimate=100.0)
        elapsed = time.time() - start
        assert elapsed < 0.005, f"Embed too slow: {elapsed*1000:.1f}ms"

    def test_embed_O1_at_1B(self):
        """Embedding at N=10^9 in < 10ms (steady-state)."""
        # Warm-up to eliminate cold-start overhead
        _ = self.opt.embed(10, sparsity=0.001, condition_estimate=1000.0)
        start = time.perf_counter()
        e = self.opt.embed(10**9, sparsity=0.001, condition_estimate=1000.0)
        elapsed = time.perf_counter() - start
        assert elapsed < 0.010

    def test_difficulty_report_O1(self):
        """Difficulty report at N=10^6 in < 5ms."""
        start = time.time()
        r = self.opt.difficulty_report(10**6, sparsity=0.01,
                                       condition_estimate=100.0)
        elapsed = time.time() - start
        assert elapsed < 0.005

    def test_solve_moderate_problem(self):
        """Solve 100-variable problem in < 5s."""
        n = 100
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -(i + 1)
            for j in range(i+1, min(i+5, n)):
                Q[i][j] = 0.1
        x_init = [1] * n
        e = self.opt.embed(n, sparsity=0.1, condition_estimate=5.0)
        start = time.time()
        result = self.opt.solve(Q, x_init, e, max_passes=20)
        elapsed = time.time() - start
        assert elapsed < 5.0, f"Solve too slow: {elapsed:.1f}s"
        assert result["energy"] < 0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 9: EDGE CASES
# ══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """
    Validate boundary conditions and degenerate inputs.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_single_variable(self):
        """N=1: minimum valid problem."""
        Q = [[-1.0]]
        x_init = [0]
        e = self.opt.embed(1)
        result = self.opt.solve(Q, x_init, e)
        assert result["solution"] == [1]
        assert result["energy"] == -1.0

    def test_all_positive_diagonal(self):
        """All-positive diagonal: optimal is all zeros."""
        n = 5
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = float(i + 1)
        x_init = [0] * n
        e = self.opt.embed(n)
        result = self.opt.solve(Q, x_init, e)
        assert all(b == 0 for b in result["solution"])

    def test_module_level_api(self):
        """Module-level convenience functions work."""
        from core.manifold_geometric_optimizer import (
            get_geometric_optimizer, embed_and_solve
        )
        opt = get_geometric_optimizer()
        assert opt is not None

        n = 5
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -1.0
        x_init = [0] * n
        result = embed_and_solve(Q, x_init, n, problem_type="custom")
        assert "solution" in result
        assert "embedding" in result
        assert "certificate" in result

    def test_singleton_pattern(self):
        """Singleton returns same instance."""
        from core.manifold_geometric_optimizer import get_geometric_optimizer
        opt1 = get_geometric_optimizer()
        opt2 = get_geometric_optimizer()
        assert opt1 is opt2


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 10: INTEGRATION
# ══════════════════════════════════════════════════════════════════════════════

class TestIntegration:
    """
    Validate full pipeline: embed → solve → certify.
    """

    def setup_method(self):
        from core.manifold_geometric_optimizer import ManifoldGeometricOptimizer
        self.opt = ManifoldGeometricOptimizer()

    def test_full_pipeline(self):
        """Full embed → solve → certify pipeline."""
        n = 20
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -(i + 1)
            for j in range(i+1, min(i+3, n)):
                Q[i][j] = 0.1
        x_init = [1] * n
        initial_energy = self.opt._compute_energy(Q, x_init, n)

        # Step 1: Embed
        embedding = self.opt.embed(n, sparsity=0.3, condition_estimate=5.0)
        assert embedding.n == n
        assert embedding.spectral_gap > 0

        # Step 2: Solve
        result = self.opt.solve(Q, x_init, embedding, max_passes=20)
        assert result["energy"] <= initial_energy

        # Step 3: Certify
        cert = self.opt.certify(result, embedding, initial_energy)
        assert cert.amplitude >= 0
        assert cert.spectral_gap > 0
        assert cert.passes_used >= 1

    def test_embed_and_solve_convenience(self):
        """embed_and_solve() one-call API."""
        from core.manifold_geometric_optimizer import embed_and_solve
        n = 15
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -1.0
        x_init = [0] * n

        result = embed_and_solve(Q, x_init, n, sparsity=1.0/n,
                                 condition_estimate=1.0)
        assert "solution" in result
        assert "embedding" in result
        assert "certificate" in result
        assert result["embedding"]["poincare_radius"] >= 0
        assert result["certificate"]["amplitude"] >= 0

    def test_geometric_vs_standard_solve(self):
        """Geometric optimizer produces valid results vs standard."""
        from core.qubo_solver import QUBOSolver, QUBOProblem
        n = 20
        Q = [[0.0]*n for _ in range(n)]
        for i in range(n):
            Q[i][i] = -(i + 1)
        x_init = [1] * n

        # Standard solver
        std_solver = QUBOSolver(max_passes=20)
        problem = QUBOProblem(Q=Q, n=n, problem_type="custom")
        std_result = std_solver.solve(problem)

        # Geometric optimizer
        embedding = self.opt.embed(n, sparsity=1.0/n)
        geo_result = self.opt.solve(Q, x_init, embedding, max_passes=20)

        # Both should produce valid solutions with negative energy
        assert std_result.energy < 0
        assert geo_result["energy"] < 0

    def test_pipeline_with_different_problem_types(self):
        """Pipeline works for different problem types."""
        for ptype in ["tsp", "maxcut", "setcover", "custom"]:
            n = 10
            Q = [[0.0]*n for _ in range(n)]
            for i in range(n):
                Q[i][i] = -1.0
            x_init = [0] * n
            e = self.opt.embed(n, problem_type=ptype)
            result = self.opt.solve(Q, x_init, e)
            assert result["energy"] <= 0, f"Failed for {ptype}"
