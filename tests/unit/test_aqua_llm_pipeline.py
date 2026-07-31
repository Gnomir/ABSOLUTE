"""
test_aqua_llm_pipeline.py
=========================
Pytest suite для AQUA-LLM Pipeline — Сесія 205
A.B.S.O.L.U.T.E. / RealityForge Ω-7 MAXIMA

40+ тестів що верифікують:
  - Математичне ядро (canonical_theta, grover_relevance)
  - PagedGroverCache (eviction, RAM bound, gather)
  - Grover Attention (output range, no NaN, cosine epsilon)
  - QALF Loss (gradient formula, inversion)
  - N-Annealing (topological invariance)
  - AQUALongContextTrainer (4-phase protocol, context schedule)
  - NanoAQUAModel (forward, no NaN)
  - aqua_longcontext (chunked == flat, hierarchical)
"""

import sys
import math
import pytest
import importlib
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# Paths — tests/unit/conftest.py pre-loads COLAB modules before collection,
# so simple 'from core.X import' resolves to ABSOLUTE_COLAB/core/X.
# Here we only need to ensure ROOT is in sys.path for ROOT/core symbols.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import torch
import torch.nn as nn

# ROOT/core symbols used by fixtures
try:
    from core.nano_aqua_model import NanoAQUAModel
    from core.n_annealing import NAnnealingModule
except ImportError:
    NanoAQUAModel = None
    NAnnealingModule = None



# ══════════════════════════════════════════════════════════════════════════════
# FIXTURES
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def paged_cache():
    from core.paged_grover_cache import PagedGroverCache
    return PagedGroverCache(max_pages=10, page_size=4, d_head=32, N=16.0, tau=1.0)


@pytest.fixture
def small_qkv():
    n, d = 16, 32
    return torch.randn(n, d), torch.randn(n, d), torch.randn(n, d)


@pytest.fixture
def nano_model():
    return NanoAQUAModel(vocab_size=64, d_model=64, num_layers=2, num_heads=4)


# ══════════════════════════════════════════════════════════════════════════════
# BLOCK 1: Mathematical Core
# ══════════════════════════════════════════════════════════════════════════════

class TestMathCore:
    """Canonical theta, canonical forms, grover relevance."""

    def test_canonical_theta_N1(self):
        from core.paged_grover_cache import canonical_theta
        th = canonical_theta(1.0)
        assert abs(th - math.pi / 4) < 1e-9, f"theta(1)={th}"

    def test_canonical_theta_N4(self):
        from core.paged_grover_cache import canonical_theta
        th = canonical_theta(4.0)
        assert abs(th - math.pi / 8) < 1e-9, f"theta(4)={th}, expected pi/8"

    def test_canonical_theta_N16(self):
        from core.paged_grover_cache import canonical_theta
        th = canonical_theta(16.0)
        assert abs(th - math.pi / 16) < 1e-9, f"theta(16)={th}"

    def test_canonical_theta_decreases(self):
        from core.paged_grover_cache import canonical_theta
        thetas = [canonical_theta(float(N)) for N in [1, 4, 16, 64, 256, 1024]]
        assert all(a >= b for a, b in zip(thetas, thetas[1:]))

    def test_canonical_theta_positive(self):
        from core.paged_grover_cache import canonical_theta
        for N in [0.5, 1, 2, 10, 100, 10000]:
            assert canonical_theta(float(N)) > 0

    def test_grover_relevance_identical(self):
        """Same query and key → relevance should be near 1."""
        from core.paged_grover_cache import grover_relevance
        v = torch.randn(16)
        keys = v.unsqueeze(0).expand(4, -1)
        rel = grover_relevance(v, keys, N=16.0, tau=1.0)
        assert (rel > 0.9).all(), f"Self-relevance should be ~1, got {rel}"

    def test_grover_relevance_orthogonal(self):
        """Orthogonal query and key → relevance should be low."""
        from core.paged_grover_cache import grover_relevance
        q = torch.zeros(8)
        q[0] = 1.0
        k = torch.zeros(1, 8)
        k[0, 1] = 1.0
        rel = grover_relevance(q, k, N=16.0, tau=1.0)
        # eps = 0.5 (orthogonal) → A = cos²(2*0.5*tau*theta) = cos²(theta)
        assert rel.shape == (1,)
        assert rel[0] < 0.99  # For N=16, orthogonal is cos²(pi/16) ≈ 0.9619

    def test_grover_relevance_range(self):
        from core.paged_grover_cache import grover_relevance
        q = torch.randn(32)
        k = torch.randn(10, 32)
        rel = grover_relevance(q, k, N=32.0, tau=1.0)
        assert (rel >= 0.0).all() and (rel <= 1.0001).all()

    def test_aqua_formula_zero_epsilon(self):
        """ε=0 → P=cos²(0)=1.0 exactly."""
        theta = math.pi / 8
        eps = 0.0
        P = math.cos(2 * eps * theta) ** 2
        assert abs(P - 1.0) < 1e-12

    def test_aqua_formula_half_epsilon(self):
        """ε=0.5 (orthogonal) → attention is suppressed."""
        from core.paged_grover_cache import canonical_theta
        theta = canonical_theta(16.0)
        eps = 0.5
        P = math.cos(2 * eps * theta) ** 2
        assert P < 1.0  # suppressed


