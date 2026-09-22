"""Part 22 (22.09.2026): full-scale B3DB test via the PyTorch/Adam port
(colab/aqua_lorentz_pytorch.py) -- direct follow-up to Part 21's flagged
next step. Rust Gauss-Seidel's Part 15 scaled N=2000->6240 and got a
REGRESSION (holdout AUC 0.8857 -> 0.8364), the opposite of the Tox21
series' pattern -- hypothesized (Part 16) but never confirmed to be a
Gauss-Seidel-specific dynamics issue, not a data/architecture ceiling.
Adam's ~190x wall-clock speedup (Part 21) makes re-running this scale test
in seconds/minutes instead of 98 minutes -- so it gets run for real instead
of staying a hypothesis. Same architecture, same real B3DB descriptors,
same split_seed; only n_train/n_holdout change (using ALL 7539 real,
RDKit-clean B3DB rows this environment yields, 80/20 split -- the closest
this dataset can get to Part 15's N=6240/1560 sklearn-equivalent scale).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colab"))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention, train, evaluate, resolve_device
from prepare_b3db_pytorch import prepare_batch_tensors


def main():
    device = resolve_device()
    print(f"[INFO] device={device} (torch {torch.__version__}, "
          f"cuda_available={torch.cuda.is_available()})", flush=True)

    torch.manual_seed(1337)
    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 3, 42
    epochs, lr, l2_lambda = 5000, 1e-3, 0.05

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s "
          f"(train_x={tuple(train_x.shape)}, hold_x={tuple(hold_x.shape)})", flush=True)

    p_hold = hold_y.mean().item()
    base_acc = max(p_hold, 1 - p_hold)

    model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
    result = train(model, train_x, train_y, hold_x, hold_y,
                    epochs=epochs, lr=lr, l2_lambda=l2_lambda, device=device, log_every=250)

    model.load_state_dict(result.best_state_dict)
    model = model.to(device)
    best_train = evaluate(model, train_x.to(device), train_y.to(device))
    best_hold = evaluate(model, hold_x.to(device), hold_y.to(device))

    model.load_state_dict(result.final_state_dict)
    model = model.to(device)
    final_hold = evaluate(model, hold_x.to(device), hold_y.to(device))

    print(f"[RESULT] elapsed={result.elapsed_seconds:.1f}s | best_epoch={result.best_epoch}/{epochs}", flush=True)
    print(f"[RESULT] BEST-EPOCH  train acc={best_train['accuracy']:.4f} auc={best_train['roc_auc']:.4f} | "
          f"holdout acc={best_hold['accuracy']:.4f} auc={best_hold['roc_auc']:.4f}", flush=True)
    print(f"[RESULT] FINAL-EPOCH holdout acc={final_hold['accuracy']:.4f} auc={final_hold['roc_auc']:.4f}", flush=True)
    print(f"[REFERENCE] Part 21 PyTorch/Adam @ N=2000/500: holdout auc=0.9015 @ epoch 138", flush=True)
    print(f"[REFERENCE] Part 15 Rust Gauss-Seidel @ N=6240/1560: holdout auc=0.8364 (REGRESSION vs N=2000)", flush=True)
    print(f"[REFERENCE] Part 14 Rust Gauss-Seidel @ N=2000/500: holdout auc=0.8857", flush=True)
    print(f"[REFERENCE] sklearn RandomForest (N=7803): holdout auc=0.9593 acc=0.8917", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "lr": lr,
                    "l2_lambda": l2_lambda, "device": str(device),
                    "optimizer": "Adam (full-batch, PyTorch autograd)",
                    "note": "Part 22: direct follow-up to Part 21's flagged next step -- "
                            "re-testing the N=2000->6240 scale-up that regressed under "
                            "Rust Gauss-Seidel (Part 15), now with Adam"},
        "holdout_baseline": {"majority_class_accuracy": base_acc},
        "part21_n2000_reference": {"holdout_roc_auc": 0.9015, "best_epoch": 138},
        "part15_gauss_seidel_n6240_reference": {"holdout_roc_auc": 0.8364, "holdout_accuracy": 0.8071},
        "part14_gauss_seidel_n2000_reference": {"holdout_roc_auc": 0.8857, "holdout_accuracy": 0.8340},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "result": {
            "elapsed_seconds": result.elapsed_seconds,
            "best_epoch": result.best_epoch,
            "best_epoch_train": best_train, "best_epoch_holdout": best_hold,
            "final_epoch_holdout": final_hold,
            "history": [{"epoch": e, "train_bce": tb, "holdout_bce": hb, "holdout_auc": ha}
                        for (e, tb, hb, ha) in result.history],
        },
    }
    out_path = Path(__file__).parent / "part22_pytorch_full_scale_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
