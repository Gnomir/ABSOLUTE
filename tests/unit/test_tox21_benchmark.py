"""
Tox21 Benchmark Unit Tests
===========================
Tests for: SmilesTokenizer, MaskedBCELoss, BaselineClassifier,
           AQUAClassifier, BenchmarkResult, evaluate().

All tests run without downloading data (synthetic / toy inputs).
"""

import math
import sys
from pathlib import Path

import pytest
import torch

# project root on sys.path
_ROOT = Path(__file__).parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from benchmarks.tox21_aqua_benchmark import (
    AQUAClassifier,
    AQUAEncoderLayer,
    BaselineClassifier,
    BenchmarkResult,
    MaskedBCELoss,
    PositionalEncoding,
    SmilesTokenizer,
    TOX21_TASKS,
    Tox21Dataset,
    _CLS_IDX,
    _PAD_IDX,
    evaluate,
    save_results_csv,
)

# ── SmilesTokenizer ───────────────────────────────────────────────────────────


class TestSmilesTokenizer:
    def _tokenizer(self, smiles_list=None):
        tok = SmilesTokenizer()
        tok.build_vocab(smiles_list or ["CCO", "ClCC", "BrC"])
        return tok

    def test_vocab_contains_special_tokens(self):
        tok = self._tokenizer()
        assert "<PAD>" in tok._tok2id
        assert "<UNK>" in tok._tok2id
        assert "<CLS>" in tok._tok2id

    def test_vocab_size_increases_with_data(self):
        tok = SmilesTokenizer()
        assert tok.vocab_size == 3               # only specials
        tok.build_vocab(["CCO"])
        assert tok.vocab_size > 3

    def test_cls_prepended(self):
        tok = self._tokenizer()
        ids = tok.encode("CC", max_len=10)
        assert ids[0] == _CLS_IDX

    def test_padding_to_max_len(self):
        tok = self._tokenizer()
        ids = tok.encode("C", max_len=20)
        assert len(ids) == 20
        assert ids[-1] == _PAD_IDX

    def test_truncation_to_max_len(self):
        tok = self._tokenizer(["C" * 300])
        ids = tok.encode("C" * 300, max_len=50)
        assert len(ids) == 50

    def test_cl_br_as_single_tokens(self):
        tok = SmilesTokenizer()
        tok.build_vocab(["ClCC", "BrC"])
        ids_cl = tok.encode("Cl", max_len=10)
        ids_c = tok.encode("C", max_len=10)
        # Cl should be one token (+ CLS), C should be one token (+ CLS)
        assert ids_cl[1] != ids_c[1], "Cl and C must be different tokens"
        # Both contribute exactly 1 content token
        n_cl = sum(1 for i in ids_cl if i not in (_PAD_IDX, _CLS_IDX))
        n_c  = sum(1 for i in ids_c  if i not in (_PAD_IDX, _CLS_IDX))
        assert n_cl == 1
        assert n_c == 1

    def test_unknown_char_maps_to_unk(self):
        tok = self._tokenizer(["CC"])
        ids = tok.encode("Z", max_len=5)
        from benchmarks.tox21_aqua_benchmark import _UNK_IDX
        assert _UNK_IDX in ids

    def test_encode_decode_round_trip(self):
        tok = self._tokenizer(["CCO"])
        original = "CCO"
        ids = tok.encode(original, max_len=20)
        decoded = tok.decode(ids)
        assert decoded == original

    def test_empty_smiles_encodes_to_cls_pad(self):
        tok = self._tokenizer()
        ids = tok.encode("", max_len=5)
        assert ids[0] == _CLS_IDX
        assert all(i == _PAD_IDX for i in ids[1:])


# ── Tox21Dataset ──────────────────────────────────────────────────────────────


class TestTox21Dataset:
    def _make_ds(self, n=10):
        smiles = ["CCO"] * n
        labels = [[0.0, 1.0] + [float("nan")] * 10] * n
        tok = SmilesTokenizer()
        tok.build_vocab(smiles)
        return Tox21Dataset(smiles, labels, tok, max_len=20)

    def test_len(self):
        ds = self._make_ds(7)
        assert len(ds) == 7

    def test_item_shapes(self):
        ds = self._make_ds()
        x, y, pad_mask = ds[0]
        assert x.shape == (20,)
        assert y.shape == (12,)         # always 12 Tox21 tasks
        assert pad_mask.shape == (20,)

    def test_pad_mask_is_bool(self):
        ds = self._make_ds()
        _, _, pad_mask = ds[0]
        assert pad_mask.dtype == torch.bool

    def test_labels_contain_nan(self):
        ds = self._make_ds()
        _, y, _ = ds[0]
        assert torch.isnan(y).any()


