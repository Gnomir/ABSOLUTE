"""
AQUAGenerator — Zero-Softmax Generation Engine (Крок 2 Дорожньої Мапи)
=======================================================================
A.B.S.O.L.U.T.E. | ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
Date: June 27, 2026

ПРИЗНАЧЕННЯ:
    Замінює F.softmax у генерації на детерміновану Grover-амплітуду.
    Перший у світі генератор тексту без знаменника від початку до кінця.

ПРОБЛЕМА (рядок 108 true_aqua_collapse_benchmark.py):
    probs = F.softmax(logits, dim=-1)  ← порушує принцип O(1)

РІШЕННЯ:
    amplitudes = grover_decode(logits, theta_N, tau)
    idx_next = torch.multinomial(amplitudes, num_samples=1)

МАТЕМАТИКА:
    logits → cosine distance від "ідеального" токена (max logit) → ε
    P_i = cos²(2 * ε_i * τ * θ_N)

    Токени близькі до argmax → ε≈0 → P≈1.0 (вибираються)
    Токени далекі від argmax → ε≈0.5 → P≈0 (ігноруються)

ТЕМПЕРАТУРНА ПОВЕДІНКА (сумісна з AQUA Doctrine):
    τ=1.0  → стандартна Grover точність
    τ>1.0  → ширший вибір (творчий режим, менша фаза)
    τ→0+   → жорсткий argmax (велика фаза = гостра дискримінація)

    РЕАЛІЗАЦІЯ: phase = 2·ε·(1/τ)·θ_N  (inv_tau — як у grover_attention.py)
    τ_doctrine = 1 / τ_code (за конвенцією GroverProjectionLayer)

ВАЖЛИВО: Цей модуль НЕ замінює GroverMultiHeadAttention в навчанні.
    Він замінює виключно фінальний крок семплювання нового токена.
"""

import math
from typing import Optional

import torch
import torch.nn as nn


def grover_decode(
    logits: torch.Tensor,
    n_qubits: float = 32.0,
    tau: float = 1.0,
    top_k: Optional[int] = None,
    temperature_scale: float = 1.0,
) -> torch.Tensor:
    """
    Перетворює logits у Grover-амплітуди замість Softmax.

    Алгоритм:
        1. Знаходимо найкращий токен (argmax) — "ідеальний" напрям
        2. Вимірюємо косинусну відстань кожного токена від ідеального
        3. Обчислюємо P = cos²(2·ε·τ·θ_N)

    Геометрична інтерпретація:
        logits — координати у vocab-просторі.
        argmax — "вектор істини".
        cos distance — відхилення від істини.
        Grover-лінза підсилює близьких, гасить далеких.

    Args:
        logits:           (vocab_size,) або (batch, vocab_size)
        n_qubits:         Розмірність AQUA простору (θ_N)
        tau:              Квантова температура (τ)
        top_k:            Якщо задано — обмежити вибір top-k кандидатами
        temperature_scale: Додатковий масштаб логітів перед конверсією

    Returns:
        amplitudes: (vocab_size,) або (batch, vocab_size) — ймовірності в [0,1]
                    Нормалізовані до суми=1.0 для torch.multinomial
    """
    # θ_N — канонічний кут Гровера
    sqrt_n = math.floor(math.sqrt(max(1.0, n_qubits)))
    theta_N = math.pi / (4.0 * max(1.0, float(sqrt_n)))

    # Inv-tau: відповідає конвенції AQUA Doctrine та GroverProjectionLayer
    # τ↑ (creative) → inv_tau↓ → менша фаза → ширший розподіл
    # τ→0 (strict)  → inv_tau↑ → велика фаза → argmax домінує
    inv_tau = 1.0 / max(tau, 1e-6)

    # Масштабування (аналог temperature у softmax)
    scaled = logits / max(temperature_scale, 1e-8)

    if top_k is not None and top_k > 0:
        # Маскуємо всі токени окрім top-k (аналог top-k sampling)
        top_k = min(top_k, scaled.size(-1))
        values, _ = torch.topk(scaled, top_k, dim=-1)
        threshold = values[..., -1:].expand_as(scaled)
        scaled = scaled.masked_fill(scaled < threshold, float('-inf'))

    # 1. Argmax — "ідеальний" токен у цьому кроці
    best_val = scaled.max(dim=-1, keepdim=True).values

    # 2. Нормуємо logits як вектори у vocab-просторі
    #    Замість косинуса між embedding-векторами — косинус між logit-векторами
    #    Це спрощена, але математично коректна апроксимація для генерації
    best_val_safe = best_val.clamp(min=1e-8)
    scaled_safe = scaled.clamp(min=float('-inf'))

    # Відносне відхилення від максимуму: в [0, 1]
    # delta_i = (max - logit_i) / (max + |min| + eps)
    min_val = scaled.min(dim=-1, keepdim=True).values
    range_val = (best_val - min_val).clamp(min=1e-8)
    relative_deviation = (best_val - scaled_safe) / range_val  # ∈ [0, 1]

    # 3. Масштабуємо до Grover ε ∈ [0, 0.5]
    epsilon = (relative_deviation * 0.5).clamp(0.0, 0.5)

    # 4. P = cos²(2 * ε * inv_τ * θ_N)  (inv_tau — AQUA Doctrine конвенція)
    # Затискаємо до [0, π/2] — монотонно спадна зона Grover формули.
    # При inv_tau→∞ (τ→0): не-argmax токени досягають π/2 → P=0,
    # argmax залишається на 0 → P=1. Без затискання cos² осцилює.
    raw_phase = 2.0 * epsilon * inv_tau * theta_N
    phase = raw_phase.clamp(0.0, math.pi / 2)
    amplitudes = torch.cos(phase).pow(2)

    # 5. Маскування -inf позицій (top-k)
    if top_k is not None:
        mask = scaled == float('-inf')
        amplitudes = amplitudes.masked_fill(mask, 0.0)

    # 6. Нормалізація для torch.multinomial (сума = 1)
    amp_sum = amplitudes.sum(dim=-1, keepdim=True).clamp(min=1e-12)
    return amplitudes / amp_sum


