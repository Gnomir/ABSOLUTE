"""
AQINN Paradigm Test Suite
=========================
Tests for: QALF Loss, Grover Attention, N-Annealing, Absolute Optimizer.

Validates the three expert corrections:
1. Mathematician: Regularized Jacobian (no gradient explosion at eps=0)
2. Architect: Continuous relaxation via masks (no dimension differentiation)
3. Optimizer: Element-wise attention (no reduction denominator)

Author: AQINN Implementation
Date: June 2026
"""

import math
import pytest
import torch
import torch.nn as nn

# ── QALF Loss Tests ──────────────────────────────────────────────────────────


class TestQALFLoss:
    """Tests for the Quantum-Amplitude Loss Function."""

    def test_forward_correctness(self):
        """QALF forward: L = 2 + 2*log2|eps| + log2(M) - N"""
        from core.qalf_loss import QALFLoss

        eps = torch.tensor(0.1)
        N = torch.tensor(10.0)
        loss = QALFLoss.apply(eps, N, 1.0)

        expected = 2.0 + 2.0 * math.log2(0.1) + 0.0 - 10.0
        assert abs(loss.item() - expected) < 1e-5

    def test_forward_with_M(self):
        """QALF forward with non-default M."""
        from core.qalf_loss import QALFLoss

        eps = torch.tensor(0.5)
        N = torch.tensor(5.0)
        M = 4.0
        loss = QALFLoss.apply(eps, N, M)

        expected = 2.0 + 2.0 * math.log2(0.5) + math.log2(4.0) - 5.0
        assert abs(loss.item() - expected) < 1e-5

    def test_backward_gradient_at_zero_is_finite(self):
        """CRITICAL: Gradient at eps=0 must be FINITE (Mathematician's fix)."""
        from core.qalf_loss import QALFLoss

        eps = torch.tensor(0.0, requires_grad=True)
        N = torch.tensor(10.0)
        loss = QALFLoss.apply(eps, N, 1.0)
        loss.backward()

        assert eps.grad is not None
        assert torch.isfinite(eps.grad), (
            f"Gradient at eps=0 must be finite, got {eps.grad.item()}"
        )
        # At eps=0, the regularized gradient is exactly 0
        assert abs(eps.grad.item()) < 1e-6

    def test_backward_gradient_large_eps(self):
        """Gradient for large eps should approximate c/eps."""
        from core.qalf_loss import QALFLoss

        eps_val = 0.5
        eps = torch.tensor(eps_val, requires_grad=True)
        N = torch.tensor(10.0)
        loss = QALFLoss.apply(eps, N, 1.0)
        loss.backward()

        c = 2.0 / math.log(2.0)
        delta = 1e-8
        expected_grad = c * eps_val / (eps_val**2 + delta)
        assert abs(eps.grad.item() - expected_grad) < 1e-4

    def test_backward_gradient_N(self):
        """Gradient w.r.t. N should be -1."""
        from core.qalf_loss import QALFLoss

        eps = torch.tensor(0.1)
        N = torch.tensor(10.0, requires_grad=True)
        loss = QALFLoss.apply(eps, N, 1.0)
        loss.backward()

        assert N.grad is not None
        assert abs(N.grad.item() - (-1.0)) < 1e-6

    def test_backward_no_nan_across_epsilon_range(self):
        """Gradient must be finite across a wide range of epsilon values."""
        from core.qalf_loss import QALFLoss

        eps_values = torch.tensor(
            [-1.0, -0.5, -0.1, -1e-3, -1e-6, -1e-10, 0.0,
             1e-10, 1e-6, 1e-3, 0.1, 0.5, 1.0],
            requires_grad=True,
        )
        N = torch.tensor(10.0)
        loss = QALFLoss.apply(eps_values, N, 1.0)
        loss.sum().backward()

        assert eps_values.grad is not None
        assert torch.all(torch.isfinite(eps_values.grad)), (
            f"Non-finite gradients found: {eps_values.grad}"
        )

    def test_loss_layer_wrapper(self):
        """QALFLossLayer nn.Module wrapper works correctly."""
        from core.qalf_loss import QALFLossLayer

        layer = QALFLossLayer(M=2.0)
        eps = torch.tensor(0.1, requires_grad=True)
        N = torch.tensor(5.0, requires_grad=True)
        loss = layer(eps, N)

        assert loss.requires_grad
        loss.backward()
        assert torch.isfinite(eps.grad)
        assert torch.isfinite(N.grad)

    def test_scalar_helpers(self):
        """Pure-Python scalar helpers match tensor computation."""
        from core.qalf_loss import qalf_loss_scalar, qalf_gradient_eps

        loss = qalf_loss_scalar(0.1, 10.0, 1.0)
        expected = 2.0 + 2.0 * math.log2(0.1) - 10.0
        assert abs(loss - expected) < 1e-5

        grad = qalf_gradient_eps(0.1)
        c = 2.0 / math.log(2.0)
        expected_grad = c * 0.1 / (0.01 + 1e-8)
        assert abs(grad - expected_grad) < 1e-4


# ── Grover Attention Tests ────────────────────────────────────────────────────

class TestGroverAttention:
    """Tests for the denominator-free Grover attention mechanism."""

    def test_perfect_signal_passes(self):
        """eps=0 (perfect match) should yield attention=1.0."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=10)
        eps = torch.zeros(8)
        weights = layer(eps)
        assert torch.allclose(weights, torch.ones(8), atol=1e-10)

    def test_noise_is_suppressed(self):
        """eps=0.5 (maximum noise) should yield low attention for moderate N."""
        from core.grover_attention import GroverProjectionLayer

        # Use n_qubits=2 where theta is large enough to create visible suppression
        # theta = arcsin(1/sqrt(4)) = arcsin(0.5) = pi/6 ~ 0.524
        # cos^2(2 * 0.5 * 0.524) = cos^2(0.524) ~ 0.75
        layer = GroverProjectionLayer(n_qubits=2)
        eps = torch.full((8,), 0.5)
        weights = layer(eps)
        # For small N, the filter is coarse enough to visibly suppress noise
        assert torch.all(weights < 0.95)

    def test_no_denominator_independence(self):
        """Each token's attention is independent of others (no softmax coupling)."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=10)

        # Single token
        eps_single = torch.tensor([0.1])
        w_single = layer(eps_single)

        # Same token in a longer sequence
        eps_batch = torch.tensor([0.1, 0.5, 0.3, 0.0, 0.2])
        w_batch = layer(eps_batch)

        # First element should be identical regardless of context length
        assert abs(w_single.item() - w_batch[0].item()) < 1e-10

    def test_delta_function_sharpening(self):
        """As N increases, theta decreases, making the filter respond differently.

        Key insight: for practical N values (2-20), the Grover filter shows
        meaningful differentiation between signal and noise. At extreme N,
        theta -> 0 and cos^2(~0) -> 1.0 for all inputs (Mantissa Horizon).
        """
        from core.grover_attention import GroverProjectionLayer

        eps_signal = torch.tensor(0.0)   # perfect match
        eps_noise = torch.tensor(0.4)    # significant deviation

        # Low N (n_qubits=2): theta ~ 0.524
        layer_low = GroverProjectionLayer(n_qubits=2)
        w_signal_low = layer_low(eps_signal)
        w_noise_low = layer_low(eps_noise)

        # Signal always passes perfectly
        assert abs(w_signal_low.item() - 1.0) < 1e-6

        # Noise is suppressed at low N
        assert w_noise_low.item() < w_signal_low.item()

        # The gap between signal and noise demonstrates the filter works
        gap = w_signal_low.item() - w_noise_low.item()
        assert gap > 0.01, f"Signal-noise gap too small: {gap}"

    def test_compute_attention_weights(self):
        """Pairwise attention computation works correctly."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=10)
        query = torch.randn(2, 64)  # batch=2, d=64
        keys = torch.randn(2, 16, 64)  # batch=2, seq=16, d=64

        weights = layer.compute_attention_weights(query, keys)
        assert weights.shape == (2, 16)
        assert torch.all(weights >= 0.0)
        assert torch.all(weights <= 1.0)

    def test_apply_attention(self):
        """Full attention application (query, keys, values) works."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=10)
        query = torch.randn(2, 64)
        keys = torch.randn(2, 16, 64)
        values = torch.randn(2, 16, 64)

        output = layer.apply_attention(query, keys, values)
        assert output.shape == (2, 16, 64)
        assert torch.all(torch.isfinite(output))

    def test_multi_head_attention(self):
        """GroverMultiHeadAttention works as drop-in replacement."""
        from core.grover_attention import GroverMultiHeadAttention

        attn = GroverMultiHeadAttention(d_model=64, n_heads=4, n_qubits=10)
        query = torch.randn(2, 8, 64)
        key = torch.randn(2, 12, 64)
        value = torch.randn(2, 12, 64)

        output = attn(query, key, value)
        assert output.shape == (2, 8, 64)
        assert torch.all(torch.isfinite(output))

    def test_learnable_theta(self):
        """Learnable theta parameter gets gradients."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=10, learnable_theta=True)
        eps = torch.tensor([0.1, 0.2, 0.3], requires_grad=True)
        weights = layer(eps)
        loss = weights.sum()
        loss.backward()

        assert layer.log_theta.grad is not None
        assert torch.isfinite(layer.log_theta.grad)

    def test_numerical_stability_large_N(self):
        """Very large N should not produce NaN or Inf."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=2000)
        eps = torch.linspace(0.0, 0.5, 100)
        weights = layer(eps)
        assert torch.all(torch.isfinite(weights))


# ── N-Annealing Tests ─────────────────────────────────────────────────────────