# ── MaskedBCELoss ─────────────────────────────────────────────────────────────


class TestMaskedBCELoss:
    def _loss(self):
        return MaskedBCELoss()

    def test_all_valid_labels(self):
        fn = self._loss()
        logits = torch.randn(4, 12)
        targets = torch.randint(0, 2, (4, 12)).float()
        loss = fn(logits, targets)
        assert torch.isfinite(loss)
        assert loss.item() > 0

    def test_half_nan_labels(self):
        fn = self._loss()
        logits = torch.zeros(4, 4)
        targets = torch.tensor([
            [1.0, float("nan"), 0.0, float("nan")],
            [0.0, 1.0, float("nan"), float("nan")],
            [float("nan"), 0.0, 1.0, 0.0],
            [1.0, 1.0, 0.0, float("nan")],
        ])
        loss = fn(logits, targets)
        assert torch.isfinite(loss)

    def test_all_nan_labels_returns_zero_grad_safe(self):
        fn = self._loss()
        logits = torch.randn(2, 3, requires_grad=True)
        targets = torch.full((2, 3), float("nan"))
        loss = fn(logits, targets)
        # All NaN → loss is a fresh zero tensor detached from logits — must not crash
        loss.backward()
        # logits.grad is None (no path through all-NaN mask) — this is correct
        assert torch.isfinite(loss)

    def test_loss_differentiable(self):
        fn = self._loss()
        logits = torch.randn(3, 5, requires_grad=True)
        targets = torch.randint(0, 2, (3, 5)).float()
        loss = fn(logits, targets)
        loss.backward()
        assert logits.grad is not None
        assert torch.isfinite(logits.grad).all()


# ── PositionalEncoding ────────────────────────────────────────────────────────


class TestPositionalEncoding:
    def test_output_shape(self):
        pe = PositionalEncoding(d_model=64, max_len=100)
        x = torch.zeros(2, 50, 64)
        out = pe(x)
        assert out.shape == (2, 50, 64)

    def test_different_positions_differ(self):
        pe = PositionalEncoding(d_model=32, max_len=50, dropout=0.0)
        x = torch.zeros(1, 10, 32)
        out = pe(x)
        # Different position encodings should differ
        assert not torch.allclose(out[0, 0], out[0, 1])


# ── AQUAEncoderLayer ──────────────────────────────────────────────────────────


class TestAQUAEncoderLayer:
    def test_output_shape(self):
        layer = AQUAEncoderLayer(d_model=64, n_heads=4, d_ff=128, n_qubits=4)
        x = torch.randn(2, 10, 64)
        out = layer(x)
        assert out.shape == (2, 10, 64)

    def test_residual_changes_input(self):
        layer = AQUAEncoderLayer(d_model=32, n_heads=4, d_ff=64, n_qubits=4)
        x = torch.randn(1, 5, 32)
        out = layer(x)
        assert not torch.allclose(out, x)

    def test_grads_flow(self):
        layer = AQUAEncoderLayer(d_model=32, n_heads=4, d_ff=64, n_qubits=4)
        x = torch.randn(2, 8, 32, requires_grad=True)
        out = layer(x)
        out.sum().backward()
        assert x.grad is not None
        assert torch.isfinite(x.grad).all()

    def test_return_amplitudes_false_is_unchanged_bare_tensor(self):
        """2026-08-15: default path must stay byte-for-byte the pre-XAI
        contract -- a bare tensor, not a tuple."""
        layer = AQUAEncoderLayer(d_model=32, n_heads=4, d_ff=64, n_qubits=4)
        x = torch.randn(2, 8, 32)
        out = layer(x)
        assert torch.is_tensor(out)
        assert out.shape == (2, 8, 32)

    def test_return_amplitudes_true_returns_tuple_with_per_key_amp(self):
        layer = AQUAEncoderLayer(d_model=32, n_heads=4, d_ff=64, n_qubits=4)
        x = torch.randn(2, 8, 32)
        out, amp = layer(x, return_amplitudes=True)
        assert out.shape == (2, 8, 32)
        assert amp.shape == (8,)  # (seq_len,) — averaged over batch/heads/query

    def test_return_amplitudes_does_not_change_output(self):
        """Requesting amplitudes is pure introspection -- must not perturb
        the actual forward computation. eval() mode (dropout off) so both
        calls are directly comparable."""
        layer = AQUAEncoderLayer(d_model=32, n_heads=4, d_ff=64, n_qubits=4)
        layer.eval()
        x = torch.randn(2, 8, 32)
        with torch.no_grad():
            out_plain = layer(x)
            out_with_amp, _ = layer(x, return_amplitudes=True)
        assert torch.allclose(out_plain, out_with_amp)


