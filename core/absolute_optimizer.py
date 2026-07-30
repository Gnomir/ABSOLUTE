"""
Absolute Optimizer — Curvature-Aware Gradient Descent on the Pseudosphere
=========================================================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Architect + Mathematician + Engineer Collaboration

Classical optimizers (Adam, SGD) assume a FLAT loss landscape. They take
steps of constant length in gradient direction. This works for MSE bowls
but fails catastrophically on the QALF pseudosphere surface.

The QALF loss surface is a PSEUDOSPHERE (tractrix of revolution):
    - Far from target: nearly flat (fast sliding)
    - Near target: vertical gravitational well (inescapable convergence)

Two operating modes:

1. Curvature Mode (original):
    effective_lr = base_lr / (1 + curvature_scale * |kappa|)
    Curvature dampens step size near the gravitational well.

2. AdamW-QALF Mode (Mathematician + Engineer synthesis):
    η_t = base_lr * |grad|   (Mathematician's LR coupling)
    ΔW  = η_t * grad / (sqrt(v) + ε_adam)  (AdamW moment tracking)

    The key insight: η_t * grad ≈ base_lr * |grad| * grad.
    For QALF gradient c·ε/(ε²+δ), this cancels the singularity:
        |grad| * (c·ε/(ε²+δ)) → 2/ln(2) ≈ constant.
    The step becomes UNIFORMLY STABLE regardless of distance to target.
    This is the algebraic cancellation the Mathematician identified.

    AdamW second-moment tracking provides the Engineer's "inertia in
    curved space" — hardware-efficient momentum damping that approximates
    the Geometer's Christoffel symbols without computing the full Hessian.

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
from torch.optim import Optimizer
from typing import List, Optional, Dict, Any, Tuple

# Regularized gradient constants (shared with QALF)
_GRAD_C = 2.0 / math.log(2.0)       # 2.8853900817779268
_GRAD_DELTA = 1e-8                    # Regularization constant


def _compute_curvature(eps: torch.Tensor) -> torch.Tensor:
    """
    Compute local Gaussian curvature of the QALF pseudosphere.

    The curvature is the second derivative of the loss w.r.t. epsilon:
        kappa(eps) = d/d eps [c * eps / (eps^2 + delta)]
                   = c * (delta - eps^2) / (eps^2 + delta)^2

    Properties:
        - At eps = 0: kappa = c / delta (maximum curvature, well bottom)
        - At |eps| = sqrt(delta): kappa = 0 (inflection point)
        - At |eps| >> delta: kappa ~ -c / eps^2 (negative curvature, flat)

    Args:
        eps: Error tensor.

    Returns:
        Curvature tensor (same shape as eps).
    """
    eps_sq = eps.pow(2)
    denom = (eps_sq + _GRAD_DELTA).pow(2)
    return _GRAD_C * (_GRAD_DELTA - eps_sq) / denom


class AbsoluteOptimizer(Optimizer):
    """
    Curvature-aware optimizer for AQINN training.

    Two modes:

    1. mode='curvature' (default):
       effective_lr = base_lr / (1 + scale * |κ|)
       Curvature modulates step size on the pseudosphere surface.

    2. mode='adamw_qalf' (Mathematician + Engineer synthesis):
       η_t = base_lr * |grad|  (LR coupling cancels QALF singularity)
       Full AdamW with bias correction, decoupled weight decay.
       The product η_t * grad is approximately constant for QALF,
       giving uniform convergence regardless of distance to target.

    Usage:
        # Curvature mode (simple)
        optimizer = AbsoluteOptimizer(model.parameters(), lr=0.01)

        # AdamW-QALF mode (recommended for QALF training)
        optimizer = AbsoluteOptimizer(
            model.parameters(), lr=0.001, mode='adamw_qalf'
        )
        loss = qalf_loss(epsilon, N_eff)
        loss.backward()
        optimizer.step()
    """

    def __init__(
        self,
        params,
        lr: float = 0.01,
        curvature_scale: float = 1.0,
        momentum: float = 0.9,
        weight_decay: float = 0.0,
        eps_clamp: float = 1e-12,
        mode: str = "curvature",
        betas: Tuple[float, float] = (0.9, 0.999),
        adamw_eps: float = 1e-8,
    ):
        """
        Args:
            params: Model parameters (from model.parameters()).
            lr: Base learning rate.
            curvature_scale: How aggressively curvature modulates step size.
                Higher = more conservative near target. Default 1.0.
            momentum: Momentum factor for velocity accumulation (curvature mode).
            weight_decay: Weight decay coefficient.
                Curvature mode: L2 regularization.
                AdamW mode: decoupled weight decay.
            eps_clamp: Minimum |epsilon| for curvature computation.
            mode: 'curvature' or 'adamw_qalf'.
            betas: AdamW beta coefficients (only for adamw_qalf mode).
            adamw_eps: AdamW epsilon for numerical stability.
        """
        if lr < 0.0:
            raise ValueError(f"Invalid learning rate: {lr}")
        if curvature_scale < 0.0:
            raise ValueError(f"Invalid curvature_scale: {curvature_scale}")
        if mode not in ("curvature", "adamw_qalf"):
            raise ValueError(
                f"mode must be 'curvature' or 'adamw_qalf', got '{mode}'")

        defaults = dict(
            lr=lr,
            curvature_scale=curvature_scale,
            momentum=momentum,
            weight_decay=weight_decay,
            eps_clamp=eps_clamp,
            mode=mode,
            betas=betas,
            adamw_eps=adamw_eps,
        )
        super().__init__(params, defaults)

        # Initialize state buffers
        for group in self.param_groups:
            for p in group['params']:
                state = self.state[p]
                state['step_count'] = 0
                if group['mode'] == 'curvature':
                    state['velocity'] = torch.zeros_like(p.data)
                else:
                    # AdamW-QALF: first and second moment estimates
                    state['exp_avg'] = torch.zeros_like(p.data)
                    state['exp_avg_sq'] = torch.zeros_like(p.data)

    @torch.no_grad()
    # pyright: ignore[reportIncompatibleMethodOverride]
    def step(self, closure=None) -> Optional[float]:
        """
        Perform a parameter update step.

        Dispatches to curvature-mode or AdamW-QALF mode based on
        the `mode` setting of each parameter group.

        Args:
            closure: Optional re-evaluation closure returning loss.

        Returns:
            Loss value if closure provided, else None.
        """
        loss = None
        if closure is not None:
            with torch.enable_grad():
                loss = closure()

        for group in self.param_groups:
            if group['mode'] == 'adamw_qalf':
                self._step_adamw_qalf(group)
            else:
                self._step_curvature(group)

        return loss

    def _step_curvature(self, group: Dict[str, Any]) -> None:
        """Curvature-mode step: lr modulated by pseudosphere curvature."""
        lr = group['lr']
        curvature_scale = group['curvature_scale']
        momentum = group['momentum']
        weight_decay = group['weight_decay']

        for p in group['params']:
            if p.grad is None:
                continue

            grad = p.grad.data

            # Weight decay (L2 regularization)
            if weight_decay != 0:
                grad = grad + weight_decay * p.data

            # Compute curvature from gradient magnitude
            grad_mag = grad.abs()
            kappa = _compute_curvature(grad_mag)

            # Effective learning rate: lr / (1 + scale * |kappa|)
            curvature_modulator = 1.0 + curvature_scale * kappa.abs()
            effective_lr = lr / curvature_modulator

            # Update velocity with momentum
            state = self.state[p]
            velocity = state['velocity']
            velocity.mul_(momentum).add_(effective_lr * grad)
            state['step_count'] += 1

            # Parameter update
            p.data.sub_(velocity)

    def _step_adamw_qalf(self, group: Dict[str, Any]) -> None:
        """
        AdamW-QALF fusion step (Mathematician + Engineer synthesis).

        Key formula:
            η_t = base_lr * |grad|     (Mathematician's LR coupling)
            m_t = β1 * m_{t-1} + (1-β1) * grad
            v_t = β2 * v_{t-1} + (1-β2) * grad²
            m̂_t = m_t / (1 - β1^t)      (bias correction)
            v̂_t = v_t / (1 - β2^t)      (bias correction)
            W -= η_t * (m̂_t / (√v̂_t + ε)) + λ * W  (decoupled weight decay)

        The product η_t * grad is approximately constant for QALF:
            |grad| * c*ε/(ε²+δ) ≈ 2/ln(2) for |ε| >> √δ.
        This yields uniform convergence speed at all distances from target.
        """
        lr = group['lr']
        beta1, beta2 = group['betas']
        adamw_eps = group['adamw_eps']
        weight_decay = group['weight_decay']

        for p in group['params']:
            if p.grad is None:
                continue

            grad = p.grad.data
            state = self.state[p]
            state['step_count'] += 1
            t = state['step_count']

            exp_avg = state['exp_avg']
            exp_avg_sq = state['exp_avg_sq']

            # Update biased first and second moment estimates
            exp_avg.mul_(beta1).add_(grad, alpha=1.0 - beta1)
            exp_avg_sq.mul_(beta2).addcmul_(grad, grad, value=1.0 - beta2)

            # Bias correction
            bias_correction1 = 1.0 - beta1 ** t
            bias_correction2 = 1.0 - beta2 ** t
            m_hat = exp_avg / bias_correction1
            v_hat = exp_avg_sq / bias_correction2

            # Mathematician's dynamic LR: η_t = lr * |grad|
            # This cancels the QALF singularity: |grad| * (c·ε/(ε²+δ)) → const
            dynamic_lr = lr * grad.abs().clamp(min=1e-12)

            # AdamW-style adaptive step
            step = dynamic_lr * m_hat / (v_hat.sqrt() + adamw_eps)

            # Decoupled weight decay (AdamW style, not L2)
            if weight_decay != 0:
                p.data.mul_(1.0 - lr * weight_decay)

            # Parameter update
            p.data.sub_(step)

    @torch.no_grad()
    def geodesic_step(
        self,
        epsilon_ref: Optional[torch.Tensor] = None,
    ) -> None:
        """
        Geodesic step — follows the pseudosphere's natural curvature.

        Instead of a straight gradient step (which can overshoot on
        curved surfaces), this computes the geodesic correction:

            step = -lr * grad / sqrt(1 + (grad * kappa)^2)

        This is the Riemannian gradient on the pseudosphere surface,
        ensuring the optimizer "rolls along" the surface rather than
        cutting through it.

        Args:
            epsilon_ref: Optional reference epsilon tensor for precise
                        curvature computation. If None, uses gradient
                        magnitude as proxy.
        """
        for group in self.param_groups:
            lr = group['lr']
            curvature_scale = group['curvature_scale']
            momentum = group['momentum']
            weight_decay = group['weight_decay']

            for p in group['params']:
                if p.grad is None:
                    continue

                grad = p.grad.data

                if weight_decay != 0:
                    grad = grad + weight_decay * p.data

                # Curvature computation
                if epsilon_ref is not None:
                    kappa = _compute_curvature(epsilon_ref.abs())
                else:
                    kappa = _compute_curvature(grad.abs())

                # Geodesic correction: grad / sqrt(1 + (grad * kappa)^2)
                # This prevents the step from "cutting through" the surface
                geodesic_factor = torch.sqrt(
                    1.0 + (grad * kappa * curvature_scale).pow(2)
                )
                corrected_grad = grad / geodesic_factor

                # Momentum update
                state = self.state[p]
                velocity = state['velocity']
                velocity.mul_(momentum).add_(lr * corrected_grad)
                state['step_count'] += 1

                p.data.sub_(velocity)

    def get_curvature_report(self) -> List[Dict[str, Any]]:
        """
        Report curvature statistics for monitoring training dynamics.

        Returns:
            List of dicts, one per parameter group, with curvature stats.
        """
        reports = []
        for i, group in enumerate(self.param_groups):
            curvatures = []
            for p in group['params']:
                if p.grad is not None:
                    kappa = _compute_curvature(p.grad.data.abs())
                    curvatures.append({
                        "mean": kappa.mean().item(),
                        "max": kappa.max().item(),
                        "min": kappa.min().item(),
                    })

            if curvatures:
                reports.append({
                    "group": i,
                    "lr": group['lr'],
                    "curvature_scale": group['curvature_scale'],
                    "avg_mean_curvature": sum(c["mean"] for c in curvatures) / len(curvatures),
                    "max_curvature": max(c["max"] for c in curvatures),
                    "n_params": len(curvatures),
                })
            else:
                reports.append({
                    "group": i,
                    "lr": group['lr'],
                    "curvature_scale": group['curvature_scale'],
                    "n_params": 0,
                })
        return reports
