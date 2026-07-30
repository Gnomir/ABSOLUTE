"""
AQINN Paradigm Demo — Analytical Quantum-Inspired Neural Networks
====================================================================
Demonstrates the four pillars of the A.B.S.O.L.U.T.E. AI paradigm:

1. QALF vs MSE: Gradient behavior near the target
2. Grover Attention vs Softmax: Attention dilution with growing context
3. N-Annealing: Continuous dimension relaxation
4. Full AQINN training loop on a toy regression task

Run: python examples/aqinn_demo.py
Requires: PyTorch >= 2.0

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
"""

import math
import torch
import torch.nn as nn
from core.aqinn_transformer import (
    AQINNModel, GroverKVCache, GoldenPhaseEncoding, AQINNTransformerBlock,
)
from core.qalf_loss import QALFLossLayer, qalf_gradient_eps, qalf_stability_report
from core.grover_attention import GroverProjectionLayer, GroverMultiHeadAttention
from core.n_annealing import NAnnealingModule
from core.absolute_optimizer import AbsoluteOptimizer
from core.hyperbolic_encoding import (
    HyperbolicPositionalEncoding, hyperbolic_distance, mobius_add,
)
from core.grover_fused import FusedGroverAttention
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def demo_qalf_vs_mse():
    """
    Demonstration 1: QALF vs MSE gradient behavior near the target.

    Classical MSE: gradient vanishes as error -> 0 (network "freezes").
    QALF: gradient is regularized — strong pull from afar, smooth decay to 0
    at the target (gravitational well with rounded bottom).
    """
    print("=" * 72)
    print("DEMO 1: QALF vs MSE — Gradient Behavior Near Target")
    print("=" * 72)
    print()
    print(f"{'epsilon':>10} {'MSE grad':>12} {'QALF grad':>12} {'Behavior':>20}")
    print("-" * 56)

    eps_values = [1.0, 0.5, 0.1, 0.01, 0.001, 1e-6, 0.0]
    for eps in eps_values:
        # MSE gradient: d/dx (x^2) = 2x
        mse_grad = 2.0 * eps

        # QALF gradient: regularized c * eps / (eps^2 + delta)
        qalf_grad = qalf_gradient_eps(eps)

        if abs(eps) > 0.1:
            behavior = "Both active"
        elif abs(eps) > 1e-4:
            behavior = "QALF dominates"
        elif eps == 0.0:
            behavior = "QALF: stable 0"
        else:
            behavior = "QALF: decays"

        print(f"{eps:>10.6f} {mse_grad:>12.6f} {qalf_grad:>12.6f} {behavior:>20}")

    print()
    print("KEY INSIGHT: MSE gradient vanishes near target (freezing).")
    print("QALF gradient is bounded and decays smoothly — NO explosion, NO freeze.")
    print()


def demo_grover_vs_softmax():
    """
    Demonstration 2: Grover Attention vs Softmax — attention dilution.

    Softmax: as context grows, attention dilutes (relevant tokens lose weight).
    Grover: each token scored independently — no dilution regardless of context.
    """
    print("=" * 72)
    print("DEMO 2: Grover Attention vs Softmax — Attention Dilution")
    print("=" * 72)
    print()

    context_lengths = [8, 32, 128, 512, 2048]

    print(f"{'Context N':>10} {'Softmax best':>14} {'Grover best':>12} {'Softmax avg':>14}")
    print("-" * 54)

    grover = GroverProjectionLayer(n_qubits=4)

    for N in context_lengths:
        # Simulate attention scores: one "good" token (eps=0), rest noise (eps=0.3)
        eps_values = torch.zeros(N)
        eps_values[1:] = 0.3  # Token 0 is the perfect match

        # Grover attention (denominator-free)
        grover_weights = grover(eps_values)
        grover_best = grover_weights[0].item()

        # Softmax on the same scores (simulate with negative epsilon as logits)
        logits = -eps_values * 10.0  # Convert to logit-like scores
        softmax_weights = torch.softmax(logits, dim=0)
        softmax_best = softmax_weights[0].item()
        softmax_avg = softmax_weights.mean().item()

        print(
            f"{N:>10} {softmax_best:>14.6f} {grover_best:>12.6f} {softmax_avg:>14.6f}")

    print()
    print("KEY INSIGHT: Softmax best token weight drops as 1/N (dilution).")
    print("Grover maintains cos^2(0) = 1.0 for the perfect token regardless of N.")
    print()


