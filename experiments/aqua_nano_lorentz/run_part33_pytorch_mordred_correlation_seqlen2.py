"""Part 33 (24.09.2026): continues the seq_len sweep Part 32 started.
Part 32 showed seq_len=3 (189 Mordred descriptors, correlation-selected)
nearly closes the gap to RDKit's seq_len=3 reference, while seq_len=11
(693 descriptors) consistently underperforms -- pointing at seq_len>3
diluting signal in the fixed-D_HEAD=64, single-block Lorentz attention.
This checks the other side of seq_len=3: is 3 the actual sweet spot, or
does performance keep improving as seq_len shrinks further? seq_len=2 is
the smallest value where the attention block is "genuinely live" (Part 21
docstring: at seq_len=1 attention degenerates completely -- randomizing
w_q/w_k changes nothing; at seq_len=2 predictions move by up to 0.229).
seq_len=1 is therefore skipped as uninformative for an attention-focused
comparison.

Same architecture/hyperparameters/split as Part 22/30/31/32; only seq_len
changes (3->2, 189->126 descriptors, same correlation-based selection).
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
    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 2, 42
    epochs, lr, l2_lambda = 5000, 1e-3, 0.05

    t0 = time.time()
    train_x, train_y, hold_x, hold_y, names = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed, nproc=None,
        feature_selection="correlation")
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
    print(f"[REFERENCE] Part 32 Mordred correlation @ seq_len=3 (189 desc): holdout auc=0.9248", flush=True)
    print(f"[REFERENCE] Part 22 RDKit descriptors @ seq_len=3 (189 real desc): holdout auc=0.9270", flush=True)
    print(f"[REFERENCE] sklearn RandomForest (N=7803): holdout auc=0.9593 acc=0.8917", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "lr": lr,
                    "l2_lambda": l2_lambda, "device": str(device),
                    "optimizer": "Adam (full-batch, PyTorch autograd)",
                    "feature_source": "mordred_126_of_729_selected_by_train_correlation_seqlen2",
                    "n_real_descriptors": seq_len * 63,
                    "data_prep_seconds": prep_time,
                    "note": "Part 33: seq_len sweep continuation -- checks whether seq_len=2 "
                            "(smallest value where attention is genuinely live, not degenerate) "
                            "beats or matches seq_len=3's near-RDKit result (Part 32)"},
        "holdout_baseline": {"majority_class_accuracy": base_acc},
        "part32_mordred_correlation_seqlen3_reference": {"holdout_roc_auc": 0.9248},
        "part22_rdkit_descriptor_reference": {"holdout_roc_auc": 0.9270, "best_epoch": 4063},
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
    out_path = Path(__file__).parent / "part33_pytorch_mordred_correlation_seqlen2_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
