"""Part 20 (Task 4, autonomous plan 2026-08-26): does stronger L2
regularization tame seq_len=3 attention's overfitting after epoch 8
(Part 19/K-136)?

Part 19's attention arm (l2_lambda=0.05): best epoch 8/60, holdout AUC
0.9002, holdout BCE 0.3908 at the optimum -- then holdout BCE climbs
monotonically to 0.87 by epoch 60 while train BCE keeps falling to 0.08.
That gap (train 0.08 vs holdout 0.87) is a textbook overfitting signature,
not noise.

This run is IDENTICAL to Part 19's attention arm in every respect (same
n_train/n_holdout/split_seed/weight_init_seed/epochs/LR schedule/chunk
size) except l2_lambda: 0.05 -> 0.15 (3x stronger). Only the attention
arm runs -- the linear arm (seq_len=1) is unaffected by this question
and already has its own Part 19 result on record.

Success criterion (plan's own words): holdout AUC exceeds 0.9002 with a
controlled comparison, OR honestly document that this did not help and
why.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from run_part14_b3db_binary import _binary_entropy, _roc_auc, _accuracy
from run_part18_controlled_seqlen import _disable_power_throttling

D_HEAD = 64


def main() -> None:
    ok = _disable_power_throttling()
    print(f"[INFO] Power throttling disabled: {ok}", flush=True)

    from prepare_b3db_multitoken import prepare_batch
    import aqua_nano_lorentz

    n_train, n_holdout, scan_limit = 2000, 500, 7807
    seq_full, split_seed, w_seed = 3, 42, 1337
    epochs, initial_lr, max_lr, chunk, num_labels = 60, 0.05, 0.015, 128, 1
    l2_lambda = 0.15  # Part 19 used 0.05 -- 3x stronger, the variable under test

    out_path = Path(__file__).parent / "part20_stronger_l2_result.json"

    print(f"[INFO] Preparation (seq_len={seq_full}, IDENTICAL params to Part 19)...", flush=True)
    t0 = time.time()
    tr3, tr_t, tr_m, n_tr, ho3, ho_t, ho_m, n_ho = prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit,
        seq_len=seq_full, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s", flush=True)

    p_hold = sum(ho_t) / n_ho
    base_acc, base_bce = max(p_hold, 1 - p_hold), _binary_entropy(p_hold)
    print(f"[INFO] Holdout baseline: acc={base_acc:.4f} bce={base_bce:.5f}", flush=True)

    print(f"[INFO] === A_seq3_attention, l2_lambda={l2_lambda} ===", flush=True)
    aqua_nano_lorentz.set_seed(w_seed)
    t1 = time.time()
    hist, curve, best_ep, wq, wk, wv, wo, bo = \
        aqua_nano_lorentz.run_readout_head_training_gs_tracked(
            epochs, initial_lr, tr3, tr_t, tr_m, ho3, ho_t, ho_m,
            seq_full, l2_lambda, chunk, num_labels, max_lr, False)
    el = time.time() - t1

    hp = aqua_nano_lorentz.predict_batch_v2(wq, wk, wv, wo, bo, ho3, n_ho, seq_full)
    tp = aqua_nano_lorentz.predict_batch_v2(wq, wk, wv, wo, bo, tr3, n_tr, seq_full)
    ha, hu = _accuracy(hp, ho_t), _roc_auc(hp, ho_t)
    ta, tu = _accuracy(tp, tr_t), _roc_auc(tp, tr_t)

    print(f"[RESULT] {el/60:.1f} min | best epoch {best_ep}/{epochs}", flush=True)
    print(f"[RESULT]   TRAIN acc={ta:.4f} AUC={tu:.4f} | HOLDOUT acc={ha:.4f} AUC={hu:.4f}", flush=True)
    print(f"[RESULT]   holdout BCE curve: first={curve[0]:.4f} best={min(curve):.4f}@{best_ep} last={curve[-1]:.4f}", flush=True)

    result = {
        "config": {"n_train": n_tr, "n_holdout": n_ho, "epochs": epochs,
                   "initial_lr": initial_lr, "max_lr": max_lr, "chunk_size": chunk,
                   "l2_lambda": l2_lambda, "split_seed": split_seed,
                   "weight_init_seed": w_seed,
                   "note": "Task 4 (autonomous plan): identical to Part 19's attention arm "
                           "except l2_lambda 0.05 -> 0.15 (3x stronger)"},
        "holdout_baseline": {"majority_class_accuracy": base_acc, "bce": base_bce},
        "part19_reference": {
            "l2_lambda": 0.05, "best_epoch": 8,
            "holdout_roc_auc": 0.9001515151515151, "holdout_accuracy": 0.828,
            "holdout_bce_at_best": 0.3908124566078186,
            "holdout_bce_at_final_epoch": 0.8664632439613342,
        },
        "result": {
            "elapsed_seconds": el, "seq_len": seq_full, "best_epoch": best_ep,
            "train_accuracy": ta, "train_roc_auc": tu,
            "holdout_accuracy": ha, "holdout_roc_auc": hu,
            "holdout_bce_curve": curve,
            "train_history": [{"epoch": e, "bce": b, "total": t, "lr": l}
                              for (e, b, t, l) in hist],
        },
    }
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)

    verdict = "IMPROVED" if hu > 0.9001515151515151 else "DID NOT IMPROVE"
    print(f"[VERDICT] l2=0.15 holdout AUC {hu:.4f} @ epoch {best_ep} vs l2=0.05 baseline "
          f"0.9002 @ epoch 8 -> {verdict}", flush=True)
    print("[INFO] Part 20 complete.", flush=True)


if __name__ == "__main__":
    main()