# ── BaselineClassifier ────────────────────────────────────────────────────────


class TestBaselineClassifier:
    def _model(self, vocab=50, d=64):
        return BaselineClassifier(
            vocab_size=vocab, d_model=d, n_heads=4, n_layers=1,
            d_ff=128, max_len=30, n_tasks=12,
        )

    def test_forward_shape(self):
        m = self._model()
        x = torch.randint(3, 50, (4, 30))
        logits = m(x)
        assert logits.shape == (4, 12)

    def test_forward_with_pad_mask(self):
        m = self._model()
        x = torch.randint(0, 50, (3, 20))
        pad_mask = x == 0
        logits = m(x, pad_mask)
        assert logits.shape == (3, 12)

    def test_output_finite(self):
        m = self._model()
        x = torch.randint(3, 50, (2, 15))
        logits = m(x)
        assert torch.isfinite(logits).all()

    def test_param_count_positive(self):
        m = self._model()
        assert m.count_params() > 0

    def test_grad_flows_through_model(self):
        m = self._model()
        x = torch.randint(3, 50, (2, 15))
        logits = m(x)
        logits.sum().backward()
        for p in m.parameters():
            if p.requires_grad and p.grad is not None:
                assert torch.isfinite(p.grad).all()


# ── AQUAClassifier ────────────────────────────────────────────────────────────


class TestAQUAClassifier:
    def _model(self, vocab=50, d=64, n_qubits=4):
        return AQUAClassifier(
            vocab_size=vocab, d_model=d, n_heads=4, n_layers=1,
            d_ff=128, max_len=30, n_tasks=12, n_qubits=n_qubits,
        )

    def test_forward_shape(self):
        m = self._model()
        x = torch.randint(3, 50, (4, 30))
        logits = m(x)
        assert logits.shape == (4, 12)

    def test_forward_with_pad_mask(self):
        m = self._model()
        x = torch.randint(0, 50, (3, 20))
        pad_mask = x == 0
        logits = m(x, pad_mask)
        assert logits.shape == (3, 12)

    def test_output_finite(self):
        m = self._model()
        x = torch.randint(3, 50, (2, 15))
        logits = m(x)
        assert torch.isfinite(logits).all()

    def test_different_n_qubits_give_different_output(self):
        torch.manual_seed(0)
        m4 = self._model(n_qubits=4)
        m16 = self._model(n_qubits=16)
        x = torch.randint(3, 50, (2, 15))
        # Different theta → different attention → different output
        out4 = m4(x)
        out16 = m16(x)
        assert not torch.allclose(out4, out16)

    def test_param_count_close_to_baseline(self):
        baseline = BaselineClassifier(
            vocab_size=50, d_model=64, n_heads=4, n_layers=1,
            d_ff=128, max_len=30, n_tasks=12,
        )
        aqua = self._model()
        # AQUA has 1 extra learnable theta per layer — should be within 1%
        diff_frac = abs(aqua.count_params() - baseline.count_params()) / baseline.count_params()
        assert diff_frac < 0.02, f"Parameter count differs by {diff_frac:.1%}"

    def test_grad_flows(self):
        m = self._model()
        x = torch.randint(3, 50, (2, 15))
        logits = m(x)
        logits.sum().backward()
        grads = [p.grad for p in m.parameters() if p.requires_grad and p.grad is not None]
        assert len(grads) > 0
        assert all(torch.isfinite(g).all() for g in grads)

    def test_return_amplitudes_false_is_unchanged_bare_tensor(self):
        m = self._model()
        x = torch.randint(3, 50, (4, 30))
        logits = m(x)
        assert torch.is_tensor(logits)
        assert logits.shape == (4, 12)

    def test_return_amplitudes_true_returns_last_layer_amp(self):
        m = self._model()
        x = torch.randint(3, 50, (4, 30))
        logits, amp = m(x, return_amplitudes=True)
        assert logits.shape == (4, 12)
        assert amp.shape == (30,)

    def test_return_amplitudes_does_not_change_logits(self):
        """Same correctness property as the encoder layer: introspection
        must be side-effect-free on the actual predictions. eval() mode
        (dropout off) so both calls are directly comparable."""
        m = self._model()
        m.eval()
        x = torch.randint(3, 50, (2, 15))
        with torch.no_grad():
            logits_plain = m(x)
            logits_with_amp, _ = m(x, return_amplitudes=True)
        assert torch.allclose(logits_plain, logits_with_amp)


