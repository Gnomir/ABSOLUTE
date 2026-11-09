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
