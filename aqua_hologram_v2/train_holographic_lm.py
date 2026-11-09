# -*- coding: utf-8 -*-
"""
Real training comparison: baseline AQUAHologram (constant gamma decay) vs
HyperbolicDecayHologram (position-aware decay), on Tiny Shakespeare.

2026-08-05: first real training-loop test of the HyperbolicDecayHologram
synthesized this session (see README.md "Синтез" section) -- the earlier
recall benchmark showed a real, mixed result (wins at N<=100, loses to
plain gamma decay at N=200 due to log-scale vs exponential decay shape).
This script checks whether that mixed picture holds for actual language
modeling loss, not just synthetic KV recall -- a different, more realistic
signal.

Usage:
    python train_holographic_lm.py [--quick]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent))

from holographic_lm import HolographicLM  # noqa: E402

DATA_PATH = ROOT.parent / "ABSOLUTE_COLAB" / "data" / "tinyshakespeare.txt"
RESULTS_DIR = ROOT / "results"


class CharTokenizer:
    def __init__(self):
        self.char2idx = {}
        self.vocab_size = 0

    def build_vocab(self, text: str) -> None:
        chars = sorted(set(text))
        self.char2idx = {ch: i for i, ch in enumerate(chars)}
        self.vocab_size = len(chars)

    def encode(self, text: str) -> list:
        return [self.char2idx[c] for c in text if c in self.char2idx]


class TextChunkDataset(Dataset):
    def __init__(self, data: torch.Tensor, seq_len: int):
        self.data = data
        self.seq_len = seq_len

    def __len__(self):
        return max(0, len(self.data) - self.seq_len)

    def __getitem__(self, idx):
        return self.data[idx: idx + self.seq_len], self.data[idx + 1: idx + self.seq_len + 1]


def load_data(seq_len: int, val_fraction: float = 0.1):
    text = DATA_PATH.read_text(encoding="utf-8")
    tok = CharTokenizer()
    tok.build_vocab(text)
    ids = torch.tensor(tok.encode(text), dtype=torch.long)
    split = int(len(ids) * (1.0 - val_fraction))
    return tok, TextChunkDataset(ids[:split], seq_len), TextChunkDataset(ids[split:], seq_len)


@torch.no_grad()
def estimate_val_loss(model, loader, max_batches):
    model.eval()
    losses = []
    for i, (xb, yb) in enumerate(loader):
        if i >= max_batches:
            break
        _, loss = model(xb, yb)
        losses.append(loss.item())
    model.train()
    return sum(losses) / len(losses) if losses else float("nan")


def run_variant(name, variant, seed, epochs, vocab_size, train_loader, val_loader,
                steps_per_epoch, val_batches, lr, d_model=128, num_layers=3,
                n_qubits=52, gamma=0.99):
    torch.manual_seed(seed)
    # rms_normalize=True: without it, initial loss is ~150 instead of the
    # theoretical ln(vocab_size)~4.17 -- see README.md "RMS-нормалізація"
    # section, a real pre-existing instability found live this session.
    model = HolographicLM(vocab_size=vocab_size, d_model=d_model, num_layers=num_layers,
                          n_qubits=n_qubits, gamma=gamma, variant=variant, rms_normalize=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    train_iter = iter(train_loader)
    history = []
    t0 = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        epoch_losses = []
        for _ in range(steps_per_epoch):
            try:
                xb, yb = next(train_iter)
            except StopIteration:
                train_iter = iter(train_loader)
                xb, yb = next(train_iter)
            logits, loss = model(xb, yb)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        val_loss = estimate_val_loss(model, val_loader, val_batches)
        record = {
            "epoch": epoch,
            "train_loss": sum(epoch_losses) / len(epoch_losses),
            "val_loss": val_loss,
            "elapsed_s": round(time.perf_counter() - t0, 2),
        }
        history.append(record)
        print(f"[{name}] epoch={epoch:2d}/{epochs} "
              f"train_loss={record['train_loss']:.4f} val_loss={val_loss:.4f}")

    return {
        "name": name, "variant": variant, "seed": seed, "epochs": epochs,
        "history": history, "final_val_loss": history[-1]["val_loss"],
        "total_time_s": history[-1]["elapsed_s"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--epochs", type=int, default=15)
    args = parser.parse_args()

    RESULTS_DIR.mkdir(exist_ok=True)

    if args.quick:
        seq_len, batch_size, epochs, steps_per_epoch, val_batches = 32, 16, 2, 10, 3
    else:
        seq_len, batch_size, epochs, steps_per_epoch, val_batches = 64, 32, args.epochs, 100, 10

    tok, train_ds, val_ds = load_data(seq_len)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=True)
    print(f"Data: vocab_size={tok.vocab_size}, train={len(train_ds)} windows, "
          f"val={len(val_ds)} windows, seq_len={seq_len}")

    common = dict(
        vocab_size=tok.vocab_size, train_loader=train_loader, val_loader=val_loader,
        steps_per_epoch=steps_per_epoch, val_batches=val_batches, lr=3e-4,
        epochs=epochs, seed=42,
    )

    print("\n=== baseline (AQUAHologram, constant gamma=0.99) ===")
    baseline_result = run_variant("baseline", "baseline", **common)

    print("\n=== hyperbolic_decay (HyperbolicDecayHologram) ===")
    hyper_result = run_variant("hyperbolic_decay", "hyperbolic_decay", **common)

    comparison = {
        "baseline": baseline_result,
        "hyperbolic_decay": hyper_result,
        "final_val_loss_ratio_baseline_over_hyperbolic": (
            baseline_result["final_val_loss"] / hyper_result["final_val_loss"]
            if hyper_result["final_val_loss"] else None
        ),
    }
    out_path = RESULTS_DIR / ("quick_comparison.json" if args.quick else "comparison.json")
    out_path.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    print("\n=== RESULT (real, measured -- not assumed) ===")
    print(f"baseline          final val_loss: {baseline_result['final_val_loss']:.4f}")
    print(f"hyperbolic_decay  final val_loss: {hyper_result['final_val_loss']:.4f}")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
