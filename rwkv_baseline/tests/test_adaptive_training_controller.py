# -*- coding: utf-8 -*-
"""
Tests for Phase 1 of ADAPTIVE_TRAINING_CONTROLLER_TZ.md: HealthScoreCalculator,
AdaptiveTrainingController, ScientificObserver.
"""
import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from health_score import HealthScoreCalculator  # noqa: E402
from adaptive_training_controller import AdaptiveTrainingController  # noqa: E402
from scientific_observer import ScientificObserver  # noqa: E402
from modeling_rwkv_aqua_sentinel import BlendedAQUAPhaseKeyRWKV  # noqa: E402
from modeling_rwkv import RWKVConfig  # noqa: E402


class TestHealthScoreCalculator:

    def test_insufficient_history_gives_zero_penalties(self):
        calc = HealthScoreCalculator(window=3)
        signals = calc.observe(val_loss=2.0, train_loss=1.9)
        assert signals.val_loss_trend_penalty == 0.0
        assert signals.health == 1.0
        assert signals.is_warmup is True

    def test_is_warmup_clears_once_trend_signal_is_computable(self):
        # Fixed 2026-08-05 (TZ §8, defect #1): is_warmup must be True for
        # every epoch where the val_loss-trend penalty has no real signal
        # (len < window+2), and False once it does -- this is exactly the
        # boundary AdaptiveTrainingController relies on to avoid a spurious
        # "increase" on health=1.0-by-default early epochs.
        calc = HealthScoreCalculator(window=3)
        losses = [2.0, 1.9, 1.8, 1.7, 1.6]  # window+2 = 5 observations
        warmup_flags = [calc.observe(val_loss=v, train_loss=v * 0.95).is_warmup for v in losses]
        assert warmup_flags == [True, True, True, True, False]

    def test_overfitting_penalty_suppressed_during_its_own_warmup(self):
        # Fixed 2026-08-05 (TZ §8, defect #2): a growing val/train gap in
        # the first overfitting_warmup_epochs epochs is normal early-LM
        # divergence, not a real overfitting signal -- must not penalize.
        calc = HealthScoreCalculator(window=3, gap_margin=0.05, overfitting_warmup_epochs=5)
        val_losses = [2.0, 1.9, 1.8, 1.7]
        train_losses = [1.9, 1.6, 1.2, 0.7]  # gap widens fast, same shape as the old test
        signals = None
        for v, t in zip(val_losses, train_losses):
            signals = calc.observe(val_loss=v, train_loss=t)
        assert signals.overfitting_penalty == 0.0

    def test_overfitting_penalty_resumes_after_its_warmup(self):
        calc = HealthScoreCalculator(window=3, gap_margin=0.05, overfitting_warmup_epochs=5)
        val_losses = [2.0, 1.9, 1.8, 1.7, 1.6]
        train_losses = [1.9, 1.6, 1.2, 0.7, 0.2]  # gap keeps widening past warmup
        signals = None
        for v, t in zip(val_losses, train_losses):
            signals = calc.observe(val_loss=v, train_loss=t)
        assert signals.overfitting_penalty > 0.0

    def test_stable_improvement_keeps_health_high(self):
        calc = HealthScoreCalculator(window=3)
        val = 2.0
        train = 1.9
        signals = None
        for _ in range(10):
            val *= 0.95
            train *= 0.95
            signals = calc.observe(val_loss=val, train_loss=train)
        assert signals.health > 0.8

    def test_val_loss_stall_raises_penalty(self):
        calc = HealthScoreCalculator(window=3, val_loss_margin=0.02)
        losses = [2.0, 1.9, 1.8, 1.7, 1.6]  # steady ~5-6% improvement
        for v in losses:
            calc.observe(val_loss=v, train_loss=v * 0.95)
        # now stall completely
        signals = calc.observe(val_loss=1.6, train_loss=1.6 * 0.95)
        assert signals.val_loss_trend_penalty > 0.5

    def test_growing_overfitting_gap_raises_penalty(self):
        # overfitting_warmup_epochs=2 (the mechanical minimum to compute a
        # gap delta) isolates the raw penalty formula from the (separately
        # tested) longer warmup suppression added 2026-08-05.
        calc = HealthScoreCalculator(window=3, gap_margin=0.05, overfitting_warmup_epochs=2)
        # val and train both decrease, but gap between them widens each epoch
        val_losses = [2.0, 1.9, 1.8, 1.7]
        train_losses = [1.9, 1.6, 1.2, 0.7]  # train drops much faster -> growing gap
        signals = None
        for v, t in zip(val_losses, train_losses):
            signals = calc.observe(val_loss=v, train_loss=t)
        assert signals.overfitting_penalty > 0.0

    def test_grad_norm_explosion_flagged(self):
        calc = HealthScoreCalculator(window=3, grad_explosion_multiple=3.0)
        signals = None
        for gn in [1.0, 1.1, 0.9, 1.0]:
            signals = calc.observe(val_loss=1.0, train_loss=0.9, grad_norm=gn)
        # sudden spike far above recent mean
        signals = calc.observe(val_loss=1.0, train_loss=0.9, grad_norm=50.0)
        assert signals.grad_instability_penalty == 1.0

    def test_stable_grad_norm_no_penalty(self):
        calc = HealthScoreCalculator(window=3)
        signals = None
        for gn in [1.0, 1.02, 0.98, 1.01, 0.99, 1.0]:
            signals = calc.observe(val_loss=1.0, train_loss=0.9, grad_norm=gn)
        assert signals.grad_instability_penalty < 0.3

    def test_entropy_anomaly_detected(self):
        calc = HealthScoreCalculator(window=3, entropy_anomaly_norm=1.0)
        signals = None
        # gradual, steady entropy decline (normal LM convergence)
        for e in [3.0, 2.9, 2.8, 2.7, 2.6]:
            signals = calc.observe(val_loss=1.0, train_loss=0.9, entropy=e)
        # sudden collapse far beyond the established trend
        signals = calc.observe(val_loss=1.0, train_loss=0.9, entropy=0.1)
        assert signals.entropy_anomaly_penalty > 0.0

    def test_normal_gradual_entropy_decline_not_penalized(self):
        calc = HealthScoreCalculator(window=3)
        signals = None
        for e in [3.0, 2.9, 2.8, 2.7, 2.6, 2.5]:
            signals = calc.observe(val_loss=1.0, train_loss=0.9, entropy=e)
        assert signals.entropy_anomaly_penalty < 0.3

    def test_dominant_cause_identifies_worst_signal(self):
        calc = HealthScoreCalculator(window=3, grad_explosion_multiple=3.0)
        for gn in [1.0, 1.0, 1.0, 1.0]:
            calc.observe(val_loss=1.0 - 0.01 * len(calc.val_losses), train_loss=0.9, grad_norm=gn)
        signals = calc.observe(val_loss=0.9, train_loss=0.9, grad_norm=100.0)
        assert signals.dominant_cause == "grad_instability"


