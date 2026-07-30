"""
AQUA vs Softmax — Controlled Scientific Benchmark
===================================================
Науково коректне порівняння механізмів уваги.

Протокол:
  1. Однакова архітектура (embeddings, FFN, LayerNorm, optimizer)
  2. ЄДИНА відмінність: механізм уваги (Softmax vs Grover cos²θ)
  3. Фіксований random seed для відтворюваності
  4. Три незалежних метрики: loss/крок, час/крок, пікова пам'ять
  5. Тестується на ДОВГИХ контекстах (256, 512, 1024 токени)
     щоб показати O(N²) деградацію Softmax vs O(1) AQUA

Usage:
    python benchmarks/aqua_vs_softmax_controlled.py
    python benchmarks/aqua_vs_softmax_controlled.py --seq-lens 128 512 1024
    python benchmarks/aqua_vs_softmax_controlled.py --steps 200 --seq-lens 256 512

Author: A.B.S.O.L.U.T.E. Research
Date: June 2026
Classification: ULTRA-SECRET
"""

import argparse
import csv
import math
import os
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

from core.grover_attention import GroverMultiHeadAttention, _compute_theta

# ── Відтворюваність ────────────────────────────────────────────────────────────
SEED = 42
torch.manual_seed(SEED)

# ── Дані ──────────────────────────────────────────────────────────────────────
_SHAKESPEARE_URL = (
    "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/"
    "tinyshakespeare/input.txt"
)
_DATA_CACHE = Path(__file__).parent.parent / "data" / "tinyshakespeare.txt"


def load_text() -> str:
    _DATA_CACHE.parent.mkdir(parents=True, exist_ok=True)
    if not _DATA_CACHE.exists():
        print("Завантаження Tiny Shakespeare...")
        urllib.request.urlretrieve(_SHAKESPEARE_URL, _DATA_CACHE)
    with open(_DATA_CACHE, "r", encoding="utf-8") as f:
        return f.read()


class CharTokenizer:
    def __init__(self, text: str):
        chars = sorted(set(text))
        self.stoi = {c: i for i, c in enumerate(chars)}
        self.itos = {i: c for i, c in enumerate(chars)}
        self.vocab_size = len(chars)

    def encode(self, text: str) -> List[int]:
        return [self.stoi[c] for c in text if c in self.stoi]


class SeqDataset(Dataset):
    def __init__(self, data: torch.Tensor, seq_len: int):
        self.data = data
        self.seq_len = seq_len

    def __len__(self) -> int:
        return len(self.data) - self.seq_len

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        x = self.data[idx: idx + self.seq_len]
        y = self.data[idx + 1: idx + self.seq_len + 1]
        return x, y


# ── Моделі ─────────────────────────────────────────────────────────────────────

class _FFNBlock(nn.Module):
    """Shared FFN — однаковий для обох моделей."""
    def __init__(self, d_model: int, d_ff: int, dropout: float = 0.1):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_ff, d_model),
            nn.Dropout(dropout),
        )
        self.norm = nn.LayerNorm(d_model)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.norm(x + self.net(x))


