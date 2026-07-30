# -*- coding: utf-8 -*-
"""
Tests for Molecular Screening Sentinel v2 (Paper #22).
Cascading Invariant Lattice — 6 theorem-grounded probes in 3 layers.

Each probe protects a SPECIFIC THEOREM from the Inventor's papers:
  L1: Theorem 1 + Corollary 1 (PAPER_TWO_GROVER_TECHNOLOGIES §3.1)
  L2: Theorem 3 (PAPER_09 §4.3 — Mantissa Horizon)
  L3: Bridge Formula (PAPER_TWO_GROVER_TECHNOLOGIES §3.3)
  L4: Poincaré Routing (PAPER_09 §4.4)
  L5: Cross-Engine Invariant (PAPER_09 §4.4)
  L6: Theorems 4+5 (PAPER_TWO_GROVER_TECHNOLOGIES §8.5)
"""

import math
import pytest
import hashlib


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 1: Amplitude Foundation (Theorems of Stage 1)
# ══════════════════════════════════════════════════════════════════════════════

class TestL1RankingPreservation:
    """L1: argmax P_i = argmin |ε_i · θ_i| — Theorem 1 + Corollary 1 (§3.1)."""

    def test_probe_passes(self):
        from core.molecular_screening_sentinel import probe_l1_ranking_preservation
        probe = probe_l1_ranking_preservation()
        assert probe.passed is True

    def test_no_violations(self):
        from core.molecular_screening_sentinel import probe_l1_ranking_preservation
        probe = probe_l1_ranking_preservation()
        assert probe.max_deviation == 0.0

    def test_probe_id(self):
        from core.molecular_screening_sentinel import probe_l1_ranking_preservation
        probe = probe_l1_ranking_preservation()
        assert probe.probe_id == "L1_RANKING_PRESERVATION"
        assert probe.layer == 1

    def test_samples_tested(self):
        from core.molecular_screening_sentinel import probe_l1_ranking_preservation
        probe = probe_l1_ranking_preservation(n_samples=100)
        assert probe.n_samples > 0

    def test_theorem_ref(self):
        from core.molecular_screening_sentinel import probe_l1_ranking_preservation
        probe = probe_l1_ranking_preservation()
        assert "Theorem 1" in probe.theorem_ref
        assert "Corollary 1" in probe.theorem_ref


class TestL2MantissaHorizon:
    """L2: P=1.0 for N>1023, phase transition at n_MH≈106 (Theorem 3, Paper 09)."""

    def test_probe_passes(self):
        from core.molecular_screening_sentinel import probe_l2_mantissa_horizon
        probe = probe_l2_mantissa_horizon()
        assert probe.passed is True

    def test_all_test_points_correct(self):
        from core.molecular_screening_sentinel import probe_l2_mantissa_horizon
        probe = probe_l2_mantissa_horizon()
        assert probe.max_deviation == 0.0

    def test_probe_id(self):
        from core.molecular_screening_sentinel import probe_l2_mantissa_horizon
        probe = probe_l2_mantissa_horizon()
        assert probe.probe_id == "L2_MANTISSA_HORIZON"
        assert probe.layer == 1

    def test_custom_test_points(self):
        from core.molecular_screening_sentinel import probe_l2_mantissa_horizon
        custom = [10, 53, 100, 1024, 5000]
        probe = probe_l2_mantissa_horizon(test_points=custom)
        assert probe.passed is True

    def test_theorem_ref(self):
        from core.molecular_screening_sentinel import probe_l2_mantissa_horizon
        probe = probe_l2_mantissa_horizon()
        assert "Theorem 3" in probe.theorem_ref
        assert "Paper 09" in probe.theorem_ref or "PAPER_09" in probe.theorem_ref


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 2: Bridge & Routing (Connection between technologies)
# ══════════════════════════════════════════════════════════════════════════════

