"""
Tox21 AQUA vs Transformer Benchmark
=====================================
Empirical comparison on Tox21 toxicity prediction (12 binary classification tasks):
  - Baseline Transformer : nn.MultiheadAttention  (Softmax)
  - AQUA Transformer     : GroverMultiHeadAttention (cos²(2εθ))

Everything else is identical: same d_model, n_heads, n_layers, d_ff, optimizer,
batch_size, epochs — isolating the attention mechanism as the only variable.

Usage:
    python benchmarks/tox21_aqua_benchmark.py
    python benchmarks/tox21_aqua_benchmark.py --epochs 20 --d-model 256
    python benchmarks/tox21_aqua_benchmark.py --fast      # 3 epochs, tiny model

Dataset  : Tox21 (MoleculeNet, ~7831 molecules, 12 tasks, NaN labels masked)
Input    : character-level SMILES tokenization (no RDKit required)
Metrics  : ROC-AUC per task + macro-AUC, seconds/epoch, peak memory, param count

Author: Benchmark for A.B.S.O.L.U.T.E. AQUA paradigm
Date  : June 2026
"""

import argparse
import csv
import gzip
import io
import math
import os
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset, random_split

# ── project root on sys.path ─────────────────────────────────────────────────
_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from core.grover_attention import GroverMultiHeadAttention  # noqa: E402

# ── constants ─────────────────────────────────────────────────────────────────

_TOX21_URL = "https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/tox21.csv.gz"
_TOX21_CACHE = Path(__file__).parent.parent / "data" / "tox21" / "tox21.csv"

TOX21_TASKS = [
    "NR-AR", "NR-AR-LBD", "NR-AhR", "NR-Aromatase",
    "NR-ER", "NR-ER-LBD", "NR-PPAR-gamma",
    "SR-ARE", "SR-ATAD5", "SR-HSE", "SR-MMP", "SR-p53",
]

# SMILES 2-char tokens (must be checked before single chars)
_SMILES_2CHAR = {
    "Cl", "Br", "Si", "Sn", "Na", "Mg", "Al", "Ca",
    "Fe", "Zn", "Se", "As", "Li", "@@",
}

_PAD_IDX = 0
_UNK_IDX = 1
_CLS_IDX = 2

# ── SMILES tokenizer ──────────────────────────────────────────────────────────


class SmilesTokenizer:
    """
    Character-level SMILES tokenizer with 2-char atom awareness.

    Recognises Cl, Br, Si, @@ etc. as single tokens.
    Special tokens: <PAD>=0, <UNK>=1, <CLS>=2.
    """

    def __init__(self) -> None:
        self._tok2id: Dict[str, int] = {"<PAD>": _PAD_IDX, "<UNK>": _UNK_IDX, "<CLS>": _CLS_IDX}
        self._id2tok: Dict[int, str] = {v: k for k, v in self._tok2id.items()}

    # ── vocabulary building ───────────────────────────────────────────────────

    def build_vocab(self, smiles_list: List[str]) -> None:
        """Scan all SMILES and assign integer IDs to every unique token."""
        seen: set = set()
        for smi in smiles_list:
            for tok in self._tokenize(smi):
                seen.add(tok)
        for tok in sorted(seen):
            if tok not in self._tok2id:
                idx = len(self._tok2id)
                self._tok2id[tok] = idx
                self._id2tok[idx] = tok

    @property
    def vocab_size(self) -> int:
        return len(self._tok2id)

    # ── tokenization ─────────────────────────────────────────────────────────

    @staticmethod
    def _tokenize(smiles: str) -> List[str]:
        """Split SMILES into tokens, handling 2-char atoms."""
        tokens: List[str] = []
        i = 0
        while i < len(smiles):
            two = smiles[i: i + 2]
            if two in _SMILES_2CHAR:
                tokens.append(two)
                i += 2
            else:
                tokens.append(smiles[i])
                i += 1
        return tokens

    def encode(self, smiles: str, max_len: int) -> List[int]:
        """
        Encode SMILES to token IDs.

        Prepends <CLS> token, truncates / pads to max_len.
        Returns list of length max_len.
        """
        ids = [_CLS_IDX] + [
            self._tok2id.get(t, _UNK_IDX) for t in self._tokenize(smiles)
        ]
        ids = ids[:max_len]
        ids += [_PAD_IDX] * (max_len - len(ids))
        return ids

    def decode(self, ids: List[int]) -> str:
        """Convert token IDs back to SMILES string (strips special tokens)."""
        return "".join(
            self._id2tok.get(i, "?")
            for i in ids
            if i not in (_PAD_IDX, _UNK_IDX, _CLS_IDX)
        )


