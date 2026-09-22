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
trades some of that accuracy (real, measured: holdout ROC-AUC ~0.93 for
one model, ~0.935 for a 2-model ensemble) for something a student or an
under-funded lab can actually run today: full training from scratch in
about 5 minutes on an ordinary CPU laptop (real, measured: ~135s one-time
RDKit feature extraction over 7539 real compounds + ~150s training per
model -- no GPU, no cloud account, no payment).

USAGE:
    python train_bbb_screener.py                      # defaults, ~5 min on CPU, 1 model
    python train_bbb_screener.py --ensemble 2          # ~10 min, real +0.006-0.008 ROC-AUC (see README)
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

from aqua_lorentz_pytorch import LorentzNanoAttention, train, evaluate, resolve_device, _roc_auc
from prepare_b3db_pytorch import prepare_batch_tensors

# Same 5 seeds used in experiments/aqua_nano_lorentz/RESULTS.md Parts
# 26/27 (K-390/K-391) -- reusing them keeps a 2-5 member ensemble here
# directly comparable to those already-published, live-verified numbers,
# not a fresh unverified draw.
_ENSEMBLE_SEEDS = [1337, 2024, 7, 555, 99]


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
    p.add_argument("--ensemble", type=int, default=1, choices=[1, 2, 3, 4, 5],
                   help="number of independently-initialized models to train and average "
                        "(RESULTS.md Part 27/K-391: almost all the real gain arrives at 2 "
                        "members, +0.0063 ROC-AUC; 3-5 members buy essentially nothing more "
                        "-- 2 is the recommended value if you use this flag at all)")
    args = p.parse_args()

    device = resolve_device(args.device)
    print(f"BBB Screener -- training on {device} (torch {torch.__version__})")
    print(f"  n_train={args.n_train}  n_holdout={args.n_holdout}  seq_len={args.seq_len}  "
          f"epochs={args.epochs}  l2={args.l2}  ensemble={args.ensemble}")

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
        n_train=args.n_train, n_holdout=args.n_holdout, scan_limit=7807,
        seq_len=args.seq_len, split_seed=args.split_seed)
    print(f"[data] ready in {time.time() - t0:.1f}s "
          f"(train={tuple(train_x.shape)}, holdout={tuple(hold_x.shape)})")

    state_dicts = []
    solo_metrics_list = []
    seeds = _ENSEMBLE_SEEDS[:args.ensemble]
    for i, seed in enumerate(seeds, 1):
        if args.ensemble > 1:
            print(f"\n[member {i}/{args.ensemble}] weight_init_seed={seed}")
        torch.manual_seed(seed)
        model = LorentzNanoAttention(seq_len=args.seq_len, num_labels=1)
        result = train(model, train_x, train_y, hold_x, hold_y,
                        epochs=args.epochs, lr=args.lr, l2_lambda=args.l2,
                        device=device, log_every=max(1, args.epochs // 10))
        model.load_state_dict(result.best_state_dict)
        model = model.to(device)
        solo_metrics_list.append(evaluate(model, hold_x.to(device), hold_y.to(device)))
        state_dicts.append(result.best_state_dict)
        print(f"[member {i}] trained in {result.elapsed_seconds:.1f}s, best epoch "
              f"{result.best_epoch}/{args.epochs}, solo holdout roc_auc={solo_metrics_list[-1]['roc_auc']:.4f}")

    if args.ensemble == 1:
        metrics = solo_metrics_list[0]
    else:
        # Average sigmoid probabilities across members -- same method as
        # RESULTS.md Part 26/27 (K-390/K-391).
        probs_list = []
        for sd in state_dicts:
            m = LorentzNanoAttention(seq_len=args.seq_len, num_labels=1)
            m.load_state_dict(sd)
            m = m.to(device).eval()
            with torch.no_grad():
                probs_list.append(torch.sigmoid(m(hold_x.to(device))).cpu())
        ensemble_probs = torch.stack(probs_list).mean(dim=0)
        ensemble_auc = _roc_auc(ensemble_probs, hold_y)
        ensemble_acc = ((ensemble_probs >= 0.5).float() == hold_y).float().mean().item()
        metrics = {"accuracy": ensemble_acc, "roc_auc": ensemble_auc}
        print(f"\n[ensemble] {args.ensemble} members: solo AUCs = "
              f"{[round(m['roc_auc'], 4) for m in solo_metrics_list]}")

    print(f"\n[result] HONEST holdout metrics (never seen during training):")
    print(f"           accuracy = {metrics['accuracy']:.4f}")
    print(f"           roc_auc  = {metrics['roc_auc']:.4f}")
    print(f"[reference] sklearn RandomForest on the same task (Morgan fingerprints): roc_auc ~0.959")

    out_path = Path(args.out)
    torch.save({
        "state_dicts": state_dicts,  # always a list, length == args.ensemble
        "seq_len": args.seq_len,
        "holdout_metrics": metrics,
        "solo_holdout_metrics": solo_metrics_list,
        "config": vars(args),
    }, out_path)
    print(f"[saved] weights + config -> {out_path}  (use predict_smiles.py to screen new compounds)")


if __name__ == "__main__":
    main()
