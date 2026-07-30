"""
ModalityBridge — Універсальний Міст від Реальності до Фази
===========================================================
A.B.S.O.L.U.T.E. | ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
Date: June 27, 2026

ПРИЗНАЧЕННЯ:
    Закриває єдину теоретичну прогалину Додатку 3 AQUA_EPISTEMOLOGY:
    Як саме піксель або звук перетворюється на скалярну амплітуду P?

ВІДПОВІДЬ:
    Будь-яка модальність → embedding → cosine distance з query → ε → P

    Text  : token embedding  ─┐
    Image : patch embedding  ─┤→ GroverProjectionLayer → P ∈ [0,1]
    Audio : frame embedding  ─┘

    Для ядра AQUA немає різниці між пікселем і літерою.
    Це — Універсальна Лог-Скалярна Конверсія.

ПРИНЦИПИ:
    1. Без окремих енкодерів для кожної модальності (немає Shape Mismatch)
    2. Єдиний θ_N для всіх модальностей (одна геометрія)
    3. O(1) на токен незалежно від розміру батчу чи модальності
    4. Повна сумісність з AQUALMTrainer.train_step()

МАТЕМАТИКА:
    ε_ij = 0.5 * (1 - (emb_i · query) / (|emb_i| * |query|))  ← cosine distance
    P_ij = cos²(2 * ε_ij * τ * θ_N)                            ← Grover amplitude
"""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple, Union

import torch
import torch.nn as nn
import torch.nn.functional as F


class Modality(Enum):
    """Підтримувані типи модальностей."""
    TEXT  = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VECTOR = "vector"  # Довільний числовий вектор (геномік, сенсори, хімія)


@dataclass
class ModalToken:
    """
    Уніфікований токен будь-якої модальності після конверсії.
    Це єдиний формат, який AQUALMTrainer.train_step() розуміє.
    """
    token_id: str          # Унікальний ідентифікатор ("TXT_42", "IMG_patch_7", ...)
    modality: Modality     # Звідки прийшов
    p_target: float        # Цільова амплітуда P ∈ [0.0, 1.0]
    epsilon: float         # Фазовий зсув ε (для діагностики)
    raw_norm: float        # ||embedding|| до нормалізації (для телеметрії)


