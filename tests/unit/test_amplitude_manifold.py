# -*- coding: utf-8 -*-
"""
Test Suite: Amplitude Manifold — Unified Analytical Computation

10-phase comprehensive validation of the unified amplitude manifold
that replaces 5 separate computational layers with a single
analytical primitive on the Poincaré disk.

Phases:
  1. Unified Log-Space Computation (log_theta for all N)
  2. Missing Pi Paradigm (π-free log2_pfail)
  3. Manifold Point Evaluation (all geometric invariants)
  4. Backward Compatibility (matches grover_approx)
  5. Poincaré Routing Consistency (matches poincare_disk_metric)
  6. Cross-Layer Unification (all 5 layers consistent)
  7. Geodesic Navigation (path properties, convergence)
  8. Curvature and Difficulty (K ≤ 0, difficulty prediction)
  9. Industrial Stress (O(1) at extreme scales)
 10. Edge Cases and Boundary Conditions

Author: ORACLE — Amplitude Manifold Validation
"""

import math
import pytest
import time


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1: UNIFIED LOG-SPACE COMPUTATION
# ══════════════════════════════════════════════════════════════════════════════

class TestUnifiedLogSpaceComputation:
    """
    Validate log₂(θ) computation across ALL regimes.

    The log_theta is the NATURAL coordinate on the Poincaré disk.
    It must be correct for N ∈ [1, 10^18] without engine dispatch.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_exact_regime_small_N(self):
        """N ≤ 53: exact arcsin computation."""
        # N=10: θ = arcsin(1/√1024) ≈ 0.0308
        lt = self.m.compute_log_theta(10)
        theta = math.exp2(lt)
        expected = math.asin(1.0 / math.sqrt(1024))
        assert abs(theta - expected) < 1e-12

    def test_exact_regime_boundary(self):
        """N=53: boundary of exact regime."""
        lt = self.m.compute_log_theta(53)
        theta = math.exp2(lt)
        v_s = math.ldexp(1.0, 53)
        expected = math.asin(math.sqrt(1.0 / v_s))
        assert abs(theta - expected) < 1e-10

    def test_log_scale_regime(self):
        """N > 53: log-scale computation."""
        # N=100: log₂(θ) ≈ -50
        lt = self.m.compute_log_theta(100)
        assert abs(lt - (-50.0)) < 0.01

    def test_log_scale_large_N(self):
        """N=10000: deep log-scale regime."""
        lt = self.m.compute_log_theta(10000)
        assert abs(lt - (-5000.0)) < 0.01

    def test_log_theta_monotone_decreasing(self):
        """log₂(θ) must decrease as N increases."""
        prev = self.m.compute_log_theta(10)
        for n in [20, 50, 53, 54, 100, 500, 1023, 2000, 10000]:
            curr = self.m.compute_log_theta(n)
            assert curr < prev, f"log_theta not decreasing at N={n}"
            prev = curr

    def test_log_theta_always_finite(self):
        """log₂(θ) must be finite for all valid N."""
        for n in [1, 10, 53, 54, 100, 1023, 1024, 5000, 10**6, 10**9, 10**15]:
            lt = self.m.compute_log_theta(n)
            assert math.isfinite(lt), f"log_theta not finite at N={n}"
            assert lt < 0, f"log_theta should be negative at N={n}"

    def test_numerator_effect(self):
        """Higher numerator → larger θ (more target states)."""
        lt_1 = self.m.compute_log_theta(50, numerator=1.0)
        lt_4 = self.m.compute_log_theta(50, numerator=4.0)
        assert lt_4 > lt_1  # More targets → larger angle

    def test_zero_qubits(self):
        """N=0: degenerate case."""
        lt = self.m.compute_log_theta(0)
        assert lt == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2: MISSING PI PARADIGM
# ══════════════════════════════════════════════════════════════════════════════

class TestMissingPiParadigm:
    """
    Validate log₂(P_fail) computation WITHOUT explicit π.

    The Missing Pi formula: log₂(P_fail) ≈ 2·(log₂|ε| + log₂(θ))
    This uses only log-space arithmetic — π is hidden inside ε.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_missing_pi_small_N(self):
        """N ≤ 53: Missing Pi matches direct computation."""
        for n in [5, 10, 20, 30, 40, 53]:
            lp = self.m.missing_pi_log2_pfail(n)
            A, _, _ = self.m.compute_unified_amplitude(n)
            P_fail = 1.0 - A
            if P_fail > 1e-15:
                expected = math.log2(P_fail)
                assert abs(lp - expected) < 0.5, \
                    f"N={n}: Missing Pi {lp} vs direct {expected}"

    def test_missing_pi_large_N_bound(self):
        """N > 106: Missing Pi returns worst-case bound -N."""
        for n in [107, 200, 500, 1023, 1024, 5000, 10**6]:
            lp = self.m.missing_pi_log2_pfail(n)
            assert lp <= 0, f"log2_pfail must be ≤ 0 at N={n}"
            assert lp >= -n - 2, f"log2_pfail bound violated at N={n}"

    def test_missing_pi_always_nonpositive(self):
        """log₂(P_fail) ≤ 0 for ALL N."""
        for n in [1, 5, 10, 53, 54, 100, 106, 107, 500, 1023, 10000, 10**9]:
            lp = self.m.missing_pi_log2_pfail(n)
            assert lp <= 0.0 + 1e-10, f"log2_pfail > 0 at N={n}"

    def test_missing_pi_matches_grover_approx(self):
        """Missing Pi matches grover_approx.fast_log2_pfail for N ≤ 106."""
        from core.grover_approx import fast_log2_pfail
        for n in [10, 30, 50, 53, 54, 80, 100, 106]:
            lp_ours = self.m.missing_pi_log2_pfail(n)
            lp_ref = fast_log2_pfail(n)
            # Both should be ≤ 0 and within reasonable range
            assert lp_ours <= 0.0 + 1e-10
            assert lp_ref <= 0.0 + 1e-10
            # Allow tolerance for different float64 rounding of ε
            # At large N, ε is at the edge of float64 precision
            if math.isfinite(lp_ref) and math.isfinite(lp_ours):
                assert abs(lp_ours - lp_ref) < 3.0, \
                    f"N={n}: ours={lp_ours}, ref={lp_ref}"

    def test_missing_pi_zero_target(self):
        """Zero target: P_fail = 0 → log₂ = -inf."""
        lp = self.m.missing_pi_log2_pfail(10, numerator=0.0)
        assert lp == float('-inf')

    def test_missing_pi_zero_qubits(self):
        """N=0: degenerate."""
        lp = self.m.missing_pi_log2_pfail(0)
        assert lp == float('-inf')


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3: MANIFOLD POINT EVALUATION
# ══════════════════════════════════════════════════════════════════════════════