# ── Tox21 dataset ─────────────────────────────────────────────────────────────


def _download_tox21() -> Path:
    """Download tox21.csv.gz and cache locally; return path to unpacked CSV."""
    _TOX21_CACHE.parent.mkdir(parents=True, exist_ok=True)
    if _TOX21_CACHE.exists():
        return _TOX21_CACHE
    print(f"Downloading Tox21 dataset from MoleculeNet...")
    try:
        with urllib.request.urlopen(_TOX21_URL, timeout=30) as resp:
            gz_data = resp.read()
    except Exception as exc:
        raise RuntimeError(
            f"Cannot download Tox21: {exc}\n"
            f"Place tox21.csv manually at {_TOX21_CACHE}"
        ) from exc
    with gzip.open(io.BytesIO(gz_data), "rt", encoding="utf-8") as f:
        text = f.read()
    _TOX21_CACHE.write_text(text, encoding="utf-8")
    print(f"Saved to {_TOX21_CACHE} ({len(text)//1024} KB)")
    return _TOX21_CACHE


def load_tox21_csv(csv_path: Path) -> Tuple[List[str], List[List[float]]]:
    """
    Parse Tox21 CSV.

    Returns:
        smiles_list: list of SMILES strings
        labels_list: list of [12 floats], NaN where label is missing
    """
    smiles_list: List[str] = []
    labels_list: List[List[float]] = []
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            smi = row.get("smiles", row.get("SMILES", "")).strip()
            if not smi:
                continue
            labels: List[float] = []
            for task in TOX21_TASKS:
                val = row.get(task, "").strip()
                labels.append(float(val) if val != "" else float("nan"))
            smiles_list.append(smi)
            labels_list.append(labels)
    return smiles_list, labels_list


class Tox21Dataset(Dataset):
    """
    Tox21 toxicity dataset — character-level SMILES, 12 binary tasks.

    Labels are float tensors; NaN encodes missing ground truth.
    """

    def __init__(
        self,
        smiles: List[str],
        labels: List[List[float]],
        tokenizer: SmilesTokenizer,
        max_len: int = 200,
    ) -> None:
        self.smiles = smiles
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_len = max_len

    def __len__(self) -> int:
        return len(self.smiles)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        ids = self.tokenizer.encode(self.smiles[idx], self.max_len)
        x = torch.tensor(ids, dtype=torch.long)
        y = torch.tensor(self.labels[idx], dtype=torch.float32)
        pad_mask = (x == _PAD_IDX)           # True where padding
        return x, y, pad_mask


# ── loss ──────────────────────────────────────────────────────────────────────


class MaskedBCELoss(nn.Module):
    """BCE loss that ignores NaN labels (missing assay results in Tox21)."""

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        """
        Args:
            logits : (batch, n_tasks) — raw model output
            targets: (batch, n_tasks) — 0/1 labels, NaN = missing

        Returns:
            Scalar loss (mean over valid label positions).
        """
        valid = ~torch.isnan(targets)
        if not valid.any():
            return logits.new_tensor(0.0, requires_grad=True)
        loss = F.binary_cross_entropy_with_logits(
            logits[valid], targets[valid], reduction="mean"
        )
        return loss


# ── positional encoding ───────────────────────────────────────────────────────


