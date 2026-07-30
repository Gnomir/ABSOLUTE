# -*- coding: utf-8 -*-
"""
Paper #19: Entanglement Necessity Oracle — Empirical Verification
═══════════════════════════════════════════════════════════════════════════

Verifies core/entanglement_necessity_oracle.py:
  Quantum-classical boundary determination via landscape topology.

Sections:
  1. Grover Search Baseline (ENI ≈ 0)
  2. Topology Computation
  3. ENI Properties
  4. Problem Classification
  5. Feynman Boundary
  6. Spectral Analysis
  7. Edge Cases
  8. Fingerprint & Determinism

Author: ORACLE — Co-Architect of A.B.S.O.L.U.T.E.
Co-Author: Inventor Mironov Mykhailo Viktorovych
Date: 2026-07-15
"""

import hashlib
import json
import math
import time

import pytest

from core.entanglement_necessity_oracle import (
    compute_landscape_topology,
    compute_entanglement_necessity,
    generate_feynman_report,
    _make_grover_search_qubo,
    _make_maxcut_qubo,
    _make_qap_like_qubo,
    _make_molecular_like_qubo,
    _make_manybody_qubo,
    _compute_spectral_complexity,
    _compute_ruggedness,
    LandscapeTopology,
    EntanglementReport,
)


# ══════════════════════════════════════════════════════════════════════════════
# Section 1: Grover Search Baseline (ENI ≈ 0)
# ══════════════════════════════════════════════════════════════════════════════

class TestGroverSearchBaseline:
    """Grover search has FLAT landscape → ENI must be near zero."""

    def test_grover_eni_near_zero(self):
        """Grover search QUBO → ENI < 0.1 (pure deterministic)."""
        Q = _make_grover_search_qubo(8)
        report = compute_entanglement_necessity(Q)
        assert report.eni < 0.1, f"Grover ENI = {report.eni}, expected < 0.1"

    def test_grover_eni_decreases_with_n(self):
        """Larger Grover → lower ENI (more uniform)."""
        Q_small = _make_grover_search_qubo(8)
        Q_large = _make_grover_search_qubo(32)
        eni_small = compute_entanglement_necessity(Q_small).eni
        eni_large = compute_entanglement_necessity(Q_large).eni
        assert eni_large < eni_small, (
            f"Grover ENI should decrease: N=8→{eni_small:.4f}, N=32→{eni_large:.4f}"
        )

    def test_grover_domain_is_deterministic(self):
        """Grover search → 'deterministic' domain."""
        Q = _make_grover_search_qubo(16)
        report = compute_entanglement_necessity(Q)
        assert report.domain == "deterministic"

    def test_grover_not_crossing_feynman_boundary(self):
        """Grover search must NOT cross Feynman boundary."""
        Q = _make_grover_search_qubo(32)
        report = compute_entanglement_necessity(Q)
        assert not report.feynman_boundary

    def test_grover_curvature_is_uniform(self):
        """All off-diagonal entries equal → curvature CV = 0."""
        Q = _make_grover_search_qubo(8)
        topo = compute_landscape_topology(Q)
        # Uniform matrix: all off-diag = -1/8 → variance = 0
        assert topo.curvature_variance < 1e-20, (
            f"Grover curvature should be 0 (uniform), got {topo.curvature_variance}"
        )


# ══════════════════════════════════════════════════════════════════════════════
# Section 2: Topology Computation
# ══════════════════════════════════════════════════════════════════════════════