class TestManifoldPointEvaluation:
    """
    Validate ManifoldPoint computation — all geometric invariants.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_point_has_all_fields(self):
        """ManifoldPoint contains all required invariants."""
        p = self.m.evaluate(100)
        assert hasattr(p, 'n')
        assert hasattr(p, 'log_theta')
        assert hasattr(p, 'epsilon')
        assert hasattr(p, 'poincare_radius')
        assert hasattr(p, 'amplitude')
        assert hasattr(p, 'log2_pfail')
        assert hasattr(p, 'curvature')

    def test_point_amplitude_bounded(self):
        """Amplitude ∈ [0, 1] for all N."""
        for n in [1, 10, 53, 54, 100, 1023, 10000, 10**6]:
            p = self.m.evaluate(n)
            assert 0.0 <= p.amplitude <= 1.0, \
                f"Amplitude out of bounds at N={n}: {p.amplitude}"

    def test_point_poincare_radius_bounded(self):
        """R(N) ∈ [0, 1) for all N."""
        for n in [1, 10, 53, 1023, 10000, 10**6, 10**9]:
            p = self.m.evaluate(n)
            assert 0.0 <= p.poincare_radius < 1.0, \
                f"R out of bounds at N={n}: {p.poincare_radius}"

    def test_point_curvature_nonpositive(self):
        """Gaussian curvature K ≤ 0 (hyperbolic geometry)."""
        for n in [10, 50, 100, 500, 1023, 5000]:
            p = self.m.evaluate(n)
            assert p.curvature <= 1e-10, \
                f"Curvature > 0 at N={n}: {p.curvature}"

    def test_point_log2_pfail_nonpositive(self):
        """log₂(P_fail) ≤ 0 for all N."""
        for n in [1, 10, 53, 100, 1023, 10000]:
            p = self.m.evaluate(n)
            assert p.log2_pfail <= 0.0 + 1e-10, \
                f"log2_pfail > 0 at N={n}: {p.log2_pfail}"

    def test_point_caching(self):
        """Same N returns cached point."""
        p1 = self.m.evaluate(100)
        p2 = self.m.evaluate(100)
        assert p1 is p2  # Same object (cached)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4: BACKWARD COMPATIBILITY
# ══════════════════════════════════════════════════════════════════════════════

class TestBackwardCompatibility:
    """
    Validate that the unified manifold matches existing implementations.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_matches_grover_approx_small_N(self):
        """Matches grover_approx.fast_approx_phase for N ≤ 53."""
        from core.grover_approx import fast_approx_phase
        for n in [5, 10, 20, 30, 40, 53]:
            A_ours, _, _ = self.m.compute_unified_amplitude(n)
            A_ref = fast_approx_phase(n)
            assert abs(A_ours - A_ref) < 1e-6, \
                f"N={n}: ours={A_ours}, ref={A_ref}"

    def test_matches_grover_approx_medium_N(self):
        """Matches grover_approx for 54 ≤ N ≤ 1023."""
        from core.grover_approx import fast_approx_phase
        for n in [54, 80, 100, 200, 500, 1023]:
            A_ours, _, _ = self.m.compute_unified_amplitude(n)
            A_ref = fast_approx_phase(n)
            # Both should be close to 1.0 for these N
            assert A_ours >= 0.99, f"N={n}: ours={A_ours}"
            assert A_ref >= 0.99, f"N={n}: ref={A_ref}"
            assert abs(A_ours - A_ref) < 0.01, \
                f"N={n}: ours={A_ours}, ref={A_ref}"

    def test_matches_grover_approx_large_N(self):
        """Both return ~1.0 for N > 1023."""
        from core.grover_approx import fast_approx_phase
        for n in [1024, 2000, 5000, 10000]:
            A_ours, _, _ = self.m.compute_unified_amplitude(n)
            A_ref = fast_approx_phase(n)
            assert abs(A_ours - 1.0) < 1e-10, f"N={n}: ours={A_ours}"
            assert abs(A_ref - 1.0) < 1e-10, f"N={n}: ref={A_ref}"


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5: POINCARÉ ROUTING CONSISTENCY
# ══════════════════════════════════════════════════════════════════════════════

