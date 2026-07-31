"""
AQUALMTrainer — Monolithic Engine 3 Doctrine
============================================
AQUA Doctrine: Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution.

This module replaces the legacy stochastic gradient descent (SGD/Adam) with
Direct Analytical Inversion (HPS), integrates Phase Voltage (PV) expansion,
and implements PagedGroverCache eviction in a single autonomous monolith.

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 26, 2026
Classification: ULTRA-SECRET
"""

import math
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
import torch
import torch.nn as nn
import torch.nn.functional as F

@dataclass
class AQUATrainerConfig:
    total_steps: int = 1000
    N_init: float = 32.0
    voltage_threshold: float = 0.45    # Phase Voltage Index threshold for expansion
    eviction_threshold: float = 0.5    # PagedGroverCache minimum amplitude threshold
    tau_init: float = 1.0              # Temperature (tau)
    # ── AQUALongContextTrainer fields (doctrine §7-§14, AQUA_DOCTRINE_LONGCONTEXT_2026.md) ──
    target_context_length: int = 4096  # steady-state context length reached by phase 3
    tau_min: float = 0.05              # doctrine §16 "Помилка 5" — tau floor via softplus
    alpha_qalf: float = 0.0            # QALF loss weight (0 = disabled, doctrine default off)
    lambda_N: float = 0.01             # N-annealing regularization weight


def qalf_loss_from_attention(
    attn: torch.Tensor, N: torch.Tensor, tau: torch.Tensor
) -> torch.Tensor:
    """
    QALF loss computed directly from AQUA attention weights (doctrine §4/§14).

    Inverts A = cos²(2·ε·τ·θ_N) back to ε, then applies the QALF formula
    L = 2 + 2·log2|ε| + log2(M) - N, where M is the mean count of
    "relevant" keys per query (amplitude > 0.01).
    """
    theta_N = math.pi / (4 * max(1, int(math.sqrt(N.item() if torch.is_tensor(N) else N))))
    A = attn.clamp(min=1e-6, max=1.0 - 1e-6)
    eps = torch.arccos(torch.sqrt(A)) / (2 * tau * theta_N)
    eps = eps.clamp(min=1e-6, max=1.0)
    M = (attn > 0.01).float().sum(dim=-1).mean().clamp(min=1.0)
    return (2.0 + 2.0 * torch.log2(eps) + torch.log2(M) - N).mean()


