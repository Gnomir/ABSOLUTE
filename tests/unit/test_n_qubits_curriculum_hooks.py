# -*- coding: utf-8 -*-
"""
Tests for GroverProjectionLayer.set_n_qubits() and NanoAQUAModel.set_n_qubits()
(core/grover_attention.py, core/nano_aqua_model.py).

2026-08-04: added alongside the plateau-triggered N-Annealing curriculum
(core/plateau_n_annealing_curriculum.py) after finding that
AQUALongContextTrainer.N never reached the model's real attention
computation -- theta was fixed at GroverProjectionLayer construction time
and never revisited. These tests prove the fix actually changes the real
forward-pass computation, not just an internal attribute.
"""
import math

import pytest
import torch

from core.grover_attention import GroverProjectionLayer, _compute_theta
from core.nano_aqua_model import NanoAQUAModel


class TestGroverProjectionLayerSetNQubits:

    def test_theta_matches_fresh_construction(self):
        layer = GroverProjectionLayer(n_qubits=4)
        layer.set_n_qubits(32)
        fresh = GroverProjectionLayer(n_qubits=32)
        assert math.isclose(float(layer.theta), float(fresh.theta), rel_tol=1e-9)

    def test_n_qubits_attribute_updated(self):
        layer = GroverProjectionLayer(n_qubits=4)
        layer.set_n_qubits(16)
        assert layer.n_qubits == 16

    def test_theta_actually_changes_not_cached(self):
        layer = GroverProjectionLayer(n_qubits=4)
        theta_before = float(layer.theta)
        layer.set_n_qubits(64)
        theta_after = float(layer.theta)
        assert theta_before != theta_after
        assert math.isclose(theta_after, _compute_theta(64), rel_tol=1e-9)

    def test_negative_n_qubits_takes_magnitude(self):
        layer = GroverProjectionLayer(n_qubits=4)
        layer.set_n_qubits(-8)
        assert layer.n_qubits == 8

    def test_forward_output_changes_after_set_n_qubits(self):
        layer = GroverProjectionLayer(n_qubits=4)
        eps = torch.rand(2, 3, 5, 5) * 0.5
        out_before = layer(eps)
        layer.set_n_qubits(32)
        out_after = layer(eps)
        assert not torch.allclose(out_before, out_after)
        assert torch.isfinite(out_after).all()

    def test_raises_when_theta_is_learnable(self):
        layer = GroverProjectionLayer(n_qubits=4, learnable_theta=True)
        with pytest.raises(RuntimeError, match="learnable_theta"):
            layer.set_n_qubits(8)


class TestGroverProjectionLayerPullThetaToward:
    """
    2026-08-04: added after a real, measured CPU experiment (20 epochs,
    plateau-triggered curriculum vs fixed-N control) showed instant
    set_n_qubits() jumps cause a sharp, real one-epoch loss regression every
    time -- see docs/reports/AQUA_TRAINING_JOURNAL.md's "Plateau-Triggered
    N-Annealing Curriculum" section. pull_theta_toward() interpolates in
    log-theta space instead of jumping instantly.
    """

    def test_blend_zero_does_not_move_theta(self):
        layer = GroverProjectionLayer(n_qubits=1)
        before = float(layer.theta)
        layer.pull_theta_toward(5, blend=0.0)
        assert math.isclose(float(layer.theta), before, rel_tol=1e-12)

    def test_blend_one_matches_target_exactly(self):
        layer = GroverProjectionLayer(n_qubits=1)
        layer.pull_theta_toward(5, blend=1.0)
        assert math.isclose(float(layer.theta), _compute_theta(5), rel_tol=1e-9)
        assert layer.n_qubits == 5

    def test_intermediate_blend_is_strictly_between_in_log_space(self):
        layer = GroverProjectionLayer(n_qubits=1)
        old_theta = float(layer.theta)
        target_theta = _compute_theta(5)
        layer.pull_theta_toward(5, blend=0.5)
        mid_theta = float(layer.theta)
        expected = math.exp(0.5 * math.log(old_theta) + 0.5 * math.log(target_theta))
        assert math.isclose(mid_theta, expected, rel_tol=1e-9)
        assert min(old_theta, target_theta) < mid_theta < max(old_theta, target_theta)

    def test_n_qubits_attribute_unchanged_until_blend_complete(self):
        layer = GroverProjectionLayer(n_qubits=1)
        layer.pull_theta_toward(5, blend=0.5)
        assert layer.n_qubits == 1  # not yet arrived
        layer.pull_theta_toward(5, blend=1.0)
        assert layer.n_qubits == 5

    def test_raises_when_theta_is_learnable(self):
        layer = GroverProjectionLayer(n_qubits=4, learnable_theta=True)
        with pytest.raises(RuntimeError, match="learnable_theta"):
            layer.pull_theta_toward(8, blend=0.5)

    def test_gradual_pull_produces_smaller_forward_delta_than_instant_jump(self):
        """The actual point of this method: a partial pull must move the
        model's forward output LESS than an instant full jump would, for the
        same starting point -- otherwise it wouldn't be 'softer' at all."""
        torch.manual_seed(0)
        eps = torch.rand(1, 1, 4, 4) * 0.5

        layer_instant = GroverProjectionLayer(n_qubits=1)
        out_before = layer_instant(eps)
        layer_instant.set_n_qubits(8)
        out_instant = layer_instant(eps)
        instant_delta = (out_instant - out_before).abs().max().item()

        layer_pulled = GroverProjectionLayer(n_qubits=1)
        assert torch.allclose(layer_pulled(eps), out_before)
        layer_pulled.pull_theta_toward(8, blend=0.3)
        out_pulled = layer_pulled(eps)
        pulled_delta = (out_pulled - out_before).abs().max().item()

        assert pulled_delta < instant_delta


