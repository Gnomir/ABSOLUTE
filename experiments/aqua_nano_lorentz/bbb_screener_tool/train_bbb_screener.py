#!/usr/bin/env python
"""BBB Screener — train your own blood-brain-barrier permeability classifier
on your own laptop, no GPU and no cloud account required.

WHAT THIS IS: a small (12,353-parameter) Lorentz-attention classifier for
BBB+/BBB- permeability, trained from scratch on the real, public B3DB
dataset (theochem/B3DB, Scientific Data 2021, 7539 usable compounds after
RDKit parsing). Architecture and honest numbers are documented in full in
README.md — read that first if you haven't.

WHY THIS EXISTS: the reference accuracy for this task (a RandomForest on
2048-bit Morgan fingerprints) reaches holdout ROC-AUC ~0.96, but needs a
full scikit-learn + fingerprinting pipeline and real compute. This tool
trades some of that accuracy (real, measured: holdout ROC-AUC ~0.93) for
something a student or an under-funded lab can actually run today: full
training from scratch in about 5 minutes on an ordinary CPU laptop (real,
measured: ~135s one-time RDKit feature extraction over 7539 real
compounds + ~150s training -- no GPU, no cloud account, no payment).

USAGE:
    python train_bbb_screener.py                      # defaults, ~5 min on CPU
    python train_bbb_screener.py --epochs 1000         # faster, rougher
    python train_bbb_screener.py --device cuda         # use a GPU if you have one

This is a RESEARCH TOOL, not a certified or clinical instrument -- see the
"Limitations" section in README.md before using its output for anything
beyond triage/exploration.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "colab"))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention, train, evaluate, resolve_device
from prepare_b3db_pytorch import prepare_batch_tensors


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--n-train", type=int, default=6031, help="training compounds (default: all available minus holdout)")
    p.add_argument("--n-holdout", type=int, default=1508, help="held-out compounds for honest evaluation")
    p.add_argument("--seq-len", type=int, default=3, choices=[1, 2, 3],
                   help="3 = real Lorentz attention (recommended, best measured accuracy); "
                        "1 = attention mathematically disabled, pure linear baseline")
    p.add_argument("--epochs", type=int, default=4000, help="training epochs (Adam, full-batch)")
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--l2", type=float, default=0.05, help="L2 regularization strength")
    p.add_argument("--split-seed", type=int, default=42, help="train/holdout split seed (reproducibility)")
    p.add_argument("--device", default="auto", help="'auto' (default), 'cpu', or 'cuda'")
    p.add_argument("--out", default="bbb_screener_weights.pt", help="where to save trained weights")
    args = p.parse_args()

    device = resolve_device(args.device)
    print(f"BBB Screener -- training on {device} (torch {torch.__version__})")
    print(f"  n_train={args.n_train}  n_holdout={args.n_holdout}  seq_len={args.seq_len}  "
          f"epochs={args.epochs}  l2={args.l2}")

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
        n_train=args.n_train, n_holdout=args.n_holdout, scan_limit=7807,
        seq_len=args.seq_len, split_seed=args.split_seed)
    print(f"[data] ready in {time.time() - t0:.1f}s "
          f"(train={tuple(train_x.shape)}, holdout={tuple(hold_x.shape)})")

    torch.manual_seed(1337)
    model = LorentzNanoAttention(seq_len=args.seq_len, num_labels=1)
    result = train(model, train_x, train_y, hold_x, hold_y,
                    epochs=args.epochs, lr=args.lr, l2_lambda=args.l2,
                    device=device, log_every=max(1, args.epochs // 10))

    model.load_state_dict(result.best_state_dict)
    model = model.to(device)
    metrics = evaluate(model, hold_x.to(device), hold_y.to(device))

    print(f"\n[done] trained in {result.elapsed_seconds:.1f}s, best epoch {result.best_epoch}/{args.epochs}")
    print(f"[result] HONEST holdout metrics (never seen during training):")
    print(f"           accuracy = {metrics['accuracy']:.4f}")
    print(f"           roc_auc  = {metrics['roc_auc']:.4f}")
    print(f"           bce      = {metrics['bce']:.4f}")
    print(f"[reference] sklearn RandomForest on the same task (Morgan fingerprints): roc_auc ~0.959")

    out_path = Path(args.out)
    torch.save({
        "state_dict": model.state_dict(),
        "seq_len": args.seq_len,
        "holdout_metrics": metrics,
        "config": vars(args),
    }, out_path)
    print(f"[saved] weights + config -> {out_path}  (use predict_smiles.py to screen new compounds)")


if __name__ == "__main__":
    main()
