"""Part 16: LR-ceiling sweep at N=2000/500 (Part 14 scale), following
Part 15's diagnosis -- LR pinned at its 0.1 ceiling the whole run, BCE
oscillating 0.42-0.46 after epoch ~5 instead of converging, hypothesized
too-coarse a step for B3DB at larger N. `max_lr` was hardcoded in
lib.rs's run_readout_head_training_gs; exposed as a parameter
(2026-08-26, default=0.1 preserves every existing script's behavior).

Cheap sweep (N=2000/500, ~30-35 min per candidate) before re-attempting
the expensive N=6240 run: max_lr in {0.1 (Part 14 reference, not
rerun), 0.03, 0.015}. Same split_seed=42/weight_init_seed=1337/
l2_lambda=0.05/chunk_size=128/epochs=60 as Part 14 -- isolating max_lr
as the one changed variable.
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

    n_train = 2000
    n_holdout = 500
    scan_limit = 7807
    split_seed = 42
    epochs = 60
    initial_lr = 0.05
    l2_lambda = 0.05
    chunk_size = 128
    seq_len = 1
    weight_init_seed = 1337
    num_labels = 1

    max_lr_candidates = [0.03, 0.015]
    out_path = Path(__file__).parent / "part16_b3db_lr_sweep_result.json"
    results = {}

    print(f"[INFO] Preparing N={n_train}/{n_holdout} B3DB batch (shared across sweep)...", flush=True)
    t0 = time.time()
    train_inp, train_tgt, train_msk, n_tr, hold_inp, hold_tgt, hold_msk, n_ho = prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit, split_seed=split_seed,
    )
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s: n_train={n_tr}, n_hold={n_ho}", flush=True)

    p_hold = sum(hold_tgt) / n_ho
    baseline_acc_hold = max(p_hold, 1 - p_hold)

    for max_lr in max_lr_candidates:
        print(f"[INFO] === max_lr={max_lr} ===", flush=True)
        aqua_nano_lorentz.set_seed(weight_init_seed)
        t1 = time.time()
        history, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_gs(
            epochs, initial_lr, train_inp, train_tgt, train_msk, seq_len, l2_lambda, chunk_size,
            num_labels, max_lr,
        )
        elapsed = time.time() - t1
        print(f"[INFO] max_lr={max_lr} finished in {elapsed:.1f}s ({elapsed/60:.1f} min)", flush=True)

        hold_probs = aqua_nano_lorentz.predict_batch_v2(w_q, w_k, w_v, w_out, b_out, hold_inp, n_ho, seq_len)
        train_probs = aqua_nano_lorentz.predict_batch_v2(w_q, w_k, w_v, w_out, b_out, train_inp, n_tr, seq_len)
        hold_acc = _accuracy(hold_probs, hold_tgt)
        hold_auc = _roc_auc(hold_probs, hold_tgt)
        train_acc = _accuracy(train_probs, train_tgt)
        train_auc = _roc_auc(train_probs, train_tgt)

        print(f"[RESULT] max_lr={max_lr} TRAIN accuracy={train_acc:.4f} ROC-AUC={train_auc:.4f} | "
              f"HOLDOUT accuracy={hold_acc:.4f} ROC-AUC={hold_auc:.4f}", flush=True)

        results[str(max_lr)] = {
            "elapsed_seconds": elapsed,
            "train_accuracy": train_acc, "train_roc_auc": train_auc,
            "holdout_accuracy": hold_acc, "holdout_roc_auc": hold_auc,
            "history": [{"epoch": e, "bce": bce, "total": total, "lr": lr_e}
                        for (e, bce, total, lr_e) in history],
        }
        out_path.write_text(json.dumps({
            "config": {
                "epochs": epochs, "initial_lr": initial_lr, "l2_lambda": l2_lambda,
                "chunk_size": chunk_size, "n_train": n_tr, "n_holdout": n_ho,
                "split_seed": split_seed, "weight_init_seed": weight_init_seed,
                "num_labels": num_labels, "max_lr_candidates": max_lr_candidates,
            },
            "baseline_majority_class_accuracy_holdout": baseline_acc_hold,
            "part14_reference_max_lr_0_1": {"holdout_accuracy": 0.8340, "holdout_roc_auc": 0.8857},
            "results_by_max_lr": results,
        }, indent=2), encoding="utf-8")
        print(f"[INFO] Partial result written to {out_path}", flush=True)

    print("[INFO] Sweep complete.", flush=True)


if __name__ == "__main__":
    main()