class TestNanoAQUAModelSetNQubits:
    """
    2026-08-04: n_qubits values used here are deliberately small (1-10), not
    guessed. compute_grover_theta(n) decays like 2^(-n/2) (NOT pi/(4*sqrt(n))
    -- a real, empirically-confirmed distinction, see NanoAQUAModel's
    n_qubits docstring), so by n_qubits~15-20 cos^2(2*eps*theta) is already
    >0.9999 for every realistic epsilon and further growth is numerically
    decorative. An earlier draft of this test used 12->48 and 20, both
    already in the degenerate regime, and would have silently passed while
    testing nothing real about the model's actual output.
    """

    def _make_model(self, n_qubits=4):
        return NanoAQUAModel(vocab_size=32, d_model=16, num_layers=2,
                              num_heads=4, n_qubits=n_qubits)

    def test_constructor_n_qubits_reaches_every_layer(self):
        model = self._make_model(n_qubits=3)
        for layer in model.layers:
            assert layer["attn"].aqua.n_qubits == 3

    def test_propagates_to_every_layer(self):
        model = self._make_model(n_qubits=1)
        model.set_n_qubits(6)
        for layer in model.layers:
            assert layer["attn"].aqua.n_qubits == 6

    def test_forward_output_changes_and_stays_finite(self):
        model = self._make_model(n_qubits=1)
        idx = torch.randint(0, 32, (2, 8))
        logits_before, _ = model(idx)
        model.set_n_qubits(4)
        logits_after, _ = model(idx)
        assert not torch.allclose(logits_before, logits_after)
        assert torch.isfinite(logits_after).all()

    def test_each_incremental_step_changes_output_within_grounded_range(self):
        """The real property the curriculum depends on: every single +1 step
        in n_qubits (not just a big jump) must produce a measurable change,
        across the whole range this experiment will actually traverse."""
        model = self._make_model(n_qubits=1)
        idx = torch.randint(0, 32, (2, 8))
        prev_logits, _ = model(idx)
        for n in range(2, 11):
            model.set_n_qubits(n)
            logits, _ = model(idx)
            assert not torch.allclose(logits, prev_logits), (
                f"n_qubits={n}: no measurable change from n_qubits={n-1} -- "
                f"outside the empirically-grounded discriminating range"
            )
            assert torch.isfinite(logits).all()
            prev_logits = logits

    def test_loss_still_computable_after_expansion(self):
        model = self._make_model(n_qubits=1)
        idx = torch.randint(0, 32, (2, 8))
        targets = torch.randint(0, 32, (2, 8))
        model.set_n_qubits(5)
        logits, loss = model(idx, targets)
        assert loss is not None
        assert torch.isfinite(loss)

    def test_pull_n_qubits_toward_propagates_and_stays_finite(self):
        model = self._make_model(n_qubits=1)
        idx = torch.randint(0, 32, (2, 8))
        model.pull_n_qubits_toward(6, blend=0.5)
        for layer in model.layers:
            assert layer["attn"].aqua.n_qubits == 1  # not yet arrived
        logits, _ = model(idx)
        assert torch.isfinite(logits).all()
        model.pull_n_qubits_toward(6, blend=1.0)
        for layer in model.layers:
            assert layer["attn"].aqua.n_qubits == 6