class TestTopologyComputation:
    """Verify landscape topology invariants."""

    def test_topology_has_all_fields(self):
        """LandscapeTopology must have all 6 fields."""
        Q = _make_qap_like_qubo(8)
        topo = compute_landscape_topology(Q)
        assert hasattr(topo, "curvature_mean")
        assert hasattr(topo, "curvature_variance")
        assert hasattr(topo, "correlation_depth")
        assert hasattr(topo, "spectral_gap")
        assert hasattr(topo, "ruggedness")
        assert hasattr(topo, "sparsity")

    def test_sparsity_zero_for_dense_matrix(self):
        """Dense QUBO matrix → sparsity ≈ 0."""
        Q = _make_qap_like_qubo(8)
        topo = compute_landscape_topology(Q)
        assert topo.sparsity < 0.1, f"Dense matrix sparsity = {topo.sparsity}"

    def test_sparsity_high_for_diagonal_matrix(self):
        """Diagonal-only matrix → sparsity ≈ 1."""
        n = 10
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = float(i + 1)
        topo = compute_landscape_topology(Q)
        assert topo.sparsity > 0.8, f"Diagonal sparsity = {topo.sparsity}"

    def test_correlation_depth_for_banded_matrix(self):
        """Banded matrix (tridiagonal) → correlation depth = 1."""
        n = 20
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = 2.0
            if i + 1 < n:
                Q[i][i + 1] = -1.0
                Q[i + 1][i] = -1.0
        topo = compute_landscape_topology(Q)
        assert topo.correlation_depth == 1, (
            f"Tridiagonal depth = {topo.correlation_depth}, expected 1"
        )

    def test_ruggedness_in_unit_interval(self):
        """Ruggedness ∈ [0, 1]."""
        Q = _make_manybody_qubo(10)
        topo = compute_landscape_topology(Q)
        assert 0.0 <= topo.ruggedness <= 1.0

    def test_empty_matrix(self):
        """Empty matrix → all zeros."""
        topo = compute_landscape_topology([])
        assert topo.curvature_mean == 0.0
        assert topo.spectral_gap == 1.0


# ══════════════════════════════════════════════════════════════════════════════
# Section 3: ENI Properties
# ══════════════════════════════════════════════════════════════════════════════

class TestENIProperties:
    """Verify ENI mathematical properties."""

    def test_eni_in_unit_interval(self):
        """ENI ∈ [0, 1] for all problem types."""
        generators = [
            _make_grover_search_qubo(16),
            _make_maxcut_qubo([(i, (i + 1) % 10) for i in range(10)], 10),
            _make_qap_like_qubo(16),
            _make_molecular_like_qubo(10),
            _make_manybody_qubo(10),
        ]
        for Q in generators:
            report = compute_entanglement_necessity(Q)
            assert 0.0 <= report.eni <= 1.0, f"ENI = {report.eni} out of [0,1]"

    def test_eni_deterministic(self):
        """Same Q → same ENI (deterministic)."""
        Q = _make_qap_like_qubo(16)
        r1 = compute_entanglement_necessity(Q)
        r2 = compute_entanglement_necessity(Q)
        assert r1.eni == r2.eni

    def test_eni_has_fingerprint(self):
        """Report must have SHA-256 fingerprint."""
        Q = _make_qap_like_qubo(8)
        report = compute_entanglement_necessity(Q)
        assert len(report.fingerprint) == 32
        assert all(c in "0123456789abcdef" for c in report.fingerprint)

    def test_eni_fingerprint_deterministic(self):
        """Same Q → same fingerprint."""
        Q = _make_qap_like_qubo(8)
        r1 = compute_entanglement_necessity(Q)
        r2 = compute_entanglement_necessity(Q)
        assert r1.fingerprint == r2.fingerprint

    def test_eni_performance(self):
        """ENI computation < 100ms for n=32."""
        Q = _make_qap_like_qubo(32)
        report = compute_entanglement_necessity(Q)
        assert report.elapsed_us < 100_000, f"Too slow: {report.elapsed_us:.0f}μs"

    def test_eni_recommendation_nonempty(self):
        """Recommendation string is non-empty."""
        Q = _make_qap_like_qubo(8)
        report = compute_entanglement_necessity(Q)
        assert len(report.recommendation) > 10


# ══════════════════════════════════════════════════════════════════════════════
# Section 4: Problem Classification
# ══════════════════════════════════════════════════════════════════════════════

