# -*- coding: utf-8 -*-
"""Tests for core/pharma_formula_invariant_sentinel.py.

2026-08-04: built after investigating whether the existing molecular
simulation/screening sentinels (Papers #21/#22) had a genuine invariant gap.
They verify the underlying Grover/amplitude engine, not the pharmacology-
specific QSAR formulas (Cheng-Prusoff IC50/pIC50, QED, potency
classification) layered on top -- a real, previously-unguarded gap this
module closes. These tests include a real regression-detection test
(test_sentinel_catches_a_desynced_rt_constant) to prove the sentinel's core
claim -- that editing the shared RT constant in one formula without the
other would be caught -- actually holds, not just that it passes today.
"""
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from core.pharma_formula_invariant_sentinel import (
    run_sentinel,
    deployment_gate,
    FormulaInvariantReport,
)


class TestRunSentinelHealthy:

    @pytest.fixture(scope="class")
    def report(self):
        return run_sentinel()

    def test_all_probes_pass_on_real_formulas(self, report):
        assert report.all_passed is True

    def test_p1_ic50_pic50_identity_holds(self, report):
        p1 = report.p1_ic50_pic50_identity
        assert p1["passed"] == p1["tested"]
        assert p1["max_error"] < 0.01
        assert p1["failures"] == []

    def test_p2_monotonicity_holds(self, report):
        p2 = report.p2_binding_potency_monotonicity
        assert p2["ic50_monotonicity_violations"] == 0
        assert p2["pic50_monotonicity_violations"] == 0

    def test_p3_qed_always_in_bounds(self, report):
        p3 = report.p3_qed_bounds
        assert p3["out_of_range_count"] == 0
        assert p3["tested"] > 1000  # real sweep, not a token check

    def test_p4_potency_boundaries_match_docstring(self, report):
        p4 = report.p4_potency_class_boundaries
        assert p4["passed"] == p4["tested"]
        assert p4["failures"] == []

    def test_p5_ic50_always_physically_sane(self, report):
        p5 = report.p5_ic50_physical_sanity
        assert p5["passed"] == p5["tested"]
        assert p5["failures"] == []

    def test_p6_candidate_score_always_in_bounds(self, report):
        p6 = report.p6_candidate_score_bounds
        assert p6["out_of_range_count"] == 0
        assert p6["tested"] > 1000  # real grid sweep, not a token check

    def test_p7_candidate_score_rises_with_efficacy(self, report):
        p7 = report.p7_candidate_score_efficacy_monotonicity
        assert p7["violations"] == 0
        assert p7["tested"] > 0

    def test_p8_candidate_score_rises_with_qed(self, report):
        p8 = report.p8_candidate_score_qed_monotonicity
        assert p8["violations"] == 0
        assert p8["tested"] > 0

    def test_p9_candidate_score_falls_with_toxicity(self, report):
        p9 = report.p9_candidate_score_toxicity_ordering
        assert p9["correctly_ordered"] is True
        assert p9["h_low"] > p9["h_medium"] > p9["h_high"]

    def test_p10_candidate_score_weights_match_documented_constants(self, report):
        p10 = report.p10_candidate_score_weight_invariant
        assert p10["positive_ok"] is True
        assert p10["toxicity_ok"] is True
        assert p10["positive_weight_sum"] == pytest.approx(0.75)
        assert p10["toxicity_weight"] == pytest.approx(0.25)

    def test_p11_entropy_penalty_monotonic_and_nonnegative(self, report):
        p11 = report.p11_entropy_penalty_monotonicity
        assert p11["violations"] == 0
        assert p11["negative_count"] == 0
        assert p11["tested"] > 0

    def test_p12_env_correction_bounded_and_zero_for_neutral(self, report):
        p12 = report.p12_env_correction_bounds
        assert p12["out_of_range_count"] == 0
        assert p12["tested"] > 1000
        assert p12["neutral_all_zero"] is True

    def test_p13_hamiltonian_coefficients_match_documented_constants(self, report):
        p13 = report.p13_hamiltonian_coefficient_invariant
        assert p13["entropy_ok"] is True
        assert p13["env_ok"] is True
        assert p13["entropy_coefficient"] == pytest.approx(0.7)
        assert p13["env_coefficient_saturated"] == pytest.approx(0.3, abs=0.01)

    def test_fingerprint_is_deterministic(self, report):
        report2 = run_sentinel()
        assert report.fingerprint == report2.fingerprint

    def test_deployment_gate_true_on_healthy_formulas(self):
        assert deployment_gate() is True


