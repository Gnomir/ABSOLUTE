# -*- coding: utf-8 -*-
"""
Real, short training comparison of 4 configs from
docs/reports/КРИТИКА/зміни.md (Математик + Architect critique), against the
unmodified NanoAQUAModel baseline, on Tiny Shakespeare. Uses
core/nano_aqua_model_critique_experiment.py (NanoAQUAModelExperimental) --
a COPY, core/nano_aqua_model.py itself is untouched.

Configs:
  baseline        -- output_norm=none,      attention_kernel=grover (== real NanoAQUAModel)
  rowsum          -- output_norm=rowsum,    attention_kernel=grover
  hypersphere     -- output_norm=hypersphere, attention_kernel=grover
  chord           -- output_norm=none,      attention_kernel=chord
  chord+rowsum    -- output_norm=rowsum,    attention_kernel=chord

Short budget (8 epochs, not 20) -- this is a screening pass to see which
configs are even worth a longer run, not a final verdict either way.
"""
import json
import sys
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.nano_aqua_model_critique_experiment import NanoAQUAModelExperimental  # noqa: E402

DATA_PATH = ROOT / "ABSOLUTE_COLAB" / "data" / "tinyshakespeare.txt"
RESULTS_DIR = ROOT / "aqua_critique_experiment_results"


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


def run_config(name, output_norm, attention_kernel, seed, epochs, vocab_size,
               train_loader, val_loader, steps_per_epoch, val_batches, lr,
               d_model=128, num_layers=4, num_heads=4, n_qubits=4):
    torch.manual_seed(seed)
    model = NanoAQUAModelExperimental(
        vocab_size=vocab_size, d_model=d_model, num_layers=num_layers,
        num_heads=num_heads, n_qubits=n_qubits,
        output_norm=output_norm, attention_kernel=attention_kernel,
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    train_iter = iter(train_loader)
    history = []
    t0 = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        epoch_losses = []
        nan_hit = False
        for _ in range(steps_per_epoch):
            try:
                xb, yb = next(train_iter)
            except StopIteration:
                train_iter = iter(train_loader)
                xb, yb = next(train_iter)
            logits, loss = model(xb, yb)
            if not torch.isfinite(loss):
                nan_hit = True
                break
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        if nan_hit:
            print(f"[{name}] epoch={epoch:2d}/{epochs} -- NON-FINITE LOSS, aborting config")
            history.append({"epoch": epoch, "train_loss": None, "val_loss": None, "diverged": True})
            break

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

    diverged = any(r.get("diverged") for r in history)
    final = next((r for r in reversed(history) if r.get("val_loss") is not None), None)
    return {
        "name": name, "output_norm": output_norm, "attention_kernel": attention_kernel,
        "seed": seed, "epochs": epochs, "history": history, "diverged": diverged,
        "final_val_loss": final["val_loss"] if final else None,
    }


def main():
    RESULTS_DIR.mkdir(exist_ok=True)
    seq_len, batch_size, epochs, steps_per_epoch, val_batches = 64, 32, 8, 100, 10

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

    configs = [
        ("baseline", "none", "grover"),
        ("rowsum", "rowsum", "grover"),
        ("hypersphere", "hypersphere", "grover"),
        ("chord", "none", "chord"),
        ("chord+rowsum", "rowsum", "chord"),
    ]

    results = {}
    for name, output_norm, attention_kernel in configs:
        print(f"\n=== {name} (output_norm={output_norm}, attention_kernel={attention_kernel}) ===")
        results[name] = run_config(name, output_norm, attention_kernel, **common)

    out_path = RESULTS_DIR / "comparison.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("\n=== RESULT (real, measured -- not assumed) ===")
    for name, res in results.items():
        status = "DIVERGED" if res["diverged"] else f"final_val_loss={res['final_val_loss']:.4f}"
        print(f"{name:16s}: {status}")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