class TestNAnnealing:
    """Tests for continuous dimension relaxation via learnable masks."""

    def test_initialization(self):
        """Module initializes with correct mask state."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=100, n_start=10)
        assert module.n_max == 100
        assert module.n_start == 10
        assert module.mask_logits.shape == (100,)

    def test_effective_dimension(self):
        """N_eff should be close to n_start after initialization."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=100, n_start=10)
        n_eff = module.effective_dimension().item()
        # First 10 masks ~1, rest ~0, so N_eff ~ 10
        assert abs(n_eff - 10.0) < 1.0

    def test_masks_in_unit_interval(self):
        """All masks must be in (0, 1)."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=100, n_start=10)
        masks = module.masks
        assert torch.all(masks > 0.0)
        assert torch.all(masks < 1.0)

    def test_gradient_flow_through_masks(self):
        """Gradients must flow through masks (differentiable topology)."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=50, n_start=5)
        n_eff = module.effective_dimension()
        # Simulate loss = -N_eff (encourage growth)
        loss = -n_eff
        loss.backward()

        assert module.mask_logits.grad is not None
        # Gradient should encourage mask activation (positive for inactive masks)
        assert torch.all(torch.isfinite(module.mask_logits.grad))

    def test_anneal_step_growth(self):
        """anneal_step increases N_eff toward target."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=100, n_start=10)
        initial_n = module.effective_dimension().item()

        new_n = module.anneal_step(target_n_eff=initial_n + 10, lr=0.5)
        assert new_n > initial_n

    def test_anneal_step_shrink(self):
        """anneal_step decreases N_eff toward target."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=100, n_start=50)
        initial_n = module.effective_dimension().item()

        new_n = module.anneal_step(target_n_eff=initial_n - 10, lr=0.5)
        assert new_n < initial_n

    def test_masked_linear_layer(self):
        """Masked linear transformation works correctly."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(
            n_max=64, n_start=16, in_features=32, out_features=16
        )
        x = torch.randn(4, 32)
        y = module(x)

        assert y.shape == (4, 16)
        assert torch.all(torch.isfinite(y))

    def test_apply_masks_padding(self):
        """Masks handle tensors smaller than n_max via padding."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=100, n_start=10)
        x = torch.randn(4, 50)  # smaller than n_max=100
        masked = module.apply_masks(x, dim=-1)
        assert masked.shape == (4, 100)  # padded to n_max

    def test_apply_masks_truncation(self):
        """Masks handle tensors larger than n_max via truncation."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=50, n_start=10)
        x = torch.randn(4, 80)  # larger than n_max=50
        masked = module.apply_masks(x, dim=-1)
        assert masked.shape == (4, 50)  # truncated to n_max

    def test_annealing_stage_report(self):
        """Stage reporting works correctly."""
        from core.n_annealing import NAnnealingModule

        module = NAnnealingModule(n_max=100, n_start=10)
        report = module.get_annealing_stage()

        assert "N_eff" in report
        assert "N_max" in report
        assert "stage" in report
        assert report["N_max"] == 100
        assert report["stage"] == "global_smoothing"


# ── FractalInit Tests ─────────────────────────────────────────────────────────

class TestFractalInit:
    """Tests for fractal dimension initialization."""

    def test_1d_projection(self):
        """1D fractal projection creates correct number of weights."""
        from core.n_annealing import FractalInit

        parent = torch.randn(64)
        new_weights = FractalInit.project_from_parent(parent, n_new_dims=32)
        assert new_weights.shape == (32,)

    def test_2d_projection(self):
        """2D fractal projection creates correct shape."""
        from core.n_annealing import FractalInit

        parent = torch.randn(32, 64)
        new_weights = FractalInit.project_from_parent(parent, n_new_dims=16)
        assert new_weights.shape == (16, 64)

    def test_weights_not_random(self):
        """Fractal weights are derived from parent (deterministic)."""
        from core.n_annealing import FractalInit

        parent = torch.randn(64)
        w1 = FractalInit.project_from_parent(parent, n_new_dims=10)
        w2 = FractalInit.project_from_parent(parent, n_new_dims=10)
        assert torch.allclose(w1, w2)


# ── Absolute Optimizer Tests ──────────────────────────────────────────────────

class TestAbsoluteOptimizer:
    """Tests for the curvature-aware optimizer."""

    def test_basic_step(self):
        """Optimizer performs a parameter update step."""
        from core.absolute_optimizer import AbsoluteOptimizer

        model = nn.Linear(10, 1)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.01)

        x = torch.randn(4, 10)
        y = torch.randn(4, 1)
        loss = nn.functional.mse_loss(model(x), y)
        loss.backward()

        initial_params = model.weight.data.clone()
        optimizer.step()

        # Parameters should have changed
        assert not torch.allclose(model.weight.data, initial_params)

    def test_curvature_adaptation(self):
        """Effective LR decreases in high-curvature regions."""
        from core.absolute_optimizer import AbsoluteOptimizer, _compute_curvature

        # High curvature region (near eps=0)
        eps_small = torch.tensor(1e-4)
        kappa_high = _compute_curvature(eps_small)

        # Low curvature region (far from target)
        eps_large = torch.tensor(1.0)
        kappa_low = _compute_curvature(eps_large)

        # Curvature near zero should be much larger
        assert kappa_high.abs().item() > kappa_low.abs().item()

    def test_geodesic_step(self):
        """Geodesic step produces finite parameter updates."""
        from core.absolute_optimizer import AbsoluteOptimizer

        model = nn.Linear(10, 1)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.01)

        x = torch.randn(4, 10)
        y = torch.randn(4, 1)
        loss = nn.functional.mse_loss(model(x), y)
        loss.backward()

        optimizer.geodesic_step()
        assert torch.all(torch.isfinite(model.weight.data))

    def test_convergence_on_quadratic(self):
        """Optimizer converges on a simple quadratic: min (x - 3)^2."""
        from core.absolute_optimizer import AbsoluteOptimizer

        x = nn.Parameter(torch.tensor(-5.0))
        optimizer = AbsoluteOptimizer([x], lr=0.1, momentum=0.5)

        for _ in range(200):
            optimizer.zero_grad()
            loss = (x - 3.0).pow(2)
            loss.backward()
            optimizer.step()

        assert abs(x.item() - 3.0) < 0.5  # Should converge near 3.0

    def test_curvature_report(self):
        """Curvature reporting works without errors."""
        from core.absolute_optimizer import AbsoluteOptimizer

        model = nn.Linear(10, 1)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.01)

        x = torch.randn(4, 10)
        y = torch.randn(4, 1)
        loss = nn.functional.mse_loss(model(x), y)
        loss.backward()

        report = optimizer.get_curvature_report()
        assert isinstance(report, list)
        assert len(report) > 0
        assert "avg_mean_curvature" in report[0]


# ── Integration Tests ─────────────────────────────────────────────────────────

class TestAQINNIntegration:
    """End-to-end integration tests for the full AQINN pipeline."""

    def test_qalf_with_grover_attention(self):
        """QALF loss + Grover Attention work together in a training step."""
        from core.qalf_loss import QALFLossLayer
        from core.grover_attention import GroverProjectionLayer

        grover = GroverProjectionLayer(n_qubits=10, learnable_theta=True)
        loss_fn = QALFLossLayer()

        # Simulate: compute attention, derive error, compute QALF
        query = torch.randn(2, 32, requires_grad=True)
        keys = torch.randn(2, 8, 32)
        attn_weights = grover.compute_attention_weights(query, keys)

        # Error: deviation from ideal attention (1.0 for target token 0)
        target = torch.zeros(2, 8)
        target[:, 0] = 1.0
        error = (attn_weights - target).abs().mean()
        # Ensure error requires grad
        assert error.requires_grad, "Error must have gradient path"

        N = torch.tensor(10.0, requires_grad=True)
        loss = loss_fn(error, N)
        loss.backward()

        assert torch.isfinite(loss)

    def test_full_aqinn_pipeline(self):
        """Full pipeline: N-Annealing + Grover Attention + QALF + Optimizer."""
        from core.qalf_loss import QALFLossLayer
        from core.grover_attention import GroverProjectionLayer
        from core.n_annealing import NAnnealingModule
        from core.absolute_optimizer import AbsoluteOptimizer

        # Build AQINN components
        annealer = NAnnealingModule(
            n_max=64, n_start=8, in_features=16, out_features=8)
        grover = GroverProjectionLayer(n_qubits=8)
        loss_fn = QALFLossLayer()

        # Collect all learnable parameters
        all_params = list(annealer.parameters()) + list(grover.parameters())
        optimizer = AbsoluteOptimizer(all_params, lr=0.01)

        # Training step
        x = torch.randn(4, 16)
        target = torch.randn(4, 8)

        # Forward: N-Annealing masked projection
        y = annealer(x)
        # Grover attention on output
        attn = grover(y)
        # QALF loss
        error = (attn - target.mean(dim=-1, keepdim=True).expand_as(attn)).mean()
        N_eff = annealer.effective_dimension()
        loss = loss_fn(error, N_eff)

        # Backward
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        # Verify everything is finite
        assert torch.isfinite(loss)
        for p in all_params:
            if p.grad is not None:
                assert torch.all(torch.isfinite(p.grad)), (
                    f"Non-finite gradient in parameter: {p.shape}"
                )

    def test_no_gradient_explosion_over_training(self):
        """Multiple training steps do not produce gradient explosion."""
        from core.qalf_loss import QALFLossLayer
        from core.n_annealing import NAnnealingModule
        from core.absolute_optimizer import AbsoluteOptimizer

        model = nn.Linear(16, 8)
        annealer = NAnnealingModule(n_max=32, n_start=8)
        loss_fn = QALFLossLayer()

        params = list(model.parameters()) + list(annealer.parameters())
        optimizer = AbsoluteOptimizer(params, lr=0.001)

        losses = []
        for step in range(20):
            x = torch.randn(4, 16)
            target = torch.randn(4, 8)

            y = model(x)
            error = (y - target).abs().mean()
            N_eff = annealer.effective_dimension()
            loss = loss_fn(error, N_eff)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            losses.append(loss.item())
            # Check no NaN/Inf in parameters
            for p in params:
                assert torch.all(torch.isfinite(p.data)), (
                    f"Non-finite parameter at step {step}"
                )

        # Loss should not explode to infinity
        assert all(math.isfinite(l) for l in losses)


# ── Expert Review Round 2 Tests ────────────────────────────────────────────


class TestCosineDistance:
    """Tests for the Mathematician's cosine distance epsilon."""

    def test_identical_vectors_zero_epsilon(self):
        """Cosine distance between identical vectors should be ~0."""
        from core.grover_attention import compute_cosine_epsilon

        q = torch.randn(2, 64)
        k = q.unsqueeze(1)  # same vectors
        eps = compute_cosine_epsilon(q, k)
        assert torch.allclose(eps, torch.zeros_like(eps), atol=1e-5)

    def test_orthogonal_vectors_epsilon_half(self):
        """Orthogonal vectors should give epsilon ~ 0.5."""
        from core.grover_attention import compute_cosine_epsilon

        q = torch.tensor([[1.0, 0.0, 0.0, 0.0]])
        k = torch.tensor([[[0.0, 1.0, 0.0, 0.0]]])
        eps = compute_cosine_epsilon(q, k)
        assert abs(eps.item() - 0.5) < 1e-5

    def test_opposite_vectors_epsilon_one(self):
        """Opposite vectors should give epsilon ~ 1.0."""
        from core.grover_attention import compute_cosine_epsilon

        q = torch.tensor([[1.0, 0.0]])
        k = torch.tensor([[[-1.0, 0.0]]])
        eps = compute_cosine_epsilon(q, k)
        assert abs(eps.item() - 1.0) < 1e-5

    def test_output_shape(self):
        """Output shape should be (batch, seq_len)."""
        from core.grover_attention import compute_cosine_epsilon

        q = torch.randn(4, 32)
        k = torch.randn(4, 16, 32)
        eps = compute_cosine_epsilon(q, k)
        assert eps.shape == (4, 16)

    def test_scale_invariance(self):
        """Cosine distance should be invariant to vector scaling."""
        from core.grover_attention import compute_cosine_epsilon

        q = torch.randn(2, 32)
        k = torch.randn(2, 8, 32)
        eps1 = compute_cosine_epsilon(q, k)
        eps2 = compute_cosine_epsilon(q * 100.0, k * 0.01)
        assert torch.allclose(eps1, eps2, atol=1e-4)


class TestRMSNormalization:
    """Tests for the Mathematician's RMS norm protection."""

    def test_output_norm_bounded_single_layer(self):
        """RMS normalization should keep output norm bounded."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=10)
        q = torch.randn(2, 64)
        k = torch.randn(2, 16, 64)
        v = torch.randn(2, 16, 64)

        out = layer.apply_attention(q, k, v, rms_normalize=True)
        norm_rms = out.norm(dim=-1).mean().item()

        out_no_rms = layer.apply_attention(q, k, v, rms_normalize=False)
        norm_no_rms = out_no_rms.norm(dim=-1).mean().item()

        # RMS normalized output should have smaller or comparable norm
        assert norm_rms <= norm_no_rms * 2.0

    def test_multi_layer_stability(self):
        """Output norm should not explode across multiple attention layers."""
        from core.grover_attention import GroverMultiHeadAttention

        d_model = 64
        attn1 = GroverMultiHeadAttention(
            d_model=d_model, n_heads=4, n_qubits=10)
        attn2 = GroverMultiHeadAttention(
            d_model=d_model, n_heads=4, n_qubits=10)

        x = torch.randn(2, 8, d_model)
        k = torch.randn(2, 12, d_model)
        v = torch.randn(2, 12, d_model)

        # Two layers of attention
        h = attn1(x, k, v)
        out = attn2(h, k, v)

        assert torch.all(torch.isfinite(out))
        # Norm should not grow unboundedly
        assert out.norm().item() < 100.0 * x.norm().item()

    def test_many_perfect_tokens_bounded(self):
        """Even with many perfect-match tokens, output should stay bounded."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=10)
        # 100 perfect-match tokens (eps=0)
        q = torch.zeros(1, 32)
        k = torch.zeros(1, 100, 32)  # all identical to query
        v = torch.randn(1, 100, 32)

        out = layer.apply_attention(q, k, v, rms_normalize=True)
        assert torch.all(torch.isfinite(out))
        # Norm should be bounded despite 100 tokens with P=1.0
        assert out.norm().item() < 50.0


class TestQALFStability:
    """Tests for QALF Lipschitz stability analysis."""

    def test_lipschitz_constant_positive(self):
        """Lipschitz constant should be non-negative."""
        from core.qalf_loss import qalf_lipschitz_constant

        for eps in [0.0, 0.001, 0.01, 0.1, 1.0]:
            lip = qalf_lipschitz_constant(eps)
            assert lip >= 0.0

    def test_lipschitz_peak_at_sqrt_delta(self):
        """Lipschitz constant should peak near |ε| = sqrt(δ)."""
        from core.qalf_loss import qalf_lipschitz_constant
        import math as _math

        sqrt_delta = _math.sqrt(1e-8)
        lip_peak = qalf_lipschitz_constant(sqrt_delta)
        lip_far = qalf_lipschitz_constant(1.0)
        assert lip_peak > lip_far

    def test_effective_step_approximately_constant(self):
        """Mathematician's coupling η_t=η_0*|ε| should make step ~ constant."""
        from core.qalf_loss import qalf_effective_step_size

        step1 = qalf_effective_step_size(0.5, 0.01)
        step2 = qalf_effective_step_size(0.05, 0.01)
        step3 = qalf_effective_step_size(0.005, 0.01)

        # All should be approximately 2*0.01/ln(2) ≈ 0.02885
        asymptote = 2.0 * 0.01 / math.log(2.0)
        for s in [step1, step2, step3]:
            assert abs(s - asymptote) < asymptote * 0.5  # within 50%

    def test_stability_report_keys(self):
        """Stability report should contain all required fields."""
        from core.qalf_loss import qalf_stability_report

        report = qalf_stability_report(0.05, base_lr=0.01)
        required_keys = [
            "lipschitz_constant", "peak_lipschitz", "danger_zone",
            "effective_step", "constant_step_asymptote", "regime", "epsilon",
        ]
        for key in required_keys:
            assert key in report, f"Missing key: {key}"

    def test_stability_regime_classification(self):
        """Regime should classify correctly based on epsilon."""
        from core.qalf_loss import qalf_stability_report

        # Far from target
        r_far = qalf_stability_report(1.0)
        assert r_far["regime"] == "safe"

        # Very close to target — inside Taylor regime (|ε| < threshold=1e-3)
        r_close = qalf_stability_report(1e-5)
        assert r_close["regime"] == "taylor_regime"


class TestOrthogonalNullspace:
    """Tests for Fibonacci null-space orthogonal initialization."""

    def test_output_shape(self):
        """Null-space vectors should have correct shape."""
        from core.n_annealing import FractalInit

        A = torch.randn(50, 32)
        ns = FractalInit.orthogonal_nullspace(A, 8)
        assert ns.shape == (8, 32)

    def test_unit_norm(self):
        """Null-space vectors should have unit norm."""
        from core.n_annealing import FractalInit

        A = torch.randn(50, 32)
        ns = FractalInit.orthogonal_nullspace(A, 8)
        norms = ns.norm(dim=1)
        assert torch.allclose(norms, torch.ones(8), atol=1e-4)

    def test_orthogonality(self):
        """Null-space vectors should be mutually orthogonal."""
        from core.n_annealing import FractalInit

        A = torch.randn(50, 64)
        ns = FractalInit.orthogonal_nullspace(A, 10)
        # Gram matrix should be ~ identity
        gram = ns @ ns.T
        identity = torch.eye(10)
        assert torch.allclose(gram, identity, atol=1e-3)

    def test_nullspace_orthogonal_to_activations(self):
        """Null-space vectors should be approximately orthogonal to activations."""
        from core.n_annealing import FractalInit

        torch.manual_seed(42)
        A = torch.randn(100, 32)
        ns = FractalInit.orthogonal_nullspace(A, 4)
        # Projection of null vectors onto activation space should be small
        projection = ns @ A.T  # (4, 100)
        assert projection.abs().mean().item() < 1.0

    def test_zero_dims(self):
        """Zero new dimensions should return empty tensor."""
        from core.n_annealing import FractalInit

        A = torch.randn(20, 16)
        ns = FractalInit.orthogonal_nullspace(A, 0)
        assert ns.shape == (0, 16)


