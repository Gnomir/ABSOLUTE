"""Part 29 (24.09.2026): does a genuinely larger, different real chemical-
descriptor catalogue (Mordred, CPU-only, free, strict superset of RDKit --
see prepare_b3db_mordred.py for full rationale) move the holdout-AUC
ceiling Part 22 hit (0.9270 @ seq_len=3, 189 RDKit descriptors, vs sklearn
RandomForest's 0.9593)? Regularization (K-387) and ensembling (K-391) are
exhausted; Morgan/ECFP fingerprint tokens made things WORSE (Part 28,
0.887). This is the one architectural lever not yet tried.

Live scan (24.09.2026, this venv): 729 of Mordred's 1613 2D descriptors are
finite for every one of the 7805 RDKit-parseable, labeled B3DB molecules
-- enough for seq_len=11 (693 real, distinct descriptors, vs 189 for
RDKit's seq_len=3). Same architecture, same split, same hyperparameters as
Part 22; only the feature source and seq_len change.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colab"))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention, train, evaluate, resolve_device
from prepare_b3db_mordred_pytorch import prepare_batch_tensors


def main():
    device = resolve_device()
    print(f"[INFO] device={device} (torch {torch.__version__}, "
          f"cuda_available={torch.cuda.is_available()})", flush=True)

    torch.manual_seed(1337)
    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 11, 42
    epochs, lr, l2_lambda = 5000, 1e-3, 0.05

    t0 = time.time()
    train_x, train_y, hold_x, hold_y, names = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed, nproc=None)
    prep_time = time.time() - t0
    print(f"[INFO] Data ready in {prep_time:.1f}s "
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
    print(f"[REFERENCE] Part 22 RDKit descriptors @ seq_len=3 (189 real desc): holdout auc=0.9270 @ epoch 4063", flush=True)
    print(f"[REFERENCE] Part 28 Morgan fingerprint tokens @ seq_len=3: holdout auc=0.8868 (WORSE than RDKit)", flush=True)
    print(f"[REFERENCE] sklearn RandomForest (N=7803): holdout auc=0.9593 acc=0.8917", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "lr": lr,
                    "l2_lambda": l2_lambda, "device": str(device),
                    "optimizer": "Adam (full-batch, PyTorch autograd)",
                    "feature_source": "mordred_729_stable_2d_descriptors_first_693_of_11x63",
                    "n_real_descriptors": seq_len * 63,
                    "data_prep_seconds": prep_time,
                    "note": "Part 29: Mordred (CPU-only, free, strict RDKit superset, "
                            "729/1613 2D descriptors finite across all 7805 B3DB molecules) "
                            "replaces RDKit as the feature source -- seq_len grows 3->11 "
                            "(189->693 real descriptors), same architecture/hparams as Part 22"},
        "holdout_baseline": {"majority_class_accuracy": base_acc},
        "part22_rdkit_descriptor_reference": {"holdout_roc_auc": 0.9270, "best_epoch": 4063},
        "part28_morgan_fingerprint_reference": {"holdout_roc_auc": 0.8868},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "mordred_descriptor_names_used": names,
        "result": {
            "elapsed_seconds": result.elapsed_seconds,
            "best_epoch": result.best_epoch,
            "best_epoch_train": best_train, "best_epoch_holdout": best_hold,
            "final_epoch_holdout": final_hold,
            "history": [{"epoch": e, "train_bce": tb, "holdout_bce": hb, "holdout_auc": ha}
                        for (e, tb, hb, ha) in result.history],
        },
    }
    out_path = Path(__file__).parent / "part29_pytorch_mordred_descriptors_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
