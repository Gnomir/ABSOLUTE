# -*- coding: utf-8 -*-
"""
Tests for TrainingHealthSentinel and BlendedAQUAPhaseKeyRWKV (2026-08-05).

Context: two fixed AQUA/RWKV hybrids (AQUAGatedRWKV, AQUAPhaseKeyRWKV) both
underperformed plain RWKV this session -- see rwkv_baseline/README.md.
Partner asked for an autonomous, in-process sentinel that corrects the
blend of "how much AQUA modification to trust" based on the training run's
OWN val_loss trend, not a fixed hand-picked setting. These tests verify (a)
the sentinel's trend logic in isolation on synthetic val_loss sequences,
and (b) that the blended model's two endpoints (alpha=0.0, alpha=1.0)
reproduce the ALREADY-VERIFIED plain RWKV and AQUAPhaseKeyRWKV exactly --
the sentinel is worthless if it doesn't actually control the range it
claims to.
"""
import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modeling_rwkv import RWKV, RWKVConfig  # noqa: E402
from modeling_rwkv_aqua_phasekey import AQUAPhaseKeyRWKV  # noqa: E402
from modeling_rwkv_aqua_sentinel import BlendedAQUAPhaseKeyRWKV  # noqa: E402
from training_sentinel import TrainingHealthSentinel  # noqa: E402


def _make_config():
    return RWKVConfig(block_size=16, vocab_size=32, n_layer=2, n_embd=16,
                      bias=True, use_customized_cuda_kernel=False, dtype="float32")