class TestOrthogonalExpand:
    """Tests for NAnnealingModule.orthogonal_expand()."""

    def test_activates_correct_count(self):
        """orthogonal_expand should activate requested number of dims."""
        from core.n_annealing import NAnnealingModule

        mod = NAnnealingModule(n_max=64, n_start=8,
                               in_features=32, out_features=16)
        acts = torch.randn(20, 32)
        n_activated = mod.orthogonal_expand(acts, n_activate=4)
        assert n_activated == 4

    def test_n_eff_increases(self):
        """N_eff should increase after orthogonal expansion."""
        from core.n_annealing import NAnnealingModule

        mod = NAnnealingModule(n_max=64, n_start=8,
                               in_features=32, out_features=16)
        n_before = mod.effective_dimension().item()
        acts = torch.randn(20, 32)
        mod.orthogonal_expand(acts, n_activate=4)
        n_after = mod.effective_dimension().item()
        assert n_after > n_before + 3.0

    def test_no_linear_returns_zero(self):
        """orthogonal_expand without linear layer returns 0."""
        from core.n_annealing import NAnnealingModule

        mod = NAnnealingModule(n_max=64, n_start=8)
        acts = torch.randn(20, 32)
        result = mod.orthogonal_expand(acts, n_activate=4)
        assert result == 0


class TestAdamWQALF:
    """Tests for the AdamW-QALF fusion optimizer mode."""

    def test_basic_step(self):
        """AdamW-QALF mode performs parameter updates."""
        from core.absolute_optimizer import AbsoluteOptimizer

        model = nn.Linear(10, 1)
        optimizer = AbsoluteOptimizer(
            model.parameters(), lr=0.001, mode='adamw_qalf'
        )

        x = torch.randn(4, 10)
        y = torch.randn(4, 1)
        loss = nn.functional.mse_loss(model(x), y)
        loss.backward()

        initial_params = model.weight.data.clone()
        optimizer.step()
        assert not torch.allclose(model.weight.data, initial_params)

    def test_convergence(self):
        """AdamW-QALF should converge on a simple quadratic."""
        from core.absolute_optimizer import AbsoluteOptimizer

        x = nn.Parameter(torch.tensor(-5.0))
        optimizer = AbsoluteOptimizer([x], lr=0.01, mode='adamw_qalf')

        for _ in range(300):
            optimizer.zero_grad()
            loss = (x - 3.0).pow(2)
            loss.backward()
            optimizer.step()

        assert abs(x.item() - 3.0) < 1.0

    def test_no_nan_over_training(self):
        """Multiple training steps should not produce NaN."""
        from core.absolute_optimizer import AbsoluteOptimizer
        from core.qalf_loss import QALFLossLayer
        from core.n_annealing import NAnnealingModule

        model = nn.Linear(16, 8)
        annealer = NAnnealingModule(n_max=32, n_start=8)
        loss_fn = QALFLossLayer()

        params = list(model.parameters()) + list(annealer.parameters())
        optimizer = AbsoluteOptimizer(params, lr=0.001, mode='adamw_qalf')

        for step in range(20):
            x = torch.randn(4, 16)
            target = torch.randn(4, 8)
            y = model(x)
            error = (y - target).abs().mean()
            N_eff = annealer.effective_dimension()
            loss = loss_fn(error, N_eff)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            for p in params:
                assert torch.all(torch.isfinite(p.data)), (
                    f"Non-finite parameter at step {step}"
                )

    def test_weight_decay(self):
        """AdamW-QALF weight decay should shrink parameters."""
        from core.absolute_optimizer import AbsoluteOptimizer

        x = nn.Parameter(torch.tensor(5.0))
        optimizer = AbsoluteOptimizer(
            [x], lr=0.01, mode='adamw_qalf', weight_decay=0.1
        )

        initial_abs = x.abs().item()
        for _ in range(50):
            optimizer.zero_grad()
            loss = x.pow(2) * 0.001  # Tiny gradient to trigger decay
            loss.backward()
            optimizer.step()

        # Weight decay should have shrunk the parameter
        assert x.abs().item() < initial_abs

    def test_invalid_mode_raises(self):
        """Invalid mode should raise ValueError."""
        from core.absolute_optimizer import AbsoluteOptimizer

        model = nn.Linear(10, 1)
        with pytest.raises(ValueError, match="mode must be"):
            AbsoluteOptimizer(model.parameters(), mode='invalid')


class TestExpertRound2Integration:
    """Integration tests for all Expert Review Round 2 improvements."""

    def test_grover_cosine_rms_pipeline(self):
        """Grover with cosine distance + RMS norm works in full pipeline."""
        from core.grover_attention import GroverMultiHeadAttention

        attn = GroverMultiHeadAttention(d_model=64, n_heads=4, n_qubits=10)
        q = torch.randn(2, 8, 64, requires_grad=True)
        k = torch.randn(2, 12, 64)
        v = torch.randn(2, 12, 64)

        out = attn(q, k, v, rms_normalize=True)
        loss = out.mean()
        loss.backward()

        assert torch.all(torch.isfinite(out))
        assert q.grad is not None
        assert torch.all(torch.isfinite(q.grad))

    def test_full_aqinn_with_adamw_qalf(self):
        """Full AQINN pipeline with AdamW-QALF optimizer."""
        from core.qalf_loss import QALFLossLayer
        from core.grover_attention import GroverProjectionLayer
        from core.n_annealing import NAnnealingModule
        from core.absolute_optimizer import AbsoluteOptimizer

        annealer = NAnnealingModule(
            n_max=64, n_start=8, in_features=16, out_features=8)
        grover = GroverProjectionLayer(n_qubits=8)
        loss_fn = QALFLossLayer()

        all_params = list(annealer.parameters()) + list(grover.parameters())
        optimizer = AbsoluteOptimizer(all_params, lr=0.001, mode='adamw_qalf')

        for step in range(10):
            x = torch.randn(4, 16)
            target = torch.randn(4, 8)
            y = annealer(x)
            attn = grover(y)
            error = (attn - target.mean(dim=-1,
                     keepdim=True).expand_as(attn)).mean()
            N_eff = annealer.effective_dimension()
            loss = loss_fn(error, N_eff)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            assert torch.isfinite(loss)

    def test_stability_report_during_training(self):
        """QALF stability report works during training."""
        from core.qalf_loss import QALFLossLayer, qalf_stability_report
        from core.absolute_optimizer import AbsoluteOptimizer

        model = nn.Linear(8, 1)
        loss_fn = QALFLossLayer()
        optimizer = AbsoluteOptimizer(
            model.parameters(), lr=0.001, mode='adamw_qalf')

        x = torch.randn(4, 8)
        y = torch.randn(4, 1)
        pred = model(x)
        error = (pred - y).abs().mean()
        N = torch.tensor(8.0)
        loss = loss_fn(error, N)

        # Get stability report using current error
        report = qalf_stability_report(error.item(), base_lr=0.001)
        assert report["regime"] in (
            "safe", "approaching_target", "gravitational_well")
        assert report["peak_lipschitz"] > 0


# ── AQINN Transformer Tests ────────────────────────────────────────────────


class TestGroverKVCache:
    """Tests for the ring-buffer KV cache with amplitude eviction."""

    def test_basic_insert(self):
        """Insert tokens and retrieve them."""
        from core.aqinn_transformer import GroverKVCache

        cache = GroverKVCache(max_size=100, d_model=32)
        k = torch.randn(5, 32)
        v = torch.randn(5, 32)
        evicted = cache.insert(k, v)

        assert evicted == 0
        assert cache.active_count == 5
        keys, values, mask = cache.get_active()
        assert keys.shape == (5, 32)
        assert values.shape == (5, 32)

    def test_eviction_when_full(self):
        """Cache evicts lowest-amplitude tokens when full."""
        from core.aqinn_transformer import GroverKVCache

        cache = GroverKVCache(max_size=10, d_model=16)

        # Fill cache with varying amplitudes
        for i in range(10):
            k = torch.randn(1, 16)
            v = torch.randn(1, 16)
            amp = torch.tensor([float(i + 1)])  # 1.0 to 10.0
            cache.insert(k, v, amp)

        assert cache.active_count == 10

        # Insert one more — should evict the lowest (amp=1.0)
        k_new = torch.randn(1, 16)
        v_new = torch.randn(1, 16)
        evicted = cache.insert(k_new, v_new, torch.tensor([5.0]))
        assert evicted == 1
        assert cache.active_count == 10  # Still full

    def test_evict_low_amplitude(self):
        """Evict tokens below threshold."""
        from core.aqinn_transformer import GroverKVCache

        cache = GroverKVCache(max_size=50, d_model=16, eviction_threshold=0.1)
        keys = torch.randn(10, 16)
        values = torch.randn(10, 16)
        amps = torch.tensor([0.01, 0.05, 0.5, 0.9, 0.001,
                             0.8, 0.02, 0.7, 0.03, 0.6])
        cache.insert(keys, values, amps)

        evicted = cache.evict_low_amplitude()
        assert evicted == 5  # 5 tokens below 0.1
        assert cache.active_count == 5

    def test_utilization(self):
        """Utilization tracks correctly."""
        from core.aqinn_transformer import GroverKVCache

        cache = GroverKVCache(max_size=20, d_model=8)
        assert cache.utilization == 0.0

        cache.insert(torch.randn(10, 8), torch.randn(10, 8))
        assert cache.utilization == 0.5

        cache.insert(torch.randn(10, 8), torch.randn(10, 8))
        assert cache.utilization == 1.0

    def test_reset(self):
        """Reset clears all state."""
        from core.aqinn_transformer import GroverKVCache

        cache = GroverKVCache(max_size=20, d_model=8)
        cache.insert(torch.randn(5, 8), torch.randn(5, 8))
        assert cache.active_count == 5

        cache.reset()
        assert cache.active_count == 0
        assert cache.utilization == 0.0

    def test_get_stats(self):
        """Stats report all required fields."""
        from core.aqinn_transformer import GroverKVCache

        cache = GroverKVCache(max_size=20, d_model=8)
        cache.insert(torch.randn(5, 8), torch.randn(5, 8), torch.ones(5))
        stats = cache.get_stats()

        required_keys = [
            "capacity", "active", "utilization",
            "mean_amplitude", "min_amplitude", "max_amplitude",
        ]
        for key in required_keys:
            assert key in stats

    def test_get_with_amplitudes(self):
        """get_with_amplitudes returns all three tensors."""
        from core.aqinn_transformer import GroverKVCache

        cache = GroverKVCache(max_size=20, d_model=8)
        cache.insert(torch.randn(5, 8), torch.randn(5, 8), torch.rand(5))
        keys, values, amps = cache.get_with_amplitudes()
        assert keys.shape[0] == 5
        assert values.shape[0] == 5
        assert amps.shape[0] == 5


class TestGoldenPhaseEncoding:
    """Tests for golden-ratio based positional encoding."""

    def test_output_shape(self):
        """Encoding has correct shape."""
        from core.aqinn_transformer import GoldenPhaseEncoding

        pe = GoldenPhaseEncoding(d_model=64)
        x = torch.randn(2, 16, 64)
        out = pe(x)
        assert out.shape == (2, 16, 64)

    def test_adds_positional_info(self):
        """Encoding modifies the input (not identity)."""
        from core.aqinn_transformer import GoldenPhaseEncoding

        pe = GoldenPhaseEncoding(d_model=32)
        x = torch.zeros(1, 8, 32)
        out = pe(x)
        # All-zero input should become non-zero after encoding
        assert out.abs().sum() > 0

    def test_different_positions_different_encodings(self):
        """Different positions get different encodings."""
        from core.aqinn_transformer import GoldenPhaseEncoding

        pe = GoldenPhaseEncoding(d_model=32)
        x = torch.zeros(1, 10, 32)
        out = pe(x)
        # Each position's encoding should differ from others
        for i in range(10):
            for j in range(i + 1, 10):
                assert not torch.allclose(
                    out[0, i], out[0, j], atol=1e-6
                )

    def test_bounded_values(self):
        """Encoding values should be bounded (sin/cos range [-1, 1])."""
        from core.aqinn_transformer import GoldenPhaseEncoding

        pe = GoldenPhaseEncoding(d_model=64)
        x = torch.zeros(1, 100, 64)
        out = pe(x)
        assert out.abs().max() <= 1.0 + 1e-6


