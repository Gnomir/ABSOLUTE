"""Part 14 (new dataset, not a Tox21 seed/split variant): first real
Rust/WASM-native binary classifier on B3DB blood-brain-barrier
permeability, direct response to the partner's explicit instruction
(25.08.2026) to build the ADMET core on Rust/Scalar architecture instead
of sklearn. See lib.rs's NUM_LABELS->runtime-parameter refactor
(2026-08-25) and prepare_b3db_data.py for the honest scope/feature-basis
caveats this run's numbers carry.

Same proven hyperparameters as Tox21 Parts 8-13 (Gauss-Seidel chunked,
lr=0.05, l2_lambda=0.05, chunk_size=128, weight_init_seed=1337) --
deliberately NOT re-tuned for this new task, so a first result is either
a genuine "the architecture transfers" or "it needs task-specific tuning"
signal, not a cherry-picked one.

Scale: N=2000/500 (Tox21 Part 9 scale, ~40 min expected) for a first
real signal before committing to the ~2h N=6000-equivalent full run.
split_seed is MANDATORY here (unlike Tox21) -- live-verified B3DB's row
order is NOT randomly mixed (first 1000 rows: 872 BBB+/128 BBB-; rows
5000-6000: 158 BBB+/842 BBB- -- block-structured by source, not random),
so an unshuffled first-N/next-N split would give a badly unrepresentative
train/holdout partition.
"""
import ctypes
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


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


def _binary_entropy(p: float) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return -(p * math.log(p) + (1 - p) * math.log(1 - p))


def _roc_auc(probs: list, labels: list) -> float:
    """Manual Mann-Whitney-U ROC-AUC -- no sklearn. Average ranks on ties."""
    n = len(probs)
    order = sorted(range(n), key=lambda i: probs[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and probs[order[j + 1]] == probs[order[i]]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0  # 1-indexed average rank for the tied block
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    n_pos = sum(1 for lab in labels if lab == 1.0)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    sum_ranks_pos = sum(ranks[i] for i in range(n) if labels[i] == 1.0)
    u_stat = sum_ranks_pos - n_pos * (n_pos + 1) / 2.0
    return u_stat / (n_pos * n_neg)


def _accuracy(probs: list, labels: list, threshold: float = 0.5) -> float:
    correct = sum(1 for p, lab in zip(probs, labels) if (p >= threshold) == (lab == 1.0))
    return correct / len(labels)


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
    lr = 0.05
    l2_lambda = 0.05
    chunk_size = 128
    seq_len = 1
    weight_init_seed = 1337  # same reference seed as Tox21 Part 11 -- not re-tuned
    num_labels = 1

    out_path = Path(__file__).parent / "part14_b3db_result.json"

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
    print(f"[INFO] Baseline (constant-p) BCE: train H({p_train:.4f})={baseline_h_train:.5f}, "
          f"holdout H({p_hold:.4f})={baseline_h_hold:.5f}", flush=True)
    # A constant-p predictor's own "accuracy" is just majority-class rate.
    baseline_acc_hold = max(p_hold, 1 - p_hold)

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
    print(f"[RESULT] sklearn RandomForest baseline (different feature basis, full "
          f"N=7803, from core/ml_models/cns_penetration_metadata.json): "
          f"accuracy=0.8917 ROC-AUC=0.9593", flush=True)

    out_path.write_text(json.dumps({
        "config": {
            "epochs": epochs, "lr": lr, "l2_lambda": l2_lambda, "chunk_size": chunk_size,
            "n_train": n_tr, "n_holdout": n_ho, "scan_limit": scan_limit,
            "split_seed": split_seed, "weight_init_seed": weight_init_seed,
            "num_labels": num_labels, "method": "gauss_seidel_chunked",
            "feature_basis": "63 RDKit descriptors + hyperboloid x_0 (same as Tox21, "
                              "NOT the 2048-bit Morgan fingerprint the sklearn baseline uses)",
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