class TestBlendedModelEndpoints:
    """The sentinel is only meaningful if alpha=0/alpha=1 truly reproduce
    the two already-measured reference models -- not approximately."""

    def test_alpha_zero_matches_plain_rwkv_exactly(self):
        config = _make_config()
        idx = torch.randint(0, 32, (2, 16))
        targets = torch.randint(0, 32, (2, 16))

        torch.manual_seed(42)
        plain = RWKV(config)
        torch.manual_seed(42)
        blended = BlendedAQUAPhaseKeyRWKV(config, initial_blend_alpha=0.0)

        logits_plain, loss_plain = plain(idx, targets)
        logits_blended, loss_blended = blended(idx, targets)
        assert torch.allclose(loss_plain, loss_blended, atol=1e-7)
        assert torch.allclose(logits_plain, logits_blended, atol=1e-6)

    def test_alpha_one_matches_aqua_phasekey_exactly(self):
        config = _make_config()
        idx = torch.randint(0, 32, (2, 16))
        targets = torch.randint(0, 32, (2, 16))

        torch.manual_seed(42)
        phasekey = AQUAPhaseKeyRWKV(config)
        torch.manual_seed(42)
        blended = BlendedAQUAPhaseKeyRWKV(config, initial_blend_alpha=1.0)

        logits_pk, loss_pk = phasekey(idx, targets)
        logits_blended, loss_blended = blended(idx, targets)
        assert torch.allclose(loss_pk, loss_blended, atol=1e-6)
        assert torch.allclose(logits_pk, logits_blended, atol=1e-6)

    def test_intermediate_alpha_differs_from_both_endpoints(self):
        config = _make_config()
        idx = torch.randint(0, 32, (2, 16))
        targets = torch.randint(0, 32, (2, 16))

        # RWKV zero-initializes key_proj/receptance_proj/output_proj (standard
        # residual zero-init trick) -- at t=0 (no gradient steps yet),
        # output_proj(anything)=0 exactly, so TimeMixing's contribution is
        # architecturally zero REGARDLESS of alpha. Comparing raw
        # freshly-constructed models at init would show identical loss for
        # every alpha -- not a bug in the blend, an artifact of testing
        # before output_proj has moved away from zero. Train a few real
        # steps first (on ONE model, alpha=1.0) so weights are non-trivial,
        # then swap alpha on that SAME trained model to isolate it properly.
        torch.manual_seed(42)
        model = BlendedAQUAPhaseKeyRWKV(config, initial_blend_alpha=1.0)
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
        for _ in range(10):
            _, loss = model(idx, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

        model.set_blend_alpha(0.0)
        _, loss0 = model(idx, targets)
        model.set_blend_alpha(0.5)
        _, loss_mid = model(idx, targets)
        model.set_blend_alpha(1.0)
        _, loss1 = model(idx, targets)

        assert torch.isfinite(loss_mid)
        assert not torch.allclose(loss_mid, loss0)
        assert not torch.allclose(loss_mid, loss1)

    def test_set_blend_alpha_updates_all_layers(self):
        config = _make_config()
        model = BlendedAQUAPhaseKeyRWKV(config, initial_blend_alpha=1.0)
        model.set_blend_alpha(0.3)
        for block in model.rwkv.h:
            assert block.attn.blend_alpha == pytest.approx(0.3)
        assert model.get_blend_alpha() == pytest.approx(0.3)

    def test_set_blend_alpha_clamps_out_of_range(self):
        config = _make_config()
        model = BlendedAQUAPhaseKeyRWKV(config)
        model.set_blend_alpha(1.5)
        assert model.get_blend_alpha() == pytest.approx(1.0)
        model.set_blend_alpha(-0.5)
        assert model.get_blend_alpha() == pytest.approx(0.0)

    def test_gradients_flow_at_intermediate_alpha(self):
        torch.manual_seed(0)
        config = _make_config()
        model = BlendedAQUAPhaseKeyRWKV(config, initial_blend_alpha=0.5)
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
        idx = torch.randint(0, 32, (4, 16))
        targets = torch.randint(0, 32, (4, 16))

        losses = []
        for _ in range(20):
            _, loss = model(idx, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(loss.item())

        assert losses[-1] < losses[0]


class TestTrainingHealthSentinel:
    """Synthetic val_loss sequences with a KNOWN shape, so the expected
    alpha direction is unambiguous -- not just "did it run"."""

    def test_holds_during_warmup_before_enough_history(self):
        sentinel = TrainingHealthSentinel(initial_alpha=0.7, window=3)
        alphas = [sentinel.observe(v) for v in [2.0, 1.8, 1.6, 1.5]]
        # fewer than window+2=5 observations -- must not have moved yet
        assert all(a == pytest.approx(0.7) for a in alphas)

    def test_stable_improvement_does_not_decrease_alpha(self):
        sentinel = TrainingHealthSentinel(initial_alpha=0.5, window=3, margin=0.02)
        # constant ~5% relative improvement every epoch
        losses = [2.0]
        for _ in range(10):
            losses.append(losses[-1] * 0.95)
        alphas = [sentinel.observe(v) for v in losses]
        assert alphas[-1] >= 0.5 - 1e-9

    def test_sustained_degradation_decreases_alpha_toward_floor(self):
        sentinel = TrainingHealthSentinel(initial_alpha=1.0, window=3, margin=0.02, step=0.15)
        # improves normally, then flatlines/worsens for many epochs
        losses = [2.0, 1.9, 1.8, 1.7, 1.6, 1.6, 1.61, 1.62, 1.63, 1.64, 1.65]
        alphas = [sentinel.observe(v) for v in losses]
        assert alphas[-1] < 1.0
        assert alphas[-1] == pytest.approx(sentinel.min_alpha, abs=0.16) or alphas[-1] < 0.7

    def test_accelerating_improvement_increases_alpha_toward_ceiling(self):
        sentinel = TrainingHealthSentinel(initial_alpha=0.3, window=3, margin=0.01, step=0.15)
        # improvement rate itself grows each epoch (accelerating)
        losses = [10.0]
        rate = 0.02
        for _ in range(12):
            rate += 0.03
            losses.append(losses[-1] * (1 - rate))
        alphas = [sentinel.observe(v) for v in losses]
        assert alphas[-1] > 0.3

    def test_alpha_never_leaves_bounds(self):
        sentinel = TrainingHealthSentinel(initial_alpha=0.5, window=2, step=0.5,
                                          min_alpha=0.0, max_alpha=1.0)
        # wildly oscillating losses to stress-test bound clamping
        import random
        random.seed(0)
        val = 2.0
        for _ in range(30):
            val = max(0.1, val + random.uniform(-1.0, 1.0))
            alpha = sentinel.observe(val)
            assert 0.0 <= alpha <= 1.0

    def test_state_report_reflects_history(self):
        sentinel = TrainingHealthSentinel(initial_alpha=0.5, window=3)
        for v in [2.0, 1.8, 1.6, 1.5, 1.4, 1.3]:
            sentinel.observe(v)
        report = sentinel.state_report()
        assert report["epochs_observed"] == 6
        assert len(report["alpha_history"]) == 6
        assert len(report["action_history"]) == 6