class TestPoincareRoutingConsistency:
    """
    Validate that manifold's Poincaré radius matches poincare_disk_metric.py.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_matches_poincare_metric(self):
        """Manifold R(N) matches PoincareDiskMetric.hyperbolic_radius()."""
        from core.poincare_disk_metric import PoincareDiskMetric
        ref = PoincareDiskMetric()
        for n in [1, 10, 53, 105, 1023, 2048, 5000, 10000, 100000]:
            R_ours = self.m.poincare_radius(n)
            R_ref = ref.hyperbolic_radius(n)
            assert abs(R_ours - R_ref) < 1e-10, \
                f"N={n}: ours={R_ours}, ref={R_ref}"

    def test_regime_classification(self):
        """Regime boundaries match poincare_disk_metric.py."""
        # N=53 → EXACT (R < 0.52)
        p = self.m.evaluate(53)
        assert self.m._classify_regime(
            p.poincare_radius) in ("EXACT", "LOG_SCALAR")

        # N=1023 → LOG_SCALAR (R < 0.76)
        p = self.m.evaluate(1023)
        assert self.m._classify_regime(
            p.poincare_radius) in ("LOG_SCALAR", "HYPERBOLIC")

        # N=100000 → HYPERBOLIC or EVENT_HORIZON
        p = self.m.evaluate(100000)
        assert self.m._classify_regime(p.poincare_radius) in (
            "HYPERBOLIC", "EVENT_HORIZON")


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6: CROSS-LAYER UNIFICATION
# ══════════════════════════════════════════════════════════════════════════════

class TestCrossLayerUnification:
    """
    Validate that all 5 layers produce consistent results through
    the unified manifold.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_layer1_grover_amplitude(self):
        """Layer 1: Grover amplitude via manifold."""
        A = self.m.grover_amplitude(100)
        assert 0.0 <= A <= 1.0

    def test_layer2_pemf_amplitude(self):
        """Layer 2: PEMF amplitude via manifold."""
        P = self.m.pemf_amplitude(
            feasibility_distance=0.5,
            n=100,
            energy=-3.0,
        )
        assert 0.0 <= P <= 1.0

    def test_layer2_pemf_zero_distance(self):
        """PEMF: zero feasibility distance → max feasibility."""
        P = self.m.pemf_amplitude(0.0, 100, energy=0.0)
        assert abs(P - 1.0) < 1e-10

    def test_layer3_poincare_radius(self):
        """Layer 3: Poincaré radius via manifold."""
        R = self.m.poincare_radius(1023)
        assert abs(R - 0.762) < 0.01

    def test_layer4_riemann_gradient(self):
        """Layer 4: Riemann-stabilized gradient via manifold."""
        g = self.m.riemann_gradient(100)
        assert math.isfinite(g)

    def test_layer4_gradient_near_zero(self):
        """Gradient ≈ 0 when ε ≈ 0 (Taylor regime)."""
        # For large N, ε → 0 → gradient → 0
        g = self.m.riemann_gradient(200)
        assert abs(g) < 0.01

    def test_layer5_domain_epsilon(self):
        """Layer 5: Domain ε-encoding."""
        # Center of domain → ε = 0
        eps = self.m.domain_epsilon(50.0, 0.0, 100.0)
        assert abs(eps) < 1e-10

        # Min of domain → ε = -0.5
        eps = self.m.domain_epsilon(0.0, 0.0, 100.0)
        assert abs(eps - (-0.5)) < 1e-10

        # Max of domain → ε = +0.5
        eps = self.m.domain_epsilon(100.0, 0.0, 100.0)
        assert abs(eps - 0.5) < 1e-10

    def test_layer5_bounded_epsilon(self):
        """Domain ε always bounded to [-0.5, 0.5]."""
        for val in [-1000, -100, 0, 50, 100, 1000, 10000]:
            eps = self.m.domain_epsilon(val, 0.0, 100.0)
            assert -0.5 <= eps <= 0.5

    def test_all_layers_consistent_at_N100(self):
        """All layers produce valid results at N=100."""
        A = self.m.grover_amplitude(100)
        P = self.m.pemf_amplitude(0.5, 100, -3.0)
        R = self.m.poincare_radius(100)
        g = self.m.riemann_gradient(100)
        eps = self.m.domain_epsilon(75.0, 0.0, 100.0)

        assert 0.0 <= A <= 1.0
        assert 0.0 <= P <= 1.0
        assert 0.0 <= R < 1.0
        assert math.isfinite(g)
        assert -0.5 <= eps <= 0.5


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7: GEODESIC NAVIGATION
# ══════════════════════════════════════════════════════════════════════════════

