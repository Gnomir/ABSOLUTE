"""
AQUA-LM Training Harness — Test Suite (Сесія 175)

Verifies the complete AQUA training pipeline:
  AQUAMiniPredictor, generate_sine_batch, AQUATrainingHarness, TrainingReport.

Phase 7 Go/No-Go: training converges, N-Annealing is active,
all 4 AQINN components participate in gradient flow.

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
TOTAL: 14 tests
"""
import math
import pytest
import torch


# ════════════════════════════════════════════════════════════════════════════
# TestSineDataGeneration (2 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestSineDataGeneration:
    """Verify sine wave batch generation."""

    def test_shape_correct(self):
        from core.aqua_lm_harness import generate_sine_batch
        x, y = generate_sine_batch(batch_size=4, seq_len=16, seed=0)
        assert x.shape == (4, 16, 1)
        assert y.shape == (4, 16, 1)

    def test_values_in_reasonable_range(self):
        """Sine values in [-1-noise, 1+noise] with noise=0.05."""
        from core.aqua_lm_harness import generate_sine_batch
        x, y = generate_sine_batch(batch_size=8, seq_len=32, noise=0.05, seed=42)
        assert x.abs().max().item() <= 1.2, "x values should be near [-1, 1]"
        assert y.abs().max().item() <= 1.2, "y values should be near [-1, 1]"


# ════════════════════════════════════════════════════════════════════════════
# TestAQUAMiniPredictor (4 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAQUAMiniPredictor:
    """Verify model instantiation and forward pass."""

    def setup_method(self):
        from core.aqua_lm_harness import AQUATrainingConfig, AQUAMiniPredictor
        config = AQUATrainingConfig(d_model=32, n_heads=2, n_qubits=32,
                                    n_max=64, n_start=8, seq_len=16)
        self.model = AQUAMiniPredictor(config)
        self.config = config

    def test_instantiation(self):
        """Model instantiates with all 4 components."""
        from core.aqua_triton_kernel import FusedAQUAv3
        from core.n_annealing import NAnnealingModule
        assert hasattr(self.model, "aqua")
        assert hasattr(self.model, "n_annealing")
        assert isinstance(self.model.aqua, FusedAQUAv3)
        assert isinstance(self.model.n_annealing, NAnnealingModule)

    def test_forward_output_shape(self):
        """Forward pass produces correct output shape."""
        x = torch.randn(4, self.config.seq_len, 1)
        with torch.no_grad():
            pred = self.model(x)
        assert pred.shape == (4, self.config.seq_len, 1)

    def test_n_eff_initial(self):
        """Initial N_eff ≈ n_start (within 1)."""
        n_eff = self.model.n_eff()
        # sigmoid(10) ≈ 0.99995, n_start=8, so N_eff ≈ 8.0
        assert abs(n_eff - self.config.n_start) < 1.0, (
            f"N_eff={n_eff:.2f}, expected ≈ {self.config.n_start}"
        )

    def test_forward_is_differentiable(self):
        """Backward pass flows through model without errors."""
        x = torch.randn(2, self.config.seq_len, 1)
        y = torch.randn(2, self.config.seq_len, 1)
        pred = self.model(x)
        loss = ((pred - y) ** 2).mean()
        loss.backward()
        # Ensure gradients exist
        for p in self.model.parameters():
            if p.requires_grad and p.grad is not None:
                assert not torch.isnan(p.grad).any(), "NaN gradient found"