class TestL3BridgeConvergence:
    """L3: |Δ_opt|≤0.5, deterministic, Δ_opt=-ε a.e. (Bridge Formula eq.20 §8.7)."""

    def test_probe_passes(self):
        from core.molecular_screening_sentinel import probe_l3_bridge_convergence
        probe = probe_l3_bridge_convergence()
        assert probe.passed is True

    def test_bridge_within_half(self):
        """|Δ_opt| ≤ 0.5 by mathematical definition."""
        from core.molecular_screening_sentinel import probe_l3_bridge_convergence
        probe = probe_l3_bridge_convergence()
        # max_deviation tracks UNEXPECTED identity deviations (not edge cases)
        assert probe.max_deviation < 1e-6

    def test_probe_id(self):
        from core.molecular_screening_sentinel import probe_l3_bridge_convergence
        probe = probe_l3_bridge_convergence()
        assert probe.probe_id == "L3_BRIDGE_CONVERGENCE"
        assert probe.layer == 2

    def test_edge_cases_counted(self):
        """Half-integer k_raw edge cases are counted but not failures."""
        from core.molecular_screening_sentinel import probe_l3_bridge_convergence
        probe = probe_l3_bridge_convergence()
        # Value contains edge_cases=N
        assert "edge_cases=" in probe.value

    def test_theorem_ref(self):
        from core.molecular_screening_sentinel import probe_l3_bridge_convergence
        probe = probe_l3_bridge_convergence()
        assert "Bridge" in probe.theorem_ref or "bridge" in probe.theorem_ref.lower()


class TestL4PoincareRouting:
    """L4: R(n)=tanh(log₂(n+1)/10) matches regime dispatch (§4.4 Paper 09)."""

    def test_probe_passes(self):
        from core.molecular_screening_sentinel import probe_l4_poincare_routing
        probe = probe_l4_poincare_routing()
        assert probe.passed is True

    def test_no_deviations(self):
        from core.molecular_screening_sentinel import probe_l4_poincare_routing
        probe = probe_l4_poincare_routing()
        assert probe.max_deviation == 0.0

    def test_probe_id(self):
        from core.molecular_screening_sentinel import probe_l4_poincare_routing
        probe = probe_l4_poincare_routing()
        assert probe.probe_id == "L4_POINCARE_ROUTING"
        assert probe.layer == 2

    def test_boundary_values_in_output(self):
        """R(106) and R(1023) documented in probe value."""
        from core.molecular_screening_sentinel import probe_l4_poincare_routing
        probe = probe_l4_poincare_routing()
        assert "R(106)=" in probe.value
        assert "R(1023)=" in probe.value

    def test_theorem_ref(self):
        from core.molecular_screening_sentinel import probe_l4_poincare_routing
        probe = probe_l4_poincare_routing()
        assert "4.4" in probe.theorem_ref


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 3: Cross-Engine & Pipeline (System integrity)
# ══════════════════════════════════════════════════════════════════════════════

class TestL5CrossEngine:
    """L5: Native=WASM=Python canonical formula consistency (§4.4)."""

    def test_probe_passes(self):
        from core.molecular_screening_sentinel import probe_l5_cross_engine
        probe = probe_l5_cross_engine()
        assert probe.passed is True

    def test_no_regime_mismatches(self):
        from core.molecular_screening_sentinel import probe_l5_cross_engine
        probe = probe_l5_cross_engine()
        assert "regime_mismatches=0" in probe.value

    def test_probe_id(self):
        from core.molecular_screening_sentinel import probe_l5_cross_engine
        probe = probe_l5_cross_engine()
        assert probe.probe_id == "L5_CROSS_ENGINE"
        assert probe.layer == 3

    def test_theorem_ref(self):
        from core.molecular_screening_sentinel import probe_l5_cross_engine
        probe = probe_l5_cross_engine()
        assert "4.4" in probe.theorem_ref