class PositionalEncoding(nn.Module):
    """Standard sinusoidal positional encoding."""

    def __init__(self, d_model: int, max_len: int = 512, dropout: float = 0.1) -> None:
        super().__init__()
        self.dropout = nn.Dropout(dropout)
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(max_len).unsqueeze(1).float()
        div_term = torch.exp(
            torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model)
        )
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term[:d_model // 2])
        self.register_buffer("pe", pe.unsqueeze(0))  # (1, max_len, d_model)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.pe[:, : x.size(1)]
        return self.dropout(x)


# ── AQUA encoder layer ────────────────────────────────────────────────────────


class AQUAEncoderLayer(nn.Module):
    """
    TransformerEncoderLayer equivalent using GroverMultiHeadAttention.

    Drop-in replacement for nn.TransformerEncoderLayer:
      Attention  : GroverMultiHeadAttention (cos²(2εθ)) instead of Softmax
      FFN        : identical 2-layer MLP
      Norm       : LayerNorm (pre-norm variant)
      Residual   : standard Add & Norm
    """

    def __init__(
        self,
        d_model: int,
        n_heads: int,
        d_ff: int,
        dropout: float = 0.1,
        n_qubits: int = 4,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
    ) -> None:
        super().__init__()
        self.self_attn = GroverMultiHeadAttention(
            d_model, n_heads, n_qubits, 
            learnable_tau=learnable_tau, learnable_eta=learnable_eta
        )
        self.linear1 = nn.Linear(d_model, d_ff)
        self.linear2 = nn.Linear(d_ff, d_model)
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)
        self.dropout = nn.Dropout(dropout)
        self.activation = nn.GELU()

    def forward(self, src: torch.Tensor) -> torch.Tensor:
        """
        Args:
            src: (batch, seq_len, d_model)
        Returns:
            (batch, seq_len, d_model)
        """
        attn_out = self.self_attn(src, src, src)
        src = self.norm1(src + self.dropout(attn_out))
        ffn_out = self.linear2(self.dropout(self.activation(self.linear1(src))))
        src = self.norm2(src + self.dropout(ffn_out))
        return src


# ── models ────────────────────────────────────────────────────────────────────


