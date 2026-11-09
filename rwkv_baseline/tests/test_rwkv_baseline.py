# -*- coding: utf-8 -*-
"""
Tests for the vendored RWKV baseline (Hannibal046/nanoRWKV, MIT license).
First priority: prove the CPU-compatible configuration (use_customized_
cuda_kernel=False) actually works end-to-end before any comparison against
it is trusted -- see train_rwkv_baseline.py's module docstring for why this
was vendored (2026-08-05, partner's explicit proposal to ground our own
architecture experiments against a mature, production-proven external
baseline instead of only comparing against our own reimplementations).
"""
import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modeling_rwkv import RWKV, RWKVConfig  # noqa: E402
from modeling_rwkv_aqua_gate import AQUAGatedRWKV, grover_gate  # noqa: E402
from modeling_rwkv_aqua_phasekey import AQUAPhaseKeyRWKV  # noqa: E402


def _make_model(vocab_size=32, n_embd=16, n_layer=2, block_size=16):
    config = RWKVConfig(
        block_size=block_size, vocab_size=vocab_size, n_layer=n_layer, n_embd=n_embd,
        bias=True, use_customized_cuda_kernel=False, dtype="float32",
    )
    return RWKV(config)


class TestRWKVBaselineCpuPath:

    def test_forward_shapes_and_finiteness(self):
        model = _make_model()
        idx = torch.randint(0, 32, (2, 16))
        targets = torch.randint(0, 32, (2, 16))
        logits, loss = model(idx, targets)
        assert logits.shape == (2, 16, 32)
        assert torch.isfinite(loss).all()
        assert torch.isfinite(logits).all()

    def test_no_cuda_kernel_dependency(self):
        """use_customized_cuda_kernel=False must never touch the CUDA
        extension loader -- this is what makes the model usable on a
        CPU-only dev machine without nvcc/a CUDA toolchain."""
        model = _make_model()
        assert model.config.use_customized_cuda_kernel is False
        # a forward pass must succeed without any CUDA kernel having been
        # loaded (no crash, no attribute error looking up a global kernel)
        idx = torch.randint(0, 32, (1, 8))
        logits, loss = model(idx, torch.randint(0, 32, (1, 8)))
        assert torch.isfinite(loss)

    def test_loss_decreases_over_a_few_real_gradient_steps(self):
        """Real, live check -- not just shape/finiteness -- that gradients
        flow correctly through the pure-PyTorch WKV recurrence path."""
        torch.manual_seed(0)
        model = _make_model(vocab_size=20, n_embd=16, n_layer=2, block_size=16)
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
        idx = torch.randint(0, 20, (4, 16))
        targets = torch.randint(0, 20, (4, 16))

        losses = []
        for _ in range(20):
            _, loss = model(idx, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(loss.item())

        assert losses[-1] < losses[0]

    def test_variable_batch_and_seq_len(self):
        model = _make_model(block_size=16)
        for batch, seq in [(1, 4), (3, 16), (5, 1)]:
            idx = torch.randint(0, 32, (batch, seq))
            logits, loss = model(idx, torch.randint(0, 32, (batch, seq)))
            assert logits.shape == (batch, seq, 32)
            assert torch.isfinite(loss)

    def test_param_count_reported(self, capsys):
        _make_model()
        captured = capsys.readouterr()
        assert "number of parameters" in captured.out


class TestGroverGate:
    """2026-08-05: grover_gate() calls the exact, unmodified core formula
    P=cos^2(2*eps*theta) -- never approximated, never touched in core/
    grover_attention.py -- as a new receptance gate inside a NEW hybrid
    architecture (AQUAGatedRWKV). Real theory checks, not just shape."""

    def test_output_bounded_zero_one(self):
        x = torch.linspace(-10, 10, 200)
        gate = grover_gate(x, theta=0.5)
        assert (gate >= 0).all()
        assert (gate <= 1.0 + 1e-6).all()

    def test_zero_input_gives_maximal_gate(self):
        """x=0 -> tanh(x)=0 -> eps=0.5 -> NOT the P->1 case (that requires
        eps->0, i.e. cos_sim->1, i.e. x->+inf under tanh). Confirm the
        actual fixed point instead of assuming the wrong one."""
        gate_at_zero = grover_gate(torch.tensor(0.0), theta=0.5)
        gate_at_large_positive = grover_gate(torch.tensor(20.0), theta=0.5)
        # large positive x -> tanh->1 -> cos_sim_like->1 -> eps->0 -> P->1
        assert gate_at_large_positive.item() > gate_at_zero.item()
        assert gate_at_large_positive.item() > 0.99


class TestAQUAGatedRWKV:

    def _make_hybrid(self, vocab_size=32, n_embd=16, n_layer=2, block_size=16):
        config = RWKVConfig(
            block_size=block_size, vocab_size=vocab_size, n_layer=n_layer, n_embd=n_embd,
            bias=True, use_customized_cuda_kernel=False, dtype="float32",
        )
        return AQUAGatedRWKV(config)

    def test_forward_shapes_and_finiteness(self):
        model = self._make_hybrid()
        idx = torch.randint(0, 32, (2, 16))
        targets = torch.randint(0, 32, (2, 16))
        logits, loss = model(idx, targets)
        assert logits.shape == (2, 16, 32)
        assert torch.isfinite(loss).all()

    def test_uses_aqua_gated_time_mixing_not_plain_sigmoid(self):
        from modeling_rwkv_aqua_gate import AQUAGatedTimeMixing
        model = self._make_hybrid()
        for block in model.rwkv.h:
            assert isinstance(block.attn, AQUAGatedTimeMixing)

    def test_loss_decreases_over_real_gradient_steps(self):
        torch.manual_seed(0)
        model = self._make_hybrid(vocab_size=20, n_embd=16, n_layer=2, block_size=16)
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
        idx = torch.randint(0, 20, (4, 16))
        targets = torch.randint(0, 20, (4, 16))

        losses = []
        for _ in range(20):
            _, loss = model(idx, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(loss.item())

        assert losses[-1] < losses[0]

    def test_param_count_matches_plain_rwkv(self):
        """The gate swap must not change parameter count -- same proj
        layers, only the activation function after receptance_proj differs."""
        config = RWKVConfig(block_size=16, vocab_size=32, n_layer=2, n_embd=16,
                            bias=True, use_customized_cuda_kernel=False, dtype="float32")
        plain = RWKV(config)
        hybrid = self._make_hybrid()
        n_plain = sum(p.numel() for p in plain.parameters())
        n_hybrid = sum(p.numel() for p in hybrid.parameters())
        assert n_plain == n_hybrid


class TestAQUAPhaseKeyRWKV:
    """2026-08-05: second hybrid, requested explicitly ("пробуємо ще,
    використовуй інші наші реалізації") after the receptance-gate swap
    (AQUAGatedRWKV) came back a statistical tie. This one uses AQUAHologram's
    actual learnable phase-map mechanism (omega_hyp/omega_sph), placed where
    AQUAHologram itself uses it -- modulating the key signal -- not just the
    bare formula reused in a different role."""

    def _make_model(self, vocab_size=32, n_embd=16, n_layer=2, block_size=16):
        config = RWKVConfig(
            block_size=block_size, vocab_size=vocab_size, n_layer=n_layer, n_embd=n_embd,
            bias=True, use_customized_cuda_kernel=False, dtype="float32",
        )
        return AQUAPhaseKeyRWKV(config)

    def test_forward_shapes_and_finiteness(self):
        model = self._make_model()
        idx = torch.randint(0, 32, (2, 16))
        targets = torch.randint(0, 32, (2, 16))
        logits, loss = model(idx, targets)
        assert logits.shape == (2, 16, 32)
        assert torch.isfinite(loss).all()

    def test_uses_phase_key_time_mixing(self):
        from modeling_rwkv_aqua_phasekey import AQUAPhaseKeyTimeMixing
        model = self._make_model()
        for block in model.rwkv.h:
            assert isinstance(block.attn, AQUAPhaseKeyTimeMixing)

    def test_omega_parameters_are_learnable(self):
        model = self._make_model()
        for block in model.rwkv.h:
            assert block.attn.omega_hyp.requires_grad
            assert block.attn.omega_sph.requires_grad

    def test_loss_decreases_over_real_gradient_steps(self):
        torch.manual_seed(0)
        model = self._make_model(vocab_size=20, n_embd=16, n_layer=2, block_size=16)
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-2)
        idx = torch.randint(0, 20, (4, 16))
        targets = torch.randint(0, 20, (4, 16))

        losses = []
        for _ in range(20):
            _, loss = model(idx, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(loss.item())

        assert losses[-1] < losses[0]

    def test_param_count_exceeds_plain_rwkv_by_two_per_layer(self):
        """omega_hyp/omega_sph are 2 NEW scalar parameters per layer --
        unlike the gate-swap hybrid, this one genuinely adds capacity, so
        param counts are expected to differ (by exactly 2*n_layer)."""
        config = RWKVConfig(block_size=16, vocab_size=32, n_layer=2, n_embd=16,
                            bias=True, use_customized_cuda_kernel=False, dtype="float32")
        plain = RWKV(config)
        hybrid = self._make_model()
        n_plain = sum(p.numel() for p in plain.parameters())
        n_hybrid = sum(p.numel() for p in hybrid.parameters())
        assert n_hybrid == n_plain + 2 * config.n_layer