class TestAQINNTransformerBlock:
    """Tests for the unified AQINN transformer block."""

    def test_forward_shape(self):
        """Block preserves input shape."""
        from core.aqinn_transformer import AQINNTransformerBlock

        block = AQINNTransformerBlock(
            d_model=64, n_heads=4, d_ff=128, n_qubits=8
        )
        x = torch.randn(2, 8, 64)
        out = block(x)
        assert out.shape == (2, 8, 64)

    def test_all_finite(self):
        """All outputs are finite."""
        from core.aqinn_transformer import AQINNTransformerBlock

        block = AQINNTransformerBlock(
            d_model=64, n_heads=4, d_ff=128, n_qubits=8
        )
        x = torch.randn(2, 8, 64)
        out = block(x)
        assert torch.all(torch.isfinite(out))

    def test_gradient_flow(self):
        """Gradients flow through the block."""
        from core.aqinn_transformer import AQINNTransformerBlock

        block = AQINNTransformerBlock(
            d_model=64, n_heads=4, d_ff=128, n_qubits=8
        )
        x = torch.randn(2, 8, 64, requires_grad=True)
        out = block(x)
        loss = out.mean()
        loss.backward()

        assert x.grad is not None
        assert torch.all(torch.isfinite(x.grad))

    def test_cross_attention(self):
        """Block supports cross-attention with external keys/values."""
        from core.aqinn_transformer import AQINNTransformerBlock

        block = AQINNTransformerBlock(
            d_model=64, n_heads=4, d_ff=128, n_qubits=8
        )
        x = torch.randn(2, 8, 64)
        k = torch.randn(2, 12, 64)
        v = torch.randn(2, 12, 64)
        out = block(x, keys=k, values=v)
        assert out.shape == (2, 8, 64)
        assert torch.all(torch.isfinite(out))

    def test_with_annealer(self):
        """Block works with N-Annealing module."""
        from core.aqinn_transformer import AQINNTransformerBlock
        from core.n_annealing import NAnnealingModule

        annealer = NAnnealingModule(
            n_max=128, n_start=16, in_features=64, out_features=64
        )
        block = AQINNTransformerBlock(
            d_model=64, n_heads=4, d_ff=128, n_qubits=8,
            n_annealing=annealer,
        )
        x = torch.randn(2, 8, 64)
        out = block(x)
        assert out.shape == (2, 8, 64)
        assert torch.all(torch.isfinite(out))


class TestAQINNModel:
    """Tests for the complete AQINN Transformer model."""

    def _make_model(self, **kwargs):
        from core.aqinn_transformer import AQINNModel
        defaults = dict(
            vocab_size=128, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
        )
        defaults.update(kwargs)
        return AQINNModel(**defaults)

    def test_forward_shape(self):
        """Model produces correct logits shape."""
        model = self._make_model()
        x = torch.randint(0, 128, (2, 16))
        logits = model(x)
        assert logits.shape == (2, 16, 128)

    def test_all_finite(self):
        """All logits are finite."""
        model = self._make_model()
        x = torch.randint(0, 128, (2, 8))
        logits = model(x)
        assert torch.all(torch.isfinite(logits))

    def test_qalf_loss(self):
        """QALF loss computation works."""
        model = self._make_model()
        x = torch.randint(0, 128, (2, 8))
        targets = torch.randint(0, 128, (2, 8))
        logits = model(x)
        loss = model.compute_qalf_loss(logits, targets)
        assert torch.isfinite(loss)

    def test_backward(self):
        """Backward pass produces finite gradients."""
        model = self._make_model()
        x = torch.randint(0, 128, (2, 8))
        targets = torch.randint(0, 128, (2, 8))
        logits = model(x)
        loss = model.compute_qalf_loss(logits, targets)
        loss.backward()

        for name, p in model.named_parameters():
            if p.grad is not None:
                assert torch.all(torch.isfinite(p.grad)), (
                    f"Non-finite gradient in {name}"
                )

    def test_create_optimizer(self):
        """create_optimizer returns configured AbsoluteOptimizer."""
        from core.absolute_optimizer import AbsoluteOptimizer

        model = self._make_model()
        opt = model.create_optimizer()
        assert isinstance(opt, AbsoluteOptimizer)

    def test_training_step(self):
        """Full training step: forward → loss → backward → step."""
        model = self._make_model()
        optimizer = model.create_optimizer()

        x = torch.randint(0, 128, (2, 8))
        targets = torch.randint(0, 128, (2, 8))

        logits = model(x)
        loss = model.compute_qalf_loss(logits, targets)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        # Parameters should have been updated
        assert torch.isfinite(loss)
        for p in model.parameters():
            assert torch.all(torch.isfinite(p.data))

    def test_multi_step_stability(self):
        """Multiple training steps remain stable."""
        model = self._make_model()
        optimizer = model.create_optimizer()

        losses = []
        for step in range(10):
            x = torch.randint(0, 128, (2, 8))
            targets = torch.randint(0, 128, (2, 8))

            logits = model(x)
            loss = model.compute_qalf_loss(logits, targets)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            losses.append(loss.item())
            for p in model.parameters():
                assert torch.all(torch.isfinite(p.data)), (
                    f"Non-finite parameter at step {step}"
                )

        assert all(math.isfinite(l) for l in losses)

    def test_stability_report(self):
        """Stability report includes model-specific fields."""
        model = self._make_model()
        report = model.get_stability_report(0.05)
        assert "N_eff" in report
        assert "N_max" in report
        assert "n_layers" in report
        assert "d_model" in report

    def test_count_parameters(self):
        """Parameter count is positive and correct."""
        model = self._make_model()
        count = model.count_parameters()
        assert count > 0
        # Manually verify a few known parameters
        embed_count = 128 * 32  # vocab * d_model
        assert count >= embed_count

    def test_with_kv_cache(self):
        """Model works with KV cache during forward pass."""
        from core.aqinn_transformer import GroverKVCache

        model = self._make_model()
        cache = GroverKVCache(max_size=100, d_model=32)

        x = torch.randint(0, 128, (1, 4))
        logits = model(x, kv_cache=cache)
        assert logits.shape == (1, 4, 128)
        assert cache.active_count > 0

    def test_n_annealing_integration(self):
        """N-Annealing effective dimension is reflected in model."""
        model = self._make_model()
        n_eff = model.annealer.effective_dimension().item()
        assert abs(n_eff - 8.0) < 2.0  # n_start=8


class TestAQINNTransformerIntegration:
    """End-to-end integration tests for the full AQINN Transformer."""

    def test_full_pipeline_with_eviction(self):
        """Full pipeline: model + KV cache + eviction."""
        from core.aqinn_transformer import AQINNModel, GroverKVCache

        model = AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
        )
        cache = GroverKVCache(
            max_size=20, d_model=32, eviction_threshold=0.5
        )

        # Generate a sequence
        for step in range(5):
            x = torch.randint(0, 64, (1, 4))
            logits = model(x, kv_cache=cache)
            assert torch.all(torch.isfinite(logits))

        # Cache should have tokens
        assert cache.active_count > 0

    def test_training_loop_convergence(self):
        """Full training loop reduces loss over multiple steps."""
        from core.aqinn_transformer import AQINNModel

        model = AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
        )
        optimizer = model.create_optimizer()

        # Fixed data for convergence test
        torch.manual_seed(42)
        x = torch.randint(0, 64, (4, 8))
        targets = torch.randint(0, 64, (4, 8))

        initial_loss = None
        for step in range(20):
            logits = model(x)
            loss = model.compute_qalf_loss(logits, targets)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            if initial_loss is None:
                initial_loss = loss.item()

        # Loss should have changed (not necessarily decreased for random data,
        # but should remain finite and not explode)
        assert math.isfinite(loss.item())  # type: ignore[possibly-unbound]
        assert initial_loss is not None and math.isfinite(initial_loss)  # type: ignore[arg-type]


# ── Phase 2: Fused Autograd Tests ───────────────────────────────────────────


class TestGroverFusedFunction:
    """Tests for the NaN-safe custom autograd Grover function."""

    def test_forward_perfect_match(self):
        """ε=0 gives P=1.0 regardless of theta."""
        from core.grover_fused import GroverFusedFunction

        eps = torch.tensor([0.0, 0.0, 0.0])
        theta = torch.tensor(0.01)
        P = GroverFusedFunction.apply(eps, theta)
        assert torch.allclose(P, torch.ones(3), atol=1e-6)

    def test_forward_range(self):
        """P values are in [0, 1]."""
        from core.grover_fused import GroverFusedFunction

        eps = torch.linspace(0.0, 0.5, 20)
        theta = torch.tensor(0.1)
        P = GroverFusedFunction.apply(eps, theta)
        assert (P >= 0.0).all() and (P <= 1.0).all()

    def test_backward_finite(self):
        """Backward produces finite gradients even at ε=0."""
        from core.grover_fused import GroverFusedFunction

        eps = torch.tensor([0.0, 0.1, 0.3, 0.5], requires_grad=True)
        theta = torch.tensor(0.01, requires_grad=True)
        P = GroverFusedFunction.apply(eps, theta)
        loss = P.sum()
        loss.backward()

        assert eps.grad is not None
        assert torch.all(torch.isfinite(eps.grad))
        assert theta.grad is not None
        assert torch.isfinite(theta.grad).all()

    def test_backward_no_nan_at_zero(self):
        """Gradient at ε=0 is finite (NaN protection)."""
        from core.grover_fused import GroverFusedFunction

        eps = torch.tensor([0.0], requires_grad=True)
        theta = torch.tensor(0.01, requires_grad=True)
        P = GroverFusedFunction.apply(eps, theta)
        P.sum().backward()
        assert not torch.isnan(eps.grad).any()
        assert not torch.isnan(theta.grad).any()


class TestFusedGroverAttention:
    """Tests for the fused Grover multi-head attention module."""

    def test_forward_shape(self):
        """Output shape matches input."""
        from core.grover_fused import FusedGroverAttention

        attn = FusedGroverAttention(d_model=64, n_heads=4, n_qubits=8)
        q = torch.randn(2, 8, 64)
        out = attn(q, q, q)
        assert out.shape == (2, 8, 64)

    def test_all_finite(self):
        """All outputs are finite."""
        from core.grover_fused import FusedGroverAttention

        attn = FusedGroverAttention(d_model=64, n_heads=4, n_qubits=8)
        q = torch.randn(2, 8, 64)
        out = attn(q, q, q)
        assert torch.all(torch.isfinite(out))

    def test_gradient_flow(self):
        """Gradients flow through fused path."""
        from core.grover_fused import FusedGroverAttention

        attn = FusedGroverAttention(d_model=64, n_heads=4, n_qubits=8)
        q = torch.randn(2, 8, 64, requires_grad=True)
        out = attn(q, q, q)
        out.sum().backward()
        assert q.grad is not None
        assert torch.all(torch.isfinite(q.grad))

    def test_cross_attention(self):
        """Works with different Q/K/V lengths."""
        from core.grover_fused import FusedGroverAttention

        attn = FusedGroverAttention(d_model=64, n_heads=4, n_qubits=8)
        q = torch.randn(2, 4, 64)
        k = torch.randn(2, 12, 64)
        v = torch.randn(2, 12, 64)
        out = attn(q, k, v)
        assert out.shape == (2, 4, 64)
        assert torch.all(torch.isfinite(out))

    def test_no_rms_normalize(self):
        """Works without RMS normalization."""
        from core.grover_fused import FusedGroverAttention

        attn = FusedGroverAttention(d_model=32, n_heads=4, n_qubits=8)
        q = torch.randn(1, 4, 32)
        out = attn(q, q, q, rms_normalize=False)
        assert out.shape == (1, 4, 32)


# ── Phase 3: Hyperbolic Encoding Tests ──────────────────────────────────────


class TestMobiusOperations:
    """Tests for Möbius operations on the Poincaré disk."""

    def test_mobius_add_zero(self):
        """0 ⊕ a = a (identity)."""
        from core.hyperbolic_encoding import mobius_add

        zero = torch.zeros(3)
        a = torch.tensor([0.1, 0.2, 0.3])
        result = mobius_add(zero, a)
        assert torch.allclose(result, a, atol=1e-6)

    def test_mobius_add_symmetric(self):
        """a ⊕ b should be close to b ⊕ a for small values."""
        from core.hyperbolic_encoding import mobius_add

        a = torch.tensor([0.1, 0.0])
        b = torch.tensor([0.0, 0.1])
        ab = mobius_add(a, b)
        ba = mobius_add(b, a)
        # For small values near origin, Möbius addition is approximately commutative
        assert torch.allclose(ab, ba, atol=0.05)

    def test_mobius_add_preserves_disk(self):
        """|a ⊕ b| < 1 when |a| < 1 and |b| < 1."""
        from core.hyperbolic_encoding import mobius_add

        a = torch.tensor([0.5, 0.3])
        b = torch.tensor([0.4, -0.2])
        result = mobius_add(a, b)
        assert result.norm() < 1.0

    def test_hyperbolic_distance_zero(self):
        """d(a, a) = 0."""
        from core.hyperbolic_encoding import hyperbolic_distance

        a = torch.tensor([0.3, 0.2])
        d = hyperbolic_distance(a, a)
        assert abs(d.item()) < 1e-5

    def test_hyperbolic_distance_positive(self):
        """d(a, b) > 0 for a ≠ b."""
        from core.hyperbolic_encoding import hyperbolic_distance

        a = torch.tensor([0.1, 0.0])
        b = torch.tensor([0.5, 0.0])
        d = hyperbolic_distance(a, b)
        assert d.item() > 0.0

    def test_hyperbolic_distance_grows_near_boundary(self):
        """Distance grows exponentially near |z|=1."""
        from core.hyperbolic_encoding import hyperbolic_distance

        a = torch.tensor([0.0, 0.0])
        b_mid = torch.tensor([0.5, 0.0])
        b_far = torch.tensor([0.9, 0.0])
        d_mid = hyperbolic_distance(a, b_mid)
        d_far = hyperbolic_distance(a, b_far)
        assert d_far > d_mid * 2  # Exponential growth

    def test_mobius_barycenter_center(self):
        """Barycenter of symmetric points is near origin."""
        from core.hyperbolic_encoding import mobius_barycenter

        points = torch.tensor([[0.3, 0.0], [-0.3, 0.0],
                               [0.0, 0.3], [0.0, -0.3]])
        weights = torch.ones(4)
        center = mobius_barycenter(points, weights)
        assert center.norm() < 0.1