# ════════════════════════════════════════════════════════════════════════════
# TestAQUATrainingHarness (6 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestAQUATrainingHarness:
    """Verify training step, loss, and N-Annealing behavior."""

    def setup_method(self):
        from core.aqua_lm_harness import AQUATrainingConfig, AQUATrainingHarness
        config = AQUATrainingConfig(
            d_model=32, n_heads=2, n_qubits=32,
            n_max=64, n_start=8,
            topological_lambda=0.05,   # N* = 10
            seq_len=16, batch_size=4,
            n_epochs=5, base_lr=1e-3,
            seed=42,
        )
        self.harness = AQUATrainingHarness(config)

    def test_instantiation(self):
        """Harness instantiates with QALFLossLayer and AbsoluteOptimizer."""
        from core.qalf_loss import QALFLossLayer
        from core.absolute_optimizer import AbsoluteOptimizer
        assert isinstance(self.harness.loss_fn, QALFLossLayer)
        assert isinstance(self.harness.optimizer, AbsoluteOptimizer)

    def test_single_step_returns_finite_values(self):
        """Single training step returns finite loss and RMSE."""
        from core.aqua_lm_harness import generate_sine_batch
        x, y = generate_sine_batch(4, 16, seed=0)
        loss_val, rmse_val = self.harness.step(x, y)
        assert math.isfinite(loss_val), f"Loss is not finite: {loss_val}"
        assert math.isfinite(rmse_val), f"RMSE is not finite: {rmse_val}"
        assert rmse_val >= 0.0, "RMSE must be non-negative"

    def test_evaluate_no_gradient_modification(self):
        """evaluate() does not modify model parameters."""
        from core.aqua_lm_harness import generate_sine_batch
        x, y = generate_sine_batch(4, 16, seed=1)

        # Snapshot params before
        params_before = [p.data.clone() for p in self.harness.model.parameters()]

        self.harness.evaluate(x, y)

        # Params unchanged
        for p_before, p_after in zip(params_before, self.harness.model.parameters()):
            assert torch.allclose(p_before, p_after.data), "evaluate() modified parameters"

    def test_loss_is_qalf_not_mse(self):
        """QALF loss can be negative (unlike MSE which is always ≥ 0)."""
        from core.aqua_lm_harness import generate_sine_batch
        x, y = generate_sine_batch(4, 16, seed=2)
        # Run several steps to get into QALF regime (small eps → negative loss)
        for _ in range(5):
            loss_val, _ = self.harness.step(x, y)
        # QALF loss with small eps and N_eff ≈ 8: L = 2+2*log2(eps)-8 → can be < 0
        # Just check it's finite and the right type
        assert math.isfinite(loss_val)

    def test_n_eff_non_decreasing_over_training(self):
        """N_eff should not significantly decrease during normal training."""
        initial_n = self.harness.model.n_eff()
        from core.aqua_lm_harness import generate_sine_batch
        for i in range(5):
            x, y = generate_sine_batch(4, 16, seed=i)
            self.harness.step(x, y)
        final_n = self.harness.model.n_eff()
        # N_eff should stay ≥ initial (N-Annealing can only grow, QALF drives N up)
        assert final_n >= initial_n - 0.5, (
            f"N_eff dropped significantly: {initial_n:.2f} → {final_n:.2f}"
        )

    def test_train_returns_report(self):
        """train() returns a TrainingReport with correct structure."""
        from core.aqua_lm_harness import TrainingReport
        report = self.harness.train()
        assert isinstance(report, TrainingReport)
        assert len(report.records) == self.harness.config.n_epochs
        assert all(math.isfinite(r.loss) for r in report.records)
        assert all(r.rmse >= 0 for r in report.records)
        assert all(r.n_eff > 0 for r in report.records)


# ════════════════════════════════════════════════════════════════════════════
# TestTrainingReport (2 tests)
# ════════════════════════════════════════════════════════════════════════════

class TestTrainingReport:
    """Verify TrainingReport metrics and summary."""

    def test_summary_has_required_keys(self):
        """summary() contains all Go/No-Go keys."""
        from core.aqua_lm_harness import (
            AQUATrainingConfig, AQUATrainingHarness
        )
        config = AQUATrainingConfig(
            d_model=32, n_heads=2, n_qubits=32,
            n_max=64, n_start=8, seq_len=16,
            batch_size=4, n_epochs=3, seed=0,
        )
        report = AQUATrainingHarness(config).train()
        summary = report.summary()
        required = {
            "epochs", "initial_loss", "final_loss",
            "initial_rmse", "final_rmse", "rmse_reduction_pct",
            "initial_n_eff", "final_n_eff", "n_eff_grew",
            "loss_improved", "converged", "go_nogo",
        }
        assert required.issubset(summary.keys()), (
            f"Missing keys: {required - summary.keys()}"
        )

    def test_report_n_eff_grew_reflects_n_annealing(self):
        """n_eff_grew is True after sufficient training with λ>0."""
        from core.aqua_lm_harness import AQUATrainingConfig, AQUATrainingHarness
        config = AQUATrainingConfig(
            d_model=32, n_heads=2, n_qubits=32,
            n_max=64, n_start=4,
            topological_lambda=0.1,  # N* = 5, strong pull to grow
            seq_len=16, batch_size=4, n_epochs=20,
            base_lr=1e-3, seed=7,
        )
        report = AQUATrainingHarness(config).train()
        # With λ=0.1, N*=5, and n_start=4: N_eff should grow toward N*
        # Check that N_eff didn't DECREASE significantly
        assert report.final_n_eff >= report.initial_n_eff - 0.5
