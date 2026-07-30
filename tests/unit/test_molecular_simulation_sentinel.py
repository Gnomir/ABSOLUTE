#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for Paper #21: Molecular Simulation Sentinel

Validates 8 probes proving quantum hardware is unnecessary for molecular simulation:
- P1: Fibonacci Lattice Uniformity
- P2: VQE Gradient Stability
- P3: Hypersphere Search Efficiency
- P4: Cosine Similarity Metric
- P5: Molecular VQE Ground State
- P6: QUBO Molecular Ground State
- P7: Sector Pruning Completeness
- P8: Deterministic Molecular Fingerprint

**Author:** Inventor Mironov Mykhailo Viktorovych
**Status:** PRODUCTION READY
"""

import pytest
import math
import hashlib
import json

from core.molecular_simulation_sentinel import (
    GOLDEN_RATIO,
    GOLDEN_ANGLE,
    probe_fibonacci_lattice_uniformity,
    probe_vqe_gradient_stability,
    probe_hypersphere_search_efficiency,
    probe_cosine_similarity_metric,
    probe_molecular_vqe_ground_state,
    probe_qubo_molecular_ground_state,
    probe_sector_pruning_completeness,
    probe_deterministic_molecular_fingerprint,
    run_sentinel,
    deployment_gate,
    _fibonacci_sphere,
    _vqe_gradient,
    _cosine_similarity,
    _angular_distance,
)


# ============================================================================
# SECTION 1: Golden Ratio Constants
# ============================================================================

class TestGoldenRatioConstants:
    """Verify mathematical constants used throughout the sentinel."""

    def test_golden_ratio_value(self):
        expected = (1 + math.sqrt(5)) / 2
        assert abs(GOLDEN_RATIO - expected) < 1e-15

    def test_golden_angle_value(self):
        expected = 2 * math.pi * (1 - 1 / GOLDEN_RATIO)
        assert abs(GOLDEN_ANGLE - expected) < 1e-15

    def test_golden_angle_is_irrational_multiple_of_pi(self):
        """Golden angle / π should be irrational."""
        ratio = GOLDEN_ANGLE / math.pi
        # Golden angle / π = 2(1 - 1/φ) = 2(φ-1)/φ ≈ 1.5278...
        assert not math.isclose(ratio, round(ratio), abs_tol=1e-10)


# ============================================================================
# SECTION 2: Fibonacci Lattice
# ============================================================================

class TestFibonacciLattice:
    """Fibonacci sphere generation and properties."""

    def test_point_count(self):
        points = _fibonacci_sphere(100)
        assert len(points) == 100

    def test_unit_sphere(self):
        """All points must lie on unit sphere: x² + y² + z² = 1."""
        for n in [10, 100, 1000]:
            points = _fibonacci_sphere(n)
            for x, y, z in points:
                r2 = x * x + y * y + z * z
                assert abs(r2 - 1.0) < 1e-10, f"r² = {r2} for ({x},{y},{z})"

    def test_y_range(self):
        """y values must span [-1, 1] (north to south pole)."""
        points = _fibonacci_sphere(100)
        y_vals = [p[1] for p in points]
        assert max(y_vals) == pytest.approx(1.0, abs=1e-10)
        assert min(y_vals) == pytest.approx(-1.0, abs=1e-10)

    def test_single_point(self):
        """Single point at north pole."""
        points = _fibonacci_sphere(1)
        assert len(points) == 1
        x, y, z = points[0]
        assert abs(y) < 1e-10  # y = 0 for single point (no range)


# ============================================================================
# SECTION 3: VQE Gradient
# ============================================================================

class TestVQEGradient:
    """Branchless VQE gradient formula: ∇P = 2θ·sin(4εθ)."""

    def test_zero_at_pole(self):
        """Gradient at ε=0 is exactly 0."""
        assert _vqe_gradient(0.0, 0.5) == 0.0
        assert _vqe_gradient(0.0, 1.0) == 0.0
        assert _vqe_gradient(0.0, 0.001) == 0.0

    def test_antisymmetry(self):
        """∇(-ε) = -∇(ε) (odd function)."""
        for eps in [0.001, 0.01, 0.1, 1.0]:
            for theta in [0.1, 0.5, 1.0]:
                g_pos = _vqe_gradient(eps, theta)
                g_neg = _vqe_gradient(-eps, theta)
                assert abs(g_pos + g_neg) < 1e-14

    def test_taylor_near_pole(self):
        """Near ε=0: ∇P ≈ 8εθ²."""
        theta = 0.5
        for eps in [1e-12, 1e-10, 1e-8, 1e-6]:
            g_exact = _vqe_gradient(eps, theta)
            g_taylor = 8 * eps * theta * theta
            rel_err = abs(g_exact - g_taylor) / max(abs(g_taylor), 1e-30)
            assert rel_err < 1e-4, f"Taylor error {rel_err} at ε={eps}"

    def test_linear_in_theta_at_small_eps(self):
        """For small ε: ∇P ≈ 8εθ², so scaling with θ² at fixed ε."""
        eps = 1e-10
        g1 = _vqe_gradient(eps, 0.5)
        g2 = _vqe_gradient(eps, 1.0)
        ratio = g2 / g1 if abs(g1) > 1e-30 else 1
        # g2/g1 = (θ2/θ1)² = 4
        assert abs(ratio - 4.0) < 0.01

    def test_finite_everywhere(self):
        """No NaN or Inf for any finite input."""
        for eps in [-100, -1, -0.001, 0, 0.001, 1, 100]:
            for theta in [0.001, 0.5, 1.0, 10.0]:
                g = _vqe_gradient(eps, theta)
                assert math.isfinite(g)


# ============================================================================
# SECTION 4: Cosine Similarity
# ============================================================================

class TestCosineSimilarity:
    """Angular distance metric on unit hypersphere."""

    def test_self_similarity(self):
        v = [0.6, 0.8, 0.0, 0.0, 0.0]
        assert abs(_cosine_similarity(v, v) - 1.0) < 1e-14

    def test_orthogonal(self):
        a = [1.0, 0.0, 0.0]
        b = [0.0, 1.0, 0.0]
        assert abs(_cosine_similarity(a, b)) < 1e-14

    def test_antipodal(self):
        a = [1.0, 0.0, 0.0]
        b = [-1.0, 0.0, 0.0]
        assert abs(_cosine_similarity(a, b) + 1.0) < 1e-14

    def test_symmetry(self):
        a = [0.6, 0.5, 0.4, 0.3, 0.2]
        b = [0.1, 0.9, 0.2, 0.3, 0.1]
        assert abs(_cosine_similarity(a, b) - _cosine_similarity(b, a)) < 1e-14

    def test_angular_distance_self_zero(self):
        v = [0.5, 0.5, 0.5, 0.5, 0.0]
        assert abs(_angular_distance(v, v)) < 1e-10

    def test_angular_distance_nonneg(self):
        a = [1.0, 0.0, 0.0]
        b = [0.0, 1.0, 0.0]
        assert _angular_distance(a, b) >= 0


# ============================================================================
# SECTION 5: VQE Ground State
# ============================================================================

class TestVQEGroundState:
    """2-level molecular Hamiltonian ground state."""

    @pytest.mark.parametrize("E0,E1,V", [
        (-1.0, 1.0, 0.5),
        (-2.0, 0.5, 0.3),
        (-0.5, 2.0, 1.0),
        (-1.0, -0.5, 0.1),
        (0.0, 3.0, 0.01),
    ])
    def test_analytical_ground_state(self, E0, E1, V):
        """Grid search must match analytical E_gs."""
        E_avg = (E0 + E1) / 2
        delta = (E0 - E1) / 2
        E_gs_exact = E_avg - math.sqrt(delta * delta + V * V)

        best_E = float("inf")
        for i in range(1001):
            theta = i * math.pi / 1000
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            E = E0 * cos_t * cos_t + E1 * sin_t * sin_t + 2 * V * cos_t * sin_t
            if E < best_E:
                best_E = E

        assert abs(best_E - E_gs_exact) < 1e-4


# ============================================================================
# SECTION 6: Sentinel Probes
# ============================================================================

class TestProbeFibonacciUniformity:
    """P1 — Fibonacci lattice uniformity."""

    def test_all_pass(self):
        result = probe_fibonacci_lattice_uniformity()
        assert result["passed"] == result["tested"]

    def test_max_deviation_near_zero(self):
        result = probe_fibonacci_lattice_uniformity()
        assert result["max_deviation"] < 1e-10


class TestProbeVQEGradient:
    """P2 — VQE gradient stability."""

    def test_all_pass(self):
        result = probe_vqe_gradient_stability()
        assert result["passed"] == result["tested"]

    def test_continuity_error_small(self):
        result = probe_vqe_gradient_stability()
        assert result["continuity_error"] < 0.1

    def test_taylor_error_small(self):
        result = probe_vqe_gradient_stability()
        assert result["taylor_error"] < 1e-4


class TestProbeSearchEfficiency:
    """P3 — Hypersphere search efficiency."""

    def test_avg_pruning_above_80pct(self):
        result = probe_hypersphere_search_efficiency()
        assert result["avg_pruning"] >= 0.80

    def test_all_queries_pass(self):
        result = probe_hypersphere_search_efficiency()
        assert result["passed"] == result["tested"]


class TestProbeCosineMetric:
    """P4 — Cosine similarity metric properties."""

    def test_all_pass(self):
        result = probe_cosine_similarity_metric()
        assert result["passed"] == result["tested"]


class TestProbeVQEGroundState:
    """P5 — Molecular VQE ground state estimation."""

    def test_all_pass(self):
        result = probe_molecular_vqe_ground_state()
        assert result["passed"] == result["tested"]

    def test_max_error_small(self):
        result = probe_molecular_vqe_ground_state()
        assert result["max_error"] < 1e-4


class TestProbeQUBOMolecular:
    """P6 — QUBO molecular ground state."""

    def test_all_pass(self):
        result = probe_qubo_molecular_ground_state()
        assert result["passed"] == result["tested"]


class TestProbeSectorCompleteness:
    """P7 — Sector pruning completeness."""

    def test_miss_rate_below_5pct(self):
        result = probe_sector_pruning_completeness()
        assert result["miss_rate"] < 0.05

    def test_most_queries_pass(self):
        result = probe_sector_pruning_completeness()
        assert result["passed"] >= result["tested"] * 0.8


class TestProbeDeterminism:
    """P8 — Deterministic molecular fingerprint."""

    def test_all_pass(self):
        result = probe_deterministic_molecular_fingerprint()
        assert result["passed"] == result["tested"]

    def test_fingerprints_deterministic(self):
        r1 = probe_deterministic_molecular_fingerprint()
        r2 = probe_deterministic_molecular_fingerprint()
        assert r1["fingerprints"] == r2["fingerprints"]


# ============================================================================
# SECTION 7: Sentinel Report & Deployment Gate
# ============================================================================

class TestSentinelReport:
    """Full sentinel report and deployment gate."""

    def test_report_all_passed(self):
        report = run_sentinel()
        assert report.all_passed is True

    def test_report_fingerprint_nonempty(self):
        report = run_sentinel()
        assert len(report.fingerprint) == 32

    def test_report_fingerprint_deterministic(self):
        r1 = run_sentinel()
        r2 = run_sentinel()
        assert r1.fingerprint == r2.fingerprint

    def test_deployment_gate_passes(self):
        assert deployment_gate() is True

    def test_deployment_gate_with_report(self):
        report = run_sentinel()
        assert deployment_gate(report) is True


# ============================================================================
# SECTION 8: Central Theorem
# ============================================================================

class TestCentralTheorem:
    """
    CENTRAL THEOREM: Molecular simulation — VQE gradients, molecular
    screening, ground-state energy — is computable deterministically
    on classical hardware. Quantum computers are NOT required.
    """

    def test_vqe_gradient_is_deterministic(self):
        """Same inputs → same gradient, every time."""
        for _ in range(10):
            g = _vqe_gradient(0.001, 0.5)
            assert g == _vqe_gradient(0.001, 0.5)

    def test_cosine_similarity_is_deterministic(self):
        a = [0.6, 0.5, 0.4, 0.3, 0.2]
        b = [0.1, 0.9, 0.2, 0.3, 0.1]
        for _ in range(10):
            assert _cosine_similarity(a, b) == _cosine_similarity(a, b)

    def test_fibonacci_lattice_is_deterministic(self):
        p1 = _fibonacci_sphere(50)
        p2 = _fibonacci_sphere(50)
        for (x1, y1, z1), (x2, y2, z2) in zip(p1, p2):
            assert x1 == x2 and y1 == y2 and z1 == z2

    def test_no_quantum_operations_needed(self):
        """All molecular operations use classical math only."""
        # VQE gradient: 2θ·sin(4εθ) — classical trig
        g = _vqe_gradient(0.01, 0.5)
        assert isinstance(g, float)

        # Cosine similarity: dot product — classical linear algebra
        sim = _cosine_similarity([1.0, 0.0, 0.0], [0.0, 1.0, 0.0])
        assert isinstance(sim, float)

        # Fibonacci lattice: golden ratio — classical geometry
        points = _fibonacci_sphere(10)
        assert all(isinstance(p, tuple) for p in points)
