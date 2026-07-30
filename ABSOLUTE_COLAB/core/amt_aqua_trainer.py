"""
AMTAQUATrainer — Maekawa Gradient Quorums for the Real AQUA-LM Stack
====================================================================
Integration bridge (Session 192): AMT ETAP-1 engine (core/maekawa_quorum,
core/fdc_scheduler, core/amt_trainer) x AQUALMTrainer (core/aqua_lm_trainer).

Where ETAP-1 certified a toy linear-regression model, this module runs the
FULL AMT pipeline on the actual 4-phase AQUA-LM trainer:

    P simulated nodes (one process), each with its own data shard
        |
        v  per node: forward AQUA-LM -> CE + alpha*QALF + lambda*N^2 -> backward
    flat torch gradient g_i
        |
        v  AQUA gradient score S_i = cos^2(2*eps(g_i, g_ref)*tau*theta_1)
    Maekawa quorum serialization  (EXACT message counting, O(sqrt(P)))
        |
        v  Oracle -> Judge (SHA-256 + Zakartovanist Z >= 5)  -> ISTINISelfHeal
    optimizer.step() per CERTIFIED update, in CS order

Phase synchronization (both run on the same progress p):
    AQUALMTrainer phase 1/2/3/4  <->  FDC phase 0/1/2/3  (5% / 30% / 80%)
    delta_S filter threshold follows core.fdc_scheduler.delta_s_schedule;
    the filter temperature follows tau_schedule (deterministic), while the
    model keeps its own LEARNABLE tau — the two are intentionally separate
    (filter must be deterministic for the Oracle<->Judge bit-for-bit
    reproducibility guarantee).

The gradient filter uses N_FILTER = 1 and the pi/2 phase clamp
(ETAP-1 errata E4/E5).

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026 (Session 192)
Classification: ULTRA-SECRET
"""

from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence, Tuple

import torch

from core.aqua_lm_trainer import AQUALMTrainer, AQUATrainerConfig
from core.fdc_scheduler import delta_s_schedule, fractal_depth, tau_schedule
from core.amt_trainer import (
    HEAL_MAX_ATTEMPTS,
    N_FILTER,
    Z_MIN_DEFAULT,
    ISTINISelfHeal,
    Judge,
    Oracle,
    component_median,
    v_scale,
)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@dataclass
class AMTAQUAStepReport:
    """Metrics of ONE distributed AMT step (P node updates)."""
    step: int
    phase: int                      # AQUALMTrainer phase 1..4
    context_length: int
    node_losses: List[float]
    mean_loss: float
    accepted: int
    rejected: int
    healed: int
    delta_S: float
    filter_tau: float
    N: float
    tau: float                      # learnable model tau


@dataclass
class AMTAQUARunReport:
    """Cumulative metrics across a training run."""
    P: int
    steps: int = 0
    loss_history: List[float] = field(default_factory=list)
    accepted: int = 0
    rejected: int = 0
    healed: int = 0


# ---------------------------------------------------------------------------
# Trainer
# ---------------------------------------------------------------------------

