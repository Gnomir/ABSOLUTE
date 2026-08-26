"""Part 17: the first B3DB run in which the Lorentz attention is actually
running. Everything before this (Tox21 Parts 5-13, B3DB Parts 14-16) used
seq_len=1, where the attention provably cannot affect the output -- see
prepare_b3db_multitoken.py's header for the three live proofs.

Held identical to Part 14 so seq_len is the isolated variable: N=2000/500,
60 epochs, initial_lr=0.05, chunk_size=128, weight_init_seed=1337,
split_seed=42, num_labels=1. max_lr=0.015 (Part 16's best).

Two l2_lambda values, sequential:
  0.05 -- Part 14/16's value, the clean seq_len-isolated comparison.
  0.50 -- a real response to the sanity check at N=300/seq_len=3, which
          drove train BCE to 0.024 while holdout AUC barely moved: the
          model class is now expressive enough to memorize, so the binding
          constraint has shifted from capacity to regularization.

Reference numbers this run is judged against:
  seq_len=1, N=2000/500, max_lr=0.1   (Part 14): holdout AUC 0.8857
  seq_len=1, N=2000/500, max_lr=0.015 (Part 16): holdout AUC 0.8959
  sklearn RandomForest, N=7803, 2048-bit Morgan : ROC-AUC 0.9593

Expected ~90 min per configuration (measured 8.7x the seq_len=1 cost at
matched N/epochs, since w_q/w_k are live here and cannot be skipped).
"""
import ctypes
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from run_part14_b3db_binary import _binary_entropy, _roc_auc, _accuracy


def _disable_power_throttling() -> bool:
    if sys.platform != "win32":
        return False
    try:
        PROCESS_POWER_THROTTLING_EXECUTION_SPEED = 0x1
        ProcessPowerThrottling = 4

        class PROCESS_POWER_THROTTLING_STATE(ctypes.Structure):
            _fields_ = [
                ("Version", ctypes.c_ulong),
                ("ControlMask", ctypes.c_ulong),
                ("StateMask", ctypes.c_ulong),
            ]

        state = PROCESS_POWER_THROTTLING_STATE(
            Version=1,
            ControlMask=PROCESS_POWER_THROTTLING_EXECUTION_SPEED,
            StateMask=0,
        )
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.SetProcessInformation.restype = ctypes.c_int
        kernel32.SetProcessInformation.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong,
        ]
        ok = kernel32.SetProcessInformation(
            kernel32.GetCurrentProcess(), ProcessPowerThrottling,
            ctypes.byref(state), ctypes.sizeof(state),
        )
        return bool(ok)
    except Exception as exc:
        print(f"[WARN] SetProcessInformation failed: {exc}", flush=True)
        return False


def main() -> None:
    ok = _disable_power_throttling()
    print(f"[INFO] Power throttling disabled: {ok}", flush=True)

    from prepare_b3db_multitoken import prepare_batch
    import aqua_nano_lorentz

    n_train, n_holdout, scan_limit = 2000, 500, 7807
    seq_len, split_seed, weight_init_seed = 3, 42, 1337
    epochs, initial_lr, max_lr, chunk_size, num_labels = 60, 0.05, 0.015, 128, 1
    l2_candidates = [0.05, 0.50]

    out_path = Path(__file__).parent / "part17_b3db_attention_result.json"

    print(f"[INFO] Preparing N={n_train}/{n_holdout} B3DB batch, seq_len={seq_len}...", flush=True)
    t0 = time.time()
    tr_i, tr_t, tr_m, n_tr, ho_i, ho_t, ho_m, n_ho = prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit,
        seq_len=seq_len, split_seed=split_seed,
    )
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s", flush=True)

    p_hold = sum(ho_t) / n_ho
    baseline_acc = max(p_hold, 1 - p_hold)
    baseline_bce = _binary_entropy(p_hold)
    print(f"[INFO] Holdout baseline: majority-class acc={baseline_acc:.4f}, "
          f"constant-p BCE={baseline_bce:.5f}", flush=True)

    results = {}
    for l2_lambda in l2_candidates:
        print(f"[INFO] === seq_len={seq_len}, l2_lambda={l2_lambda} ===", flush=True)
        aqua_nano_lorentz.set_seed(weight_init_seed)
        t1 = time.time()
        hist, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_gs(
            epochs, initial_lr, tr_i, tr_t, tr_m, seq_len, l2_lambda, chunk_size,
            num_labels, max_lr, False,  # skip_dead_qk MUST be False: attention is live
        )
        elapsed = time.time() - t1
        print(f"[INFO] l2={l2_lambda} finished in {elapsed:.1f}s ({elapsed/60:.1f} min)", flush=True)

        hp = aqua_nano_lorentz.predict_batch_v2(w_q, w_k, w_v, w_out, b_out, ho_i, n_ho, seq_len)
        tp = aqua_nano_lorentz.predict_batch_v2(w_q, w_k, w_v, w_out, b_out, tr_i, n_tr, seq_len)
        ha, hu = _accuracy(hp, ho_t), _roc_auc(hp, ho_t)
        ta, tu = _accuracy(tp, tr_t), _roc_auc(tp, tr_t)
        print(f"[RESULT] l2={l2_lambda} TRAIN acc={ta:.4f} AUC={tu:.4f} | "
              f"HOLDOUT acc={ha:.4f} AUC={hu:.4f}", flush=True)
        print(f"[RESULT]   vs seq_len=1 best (Part 16) holdout AUC 0.8959 | "
              f"sklearn 0.9593", flush=True)

        results[str(l2_lambda)] = {
            "elapsed_seconds": elapsed,
            "train_bce_final": hist[-1][1],
            "train_accuracy": ta, "train_roc_auc": tu,
            "holdout_accuracy": ha, "holdout_roc_auc": hu,
            "history": [{"epoch": e, "bce": b, "total": t, "lr": l} for (e, b, t, l) in hist],
        }
        out_path.write_text(json.dumps({
            "config": {
                "seq_len": seq_len, "n_train": n_tr, "n_holdout": n_ho,
                "epochs": epochs, "initial_lr": initial_lr, "max_lr": max_lr,
                "chunk_size": chunk_size, "split_seed": split_seed,
                "weight_init_seed": weight_init_seed, "num_labels": num_labels,
                "l2_candidates": l2_candidates,
                "n_descriptors": seq_len * 63,
                "note": "first B3DB run with the Lorentz attention actually live; "
                        "seq_len=1 runs (Parts 14-16) provably could not use w_q/w_k",
            },
            "holdout_baseline": {"majority_class_accuracy": baseline_acc, "bce": baseline_bce},
            "reference": {
                "seq_len1_part14_holdout_roc_auc": 0.8857,
                "seq_len1_part16_holdout_roc_auc": 0.8959,
                "sklearn_rf_roc_auc": 0.9593, "sklearn_rf_accuracy": 0.8917,
            },
            "results_by_l2_lambda": results,
        }, indent=2), encoding="utf-8")
        print(f"[INFO] Partial result written to {out_path}", flush=True)

    print("[INFO] Part 17 complete.", flush=True)


if __name__ == "__main__":
    main()