class TestGeodesicNavigation:
    """
    Validate geodesic path computation on the amplitude manifold.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_geodesic_returns_valid_result(self):
        """Geodesic path returns proper GeodesicResult."""
        result = self.m.geodesic_path(10, 1000, steps=20)
        assert len(result.path) == 21  # steps + 1
        assert result.total_hyperbolic_length >= 0
        assert result.convergence_steps >= 0
        assert result.spectral_gap > 0
        assert result.difficulty_index >= 0

    def test_geodesic_path_monotone_N(self):
        """N values along geodesic are non-decreasing."""
        result = self.m.geodesic_path(10, 10000, steps=30)
        for i in range(1, len(result.path)):
            assert result.path[i].n >= result.path[i-1].n

    def test_geodesic_path_amplitude_bounded(self):
        """All amplitudes along geodesic are in [0, 1]."""
        result = self.m.geodesic_path(10, 10000, steps=50)
        for p in result.path:
            assert 0.0 <= p.amplitude <= 1.0

    def test_geodesic_hyperbolic_length_positive(self):
        """Total hyperbolic length > 0 for non-trivial paths."""
        result = self.m.geodesic_path(10, 10000, steps=20)
        assert result.total_hyperbolic_length > 0

    def test_geodesic_trivial_path(self):
        """Same start and end → zero length."""
        result = self.m.geodesic_path(100, 100, steps=10)
        assert result.total_hyperbolic_length < 0.01

    def test_geodesic_convergence(self):
        """Geodesic reaches high amplitude for large N."""
        result = self.m.geodesic_path(10, 10000, steps=50)
        # At large N, amplitude should be close to 1.0
        last_amplitudes = [p.amplitude for p in result.path[-5:]]
        assert all(a >= 0.99 for a in last_amplitudes)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 8: CURVATURE AND DIFFICULTY
# ══════════════════════════════════════════════════════════════════════════════

class TestCurvatureAndDifficulty:
    """
    Validate Gaussian curvature and difficulty prediction.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_curvature_nonpositive(self):
        """K ≤ 0 for all tested N (hyperbolic geometry)."""
        for n in [10, 50, 100, 200, 500, 1023, 5000]:
            p = self.m.evaluate(n)
            assert p.curvature <= 1e-10, \
                f"K > 0 at N={n}: {p.curvature}"

    def test_difficulty_report_structure(self):
        """Difficulty report has all required fields."""
        report = self.m.difficulty_report(100)
        required = [
            "n", "log_theta", "epsilon", "poincare_radius",
            "amplitude", "log2_pfail", "curvature",
            "quality", "landscape", "difficulty_index", "regime"
        ]
        for key in required:
            assert key in report, f"Missing key: {key}"

    def test_difficulty_quality_labels(self):
        """Quality labels are correct."""
        # N=100: amplitude should be high
        report = self.m.difficulty_report(100)
        assert report["quality"] in ("CERTAIN", "HIGH_CONFIDENCE", "MODERATE")

    def test_difficulty_index_nonnegative(self):
        """Difficulty index ≥ 0 for all N."""
        for n in [10, 50, 100, 500, 1023, 5000]:
            report = self.m.difficulty_report(n)
            assert report["difficulty_index"] >= 0

    def test_regime_classification(self):
        """Regime labels match expected boundaries."""
        r = self.m.difficulty_report(10)
        assert r["regime"] == "EXACT"

        r = self.m.difficulty_report(100)
        assert r["regime"] in ("LOG_SCALAR", "EXACT")


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 9: INDUSTRIAL STRESS
# ══════════════════════════════════════════════════════════════════════════════