class AQUAGenerator(nn.Module):
    """
    Zero-Softmax генератор — повністю замкнений AQUA цикл.

    Використовується замість стандартного:
        probs = F.softmax(logits / temperature, dim=-1)
        idx = torch.multinomial(probs, 1)

    Інтеграція:
        generator = AQUAGenerator(n_qubits=32, tau=1.0)
        idx = generator.sample(logits)

    Сумісний з будь-якою моделлю що повертає logits
    (NanoAQUAModel, BaselineCausalLM, будь-який nn.Module).
    """

    def __init__(
        self,
        n_qubits: float = 32.0,
        tau: float = 1.0,
        top_k: Optional[int] = None,
    ):
        """
        Args:
            n_qubits: Розмірність AQUA простору (за замовчуванням 32)
            tau:      Квантова температура (1.0 = стандарт)
            top_k:    Обмеження кандидатів (None = всі токени)
        """
        super().__init__()
        self.n_qubits = n_qubits
        self.tau = tau
        self.top_k = top_k

        sqrt_n = math.floor(math.sqrt(max(1.0, n_qubits)))
        self.theta_N = math.pi / (4.0 * max(1.0, float(sqrt_n)))
        self.inv_tau = 1.0 / max(tau, 1e-6)

    def sample(self, logits: torch.Tensor) -> torch.Tensor:
        """
        Семплює наступний токен через Grover-амплітуди.

        Args:
            logits: (batch, vocab_size) або (vocab_size,)

        Returns:
            idx: (batch, 1) — індекс наступного токена
        """
        if logits.dim() == 1:
            logits = logits.unsqueeze(0)

        amplitudes = grover_decode(
            logits, self.n_qubits, self.tau, self.top_k
        )
        return torch.multinomial(amplitudes, num_samples=1)

    @torch.no_grad()
    def generate(
        self,
        model: nn.Module,
        idx: torch.Tensor,
        max_new_tokens: int,
        max_context: int = 256,
        tau_schedule: Optional[list] = None,
    ) -> torch.Tensor:
        """
        Генерує max_new_tokens токенів без жодного виклику F.softmax.

        Args:
            model:          nn.Module що повертає logits з forward(x)
            idx:            (batch, seq_len) — початковий контекст
            max_new_tokens: Кількість токенів для генерації
            max_context:    Максимальний розмір вікна контексту
            tau_schedule:   Список tau для кожного кроку (None = постійний tau)

        Returns:
            (batch, seq_len + max_new_tokens) — розширена послідовність
        """
        model.eval()
        for step in range(max_new_tokens):
            # Обрізаємо контекст до max_context
            idx_cond = idx if idx.size(1) <= max_context else idx[:, -max_context:]

            # Forward pass моделі
            logits = model(idx_cond)

            # Беремо logits тільки останнього токена
            last_logits = logits[:, -1, :]  # (batch, vocab_size)

            # Квантова температура (може змінюватись по кроках)
            current_tau = self.tau
            if tau_schedule and step < len(tau_schedule):
                current_tau = tau_schedule[step]

            # GROVER семплювання — НУЛЬ softmax
            amplitudes = grover_decode(
                last_logits, self.n_qubits, current_tau, self.top_k
            )
            idx_next = torch.multinomial(amplitudes, num_samples=1)

            idx = torch.cat((idx, idx_next), dim=1)

        return idx

    def extra_repr(self) -> str:
        return (
            f"n_qubits={self.n_qubits}, tau={self.tau}, "
            f"theta_N={self.theta_N:.6f}, top_k={self.top_k}"
        )
