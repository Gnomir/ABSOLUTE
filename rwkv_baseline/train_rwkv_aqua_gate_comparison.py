# -*- coding: utf-8 -*-
"""
Real comparison: plain RWKV (sigmoid receptance gate) vs AQUAGatedRWKV
(same architecture, receptance gate replaced with the exact, unmodified
core P=cos^2(2*eps*theta) formula -- see modeling_rwkv_aqua_gate.py's
module docstring for why this is allowed under the standing "never
approximate/replace the core formula" rule: the formula itself is never
touched, just reused as a building block in a new architecture).

Same corpus/tokenizer/scale as train_rwkv_baseline.py, for direct,
three-way comparability with the already-recorded results:
    AQUAHologram baseline (GPU): val_loss=2.2359
    HyperbolicDecayHologram (GPU): val_loss=2.2385
    Plain RWKV (CPU, this session): val_loss=1.6268

Usage:
    python train_rwkv_aqua_gate_comparison.py [--quick]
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

from modeling_rwkv import RWKV, RWKVConfig  # noqa: E402
from modeling_rwkv_aqua_gate import AQUAGatedRWKV  # noqa: E402
from modeling_rwkv_aqua_phasekey import AQUAPhaseKeyRWKV  # noqa: E402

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


def run(name, model_cls, seed, epochs, vocab_size, train_loader, val_loader, steps_per_epoch,
        val_batches, lr, seq_len, d_model=128, num_layers=4):
    torch.manual_seed(seed)
    config = RWKVConfig(
        block_size=seq_len, vocab_size=vocab_size, n_layer=num_layers, n_embd=d_model,
        bias=True, use_customized_cuda_kernel=False, dtype="float32",
    )
    model = model_cls(config)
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
        "name": name, "epochs": epochs, "history": history,
        "final_val_loss": history[-1]["val_loss"],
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
        epochs=epochs, seed=42, seq_len=seq_len,
    )

    print("\n=== plain RWKV (sigmoid gate) ===")
    plain_result = run("rwkv_plain", RWKV, **common)

    print("\n=== AQUAGatedRWKV (cos^2(2*eps*theta) gate) ===")
    aqua_gate_result = run("rwkv_aqua_gate", AQUAGatedRWKV, **common)

    print("\n=== AQUAPhaseKeyRWKV (AQUAHologram phase-map on key) ===")
    aqua_phasekey_result = run("rwkv_aqua_phasekey", AQUAPhaseKeyRWKV, **common)

    comparison = {
        "plain": plain_result,
        "aqua_gate": aqua_gate_result,
        "aqua_phasekey": aqua_phasekey_result,
    }
    out_path = RESULTS_DIR / ("quick_gate_comparison.json" if args.quick else "gate_comparison.json")
    out_path.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    print("\n=== RESULT (real, measured -- not assumed) ===")
    print(f"plain RWKV           final val_loss: {plain_result['final_val_loss']:.4f}")
    print(f"AQUAGatedRWKV        final val_loss: {aqua_gate_result['final_val_loss']:.4f}")
    print(f"AQUAPhaseKeyRWKV     final val_loss: {aqua_phasekey_result['final_val_loss']:.4f}")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