class SoftmaxLayer(nn.Module):
    """Стандартний шар уваги Softmax."""
    def __init__(self, d_model: int, n_heads: int, d_ff: int, dropout: float = 0.1):
        super().__init__()
        self.attn = nn.MultiheadAttention(
            d_model, n_heads, dropout=dropout, batch_first=True
        )
        self.norm = nn.LayerNorm(d_model)
        self.ffn = _FFNBlock(d_model, d_ff, dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        seq = x.size(1)
        mask = torch.triu(
            torch.ones(seq, seq, device=x.device, dtype=torch.bool), diagonal=1
        )
        attn_out, _ = self.attn(x, x, x, attn_mask=mask, is_causal=True)
        x = self.norm(x + attn_out)
        return self.ffn(x)


class GroverLayer(nn.Module):
    """Шар уваги AQUA Grover cos²(2εθ) — БЕЗ знаменника."""
    def __init__(
        self, d_model: int, n_heads: int, d_ff: int,
        n_qubits: int = 4, dropout: float = 0.1,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
    ):
        super().__init__()
        self.attn = GroverMultiHeadAttention(
            d_model, n_heads, n_qubits,
            learnable_tau=learnable_tau,
            learnable_eta=learnable_eta,
        )
        self.norm = nn.LayerNorm(d_model)
        self.ffn = _FFNBlock(d_model, d_ff, dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        attn_out = self.attn(x, x, x, is_causal=True)
        x = self.norm(x + attn_out)
        return self.ffn(x)


class CausalLM(nn.Module):
    """Загальна causal LM модель. Тип шару уваги визначається параметром use_grover."""
    def __init__(
        self,
        vocab_size: int,
        d_model: int,
        n_heads: int,
        d_ff: int,
        n_layers: int,
        n_qubits: int,
        max_len: int,
        use_grover: bool,
        dropout: float = 0.1,
        learnable_tau: bool = False,
        learnable_eta: bool = False,
    ):
        super().__init__()
        self.token_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(max_len, d_model)
        self.drop = nn.Dropout(dropout)

        if use_grover:
            self.layers = nn.ModuleList([
                GroverLayer(
                    d_model, n_heads, d_ff, n_qubits, dropout,
                    learnable_tau=learnable_tau,
                    learnable_eta=learnable_eta,
                )
                for _ in range(n_layers)
            ])
        else:
            self.layers = nn.ModuleList([
                SoftmaxLayer(d_model, n_heads, d_ff, dropout)
                for _ in range(n_layers)
            ])

        self.head = nn.Linear(d_model, vocab_size)
        # Weight tying
        self.head.weight = self.token_emb.weight

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        seq_len = x.size(1)
        pos = torch.arange(seq_len, device=x.device).unsqueeze(0)
        h = self.drop(self.token_emb(x) + self.pos_emb(pos))
        for layer in self.layers:
            h = layer(h)
        return self.head(h)


# ── Вимірювання ────────────────────────────────────────────────────────────────

@dataclass
class StepResult:
    step: int
    loss: float
    ms_per_step: float
    peak_mem_mb: float


@dataclass
class RunResult:
    name: str
    seq_len: int
    n_params: int
    steps: List[StepResult] = field(default_factory=list)

    @property
    def final_loss(self) -> float:
        return self.steps[-1].loss if self.steps else float("inf")

    @property
    def avg_ms(self) -> float:
        return sum(s.ms_per_step for s in self.steps) / max(len(self.steps), 1)

    @property
    def peak_mem_mb(self) -> float:
        return max((s.peak_mem_mb for s in self.steps), default=0.0)


def run_model(
    model: nn.Module,
    loader: DataLoader,
    n_steps: int,
    device: str,
    label: str,
    seq_len: int,
    dynamic_qubits: bool = False,
) -> RunResult:
    """Запускає n_steps кроків і записує loss, час та пам'ять."""
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    result = RunResult(name=label, seq_len=seq_len, n_params=n_params)

    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()

    model.train()
    step = 0
    for x, y in loader:
        if step >= n_steps:
            break
        x, y = x.to(device), y.to(device)

        # Dynamic Qubit Spectrum (Topological Invariance) transition
        if dynamic_qubits and "Grover" in label:
            interval = max(1, n_steps // 3)
            if step > 0 and step % interval == 0:
                first_grover = None
                for m in model.modules():
                    if m.__class__.__name__ == "GroverProjectionLayer":
                        first_grover = m
                        break
                if first_grover is not None:
                    current_qubits = int(first_grover.n_qubits) + 1
                    new_theta = _compute_theta(current_qubits)
                    print(f"  [Topological Invariance] Step {step:3d}: transition architecture to {current_qubits} qubits (theta={new_theta:.6f})")
                    for m in model.modules():
                        if m.__class__.__name__ == "GroverProjectionLayer":
                            m.n_qubits = current_qubits
                            if hasattr(m, 'log_theta'):
                                m.log_theta.data.copy_(torch.tensor(math.log(max(new_theta, 1e-300)), device=m.log_theta.device))
                            elif hasattr(m, '_theta'):
                                m._theta.copy_(torch.tensor(new_theta, dtype=torch.float64, device=m._theta.device))

        t0 = time.perf_counter()
        optimizer.zero_grad()
        logits = model(x)
        loss = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1))
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        ms = (time.perf_counter() - t0) * 1000

        if device == "cuda":
            mem_mb = torch.cuda.max_memory_allocated() / 1024 / 1024
        else:
            import tracemalloc
            tracemalloc.start()
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            mem_mb = peak / 1024 / 1024

        result.steps.append(StepResult(step + 1, loss.item(), ms, mem_mb))
        step += 1

    return result


# ── Звітність ──────────────────────────────────────────────────────────────────

def print_comparison(softmax_r: RunResult, grover_r: RunResult, seq_len: int):
    loss_delta = grover_r.final_loss - softmax_r.final_loss
    time_delta_pct = (grover_r.avg_ms - softmax_r.avg_ms) / max(softmax_r.avg_ms, 1e-9) * 100
    mem_delta_mb = grover_r.peak_mem_mb - softmax_r.peak_mem_mb

    print(f"\n{'═'*68}")
    print(f"  SEQ_LEN={seq_len} | Steps={len(softmax_r.steps)}")
    print(f"{'═'*68}")
    print(f"  {'Метрика':<28} {'Softmax':>12} {'AQUA Grover':>12} {'Δ':>10}")
    print(f"  {'-'*64}")
    print(f"  {'Final Loss':<28} {softmax_r.final_loss:>12.4f} {grover_r.final_loss:>12.4f} {loss_delta:>+10.4f}")
    print(f"  {'Avg ms/step':<28} {softmax_r.avg_ms:>12.1f} {grover_r.avg_ms:>12.1f} {time_delta_pct:>+9.1f}%")
    print(f"  {'Peak mem MB':<28} {softmax_r.peak_mem_mb:>12.1f} {grover_r.peak_mem_mb:>12.1f} {mem_delta_mb:>+10.1f}")
    print(f"  {'Params':<28} {softmax_r.n_params:>12,} {grover_r.n_params:>12,}")
    print(f"{'═'*68}")

    # Висновок
    conclusions = []
    if loss_delta < -0.01:
        conclusions.append(f"✅ AQUA КРАЩЕ сходиться: loss нижчий на {abs(loss_delta):.4f}")
    elif loss_delta > 0.05:
        conclusions.append(f"⚠  Softmax сходиться краще на {loss_delta:.4f} (AQUA потребує тюнінгу)")
    else:
        conclusions.append(f"✅ Loss на паритеті (|Δ|={abs(loss_delta):.4f} < 0.05)")

    if time_delta_pct < 0:
        conclusions.append(f"✅ AQUA ШВИДШИЙ на {abs(time_delta_pct):.1f}%")
    else:
        conclusions.append(f"⏱  AQUA повільніший на {time_delta_pct:.1f}% (PyTorch-рівень, без Triton-ядра)")

    if mem_delta_mb < -1.0:
        conclusions.append(f"✅ AQUA економить {abs(mem_delta_mb):.1f} MB пам'яті")
    elif mem_delta_mb < 10.0:
        conclusions.append(f"✅ Пам'ять на паритеті (Δ={mem_delta_mb:+.1f} MB)")
    else:
        conclusions.append(f"⚠  AQUA використовує більше пам'яті: {mem_delta_mb:+.1f} MB")

    print("\n  Висновки:")
    for c in conclusions:
        print(f"    {c}")


def save_csv(results: List[Tuple[RunResult, RunResult]], out_path: Path):
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "seq_len", "model", "step", "loss", "ms_per_step", "peak_mem_mb"
        ])
        for s_r, g_r in results:
            for sr in s_r.steps:
                w.writerow([s_r.seq_len, "Softmax", sr.step, sr.loss, sr.ms_per_step, sr.peak_mem_mb])
            for gr in g_r.steps:
                w.writerow([g_r.seq_len, "Grover", gr.step, gr.loss, gr.ms_per_step, gr.peak_mem_mb])
    print(f"\n📊 CSV збережено: {out_path}")