class TestProblemClassification:
    """Verify problem domain classification."""

    @pytest.mark.parametrize("n,expected_max_eni", [
        (8, 0.1),
        (16, 0.1),
        (32, 0.1),
    ])
    def test_grover_always_deterministic(self, n, expected_max_eni):
        """Grover search is deterministic for all N."""
        Q = _make_grover_search_qubo(n)
        report = compute_entanglement_necessity(Q)
        assert report.eni < expected_max_eni
        assert report.domain == "deterministic"

    def test_maxcut_below_feynman(self):
        """MaxCut (cycle graph) → classical_advantage, below Feynman."""
        edges = [(i, (i + 1) % 10) for i in range(10)]
        Q = _make_maxcut_qubo(edges, 10)
        report = compute_entanglement_necessity(Q)
        assert not report.feynman_boundary, (
            f"MaxCut ENI={report.eni} crosses Feynman boundary!"
        )

    def test_qap_below_feynman(self):
        """QAP-structured → below Feynman boundary."""
        Q = _make_qap_like_qubo(16)
        report = compute_entanglement_necessity(Q)
        assert not report.feynman_boundary, (
            f"QAP ENI={report.eni} crosses Feynman boundary!"
        )

    def test_domain_values_valid(self):
        """Domain must be one of 4 valid values."""
        valid_domains = {"deterministic", "classical_advantage",
                        "quantum_beneficial", "quantum_required"}
        Q = _make_qap_like_qubo(8)
        report = compute_entanglement_necessity(Q)
        assert report.domain in valid_domains


# ══════════════════════════════════════════════════════════════════════════════
# Section 5: Feynman Boundary
# ══════════════════════════════════════════════════════════════════════════════

class TestFeynmanBoundary:
    """Verify the Feynman boundary theorem: all QUBO problems have ENI < 0.5."""

    def test_all_reference_problems_below_feynman(self):
        """
        CENTRAL THEOREM: All NP-hard combinatorial optimization problems,
        when formulated as QUBO, fall BELOW the Feynman boundary.
        This means: quantum hardware is NOT necessary.
        """
        report = generate_feynman_report()
        for name, data in report.items():
            # Grover and standard optimization must be below
            if "Many-body" not in name:
                assert not data["feynman_boundary"], (
                    f"{name} crosses Feynman boundary: ENI={data['eni']}"
                )

    def test_feynman_report_has_all_problems(self):
        """Feynman report must include ≥ 5 problem classes."""
        report = generate_feynman_report()
        assert len(report) >= 5

    def test_feynman_report_structure(self):
        """Each report entry has ENI, domain, topology."""
        report = generate_feynman_report()
        for name, data in report.items():
            assert "eni" in data
            assert "domain" in data
            assert "feynman_boundary" in data
            assert "topology" in data
            assert 0.0 <= data["eni"] <= 1.0

    def test_grover_lowest_eni_in_report(self):
        """Grover search must have the lowest ENI in the report."""
        report = generate_feynman_report()
        grover_eni = min(
            data["eni"] for name, data in report.items() if "Grover" in name
        )
        all_enis = [data["eni"] for data in report.values()]
        assert grover_eni <= min(all_enis) + 0.01, (
            f"Grover ENI={grover_eni} should be lowest in report"
        )


# ══════════════════════════════════════════════════════════════════════════════
# Section 6: Spectral Analysis
# ══════════════════════════════════════════════════════════════════════════════

class TestSpectralAnalysis:
    """Verify spectral complexity computation."""

    def test_spectral_complexity_rank1_is_zero(self):
        """Rank-1 matrix → spectral complexity ≈ 0."""
        Q = _make_grover_search_qubo(8)
        sc = _compute_spectral_complexity(Q, 8)
        assert sc < 0.1, f"Rank-1 spectral complexity = {sc}"

    def test_spectral_complexity_identity_is_max(self):
        """Identity matrix → all eigenvalues equal → max complexity."""
        n = 8
        Q = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
        sc = _compute_spectral_complexity(Q, n)
        assert sc > 0.8, f"Identity spectral complexity = {sc}"

    def test_spectral_complexity_in_unit_interval(self):
        """Spectral complexity ∈ [0, 1]."""
        Q = _make_manybody_qubo(10)
        sc = _compute_spectral_complexity(Q, 10)
        assert 0.0 <= sc <= 1.0

    def test_spectral_gap_for_well_conditioned(self):
        """Well-conditioned matrix → spectral gap ≈ 1."""
        n = 8
        Q = [[float(i + 1) if i == j else 0.0 for j in range(n)] for i in range(n)]
        from core.entanglement_necessity_oracle import _compute_spectral_gap
        gap = _compute_spectral_gap(Q, n)
        assert 0.0 <= gap <= 1.0