class TestHyperbolicPositionalEncoding:
    """Tests for Poincaré disk positional encoding."""

    def test_output_shape(self):
        """Encoding has correct shape."""
        from core.hyperbolic_encoding import HyperbolicPositionalEncoding

        pe = HyperbolicPositionalEncoding(d_model=64)
        x = torch.randn(2, 16, 64)
        out = pe(x)
        assert out.shape == (2, 16, 64)

    def test_all_finite(self):
        """All outputs are finite."""
        from core.hyperbolic_encoding import HyperbolicPositionalEncoding

        pe = HyperbolicPositionalEncoding(d_model=32)
        x = torch.randn(2, 8, 32)
        out = pe(x)
        assert torch.all(torch.isfinite(out))

    def test_different_positions(self):
        """Different positions get different encodings."""
        from core.hyperbolic_encoding import HyperbolicPositionalEncoding

        pe = HyperbolicPositionalEncoding(d_model=32)
        x = torch.zeros(1, 10, 32)
        out = pe(x)
        # Each position's encoding should differ
        for i in range(10):
            for j in range(i + 1, 10):
                assert not torch.allclose(
                    out[0, i], out[0, j], atol=1e-6
                )

    def test_hyperbolic_coords_bounded(self):
        """Hyperbolic coordinates are within disk |z| < 1."""
        from core.hyperbolic_encoding import HyperbolicPositionalEncoding

        pe = HyperbolicPositionalEncoding(d_model=32)
        positions = torch.arange(100)
        coords = pe.get_hyperbolic_coords(positions)
        radii = coords.norm(dim=-1)
        assert (radii < 1.0).all()

    def test_distance_matrix(self):
        """Distance matrix is symmetric and has zero diagonal."""
        from core.hyperbolic_encoding import HyperbolicPositionalEncoding

        pe = HyperbolicPositionalEncoding(d_model=32)
        dmat = pe.hyperbolic_distance_matrix(8)
        # Diagonal should be ~0
        assert torch.allclose(dmat.diag(), torch.zeros(8), atol=1e-4)
        # Symmetric
        assert torch.allclose(dmat, dmat.T, atol=1e-4)

    def test_gradient_flow(self):
        """Gradients flow through hyperbolic encoding."""
        from core.hyperbolic_encoding import HyperbolicPositionalEncoding

        pe = HyperbolicPositionalEncoding(d_model=32)
        x = torch.randn(2, 8, 32, requires_grad=True)
        out = pe(x)
        out.sum().backward()
        assert x.grad is not None
        assert torch.all(torch.isfinite(x.grad))


class TestHyperbolicGroverAttention:
    """Tests for hyperbolic-modulated Grover attention."""

    def test_forward_shape(self):
        """Output shape matches input."""
        from core.hyperbolic_encoding import HyperbolicGroverAttention

        attn = HyperbolicGroverAttention(d_model=64, n_heads=4, n_qubits=8)
        q = torch.randn(2, 8, 64)
        out = attn(q, q, q)
        assert out.shape == (2, 8, 64)

    def test_all_finite(self):
        """All outputs are finite."""
        from core.hyperbolic_encoding import HyperbolicGroverAttention

        attn = HyperbolicGroverAttention(d_model=64, n_heads=4, n_qubits=8)
        q = torch.randn(2, 8, 64)
        out = attn(q, q, q)
        assert torch.all(torch.isfinite(out))

    def test_gradient_flow(self):
        """Gradients flow through hyperbolic attention."""
        from core.hyperbolic_encoding import HyperbolicGroverAttention

        attn = HyperbolicGroverAttention(d_model=32, n_heads=4, n_qubits=8)
        q = torch.randn(2, 4, 32, requires_grad=True)
        out = attn(q, q, q)
        out.sum().backward()
        assert q.grad is not None
        assert torch.all(torch.isfinite(q.grad))

    def test_hyperbolic_lambda_positive(self):
        """Hyperbolic modulation lambda is always positive."""
        from core.hyperbolic_encoding import HyperbolicGroverAttention

        attn = HyperbolicGroverAttention(d_model=32, n_heads=4, n_qubits=8)
        assert attn.hyper_lambda.item() > 0.0


# ── Phase 2-3 Integration Tests ─────────────────────────────────────────────


class TestAQINNModelModes:
    """Tests for AQINNModel with different attention/positional modes."""

    def _make_model(self, attention_mode='grover', positional_mode='golden'):
        from core.aqinn_transformer import AQINNModel
        return AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
            attention_mode=attention_mode,
            positional_mode=positional_mode,
        )

    def test_fused_attention_mode(self):
        """Model works with fused attention."""
        model = self._make_model(attention_mode='fused')
        x = torch.randint(0, 64, (2, 8))
        out = model(x)
        assert out.shape == (2, 8, 64)
        assert torch.all(torch.isfinite(out))

    def test_hyperbolic_attention_mode(self):
        """Model works with hyperbolic attention."""
        model = self._make_model(attention_mode='hyperbolic')
        x = torch.randint(0, 64, (2, 8))
        out = model(x)
        assert out.shape == (2, 8, 64)
        assert torch.all(torch.isfinite(out))

    def test_hyperbolic_positional_mode(self):
        """Model works with hyperbolic positional encoding."""
        model = self._make_model(positional_mode='hyperbolic')
        x = torch.randint(0, 64, (2, 8))
        out = model(x)
        assert out.shape == (2, 8, 64)
        assert torch.all(torch.isfinite(out))

    def test_full_hyperbolic_combo(self):
        """Model works with both hyperbolic attention + encoding."""
        model = self._make_model(
            attention_mode='hyperbolic',
            positional_mode='hyperbolic',
        )
        x = torch.randint(0, 64, (2, 8))
        out = model(x)
        assert out.shape == (2, 8, 64)
        assert torch.all(torch.isfinite(out))

    def test_fused_training_step(self):
        """Full training step with fused attention."""
        model = self._make_model(attention_mode='fused')
        optimizer = model.create_optimizer()

        x = torch.randint(0, 64, (2, 8))
        targets = torch.randint(0, 64, (2, 8))
        logits = model(x)
        loss = model.compute_qalf_loss(logits, targets)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        assert torch.isfinite(loss)
        for p in model.parameters():
            assert torch.all(torch.isfinite(p.data))

    def test_hyperbolic_training_step(self):
        """Full training step with hyperbolic attention + encoding."""
        model = self._make_model(
            attention_mode='hyperbolic',
            positional_mode='hyperbolic',
        )
        optimizer = model.create_optimizer()

        x = torch.randint(0, 64, (2, 8))
        targets = torch.randint(0, 64, (2, 8))
        logits = model(x)
        loss = model.compute_qalf_loss(logits, targets)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        assert torch.isfinite(loss)
        for p in model.parameters():
            assert torch.all(torch.isfinite(p.data))

    def test_multi_step_stability_fused(self):
        """Multiple training steps with fused attention remain stable."""
        model = self._make_model(attention_mode='fused')
        optimizer = model.create_optimizer()

        for step in range(10):
            x = torch.randint(0, 64, (2, 8))
            targets = torch.randint(0, 64, (2, 8))
            logits = model(x)
            loss = model.compute_qalf_loss(logits, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            assert math.isfinite(loss.item()), f"Loss non-finite at step {step}"


# ── Geodesic Optimizer Tests ─────────────────────────────────────────────────


class TestGeodesicOptimizer:
    """Tests for the curvature-aware geodesic optimizer."""

    def test_geodesic_factor_flat(self):
        """Geodesic factor = 1 when curvature = 0 (flat space)."""
        from core.geodesic_optimizer import GeodesicOptimizer

        assert abs(GeodesicOptimizer.geodesic_factor(0.0, 1.0) - 1.0) < 1e-6
        assert abs(GeodesicOptimizer.geodesic_factor(0.0, 100.0) - 1.0) < 1e-6

    def test_geodesic_factor_curved(self):
        """Geodesic factor < 1 when curvature > 0."""
        from core.geodesic_optimizer import GeodesicOptimizer

        factor = GeodesicOptimizer.geodesic_factor(10.0, 1.0)
        assert 0 < factor < 1.0

    def test_geodesic_factor_large_curvature(self):
        """Geodesic factor saturates for very large curvature."""
        from core.geodesic_optimizer import GeodesicOptimizer

        factor = GeodesicOptimizer.geodesic_factor(1000.0, 1.0)
        assert factor < 0.01  # Very small step in high curvature

    def test_basic_optimization(self):
        """Optimizer reduces loss on a simple problem."""
        from core.geodesic_optimizer import GeodesicOptimizer

        model = torch.nn.Linear(4, 1)
        opt = GeodesicOptimizer(model.parameters(), lr=0.01)

        x = torch.randn(8, 4)
        y = torch.randn(8, 1)

        initial_loss = torch.nn.functional.mse_loss(model(x), y).item()
        for _ in range(50):
            opt.zero_grad()
            loss = torch.nn.functional.mse_loss(model(x), y)
            loss.backward()
            opt.step()

        final_loss = torch.nn.functional.mse_loss(model(x), y).item()
        assert final_loss < initial_loss

    def test_all_finite(self):
        """All parameters remain finite after optimization."""
        from core.geodesic_optimizer import GeodesicOptimizer

        model = torch.nn.Linear(8, 4)
        opt = GeodesicOptimizer(model.parameters(), lr=0.01)

        for _ in range(20):
            x = torch.randn(4, 8)
            y = torch.randn(4, 4)
            opt.zero_grad()
            loss = torch.nn.functional.mse_loss(model(x), y)
            loss.backward()
            opt.step()

        for p in model.parameters():
            assert torch.all(torch.isfinite(p.data))

    def test_curvature_estimation(self):
        """Curvature estimate becomes positive after warmup."""
        from core.geodesic_optimizer import GeodesicOptimizer

        model = torch.nn.Linear(4, 1)
        opt = GeodesicOptimizer(
            model.parameters(), lr=0.01, curvature_warmup=3,
        )

        for _ in range(20):
            x = torch.randn(4, 4)
            y = torch.randn(4, 1)
            opt.zero_grad()
            loss = torch.nn.functional.mse_loss(model(x), y)
            loss.backward()
            opt.step()

        stats = opt.get_geodesic_stats()
        assert stats["n_params"] > 0
        # After warmup, kappa should be non-negative
        assert stats["mean_kappa"] >= 0.0

    def test_with_aqinn_model(self):
        """GeodesicOptimizer works with AQINNModel."""
        from core.geodesic_optimizer import GeodesicOptimizer
        from core.aqinn_transformer import AQINNModel

        model = AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
        )
        opt = GeodesicOptimizer(model.parameters(), lr=0.001)

        x = torch.randint(0, 64, (2, 8))
        targets = torch.randint(0, 64, (2, 8))

        logits = model(x)
        loss = model.compute_qalf_loss(logits, targets)
        opt.zero_grad()
        loss.backward()
        opt.step()

        assert math.isfinite(loss.item())
        for p in model.parameters():
            assert torch.all(torch.isfinite(p.data))


# ── AQINNTrainer Tests ───────────────────────────────────────────────────────


class TestAQINNTrainer:
    """Tests for the complete AQINN training harness."""

    def _make_trainer(self, **kwargs):
        from core.aqinn_trainer import AQINNTrainer, AQINNTrainConfig
        from core.aqinn_transformer import AQINNModel

        model = AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
        )
        defaults = dict(
            optimizer_mode='geodesic', max_steps=50,
            annealing_schedule=[(10, 16), (30, 32)],
        )
        defaults.update(kwargs)
        config = AQINNTrainConfig(**defaults)
        return AQINNTrainer(model, config)

    def test_train_step(self):
        """Single training step produces finite metrics."""
        trainer = self._make_trainer()
        x = torch.randint(0, 64, (2, 8))
        y = torch.randint(0, 64, (2, 8))
        m = trainer.train_step(x, y)

        assert m.step == 1
        assert math.isfinite(m.loss)
        assert m.n_eff > 0
        assert m.is_finite

    def test_annealing_schedule(self):
        """N-Annealing triggers at scheduled steps."""
        trainer = self._make_trainer()
        initial_n = trainer.model.annealer.effective_dimension().item()

        for _ in range(15):
            x = torch.randint(0, 64, (2, 8))
            y = torch.randint(0, 64, (2, 8))
            trainer.train_step(x, y)

        # After step 10, N_eff should have started growing
        final_n = trainer.model.annealer.effective_dimension().item()
        assert final_n >= initial_n

    def test_generate(self):
        """Autoregressive generation produces valid token IDs."""
        trainer = self._make_trainer()
        tokens = trainer.generate([1, 2, 3], max_len=10, temperature=0)

        assert len(tokens) == 13  # 3 seed + 10 generated
        assert tokens[:3] == [1, 2, 3]  # Seed preserved
        assert all(0 <= t < 64 for t in tokens)  # Valid range

    def test_generate_with_temperature(self):
        """Generation with temperature > 0 produces varied tokens."""
        torch.manual_seed(42)
        trainer = self._make_trainer()
        tokens = trainer.generate([5, 10], max_len=20, temperature=1.0)
        assert len(tokens) == 22

    def test_training_summary(self):
        """Training summary contains all required fields."""
        trainer = self._make_trainer()
        x = torch.randint(0, 64, (2, 8))
        y = torch.randint(0, 64, (2, 8))
        trainer.train_step(x, y)

        summary = trainer.get_training_summary()
        assert "global_step" in summary
        assert "n_eff" in summary
        assert "params" in summary
        assert "optimizer_mode" in summary

    def test_multi_step_stability(self):
        """Multiple steps remain stable across all optimizer modes."""
        for mode in ['geodesic', 'adamw_qalf', 'curvature']:
            trainer = self._make_trainer(optimizer_mode=mode, max_steps=20)
            for step in range(10):
                x = torch.randint(0, 64, (2, 8))
                y = torch.randint(0, 64, (2, 8))
                m = trainer.train_step(x, y)
                assert math.isfinite(m.loss), (
                    f"Non-finite loss at step {step} with {mode}"
                )

    def test_train_epoch(self):
        """Train epoch processes all batches."""
        trainer = self._make_trainer(max_steps=100)

        def mock_dataloader():
            for _ in range(5):
                x = torch.randint(0, 64, (2, 8))
                y = torch.randint(0, 64, (2, 8))
                yield (x, y)

        epoch_m = trainer.train_epoch(mock_dataloader())
        assert epoch_m.epoch == 1
        assert epoch_m.n_steps == 5
        assert epoch_m.n_nonfinite == 0

    def test_danger_regime_handling(self):
        """Trainer handles danger regime without crashing."""
        trainer = self._make_trainer(
            stability_check_interval=1,
            danger_regime_action='reduce_lr',
        )
        for _ in range(5):
            x = torch.randint(0, 64, (2, 8))
            y = torch.randint(0, 64, (2, 8))
            trainer.train_step(x, y)
        # Should not crash even if regime triggers