class AQUALongContextTrainer:
    """
    Training-loop implementation of AQUA_DOCTRINE_LONGCONTEXT_2026.md §14.

    Separate from `AQUALMTrainer` (Engine 3, hot-cache/eviction monolith
    above) on purpose: the doctrine's §14 pseudocode names its class
    `AQUALMTrainer` too, but describes an incompatible API (model-aware
    constructor, nn.Parameter log-parameterized N/tau, a 4-phase context
    schedule driven by `global_step`) — reusing the same class would have
    broken Engine 3's already-verified `test_monolith_trainer.py` (49/49
    on GPU). This class is the doctrine-faithful implementation instead.
    """

    def __init__(self, model: nn.Module, config: AQUATrainerConfig):
        self.model = model
        self.config = config
        self.global_step = 0

        self.n_log = nn.Parameter(torch.tensor(math.log(config.N_init)))
        self.tau_log = nn.Parameter(torch.tensor(math.log(config.tau_init)))

    @property
    def N(self) -> torch.Tensor:
        return torch.exp(self.n_log)

    @property
    def tau(self) -> torch.Tensor:
        # softplus keeps tau > 0; + tau_min enforces doctrine §16 "Помилка 5" floor
        return F.softplus(self.tau_log) + self.config.tau_min

    @property
    def phase(self) -> int:
        """4-phase schedule (doctrine §7-§10): 0-5% / 5-30% / 30-80% / 80-100%."""
        pct = self.global_step / max(1, self.config.total_steps)
        if pct < 0.05:
            return 1
        if pct < 0.30:
            return 2
        if pct < 0.80:
            return 3
        return 4

    def get_context_length(self) -> int:
        """Linear ramp 512 -> target_context_length over phase 2, doctrine §14."""
        pct = self.global_step / max(1, self.config.total_steps)
        if pct < 0.05:
            return 512
        if pct < 0.30:
            return int(512 + (4096 - 512) * (pct - 0.05) / 0.25)
        return self.config.target_context_length

    def compute_loss(
        self,
        logits: torch.Tensor,
        targets: torch.Tensor,
        attention_weights: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        L_ce = F.cross_entropy(logits.view(-1, logits.size(-1)), targets.view(-1))
        if attention_weights is not None and self.config.alpha_qalf > 0:
            L_qalf = qalf_loss_from_attention(attention_weights, self.N, self.tau)
            L_qalf = L_qalf * self.config.alpha_qalf
        else:
            L_qalf = torch.tensor(0.0, device=logits.device)
        L_N = self.config.lambda_N * self.N ** 2
        return L_ce + L_qalf + L_N

    def convergence_report(self) -> Dict[str, Any]:
        return {
            "N": self.N.item(),
            "tau": self.tau.item(),
            "phase": self.phase,
            "global_step": self.global_step,
            "context_length": self.get_context_length(),
        }

class AQUALMTrainer:
    """
    Монолітний двигун AQUA (Engine 3).
    Відмовляється від torch.optim на користь Аналітичної Інверсії (HPS) за час O(1).
    Вбудовані механізми: Топологічна Експансія (PV) та Кешування (PagedGroverCache).
    """

    def __init__(self, config: AQUATrainerConfig):
        self.config = config
        self.N = float(config.N_init)
        self.tau = float(config.tau_init)
        self.theta_N = self._calculate_theta(self.N)
        
        # Гарячий кеш: зберігає токени та їхні фазові стани (ε)
        self.hot_cache: List[Dict[str, Any]] = []
        self.global_step = 0
        self.total_processed_tokens = 0
        self.evicted_tokens_count = 0

    def _calculate_theta(self, n_qubits: float) -> float:
        """Канонічний кут Гровера"""
        sqrt_n = math.floor(math.sqrt(n_qubits))
        denominator = 4.0 * max(1.0, float(sqrt_n))
        return math.pi / denominator

    def calculate_phase_voltage(self, ideal_epsilons: torch.Tensor) -> bool:
        """Перевірка Індексу Фазової Напруги (PV)"""
        max_voltage = torch.max(torch.abs(ideal_epsilons)).item()
        return max_voltage >= self.config.voltage_threshold

    def execute_topological_expansion(self, expansion_k: float = 1.0):
        """Автономне розширення N -> N+k з математичним 'розтягуванням' фаз"""
        old_N = self.N
        old_theta = self.theta_N
        
        self.N += expansion_k
        self.theta_N = self._calculate_theta(self.N)
        
        expansion_factor = old_theta / self.theta_N
        
        # Перерахунок фаз для всіх токенів у кеші (Топологічна Інваріантність)
        for item in self.hot_cache:
            item["epsilon"] *= expansion_factor

    def trigger_grover_eviction(self) -> float:
        """
        Витіснення сміття за допомогою розрахунку амплітуд Гровера.
        Повертає відсоток стиснення пам'яті.
        """
        crystallized_cache = []
        evicted_in_step = 0
        
        for item in self.hot_cache:
            eps = item["epsilon"]
            # P = cos^2(2 * ε * τ * θ_N)
            amplitude = math.cos(2.0 * eps * self.tau * self.theta_N) ** 2
            
            if amplitude >= self.config.eviction_threshold:
                item["amplitude"] = amplitude
                crystallized_cache.append(item)
            else:
                evicted_in_step += 1
                self.evicted_tokens_count += 1
                
        self.hot_cache = crystallized_cache
        
        total = len(self.hot_cache) + evicted_in_step
        compression_ratio = (evicted_in_step / total) * 100 if total > 0 else 0.0
        return compression_ratio

    def train_step(self, data_stream: List[Tuple[str, float]]) -> dict:
        """
        Обробка безперервного потоку даних (O(1) HPS Інверсія).
        Замінює loss.backward() та optimizer.step().
        """
        self.global_step += 1
        self.total_processed_tokens += len(data_stream)
        
        new_epsilons = []
        
        # 1. HPS Інверсія (O(1))
        for token_id, p_target in data_stream:
            p_safe = max(0.0, min(1.0, p_target))
            # eps = arccos(sqrt(P)) / (2 * tau * theta_N)
            eps_ideal = math.acos(math.sqrt(p_safe)) / (2.0 * self.tau * self.theta_N)
            new_epsilons.append(eps_ideal)
            self.hot_cache.append({"id": token_id, "epsilon": eps_ideal})
            
        eps_tensor = torch.tensor(new_epsilons)
        
        # 2. Моніторинг Напруги (PV)
        expansion_triggered = False
        pv_index = torch.max(torch.abs(eps_tensor)).item()
        if pv_index >= self.config.voltage_threshold:
            self.execute_topological_expansion(expansion_k=1.0)
            expansion_triggered = True
            
        # 3. PagedGroverCache Евікція
        compression_ratio = self.trigger_grover_eviction()
        
        # 4. Телеметрія
        return self.convergence_report(pv_index, expansion_triggered, compression_ratio)

    def convergence_report(self, pv_index: float, expanded: bool, compression: float) -> dict:
        """Звіт про стан монолітного двигуна"""
        return {
            "step": self.global_step,
            "N": self.N,
            "tau": self.tau,
            "hot_cache_size": len(self.hot_cache),
            "phase_voltage": pv_index,
            "expansion_triggered": expanded,
            "compression_ratio_pct": compression,
            "total_evicted": self.evicted_tokens_count
        }