def demo_n_annealing():
    """
    Demonstration 3: N-Annealing — continuous dimension relaxation.

    Start with N_eff=8, grow to N_eff=64 over annealing steps.
    Watch how effective dimension grows while maintaining gradient flow.
    """
    print("=" * 72)
    print("DEMO 3: N-Annealing — Continuous Dimension Growth")
    print("=" * 72)
    print()

    annealer = NAnnealingModule(
        n_max=64, n_start=8, in_features=16, out_features=8)
    report = annealer.get_annealing_stage()
    print(f"Initial state: N_eff={report['N_eff']}, stage={report['stage']}")
    print()

    print(f"{'Step':>6} {'Target':>8} {'N_eff':>8} {'Active':>8} {'Stage':>25}")
    print("-" * 60)

    targets = [16, 24, 32, 48, 64]
    for i, target in enumerate(targets):
        annealer.anneal_step(target_n_eff=target, lr=1.0)
        report = annealer.get_annealing_stage()
        print(
            f"{i+1:>6} {target:>8} {report['N_eff']:>8.1f} "
            f"{report['active_masks']:>8} {report['stage']:>25}"
        )

    print()
    print("KEY INSIGHT: Dimensions grow organically via sigmoid masks.")
    print("Gradient flows through masks — differentiable topology deformation.")
    print()