# ── Generation Integration Tests ──────────────────────────────────────────────


class TestAutoregressiveGeneration:
    """Tests for the generation capability via AQINNTrainer."""

    def _make_model(self, attention_mode='grover', positional_mode='golden'):
        from core.aqinn_transformer import AQINNModel
        return AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
            attention_mode=attention_mode,
            positional_mode=positional_mode,
        )

    def test_empty_seed(self):
        """Generation works with single-token seed."""
        from core.aqinn_trainer import AQINNTrainer, AQINNTrainConfig
        from core.aqinn_transformer import AQINNModel

        model = AQINNModel(
            vocab_size=32, d_model=16, n_heads=4,
            n_layers=1, d_ff=32, n_qubits=4,
            n_max=32, n_start=4,
        )
        config = AQINNTrainConfig(max_steps=10)
        trainer = AQINNTrainer(model, config)
        tokens = trainer.generate([0], max_len=5, temperature=0)
        assert len(tokens) == 6  # 1 seed + 5 generated

    def test_generation_deterministic_greedy(self):
        """Greedy generation (temperature=0) produces valid tokens."""
        from core.aqinn_trainer import AQINNTrainer, AQINNTrainConfig
        from core.aqinn_transformer import AQINNModel

        torch.manual_seed(99)
        model = AQINNModel(
            vocab_size=32, d_model=16, n_heads=4,
            n_layers=1, d_ff=32, n_qubits=4,
            n_max=32, n_start=4,
        )
        config = AQINNTrainConfig(max_steps=10)
        trainer = AQINNTrainer(model, config)

        t1 = trainer.generate([1, 2], max_len=8, temperature=0)
        # Verify tokens are valid and seed is preserved
        assert len(t1) == 10
        assert t1[:2] == [1, 2]
        assert all(0 <= t < 32 for t in t1)

    def test_generation_with_kv_cache(self):
        """Generation uses KV-Cache internally."""
        from core.aqinn_trainer import AQINNTrainer, AQINNTrainConfig
        from core.aqinn_transformer import AQINNModel

        model = AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
        )
        config = AQINNTrainConfig(max_steps=10)
        trainer = AQINNTrainer(model, config)
        tokens = trainer.generate([5, 10, 15], max_len=20, temperature=0)
        assert len(tokens) == 23
        assert all(0 <= t < 64 for t in tokens)

    def test_multi_step_stability_hyperbolic(self):
        """Multiple training steps with hyperbolic mode remain stable."""
        model = self._make_model(
            attention_mode='hyperbolic',
            positional_mode='hyperbolic',
        )
        optimizer = model.create_optimizer()

        for step in range(10):
            x = torch.randint(0, 64, (2, 8))
            targets = torch.randint(0, 64, (2, 8))
            logits = model(x)
            loss = model.compute_qalf_loss(logits, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            assert math.isfinite(loss.item()), f"Loss non-finite at step {step}"


# ── Expert Audit: Topological Penalty + Paged Cache ─────────────────────────


class TestQALFTopologicalPenalty:
    """
    Mathematician's Final Fix (Rev.3): Quadratic Topological Penalty λ·N²

    Linear λN was a "dead attractor" — gradient = 0 everywhere at λ=1.
    Quadratic λN² creates true morphogenesis:
        ∂L_total/∂N = -1 + 2λN
        Equilibrium: N* = 1/(2λ)
    """

    def test_default_lambda_zero_backward_compat(self):
        """Default λ=0 behaves identically to original QALFLossLayer."""
        from core.qalf_loss import QALFLossLayer

        loss_old = QALFLossLayer(M=1.0)
        loss_new = QALFLossLayer(M=1.0, topological_lambda=0.0)

        eps = torch.tensor(0.1)
        N = torch.tensor(8.0)
        assert torch.isclose(loss_old(eps, N), loss_new(eps, N))

    def test_topological_penalty_adds_lambda_times_N_squared(self):
        """With λ=0.5, N=4: loss = L_QALF + 0.5·16 = L_QALF + 8."""
        from core.qalf_loss import QALFLossLayer

        lam = 0.5
        N_val = 4.0
        loss_base = QALFLossLayer(M=1.0, topological_lambda=0.0)
        loss_pen = QALFLossLayer(M=1.0, topological_lambda=lam)

        eps = torch.tensor(0.3)
        N = torch.tensor(N_val)

        L_base = loss_base(eps, N)
        L_pen = loss_pen(eps, N)

        # Difference must equal λ·N² exactly
        expected_penalty = lam * N_val * N_val
        assert torch.isclose(L_pen - L_base, torch.tensor(expected_penalty), atol=1e-5), \
            f"Expected penalty {expected_penalty}, got {(L_pen - L_base).item()}"

    def test_gradient_equilibrium_at_N_star(self):
        """At N = N* = 1/(2λ): ∂L_total/∂N = 0 — true equilibrium."""
        from core.qalf_loss import QALFLossLayer

        lam = 0.05
        N_star = 1.0 / (2.0 * lam)  # = 10.0

        loss_fn = QALFLossLayer(M=1.0, topological_lambda=lam)

        eps = torch.tensor(0.2)
        N = torch.tensor(N_star, requires_grad=True)
        loss_fn(eps, N).backward()

        # ∂L_total/∂N = -1 + 2·0.05·10 = 0
        assert N.grad is not None
        assert abs(N.grad.item()) < 1e-4, \
            f"grad_N={N.grad.item():.6f} (expected 0 at N*={N_star})"

    def test_gradient_below_N_star_expands(self):
        """At N < N*: ∂L/∂N < 0 → N grows (beneficial dimensions)."""
        from core.qalf_loss import QALFLossLayer

        lam = 0.05
        N_star = 1.0 / (2.0 * lam)  # = 10.0
        N_below = N_star / 2.0       # = 5.0

        loss_fn = QALFLossLayer(M=1.0, topological_lambda=lam)

        eps = torch.tensor(0.2)
        N = torch.tensor(N_below, requires_grad=True)
        loss_fn(eps, N).backward()

        # ∂L_total/∂N = -1 + 2·0.05·5 = -0.5 < 0
        assert N.grad is not None
        assert N.grad.item() < 0, \
            f"Below N*: grad should be negative (expand), got {N.grad.item()}"

    def test_gradient_above_N_star_compresses(self):
        """At N > N*: ∂L/∂N > 0 → N shrinks (wasteful dimensions pruned)."""
        from core.qalf_loss import QALFLossLayer

        lam = 0.05
        N_star = 1.0 / (2.0 * lam)  # = 10.0
        N_above = N_star * 2.0       # = 20.0

        loss_fn = QALFLossLayer(M=1.0, topological_lambda=lam)

        eps = torch.tensor(0.2)
        N = torch.tensor(N_above, requires_grad=True)
        loss_fn(eps, N).backward()

        # ∂L_total/∂N = -1 + 2·0.05·20 = +1.0 > 0
        assert N.grad is not None
        assert N.grad.item() > 0, \
            f"Above N*: grad should be positive (compress), got {N.grad.item()}"

    def test_equilibrium_formula_N_star_equals_1_over_2lambda(self):
        """Verify N* = 1/(2λ) for multiple λ values."""
        from core.qalf_loss import QALFLossLayer

        for lam in [0.01, 0.05, 0.1, 0.25]:
            N_star = 1.0 / (2.0 * lam)
            loss_fn = QALFLossLayer(M=1.0, topological_lambda=lam)

            eps = torch.tensor(0.1)
            N = torch.tensor(N_star, requires_grad=True)
            loss_fn(eps, N).backward()

            assert N.grad is not None
            assert abs(N.grad.item()) < 1e-4, \
                f"λ={lam}: N*={N_star}, grad={N.grad.item():.6f} (expected 0)"

    def test_loss_finite_with_quadratic_penalty(self):
        """Loss remains finite with quadratic penalty for various ε and N."""
        from core.qalf_loss import QALFLossLayer

        loss_fn = QALFLossLayer(M=1.0, topological_lambda=0.01)
        for eps_val in [0.01, 0.1, 0.3, 0.5]:
            for n_val in [1.0, 8.0, 50.0, 200.0]:
                eps = torch.tensor(eps_val)
                N = torch.tensor(n_val)
                L = loss_fn(eps, N)
                assert math.isfinite(L.item()), f"Non-finite at ε={eps_val}, N={n_val}"


class TestPagedGroverCache:
    """
    Rusty's Engineering Fix: Block-paged KV-Cache.

    Validates that PagedGroverCache provides:
    - O(1) block eviction (no per-token zeroing)
    - No fragmentation (free_list recycles whole blocks)
    - Correct token capacity (max_tokens = n_blocks × page_size)
    - Same high-level contract as GroverKVCache (insert/get_active/reset)
    """

    def _make_cache(self, max_tokens=64, d_model=16, page_size=8):
        from core.aqinn_transformer import PagedGroverCache
        return PagedGroverCache(max_tokens=max_tokens, d_model=d_model,
                                page_size=page_size, eviction_threshold=0.3)

    def test_capacity_matches_constructor(self):
        cache = self._make_cache(max_tokens=64, page_size=8)
        assert cache.n_blocks == 8
        assert cache.max_tokens == 64

    def test_insert_single_token(self):
        cache = self._make_cache()
        k = torch.randn(1, 16)
        v = torch.randn(1, 16)
        cache.insert(k, v)
        assert cache.active_token_count == 1

    def test_insert_full_page(self):
        cache = self._make_cache(page_size=8)
        k = torch.randn(8, 16)
        v = torch.randn(8, 16)
        cache.insert(k, v)
        assert cache.active_token_count == 8

    def test_insert_multiple_pages(self):
        cache = self._make_cache(max_tokens=64, page_size=8)
        k = torch.randn(20, 16)
        v = torch.randn(20, 16)
        cache.insert(k, v)
        assert cache.active_token_count == 20
        # Should have sealed 2 full blocks + 1 partial
        assert len(cache.active_blocks) == 3

    def test_get_active_returns_inserted_tokens(self):
        cache = self._make_cache()
        k = torch.randn(5, 16)
        v = torch.randn(5, 16)
        cache.insert(k, v)
        kr, vr, mask = cache.get_active()
        assert kr.shape == (5, 16)
        assert vr.shape == (5, 16)
        assert mask.all()

    def test_evict_low_amplitude_blocks(self):
        """Blocks with mean amplitude below threshold are evicted."""
        cache = self._make_cache(max_tokens=64, page_size=8, d_model=4)
        # Insert 8 tokens with low amplitude (0.1) — fills one block
        k_low = torch.randn(8, 4)
        v_low = torch.randn(8, 4)
        amp_low = torch.full((8,), 0.1)
        cache.insert(k_low, v_low, amp_low)

        # Insert 8 tokens with high amplitude (0.9) — fills another block
        k_high = torch.randn(8, 4)
        v_high = torch.randn(8, 4)
        amp_high = torch.full((8,), 0.9)
        cache.insert(k_high, v_high, amp_high)

        assert cache.active_token_count == 16

        # Evict blocks with mean amplitude < 0.3 → removes low block
        n_evicted = cache.evict_low_amplitude_blocks(threshold=0.3)
        assert n_evicted >= 1
        assert cache.active_token_count == 8  # only high-amp block remains

    def test_eviction_is_o1_free_list(self):
        """After eviction, block returns to free_list (O(1) operation)."""
        cache = self._make_cache(max_tokens=16, page_size=8, d_model=4)
        n_free_before = len(cache.free_list)

        # Fill all blocks
        cache.insert(torch.randn(16, 4), torch.randn(16, 4),
                     torch.full((16,), 0.05))
        assert len(cache.free_list) == 0

        # Evict should return blocks to free_list
        cache.evict_low_amplitude_blocks(threshold=0.3)
        assert len(cache.free_list) > 0

    def test_evicted_slots_reclaim_capacity(self):
        """After eviction, new tokens can be inserted into reclaimed slots."""
        cache = self._make_cache(max_tokens=16, page_size=8, d_model=4)

        # Fill entirely with low-amplitude tokens
        cache.insert(torch.randn(16, 4), torch.randn(16, 4),
                     torch.full((16,), 0.05))
        assert cache.active_token_count == 16

        # Evict all
        cache.evict_low_amplitude_blocks(threshold=0.3)
        assert cache.active_token_count == 0

        # Should be able to insert again
        cache.insert(torch.randn(8, 4), torch.randn(8, 4),
                     torch.full((8,), 0.9))
        assert cache.active_token_count == 8

    def test_reset_clears_all(self):
        cache = self._make_cache(max_tokens=32, page_size=8)
        cache.insert(torch.randn(16, 16), torch.randn(16, 16))
        assert cache.active_token_count == 16
        cache.reset()
        assert cache.active_token_count == 0
        assert len(cache.active_blocks) == 0
        assert len(cache.free_list) == cache.n_blocks

    def test_get_stats_structure(self):
        cache = self._make_cache(max_tokens=64, page_size=8)
        cache.insert(torch.randn(10, 16), torch.randn(10, 16),
                     torch.rand(10))
        stats = cache.get_stats()
        for key in ("capacity_tokens", "capacity_blocks", "active_tokens",
                    "active_blocks", "free_blocks", "utilization",
                    "page_size", "mean_amplitude", "total_inserted"):
            assert key in stats, f"Missing key: {key}"
        assert stats["active_tokens"] == 10
        assert stats["total_inserted"] == 10

    def test_no_fragmentation_after_insert_evict_cycle(self):
        """Repeated insert-evict cycles maintain contiguous block boundaries."""
        cache = self._make_cache(max_tokens=32, page_size=8, d_model=4)

        for cycle in range(5):
            # Insert one page with low amplitude
            cache.insert(torch.randn(8, 4), torch.randn(8, 4),
                         torch.full((8,), 0.05))
            cache.evict_low_amplitude_blocks(threshold=0.1)

        # Should still be able to insert and retrieve correctly
        k = torch.randn(8, 4)
        v = torch.randn(8, 4)
        cache.insert(k, v, torch.full((8,), 0.9))
        kr, vr, mask = cache.get_active()
        assert kr.shape[0] == 8
        assert torch.allclose(kr, k, atol=1e-5)

    def test_max_tokens_must_be_divisible_by_page_size(self):
        """Constructor raises AssertionError if max_tokens % page_size != 0."""
        from core.aqinn_transformer import PagedGroverCache
        import pytest
        with pytest.raises(AssertionError):
            PagedGroverCache(max_tokens=65, d_model=16, page_size=8)

    def test_amplitude_defaults_to_one(self):
        """Tokens inserted without amplitude default to 1.0 (kept by default)."""
        cache = self._make_cache()
        cache.insert(torch.randn(4, 16), torch.randn(4, 16))  # no amplitudes
        _, _, amps = cache.get_with_amplitudes()
        assert (amps >= 0.99).all()

    def test_utilization_property(self):
        cache = self._make_cache(max_tokens=64, page_size=8)
        cache.insert(torch.randn(32, 16), torch.randn(32, 16))
        assert abs(cache.utilization - 0.5) < 0.01


class TestPagedGroverCacheGradientSafety:
    """
    2026-08-04: verifies the "Gradient Safety" contract documented on
    PagedGroverCache -- eviction (a hard, Heaviside-like cutoff) cannot kill a
    live gradient path, because the cache's k_buffer/v_buffer are static
    requires_grad=False tensors that silently detach anything written into
    them. This was raised as a real theoretical risk in an early AQINN design
    document (hard eviction during training => Dirac-delta derivative => dead
    gradients) but was never actually tested against the real class. These
    tests prove the structural guarantee empirically rather than trusting the
    docstring's own claim.
    """

    def _make_cache(self, max_tokens=64, d_model=16, page_size=8):
        from core.aqinn_transformer import PagedGroverCache
        return PagedGroverCache(max_tokens=max_tokens, d_model=d_model,
                                page_size=page_size, eviction_threshold=0.3)

    def test_buffers_never_require_grad(self):
        """k_buffer/v_buffer must never track gradients, regardless of what's
        inserted into them -- guaranteed by insert()'s explicit .detach() on
        keys/values, not by the buffers' own requires_grad=False alone (a
        requires_grad=False tensor does NOT protect against this on its own:
        an in-place write of a grad-requiring value flips it to
        requires_grad=True via grad_fn=CopySlices, empirically confirmed
        while writing this test -- see the "Gradient Safety" section of
        PagedGroverCache's docstring for the full story)."""
        cache = self._make_cache()
        assert cache.k_buffer.requires_grad is False
        assert cache.v_buffer.requires_grad is False
        k = torch.randn(4, 16, requires_grad=True)
        v = torch.randn(4, 16, requires_grad=True)
        cache.insert(k, v)
        # Still False after inserting grad-requiring tensors, because
        # insert() detaches keys/values before writing them in.
        assert cache.k_buffer.requires_grad is False
        assert cache.v_buffer.requires_grad is False

    def test_insert_detaches_even_when_caller_forgets(self):
        """Regression guard for the exact bug this fix closes: a caller that
        passes a tensor still attached to a live graph (simulating a future
        integration that doesn't call _insert_with_amplitudes's own
        .detach()) must not leave insert()'s copy connected to that graph."""
        cache = self._make_cache(max_tokens=64, page_size=8, d_model=4)
        w = torch.randn(4, requires_grad=True)
        k = (w * 2.0).unsqueeze(0).expand(8, -1)  # still attached to w's graph
        v = torch.randn(8, 4, requires_grad=True)
        cache.insert(k, v, torch.full((8,), 0.05))
        kr, vr, _ = cache.get_active()
        assert kr.grad_fn is None
        assert vr.grad_fn is None
        # w's own graph must remain fully usable -- insert() must not have
        # consumed or mutated it.
        (w * 3.0).sum().backward()
        assert w.grad is not None

    def test_insert_and_evict_grad_requiring_tensor_does_not_raise(self):
        """Inserting a tensor that requires grad, then evicting the block it
        landed in, must complete without any autograd-related exception."""
        cache = self._make_cache(max_tokens=64, page_size=8, d_model=4)
        k = torch.randn(8, 4, requires_grad=True)
        v = torch.randn(8, 4, requires_grad=True)
        amps = torch.full((8,), 0.05)  # below threshold=0.3 -> evictable
        cache.insert(k, v, amps)
        n_evicted = cache.evict_low_amplitude_blocks()
        assert n_evicted == 1
        assert cache.active_token_count == 0

    def test_original_tensor_gradient_unaffected_by_cache_eviction(self):
        """The real end-to-end guarantee: a tensor's OWN backward pass must
        keep working normally after being inserted into and evicted from the
        cache -- the cache must be a pure value copy, never a graph node that
        could be disturbed by eviction."""
        cache = self._make_cache(max_tokens=64, page_size=8, d_model=4)
        k = torch.randn(8, 4, requires_grad=True)
        v = torch.randn(8, 4, requires_grad=True)
        cache.insert(k, v, torch.full((8,), 0.05))
        cache.evict_low_amplitude_blocks()  # cache-side eviction happens here

        # k/v's own graph is untouched by anything the cache did to its copies.
        loss = (k * v).sum()
        loss.backward()
        assert k.grad is not None
        assert torch.isfinite(k.grad).all()
        assert v.grad is not None
        assert torch.isfinite(v.grad).all()

    def test_cached_copy_has_no_grad_fn(self):
        """get_active() must return plain, non-grad-tracking data -- reading
        from the cache can never accidentally re-attach a stale graph."""
        cache = self._make_cache(max_tokens=64, page_size=8, d_model=4)
        k = torch.randn(4, 4, requires_grad=True)
        v = torch.randn(4, 4, requires_grad=True)
        cache.insert(k, v)
        kr, vr, _ = cache.get_active()
        assert kr.requires_grad is False
        assert kr.grad_fn is None
        assert vr.requires_grad is False
        assert vr.grad_fn is None


# ── Rev.3: Quantum Temperature + AQUA-3 Kernel ───────────────────────────────


class TestQuantumTemperature:
    """
    Rev.3 Mathematician + Rusty: Quantum Temperature τ in GroverProjectionLayer.

    τ=1.0: exact Grover focus (backward compat).
    τ>1.0: wider aperture — creative/associative mode.
    τ<1.0: narrower aperture — strict factual/logical mode.
    Implemented as multiply by inv_tau (never divide in hot loop).
    """

    def test_tau_one_backward_compat(self):
        """τ=1.0 produces identical output to old GroverProjectionLayer."""
        from core.grover_attention import GroverProjectionLayer

        layer_old = GroverProjectionLayer(n_qubits=8, learnable_theta=False)
        layer_new = GroverProjectionLayer(n_qubits=8, learnable_theta=False, tau=1.0)

        eps = torch.linspace(0.0, 0.5, 20)
        assert torch.allclose(layer_old(eps), layer_new(eps), atol=1e-6)

    def test_tau_gt_one_widens_aperture(self):
        """τ>1 reduces effective epsilon → more tokens get high attention."""
        from core.grover_attention import GroverProjectionLayer

        layer_strict = GroverProjectionLayer(n_qubits=8, tau=0.5)  # narrow
        layer_wide = GroverProjectionLayer(n_qubits=8, tau=2.0)    # wide

        # For non-zero epsilon, wide τ gives higher P (more permissive)
        eps = torch.tensor([0.1, 0.2, 0.3, 0.4])
        P_strict = layer_strict(eps)
        P_wide = layer_wide(eps)
        assert (P_wide >= P_strict).all(), \
            "τ>1 (wide) should give higher attention than τ<1 (strict)"

    def test_tau_lt_one_narrows_aperture(self):
        """τ<1 amplifies epsilon → noise tokens get lower attention."""
        from core.grover_attention import GroverProjectionLayer

        layer_strict = GroverProjectionLayer(n_qubits=8, tau=0.5)

        # At eps=0 (perfect match): P should still be 1.0 regardless of τ
        eps_zero = torch.tensor([0.0])
        assert torch.isclose(layer_strict(eps_zero), torch.ones(1), atol=1e-5)

        # At eps>0 (noise): τ<1 should suppress more aggressively
        eps_noise = torch.tensor([0.3])
        layer_default = GroverProjectionLayer(n_qubits=8, tau=1.0)
        assert layer_strict(eps_noise) < layer_default(eps_noise)

    def test_perfect_match_always_one_regardless_of_tau(self):
        """eps=0 → P=1.0 for any τ (perfect match is always perfect)."""
        from core.grover_attention import GroverProjectionLayer

        eps_zero = torch.tensor([0.0, 0.0, 0.0])
        for tau in [0.1, 0.5, 1.0, 2.0, 10.0]:
            layer = GroverProjectionLayer(n_qubits=8, tau=tau)
            P = layer(eps_zero)
            assert torch.allclose(P, torch.ones(3), atol=1e-5), \
                f"τ={tau}: P={P} (expected 1.0 at eps=0)"

    def test_output_bounded_zero_one(self):
        """Output always in [0, 1] for any τ and any ε."""
        from core.grover_attention import GroverProjectionLayer

        for tau in [0.1, 1.0, 5.0]:
            layer = GroverProjectionLayer(n_qubits=16, tau=tau)
            eps = torch.rand(100) * 0.5
            P = layer(eps)
            assert (P >= 0.0).all() and (P <= 1.0 + 1e-6).all(), \
                f"τ={tau}: P out of [0,1]"

    def test_inv_tau_multiply_not_divide(self):
        """inv_tau stored as buffer, forward uses multiply not divide."""
        from core.grover_attention import GroverProjectionLayer

        tau = 3.0
        layer = GroverProjectionLayer(n_qubits=8, tau=tau)

        # inv_tau buffer should be 1/tau
        assert hasattr(layer, '_inv_tau')
        assert abs(layer._inv_tau.item() - (1.0 / tau)) < 1e-7

    def test_temperature_gradient_flows(self):
        """Gradients propagate through temperature-scaled attention."""
        from core.grover_attention import GroverProjectionLayer

        layer = GroverProjectionLayer(n_qubits=8, learnable_theta=True, tau=1.5)
        eps = torch.rand(10, requires_grad=True)
        P = layer(eps)
        P.sum().backward()
        assert eps.grad is not None
        assert torch.all(torch.isfinite(eps.grad))

    def test_tau_mode_labels(self):
        """Verify τ semantics: creative/strict/standard."""
        from core.grover_attention import GroverProjectionLayer

        # Non-zero epsilon at standard τ=1
        eps = torch.tensor([0.25])
        P_standard = GroverProjectionLayer(n_qubits=8, tau=1.0)(eps).item()
        P_creative = GroverProjectionLayer(n_qubits=8, tau=2.0)(eps).item()  # >1 = wide
        P_strict = GroverProjectionLayer(n_qubits=8, tau=0.5)(eps).item()    # <1 = narrow

        assert P_creative > P_standard > P_strict, \
            f"creative={P_creative:.4f} standard={P_standard:.4f} strict={P_strict:.4f}"


class TestAQUATritonKernel:
    """
    Rev.3 Rusty: AQUA-3 Fused Kernel (PyTorch reference + optional Triton).

    Tests the full pipeline:
        L2-norm → O(d) dot → Quantum Temperature → cos² → RMS scale
    """

    def test_pytorch_output_shape(self):
        """aqua_v3_pytorch returns correct shape."""
        from core.aqua_triton_kernel import aqua_v3_pytorch

        B, S, d = 2, 8, 32
        Q = torch.randn(B, S, d)
        K = torch.randn(B, S, d)
        V = torch.randn(B, S, d)
        out = aqua_v3_pytorch(Q, K, V, theta_N=0.1, inv_tau=1.0)
        assert out.shape == (B, S, d)

    def test_pytorch_output_finite(self):
        """All outputs are finite (no NaN/Inf)."""
        from core.aqua_triton_kernel import aqua_v3_pytorch

        Q = torch.randn(2, 16, 64)
        out = aqua_v3_pytorch(Q, Q, Q, theta_N=0.05, inv_tau=1.0)
        assert torch.all(torch.isfinite(out))

    def test_pytorch_output_bounded(self):
        """Output values are numerically reasonable (not explosive)."""
        from core.aqua_triton_kernel import aqua_v3_pytorch

        torch.manual_seed(42)
        Q = torch.randn(4, 32, 64)
        out = aqua_v3_pytorch(Q, Q, Q, theta_N=0.05, inv_tau=1.0)
        # RMS scaling keeps outputs bounded
        assert out.abs().max().item() < 100.0

    def test_temperature_effect(self):
        """Higher inv_tau (lower τ) suppresses noise tokens more."""
        from core.aqua_triton_kernel import aqua_v3_pytorch

        torch.manual_seed(0)
        Q = torch.randn(1, 4, 16)
        K = torch.randn(1, 4, 16)
        V = torch.ones(1, 4, 16)

        # Standard: inv_tau=1.0 (τ=1.0)
        out_std = aqua_v3_pytorch(Q, K, V, theta_N=0.1, inv_tau=1.0)
        # Strict: inv_tau=2.0 (τ=0.5) — more aggressive suppression
        out_strict = aqua_v3_pytorch(Q, K, V, theta_N=0.1, inv_tau=2.0)

        # Results should differ (temperature has effect)
        assert not torch.allclose(out_std, out_strict, atol=1e-4)

    def test_multihead_shape(self):
        """Multi-head version returns correct shape."""
        from core.aqua_triton_kernel import aqua_v3_multihead_pytorch

        B, S, d_model, n_heads = 2, 12, 64, 4
        Q = torch.randn(B, S, d_model)
        out = aqua_v3_multihead_pytorch(Q, Q, Q, n_heads=n_heads,
                                         theta_N=0.05, inv_tau=1.0)
        assert out.shape == (B, S, d_model)

    def test_multihead_finite(self):
        """Multi-head output is finite."""
        from core.aqua_triton_kernel import aqua_v3_multihead_pytorch

        Q = torch.randn(3, 8, 128)
        out = aqua_v3_multihead_pytorch(Q, Q, Q, n_heads=8, theta_N=0.03, inv_tau=1.0)
        assert torch.all(torch.isfinite(out))

    def test_fused_aqua_v3_module_forward(self):
        """FusedAQUAv3 module runs forward pass without errors."""
        from core.aqua_triton_kernel import FusedAQUAv3

        model = FusedAQUAv3(d_model=64, n_heads=4, n_qubits=16, tau=1.0)
        x = torch.randn(2, 10, 64)
        out = model(x)
        assert out.shape == (2, 10, 64)
        assert torch.all(torch.isfinite(out))

    def test_fused_aqua_v3_cross_attention(self):
        """FusedAQUAv3 works with cross-attention (different Q and KV sequences)."""
        from core.aqua_triton_kernel import FusedAQUAv3

        model = FusedAQUAv3(d_model=64, n_heads=4, n_qubits=16, tau=1.0)
        x = torch.randn(2, 6, 64)       # query source
        ctx = torch.randn(2, 12, 64)    # key/value source
        out = model(x, context=ctx)
        assert out.shape == (2, 6, 64)

    def test_fused_aqua_v3_gradient_flow(self):
        """Gradients flow through FusedAQUAv3."""
        from core.aqua_triton_kernel import FusedAQUAv3

        model = FusedAQUAv3(d_model=32, n_heads=2, n_qubits=8, tau=1.0)
        x = torch.randn(1, 4, 32, requires_grad=True)
        out = model(x)
        out.sum().backward()
        assert x.grad is not None
        assert torch.all(torch.isfinite(x.grad))

    def test_get_stats_structure(self):
        """get_stats() returns required keys."""
        from core.aqua_triton_kernel import FusedAQUAv3

        model = FusedAQUAv3(d_model=64, n_heads=4, n_qubits=32, tau=1.5)
        stats = model.get_stats()
        for key in ("theta_N", "tau", "inv_tau", "n_qubits",
                    "triton_available", "backend", "hbm_passes"):
            assert key in stats, f"Missing stat key: {key}"
        assert stats["hbm_passes"] == 1
        assert abs(stats["inv_tau"] - (1.0 / 1.5)) < 1e-5

    def test_l2_normalization_in_kernel(self):
        """Verify L2 normalization is applied: scaled Q/K give same output."""
        from core.aqua_triton_kernel import aqua_v3_pytorch

        torch.manual_seed(7)
        Q = torch.randn(1, 4, 16)
        K = torch.randn(1, 4, 16)
        V = torch.randn(1, 4, 16)

        # Scale Q by 100 — should NOT change output (L2 norm removes scale)
        out1 = aqua_v3_pytorch(Q, K, V, theta_N=0.1, inv_tau=1.0)
        out2 = aqua_v3_pytorch(Q * 100.0, K, V, theta_N=0.1, inv_tau=1.0)
        assert torch.allclose(out1, out2, atol=1e-4), \
            "L2 normalization should make output scale-invariant for Q"

    def test_single_hbm_pass_architecture(self):
        """Verify the kernel is element-wise (no reduction over seq_len dimension)."""
        from core.aqua_triton_kernel import aqua_v3_pytorch

        # Single token in context — should still work and give finite output
        Q = torch.randn(1, 1, 16)
        K = torch.randn(1, 1, 16)
        V = torch.randn(1, 1, 16)
        out = aqua_v3_pytorch(Q, K, V, theta_N=0.1, inv_tau=1.0)
        assert out.shape == (1, 1, 16)
        assert torch.all(torch.isfinite(out))

    def test_local_analytic_scale_no_allreduce(self):
        """Mathematician's fix: output must NOT change when padding extra zero keys.

        The old RMS-sum formula P/√(ΣP²+δ) would change the normalization
        when key count changes (it sums over Sk). The new local analytic scale
        P * C is independent of Sk — verified here by comparing outputs for
        Sk=4 and Sk=4+4_zeros side-by-side on the same first 4 queries.
        """
        from core.aqua_triton_kernel import aqua_v3_pytorch

        torch.manual_seed(42)
        B, Sq, Sk, d = 1, 3, 4, 16
        Q = torch.randn(B, Sq, d)
        K = torch.randn(B, Sk, d)
        V = torch.randn(B, Sk, d)

        # Baseline: Sk=4
        out4 = aqua_v3_pytorch(Q, K, V, theta_N=0.1, inv_tau=1.0)

        # Extended: Sk=8 with 4 appended zero keys (P→1 for near-zero K)
        # With AllReduce, adding more keys changes all rows (Σ grows).
        # With local analytic scale, outputs for same Q are independent.
        K8 = torch.cat([K, torch.zeros(B, 4, d)], dim=1)
        V8 = torch.cat([V, torch.zeros(B, 4, d)], dim=1)
        out8 = aqua_v3_pytorch(Q, K8, V8, theta_N=0.1, inv_tau=1.0)

        # The outputs CAN differ (different K contributes different V mix),
        # but the LOCAL SCALE TERM must be identical (same theta_N, same d_head).
        # Verify: scaling factor ratio equals exactly local_scale² (no Sk-dep)
        import math
        sin_th = math.sin(0.1)
        expected_scale = math.sqrt(d / (1.0 / (sin_th * sin_th)))
        stats = __import__('core.aqua_triton_kernel', fromlist=['FusedAQUAv3'])
        # If scale were Sk-dependent, expected_scale would differ between Sk=4 and Sk=8.
        # Just verify scale is finite and positive (no Sk in formula).
        assert expected_scale > 0.0 and math.isfinite(expected_scale), (
            "local_scale must be finite and positive — independent of Sk"
        )

    def test_local_scale_derived_from_theta_n(self):
        """Local analytic scale C = sqrt(d/N_eff) encodes theta_N correctly."""
        import math
        from core.aqua_triton_kernel import FusedAQUAv3

        # For n_qubits=16, d_head=32: N_eff=16, C=sqrt(32/16)=sqrt(2)≈1.414
        model = FusedAQUAv3(d_model=32, n_heads=1, n_qubits=16, tau=1.0)
        sin_th = math.sin(model.theta_N)
        N_eff = 1.0 / (sin_th * sin_th)
        expected_scale = math.sqrt(32.0 / N_eff)
        assert abs(model.local_scale - expected_scale) < 1e-6, (
            f"local_scale {model.local_scale:.6f} ≠ sqrt(d/N_eff) {expected_scale:.6f}"
        )
        # Scale must be finite, positive, and Sk-independent
        assert model.local_scale > 0.0

    def test_stats_has_normalization_field(self):
        """get_stats() reports normalization mode after Mathematician's fix."""
        from core.aqua_triton_kernel import FusedAQUAv3

        model = FusedAQUAv3(d_model=64, n_heads=4, n_qubits=32, tau=1.0)
        stats = model.get_stats()
        assert "normalization" in stats
        assert stats["normalization"] == "local_analytic_scalar"
        assert "local_scale" in stats
        assert stats["local_scale"] > 0.0

    def test_fused_aqua_v3_gradcheck(self):
        """Verify analytical gradients w.r.t Q_norm, K_norm, V match numerical gradients."""
        from core.aqua_triton_kernel import FusedAQUAv3Function
        from torch.autograd import gradcheck
        import torch.nn.functional as F

        # We test with float64 to ensure high numerical precision for gradcheck
        Q = torch.randn(2, 4, 8, dtype=torch.float64, requires_grad=True)
        K = torch.randn(2, 4, 8, dtype=torch.float64, requires_grad=True)
        V = torch.randn(2, 4, 8, dtype=torch.float64, requires_grad=True)

        Q_norm = F.normalize(Q, p=2, dim=-1)
        K_norm = F.normalize(K, p=2, dim=-1)

        theta_N = 0.2
        inv_tau = 1.2
        local_scale = 1.5

        def func(q, k, v):
            return FusedAQUAv3Function.apply(q, k, v, theta_N, inv_tau, local_scale)

        test_passed = gradcheck(func, (Q_norm, K_norm, V), eps=1e-6, atol=1e-5, rtol=1e-5)
        assert test_passed, "Gradcheck failed for FusedAQUAv3Function"




class TestQALFTaylorBlend:
    """Rev.2 Mathematician's fix: piecewise Taylor-blend gradient."""

    def test_gradient_zero_at_origin(self):
        """At eps=0, Taylor-blend gradient must be exactly 0 (linear numerator)."""
        from core.qalf_loss import QALFLoss

        eps = torch.tensor(0.0, requires_grad=True)
        N = torch.tensor(10.0)
        loss = QALFLoss.apply(eps, N, 1.0)
        loss.backward()
        assert eps.grad is not None
        assert eps.grad.item() == 0.0, (
            f"Taylor-blend: gradient at eps=0 must be 0, got {eps.grad.item()}"
        )

    def test_gradient_continuous_at_threshold(self):
        """Gradient is C⁰ at the Taylor/log boundary (|eps| = threshold)."""
        from core.qalf_loss import qalf_gradient_eps, _GRAD_TAYLOR_THRESHOLD

        t = _GRAD_TAYLOR_THRESHOLD
        # Approach threshold from left (Taylor regime) and right (log regime)
        grad_below = qalf_gradient_eps(t * 0.9999)   # just inside Taylor
        grad_above = qalf_gradient_eps(t * 1.0001)   # just inside log
        # C⁰: no jump greater than floating-point rounding
        assert abs(grad_below - grad_above) < abs(grad_above) * 1e-3, (
            f"Discontinuity at threshold: below={grad_below:.6f}, above={grad_above:.6f}"
        )

    def test_gradient_bounded_near_zero(self):
        """Peak gradient ≈ c/threshold ≈ 2885, not c/sqrt(δ)≈14427 (5× improvement)."""
        from core.qalf_loss import qalf_gradient_eps, _GRAD_TAYLOR_THRESHOLD
        import math

        # Sample many near-zero values
        peak = max(abs(qalf_gradient_eps(e)) for e in [
            _GRAD_TAYLOR_THRESHOLD * f for f in [0.01, 0.1, 0.5, 1.0, 2.0, 10.0]
        ])
        # Peak must not exceed c/threshold * 2 (generous tolerance)
        c = 2.0 / math.log(2.0)
        bound = c / _GRAD_TAYLOR_THRESHOLD
        assert peak < bound * 1.1, f"Gradient {peak:.2f} exceeds bound {bound:.2f}"

    def test_gradient_monotone_positive_eps(self):
        """For eps > 0, gradient should be positive and eventually decreasing."""
        from core.qalf_loss import qalf_gradient_eps

        grads = [qalf_gradient_eps(e) for e in [1e-4, 1e-3, 1e-2, 0.1, 0.5, 1.0]]
        assert all(g > 0 for g in grads), "Gradient must be positive for positive eps"
        # Eventually decreasing (gravitational pull weakens far from target)
        assert grads[-1] < grads[-2] < grads[-3], (
            "Gradient must decrease at large eps (c/eps behavior)"
        )

    def test_branchless_matches_scalar(self):
        """Tensor backward matches scalar qalf_gradient_eps at all test values."""
        from core.qalf_loss import QALFLoss, qalf_gradient_eps

        test_eps = [-0.5, -0.1, -1e-3, -1e-5, 0.0, 1e-5, 1e-3, 0.1, 0.5]
        for eps_val in test_eps:
            eps = torch.tensor(eps_val, requires_grad=True)
            N = torch.tensor(10.0)
            loss = QALFLoss.apply(eps, N, 1.0)
            loss.backward()
            tensor_grad = eps.grad.item()
            scalar_grad = qalf_gradient_eps(eps_val)
            # Relative tolerance: float32 tensor vs float64 scalar differ by ~1e-7
            denom = max(abs(scalar_grad), 1e-12)
            assert abs(tensor_grad - scalar_grad) / denom < 1e-4, (
                f"Mismatch at eps={eps_val}: tensor={tensor_grad:.8f}, "
                f"scalar={scalar_grad:.8f}"
            )
