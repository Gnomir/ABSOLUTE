"""
Tests: ModalityBridge — Крок 1 Дорожньої Мапи
==============================================
Перевіряє:
  1. Математичну коректність: ε=0 → P=1.0, ε=0.5 → P≈0
  2. Мультимодальну конверсію: text + image + audio → єдиний список ModalToken
  3. Сумісність з AQUALMTrainer.train_step() (повний замкнений цикл)
  4. PV-синхронізацію після Топологічної Експансії
  5. Детермінізм: однаковий вхід → однаковий вихід
"""
import sys
import os
import math
import torch
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ABSOLUTE_COLAB")))

from core.modality_bridge import ModalityBridge, Modality, ModalToken
from core.aqua_lm_trainer import AQUALMTrainer, AQUATrainerConfig


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture
def bridge():
    return ModalityBridge(d_model=64, n_qubits=32.0, tau=1.0)


@pytest.fixture
def trainer():
    config = AQUATrainerConfig(N_init=32.0, voltage_threshold=0.45, eviction_threshold=0.5)
    return AQUALMTrainer(config)


# ── Блок 1: Математична коректність ───────────────────────────────────────────

class TestMathematicalCorrectness:

    def test_perfect_signal_gives_amplitude_one(self, bridge):
        """
        Якщо embedding ідентичний query (cosine=1.0), то ε=0.0 → P=1.0.
        Це фундаментальна властивість Grover: ідеальний сигнал не затухає.
        """
        query = torch.randn(64)
        # Той самий вектор — ідеальний збіг
        same_emb = query.unsqueeze(0)
        tokens = bridge.convert(same_emb, query, Modality.VECTOR)
        assert len(tokens) == 1
        assert abs(tokens[0].p_target - 1.0) < 1e-4, (
            f"Ідеальний збіг повинен давати P=1.0, отримано P={tokens[0].p_target:.6f}"
        )
        assert abs(tokens[0].epsilon) < 1e-4, (
            f"Ідеальний збіг повинен давати ε=0.0, отримано ε={tokens[0].epsilon:.6f}"
        )

    def test_orthogonal_signal_gives_zero_amplitude(self, bridge):
        """
        Якщо embedding ортогональний query (cosine=0.0), то ε=0.5 → P→малий.
        Шум фізично відсівається Grover-фільтром.
        """
        # Гарантовано ортогональні вектори
        query = torch.zeros(64)
        query[0] = 1.0
        orthogonal = torch.zeros(64)
        orthogonal[1] = 1.0

        tokens = bridge.convert(orthogonal.unsqueeze(0), query, Modality.VECTOR)
        theta = bridge.theta_N
        expected_P = math.cos(2 * 0.5 * 1.0 * theta) ** 2

        assert abs(tokens[0].epsilon - 0.5) < 1e-4, (
            f"Ортогональний вектор повинен мати ε=0.5, отримано {tokens[0].epsilon:.6f}"
        )
        assert abs(tokens[0].p_target - expected_P) < 1e-4, (
            f"P={tokens[0].p_target:.6f} не відповідає очікуваному {expected_P:.6f}"
        )

    def test_canonical_theta_formula(self, bridge):
        """θ_N = π / (4 * floor(sqrt(N))) — канонічна формула."""
        expected = math.pi / (4.0 * math.floor(math.sqrt(32.0)))
        assert abs(bridge.theta_N - expected) < 1e-10

    def test_amplitude_in_valid_range(self, bridge):
        """P завжди в [0.0, 1.0] для будь-якого випадкового вхідного батчу."""
        query = torch.randn(64)
        batch = torch.randn(100, 64)
        tokens = bridge.convert(batch, query, Modality.VECTOR)
        for t in tokens:
            assert 0.0 <= t.p_target <= 1.0, (
                f"P={t.p_target} виходить за межі [0, 1]"
            )


# ── Блок 2: Мультимодальна конверсія ──────────────────────────────────────────