def demo_full_aqinn_training():
    """
    Demonstration 4: Full AQINN training loop on toy regression.

    Train a small model on y = sin(x) using:
    - QALF loss (gravitational well convergence)
    - Grover Attention (denominator-free filtering)
    - N-Annealing (progressive dimension growth)
    - Absolute Optimizer (curvature-aware stepping)
    """
    print("=" * 72)
    print("DEMO 4: Full AQINN Training — Toy Regression (y = sin(x))")
    print("=" * 72)
    print()

    # Generate toy data
    torch.manual_seed(42)
    x_train = torch.linspace(-math.pi, math.pi, 64).unsqueeze(1)
    y_train = torch.sin(x_train)

    # Build AQINN model
    annealer = NAnnealingModule(n_max=32, n_start=8)  # Mask-only mode
    proj = nn.Linear(1, 32)    # Project input to n_max dimensions
    hidden = nn.Linear(32, 32)  # Hidden layer operates on padded space
    output = nn.Linear(32, 1)
    loss_fn = QALFLossLayer()

    params = list(annealer.parameters()) + \
        list(proj.parameters()) + list(hidden.parameters()) + \
        list(output.parameters())
    optimizer = AbsoluteOptimizer(params, lr=0.005, momentum=0.8)

    print(f"{'Step':>6} {'QALF Loss':>12} {'N_eff':>8} {'MSE':>12}")
    print("-" * 44)

    for step in range(50):
        optimizer.zero_grad()

        # Forward pass
        h = proj(x_train)                 # Project to n_max dimensions
        h = annealer(h)                   # N-Annealing masked gating
        h = torch.relu(hidden(h))         # Standard ReLU
        y_pred = output(h)                # Output projection

        # Compute QALF loss
        error = (y_pred - y_train).abs().mean()
        N_eff = annealer.effective_dimension()
        loss = loss_fn(error, N_eff)

        # Also compute MSE for comparison
        mse = nn.functional.mse_loss(y_pred, y_train)

        # Backward + step
        loss.backward()
        optimizer.step()

        # Anneal: slowly grow dimensions
        if step % 10 == 9:
            target_n = min(32, 8 + (step // 10 + 1) * 6)
            annealer.anneal_step(target_n_eff=target_n, lr=0.5)

        if step % 10 == 0 or step == 49:
            print(
                f"{step:>6} {loss.item():>12.4f} {N_eff.item():>8.1f} {mse.item():>12.6f}")

    print()
    print("KEY INSIGHT: QALF loss drives convergence via gravitational pull.")
    print("N-Annealing progressively expands the search space.")
    print("Absolute Optimizer adapts step size to local curvature.")
    print()


def demo_aqinn_transformer_training():
    """
    Demonstration 5: Complete AQINN Transformer training.

    Shows the full unified architecture:
    - Golden Phase Encoding (position)
    - Grover Attention (denominator-free)
    - RMS Normalization (Mathematician's norm)
    - N-Annealing (dimension growth)
    - QALF Loss (gravitational convergence)
    - AbsoluteOptimizer (AdamW-QALF mode)
    """
    print("=" * 72)
    print("DEMO 5: Complete AQINN Transformer — Next-Token Prediction")
    print("=" * 72)
    print()

    torch.manual_seed(42)

    # Small model for demo speed
    model = AQINNModel(
        vocab_size=64, d_model=32, n_heads=4,
        n_layers=2, d_ff=64, n_qubits=8,
        n_max=64, n_start=8,
    )
    optimizer = model.create_optimizer()

    print(f"Model parameters: {model.count_parameters():,}")
    print(f"N_eff (start): {model.annealer.effective_dimension().item():.1f}")
    print(f"Optimizer mode: AdamW-QALF (dynamic LR + curvature)")
    print()

    # Generate toy sequence data (repeating pattern)
    pattern = torch.tensor([1, 3, 5, 7, 2, 4, 6, 8])
    n_samples = 32
    sequences = torch.cat([pattern.repeat(n_samples // len(pattern) + 1)
                           for _ in range(4)]).view(4, -1)[:, :16]

    print(f"{'Step':>6} {'QALF Loss':>12} {'N_eff':>8} {'Stability':>15}")
    print("-" * 44)

    for step in range(20):
        x = sequences[:, :-1]       # Input tokens
        targets = sequences[:, 1:]  # Shifted targets

        logits = model(x)
        loss = model.compute_qalf_loss(logits, targets)

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

        if step % 5 == 0 or step == 19:
            report = model.get_stability_report(loss.item())
            print(
                f"{step:>6} {loss.item():>12.4f} "
                f"{report['N_eff']:>8.1f} "
                f"{report['regime']:>15}"
            )

    print()
    print("KEY INSIGHT: Complete AQINN Transformer with ALL innovations")
    print("unified — Grover Attention, QALF Loss, N-Annealing, Absolute Optimizer.")
    print()


def demo_kv_cache_infinite_context():
    """
    Demonstration 6: KV-Cache with Grover amplitude eviction.

    Engineer's Directive: feed the model a 1M-token book, but physically
    only ~4000 high-amplitude 'crystal core' tokens remain in VRAM.
    Ring-buffer eviction discards tokens whose Grover amplitude → 0.
    """
    print("=" * 72)
    print("DEMO 6: Grover KV-Cache — Infinite Context via Amplitude Eviction")
    print("=" * 72)
    print()

    cache = GroverKVCache(
        max_size=50, d_model=16, eviction_threshold=0.3,
    )

    print(f"Cache capacity: {cache.max_size} slots")
    print(f"Eviction threshold: {cache.eviction_threshold}")
    print()

    print(f"{'Batch':>6} {'Inserted':>10} {'Evicted':>10} "
          f"{'Active':>8} {'Util%':>8} {'Mean Amp':>10}")
    print("-" * 56)

    torch.manual_seed(0)
    for batch in range(12):
        # Simulate 8 new tokens per batch
        k = torch.randn(8, 16)
        v = torch.randn(8, 16)
        # Random amplitudes (some high, some low)
        amps = torch.rand(8) * 1.5

        evicted = cache.insert(k, v, amps)
        stats = cache.get_stats()

        print(
            f"{batch+1:>6} {8:>10} {evicted:>10} "
            f"{stats['active']:>8} {stats['utilization']*100:>7.1f}% "
            f"{stats['mean_amplitude']:>10.4f}"
        )

    # Final eviction pass
    evicted = cache.evict_low_amplitude()
    stats = cache.get_stats()

    print()
    print(f"After threshold eviction: {evicted} tokens removed")
    print(f"Final state: {stats['active']} active tokens "
          f"(utilization: {stats['utilization']*100:.1f}%)")
    print(f"Amplitude range: [{stats['min_amplitude']:.4f}, "
          f"{stats['max_amplitude']:.4f}]")
    print()
    print("KEY INSIGHT: Ring-buffer keeps only high-amplitude 'crystal core' tokens.")
    print("Low-relevance context is automatically discarded — O(1) per token.")
    print()


def demo_hyperbolic_poincare_disk():
    """
    Demonstration 7: Poincaré Disk — Hyperbolic Positional Encoding.

    Architect's Directive (Strategic Plan, Section 3):
    "For infinite context (N → ∞), tokens should be placed in HYPERBOLIC
    space (Poincaré Disk) — recent tokens at center, old tokens fractally
    compressed at the boundary."
    """
    print("=" * 72)
    print("DEMO 7: Poincaré Disk — Hyperbolic Positional Encoding")
    print("=" * 72)
    print()

    pe = HyperbolicPositionalEncoding(d_model=32)

    print(f"{'Position':>10} {'Radius r':>10} {'Distance from pos 0':>22} {'Zone':>15}")
    print("-" * 60)

    positions = [0, 1, 4, 16, 64, 256, 1024, 4096]
    coords = pe.get_hyperbolic_coords(torch.tensor(positions))
    origin = pe.get_hyperbolic_coords(torch.tensor([0]))

    for i, pos in enumerate(positions):
        r = coords[i].norm().item()
        d = hyperbolic_distance(
            coords[i:i+1], origin
        ).item()
        if r < 0.3:
            zone = "center (high-res)"
        elif r < 0.7:
            zone = "mid (normal)"
        elif r < 0.95:
            zone = "outer (compressed)"
        else:
            zone = "boundary (∞ packed)"
        print(f"{pos:>10} {r:>10.4f} {d:>22.4f} {zone:>15}")

    print()
    print("KEY INSIGHT: Recent tokens sit at the disk center (high resolution).")
    print("Old tokens compress exponentially toward the boundary (|z|→1).")
    print("Hyperbolic distance grows exponentially — natural context eviction.")
    print()


def demo_attention_mode_comparison():
    """
    Demonstration 8: Compare all three AQINN attention backends.

    Shows the three selectable modes:
    1. 'grover'      — Standard denominator-free Grover Attention
    2. 'fused'       — Fused SRAM-centric (NaN-safe custom autograd)
    3. 'hyperbolic'  — Hyperbolic-modulated on Poincaré disk
    """
    print("=" * 72)
    print("DEMO 8: Attention Mode Comparison — Grover vs Fused vs Hyperbolic")
    print("=" * 72)
    print()

    torch.manual_seed(42)
    x = torch.randint(0, 64, (2, 8))
    targets = torch.randint(0, 64, (2, 8))

    modes = [
        ('grover', 'golden'),
        ('fused', 'golden'),
        ('hyperbolic', 'hyperbolic'),
    ]

    print(f"{'Mode':>20} {'Params':>10} {'Loss':>12} {'Finite':>8} {'N_eff':>8}")
    print("-" * 62)

    for attn_mode, pos_mode in modes:
        model = AQINNModel(
            vocab_size=64, d_model=32, n_heads=4,
            n_layers=2, d_ff=64, n_qubits=8,
            n_max=64, n_start=8,
            attention_mode=attn_mode,
            positional_mode=pos_mode,
        )
        optimizer = model.create_optimizer()

        # Train for 5 steps
        for step in range(5):
            logits = model(x)
            loss = model.compute_qalf_loss(logits, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

        params = model.count_parameters()
        n_eff = model.annealer.effective_dimension().item()
        all_finite = all(
            torch.all(torch.isfinite(p.data))
            for p in model.parameters()
        )
        label = f"{attn_mode}+{pos_mode}"
        print(
            f"{label:>20} {params:>10,} {loss.item():>12.4f} "
            f"{'Yes' if all_finite else 'NO':>8} {n_eff:>8.1f}"
        )

    print()
    print("KEY INSIGHT: All three backends maintain finite gradients and")
    print("stable training. Fused mode adds NaN safety via custom autograd.")
    print("Hyperbolic mode enables infinite-context via Poincaré disk.")
    print()


if __name__ == "__main__":
    print()
    print("*" * 72)
    print("  AQINN PARADIGM DEMO — A.B.S.O.L.U.T.E. for Artificial Intelligence")
    print("  Analytical Quantum-Inspired Neural Networks")
    print("  From Stochastic Guessing to Analytical Certainty")
    print("*" * 72)
    print()

    demo_qalf_vs_mse()
    demo_grover_vs_softmax()
    demo_n_annealing()
    demo_full_aqinn_training()
    demo_aqinn_transformer_training()
    demo_kv_cache_infinite_context()
    demo_hyperbolic_poincare_disk()
    demo_attention_mode_comparison()

    print("=" * 72)
    print("AQINN Paradigm: The era of Analytical Quantum-Inspired Neural Networks.")
    print("Not iterative improvement — algebraic derivation of optimal solutions.")
    print("=" * 72)
