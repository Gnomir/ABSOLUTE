# -*- coding: utf-8 -*-
"""
Correctness tests for core/entropic_tensor_prefilter.py (K-249/K-250/K-251
follow-up, 11.09.2026, audit/findings/K.md) -- the real Analytical 3D
Entropic Tensor pre-filter stage, before any throughput claim is trusted.

Expected values hand-verified against the prototype's own formulas
(rotameric_entropy_loss = gamma_rot * N_rot * ln(3), etc.), not against
the prototype's claimed benchmark numbers -- the math is independently
checkable regardless of whether the prototype's throughput claims held up.
"""
import math

import numpy as np
import pytest

from core.entropic_tensor_prefilter import (
    GAMMA_ROT,
    RT_KCAL,
    calculate_3d_score,
    delta_g_kcal_mol,
    net_3d_entropy_penalty,
    rigidity_factor,
    rotameric_entropy_loss,
    steric_clash_penalty,
)


class TestRotamericEntropyLoss:
    def test_zero_rotatable_bonds_is_zero(self):
        assert rotameric_entropy_loss(0) == 0.0

    def test_matches_hand_computed_formula(self):
        # gamma_rot * N_rot * ln(3), N_rot=5
        expected = GAMMA_ROT * 5 * math.log(3.0)
        assert float(rotameric_entropy_loss(5)) == pytest.approx(expected)

    def test_vectorized_over_array(self):
        result = rotameric_entropy_loss(np.array([0, 1, 2, 10]))
        expected = GAMMA_ROT * np.array([0, 1, 2, 10]) * math.log(3.0)
        np.testing.assert_allclose(result, expected)


class TestRigidityFactor:
    def test_zero_total_heavy_atoms_is_zero_not_nan(self):
        """Matches the Rust reference's explicit zero-guard -- no
        division-by-zero NaN."""
        result = rigidity_factor(ring_heavy_atoms=0, total_heavy_atoms=0)
        assert float(result) == 0.0

    def test_all_ring_atoms_gives_rigidity_one(self):
        assert float(rigidity_factor(10, 10)) == 1.0

    def test_half_ring_atoms_gives_half_rigidity(self):
        assert float(rigidity_factor(5, 10)) == pytest.approx(0.5)

    def test_clamped_to_one_even_if_ring_exceeds_total(self):
        """Shouldn't happen with real descriptors, but the formula must
        not produce >1.0 if it does."""
        assert float(rigidity_factor(15, 10)) == 1.0


class TestStericClashPenalty:
    def test_molecule_fits_pocket_no_penalty(self):
        assert float(steric_clash_penalty(molecular_volume_angstrom3=200.0,
                                          target_pocket_volume_angstrom3=250.0)) == 0.0

    def test_exact_fit_no_penalty(self):
        assert float(steric_clash_penalty(250.0, 250.0)) == 0.0

    def test_excess_volume_quadratic_penalty(self):
        # excess=50 -> 0.005 * (50/10)^2 = 0.005 * 25 = 0.125
        result = steric_clash_penalty(molecular_volume_angstrom3=300.0,
                                       target_pocket_volume_angstrom3=250.0)
        assert float(result) == pytest.approx(0.125)


class TestNet3dEntropyPenalty:
    def test_fully_rigid_zero_rotatable_bonds_gives_only_steric(self):
        penalty = net_3d_entropy_penalty(
            rotatable_bonds=0, ring_heavy_atoms=10, total_heavy_atoms=10,
            molecular_volume_angstrom3=300.0, target_pocket_volume_angstrom3=250.0,
        )
        assert float(penalty) == pytest.approx(0.125)  # only the steric term

    def test_clamped_to_one(self):
        penalty = net_3d_entropy_penalty(
            rotatable_bonds=1000, ring_heavy_atoms=0, total_heavy_atoms=10,
            molecular_volume_angstrom3=10000.0, target_pocket_volume_angstrom3=1.0,
        )
        assert float(penalty) == 1.0


class TestCalculate3dScore:
    def test_perfect_fit_no_penalty_returns_base_p(self):
        score = calculate_3d_score(
            base_p=0.9, rotatable_bonds=0, ring_heavy_atoms=10, total_heavy_atoms=10,
            molecular_volume_angstrom3=100.0, target_pocket_volume_angstrom3=250.0,
        )
        assert float(score) == pytest.approx(0.9)

    def test_penalty_reduces_score_never_below_zero(self):
        score = calculate_3d_score(
            base_p=0.1, rotatable_bonds=1000, ring_heavy_atoms=0, total_heavy_atoms=10,
            molecular_volume_angstrom3=10000.0, target_pocket_volume_angstrom3=1.0,
        )
        assert float(score) == 0.0

    def test_vectorized_batch(self):
        n = 5
        scores = calculate_3d_score(
            base_p=1.0,
            rotatable_bonds=np.array([0, 1, 2, 3, 4]),
            ring_heavy_atoms=np.full(n, 5),
            total_heavy_atoms=np.full(n, 10),
            molecular_volume_angstrom3=np.full(n, 200.0),
            target_pocket_volume_angstrom3=np.full(n, 250.0),
        )
        assert len(scores) == n
        assert np.all(scores >= 0.0) and np.all(scores <= 1.0)
        # more rotatable bonds -> more entropy penalty -> lower score
        assert np.all(np.diff(scores) <= 1e-12)


class TestDeltaGKcalMol:
    def test_matches_established_pharma_rt_constant(self):
        assert RT_KCAL == pytest.approx(0.001987 * 310.15)

    def test_p_one_gives_zero_delta_g(self):
        assert float(delta_g_kcal_mol(1.0)) == pytest.approx(0.0, abs=1e-9)

    def test_lower_p_gives_more_positive_delta_g(self):
        dg_high = float(delta_g_kcal_mol(0.9))
        dg_low = float(delta_g_kcal_mol(0.1))
        assert dg_low > dg_high  # weaker predicted binding = less favorable (higher) dG

    def test_zero_p_does_not_raise_or_return_inf(self):
        result = delta_g_kcal_mol(0.0)
        assert np.isfinite(result)