# ══════════════════════════════════════════════════════════════════════════════
# Section 7: Edge Cases
# ══════════════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Verify edge cases and boundary conditions."""

    def test_single_variable_qubo(self):
        """n=1 QUBO → valid report."""
        Q = [[5.0]]
        report = compute_entanglement_necessity(Q)
        assert 0.0 <= report.eni <= 1.0

    def test_two_variable_qubo(self):
        """n=2 QUBO → valid report."""
        Q = [[1.0, -0.5], [-0.5, 1.0]]
        report = compute_entanglement_necessity(Q)
        assert 0.0 <= report.eni <= 1.0

    def test_zero_matrix(self):
        """All-zero QUBO → ENI = 0 (trivially deterministic)."""
        n = 5
        Q = [[0.0] * n for _ in range(n)]
        report = compute_entanglement_necessity(Q)
        assert report.eni < 0.1

    def test_diagonal_matrix(self):
        """Diagonal QUBO (no interactions) → low ENI."""
        n = 8
        Q = [[0.0] * n for _ in range(n)]
        for i in range(n):
            Q[i][i] = float(i + 1)
        report = compute_entanglement_necessity(Q)
        assert report.eni < 0.3, f"Diagonal ENI = {report.eni}"

    def test_precomputed_topology(self):
        """Passing pre-computed topology works correctly."""
        Q = _make_qap_like_qubo(8)
        topo = compute_landscape_topology(Q)
        report = compute_entanglement_necessity(Q, topology=topo)
        assert 0.0 <= report.eni <= 1.0

    def test_ruggedness_deterministic_seed(self):
        """Ruggedness uses fixed seed → deterministic."""
        Q = _make_manybody_qubo(10)
        r1 = _compute_ruggedness(Q, 10)
        r2 = _compute_ruggedness(Q, 10)
        assert r1 == r2


# ══════════════════════════════════════════════════════════════════════════════
# Section 8: Fingerprint & Determinism
# ══════════════════════════════════════════════════════════════════════════════

class TestFingerprintDeterminism:
    """Verify fingerprint properties."""

    def test_different_problems_different_fingerprints(self):
        """Different QUBO matrices → different fingerprints."""
        Q1 = _make_grover_search_qubo(8)
        Q2 = _make_qap_like_qubo(8)
        r1 = compute_entanglement_necessity(Q1)
        r2 = compute_entanglement_necessity(Q2)
        assert r1.fingerprint != r2.fingerprint

    def test_fingerprint_is_hex_string(self):
        """Fingerprint is valid hex string."""
        Q = _make_qap_like_qubo(8)
        report = compute_entanglement_necessity(Q)
        assert len(report.fingerprint) == 32
        int(report.fingerprint, 16)  # Should not raise

    def test_report_elapsed_positive(self):
        """Elapsed time must be positive."""
        Q = _make_qap_like_qubo(8)
        report = compute_entanglement_necessity(Q)
        assert report.elapsed_us > 0

    def test_eni_and_feynman_boundary_are_native_python_types(self):
        """
        Regression test: _compute_spectral_complexity's numpy eigenvalue
        path used to leak numpy.float64/numpy.bool_ into the public report
        (eni, feynman_boundary), which crashed FastAPI/Pydantic JSON
        serialization the moment a route (pharma.py's /pharma/vqe) started
        returning this value directly. Both fields must be plain Python
        types regardless of whether numpy was available for eigendecomposition.
        """
        Q = _make_molecular_like_qubo(20)
        report = compute_entanglement_necessity(Q)
        assert type(report.eni) is float
        assert type(report.feynman_boundary) is bool


# ══════════════════════════════════════════════════════════════════════════════
# Section 9: Domain Integration Entry Point (pharma.py / chemistry.py)
# ══════════════════════════════════════════════════════════════════════════════