class TestAdaptiveTrainingController:

    def test_decreases_alpha_on_low_health(self):
        controller = AdaptiveTrainingController(initial_alpha=1.0, health_low=0.6, step=0.15)
        # feed a val_loss stall to force low health after warmup
        for v in [2.0, 1.9, 1.8, 1.7, 1.6]:
            controller.observe(val_loss=v, train_loss=v * 0.95)
        alpha_before = controller.alpha
        controller.observe(val_loss=1.6, train_loss=1.52)  # stall
        assert controller.alpha <= alpha_before

    def test_warmup_holds_alpha_despite_health_1_0(self):
        # Fixed 2026-08-05 (TZ §8, defect #1, live-verified against the
        # real journal from the first 15-epoch run): epoch 1 has no real
        # signal yet, so every penalty is 0 and health=1.0 by construction.
        # Before this fix that fell into the "increase" branch on epoch 1.
        controller = AdaptiveTrainingController(initial_alpha=1.0, health_high=0.9)
        new_alpha = controller.observe(val_loss=2.0, train_loss=1.9)
        assert new_alpha == pytest.approx(1.0)  # unchanged -- already at max, but action must be "hold"

        controller2 = AdaptiveTrainingController(initial_alpha=0.5, health_high=0.9)
        new_alpha2 = controller2.observe(val_loss=2.0, train_loss=1.9)
        assert new_alpha2 == pytest.approx(0.5)  # would have increased to 0.65 without the fix

    def test_alpha_stays_in_bounds(self):
        controller = AdaptiveTrainingController(initial_alpha=0.5, step=0.5)
        import random
        random.seed(0)
        val = 2.0
        for _ in range(30):
            val = max(0.1, val + random.uniform(-1.0, 1.0))
            controller.observe(val_loss=val, train_loss=val * 0.9)
            assert 0.0 <= controller.alpha <= 1.0

    def test_observer_records_every_epoch(self):
        observer = ScientificObserver()
        controller = AdaptiveTrainingController(observer=observer)
        for v in [2.0, 1.9, 1.8, 1.7, 1.6, 1.5]:
            controller.observe(val_loss=v, train_loss=v * 0.95)
        assert len(observer.records) == 6

    def test_observer_explain_gives_readable_reason(self):
        observer = ScientificObserver()
        controller = AdaptiveTrainingController(observer=observer)
        for v in [2.0, 1.9, 1.8, 1.7, 1.6, 1.6]:
            controller.observe(val_loss=v, train_loss=v * 0.95)
        explanation = observer.explain(epoch=6)
        assert explanation is not None
        assert "epoch 6" in explanation

    def test_observer_does_not_affect_training_dynamics(self):
        """H4: the observer is purely passive -- attaching it must not
        change the controller's alpha trajectory at all."""
        losses = [2.0, 1.9, 1.8, 1.7, 1.6, 1.6, 1.61, 1.55]

        controller_no_observer = AdaptiveTrainingController(initial_alpha=1.0)
        alphas_no_observer = [controller_no_observer.observe(v, v * 0.95) for v in losses]

        observer = ScientificObserver()
        controller_with_observer = AdaptiveTrainingController(initial_alpha=1.0, observer=observer)
        alphas_with_observer = [controller_with_observer.observe(v, v * 0.95) for v in losses]

        assert alphas_no_observer == alphas_with_observer


class TestControllerDrivesBlendedModel:
    """Integration check: the controller's alpha output actually plugs into
    BlendedAQUAPhaseKeyRWKV.set_blend_alpha() and produces a valid model."""

    def test_end_to_end_alpha_flow(self):
        config = RWKVConfig(block_size=16, vocab_size=32, n_layer=2, n_embd=16,
                            bias=True, use_customized_cuda_kernel=False, dtype="float32")
        model = BlendedAQUAPhaseKeyRWKV(config, initial_blend_alpha=1.0)
        controller = AdaptiveTrainingController(initial_alpha=1.0)

        idx = torch.randint(0, 32, (2, 16))
        targets = torch.randint(0, 32, (2, 16))

        for v in [2.0, 1.9, 1.8, 1.7, 1.6, 1.6, 1.61]:
            new_alpha = controller.observe(val_loss=v, train_loss=v * 0.95)
            model.set_blend_alpha(new_alpha)
            assert model.get_blend_alpha() == pytest.approx(new_alpha)
            logits, loss = model(idx, targets)
            assert torch.isfinite(loss)