class ModalityBridge(nn.Module):
    """
    Універсальний Міст: будь-який тензор → скалярна амплітуда P.

    Підключається між raw encoder і AQUALMTrainer.
    НЕ вимагає окремих навчених encoders для кожної модальності —
    будь-який d_model-вимірний embedding працює через cosine distance.

    Args:
        d_model:     Розмірність embedding простору (однакова для всіх модальностей)
        n_qubits:    Розмірність AQUA простору (визначає θ_N)
        tau:         Квантова температура (τ=1.0 — стандарт Гровера)
        device:      Пристрій обчислення
    """

    def __init__(
        self,
        d_model: int = 128,
        n_qubits: float = 32.0,
        tau: float = 1.0,
        device: str = "cpu",
    ):
        super().__init__()
        self.d_model = d_model
        self.N = float(n_qubits)
        self.tau = tau
        self.device = device

        # θ_N — канонічний кут Гровера (незмінний для поточного N)
        self.theta_N = self._canonical_theta(self.N)

        # Лінійні проектори для вирівнювання розмірностей модальностей
        # Наприклад: ImagePatch(3*16*16=768) → d_model(128)
        # Реєструємо як ModuleDict щоб PyTorch відстежував параметри
        self.projectors: nn.ModuleDict = nn.ModuleDict()

    # ── Математика ─────────────────────────────────────────────────────────────

    @staticmethod
    def _canonical_theta(n_qubits: float) -> float:
        """
        Канонічний кут Гровера: θ_N = π / (4 * floor(sqrt(N)))
        Та сама формула що в grover_attention.py — єдине джерело правди.
        """
        sqrt_n = math.floor(math.sqrt(max(1.0, n_qubits)))
        return math.pi / (4.0 * max(1.0, float(sqrt_n)))

    def _cosine_epsilon(
        self, embedding: torch.Tensor, query: torch.Tensor
    ) -> torch.Tensor:
        """
        Cosine distance ε між embedding і query.

        ε_ij = 0.5 * (1 - cos_similarity(emb_i, query))

        Властивості:
            ε = 0.0  → ідеальний збіг (P = 1.0)
            ε = 0.5  → повна ортогональність (P → 0)

        Args:
            embedding: (batch, d_model) або (d_model,)
            query:     (d_model,)

        Returns:
            epsilon: (batch,) або scalar ∈ [0.0, 0.5]
        """
        emb_norm = F.normalize(embedding, dim=-1)
        q_norm   = F.normalize(query.unsqueeze(0), dim=-1)
        cos_sim  = (emb_norm * q_norm).sum(dim=-1)
        return (0.5 * (1.0 - cos_sim)).clamp(0.0, 0.5)

    def _grover_amplitude(self, epsilon: torch.Tensor) -> torch.Tensor:
        """
        P = cos²(2 * ε * τ * θ_N)

        Це серце AQUA — детермінована амплітуда Гровера.
        Без знаменника, без нормалізації, O(1) на токен.
        """
        phase = 2.0 * epsilon * self.tau * self.theta_N
        return torch.cos(phase).pow(2)

    # ── Проектори модальностей ─────────────────────────────────────────────────

    def register_modality(self, modality: Modality, input_dim: int):
        """
        Реєструє лінійний проектор для нової модальності.

        Наприклад:
            bridge.register_modality(Modality.IMAGE, 768)  # ViT patch
            bridge.register_modality(Modality.AUDIO, 512)  # Wav2Vec frame
            bridge.register_modality(Modality.TEXT, 256)   # будь-який tokenizer

        Якщо input_dim == d_model — проектор пропускає дані без змін (identity).
        """
        key = modality.value
        if key not in self.projectors:
            if input_dim != self.d_model:
                self.projectors[key] = nn.Linear(input_dim, self.d_model, bias=False)
                nn.init.orthogonal_(self.projectors[key].weight)
            else:
                self.projectors[key] = nn.Identity()

    def _project(self, raw: torch.Tensor, modality: Modality) -> torch.Tensor:
        """Проекція сирого тензора у d_model простір."""
        key = modality.value
        if key not in self.projectors:
            # Auto-register identity якщо розмірність співпадає
            if raw.shape[-1] == self.d_model:
                self.projectors[key] = nn.Identity()
            else:
                raise ValueError(
                    f"Модальність '{key}' не зареєстрована. "
                    f"Викличте bridge.register_modality({modality}, input_dim={raw.shape[-1]})"
                )
        return self.projectors[key](raw)

    # ── Основний API ───────────────────────────────────────────────────────────

    def convert(
        self,
        raw_input: torch.Tensor,
        query: torch.Tensor,
        modality: Modality,
        token_ids: Optional[List[str]] = None,
    ) -> List[ModalToken]:
        """
        Конвертує батч сирих даних у список ModalToken для AQUALMTrainer.

        Args:
            raw_input:  (batch, input_dim) — сирі embedding будь-якої модальності
            query:      (d_model,)         — вектор запиту (контекст / ціль)
            modality:   Modality enum      — звідки прийшли дані
            token_ids:  Опційний список ідентифікаторів

        Returns:
            List[ModalToken] — готовий для AQUALMTrainer.train_step()
        """
        if raw_input.dim() == 1:
            raw_input = raw_input.unsqueeze(0)

        batch = raw_input.shape[0]

        # 1. Зберегти норму до проекції (телеметрія)
        raw_norms = raw_input.norm(dim=-1)

        # 2. Проекція у спільний d_model простір
        projected = self._project(raw_input, modality)

        # 3. Cosine distance → ε
        epsilon = self._cosine_epsilon(projected, query)

        # 4. Grover amplitude → P
        amplitude = self._grover_amplitude(epsilon)

        # 5. Збір результатів
        result: List[ModalToken] = []
        for i in range(batch):
            tid = token_ids[i] if token_ids else f"{modality.value}_{i}"
            result.append(ModalToken(
                token_id=tid,
                modality=modality,
                p_target=float(amplitude[i].item()),
                epsilon=float(epsilon[i].item()),
                raw_norm=float(raw_norms[i].item()),
            ))

        return result

    def convert_multimodal(
        self,
        streams: Dict[Modality, Tuple[torch.Tensor, Optional[List[str]]]],
        query: torch.Tensor,
    ) -> List[ModalToken]:
        """
        Конвертує ДЕКІЛЬКА модальностей одночасно у єдиний список токенів.

        Це — реалізація "Мультимодальної HPS Еволюції" з Додатку 3.
        Один виклик. Єдина геометрія. Нуль Shape Mismatch.

        Args:
            streams: {Modality: (tensor, token_ids)} — словник потоків
            query:   (d_model,) — спільний вектор запиту

        Returns:
            Об'єднаний список ModalToken (text + image + audio разом)

        Приклад:
            tokens = bridge.convert_multimodal({
                Modality.TEXT:  (text_embeddings,  ["w_1", "w_2"]),
                Modality.IMAGE: (patch_embeddings,  ["p_1", "p_2", "p_3"]),
            }, query=context_vector)
        """
        all_tokens: List[ModalToken] = []
        for modality, (raw, ids) in streams.items():
            tokens = self.convert(raw, query, modality, ids)
            all_tokens.extend(tokens)
        return all_tokens

    def tokens_to_stream(
        self, tokens: List[ModalToken]
    ) -> List[Tuple[str, float]]:
        """
        Перетворює список ModalToken у формат AQUALMTrainer.train_step().

        Returns:
            List[(token_id, p_target)] — готовий stream для Engine 3
        """
        return [(t.token_id, t.p_target) for t in tokens]

    # ── Оновлення θ при PV-експансії ──────────────────────────────────────────

    def sync_with_trainer(self, new_N: float):
        """
        Синхронізує θ_N із AQUALMTrainer після Топологічної Експансії.

        Викликати після trainer.execute_topological_expansion().
        Гарантує, що ModalityBridge і AQUALMTrainer використовують
        однакову геометрію після розширення простору.
        """
        self.N = new_N
        self.theta_N = self._canonical_theta(new_N)

    # ── Телеметрія ─────────────────────────────────────────────────────────────

    def forward(
        self,
        raw_input: torch.Tensor,
        query: torch.Tensor,
        modality: Modality,
    ) -> torch.Tensor:
        """
        nn.Module forward: повертає амплітуди P як тензор.
        Для інтеграції у PyTorch training loops з autograd.
        """
        projected = self._project(raw_input, modality)
        epsilon = self._cosine_epsilon(projected, query)
        return self._grover_amplitude(epsilon)

    def diagnostics(self, tokens: List[ModalToken]) -> Dict:
        """Діагностичний звіт по конвертованому батчу."""
        by_modality: Dict[str, List[float]] = {}
        for t in tokens:
            key = t.modality.value
            by_modality.setdefault(key, []).append(t.p_target)

        report = {}
        for mod, ps in by_modality.items():
            ps_t = torch.tensor(ps)
            report[mod] = {
                "count":   len(ps),
                "mean_P":  float(ps_t.mean()),
                "max_P":   float(ps_t.max()),
                "min_P":   float(ps_t.min()),
                "signal_ratio": float((ps_t >= 0.5).float().mean()),
            }
        return report
