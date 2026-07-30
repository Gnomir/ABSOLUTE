"""
QALF — Quantum-Amplitude Loss Function
=======================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Mathematician's Corrected Implementation

Replaces MSE / Cross-Entropy with a loss function derived from the quantum
amplitude failure probability. The key innovation: gradient EXPLODES (in a
controlled, regularized manner) as the network approaches the target — the
opposite of classical loss functions where gradients vanish near the optimum.

Mathematical Foundation
-----------------------
Forward:
    L = 2 + 2 * log2|eps| + log2(M) - N

    where:
        eps  = error parameter (deviation from target), eps in R
        N    = effective dimensionality (continuous via N-Annealing masks)
        M    = target volume multiplier (default 1.0)

Backward (Mathematician Audit Rev.2 — Taylor-Blend Piecewise Gradient):
    Taylor regime (|eps| < threshold=1e-3):
        grad_eps = c * eps / (threshold^2 + delta)   # linear in eps, grad=0 at origin
    Log regime    (|eps| >= threshold):
        grad_eps = c * eps / (eps^2    + delta)      # standard log derivative
    grad_N   = -1

    where:
        c         = 2 / ln(2) ~ 2.885
        threshold = 1e-3  (Taylor-regime boundary, explicitly chosen)
        delta     = 1e-8  (residual stability, delta << threshold^2)

    Implementation: branchless torch.clamp (SIMD-compatible, no warp divergence)
        denominator = max(eps², threshold²) + delta

Properties:
    - When |eps| >> threshold: grad ~ c/eps (gravitational pull — unchanged)
    - When eps -> 0:           grad -> 0 (stable: linear numerator, bounded denom)
    - C^0 continuous at |eps|=threshold (same denom value on both sides)
    - Peak Lipschitz ≈ c/threshold ≈ 2885 (vs old 14427 — 5x more stable)
    - dL/dN = -1: increasing dimensionality always reduces loss linearly

Rebuttal — Möbius/Poincaré Geometric Fix (Architect proposal, REJECTED):
    The Architect proposed using Möbius addition u⊕v in the Poincaré disk
    as a "geometrically pure" alternative to both the RMS hack and the
    Taylor blend. Analysis (Rusty, confirmed):
        - Each Möbius addition requires 3 dot products + 2 norm computations
          + polynomial division ≈ 15-30 FLOPs per element
        - Standard FMA (the accepted fix): 1 FMA per element
        - Overhead at n=4096 tokens: 15×4096 = 61K extra FLOPs
        - Kills tensor core utilization (tensor cores expect contiguous FMA chains)
        - Poincaré curvature requires tuning an additional κ hyperparameter
    Verdict: mathematically beautiful, engineering suicide. The Taylor-blend
    and local analytic scalar achieve the same mathematical soundness with
    hardware-native operations. Poincaré can be explored in future work
    as a geometric regularizer, NOT as a hot-path attention operation.

Geometric Interpretation (Architect's Directive):
    The loss surface is a PSEUDOSPHERE (tractrix surface of revolution).
    Far from the target: nearly flat (fast sliding, ignoring noise).
    Near the target: vertical gravitational well (solution is inescapable).
    The delta regularization rounds the bottom of the well to prevent
    the optimizer from piercing the loss surface.

Hardware Note (Optimizer's Directive):
    The element-wise nature of this loss (no reduction denominator) means
    it maps perfectly to fused GPU kernels. Each element is computed
    independently — ideal for CUDA/Triton fusion (future optimization).

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
import torch.nn as nn
from typing import Optional, Any, Dict

# Regularized gradient constants (Mathematician's Audit Rev.2)
_GRAD_C = 2.0 / math.log(2.0)           # 2.8853900817779268
_GRAD_DELTA = 1e-8                       # Residual stability (δ << threshold²)
_GRAD_TAYLOR_THRESHOLD = 1e-3            # Taylor-regime boundary |ε| < this
_GRAD_TAYLOR_THRESHOLD_SQ = 1e-6        # threshold² (C⁰ continuity floor)
_LOG2_M_DEFAULT = 0.0                    # log2(1.0) = 0.0


class QALFLoss(torch.autograd.Function):
    """
    Quantum-Amplitude Loss Function — autograd.Function implementation.

    This is the mathematically corrected implementation per the AQINN expert
    review. The backward pass uses the regularized Jacobian to prevent
    gradient explosion at eps = 0.

    Forward:  L = 2 + 2*log2|eps| + log2(M) - N
    Backward: grad_eps = c * eps / (eps^2 + delta)
              grad_N   = -1
    """

    @staticmethod
    def forward(ctx, epsilon: torch.Tensor, N: torch.Tensor, M: float = 1.0) -> torch.Tensor:
        """
        Forward pass: compute QALF loss value.

        Args:
            epsilon: Error tensor (deviation from target). Can be any real value.
            N: Effective dimensionality tensor (from N-Annealing masks).
            M: Target volume multiplier (default 1.0, log2(1)=0).

        Returns:
            Loss tensor: L = 2 + 2*log2|eps| + log2(M) - N
        """
        # Protect log from singularity: clamp |eps| >= 1e-12
        eps_safe = epsilon.abs().clamp(min=1e-12)
        ctx.save_for_backward(epsilon, eps_safe, N)
        ctx.M = M

        # L = 2 + 2*log2|eps| + log2(M) - N
        log2_M = math.log2(M) if M > 0 else _LOG2_M_DEFAULT
        loss = 2.0 + 2.0 * torch.log2(eps_safe) + log2_M - N
        return loss

    @staticmethod
    def backward(ctx, grad_output: torch.Tensor):
        """
        Backward pass: piecewise Taylor-blend gradient (Mathematician Rev.2).

        Taylor regime  (|ε| < threshold):
            grad = c · ε / (threshold² + δ)    — linear in ε, gradient = 0 at origin
        Log regime     (|ε| ≥ threshold):
            grad = c · ε / (ε²     + δ)        — standard log derivative

        C⁰ continuity at |ε| = threshold is exact (same denominator value).
        Branchless: torch.clamp computes both, selects by inequality — no warp
        divergence (Rusty's directive: SIMD-compatible, no conditional branches).

        grad_N = -grad_output  (unchanged: dL/dN = -1)

        Previous implementation used +1e-8 denominator — this was an
        engineering hack (Mathematician's Audit objection). The Taylor-blend
        makes the transition point explicit and mathematically derived.
        """
        epsilon, eps_safe, N = ctx.saved_tensors

        # Piecewise gradient via branchless denominator clamp (Rusty: no warp div)
        # denominator = max(ε², threshold²) + δ
        # → for |ε| < threshold: uses threshold² (Taylor floor, linear in ε)
        # → for |ε| ≥ threshold: uses ε²       (standard log derivative)
        eps_sq_floored = torch.clamp(epsilon.pow(2), min=_GRAD_TAYLOR_THRESHOLD_SQ)
        grad_epsilon = grad_output * (
            _GRAD_C * epsilon / (eps_sq_floored + _GRAD_DELTA)
        )

        # Gradient for N: always -1 (linear reduction)
        grad_N = -grad_output

        # No gradient for M (scalar constant)
        return grad_epsilon, grad_N, None


class QALFLossLayer(nn.Module):
    """
    nn.Module wrapper for QALF — convenient integration into PyTorch models.

    Usage:
        loss_fn = QALFLossLayer()
        loss = loss_fn(epsilon, N_eff)

    The N parameter is typically provided by an NAnnealingModule's
    effective_dimension() method.

    Topological Penalty — Rev.3 Quadratic (Mathematician's Final Fix):
        Linear λN creates a "dead attractor" (∂L/∂N = -1+λ = 0 for all N at λ=1).
        N-Annealing would freeze instantly.

        Quadratic λN² creates TRUE morphogenesis:
            L_total = L_QALF + λ·N_eff²
            ∂L_total/∂N_eff = -1 + 2λN_eff

        Equilibrium point: N* = 1 / (2λ)
            - For N < N*: gradient < 0 → N expands (beneficial)
            - For N > N*: gradient > 0 → N compresses (wasteful dims pruned)
            - At N = N*: gradient = 0 → stable equilibrium

        Recommended λ values by target N*:
            λ=0.005  → N*=100   (large model, room to grow)
            λ=0.01   → N*=50    (medium model)
            λ=0.05   → N*=10    (edge/STM32 deployment)
            λ=0.0    → no penalty (backward compatible)
    """

    def __init__(self, M: float = 1.0, topological_lambda: float = 0.0):
        """
        Args:
            M: Target volume multiplier (default 1.0).
            topological_lambda: Quadratic topological penalty λ.
                0.0 = no penalty (backward compatible).
                0.01 = equilibrium at N*=50 (recommended for medium models).
                0.05 = equilibrium at N*=10 (edge deployment).
                N* = 1 / (2λ)
        """
        super().__init__()
        self.M = M
        self.topological_lambda = topological_lambda

    def forward(
        self,
        epsilon: torch.Tensor,
        N: torch.Tensor,
        M: Optional[float] = None,
    ) -> torch.Tensor:
        """
        Compute QALF loss with optional Quadratic Topological Penalty.

        Args:
            epsilon: Error tensor (prediction - target, or any error measure).
            N: Effective dimensionality (scalar tensor from N-Annealing).
            M: Override target volume (uses constructor default if None).

        Returns:
            Scalar loss tensor.
            If topological_lambda > 0: L_total = L_QALF + λ·N_eff²
            Gradient: ∂L_total/∂N_eff = -1 + 2λN_eff
            Equilibrium: N* = 1/(2λ)
        """
        m = M if M is not None else self.M
        loss = QALFLoss.apply(epsilon, N, m)
        # Quadratic Topological Penalty: true morphogenesis, not dead attractor
        # ∂(λN²)/∂N = 2λN → equilibrium at N* = 1/(2λ)
        if self.topological_lambda > 0.0:
            loss = loss + self.topological_lambda * N * N
        return loss


def qalf_loss_scalar(epsilon: float, N: float, M: float = 1.0) -> float:
    """
    Pure-Python QALF loss for non-tensor contexts (debugging, analysis).

    Args:
        epsilon: Error value (scalar).
        N: Effective dimensionality (scalar).
        M: Target volume multiplier.

    Returns:
        Loss value: L = 2 + 2*log2|eps| + log2(M) - N
    """
    eps_safe = max(abs(epsilon), 1e-12)
    log2_M = math.log2(M) if M > 0 else 0.0
    return 2.0 + 2.0 * math.log2(eps_safe) + log2_M - N


def qalf_gradient_eps(epsilon: float) -> float:
    """
    Pure-Python piecewise Taylor-blend gradient of QALF w.r.t. epsilon.

    Uses branchless clamping (matches the Tensor backward path):
        denom = max(ε², threshold²) + δ
        grad  = c · ε / denom

    Args:
        epsilon: Error value (scalar).

    Returns:
        Taylor-blend gradient: c * eps / (max(eps², threshold²) + delta)
    """
    eps_sq_floored = max(epsilon * epsilon, _GRAD_TAYLOR_THRESHOLD_SQ)
    return _GRAD_C * epsilon / (eps_sq_floored + _GRAD_DELTA)


# ── Lipschitz Stability Analysis (Mathematician's Warning) ──────────────────
#
# QALF is Non-Lipschitz near ε=0: the gradient |c·ε/(ε²+δ)| peaks at
# |ε| = sqrt(δ) with value c/(2·sqrt(δ)). For AdamW with momentum, this
# peak can launch parameters past the minimum. These diagnostic tools
# quantify the danger zone and verify the optimizer is handling it.


def qalf_lipschitz_constant(epsilon: float) -> float:
    """
    Local Lipschitz constant of QALF at a given epsilon (Taylor-blend regime).

    Equals |dL/dε| = |c · ε / (max(ε², threshold²) + δ)|.
    Global supremum ≈ c / threshold ≈ 2885 (at |ε| = threshold = 1e-3),
    vs the previous c / (2·sqrt(δ)) ≈ 14427. 5× more stable.

    Args:
        epsilon: Error value (scalar).

    Returns:
        Absolute gradient magnitude (Lipschitz constant at this point).
    """
    return abs(qalf_gradient_eps(epsilon))


def qalf_effective_step_size(epsilon: float, base_lr: float) -> float:
    """
    Effective step size when using Mathematician's LR coupling: η_t = η_0 · |ε|.

    The update becomes:
        ΔW = -(η_0·|ε|) · (c·ε/(ε²+δ)) · ∇ε ≈ -(2·η_0/ln2) · sign(ε) · ∇ε

    For |ε| >> sqrt(δ), this is approximately constant (2·η_0/ln2).
    This function returns the actual effective step at any ε.

    Args:
        epsilon: Current error value.
        base_lr: Base learning rate η_0.

    Returns:
        Effective step size |η_t · dL/dε|.
    """
    dynamic_lr = base_lr * abs(epsilon)
    grad_mag = qalf_lipschitz_constant(epsilon)
    return dynamic_lr * grad_mag


def qalf_stability_report(
    epsilon_current: float,
    base_lr: float = 0.01,
) -> Dict[str, Any]:
    """
    Comprehensive QALF stability diagnostic report.

    Call during training to detect Lipschitz violations, verify
    optimizer safety, and monitor convergence regime.

    Args:
        epsilon_current: Current training error value.
        base_lr: Base learning rate being used.

    Returns:
        Dictionary with stability metrics:
            - lipschitz_constant: local |dL/dε|
            - peak_lipschitz: maximum possible (at |ε|=threshold ≈ 2885)
            - danger_zone: True if within 10x of peak Lipschitz
            - effective_step: actual step size with LR coupling
            - constant_step_asymptote: theoretical limit (2·η_0/ln2)
            - regime: 'safe', 'approaching_target', or 'taylor_regime'
    """
    import math as _math

    lip = qalf_lipschitz_constant(epsilon_current)
    # Peak Lipschitz occurs at |ε| = threshold (Taylor-blend boundary)
    # = c * threshold / (threshold² + δ) ≈ c / threshold
    peak_lip = _GRAD_C * _GRAD_TAYLOR_THRESHOLD / (
        _GRAD_TAYLOR_THRESHOLD_SQ + _GRAD_DELTA
    )
    eff_step = qalf_effective_step_size(epsilon_current, base_lr)
    asymptote = 2.0 * base_lr / _math.log(2.0)

    eps_abs = abs(epsilon_current)
    # Regime boundaries based on Taylor-blend threshold (not sqrt(δ))
    if eps_abs > 10.0 * _GRAD_TAYLOR_THRESHOLD:
        regime = "safe"                # gradient ~ c/ε, well-behaved
    elif eps_abs > _GRAD_TAYLOR_THRESHOLD:
        regime = "approaching_target"  # gradient growing, watch momentum
    else:
        regime = "taylor_regime"       # near origin, linear gradient (bounded)

    return {
        "lipschitz_constant": round(lip, 4),
        "peak_lipschitz": round(peak_lip, 2),
        "danger_zone": lip > peak_lip * 0.1,  # within 10x of peak
        "effective_step": round(eff_step, 6),
        "constant_step_asymptote": round(asymptote, 6),
        "regime": regime,
        "epsilon": epsilon_current,
    }