class BaselineClassifier(nn.Module):
    """
    Transformer classifier with standard Softmax attention.

    Architecture:
      SMILES char embedding → sinusoidal PE → N × TransformerEncoderLayer
      → mean pooling (padding masked) → linear head (n_tasks)
    """

    def __init__(
        self,
        vocab_size: int,
        d_model: int = 128,
        n_heads: int = 4,
        n_layers: int = 2,
        d_ff: int = 512,
        max_len: int = 200,
        n_tasks: int = 12,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, d_model, padding_idx=_PAD_IDX)
        self.pos_enc = PositionalEncoding(d_model, max_len, dropout)
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=n_heads, dim_feedforward=d_ff,
            dropout=dropout, activation="gelu", batch_first=True, norm_first=False,
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=n_layers)
        self.classifier = nn.Linear(d_model, n_tasks)

    def forward(
        self,
        x: torch.Tensor,
        pad_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """
        Args:
            x       : (batch, seq_len) token IDs
            pad_mask: (batch, seq_len) True where padding
        Returns:
            logits  : (batch, n_tasks)
        """
        emb = self.pos_enc(self.embedding(x))           # (B, S, D)
        enc = self.encoder(emb, src_key_padding_mask=pad_mask)
        # Mean pool over non-padding positions
        if pad_mask is not None:
            valid = (~pad_mask).unsqueeze(-1).float()   # (B, S, 1)
            pooled = (enc * valid).sum(1) / valid.sum(1).clamp(min=1.0)
        else:
            pooled = enc.mean(1)                        # (B, D)
        return self.classifier(pooled)                  # (B, n_tasks)

    def count_params(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)


class AQUAClassifier(nn.Module):
    """
    Transformer classifier with AQUA Grover attention (cos²(2εθ)).

    Architecture identical to BaselineClassifier except:
      N × AQUAEncoderLayer instead of N × TransformerEncoderLayer
    """

    def __init__(
        self,
        vocab_size: int,
        d_model: int = 128,
        n_heads: int = 4,
        n_layers: int = 2,
        d_ff: int = 512,
        max_len: int = 200,
        n_tasks: int = 12,
        dropout: float = 0.1,
        n_qubits: int = 4,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
    ) -> None:
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, d_model, padding_idx=_PAD_IDX)
        self.pos_enc = PositionalEncoding(d_model, max_len, dropout)
        self.layers = nn.ModuleList([
            AQUAEncoderLayer(d_model, n_heads, d_ff, dropout, n_qubits, learnable_tau, learnable_eta)
            for _ in range(n_layers)
        ])
        self.norm = nn.LayerNorm(d_model)
        self.classifier = nn.Linear(d_model, n_tasks)

    def forward(
        self,
        x: torch.Tensor,
        pad_mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """
        Args:
            x       : (batch, seq_len) token IDs
            pad_mask: (batch, seq_len) True where padding (used for pooling only)
        Returns:
            logits  : (batch, n_tasks)
        """
        emb = self.pos_enc(self.embedding(x))
        src = emb
        for layer in self.layers:
            src = layer(src)
        src = self.norm(src)
        # Mean pool (padding masked)
        if pad_mask is not None:
            valid = (~pad_mask).unsqueeze(-1).float()
            pooled = (src * valid).sum(1) / valid.sum(1).clamp(min=1.0)
        else:
            pooled = src.mean(1)
        return self.classifier(pooled)

    def count_params(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)


# ── training / evaluation ─────────────────────────────────────────────────────


def train_epoch(
    model: nn.Module,
    loader: DataLoader,
    optimizer: torch.optim.Optimizer,
    loss_fn: MaskedBCELoss,
    device: torch.device,
) -> float:
    """One training epoch. Returns mean loss."""
    model.train()
    total_loss = 0.0
    n_batches = 0
    for x, y, pad_mask in loader:
        x, y, pad_mask = x.to(device), y.to(device), pad_mask.to(device)
        optimizer.zero_grad()
        logits = model(x, pad_mask)
        loss = loss_fn(logits, y)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()
        total_loss += loss.item()
        n_batches += 1
    return total_loss / max(n_batches, 1)


def evaluate(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
) -> Dict[str, float]:
    """
    Evaluate model on loader.

    Returns:
        Dict with keys:
          - "task_{name}_auc"  : ROC-AUC per task (or NaN if < 2 classes in test)
          - "macro_auc"        : mean over tasks with valid AUC
          - "valid_tasks"      : count of tasks with valid AUC
    """
    try:
        from sklearn.metrics import roc_auc_score
    except ImportError:
        raise RuntimeError("scikit-learn required: pip install scikit-learn")

    import numpy as np

    model.eval()
    all_logits: List[torch.Tensor] = []
    all_labels: List[torch.Tensor] = []
    with torch.no_grad():
        for x, y, pad_mask in loader:
            x, pad_mask = x.to(device), pad_mask.to(device)
            logits = model(x, pad_mask).cpu()
            all_logits.append(logits)
            all_labels.append(y)

    logits_np = torch.cat(all_logits, dim=0).numpy()     # (N, 12)
    labels_np = torch.cat(all_labels, dim=0).numpy()     # (N, 12)

    results: Dict[str, float] = {}
    aucs: List[float] = []
    for i, task in enumerate(TOX21_TASKS):
        mask = ~np.isnan(labels_np[:, i])
        if mask.sum() < 10 or len(np.unique(labels_np[mask, i])) < 2:
            results[f"task_{task}_auc"] = float("nan")
            continue
        auc = float(roc_auc_score(labels_np[mask, i], logits_np[mask, i]))
        results[f"task_{task}_auc"] = auc
        aucs.append(auc)

    results["macro_auc"] = float(sum(aucs) / len(aucs)) if aucs else float("nan")
    results["valid_tasks"] = len(aucs)
    return results


# ── benchmark result ──────────────────────────────────────────────────────────


@dataclass
class BenchmarkResult:
    model_name: str
    macro_auc: float
    task_aucs: Dict[str, float]
    params: int
    epoch_times_sec: List[float]
    peak_mem_mb: float
    train_loss_history: List[float] = field(default_factory=list)
    # ── energy accounting (session 193) ──
    energy_joules: float = 0.0        # measured (RAPL) or estimated
    cpu_seconds: float = 0.0          # process CPU time of training
    energy_method: str = "none"       # "rapl_measured" | "cpu_time_estimate"

    @property
    def mean_epoch_time(self) -> float:
        return sum(self.epoch_times_sec) / max(len(self.epoch_times_sec), 1)

    @property
    def energy_wh(self) -> float:
        """Energy in watt-hours (1 Wh = 3600 J)."""
        return self.energy_joules / 3600.0

    def to_csv_row(self) -> Dict[str, object]:
        row: Dict[str, object] = {
            "model": self.model_name,
            "macro_auc": round(self.macro_auc, 4),
            "params": self.params,
            "mean_epoch_sec": round(self.mean_epoch_time, 2),
            "peak_mem_mb": round(self.peak_mem_mb, 1),
            "energy_wh": round(self.energy_wh, 3),
            "cpu_seconds": round(self.cpu_seconds, 1),
            "energy_method": self.energy_method,
        }
        for task in TOX21_TASKS:
            val = self.task_aucs.get(f"task_{task}_auc", float("nan"))
            row[f"auc_{task}"] = round(val, 4) if not math.isnan(val) else "NaN"
        return row


def save_results_csv(results: List[BenchmarkResult], path: Path) -> None:
    """Save benchmark results to CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [r.to_csv_row() for r in results]
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def save_results_plot(results: List[BenchmarkResult], path: Path) -> None:
    """Save comparison bar chart (requires matplotlib)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        print("matplotlib not available — skipping plot")
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    tasks = TOX21_TASKS
    x = np.arange(len(tasks) + 1)  # +1 for Macro
    width = 0.35

    fig, axes = plt.subplots(1, 2, figsize=(16, 6))

    # AUC comparison
    ax = axes[0]
    colors = ["#4A90D9", "#E8503A", "#2ECC71", "#F39C12"]
    for j, res in enumerate(results):
        aucs = [
            res.task_aucs.get(f"task_{t}_auc", float("nan")) for t in tasks
        ] + [res.macro_auc]
        aucs_clean = [a if not math.isnan(a) else 0.0 for a in aucs]
        offset = (j - (len(results) - 1) / 2) * width
        bars = ax.bar(x + offset, aucs_clean, width, label=res.model_name,
                      color=colors[j % len(colors)], alpha=0.85, edgecolor="white")
        for bar, auc in zip(bars, aucs):
            if not math.isnan(auc):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.005,
                        f"{auc:.3f}", ha="center", va="bottom", fontsize=6.5, rotation=45)

    ax.set_xlabel("Task", fontsize=11)
    ax.set_ylabel("ROC-AUC", fontsize=11)
    ax.set_title("Tox21: AQUA vs Baseline — ROC-AUC per task", fontsize=12, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(tasks + ["Macro"], rotation=35, ha="right", fontsize=8)
    ax.set_ylim(0.4, 1.02)
    ax.axhline(0.5, color="gray", linestyle="--", linewidth=0.8, alpha=0.6, label="Random")
    ax.legend(fontsize=9)
    ax.grid(axis="y", alpha=0.3)

    # Training loss curves
    ax2 = axes[1]
    for j, res in enumerate(results):
        if res.train_loss_history:
            epochs = list(range(1, len(res.train_loss_history) + 1))
            ax2.plot(epochs, res.train_loss_history, marker="o", markersize=3,
                     label=res.model_name, color=colors[j % len(colors)], linewidth=2)
    ax2.set_xlabel("Epoch", fontsize=11)
    ax2.set_ylabel("Training Loss (BCE)", fontsize=11)
    ax2.set_title("Training Loss Convergence", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9)
    ax2.grid(alpha=0.3)

    # Summary text box
    summary_lines = []
    for res in results:
        summary_lines.append(
            f"{res.model_name}: AUC={res.macro_auc:.4f}  "
            f"t={res.mean_epoch_time:.1f}s/ep  "
            f"mem={res.peak_mem_mb:.0f}MB  "
            f"params={res.params:,}"
        )
    fig.text(0.5, 0.01, " | ".join(summary_lines), ha="center", fontsize=8.5,
             style="italic", color="#333333")

    plt.tight_layout(rect=[0, 0.04, 1, 1])
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Plot saved → {path}")


# ── peak memory helper ────────────────────────────────────────────────────────


def _peak_mem_mb(device: torch.device) -> float:
    if device.type == "cuda":
        return torch.cuda.max_memory_allocated(device) / 1024 ** 2
    # CPU: approximate via psutil if available
    try:
        import psutil
        return psutil.Process(os.getpid()).memory_info().rss / 1024 ** 2
    except ImportError:
        return 0.0


# ── energy meter (session 193) ────────────────────────────────────────────────
#
# Honest energy accounting policy:
#   1. Intel RAPL (Linux, /sys/class/powercap) — REAL measured package energy.
#   2. Fallback — ESTIMATE: process CPU-seconds x --cpu-watts (default 28 W,
#      typical mobile-CPU package power under sustained load). The method is
#      always reported next to the number; estimates are never presented as
#      measurements. Same policy as the AMT papers: чесні числа або позначка
#      "(оцінка)".


_RAPL_PATH = "/sys/class/powercap/intel-rapl:0/energy_uj"


class EnergyMeter:
    """Per-training-run energy meter: RAPL if available, else CPU-time estimate."""

    def __init__(self, cpu_watts: float = 28.0):
        self.cpu_watts = cpu_watts
        self._rapl_start: Optional[float] = None
        self._cpu_start: float = 0.0

    @staticmethod
    def _read_rapl_uj() -> Optional[float]:
        try:
            with open(_RAPL_PATH, "r", encoding="ascii") as f:
                return float(f.read().strip())
        except (OSError, ValueError):
            return None

    def start(self) -> None:
        self._rapl_start = self._read_rapl_uj()
        self._cpu_start = time.process_time()

    def stop(self) -> Dict[str, object]:
        cpu_seconds = time.process_time() - self._cpu_start
        rapl_end = self._read_rapl_uj() if self._rapl_start is not None else None
        if self._rapl_start is not None and rapl_end is not None \
                and rapl_end >= self._rapl_start:
            joules = (rapl_end - self._rapl_start) / 1.0e6
            method = "rapl_measured"
        else:
            joules = cpu_seconds * self.cpu_watts
            method = "cpu_time_estimate"
        return {
            "energy_joules": joules,
            "cpu_seconds": cpu_seconds,
            "energy_method": method,
        }


# ── main benchmark runner ─────────────────────────────────────────────────────


def run_benchmark(
    epochs: int = 10,
    d_model: int = 128,
    n_heads: int = 4,
    n_layers: int = 2,
    d_ff: int = 512,
    max_len: int = 200,
    batch_size: int = 64,
    lr: float = 1e-3,
    n_qubits: int = 4,
    train_frac: float = 0.8,
    seed: int = 42,
    device_str: str = "cpu",
    cpu_watts: float = 28.0,
    learnable_tau: bool = False,
    learnable_eta: bool = False,
) -> List[BenchmarkResult]:
    """
    Full benchmark: download data → build models → train → evaluate → report.

    Returns list of BenchmarkResult (one per model).
    """
    torch.manual_seed(seed)
    device = torch.device(device_str if torch.cuda.is_available() else "cpu")

    # ── data ─────────────────────────────────────────────────────────────────
    print("Loading Tox21 dataset...")
    csv_path = _download_tox21()
    smiles, labels = load_tox21_csv(csv_path)
    print(f"  {len(smiles)} molecules loaded, {len(TOX21_TASKS)} tasks")

    tokenizer = SmilesTokenizer()
    tokenizer.build_vocab(smiles)
    print(f"  Vocabulary: {tokenizer.vocab_size} tokens")

    full_ds = Tox21Dataset(smiles, labels, tokenizer, max_len)
    n_train = int(len(full_ds) * train_frac)
    n_test = len(full_ds) - n_train
    train_ds, test_ds = random_split(
        full_ds, [n_train, n_test],
        generator=torch.Generator().manual_seed(seed),
    )
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True,
                              num_workers=0, pin_memory=(device.type == "cuda"))
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False,
                             num_workers=0)
    print(f"  Train: {n_train}  |  Test: {n_test}")

    # ── shared config ─────────────────────────────────────────────────────────
    model_kwargs = dict(
        vocab_size=tokenizer.vocab_size,
        d_model=d_model, n_heads=n_heads, n_layers=n_layers,
        d_ff=d_ff, max_len=max_len, n_tasks=len(TOX21_TASKS),
    )
    loss_fn = MaskedBCELoss()
    results: List[BenchmarkResult] = []

    # ── iterate over both models ──────────────────────────────────────────────
    configs = [
        ("Baseline (Softmax)", BaselineClassifier, {}),
        (f"AQUA (cos²·θ, n_qubits={n_qubits})", AQUAClassifier, {
            "n_qubits": n_qubits, 
            "learnable_tau": learnable_tau, 
            "learnable_eta": learnable_eta
        }),
    ]

    for name, ModelClass, extra_kwargs in configs:
        print(f"\n{'='*60}")
        print(f"  Training: {name}")
        print(f"{'='*60}")

        torch.manual_seed(seed)
        model = ModelClass(**model_kwargs, **extra_kwargs).to(device)
        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

        if device.type == "cuda":
            torch.cuda.reset_peak_memory_stats(device)

        epoch_times: List[float] = []
        loss_history: List[float] = []

        meter = EnergyMeter(cpu_watts=cpu_watts)
        meter.start()
        for ep in range(1, epochs + 1):
            t0 = time.perf_counter()
            loss_val = train_epoch(model, train_loader, optimizer, loss_fn, device)
            scheduler.step()
            elapsed = time.perf_counter() - t0
            epoch_times.append(elapsed)
            loss_history.append(loss_val)
            print(f"  Epoch {ep:>2}/{epochs}  loss={loss_val:.4f}  t={elapsed:.1f}s")
        energy = meter.stop()

        print("  Evaluating...")
        eval_metrics = evaluate(model, test_loader, device)
        macro = eval_metrics.get("macro_auc", float("nan"))
        valid = int(eval_metrics.get("valid_tasks", 0))

        peak_mem = _peak_mem_mb(device)
        params = model.count_params()

        res = BenchmarkResult(
            model_name=name,
            macro_auc=macro,
            task_aucs=eval_metrics,
            params=params,
            epoch_times_sec=epoch_times,
            peak_mem_mb=peak_mem,
            train_loss_history=loss_history,
            energy_joules=float(energy["energy_joules"]),
            cpu_seconds=float(energy["cpu_seconds"]),
            energy_method=str(energy["energy_method"]),
        )
        results.append(res)

        em_tag = "measured" if res.energy_method == "rapl_measured" else "estimate"
        print(f"  Macro ROC-AUC : {macro:.4f}  ({valid}/{len(TOX21_TASKS)} tasks)")
        print(f"  Parameters    : {params:,}")
        print(f"  Time/epoch    : {res.mean_epoch_time:.2f}s")
        print(f"  Peak memory   : {peak_mem:.1f} MB")
        print(f"  Energy        : {res.energy_wh:.3f} Wh ({em_tag}: {res.energy_method})")

    return results