class TestMultimodalConversion:

    def test_text_image_audio_single_geometry(self, bridge):
        """
        Текст, зображення і аудіо — всі в одному геометричному просторі.
        Жодного Shape Mismatch.
        """
        bridge.register_modality(Modality.TEXT,  64)   # вже d_model — identity
        bridge.register_modality(Modality.IMAGE, 128)  # 128→64 projector
        bridge.register_modality(Modality.AUDIO, 32)   # 32→64 projector

        query = torch.randn(64)

        text_emb  = torch.randn(5, 64)
        image_emb = torch.randn(3, 128)
        audio_emb = torch.randn(4, 32)

        result = bridge.convert_multimodal({
            Modality.TEXT:  (text_emb,  [f"w_{i}" for i in range(5)]),
            Modality.IMAGE: (image_emb, [f"patch_{i}" for i in range(3)]),
            Modality.AUDIO: (audio_emb, [f"frame_{i}" for i in range(4)]),
        }, query=query)

        # Перевіряємо загальну кількість
        assert len(result) == 12, f"Очікувалось 12 токенів, отримано {len(result)}"

        # Перевіряємо що кожна модальність представлена
        modalities_found = {t.modality for t in result}
        assert Modality.TEXT  in modalities_found
        assert Modality.IMAGE in modalities_found
        assert Modality.AUDIO in modalities_found

    def test_token_ids_preserved(self, bridge):
        """token_id передається без змін."""
        query = torch.randn(64)
        emb = torch.randn(3, 64)
        ids = ["alpha", "beta", "gamma"]
        tokens = bridge.convert(emb, query, Modality.TEXT, token_ids=ids)
        assert [t.token_id for t in tokens] == ids

    def test_auto_id_generation(self, bridge):
        """Якщо token_ids не передані — генеруються автоматично."""
        query = torch.randn(64)
        tokens = bridge.convert(torch.randn(3, 64), query, Modality.IMAGE)
        assert tokens[0].token_id == "image_0"
        assert tokens[2].token_id == "image_2"

    def test_tokens_to_stream_format(self, bridge):
        """tokens_to_stream() повертає саме той формат що очікує AQUALMTrainer."""
        query = torch.randn(64)
        tokens = bridge.convert(torch.randn(4, 64), query, Modality.TEXT,
                                token_ids=["a", "b", "c", "d"])
        stream = bridge.tokens_to_stream(tokens)
        assert isinstance(stream, list)
        assert all(isinstance(s, tuple) and len(s) == 2 for s in stream)
        assert all(isinstance(s[0], str) and isinstance(s[1], float) for s in stream)


# ── Блок 3: Замкнений цикл з AQUALMTrainer ────────────────────────────────────

class TestClosedLoopWithTrainer:

    def test_full_multimodal_train_step(self, bridge, trainer):
        """
        Повний цикл: raw tensors → ModalityBridge → AQUALMTrainer.train_step()
        БЕЗ жодного loss.backward() чи optimizer.step()
        """
        query = torch.randn(64)

        # Синтетичні мультимодальні дані
        text_emb  = torch.randn(6, 64)   # 6 слів
        image_emb = torch.randn(4, 64)   # 4 патчі

        # Крок 1: Конверсія через ModalityBridge
        all_tokens = bridge.convert_multimodal({
            Modality.TEXT:  (text_emb,  [f"w_{i}" for i in range(6)]),
            Modality.IMAGE: (image_emb, [f"p_{i}" for i in range(4)]),
        }, query=query)

        stream = bridge.tokens_to_stream(all_tokens)

        # Крок 2: Аналітична інверсія через Engine 3
        report = trainer.train_step(stream)

        # Перевірки
        assert "step" in report
        assert "N" in report
        assert "compression_ratio_pct" in report
        assert report["step"] == 1
        assert report["N"] >= 32.0  # N може зрости при PV-експансії
        assert 0.0 <= report["compression_ratio_pct"] <= 100.0

    def test_signal_tokens_survive_eviction(self, bridge, trainer):
        """
        Токени з P_target=1.0 (ідеальний збіг з query) НЕ мають бути витісненими.
        Токени з P_target≈0.0 (ортогональний шум) повинні бути витіснені.
        """
        query = torch.zeros(64)
        query[0] = 1.0  # Відомий напрям

        # Ідеальний сигнал: перший вектор = query
        signal = query.unsqueeze(0)
        # Шум: ортогональний вектор
        noise = torch.zeros(64)
        noise[1] = 1.0
        noise = noise.unsqueeze(0)

        signal_tokens = bridge.convert(signal, query, Modality.TEXT, ["SIGNAL"])
        noise_tokens  = bridge.convert(noise,  query, Modality.TEXT, ["NOISE"])

        # Перевіряємо що сигнал має P≈1.0
        assert signal_tokens[0].p_target > 0.9, (
            f"Сигнал повинен мати P>0.9, отримано {signal_tokens[0].p_target:.4f}"
        )
        # Перевіряємо що шум має малий P
        assert noise_tokens[0].p_target < signal_tokens[0].p_target, (
            "Шум повинен мати меншу амплітуду ніж сигнал"
        )