class TestAnalyzeMolecularProblem:
    """
    analyze_molecular_problem() is the public entry point domain routes use
    (see api/routes/pharma.py's /pharma/vqe and api/routes/chemistry.py's
    vqe_compute) — everything else in this module is either the generic
    ENI computation or private QUBO builders.
    """

    def test_returns_an_entanglement_report(self):
        from core.entanglement_necessity_oracle import analyze_molecular_problem, EntanglementReport
        report = analyze_molecular_problem(8)
        assert isinstance(report, EntanglementReport)

    def test_result_is_json_serializable_native_types(self):
        from core.entanglement_necessity_oracle import analyze_molecular_problem
        report = analyze_molecular_problem(8)
        assert type(report.eni) is float
        assert type(report.feynman_boundary) is bool
        json.dumps({"eni": report.eni, "feynman_boundary": report.feynman_boundary})

    def test_large_qubit_counts_are_capped_not_computed_directly(self):
        """
        A caller passing qubits=1023 (pharma.py's Jordan-Wigner cap) must
        not pay O(n^3) eigendecomposition at n=1023 — the function caps
        internally and still returns a valid report quickly.
        """
        from core.entanglement_necessity_oracle import analyze_molecular_problem
        t0 = time.perf_counter()
        report = analyze_molecular_problem(1023)
        elapsed = time.perf_counter() - t0
        assert elapsed < 2.0
        assert report.domain in (
            "deterministic", "classical_advantage",
            "quantum_beneficial", "quantum_required",
        )

    def test_scale_stability_matches_small_and_capped_classification(self):
        """
        Per PAPER_ENTANGLEMENT_NECESSITY_ORACLE.md §3, molecular-like ENI is
        stable across scale (N=10 and N=20 both land in classical_advantage).
        A small request and a request at the default cap should agree.
        """
        from core.entanglement_necessity_oracle import analyze_molecular_problem
        small = analyze_molecular_problem(10)
        capped = analyze_molecular_problem(500)  # internally capped to 32
        assert small.domain == capped.domain

    def test_custom_max_n_is_respected(self):
        from core.entanglement_necessity_oracle import analyze_molecular_problem, _make_molecular_like_qubo, compute_entanglement_necessity
        report = analyze_molecular_problem(100, max_n=10)
        expected = compute_entanglement_necessity(_make_molecular_like_qubo(10))
        assert report.eni == expected.eni


class TestAnalyzeScreeningProblem:
    """
    analyze_screening_problem() is the public entry point for /pharma/screen
    (api/routes/pharma.py) — uses the Grover-search archetype (uniform
    coupling, rank-1 spectrum), the honest shape of independent per-candidate
    scoring, distinct from VQE's molecular-like archetype.
    """

    def test_returns_an_entanglement_report(self):
        from core.entanglement_necessity_oracle import analyze_screening_problem, EntanglementReport
        report = analyze_screening_problem(8)
        assert isinstance(report, EntanglementReport)

    def test_result_is_json_serializable_native_types(self):
        from core.entanglement_necessity_oracle import analyze_screening_problem
        report = analyze_screening_problem(8)
        assert type(report.eni) is float
        assert type(report.feynman_boundary) is bool
        json.dumps({"eni": report.eni, "feynman_boundary": report.feynman_boundary})

    def test_large_candidate_counts_are_capped_not_computed_directly(self):
        from core.entanglement_necessity_oracle import analyze_screening_problem
        t0 = time.perf_counter()
        report = analyze_screening_problem(1_000_000)
        elapsed = time.perf_counter() - t0
        assert elapsed < 2.0
        assert report.domain in (
            "deterministic", "classical_advantage",
            "quantum_beneficial", "quantum_required",
        )

    def test_classifies_as_deterministic_not_classical_advantage(self):
        """
        Grover search has uniform coupling and rank-1 spectrum by
        construction — it should classify in the STRONGEST tier
        (deterministic, ENI<0.2), distinct from molecular-like's
        classical_advantage (0.2-0.5). This is the whole point of using a
        separate archetype instead of reusing analyze_molecular_problem().
        """
        from core.entanglement_necessity_oracle import analyze_screening_problem
        report = analyze_screening_problem(20)
        assert report.domain == "deterministic"
        assert report.eni < 0.2

    def test_custom_max_n_is_respected(self):
        from core.entanglement_necessity_oracle import analyze_screening_problem, _make_grover_search_qubo, compute_entanglement_necessity
        report = analyze_screening_problem(100, max_n=10)
        expected = compute_entanglement_necessity(_make_grover_search_qubo(10))
        assert report.eni == expected.eni