def print_summary(results: List[BenchmarkResult]) -> None:
    """Print formatted comparison table."""
    print(f"\n{'═'*70}")
    print("  TOX21 BENCHMARK — AQUA vs TRANSFORMER SUMMARY")
    print(f"{'═'*70}")
    header = f"{'Task':<16}" + "".join(f"{r.model_name[:18]:>20}" for r in results)
    print(header)
    print("─" * 70)

    for task in TOX21_TASKS:
        row = f"{task:<16}"
        vals: List[float] = []
        for res in results:
            v = res.task_aucs.get(f"task_{task}_auc", float("nan"))
            vals.append(v)
        for v in vals:
            row += f"{'NaN':>20}" if math.isnan(v) else f"{v:>20.4f}"
        if len(vals) == 2 and not any(math.isnan(v) for v in vals):
            delta = vals[1] - vals[0]
            sign = "+" if delta >= 0 else ""
            row += f"  Δ={sign}{delta:+.4f}"
        print(row)

    print("─" * 70)
    macro_row = f"{'MACRO AUC':<16}"
    macros: List[float] = []
    for res in results:
        macro_row += f"{res.macro_auc:>20.4f}"
        macros.append(res.macro_auc)
    if len(macros) == 2:
        delta = macros[1] - macros[0]
        sign = "+" if delta >= 0 else ""
        macro_row += f"  Δ={sign}{delta:+.4f} ({delta/macros[0]*100:+.1f}%)"
    print(macro_row)
    print(f"{'═'*70}")

    for res in results:
        em_tag = "meas" if res.energy_method == "rapl_measured" else "est"
        print(
            f"  {res.model_name[:30]:<30}  "
            f"params={res.params:>7,}  "
            f"t/ep={res.mean_epoch_time:>5.1f}s  "
            f"mem={res.peak_mem_mb:>6.1f}MB  "
            f"E={res.energy_wh:>6.3f}Wh({em_tag})"
        )

    # Energy delta AQUA vs baseline (the "economy for nature" headline).
    if len(results) == 2 and results[0].energy_joules > 0:
        base, aqua = results[0], results[1]
        dj = aqua.energy_joules - base.energy_joules
        pct = dj / base.energy_joules * 100.0
        same_method = base.energy_method == aqua.energy_method
        note = "" if same_method else "  [WARN: mixed energy methods]"
        print("─" * 70)
        print(
            f"  ENERGY Δ (AQUA − Baseline): {dj:+.1f} J "
            f"({pct:+.1f}%) | method={aqua.energy_method}{note}"
        )
    print(f"{'═'*70}\n")