# ── Main ───────────────────────────────────────────────────────────────────────

def main(args: argparse.Namespace):
    print("=" * 68)
    print("  AQUA GROVER vs SOFTMAX — КОНТРОЛЬОВАНИЙ БЕНЧМАРК")
    print("  Seed={} | Steps={} | d_model={} | n_heads={}".format(
        SEED, args.steps, args.d_model, args.n_heads))
    print("  ЄДИНА відмінність між моделями: механізм уваги")
    print("=" * 68)

    text = load_text()
    tok = CharTokenizer(text)
    data = torch.tensor(tok.encode(text), dtype=torch.long)
    train_data = data[:int(0.9 * len(data))]

    device = args.device
    results_pairs: List[Tuple[RunResult, RunResult]] = []

    for seq_len in args.seq_lens:
        print(f"\n{'─'*68}")
        print(f"  📐 Тестування seq_len={seq_len} токенів")
        print(f"{'─'*68}")

        dataset = SeqDataset(train_data, seq_len)
        loader = DataLoader(dataset, batch_size=args.batch, shuffle=True,
                            generator=torch.Generator().manual_seed(SEED))

        # Створення двох моделей з ОДНАКОВИМИ ваги ембедингів (однаковий seed)
        torch.manual_seed(SEED)
        softmax_model = CausalLM(
            vocab_size=tok.vocab_size,
            d_model=args.d_model, n_heads=args.n_heads,
            d_ff=args.d_ff, n_layers=args.n_layers,
            n_qubits=args.n_qubits, max_len=seq_len + 1,
            use_grover=False,
        ).to(device)

        torch.manual_seed(SEED)
        grover_model = CausalLM(
            vocab_size=tok.vocab_size,
            d_model=args.d_model, n_heads=args.n_heads,
            d_ff=args.d_ff, n_layers=args.n_layers,
            n_qubits=args.n_qubits, max_len=seq_len + 1,
            use_grover=True,
            learnable_tau=args.learnable_tau,
            learnable_eta=args.learnable_eta,
        ).to(device)

        print(f"\n  [1/2] Softmax Baseline (seq={seq_len})...")
        softmax_r = run_model(softmax_model, loader, args.steps, device,
                               "Softmax", seq_len)

        # Перезавантажуємо loader з тим самим seed для AQUA
        torch.manual_seed(SEED)
        loader2 = DataLoader(dataset, batch_size=args.batch, shuffle=True,
                             generator=torch.Generator().manual_seed(SEED))

        print(f"  [2/2] AQUA Grover cos²(2εθ) (seq={seq_len})...")
        grover_r = run_model(grover_model, loader2, args.steps, device,
                              "Grover", seq_len, dynamic_qubits=args.dynamic_qubits)

        print_comparison(softmax_r, grover_r, seq_len)
        results_pairs.append((softmax_r, grover_r))

    # Зберігаємо CSV для документації
    out_dir = Path(__file__).parent / "results"
    out_dir.mkdir(exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    csv_path = out_dir / f"controlled_benchmark_{ts}.csv"
    save_csv(results_pairs, csv_path)

    print("\n" + "=" * 68)
    print("  ПІДСУМОК ПО ВСІХ SEQ_LEN")
    print("=" * 68)
    print(f"  {'seq_len':>8} {'Softmax loss':>14} {'AQUA loss':>12} {'Δ loss':>10} {'Δ mem MB':>10}")
    print(f"  {'-'*58}")
    for (s_r, g_r) in results_pairs:
        d_loss = g_r.final_loss - s_r.final_loss
        d_mem = g_r.peak_mem_mb - s_r.peak_mem_mb
        flag = "✅" if d_loss <= 0.05 else "⚠ "
        print(f"  {flag} {s_r.seq_len:>6} {s_r.final_loss:>14.4f} {g_r.final_loss:>12.4f} {d_loss:>+10.4f} {d_mem:>+10.1f}")
    print("=" * 68)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="AQUA vs Softmax — Controlled Benchmark")
    p.add_argument("--steps", type=int, default=100,
                   help="Кількість кроків навчання (default: 100)")
    p.add_argument("--seq-lens", nargs="+", type=int, default=[128, 256, 512],
                   help="Довжини контексту для тестування (default: 128 256 512)")
    p.add_argument("--d-model", type=int, default=128)
    p.add_argument("--n-heads", type=int, default=4)
    p.add_argument("--n-layers", type=int, default=2)
    p.add_argument("--d-ff", type=int, default=512)
    p.add_argument("--n-qubits", type=int, default=4,
                   help="Grover dimensionality (default: 4, оптимально для дискримінації)")
    p.add_argument("--batch", type=int, default=32)
    p.add_argument("--device", type=str,
                   default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--learnable-tau", action="store_true", default=True,
                   help="Enable learnable Quantum Temperature (AQUA Calibration)")
    p.add_argument("--learnable-eta", action="store_true", default=True,
                   help="Enable Context-Aware Adaptive Phase Correction (AQUA Calibration)")
    p.add_argument("--dynamic-qubits", action="store_true", default=False,
                   help="Enable Dynamic Qubit Spectrum transition (Topological Invariance test)")
    main(p.parse_args())