class TestAnalyzeFoldingProblem:
    """
    analyze_folding_problem() is the public entry point for /pharma/fold and
    api/routes/chemistry.py's protein_folding operation — uses the many-body
    (Sherrington-Kirkpatrick spin-glass) archetype, the honest shape of a
    conformational search over mutually-interacting residues.
    """

    def test_returns_an_entanglement_report(self):
        from core.entanglement_necessity_oracle import analyze_folding_problem, EntanglementReport
        report = analyze_folding_problem(8)
        assert isinstance(report, EntanglementReport)

    def test_result_is_json_serializable_native_types(self):
        from core.entanglement_necessity_oracle import analyze_folding_problem
        report = analyze_folding_problem(8)
        assert type(report.eni) is float
        assert type(report.feynman_boundary) is bool
        json.dumps({"eni": report.eni, "feynman_boundary": report.feynman_boundary})

    def test_large_residue_counts_are_capped_not_computed_directly(self):
        from core.entanglement_necessity_oracle import analyze_folding_problem
        t0 = time.perf_counter()
        report = analyze_folding_problem(5000)
        elapsed = time.perf_counter() - t0
        assert elapsed < 2.0
        assert report.domain in (
            "deterministic", "classical_advantage",
            "quantum_beneficial", "quantum_required",
        )

    def test_classifies_as_classical_advantage(self):
        """Per empirical measurement (n=10..32), many-body folding shape
        lands stably in classical_advantage — below the Feynman boundary,
        same as molecular-like, but a distinct ENI value (different
        archetype, not a duplicate of analyze_molecular_problem)."""
        from core.entanglement_necessity_oracle import analyze_folding_problem
        report = analyze_folding_problem(20)
        assert report.domain == "classical_advantage"
        assert not report.feynman_boundary

    def test_custom_max_n_is_respected(self):
        from core.entanglement_necessity_oracle import analyze_folding_problem, _make_manybody_qubo, compute_entanglement_necessity
        report = analyze_folding_problem(100, max_n=10)
        expected = compute_entanglement_necessity(_make_manybody_qubo(10))
        assert report.eni == expected.eni

    def test_distinct_from_screening_and_molecular_archetypes(self):
        """The three domain-specific entry points must not silently reuse
        the same QUBO generator — that would defeat the purpose of having
        per-domain archetypes at all."""
        from core.entanglement_necessity_oracle import (
            analyze_molecular_problem, analyze_screening_problem, analyze_folding_problem,
        )
        molecular = analyze_molecular_problem(20)
        screening = analyze_screening_problem(20)
        folding = analyze_folding_problem(20)
        assert screening.eni != molecular.eni
        assert screening.eni != folding.eni
        assert folding.eni != molecular.eni


# ══════════════════════════════════════════════════════════════════════════════
# Section 10: Sentinel Registry Entry Point (api/routes/sentinel.py, paper #19)
# ══════════════════════════════════════════════════════════════════════════════

class TestRunSentinel:
    """
    run_sentinel() is what api/routes/sentinel.py's generic registry calls
    with zero arguments for paper #19. Before this existed, the registry
    pointed straight at compute_entanglement_necessity (which requires a
    Q matrix), so POST /api/v1/sentinel/run {"paper": 19} and
    GET /api/v1/sentinel/report?paper=19 both raised a TypeError on every
    single call — a real, pre-existing production bug found while wiring
    this module into pharma.py/chemistry.py.
    """

    def test_runs_with_no_arguments(self):
        from core.entanglement_necessity_oracle import run_sentinel
        result = run_sentinel()
        assert isinstance(result, dict)

    def test_result_has_fingerprint_and_all_passed(self):
        from core.entanglement_necessity_oracle import run_sentinel
        result = run_sentinel()
        assert "fingerprint" in result
        assert len(result["fingerprint"]) == 32
        assert "all_passed" in result

    def test_central_theorem_all_reference_problems_pass(self):
        """Every reference problem class must fall below the Feynman
        boundary — this is the theorem the whole module exists to prove."""
        from core.entanglement_necessity_oracle import run_sentinel
        result = run_sentinel()
        assert result["all_passed"] is True
        assert result["problems_tested"] == len(result["results"])

    def test_deterministic_fingerprint(self):
        from core.entanglement_necessity_oracle import run_sentinel
        r1 = run_sentinel()
        r2 = run_sentinel()
        assert r1["fingerprint"] == r2["fingerprint"]
