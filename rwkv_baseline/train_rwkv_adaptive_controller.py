# -*- coding: utf-8 -*-
"""
Real training run: BlendedAQUAPhaseKeyRWKV driven by AdaptiveTrainingController
(Phase 1, ADAPTIVE_TRAINING_CONTROLLER_TZ.md) -- multi-signal Health Score
(val_loss trend, overfitting gap, gradient instability, entropy anomaly)
instead of the single-signal v1 sentinel.

Same corpus/tokenizer/scale as every other rwkv_baseline comparison this
session, for direct comparability with the already-recorded results:
    plain RWKV:                          val_loss=1.6268
    AQUAGatedRWKV (fixed gate swap):      val_loss=1.6309
    AQUAPhaseKeyRWKV (fixed, alpha=1.0):  val_loss=1.6400

Usage:
    python train_rwkv_adaptive_controller.py [--quick]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from modeling_rwkv_aqua_sentinel import BlendedAQUAPhaseKeyRWKV  # noqa: E402
from modeling_rwkv import RWKVConfig  # noqa: E402
from adaptive_training_controller import AdaptiveTrainingController  # noqa: E402
from scientific_observer import ScientificObserver  # noqa: E402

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


@torch.no_grad()
def estimate_entropy(model, loader, max_batches):
    """Mean entropy of the predicted next-token distribution, over a few
    val batches -- the real signal AdaptiveTrainingController's entropy
    penalty consumes."""
    model.eval()
    entropies = []
    for i, (xb, yb) in enumerate(loader):
        if i >= max_batches:
            break
        logits, _ = model(xb, yb)
        probs = F.softmax(logits, dim=-1)
        ent = -(probs * torch.log(probs.clamp(min=1e-12))).sum(dim=-1).mean()
        entropies.append(ent.item())
    model.train()
    return sum(entropies) / len(entropies) if entropies else float("nan")


def run(name, seed, epochs, vocab_size, train_loader, val_loader, steps_per_epoch,
        val_batches, lr, seq_len, controller, d_model=128, num_layers=4, n_qubits=52):
    torch.manual_seed(seed)
    config = RWKVConfig(
        block_size=seq_len, vocab_size=vocab_size, n_layer=num_layers, n_embd=d_model,
        bias=True, use_customized_cuda_kernel=False, dtype="float32",
    )
    model = BlendedAQUAPhaseKeyRWKV(config, n_qubits=n_qubits,
                                    initial_blend_alpha=controller.alpha if controller else 1.0)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    train_iter = iter(train_loader)
    history = []
    t0 = time.perf_counter()

    for epoch in range(1, epochs + 1):
        model.train()
        epoch_losses = []
        epoch_grad_norms = []
        for _ in range(steps_per_epoch):
            try:
                xb, yb = next(train_iter)
            except StopIteration:
                train_iter = iter(train_loader)
                xb, yb = next(train_iter)
            logits, loss = model(xb, yb)
            optimizer.zero_grad()
            loss.backward()
            grad_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1e6)
            epoch_grad_norms.append(grad_norm.item())
            optimizer.step()
            epoch_losses.append(loss.item())

        train_loss = sum(epoch_losses) / len(epoch_losses)
        val_loss = estimate_val_loss(model, val_loader, val_batches)
        mean_grad_norm = sum(epoch_grad_norms) / len(epoch_grad_norms)
        entropy = estimate_entropy(model, val_loader, val_batches) if controller else None

        alpha_before = model.get_blend_alpha() if controller else None
        if controller is not None:
            new_alpha = controller.observe(val_loss=val_loss, train_loss=train_loss,
                                           grad_norm=mean_grad_norm, entropy=entropy)
            model.set_blend_alpha(new_alpha)

        record = {
            "epoch": epoch, "train_loss": train_loss, "val_loss": val_loss,
            "grad_norm": mean_grad_norm, "entropy": entropy,
            "alpha_before": alpha_before,
            "alpha_after": model.get_blend_alpha() if controller else None,
            "elapsed_s": round(time.perf_counter() - t0, 2),
        }
        history.append(record)
        alpha_note = f" alpha={record['alpha_after']:.3f}" if controller else ""
        print(f"[{name}] epoch={epoch:2d}/{epochs} "
              f"train_loss={train_loss:.4f} val_loss={val_loss:.4f} "
              f"grad_norm={mean_grad_norm:.3f}{alpha_note}")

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

    observer = ScientificObserver()
    controller = AdaptiveTrainingController(initial_alpha=1.0, observer=observer)

    print("\n=== AdaptiveTrainingController-driven BlendedAQUAPhaseKeyRWKV (Phase 1, multi-signal) ===")
    result = run("rwkv_adaptive", controller=controller, **common)

    out_path = RESULTS_DIR / ("quick_adaptive_result.json" if args.quick else "adaptive_result.json")
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    observer_path = RESULTS_DIR / ("quick_adaptive_observer.json" if args.quick else "adaptive_observer.json")
    observer.save(observer_path)

    print("\n=== RESULT (real, measured -- not assumed) ===")
    print(f"AdaptiveTrainingController  final val_loss: {result['final_val_loss']:.4f}")
    print("For comparison (same corpus/tokenizer/d_model=128/15 epochs, this session):")
    print("  plain RWKV:                         val_loss=1.6268")
    print("  AQUAGatedRWKV (fixed gate):          val_loss=1.6309")
    print("  AQUAPhaseKeyRWKV (fixed alpha=1.0):  val_loss=1.6400")
    print(f"Saved: {out_path}")
    print(f"Observer journal: {observer_path}")


if __name__ == "__main__":
    main()
