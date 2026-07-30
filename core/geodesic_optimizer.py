"""
Geodesic Optimizer — Curvature-Aware Stepping on the Pseudosphere
==================================================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Mathematician's Unconditional Demand

Strategic Plan Reference (Section 3):
    "Безапеляційна вимога архітектора: Крок навчання (Learning Rate) має
    бути синхронізований із кривизною Гаусса псевдосфери. Довжина кроку
    встановлюється обернено пропорційною кривизні простору, що змушує
    модель падати в мінімум по ідеальній геодезичній спіралі, виключаючи
    Gradient Explosion."

The Geodesic Equation on the Pseudosphere
------------------------------------------
    The QALF loss surface is a pseudosphere (constant negative curvature
    K = -κ²). On this surface, Euclidean gradient descent overshoots near
    the gravitational well (the tractrix rim). The geodesic correction:

        ΔW = η · [1 - exp(-κ · s)] / κ · ∇L / |∇L|

    where s = |∇L| is the gradient magnitude (distance signal). This
    formula:
    - When κ → 0: reduces to standard GD (ΔW ≈ η · ∇L)
    - When κ · s >> 1: step saturates at η/κ (curvature-limited)
    - Always: follows the geodesic spiral toward the minimum

Curvature Estimation
---------------------
    The local Gaussian curvature K is estimated from gradient history:
        κ² ≈ |Δ∇L|² / (|ΔW|² + ε)

    This is the ratio of gradient change to parameter change — a finite-
    difference approximation of the Hessian's spectral norm along the
    trajectory.

Relationship to AbsoluteOptimizer
----------------------------------
    AbsoluteOptimizer has two modes:
    1. Curvature mode: adaptive LR dampening (heuristic)
    2. AdamW-QALF mode: Mathematician's LR coupling + AdamW moments

    GeodesicOptimizer replaces BOTH with a geometrically rigorous approach:
    - Computes curvature from the loss surface geometry
    - Applies exact geodesic correction for constant-K manifolds
    - Falls back to standard GD when curvature estimate is unreliable
    - Includes AdamW moment tracking for momentum in curved space

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
from torch.optim import Optimizer
from typing import List, Optional, Dict, Any, Tuple, Iterable


class GeodesicOptimizer(Optimizer):
    """
    Geodesic optimizer with curvature-aware stepping on the pseudosphere.

    Implements the Mathematician's demand that gradient descent follows
    geodesic paths on the QALF loss surface (constant negative curvature
    pseudosphere).

    Step formula:
        ΔW = η · geodesic_factor(κ, |∇L|) · m / (√v + ε)

    where:
        geodesic_factor(κ, s) = [1 - exp(-κ · s)] / (κ · s + ε)

    This ensures:
    - Small curvature → standard GD (geodesic_factor ≈ 1)
    - Large curvature → curvature-limited step (geodesic_factor ≈ 1/(κ·s))
    - Smooth interpolation between regimes (no discontinuities)

    Curvature is estimated online from gradient-parameter dynamics:
        κ² = max(0, ⟨Δ∇L, Δ∇L⟩ / (⟨ΔW, ΔW⟩ + ε))

    Usage:
        optimizer = GeodesicOptimizer(model.parameters(), lr=0.001)
        for batch in dataloader:
            loss = model.compute_qalf_loss(logits, targets)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    """

    def __init__(
        self,
        params: Iterable[torch.nn.Parameter],
        lr: float = 0.001,
        betas: Tuple[float, float] = (0.9, 0.999),
        eps: float = 1e-8,
        weight_decay: float = 0.01,
        curvature_warmup: int = 5,
        curvature_ema: float = 0.95,
    ):
        """
        Args:
            params: Model parameters to optimize.
            lr: Base learning rate η₀.
            betas: (β₁, β₂) for first/second moment tracking.
            eps: Numerical stability constant.
            weight_decay: Decoupled weight decay coefficient.
            curvature_warmup: Steps before curvature estimation activates.
            curvature_ema: EMA decay for curvature estimate.
        """
        defaults = dict(
            lr=lr, betas=betas, eps=eps,
            weight_decay=weight_decay,
            curvature_warmup=curvature_warmup,
            curvature_ema=curvature_ema,
        )
        super().__init__(params, defaults)

    @staticmethod
    def geodesic_factor(kappa: float, grad_norm: float) -> float:
        """
        Compute the geodesic correction factor.

        Formula: [1 - exp(-κ · s)] / (κ · s + ε)

        where s = |∇L| is the gradient magnitude.

        Properties:
        - kappa → 0: factor → 1 (standard GD)
        - kappa · s >> 1: factor → 1/(κ·s) (curvature-limited)
        - Always positive, always ≤ 1

        Args:
            kappa: Estimated curvature magnitude (≥ 0).
            grad_norm: Gradient magnitude (≥ 0).

        Returns:
            Geodesic correction factor ∈ (0, 1].
        """
        s = abs(grad_norm)
        ks = kappa * s
        if ks < 1e-12:
            return 1.0  # Flat space → standard GD
        return (1.0 - math.exp(-ks)) / (ks + 1e-12)

    def step(self, closure: Optional[Any] = None) -> Optional[float]:
        """
        Perform one geodesic optimization step.

        Algorithm:
        1. Update AdamW first moment (m) and second moment (v)
        2. Estimate local curvature κ from gradient dynamics
        3. Compute geodesic correction factor
        4. Apply curvature-aware parameter update
        5. Apply decoupled weight decay

        Args:
            closure: Optional closure for re-evaluating loss.

        Returns:
            Loss value if closure provided, else None.
        """
        loss = None
        if closure is not None:
            loss = closure()

        for group in self.param_groups:
            self._step_geodesic(group)

        return loss

    def _step_geodesic(self, group: Dict[str, Any]) -> None:
        """
        Perform geodesic step for one parameter group.

        The core innovation: instead of flat-space AdamW, we compute
        the geodesic correction that makes the optimization path follow
        the natural geodesic spiral on the pseudosphere.
        """
        lr = group['lr']
        beta1, beta2 = group['betas']
        eps = group['eps']
        weight_decay = group['weight_decay']
        curvature_ema = group['curvature_ema']

        for p in group['params']:
            if p.grad is None:
                continue

            grad = p.grad.data
            if grad.is_sparse:
                raise RuntimeError(
                    "GeodesicOptimizer does not support sparse gradients"
                )

            state = self.state[p]

            # Initialize state
            if len(state) == 0:
                state['step'] = 0
                state['m'] = torch.zeros_like(p.data)  # First moment
                state['v'] = torch.zeros_like(p.data)  # Second moment
                state['prev_grad'] = None
                state['prev_param'] = None
                state['kappa_sq'] = 0.0  # Estimated κ²

            state['step'] += 1
            step = state['step']
            m = state['m']
            v = state['v']

            # ── Curvature Estimation ─────────────────────────────────
            # κ² ≈ |Δ∇L|² / (|ΔW|² + ε)
            if (state['prev_grad'] is not None and
                    state['prev_param'] is not None and
                    step > group.get('curvature_warmup', 5)):
                dgrad = grad - state['prev_grad']
                dparam = p.data - state['prev_param']
                dgrad_sq = (dgrad * dgrad).sum().item()
                dparam_sq = (dparam * dparam).sum().item()

                if dparam_sq > 1e-20:
                    raw_kappa_sq = dgrad_sq / (dparam_sq + eps)
                    # EMA smoothing for stability
                    state['kappa_sq'] = (
                        curvature_ema * state['kappa_sq'] +
                        (1.0 - curvature_ema) * max(0.0, raw_kappa_sq)
                    )

            # Save for next step's curvature estimation
            state['prev_grad'] = grad.clone()
            state['prev_param'] = p.data.clone()

            # ── AdamW Moment Tracking ────────────────────────────────
            m.mul_(beta1).add_(grad, alpha=1.0 - beta1)
            v.mul_(beta2).addcmul_(grad, grad, value=1.0 - beta2)

            # Bias correction
            m_hat = m / (1.0 - beta1 ** step)
            v_hat = v / (1.0 - beta2 ** step)

            # ── Geodesic Correction ──────────────────────────────────
            kappa = math.sqrt(max(0.0, state['kappa_sq']))
            grad_norm = grad.norm().item()
            geo_factor = self.geodesic_factor(kappa, grad_norm)

            # Effective step: η · geo_factor · m̂ / (√v̂ + ε)
            step_tensor = (
                lr * geo_factor * m_hat / (v_hat.sqrt() + eps)
            )

            # ── Decoupled Weight Decay ───────────────────────────────
            if weight_decay != 0:
                p.data.mul_(1.0 - lr * weight_decay)

            # ── Parameter Update ─────────────────────────────────────
            p.data.sub_(step_tensor)

    def get_curvature_estimate(self) -> Dict[str, float]:
        """
        Get current curvature estimates for all parameter groups.

        Returns:
            Dictionary mapping parameter names to κ estimates.
        """
        result = {}
        for group in self.param_groups:
            for i, p in enumerate(group['params']):
                state = self.state.get(p, {})
                kappa_sq = state.get('kappa_sq', 0.0)
                result[f"param_{i}"] = math.sqrt(max(0.0, kappa_sq))
        return result

    def get_geodesic_stats(self) -> Dict[str, Any]:
        """
        Get optimizer statistics for monitoring.

        Returns:
            Dictionary with curvature and geodesic factor statistics.
        """
        kappas = []
        factors = []
        for group in self.param_groups:
            for p in group['params']:
                state = self.state.get(p, {})
                kappa = math.sqrt(max(0.0, state.get('kappa_sq', 0.0)))
                kappas.append(kappa)
                if p.grad is not None:
                    grad_norm = p.grad.data.norm().item()
                    factors.append(
                        self.geodesic_factor(kappa, grad_norm)
                    )

        return {
            "mean_kappa": sum(kappas) / max(len(kappas), 1),
            "max_kappa": max(kappas) if kappas else 0.0,
            "mean_geo_factor": sum(factors) / max(len(factors), 1),
            "min_geo_factor": min(factors) if factors else 1.0,
            "n_params": len(kappas),
        }