class TestL6PipelineIntegrity:
    """L6: Full pipeline — bridge→0, I⊆C, S₂≤S₁, O(1) (Theorems 4+5 §8.5)."""

    def test_probe_passes(self):
        from core.molecular_screening_sentinel import probe_l6_pipeline_integrity
        probe = probe_l6_pipeline_integrity()
        assert probe.passed is True

    def test_containment(self):
        """Ideals ⊆ Candidates."""
        from core.molecular_screening_sentinel import probe_l6_pipeline_integrity
        probe = probe_l6_pipeline_integrity()
        # Value contains ideals=N/candidates=M
        parts = probe.value.split(":")
        counts = parts[0].split("/")
        n_ideals = int(counts[0].split("=")[1])
        n_candidates = int(counts[1].split("=")[1])
        assert n_ideals <= n_candidates

    def test_probe_id(self):
        from core.molecular_screening_sentinel import probe_l6_pipeline_integrity
        probe = probe_l6_pipeline_integrity()
        assert probe.probe_id == "L6_PIPELINE_INTEGRITY"
        assert probe.layer == 3

    def test_theorem_ref(self):
        from core.molecular_screening_sentinel import probe_l6_pipeline_integrity
        probe = probe_l6_pipeline_integrity()
        assert "Theorem" in probe.theorem_ref


# ══════════════════════════════════════════════════════════════════════════════
# CASCADING FINGERPRINT
# ══════════════════════════════════════════════════════════════════════════════

class TestCascadingFingerprint:
    """Cascading SHA-256: FP₁ → FP₂ → FP₃."""

    def test_fingerprint_computed(self):
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert report.fingerprint is not None
        assert len(report.fingerprint) == 64  # SHA-256 hex

    def test_cascading_chain(self):
        """FP₃ == fingerprint (final layer)."""
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert report.fp_layer3 == report.fingerprint

    def test_layers_different(self):
        """Each layer produces different fingerprint."""
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert report.fp_layer1 != report.fp_layer2
        assert report.fp_layer2 != report.fp_layer3

    def test_deterministic(self):
        """Two runs produce identical fingerprint."""
        from core.molecular_screening_sentinel import compute_fingerprint
        r1 = compute_fingerprint()
        r2 = compute_fingerprint()
        assert r1.fingerprint == r2.fingerprint

    def test_all_passed(self):
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert report.all_passed is True


class TestRunSentinel:
    """Registry entry point."""

    def test_run_sentinel_returns_report(self):
        from core.molecular_screening_sentinel import run_sentinel
        report = run_sentinel()
        assert hasattr(report, "fingerprint")
        assert hasattr(report, "all_passed")

    def test_run_sentinel_all_passed(self):
        from core.molecular_screening_sentinel import run_sentinel
        report = run_sentinel()
        assert report.all_passed is True


class TestDeploymentGate:
    """Deployment gate: ALL 6 theorem-probes must pass."""

    def test_gate_passes(self):
        from core.molecular_screening_sentinel import deployment_gate
        assert deployment_gate() is True

    def test_gate_with_report(self):
        from core.molecular_screening_sentinel import deployment_gate, compute_fingerprint
        report = compute_fingerprint()
        assert deployment_gate(report) is True


class TestReportStructure:
    """Verify report contains all expected v2 fields."""

    def test_layer1_fields(self):
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert "passed" in report.l1_ranking_preservation
        assert "value" in report.l1_ranking_preservation
        assert "passed" in report.l2_mantissa_horizon

    def test_layer2_fields(self):
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert "passed" in report.l3_bridge_convergence
        assert "passed" in report.l4_poincare_routing

    def test_layer3_fields(self):
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert "passed" in report.l5_cross_engine
        assert "passed" in report.l6_pipeline_integrity

    def test_version(self):
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert report.version == "3.0.0"

    def test_elapsed_positive(self):
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        assert report.total_elapsed_us > 0

    def test_all_theorem_refs_present(self):
        """Each probe has a non-empty theorem reference."""
        from core.molecular_screening_sentinel import compute_fingerprint
        report = compute_fingerprint()
        for probe_data in [
            report.l1_ranking_preservation,
            report.l2_mantissa_horizon,
            report.l3_bridge_convergence,
            report.l4_poincare_routing,
            report.l5_cross_engine,
            report.l6_pipeline_integrity,
        ]:
            assert probe_data.get("theorem_ref", ""), "Theorem ref must be non-empty"
