"""Part 32 (24.09.2026): equal-budget test, direct follow-up to Part 31's
flagged next step. Part 31 (seq_len=11, 693 Mordred descriptors selected
by |correlation with label|) narrowed the gap to RDKit's Part 22 reference
(189 descriptors, seq_len=3) but did not close it (0.9230 vs 0.9270) --
leaving open whether the remaining gap is caused by (a) seq_len=11 itself
diluting the attention signal across more tokens, or (b) RDKit's specific
first-189-in-catalogue-order descriptors happening to be an unusually
strong set. This isolates the two: same descriptor SELECTION method as
Part 31 (correlation with label, train-split-only, redundancy filter),
but truncated to the SAME token budget as RDKit -- seq_len=3, 189
descriptors. If this closes (or exceeds) the RDKit reference, the gap was
about seq_len/signal dilution, not descriptor identity. If it stays below
RDKit's 0.9270, RDKit's specific 189 are simply a strong set (or Mordred's
2D-only descriptor family is systematically less informative for this
task than RDKit's mix).

Same architecture/hyperparameters/split as Part 22/30/31 -- only seq_len
and the descriptor count change (11->3, 693->189).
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
    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 3, 42
    epochs, lr, l2_lambda = 5000, 1e-3, 0.05

    t0 = time.time()
    train_x, train_y, hold_x, hold_y, names = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed, nproc=None,
        feature_selection="correlation")
    prep_time = time.time() - t0
    print(f"[INFO] Data ready in {prep_time:.1f}s "
          f"(train_x={tuple(train_x.shape)}, hold_x={tuple(hold_x.shape)})", flush=True)
    print(f"[INFO] 189 Mordred descriptors selected (equal budget vs RDKit's 189): "
          f"{names}", flush=True)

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
    print(f"[REFERENCE] Part 22 RDKit descriptors @ seq_len=3 (189 real desc): holdout auc=0.9270", flush=True)
    print(f"[REFERENCE] Part 31 Mordred correlation-selected @ seq_len=11 (693 desc): holdout auc=0.9230", flush=True)
    print(f"[REFERENCE] Part 30 Mordred blind 'first-N' @ seq_len=11 (693 desc): holdout auc=0.9175", flush=True)
    print(f"[REFERENCE] sklearn RandomForest (N=7803): holdout auc=0.9593 acc=0.8917", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "lr": lr,
                    "l2_lambda": l2_lambda, "device": str(device),
                    "optimizer": "Adam (full-batch, PyTorch autograd)",
                    "feature_source": "mordred_189_of_729_selected_by_train_correlation_equal_budget_vs_rdkit",
                    "n_real_descriptors": seq_len * 63,
                    "data_prep_seconds": prep_time,
                    "note": "Part 32: equal-budget test (189 descriptors, seq_len=3) -- "
                            "same correlation-based selection as Part 31, truncated to "
                            "RDKit's Part 22 token budget, to isolate seq_len/attention-"
                            "dilution effects from descriptor-identity effects"},
        "holdout_baseline": {"majority_class_accuracy": base_acc},
        "part22_rdkit_descriptor_reference": {"holdout_roc_auc": 0.9270, "best_epoch": 4063},
        "part31_mordred_correlation_seqlen11_reference": {"holdout_roc_auc": 0.9230},
        "part30_mordred_first_n_seqlen11_reference": {"holdout_roc_auc": 0.9175},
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
    out_path = Path(__file__).parent / "part32_pytorch_mordred_correlation_seqlen3_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