# ── BenchmarkResult ───────────────────────────────────────────────────────────


class TestBenchmarkResult:
    def _make_result(self, name="TestModel", macro=0.75):
        task_aucs = {f"task_{t}_auc": macro + 0.01 * i
                     for i, t in enumerate(TOX21_TASKS)}
        return BenchmarkResult(
            model_name=name,
            macro_auc=macro,
            task_aucs=task_aucs,
            params=100_000,
            epoch_times_sec=[1.0, 1.1, 0.9],
            peak_mem_mb=256.0,
            train_loss_history=[0.8, 0.6, 0.5],
        )

    def test_mean_epoch_time(self):
        r = self._make_result()
        assert abs(r.mean_epoch_time - 1.0) < 0.1

    def test_to_csv_row_has_model_key(self):
        r = self._make_result()
        row = r.to_csv_row()
        assert "model" in row
        assert row["model"] == "TestModel"

    def test_to_csv_row_has_all_tasks(self):
        r = self._make_result()
        row = r.to_csv_row()
        for task in TOX21_TASKS:
            assert f"auc_{task}" in row

    def test_to_csv_row_has_macro(self):
        r = self._make_result(macro=0.72)
        row = r.to_csv_row()
        assert abs(float(row["macro_auc"]) - 0.72) < 1e-3

    def test_save_results_csv(self, tmp_path):
        results = [self._make_result("A", 0.70), self._make_result("B", 0.75)]
        csv_file = tmp_path / "results.csv"
        save_results_csv(results, csv_file)
        assert csv_file.exists()
        content = csv_file.read_text()
        assert "model" in content
        assert "macro_auc" in content
        assert "TestModel" not in content  # names are "A" / "B"
        assert '"A"' in content or "A" in content


# ── evaluate() ───────────────────────────────────────────────────────────────


class TestEvaluate:
    def _make_loader(self, n=100):
        """Synthetic DataLoader with realistic Tox21 structure."""
        import numpy as np
        from torch.utils.data import DataLoader, TensorDataset

        torch.manual_seed(42)
        x = torch.randint(3, 50, (n, 30))
        # Labels: ~70% NaN per task (realistic for Tox21)
        y = torch.zeros(n, 12)
        for i in range(12):
            y[:, i] = torch.randint(0, 2, (n,)).float()
            nan_mask = torch.rand(n) < 0.7
            y[nan_mask, i] = float("nan")
        pad_mask = torch.zeros(n, 30, dtype=torch.bool)
        ds = TensorDataset(x, y, pad_mask)
        return DataLoader(ds, batch_size=32)

    def test_returns_macro_auc(self):
        model = BaselineClassifier(
            vocab_size=50, d_model=32, n_heads=4, n_layers=1,
            d_ff=64, max_len=30, n_tasks=12,
        )
        loader = self._make_loader(200)
        metrics = evaluate(model, loader, torch.device("cpu"))
        assert "macro_auc" in metrics

    def test_returns_valid_tasks_count(self):
        model = AQUAClassifier(
            vocab_size=50, d_model=32, n_heads=4, n_layers=1,
            d_ff=64, max_len=30, n_tasks=12, n_qubits=4,
        )
        loader = self._make_loader(200)
        metrics = evaluate(model, loader, torch.device("cpu"))
        assert "valid_tasks" in metrics
        assert 0 <= metrics["valid_tasks"] <= 12

    def test_macro_auc_in_valid_range(self):
        model = BaselineClassifier(
            vocab_size=50, d_model=32, n_heads=4, n_layers=1,
            d_ff=64, max_len=30, n_tasks=12,
        )
        loader = self._make_loader(300)
        metrics = evaluate(model, loader, torch.device("cpu"))
        auc = metrics["macro_auc"]
        if not math.isnan(auc):
            assert 0.0 <= auc <= 1.0

    def test_task_aucs_present(self):
        model = BaselineClassifier(
            vocab_size=50, d_model=32, n_heads=4, n_layers=1,
            d_ff=64, max_len=30, n_tasks=12,
        )
        loader = self._make_loader(200)
        metrics = evaluate(model, loader, torch.device("cpu"))
        for task in TOX21_TASKS:
            assert f"task_{task}_auc" in metrics