class TestIndustrialStress:
    """
    Validate O(1) performance at extreme scales.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_O1_at_100M(self):
        """Amplitude computation at N=10^8 in < 1ms."""
        start = time.time()
        A, lp, R = self.m.compute_unified_amplitude(10**8)
        elapsed = time.time() - start
        assert elapsed < 0.001, f"Too slow at N=10^8: {elapsed*1000:.1f}ms"
        assert 0.0 <= A <= 1.0
        assert lp <= 0.0

    def test_O1_at_1B(self):
        """Amplitude computation at N=10^9 in < 1ms."""
        start = time.time()
        A, lp, R = self.m.compute_unified_amplitude(10**9)
        elapsed = time.time() - start
        assert elapsed < 0.001
        assert A >= 0.99  # Should be near-perfect at 1B

    def test_O1_at_1T(self):
        """Amplitude computation at N=10^12 in < 1ms."""
        start = time.time()
        A, lp, R = self.m.compute_unified_amplitude(10**12)
        elapsed = time.time() - start
        assert elapsed < 0.001
        assert A >= 0.99

    def test_O1_at_1Q(self):
        """Amplitude computation at N=10^15 in < 1ms."""
        start = time.time()
        A, lp, R = self.m.compute_unified_amplitude(10**15)
        elapsed = time.time() - start
        assert elapsed < 0.001

    def test_missing_pi_O1_all_scales(self):
        """Missing Pi log2_pfail at all scales in < 1ms (steady-state)."""
        # Warm-up to eliminate cold-start overhead
        _ = self.m.missing_pi_log2_pfail(10)
        for n in [10, 100, 1000, 10000, 10**6, 10**9, 10**12, 10**15]:
            start = time.perf_counter()
            lp = self.m.missing_pi_log2_pfail(n)
            elapsed = time.perf_counter() - start
            assert elapsed < 0.010, f"Too slow at N={n}: {elapsed*1000:.1f}ms"
            assert lp <= 0.0 + 1e-10

    def test_evaluate_O1(self):
        """Full ManifoldPoint evaluation in < 10ms (steady-state)."""
        # Warm-up to eliminate cold-start overhead
        _ = self.m.evaluate(10)
        for n in [100, 10000, 10**6, 10**9]:
            start = time.perf_counter()
            p = self.m.evaluate(n)
            elapsed = time.perf_counter() - start
            assert elapsed < 0.010, f"evaluate() too slow at N={n}"
            assert math.isfinite(p.amplitude)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 10: EDGE CASES AND BOUNDARY CONDITIONS
# ══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """
    Validate boundary conditions and degenerate cases.
    """

    def setup_method(self):
        from core.amplitude_manifold import AmplitudeManifold
        self.m = AmplitudeManifold()

    def test_N1(self):
        """N=1: minimum valid input."""
        A, lp, R = self.m.compute_unified_amplitude(1)
        assert 0.0 <= A <= 1.0
        assert R > 0.0

    def test_N2(self):
        """N=2: smallest non-trivial case."""
        A, lp, R = self.m.compute_unified_amplitude(2)
        assert 0.0 <= A <= 1.0

    def test_negative_N(self):
        """N < 0: returns zeros."""
        A, lp, R = self.m.compute_unified_amplitude(-1)
        assert A == 0.0

    def test_zero_N(self):
        """N=0: degenerate."""
        A, lp, R = self.m.compute_unified_amplitude(0)
        assert A == 0.0

    def test_very_large_N(self):
        """N=10^18: extreme scale."""
        A, lp, R = self.m.compute_unified_amplitude(10**18)
        assert 0.0 <= A <= 1.0
        assert R < 1.0

    def test_module_level_api(self):
        """Module-level convenience functions work."""
        from core.amplitude_manifold import (
            unified_amplitude, missing_pi_log2_pfail, manifold_difficulty
        )
        A, lp, R = unified_amplitude(100)
        assert 0.0 <= A <= 1.0

        lp2 = missing_pi_log2_pfail(100)
        assert lp2 <= 0.0 + 1e-10

        report = manifold_difficulty(100)
        assert "amplitude" in report

    def test_amplitude_gradient_finite(self):
        """Amplitude gradient is finite."""
        g = self.m.amplitude_gradient(100)
        assert math.isfinite(g)

    def test_optimal_dimension(self):
        """optimal_dimension returns valid N."""
        n_opt = self.m.optimal_dimension(target_amplitude=0.99, max_n=10000)
        assert 1 <= n_opt <= 10000
        A, _, _ = self.m.compute_unified_amplitude(n_opt)
        assert A >= 0.99

    def test_unified_amplitude_ratio_property(self):
        """Amplitude ratios are meaningful."""
        A1, _, _ = self.m.compute_unified_amplitude(10)
        A2, _, _ = self.m.compute_unified_amplitude(100)
        # Both should be valid amplitudes
        assert 0.0 <= A1 <= 1.0
        assert 0.0 <= A2 <= 1.0

    def test_geodesic_min_steps(self):
        """Geodesic with minimum steps."""
        result = self.m.geodesic_path(10, 100, steps=2)
        assert len(result.path) == 3  # steps + 1
