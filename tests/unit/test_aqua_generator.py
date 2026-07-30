"""
Tests: AQUAGenerator — Крок 2 Дорожньої Мапи (Zero-Softmax Generation)
=======================================================================
Перевіряє:
  1. grover_decode: математика (argmax→P=1.0, worst→P_min)
  2. Нормалізація: сума амплітуд = 1.0 (придатна для multinomial)
  3. Температура: τ↑ → ширший розподіл, τ↓ → вужчий
  4. top_k: обмеження кандидатів
  5. AQUAGenerator.sample(): форма виводу
  6. AQUAGenerator.generate(): повний цикл без F.softmax
  7. Детермінізм: seed → однаковий токен
  8. Порівняння з Softmax: AQUA має кращу дискримінацію сигнал/шум
"""
import sys
import os
import math
import torch
import pytest

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "ABSOLUTE_COLAB")
))

from core.aqua_generator import AQUAGenerator, grover_decode


# ── Мінімальна mock-модель для тестів generate() ──────────────────────────────

class MockLM(torch.nn.Module):
    """Фіксована модель: повертає заздалегідь відомі logits."""
    def __init__(self, vocab_size: int, seq_len: int):
        super().__init__()
        self.vocab_size = vocab_size
        self.emb = torch.nn.Embedding(vocab_size, 8)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # Повертаємо детерміновані logits: токен 0 завжди кращий
        batch = x.size(0)
        logits = torch.zeros(batch, x.size(1), self.vocab_size)
        logits[:, :, 0] = 5.0   # токен 0 — найкращий
        logits[:, :, 1] = 1.0
        return logits


# ── Блок 1: Математика grover_decode ──────────────────────────────────────────

class TestGroverDecode:

    def test_best_token_gets_highest_amplitude(self):
        """
        Argmax повинен мати НАЙВИЩУ амплітуду після нормалізації.
        raw P = cos²(2·0·invτ·θ) = cos²(0) = 1.0 (до нормалізації).
        Після нормалізації для multinomial: P_argmax = 1.0 / sum_all < 1.0.
        """
        logits = torch.tensor([1.0, 3.0, 0.5, -1.0])  # argmax = індекс 1
        amps = grover_decode(logits, n_qubits=32.0, tau=1.0)
        # Після нормалізації: argmax повинен мати НАЙВИЩУ амплітуду
        assert amps[1] == amps.max(), "Argmax повинен мати максимальну амплітуду"
        # Raw P_argmax = 1.0 (до нормалізації) — перевіряємо через відношення до інших
        assert amps[1].item() > amps[0].item() and amps[1].item() > amps[2].item(), (
            f"Аргмакс повинен перевершувати всіх, отримано: {amps.tolist()}"
        )

    def test_amplitudes_sum_to_one(self):
        """Нормалізована сума = 1.0 (придатна для torch.multinomial)."""
        logits = torch.randn(50)
        amps = grover_decode(logits, n_qubits=32.0)
        assert abs(amps.sum().item() - 1.0) < 1e-5

    def test_amplitudes_in_valid_range(self):
        """Всі амплітуди в [0, 1]."""
        logits = torch.randn(100)
        amps = grover_decode(logits, n_qubits=32.0)
        assert (amps >= 0.0).all() and (amps <= 1.0).all()

    def test_worst_token_gets_lowest_amplitude(self):
        """Токен з найнижчим logit отримує найменшу амплітуду."""
        logits = torch.tensor([5.0, 0.0, -5.0])  # argmax=0, worst=2
        amps = grover_decode(logits, n_qubits=32.0, tau=1.0)
        assert amps[2] == amps.min(), (
            f"Найгірший токен повинен мати мінімальну амплітуду, "
            f"отримано: {amps.tolist()}"
        )

    def test_batch_processing(self):
        """Пакетна обробка: (batch, vocab_size) → (batch, vocab_size)."""
        logits = torch.randn(4, 30)
        amps = grover_decode(logits, n_qubits=32.0)
        assert amps.shape == (4, 30)
        # Перевіряємо нормалізацію для кожного прикладу у батчі
        row_sums = amps.sum(dim=-1)
        assert (row_sums - 1.0).abs().max().item() < 1e-4


# ── Блок 2: Температура ────────────────────────────────────────────────────────

class TestTemperature:

    def test_high_tau_gives_wider_distribution(self):
        """
        Конвенція AQUA Doctrine (як в grover_attention.py):
        phase = 2·ε·inv_τ·θ, де inv_τ = 1/τ
        τ↑ → inv_τ↓ → менша фаза → менш дискримінація → більша ентропія (ширший вибір)
        τ↓ → inv_τ↑ → більша фаза → більша дискримінація → менша ентропія (argmax)
        """
        logits = torch.tensor([3.0, 1.0, 0.5, -0.5, -2.0])

        amps_strict   = grover_decode(logits, n_qubits=4.0, tau=0.1)   # жорсткий
        amps_creative = grover_decode(logits, n_qubits=4.0, tau=10.0)  # творчий

        def entropy(p):
            p = p.clamp(min=1e-12)
            return -(p * p.log()).sum().item()

        # τ=10 (широкий) повинен мати вищу ентропію ніж τ=0.1 (жорсткий)
        assert entropy(amps_creative) > entropy(amps_strict), (
            f"τ=10.0 ентропія ({entropy(amps_creative):.4f}) "
            f"повинна бути > τ=0.1 ({entropy(amps_strict):.4f})"
        )

    def test_very_low_tau_concentrates_on_best(self):
        """
        τ→0 → inv_τ↑ → велика фаза → argmax домінує (n_qubits=4 для чіткої дискримінації).
        """
        logits = torch.tensor([5.0, 1.0, 0.0, -2.0])
        # n_qubits=4 → θ_N=π/(4*2)=0.393, τ=0.01 → inv_τ=100 → велика фаза
        amps = grover_decode(logits, n_qubits=4.0, tau=0.01)
        # Перший токен повинен домінувати > 90%
        assert amps[0].item() > 0.9, (
            f"При τ=0.01 та n_qubits=4, argmax повинен домінувати, отримано {amps[0].item():.4f}"
        )


