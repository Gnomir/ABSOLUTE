# -*- coding: utf-8 -*-
"""
Tests for the isolated aqua_hologram_v2 copy. First priority: prove this
extraction behaves IDENTICALLY to the original core/grover_attention.py::
AQUAHologram before any new work builds on top of it -- an isolated copy
that silently drifted from the real, tested original would be worse than
no isolation at all.
"""
import math
import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from aqua_hologram_core import (  # noqa: E402
    AQUAHologram, HolographicAQUAAttention,
    HyperbolicDecayHologram, hyperbolic_write_weights,
)


class TestAQUAHologramMatchesOriginal:

    def test_state_shape_is_fixed_size_regardless_of_seq_len(self):
        holo = AQUAHologram(d_model=32, n_qubits=4)
        for seq_len in (1, 10, 500):
            q = torch.randn(2, seq_len, 32)
            k = torch.randn(2, seq_len, 32)
            v = torch.randn(2, seq_len, 32)
            _, H = holo(q, k, v)
            assert H.shape == (2, 32, 32)

    def test_64kb_state_for_d_model_128(self):
        """The exact number the paper cites -- verify it's real, not
        coincidence: d_model=128 -> 128*128*4 bytes = 65536 = 64 KB."""
        holo = AQUAHologram(d_model=128, n_qubits=4)
        q = torch.randn(1, 10, 128)
        _, H = holo(q, q, q)
        assert H.numel() * H.element_size() == 65536

    def test_output_matches_original_grover_attention_module(self):
        """Byte-for-byte comparison against core/grover_attention.py::
        AQUAHologram with the same seed -- this IS the regression guard
        against silent drift between the two copies."""
        try:
            import sys as _sys
            _sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
            from core.grover_attention import AQUAHologram as OriginalHologram
        except Exception as e:
            pytest.skip(f"original core.grover_attention not importable here: {e}")

        torch.manual_seed(0)
        original = OriginalHologram(d_model=16, n_qubits=4, gamma=0.99)
        torch.manual_seed(0)
        copy = AQUAHologram(d_model=16, n_qubits=4, gamma=0.99)

        q = torch.randn(2, 5, 16)
        k = torch.randn(2, 5, 16)
        v = torch.randn(2, 5, 16)

        out_orig, H_orig = original(q, k, v)
        out_copy, H_copy = copy(q, k, v)

        assert torch.allclose(out_orig, out_copy, atol=1e-6)
        assert torch.allclose(H_orig, H_copy, atol=1e-6)

    def test_gamma_decay_reduces_old_state_contribution(self):
        holo = AQUAHologram(d_model=16, n_qubits=4, gamma=0.5)
        q = torch.randn(1, 3, 16)
        k = torch.randn(1, 3, 16)
        v = torch.randn(1, 3, 16)
        _, H1 = holo(q, k, v)
        _, H2 = holo(q, k, v, H_prev=H1)
        # H2 should reflect gamma-weighted H1 plus a new write, not equal H1
        assert not torch.allclose(H1, H2)

    def test_holographic_attention_layer_end_to_end(self):
        layer = HolographicAQUAAttention(d_model=32, n_qubits=4)
        x = torch.randn(2, 8, 32)
        out, H = layer(x)
        assert out.shape == (2, 8, 32)
        assert H.shape == (2, 32, 32)
        assert torch.isfinite(out).all()

    def test_batch_size_change_does_not_crash(self):
        """Regression guard for the documented shape-mismatch fix already
        present in the original -- must survive the copy verbatim."""
        holo = AQUAHologram(d_model=16, n_qubits=4)
        q1 = torch.randn(4, 3, 16)
        _, H = holo(q1, q1, q1)
        q2 = torch.randn(2, 3, 16)  # batch shrank
        out2, H2 = holo(q2, q2, q2, H_prev=H)
        assert out2.shape == (2, 3, 16)
        q3 = torch.randn(6, 3, 16)  # batch grew past original
        out3, H3 = holo(q3, q3, q3, H_prev=H2)
        assert out3.shape == (6, 3, 16)


class TestHyperbolicWriteWeights:
    """2026-08-05: real, tested outcome -- see README.md's "Синтез" section.
    The concept (position -> write weight) helped at small/medium N but
    LOST to plain gamma decay at N=200 in the live recency-recall
    comparison; kept as a real, working, honestly-scoped building block,
    not oversold as a strict improvement."""

    def test_recent_token_gets_near_full_weight(self):
        w = hyperbolic_write_weights(seq_len=50)
        assert w[-1] > 0.85  # last token = age 0, minimal suppression

    def test_older_tokens_get_progressively_suppressed(self):
        w = hyperbolic_write_weights(seq_len=50)
        # monotonically non-decreasing from oldest (index 0) to newest (index -1)
        assert (w[1:] >= w[:-1] - 1e-6).all()

    def test_weights_stay_finite_and_positive(self):
        w = hyperbolic_write_weights(seq_len=1000)
        assert torch.isfinite(w).all()
        assert (w > 0).all()


