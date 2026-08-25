"""Part 15: full-scale B3DB run, direct follow-up to Part 14's first
signal (N=2000/500: holdout accuracy=0.834, ROC-AUC=0.886, below sklearn's
0.8917/0.9593 but with 1/3 the training data and zero task-specific
tuning). Partner confirmed ("так", 26.08.2026) to proceed with the
planned next step: scale to the sklearn baseline's own N before touching
hyperparameters, isolating N as the one changed variable -- same
discipline as Tox21 Parts 8->9->10->11 (N scaled with hyperparameters
held fixed before any tuning pass).

n_train=6240, n_holdout=1560 (80/20, matching sklearn's own ~79.9/20.1
split ratio) -- the max usable B3DB rows after RDKit parsing + NaN/inf
descriptor filtering is 7800 (confirmed live), 3 short of sklearn's
n_total=7803, immaterial for this comparison.

Same hyperparameters as Part 14 (lr=0.05, l2_lambda=0.05, chunk_size=128,
weight_init_seed=1337, epochs=60) -- deliberately not re-tuned, so this
run isolates the effect of scale alone. Expected ~100-120 min by Tox21's
own N-vs-time calibration (N=6000 took ~117-120 min there; B3DB's
num_labels=1 head is marginally cheaper, N=6240 marginally larger --
roughly a wash).
"""
import ctypes
import json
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
        h_process = kernel32.GetCurrentProcess()
        ok = kernel32.SetProcessInformation(
            h_process, ProcessPowerThrottling,
            ctypes.byref(state), ctypes.sizeof(state),
        )
        return bool(ok)
    except Exception as exc:
        print(f"[WARN] SetProcessInformation failed: {exc}", flush=True)
        return False


def main() -> None:
    ok = _disable_power_throttling()
    print(f"[INFO] Power throttling disabled: {ok}", flush=True)

    from prepare_b3db_data import prepare_batch
    import aqua_nano_lorentz

    n_train = 6240
    n_holdout = 1560
    scan_limit = 7807
    split_seed = 42  # same as Part 14 -- isolating N as the only changed variable
    epochs = 60
    lr = 0.05
    l2_lambda = 0.05
    chunk_size = 128
    seq_len = 1
    weight_init_seed = 1337
    num_labels = 1

    out_path = Path(__file__).parent / "part15_b3db_full_result.json"

    print(f"[INFO] Preparing N={n_train}/{n_holdout} B3DB batch "
          f"(scan_limit={scan_limit}, split_seed={split_seed})...", flush=True)
    t0 = time.time()
    train_inp, train_tgt, train_msk, n_tr, hold_inp, hold_tgt, hold_msk, n_ho = prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit, split_seed=split_seed,
    )
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s: n_train={n_tr}, n_hold={n_ho}", flush=True)

    p_train = sum(train_tgt) / n_tr
    p_hold = sum(hold_tgt) / n_ho
    baseline_h_train = _binary_entropy(p_train)
    baseline_h_hold = _binary_entropy(p_hold)
    baseline_acc_hold = max(p_hold, 1 - p_hold)
    print(f"[INFO] Baseline (constant-p) BCE: train H({p_train:.4f})={baseline_h_train:.5f}, "
          f"holdout H({p_hold:.4f})={baseline_h_hold:.5f}", flush=True)

    aqua_nano_lorentz.set_seed(weight_init_seed)
    print(f"[INFO] Starting run_readout_head_training_gs(epochs={epochs}, lr={lr}, "
          f"l2_lambda={l2_lambda}, chunk={chunk_size}, num_labels={num_labels})", flush=True)
    t1 = time.time()
    history, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_gs(
        epochs, lr, train_inp, train_tgt, train_msk, seq_len, l2_lambda, chunk_size, num_labels,
    )
    elapsed = time.time() - t1
    print(f"[INFO] Training finished in {elapsed:.1f}s ({elapsed/60:.1f} min)", flush=True)

    train_bce = aqua_nano_lorentz.evaluate_holdout_v2(
        w_q, w_k, w_v, w_out, b_out, train_inp, train_tgt, train_msk, seq_len,
    )
    holdout_bce = aqua_nano_lorentz.evaluate_holdout_v2(
        w_q, w_k, w_v, w_out, b_out, hold_inp, hold_tgt, hold_msk, seq_len,
    )
    print(f"[RESULT] train_bce={train_bce:.6f} holdout_bce={holdout_bce:.6f}", flush=True)

    hold_probs = aqua_nano_lorentz.predict_batch_v2(
        w_q, w_k, w_v, w_out, b_out, hold_inp, n_ho, seq_len,
    )
    train_probs = aqua_nano_lorentz.predict_batch_v2(
        w_q, w_k, w_v, w_out, b_out, train_inp, n_tr, seq_len,
    )

    hold_acc = _accuracy(hold_probs, hold_tgt)
    hold_auc = _roc_auc(hold_probs, hold_tgt)
    train_acc = _accuracy(train_probs, train_tgt)
    train_auc = _roc_auc(train_probs, train_tgt)

    print(f"[RESULT] TRAIN  accuracy={train_acc:.4f} ROC-AUC={train_auc:.4f}", flush=True)
    print(f"[RESULT] HOLDOUT accuracy={hold_acc:.4f} ROC-AUC={hold_auc:.4f} "
          f"(baseline majority-class accuracy={baseline_acc_hold:.4f})", flush=True)
    print(f"[RESULT] Part 14 reference (N=2000/500): holdout accuracy=0.8340 ROC-AUC=0.8857",
          flush=True)
    print(f"[RESULT] sklearn RandomForest baseline (different feature basis, full "
          f"N=7803): accuracy=0.8917 ROC-AUC=0.9593", flush=True)

    out_path.write_text(json.dumps({
        "config": {
            "epochs": epochs, "lr": lr, "l2_lambda": l2_lambda, "chunk_size": chunk_size,
            "n_train": n_tr, "n_holdout": n_ho, "scan_limit": scan_limit,
            "split_seed": split_seed, "weight_init_seed": weight_init_seed,
            "num_labels": num_labels, "method": "gauss_seidel_chunked",
            "feature_basis": "63 RDKit descriptors + hyperboloid x_0 (same as Part 14/Tox21)",
        },
        "power_throttling_disabled": ok,
        "elapsed_seconds": elapsed,
        "baseline": {
            "p_train": p_train, "p_holdout": p_hold,
            "bce_train": baseline_h_train, "bce_holdout": baseline_h_hold,
            "majority_class_accuracy_holdout": baseline_acc_hold,
        },
        "aqua_rust": {
            "train_bce": train_bce, "holdout_bce": holdout_bce,
            "train_accuracy": train_acc, "train_roc_auc": train_auc,
            "holdout_accuracy": hold_acc, "holdout_roc_auc": hold_auc,
        },
        "part14_reference_n2000": {"holdout_accuracy": 0.8340, "holdout_roc_auc": 0.8857},
        "sklearn_baseline_reference": {
            "source": "core/ml_models/cns_penetration_metadata.json",
            "feature_basis": "Morgan fingerprint r=2 2048-bit + 8 RDKit descriptors",
            "n_total": 7803, "accuracy": 0.8917, "roc_auc": 0.9593,
        },
        "history": [
            {"epoch": e, "bce": bce, "total": total, "lr": lr_e}
            for (e, bce, total, lr_e) in history
        ],
    }, indent=2), encoding="utf-8")
    print(f"[INFO] Result written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