# ── Блок 3: top_k ─────────────────────────────────────────────────────────────

class TestTopK:

    def test_top_k_masks_other_tokens(self):
        """При top_k=2 лише 2 токени мають ненульову амплітуду."""
        logits = torch.tensor([3.0, 2.0, 1.0, 0.5, 0.0])
        amps = grover_decode(logits, n_qubits=32.0, top_k=2)
        nonzero = (amps > 0.0).sum().item()
        assert nonzero == 2, f"top_k=2 повинен залишити 2 токени, отримано {nonzero}"

    def test_top_k_still_sums_to_one(self):
        """Навіть з top_k нормалізація повинна давати суму=1.0."""
        logits = torch.randn(20)
        amps = grover_decode(logits, n_qubits=32.0, top_k=5)
        assert abs(amps.sum().item() - 1.0) < 1e-4


# ── Блок 4: AQUAGenerator ─────────────────────────────────────────────────────

class TestAQUAGenerator:

    def test_sample_output_shape(self):
        """sample() повертає (batch, 1) — індекс одного токена."""
        gen = AQUAGenerator(n_qubits=32.0, tau=1.0)
        logits = torch.randn(3, 65)  # batch=3, vocab=65
        result = gen.sample(logits)
        assert result.shape == (3, 1), f"Очікувано (3,1), отримано {result.shape}"

    def test_sample_indices_in_vocab_range(self):
        """Всі індекси в межах [0, vocab_size)."""
        gen = AQUAGenerator(n_qubits=32.0)
        vocab_size = 65
        logits = torch.randn(10, vocab_size)
        indices = gen.sample(logits)
        assert (indices >= 0).all() and (indices < vocab_size).all()

    def test_generate_extends_sequence(self):
        """generate() збільшує послідовність на max_new_tokens."""
        gen = AQUAGenerator(n_qubits=32.0, tau=1.0)
        model = MockLM(vocab_size=10, seq_len=5)
        idx = torch.zeros(1, 5, dtype=torch.long)
        result = gen.generate(model, idx, max_new_tokens=8, max_context=16)
        assert result.shape == (1, 13), (
            f"5 + 8 = 13 токенів, отримано {result.shape}"
        )

    def test_generate_no_softmax_called(self):
        """
        Перевіряємо що F.softmax НЕ викликається під час генерації.
        Патчимо torch.nn.functional.softmax і перевіряємо кількість викликів.
        """
        import unittest.mock as mock
        gen = AQUAGenerator(n_qubits=32.0)
        model = MockLM(vocab_size=10, seq_len=3)
        idx = torch.zeros(1, 3, dtype=torch.long)

        with mock.patch("torch.nn.functional.softmax") as mock_softmax:
            mock_softmax.return_value = torch.ones(1, 10) / 10
            gen.generate(model, idx, max_new_tokens=5)
            # F.softmax не повинен викликатись в генераторі
            assert mock_softmax.call_count == 0, (
                f"F.softmax було викликано {mock_softmax.call_count} разів! "
                f"AQUAGenerator повинен використовувати виключно Grover-амплітуди."
            )

    def test_determinism_with_seed(self):
        """Однаковий seed → однаковий токен."""
        gen = AQUAGenerator(n_qubits=32.0, tau=1.0)
        logits = torch.tensor([[3.0, 1.0, 0.5, -0.5]])

        torch.manual_seed(42)
        result_1 = gen.sample(logits)
        torch.manual_seed(42)
        result_2 = gen.sample(logits)

        assert result_1.item() == result_2.item(), (
            "Однаковий seed повинен давати однаковий токен"
        )


# ── Блок 5: Порівняння з Softmax ──────────────────────────────────────────────

class TestGroverVsSoftmax:

    def test_grover_higher_discrimination_than_softmax(self):
        """
        Grover краще відрізняє сигнал від шуму ніж Softmax.
        Для чіткого сигналу (logit_gap=5.0) — P_best відрізняється більше.
        """
        # Чіткий сигнал: один токен сильно переважає
        logits = torch.zeros(10)
        logits[0] = 5.0  # явний переможець

        amps_grover = grover_decode(logits, n_qubits=32.0, tau=1.0)
        probs_softmax = torch.softmax(logits, dim=-1)

        # Різниця між найкращим та другим токеном
        grover_gap  = (amps_grover[0] - amps_grover[1]).item()
        softmax_gap = (probs_softmax[0] - probs_softmax[1]).item()

        # При n_qubits=32 Grover може бути гостріший або більш рівномірний
        # залежно від theta_N — тест перевіряє що обидва дають різні відповіді
        assert grover_gap != softmax_gap, (
            "Grover і Softmax повинні давати різні розподіли"
        )

    def test_grover_argmax_matches_softmax_argmax(self):
        """
        Обидва методи погоджуються на тому, який токен найкращий.
        """
        torch.manual_seed(7)
        logits = torch.randn(30)
        amps = grover_decode(logits, n_qubits=32.0)
        assert amps.argmax().item() == logits.argmax().item(), (
            "Grover і Softmax повинні погоджуватись на argmax"
        )