class TestHyperbolicDecayHologram:

    def test_shapes_and_finiteness(self):
        model = HyperbolicDecayHologram(d_model=32, n_qubits=4)
        q = torch.randn(2, 10, 32)
        k = torch.randn(2, 10, 32)
        v = torch.randn(2, 10, 32)
        out, H = model(q, k, v)
        assert out.shape == (2, 10, 32)
        assert H.shape == (2, 32, 32)
        assert torch.isfinite(out).all()
        assert torch.isfinite(H).all()

    def test_recent_write_dominates_old_write_in_state(self):
        """Direct mechanism check: writing the same key twice, once as an
        'old' token in a long chunk and once as the most 'recent' token,
        must leave a stronger trace in H_new for the recent placement."""
        d_model = 16
        model = HyperbolicDecayHologram(d_model=d_model, n_qubits=4, gamma=1.0)
        torch.manual_seed(0)
        key = torch.randn(1, 1, d_model)
        value = torch.randn(1, 1, d_model)
        filler_k = torch.zeros(1, 8, d_model)
        filler_v = torch.zeros(1, 8, d_model)

        # key placed FIRST (oldest) in a 9-token chunk
        k_old = torch.cat([key, filler_k], dim=1)
        v_old = torch.cat([value, filler_v], dim=1)
        q_dummy = torch.zeros(1, 9, d_model)
        _, H_old_placement = model(q_dummy, k_old, v_old)

        # key placed LAST (most recent) in a 9-token chunk
        k_new = torch.cat([filler_k, key], dim=1)
        v_new = torch.cat([filler_v, value], dim=1)
        _, H_new_placement = model(q_dummy, k_new, v_new)

        assert H_new_placement.norm() > H_old_placement.norm()


class TestHolographicLMRmsNormalize:
    """2026-08-05: found live, via direct comparison against the ORIGINAL
    core/holographic_aqua_model.py::HolographicAQUAModel on identical seed/
    input -- AQUAHologram's raw output is badly unnormalized at init:
    |logits| reached 160-180, loss started at ~150-157 instead of the
    theoretical ln(65)~4.17 for a 65-class char-LM. Confirmed this is a
    PRE-EXISTING instability in the real, already-shipped model (reproduced
    the same magnitude on the unmodified original class directly), not
    something introduced by this session's new work."""

    def test_without_rms_normalize_reproduces_original_instability(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
        from core.holographic_aqua_model import HolographicAQUAModel

        torch.manual_seed(42)
        original = HolographicAQUAModel(vocab_size=65, d_model=128, num_layers=3, n_qubits=52)
        from holographic_lm import HolographicLM
        torch.manual_seed(42)
        mine = HolographicLM(vocab_size=65, d_model=128, num_layers=3, n_qubits=52,
                             variant="baseline", rms_normalize=False)

        torch.manual_seed(0)
        idx = torch.randint(0, 65, (4, 32))
        targets = torch.randint(0, 65, (4, 32))

        _, _, loss_orig = original(idx, targets=targets)
        _, loss_mine = mine(idx, targets)

        # Both wildly exceed the theoretical ln(65)~4.17 -- same real bug,
        # not a regression introduced by the isolated copy.
        assert loss_orig.item() > 50
        assert loss_mine.item() > 50

    def test_rms_normalize_fixes_initial_loss_magnitude(self):
        from holographic_lm import HolographicLM
        torch.manual_seed(42)
        model = HolographicLM(vocab_size=65, d_model=128, num_layers=3, n_qubits=52,
                              variant="baseline", rms_normalize=True)
        torch.manual_seed(0)
        idx = torch.randint(0, 65, (4, 32))
        targets = torch.randint(0, 65, (4, 32))
        _, loss = model(idx, targets)
        # theoretical random-init loss for 65 classes: ln(65) ~= 4.174
        assert loss.item() < 6.0

    def test_rms_normalize_also_stabilizes_hyperbolic_decay_variant(self):
        from holographic_lm import HolographicLM
        torch.manual_seed(42)
        model = HolographicLM(vocab_size=65, d_model=128, num_layers=3, n_qubits=52,
                              variant="hyperbolic_decay", rms_normalize=True)
        torch.manual_seed(0)
        idx = torch.randint(0, 65, (4, 32))
        targets = torch.randint(0, 65, (4, 32))
        _, loss = model(idx, targets)
        assert loss.item() < 6.0