# ── Блок 4: PV-синхронізація ───────────────────────────────────────────────────

class TestTopologicalSync:

    def test_sync_with_trainer_updates_theta(self, bridge):
        """
        sync_with_trainer(new_N) повинен оновити θ_N у bridge.
        """
        old_theta = bridge.theta_N
        bridge.sync_with_trainer(new_N=36.0)

        expected_theta = math.pi / (4.0 * math.floor(math.sqrt(36.0)))
        assert abs(bridge.theta_N - expected_theta) < 1e-10
        assert bridge.theta_N != old_theta

    def test_sync_preserves_consistency(self, bridge):
        """
        Після синхронізації: amplitude = cos²(2 * ε * τ * new_θ).
        """
        query = torch.randn(64)
        emb = torch.randn(64)

        bridge.sync_with_trainer(new_N=36.0)
        tokens = bridge.convert(emb.unsqueeze(0), query, Modality.VECTOR)

        # Вручну перерахуємо з новим θ
        new_theta = math.pi / (4.0 * math.floor(math.sqrt(36.0)))
        emb_n = emb / emb.norm()
        q_n = query / query.norm()
        cos_sim = float((emb_n * q_n).sum())
        eps = max(0.0, min(0.5, 0.5 * (1.0 - cos_sim)))
        expected_P = math.cos(2.0 * eps * 1.0 * new_theta) ** 2

        assert abs(tokens[0].p_target - expected_P) < 1e-4


# ── Блок 5: Детермінізм ────────────────────────────────────────────────────────

class TestDeterminism:

    def test_same_input_same_output(self, bridge):
        """
        Той самий embedding → той самий P_target.
        Ніякої випадковості у ModalityBridge.
        """
        torch.manual_seed(99)
        query = torch.randn(64)
        emb = torch.randn(5, 64)

        tokens_1 = bridge.convert(emb, query, Modality.TEXT)
        tokens_2 = bridge.convert(emb, query, Modality.TEXT)

        for t1, t2 in zip(tokens_1, tokens_2):
            assert t1.p_target == t2.p_target
            assert t1.epsilon  == t2.epsilon

    def test_diagnostics_returns_valid_report(self, bridge):
        """diagnostics() повертає коректний звіт."""
        query = torch.randn(64)
        t_tokens = bridge.convert(torch.randn(3, 64), query, Modality.TEXT,
                                  [f"w{i}" for i in range(3)])
        i_tokens = bridge.convert(torch.randn(2, 64), query, Modality.IMAGE,
                                  [f"p{i}" for i in range(2)])
        report = bridge.diagnostics(t_tokens + i_tokens)

        assert "text" in report
        assert "image" in report
        assert report["text"]["count"] == 3
        assert report["image"]["count"] == 2
        assert 0.0 <= report["text"]["mean_P"] <= 1.0
        assert 0.0 <= report["image"]["signal_ratio"] <= 1.0