# ── CLI ───────────────────────────────────────────────────────────────────────


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Tox21 AQUA vs Transformer benchmark")
    p.add_argument("--epochs",    type=int,   default=5)
    p.add_argument("--d-model",   type=int,   default=128)
    p.add_argument("--learnable-tau", action="store_true", default=True, help="Enable learnable Quantum Temperature in AQUA")
    p.add_argument("--learnable-eta", action="store_true", default=True, help="Enable Context-Aware Adaptive Temperature (AQUA-Evolution Phase III)")
    p.add_argument("--n-heads",   type=int,   default=4)
    p.add_argument("--n-layers",  type=int,   default=2)
    p.add_argument("--d-ff",      type=int,   default=512)
    p.add_argument("--max-len",   type=int,   default=200)
    p.add_argument("--batch",     type=int,   default=64)
    p.add_argument("--lr",        type=float, default=1e-3)
    p.add_argument("--n-qubits",  type=int,   default=32)
    p.add_argument("--cpu-watts", type=float, default=28.0,
                   help="CPU package power (W) for energy ESTIMATE when RAPL "
                        "is unavailable. Ignored if /sys RAPL is readable.")
    p.add_argument("--device",    type=str,   default="cuda")
    p.add_argument("--fast",      action="store_true",
                   help="Quick run: 3 epochs, d_model=64, for CI/testing")
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    if args.fast:
        args.epochs = 3
        args.d_model = 64
        args.d_ff = 256
        args.n_layers = 1
        args.batch = 32

    print(f"\nTox21 AQUA vs Transformer Benchmark")
    print(f"  d_model={args.d_model}  n_heads={args.n_heads}  "
          f"n_layers={args.n_layers}  d_ff={args.d_ff}  epochs={args.epochs}")
    print(f"  n_qubits={args.n_qubits}  batch={args.batch}  lr={args.lr}")

    results = run_benchmark(
        epochs=args.epochs,
        d_model=args.d_model,
        n_heads=args.n_heads,
        n_layers=args.n_layers,
        d_ff=args.d_ff,
        max_len=args.max_len,
        batch_size=args.batch,
        lr=args.lr,
        n_qubits=args.n_qubits,
        device_str=args.device,
        cpu_watts=args.cpu_watts,
        learnable_tau=args.learnable_tau,
        learnable_eta=args.learnable_eta,
    )

    print_summary(results)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_dir = Path(__file__).parent / "results"
    csv_path = results_dir / f"tox21_benchmark_{ts}.csv"
    png_path = results_dir / f"tox21_benchmark_{ts}.png"

    save_results_csv(results, csv_path)
    print(f"Results CSV → {csv_path}")

    save_results_plot(results, png_path)


if __name__ == "__main__":
    main()