# ══════════════════════════════════════════════════════════════════════════════
# BLOCK 2: PagedGroverCache
# ══════════════════════════════════════════════════════════════════════════════

class TestPagedGroverCache:
    """Eviction, RAM bound, gather, stats."""

    def test_initial_empty(self, paged_cache):
        assert len(paged_cache) == 0

    def test_insert_single_page(self, paged_cache):
        q = torch.randn(32)
        k = torch.randn(4, 32)
        v = torch.randn(4, 32)
        pid = paged_cache.update(q, k, v)
        assert len(paged_cache) == 1
        assert pid is not None

    def test_capacity_respected(self, paged_cache):
        """After filling + more, len never exceeds max_pages."""
        q = torch.randn(32)
        for _ in range(20):  # 2× capacity
            k = torch.randn(4, 32)
            v = torch.randn(4, 32)
            paged_cache.update(q, k, v)
        assert len(paged_cache) <= 10

    def test_ram_bounded(self, paged_cache):
        """Memory bytes never grows beyond static allocation."""
        q = torch.randn(32)
        for _ in range(20):
            k = torch.randn(4, 32)
            v = torch.randn(4, 32)
            paged_cache.update(q, k, v)
        max_bytes = 10 * 4 * 32 * 4 * 2  # pages × tokens × d × float32 × KV
        assert paged_cache.memory_bytes <= max_bytes

    def test_gather_shapes(self, paged_cache):
        q = torch.randn(32)
        for _ in range(5):
            paged_cache.update(q, torch.randn(4, 32), torch.randn(4, 32))
        K, V = paged_cache.gather()
        assert K.shape[1] == 32  # d_head
        assert V.shape == K.shape

    def test_gather_empty(self, paged_cache):
        K, V = paged_cache.gather()
        assert K.shape == (0, 32)

    def test_is_full_flag(self, paged_cache):
        assert not paged_cache.is_full
        q = torch.randn(32)
        for _ in range(10):
            paged_cache.update(q, torch.randn(4, 32), torch.randn(4, 32))
        assert paged_cache.is_full

    def test_eviction_triggered(self, paged_cache):
        q = torch.randn(32)
        # Fill to capacity
        for _ in range(10):
            paged_cache.update(q, torch.randn(4, 32), torch.randn(4, 32))
        assert paged_cache.is_full
        # One more insert must trigger eviction (still full, not over)
        paged_cache.update(q, torch.randn(4, 32), torch.randn(4, 32))
        assert len(paged_cache) <= 10

    def test_relevance_report_sorted(self, paged_cache):
        q = torch.randn(32)
        for _ in range(5):
            paged_cache.update(q, torch.randn(4, 32), torch.randn(4, 32))
        report = paged_cache.relevance_report(q)
        assert len(report) == 5
        scores = [s for _, s in report]
        assert all(a >= b for a, b in zip(scores, scores[1:]))  # sorted desc

    def test_high_eviction_rate(self):
        """20K tokens → 800 slots → eviction rate ≥ 85%."""
        from core.paged_grover_cache import PagedGroverCache
        cache = PagedGroverCache(max_pages=100, page_size=8, d_head=32, N=32.0, tau=1.0)
        q = torch.randn(32)
        inserted = 0
        for _ in range(20_000 // 8):
            cache.update(q + torch.randn(32) * 0.1, torch.randn(8, 32), torch.randn(8, 32))
            inserted += 8
        active = len(cache) * 8
        eviction_rate = 1.0 - active / inserted
        assert eviction_rate >= 0.85, f"Eviction rate {eviction_rate:.1%} < 85%"


# ══════════════════════════════════════════════════════════════════════════════
# BLOCK 3: Grover Attention (aqua_longcontext)
# ══════════════════════════════════════════════════════════════════════════════

class TestGroverAttention:
    """AQUA attention: output range, no NaN, chunked == flat."""

    def test_output_shape(self, small_qkv):
        from core.aqua_longcontext import aqua_attention
        Q, K, V = small_qkv
        O = aqua_attention(Q, K, V, N=16.0, tau=1.0)
        assert O.shape == Q.shape

    def test_no_nan(self, small_qkv):
        from core.aqua_longcontext import aqua_attention
        Q, K, V = small_qkv
        O = aqua_attention(Q, K, V, N=16.0, tau=1.0)
        assert not torch.isnan(O).any()

    def test_no_inf(self, small_qkv):
        from core.aqua_longcontext import aqua_attention
        Q, K, V = small_qkv
        O = aqua_attention(Q, K, V, N=16.0, tau=1.0)
        assert not torch.isinf(O).any()

    def test_chunked_equals_flat(self, small_qkv):
        """Chunked AQUA must be mathematically identical to flat AQUA."""
        from core.aqua_longcontext import aqua_attention, aqua_attention_chunked
        Q, K, V = small_qkv
        O_flat = aqua_attention(Q, K, V, N=16.0, tau=1.0)
        O_chunked = aqua_attention_chunked(Q, K, V, N=16.0, tau=1.0, chunk_size=4)
        assert torch.allclose(O_flat, O_chunked, atol=1e-5), \
            f"Max diff: {(O_flat - O_chunked).abs().max()}"

    def test_high_tau_sharpens(self, small_qkv):
        """Higher tau (doctrine: sharper) should increase max attention score."""
        from core.aqua_longcontext import aqua_attention
        Q, K, V = small_qkv
        O_soft = aqua_attention(Q, K, V, N=16.0, tau=0.1)  # soft
        O_sharp = aqua_attention(Q, K, V, N=16.0, tau=5.0)  # sharp
        # Sharp attention → output should differ from soft
        assert not torch.allclose(O_soft, O_sharp, atol=1e-3)

    def test_hierarchical_shape(self):
        from core.aqua_longcontext import hierarchical_aqua
        n, d = 64, 32
        Q = K = V = torch.randn(n, d)
        O = hierarchical_aqua(Q, K, V, N=16.0, tau=1.0, window=16)
        assert O.shape == (n, d)

    def test_phi_fractal_bias(self):
        from core.aqua_longcontext import phi_fractal_bias_chunk
        bias = phi_fractal_bias_chunk(0, 4, 0, 4)
        assert bias.shape == (4, 4)
        # Diagonal: self-distance = 0 → bias = ψ^0 = 1.0
        for i in range(4):
            assert abs(bias[i, i].item() - 1.0) < 1e-6

    def test_aqua_attention_various_N(self):
        from core.aqua_longcontext import aqua_attention
        Q = torch.randn(8, 32)
        K = torch.randn(8, 32)
        V = torch.randn(8, 32)
        for N in [4.0, 16.0, 64.0, 1022.0]:
            O = aqua_attention(Q, K, V, N=N, tau=1.0)
            assert not torch.isnan(O).any(), f"NaN at N={N}"


# ══════════════════════════════════════════════════════════════════════════════
# BLOCK 4: QALF Loss
# ══════════════════════════════════════════════════════════════════════════════

class TestQALFLoss:
    """Gradient formula, epsilon inversion, phase protocol."""

    def test_gradient_formula(self):
        """∂L/∂ε = 2/(ε·ln2) — verified via autograd."""
        for eps_val in [0.01, 0.05, 0.1, 0.25, 0.45]:
            eps = torch.tensor(eps_val, requires_grad=True, dtype=torch.float64)
            L = 2.0 + 2.0 * torch.log2(eps.abs())
            L.backward()
            analytic = 2.0 / (eps_val * math.log(2.0))
            rel_err = abs(eps.grad.item() - analytic) / abs(analytic)
            assert rel_err < 1e-5, f"ε={eps_val}: rel_err={rel_err:.2e}"

    def test_epsilon_inversion(self):
        """A → ε inversion: ε = arccos(√A) / (2·τ·θ_N)."""
        from core.paged_grover_cache import canonical_theta
        N, tau = 16.0, 1.0
        theta = canonical_theta(N)
        for eps_orig in [0.01, 0.1, 0.2, 0.4]:
            A = math.cos(2 * eps_orig * tau * theta) ** 2
            eps_recovered = math.acos(math.sqrt(A)) / (2 * tau * theta)
            assert abs(eps_orig - eps_recovered) < 1e-6, \
                f"Inversion error: orig={eps_orig}, recovered={eps_recovered}"

    def test_qalf_from_attention_trainer(self):
        """AQUALongContextTrainer.qalf_loss_from_attention returns scalar."""
        from core.aqua_lm_trainer import qalf_loss_from_attention
        attn = torch.rand(4, 16).clamp(0.01, 0.99)  # AQUA weights in (0,1)
        N = torch.tensor(16.0)
        tau = torch.tensor(1.0)
        loss = qalf_loss_from_attention(attn, N, tau)
        assert loss.shape == torch.Size([])
        assert not torch.isnan(loss)

    def test_qalf_trainer_convergence_report(self):
        from core.aqua_lm_trainer import AQUALongContextTrainer, AQUATrainerConfig
        from core.nano_aqua_model import NanoAQUAModel
        model = NanoAQUAModel(vocab_size=64, d_model=64, num_layers=2, num_heads=4)
        cfg = AQUATrainerConfig(total_steps=100, N_init=16.0, tau_init=1.0)
        trainer = AQUALongContextTrainer(model, cfg)
        report = trainer.convergence_report()
        assert "N" in report
        assert "tau" in report
        assert "phase" in report
        assert report["phase"] == 1  # step 0 → phase 1

    def test_phase_schedule(self):
        from core.aqua_lm_trainer import AQUALongContextTrainer, AQUATrainerConfig
        from core.nano_aqua_model import NanoAQUAModel
        model = NanoAQUAModel(vocab_size=64, d_model=64, num_layers=2, num_heads=4)
        cfg = AQUATrainerConfig(total_steps=100)
        trainer = AQUALongContextTrainer(model, cfg)
        # Simulate step progress
        trainer.global_step = 4   # 4% → phase 1
        assert trainer.phase == 1
        trainer.global_step = 10  # 10% → phase 2
        assert trainer.phase == 2
        trainer.global_step = 50  # 50% → phase 3
        assert trainer.phase == 3
        trainer.global_step = 85  # 85% → phase 4
        assert trainer.phase == 4


# ══════════════════════════════════════════════════════════════════════════════
# BLOCK 5: Topological Invariance (N-Annealing)
# ══════════════════════════════════════════════════════════════════════════════

class TestTopologicalInvariance:
    """Verifies that changing n_qubits mid-training never breaks shapes."""

    def test_canonical_theta_50_51_52(self):
        """Dynamic Spectrum: theta at 50,51,52 should all be valid scalars."""
        from core.paged_grover_cache import canonical_theta
        for N in [50, 51, 52]:
            th = canonical_theta(float(N))
            assert isinstance(th, float)
            assert th > 0
            assert not math.isnan(th)

    def test_attention_weights_unchanged_by_N_scalar(self):
        """Changing N only changes theta scalar — tensors Q,K,V unchanged."""
        from core.aqua_longcontext import aqua_attention
        Q = torch.randn(8, 32)
        K = torch.randn(8, 32)
        V = torch.randn(8, 32)
        # Run with different N values — shapes must always be preserved
        for N in [50.0, 51.0, 52.0]:
            O = aqua_attention(Q, K, V, N=N, tau=1.0)
            assert O.shape == Q.shape, f"Shape mismatch at N={N}"
            assert not torch.isnan(O).any()

    def test_continuous_n_trajectory(self):
        """Fractional N values work (N=50.5, 51.3, etc.)."""
        from core.aqua_longcontext import aqua_attention
        Q = torch.randn(4, 16)
        K = torch.randn(4, 16)
        V = torch.randn(4, 16)
        for N in [50.0, 50.5, 51.0, 51.5, 52.0]:
            O = aqua_attention(Q, K, V, N=N, tau=1.0)
            assert O.shape == Q.shape

    def test_grover_projection_range(self):
        """Grover projection output always in [0, 1]."""
        from ABSOLUTE_COLAB.core.grover_attention import GroverProjectionLayer
        layer = GroverProjectionLayer(n_qubits=64, tau=1.0)
        eps = torch.rand(4, 16) * 0.5  # ε ∈ [0, 0.5]
        weights = layer(eps)
        assert (weights >= 0.0).all()
        assert (weights <= 1.0001).all()


# ══════════════════════════════════════════════════════════════════════════════
# BLOCK 6: NanoAQUAModel Full Pipeline
# ══════════════════════════════════════════════════════════════════════════════

class TestNanoAQUAModel:
    """Forward pass, training step, no NaN."""

    def test_forward_no_nan(self, nano_model):
        idx = torch.randint(0, 64, (2, 16))
        logits, _ = nano_model(idx)
        assert not torch.isnan(logits).any()

    def test_output_shape(self, nano_model):
        idx = torch.randint(0, 64, (2, 16))
        logits, _ = nano_model(idx)
        assert logits.shape == (2, 16, 64)  # (B, T, vocab)

    def test_training_step_runs(self, nano_model):
        optimizer = torch.optim.Adam(nano_model.parameters(), lr=1e-3)
        idx = torch.randint(0, 64, (2, 17))
        inputs = idx[:, :16]
        targets = idx[:, 1:17]
        logits, loss = nano_model(inputs, targets)
        assert loss is not None
        assert not torch.isnan(loss)
        loss.backward()
        optimizer.step()

    def test_weight_tying(self, nano_model):
        """Token embedding and lm_head share weights."""
        assert nano_model.lm_head.weight is nano_model.token_emb.weight

    def test_inference_mode_no_grad(self, nano_model):
        idx = torch.randint(0, 64, (1, 16))
        with torch.no_grad():
            logits, _ = nano_model(idx)
        assert logits.requires_grad is False

    def test_parameter_count(self, nano_model):
        n = sum(p.numel() for p in nano_model.parameters())
        assert n < 2_000_000, f"Too many params: {n:,}"


# ══════════════════════════════════════════════════════════════════════════════
# BLOCK 7: Context Schedule (AQUALongContextTrainer)
# ══════════════════════════════════════════════════════════════════════════════

class TestContextSchedule:
    """Context length schedule matches doctrine §7–§10."""

    def get_trainer(self):
        from core.aqua_lm_trainer import AQUALongContextTrainer, AQUATrainerConfig
        return AQUALongContextTrainer(NanoAQUAModel(vocab_size=64, d_model=64, num_layers=2, num_heads=4),
                             AQUATrainerConfig(total_steps=1000, target_context_length=4096))

    def test_phase1_context_512(self):
        trainer = self.get_trainer()
        trainer.global_step = 0
        assert trainer.get_context_length() == 512

    def test_phase3_context_target(self):
        trainer = self.get_trainer()
        trainer.global_step = 400  # 40% → phase 3
        assert trainer.get_context_length() == 4096

    def test_context_ramp_monotonic(self):
        """Context length must be non-decreasing across steps."""
        trainer = self.get_trainer()
        lengths = []
        for step in range(0, 1001, 10):
            trainer.global_step = step
            lengths.append(trainer.get_context_length())
        assert all(a <= b for a, b in zip(lengths, lengths[1:]))

    def test_tau_above_minimum(self):
        trainer = self.get_trainer()
        tau = trainer.tau.item()
        assert tau >= trainer.config.tau_min

    def test_N_positive(self):
        trainer = self.get_trainer()
        N = trainer.N.item()
        assert N > 0