class AMTAQUATrainer:
    """
    Distributed (P-node simulated) AMT training of an AQUA-LM model.

    The model contract is the same as AQUALMTrainer's:
        logits, attention_weights = model(inputs, N=float, tau=float)

    Usage:
        trainer = AMTAQUATrainer(model, AQUATrainerConfig(...), P=4)
        report = trainer.train_step([batch_node0, ..., batch_node3])

    Each batch is (B, L+1) token ids, exactly as AQUALMTrainer.train_step.

    `corrupt_node` (test/adversarial hook): that node's gradient is
    multiplied by -5 before certification — Oracle<->Judge must catch it.
    """

    def __init__(
        self,
        model: torch.nn.Module,
        config: AQUATrainerConfig,
        P: int = 4,
        z_min: int = Z_MIN_DEFAULT,
        ema_beta: float = 0.8,
        corrupt_node: Optional[int] = None,
        grad_transform: Optional[Callable[[int, List[float]], List[float]]] = None,
    ):
        if P < 1:
            raise ValueError("P must be >= 1")
        self.inner = AQUALMTrainer(model, config)
        self.P = P
        self.oracle = Oracle()
        self.judge = Judge(z_min=z_min)
        self.healer = ISTINISelfHeal(max_attempts=HEAL_MAX_ATTEMPTS)
        self.ema_beta = ema_beta
        self.corrupt_node = corrupt_node
        self.grad_transform = grad_transform
        self.grad_ref: Optional[List[float]] = None    # EMA of applied grads
        self.update_ema: Optional[List[float]] = None  # EMA of applied deltas
        self.run_report = AMTAQUARunReport(P=P)

    # -- parameter/gradient plumbing -----------------------------------------

    @property
    def _params(self) -> List[torch.nn.Parameter]:
        return [p for g in self.inner.optimizer.param_groups
                for p in g["params"]]

    def flat_gradient(self) -> List[float]:
        """Flatten current .grad of all trainable params into one list."""
        out: List[float] = []
        for p in self._params:
            if p.grad is None:
                out.extend([0.0] * p.numel())
            else:
                out.extend(p.grad.detach().flatten().tolist())
        return out

    def load_gradient(self, flat: Sequence[float]) -> None:
        """Inverse of flat_gradient: write a flat vector back into .grad."""
        expected = sum(p.numel() for p in self._params)
        if len(flat) != expected:
            raise ValueError(f"gradient length {len(flat)} != {expected}")
        i = 0
        for p in self._params:
            n = p.numel()
            seg = torch.tensor(
                list(flat[i:i + n]), dtype=p.dtype, device=p.device
            ).reshape(p.shape)
            p.grad = seg
            i += n

    # -- per-node local gradient ----------------------------------------------

    def _node_loss_and_gradient(
        self, node: int, batch: torch.Tensor
    ) -> Tuple[float, List[float]]:
        inner = self.inner
        ctx_len = min(inner.get_context_length(), batch.shape[1] - 1)
        inputs = batch[:, :ctx_len]
        targets = batch[:, 1:ctx_len + 1]
        logits, attention_weights = inner.model(
            inputs, N=float(inner.N.item()), tau=float(inner.tau.item())
        )
        loss = inner.compute_loss(logits, targets, attention_weights)
        inner.optimizer.zero_grad()
        loss.backward()
        grad = self.flat_gradient()
        inner.optimizer.zero_grad()
        if node == self.corrupt_node:
            grad = v_scale(-5.0, grad)  # adversarial node
        if self.grad_transform is not None:
            grad = self.grad_transform(node, grad)
        return float(loss.item()), grad

    # -- certified apply ---------------------------------------------------------

    def _apply_gradient(self, g_eff: List[float]) -> None:
        """Load certified gradient and take one optimizer step
        (replicates AQUALMTrainer.train_step apply semantics)."""
        inner = self.inner
        self.load_gradient(g_eff)
        # Phase 4: N frozen (doctrine §10)
        if inner.phase == 4 and inner.n_log.grad is not None:
            inner.n_log.grad.zero_()
        torch.nn.utils.clip_grad_norm_(self._params, inner.config.grad_clip)
        inner.optimizer.step()
        inner.optimizer.zero_grad()

    def _update_refs(self, g_eff: List[float], delta_w: List[float]) -> None:
        if self.grad_ref is None or self.update_ema is None:
            self.grad_ref = list(g_eff)
            self.update_ema = list(delta_w)
            return
        b = self.ema_beta
        self.grad_ref = [b * r + (1 - b) * g
                         for r, g in zip(self.grad_ref, g_eff)]
        self.update_ema = [b * r + (1 - b) * d
                           for r, d in zip(self.update_ema, delta_w)]

    # -- the distributed step ------------------------------------------------------

    def train_step(self, node_batches: Sequence[torch.Tensor]) -> AMTAQUAStepReport:
        """
        One AMT step: P local gradients -> AQUA filter -> Oracle->Judge certification -> per-update apply.
        Advances the inner 4-phase schedule by exactly ONE global step.
        """
        if len(node_batches) != self.P:
            raise ValueError(f"expected {self.P} node batches, got {len(node_batches)}")

        inner = self.inner
        p = inner.progress
        delta_s = delta_s_schedule(p)
        filter_tau = tau_schedule(p)
        depth = fractal_depth(max(float(inner.N.item()), 1.0))

        # 1. Local gradients (computed at the SAME theta — step start).
        losses: List[float] = []
        grads: List[List[float]] = []
        for i, batch in enumerate(node_batches):
            loss_i, grad_i = self._node_loss_and_gradient(i, batch)
            losses.append(loss_i)
            grads.append(grad_i)

        # 2. Robust bootstrap reference (median — ETAP-1 poisoning fix).
        if self.grad_ref is None:
            self.grad_ref = component_median(grads)

        accepted = rejected = healed = 0
        
        # 3. Certified application in sequence.
        for node in range(self.P):
            grad = grads[node]
            # lr=1.0 => packet certifies the GRADIENT itself
            # (delta_w = -g); Adam owns the actual step size.
            packet = self.oracle.propose(
                grad, self.grad_ref, lr=1.0,
                tau=filter_tau, N=N_FILTER, depth=depth,
            )
            applied = False
            attempt = 0
            while True:
                ok, _z = self.judge.verdict(packet, delta_s)
                if ok:
                    g_eff = v_scale(-1.0, packet.delta_w)
                    self._apply_gradient(g_eff)
                    self._update_refs(g_eff, packet.delta_w)
                    accepted += 1
                    if attempt > 0:
                        healed += 1
                    applied = True
                    break
                healed_packet = self.healer.heal(
                    packet, self.update_ema, attempt,
                    self.grad_ref, filter_tau, N_FILTER, depth,
                )
                if healed_packet is None:
                    break
                packet = healed_packet
                attempt += 1
            if not applied:
                rejected += 1

        # 5. Advance the 4-phase schedule by one global step.
        inner.global_step += 1

        report = AMTAQUAStepReport(
            step=inner.global_step,
            phase=inner.phase,
            context_length=inner.get_context_length(),
            node_losses=losses,
            mean_loss=sum(losses) / len(losses),
            accepted=accepted,
            rejected=rejected,
            healed=healed,
            delta_S=delta_s,
            filter_tau=filter_tau,
            N=float(inner.N.item()),
            tau=float(inner.tau.item()),
        )

        rr = self.run_report
        rr.steps += 1
        rr.loss_history.append(report.mean_loss)
        rr.accepted += accepted
        rr.rejected += rejected
        rr.healed += healed
        return report

    # -- convenience loop ------------------------------------------------------------

    def train(
        self,
        node_batches: Sequence[torch.Tensor],
        steps: int,
    ) -> AMTAQUARunReport:
        """Run `steps` AMT steps on fixed per-node shards (memorization /
        smoke-training loop; for real datasets call train_step per batch)."""
        for _ in range(steps):
            self.train_step(node_batches)
        return self.run_report

    # -- diagnostics ----------------------------------------------------------------

    def convergence_report(self) -> dict:
        """Inner doctrine §15 metrics + AMT distributed metrics."""
        rep = dict(self.inner.convergence_report())
        rep["accepted"] = self.run_report.accepted
        rep["rejected"] = self.run_report.rejected
        rep["healed"] = self.run_report.healed
        return rep