class TestSentinelCatchesRealBugs:

    def test_sentinel_catches_a_desynced_rt_constant(self):
        """
        The exact failure mode this sentinel exists to prevent: IC50 and
        pIC50 are computed from ΔG via two independent formulas sharing one
        constant (_RT_LN10 = _RT_KCAL * ln(10)). If a future edit changes
        _RT_LN10 without correspondingly updating _ic50_from_dg's use of
        _RT_KCAL (or vice versa), the two numbers silently stop agreeing.
        Simulated here by desyncing _RT_LN10 from its true value -- a plain
        module-level float, read via live lookup inside _pic50_from_dg's
        body, so the patch genuinely takes effect (unlike patching a
        FastAPI-decorated route handler directly, see test_pharma_endpoint_
        health_sentinel.py's docstring for why that doesn't work).
        """
        import api.routes.pharma as pharma_module

        with patch.object(pharma_module, "_RT_LN10", pharma_module._RT_LN10 * 1.5):
            report = run_sentinel()

        assert report.all_passed is False
        assert report.p1_ic50_pic50_identity["failures"] != []

    def test_sentinel_catches_a_broken_potency_boundary(self):
        """A different, real edit mistake: an off-by-one or wrong comparison
        operator in _drug_potency_class's threshold chain."""
        import api.routes.pharma as pharma_module

        def broken_potency_class(pic50):
            if pic50 >= 9.0:
                return "ULTRA_POTENT"
            if pic50 >= 8.0:
                return "VERY_POTENT"
            if pic50 >= 7.0:
                return "POTENT"
            if pic50 >= 6.0:
                return "MODERATE"
            # WEAK branch dropped -- everything below MODERATE falls straight
            # to INACTIVE, exactly the kind of silent threshold-chain bug
            # this probe exists to catch.
            return "INACTIVE"

        with patch.object(pharma_module, "_drug_potency_class", broken_potency_class):
            report = run_sentinel()

        assert report.all_passed is False
        assert report.p4_potency_class_boundaries["failures"] != []

    def test_deployment_gate_false_when_a_probe_fails(self):
        import api.routes.pharma as pharma_module

        with patch.object(pharma_module, "_RT_LN10", 0.001):
            assert deployment_gate() is False

    def test_sentinel_catches_a_drifted_candidate_score_weight(self):
        """The exact failure mode P10 exists to prevent: someone edits
        _CANDIDATE_SCORE_W_TOXICITY (e.g. "rounding it" to 0.2) without
        updating the others to match -- the positive weights would no longer
        sum to 1.0 - w_toxicity, silently shifting H_candidate's whole range
        and every ranking built on it, with no single bounds/monotonicity
        probe guaranteed to notice."""
        import api.routes.pharma as pharma_module

        with patch.object(pharma_module, "_CANDIDATE_SCORE_W_TOXICITY", 0.2):
            report = run_sentinel()

        assert report.all_passed is False
        assert report.p10_candidate_score_weight_invariant["toxicity_ok"] is False

    def test_sentinel_catches_an_inverted_toxicity_penalty(self):
        """A different real mistake: someone edits _CANDIDATE_SCORE_TOX_PENALTY
        and accidentally inverts the HIGH/LOW ordering (e.g. copy-paste swap)
        -- P9 must catch a more toxic compound scoring higher than a safer one."""
        import api.routes.pharma as pharma_module

        inverted = {"LOW": 1.0, "MEDIUM": 0.4, "HIGH": 0.0}
        with patch.object(pharma_module, "_CANDIDATE_SCORE_TOX_PENALTY", inverted):
            report = run_sentinel()

        assert report.all_passed is False
        assert report.p9_candidate_score_toxicity_ordering["correctly_ordered"] is False

    def test_sentinel_catches_a_drifted_entropy_coefficient(self):
        """The exact failure mode P13 exists to prevent: someone "rounds"
        the Andrews et al. 1984 entropy coefficient inside
        _entropy_penalty_kcal (e.g. 0.7 -> 0.5 kcal/mol/rotor) without
        realizing it's a cited literature value, not a free parameter --
        silently changing every hamiltonian_v1 binding-energy ranking."""
        import api.routes.pharma as pharma_module

        def drifted_entropy_penalty(rotatable_bonds):
            return round(0.5 * max(0, rotatable_bonds), 4)

        with patch.object(pharma_module, "_entropy_penalty_kcal", drifted_entropy_penalty):
            report = run_sentinel()

        assert report.all_passed is False
        assert report.p13_hamiltonian_coefficient_invariant["entropy_ok"] is False

    def test_sentinel_catches_a_neutral_compound_wrongly_flagged_ionizable(self):
        """A different real mistake: an edit to _pka_estimate's has_base/
        has_acid detection rules that starts flagging genuinely neutral
        compounds (hbd=0, hba=0) as ionizable -- P12's neutral_all_zero
        check exists specifically to catch H_env leaking a nonzero penalty
        onto compounds that have no ionizable group at all."""
        import api.routes.pharma as pharma_module

        def broken_pka_estimate(mw, logp, hbd, hba):
            # Always claims a basic group exists, even for hbd=0/hba=0 --
            # the real function's has_base rule requires (hba-hbd)>=3.
            return {"pka_acid": None, "pka_base": 9.0, "ionization_type": "BASE"}

        with patch.object(pharma_module, "_pka_estimate", broken_pka_estimate):
            report = run_sentinel()

        assert report.all_passed is False
        assert report.p12_env_correction_bounds["neutral_all_zero"] is False
