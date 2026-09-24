"""Part 35 (24.09.2026): multi-seed check, direct follow-up to Part 34's
flagged concern. Part 32's Mordred-vs-RDKit gap (0.9248 vs 0.9270, seq_len=3
both) is only 0.22pp -- small enough that it might be fully explained by
weight-init seed noise (Part 12, this same series, found holdout results
swinging by several points depending ONLY on seed, same dataset/
architecture). Before spending more effort on architectural fixes for a
possibly-illusory gap, this reruns BOTH configs (RDKit's Part 22 pipeline,
Mordred's Part 32 correlation-selected pipeline) at two more seeds (42, 7 --
same seeds Part 12 used) so seed=1337's already-known single points
(RDKit=0.9270, Mordred=0.9248) get real distributions to compare, not
single-point comparisons.

Usage: python run_part35_multiseed_rdkit_vs_mordred.py <source> <seed>
  source: "rdkit" or "mordred"
  seed: integer torch.manual_seed value
Appends its result to part35_multiseed_result.json (creates it if absent).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colab"))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention, train, evaluate, resolve_device

OUT_PATH = Path(__file__).parent / "part35_multiseed_result.json"


def main():
    source = sys.argv[1]
    seed = int(sys.argv[2])
    if source not in ("rdkit", "mordred"):
        raise ValueError("source must be 'rdkit' or 'mordred'")

    device = resolve_device()
    print(f"[INFO] source={source} seed={seed} device={device}", flush=True)

    torch.manual_seed(seed)
    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 3, 42
    epochs, lr, l2_lambda = 5000, 1e-3, 0.05

    t0 = time.time()
    if source == "rdkit":
        from prepare_b3db_pytorch import prepare_batch_tensors
        train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
            n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
            seq_len=seq_len, split_seed=split_seed)
    else:
        from prepare_b3db_mordred_pytorch import prepare_batch_tensors
        train_x, train_y, hold_x, hold_y, _names = prepare_batch_tensors(
            n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
            seq_len=seq_len, split_seed=split_seed, nproc=None,
            feature_selection="correlation")
    prep_time = time.time() - t0
    print(f"[INFO] Data ready in {prep_time:.1f}s", flush=True)

    model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
    result = train(model, train_x, train_y, hold_x, hold_y,
                    epochs=epochs, lr=lr, l2_lambda=l2_lambda, device=device, log_every=1000)

    model.load_state_dict(result.best_state_dict)
    model = model.to(device)
    best_hold = evaluate(model, hold_x.to(device), hold_y.to(device))

    print(f"[RESULT] source={source} seed={seed} elapsed={result.elapsed_seconds:.1f}s "
          f"best_epoch={result.best_epoch} holdout_auc={best_hold['roc_auc']:.4f}", flush=True)

    entry = {
        "source": source, "seed": seed,
        "holdout_roc_auc": best_hold["roc_auc"],
        "holdout_accuracy": best_hold["accuracy"],
        "best_epoch": result.best_epoch,
        "elapsed_seconds": result.elapsed_seconds,
    }
    existing = json.loads(OUT_PATH.read_text(encoding="utf-8")) if OUT_PATH.exists() else []
    existing.append(entry)
    OUT_PATH.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    print(f"[INFO] appended to {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
