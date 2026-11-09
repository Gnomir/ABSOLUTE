# -*- coding: utf-8 -*-
"""
GPU/Colab-ready version of train_holographic_lm.py -- baseline AQUAHologram
vs HyperbolicDecayHologram, real training comparison on Tiny Shakespeare.

Adds: device auto-detect (cuda/cpu), per-epoch checkpointing + --resume,
--ckpt-dir/--results-dir for Google Drive (same rationale as
aqua_plateau_curriculum_gpu.py -- a Colab session can be cut mid-run when
the GPU quota is exhausted; checkpointing every epoch to a mounted Drive is
the only real defense, documented in COLAB_INSTRUCTIONS.md).

rms_normalize=True is hardcoded on -- see README.md "RMS-нормалізація"
section: without it, AQUAHologram's raw output is unnormalized at init
(loss ~150 instead of ln(vocab_size)~4.2), a real, pre-existing instability
found live this session, not specific to CPU vs GPU.

Usage (Colab, after !unzip + Step 0/0b in COLAB_INSTRUCTIONS.md):
    !python aqua_hologram_v2/train_holographic_lm_gpu.py \\
        --epochs 15 --resume \\
        --ckpt-dir /content/drive/MyDrive/aqua_hologram_checkpoints \\
        --results-dir /content/drive/MyDrive/aqua_hologram_results

Local smoke test (CPU, tiny config):
    python train_holographic_lm_gpu.py --quick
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

DATA_PATH = ROOT.parent / "data" / "tinyshakespeare.txt"
if not DATA_PATH.exists():
    DATA_PATH = ROOT.parent / "ABSOLUTE_COLAB" / "data" / "tinyshakespeare.txt"
_CKPT_DIR = ROOT / "aqua_hologram_checkpoints"
_RESULTS_DIR = ROOT / "aqua_hologram_results"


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


def _ckpt_path(name: str, ckpt_dir: Path) -> Path:
    return ckpt_dir / f"aqua_hologram_{name}_checkpoint.pt"


def _history_path(name: str, results_dir: Path) -> Path:
    return results_dir / f"aqua_hologram_{name}_history.json"


def save_checkpoint(name, ckpt_dir, epoch, model, optimizer):
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    torch.save({
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
    }, _ckpt_path(name, ckpt_dir))


def load_checkpoint(name, ckpt_dir, model, optimizer, device):
    path = _ckpt_path(name, ckpt_dir)
    if not path.exists():
        return None
    ckpt = torch.load(path, map_location=device)
    model.load_state_dict(ckpt["model_state_dict"])
    optimizer.load_state_dict(ckpt["optimizer_state_dict"])
    return ckpt["epoch"]


@torch.no_grad()
def estimate_val_loss(model, loader, max_batches, device):
    model.eval()
    losses = []
    for i, (xb, yb) in enumerate(loader):
        if i >= max_batches:
            break
        xb, yb = xb.to(device), yb.to(device)
        _, loss = model(xb, yb)
        losses.append(loss.item())
    model.train()
    return sum(losses) / len(losses) if losses else float("nan")


def run_variant(name, variant, seed, epochs, vocab_size, train_loader, val_loader,
                steps_per_epoch, val_batches, lr, device, ckpt_dir, results_dir, resume,
                d_model=128, num_layers=3, n_qubits=52, gamma=0.99):
    torch.manual_seed(seed)
    model = HolographicLM(vocab_size=vocab_size, d_model=d_model, num_layers=num_layers,
                          n_qubits=n_qubits, gamma=gamma, variant=variant,
                          rms_normalize=True).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    start_epoch = 1
    history = []

    if resume:
        loaded_epoch = load_checkpoint(name, ckpt_dir, model, optimizer, device)
        if loaded_epoch is not None:
            start_epoch = loaded_epoch + 1
            hist_path = _history_path(name, results_dir)
            if hist_path.exists():
                history = json.loads(hist_path.read_text(encoding="utf-8"))
            print(f"[{name}] resumed from epoch {loaded_epoch}, continuing at {start_epoch}")

    train_iter = iter(train_loader)
    t0 = time.perf_counter()

    for epoch in range(start_epoch, epochs + 1):
        model.train()
        epoch_losses = []
        for _ in range(steps_per_epoch):
            try:
                xb, yb = next(train_iter)
            except StopIteration:
                train_iter = iter(train_loader)
                xb, yb = next(train_iter)
            xb, yb = xb.to(device), yb.to(device)
            logits, loss = model(xb, yb)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        val_loss = estimate_val_loss(model, val_loader, val_batches, device)
        record = {
            "epoch": epoch,
            "train_loss": sum(epoch_losses) / len(epoch_losses),
            "val_loss": val_loss,
            "elapsed_s": round(time.perf_counter() - t0, 2),
        }
        history.append(record)
        print(f"[{name}] epoch={epoch:2d}/{epochs} device={device} "
              f"train_loss={record['train_loss']:.4f} val_loss={val_loss:.4f}")

        save_checkpoint(name, ckpt_dir, epoch, model, optimizer)
        results_dir.mkdir(parents=True, exist_ok=True)
        _history_path(name, results_dir).write_text(json.dumps(history, indent=2), encoding="utf-8")

    return {
        "name": name, "variant": variant, "seed": seed, "epochs": epochs,
        "history": history, "final_val_loss": history[-1]["val_loss"],
        "total_time_s": history[-1]["elapsed_s"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--seq-len", type=int, default=64)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--steps-per-epoch", type=int, default=100)
    parser.add_argument("--val-batches", type=int, default=10)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--resume", action="store_true", default=False)
    parser.add_argument("--ckpt-dir", type=str, default="")
    parser.add_argument("--results-dir", type=str, default="")
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Device: {device}" + (f" ({torch.cuda.get_device_name(0)})" if device == "cuda" else ""))

    ckpt_dir = Path(args.ckpt_dir) if args.ckpt_dir else _CKPT_DIR
    results_dir = Path(args.results_dir) if args.results_dir else _RESULTS_DIR

    if args.quick:
        seq_len, batch_size, epochs, steps_per_epoch, val_batches = 32, 16, 2, 10, 3
    else:
        seq_len, batch_size, epochs = args.seq_len, args.batch_size, args.epochs
        steps_per_epoch, val_batches = args.steps_per_epoch, args.val_batches

    tok, train_ds, val_ds = load_data(seq_len)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=True)
    print(f"Data: vocab_size={tok.vocab_size}, train={len(train_ds)} windows, "
          f"val={len(val_ds)} windows, seq_len={seq_len}, batch_size={batch_size}, "
          f"steps_per_epoch={steps_per_epoch}")

    common = dict(
        vocab_size=tok.vocab_size, train_loader=train_loader, val_loader=val_loader,
        steps_per_epoch=steps_per_epoch, val_batches=val_batches, lr=args.lr,
        epochs=epochs, seed=42, device=device, ckpt_dir=ckpt_dir,
        results_dir=results_dir, resume=args.resume,
    )

    print("\n=== Session 1/2: baseline (AQUAHologram, gamma=0.99) ===")
    baseline_result = run_variant("baseline", "baseline", **common)

    print("\n=== Session 2/2: hyperbolic_decay (HyperbolicDecayHologram) ===")
    hyper_result = run_variant("hyperbolic_decay", "hyperbolic_decay", **common)

    comparison = {
        "device": device,
        "baseline": baseline_result,
        "hyperbolic_decay": hyper_result,
        "final_val_loss_ratio_baseline_over_hyperbolic": (
            baseline_result["final_val_loss"] / hyper_result["final_val_loss"]
            if hyper_result["final_val_loss"] else None
        ),
    }
    out_path = results_dir / ("quick_comparison.json" if args.quick else "comparison.json")
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    print("\n=== RESULT (real, measured -- not assumed) ===")
    print(f"baseline          final val_loss: {baseline_result['final_val_loss']:.4f}")
    print(f"hyperbolic_decay  final val_loss: {hyper_result['final_val_loss']:.4f}")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
