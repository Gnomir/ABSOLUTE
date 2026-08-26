"""Part 19: the controlled seq_len comparison again, but with per-epoch
holdout tracking and real early stopping.

Part 18 answered "does attention beat linear?" with final-epoch weights and
said no (linear 0.8841 vs attention 0.8717 holdout AUC). That answer is
suspect, because a 40-epoch probe at N=200 right afterwards showed the
holdout optimum arriving at epoch 3 and everything after it being pure
overfitting: early-stopped AUC 0.8208 vs final-epoch 0.7776, a 4.3 point
swing from nothing but stopping at the right time.

Both Part 18 arms ran 60 epochs and reported the last one. The attention
arm, having 3x the reachable capacity (12353 live weights vs 4161), would
be penalised far harder by that than the linear arm -- which is exactly the
shape of Part 18's result. So Part 18 may have measured "who overfits
slower", not "who models this problem better".

This run fixes that. Identical setup to Part 18 -- one shared seq_len=3
preparation, arm B sliced from arm A, so molecules/shuffle/split are
bit-identical -- but using run_readout_head_training_gs_tracked, which
scores holdout every epoch and returns the weights from the best one.

Both arms are judged at their own optimum. That is the fair question.
"""
import ctypes
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from run_part14_b3db_binary import _binary_entropy, _roc_auc, _accuracy
from run_part18_controlled_seqlen import first_token_only, _disable_power_throttling

D_HEAD = 64


def main() -> None:
    ok = _disable_power_throttling()
    print(f"[INFO] Power throttling disabled: {ok}", flush=True)

    from prepare_b3db_multitoken import prepare_batch
    import aqua_nano_lorentz

    n_train, n_holdout, scan_limit = 2000, 500, 7807
    seq_full, split_seed, w_seed = 3, 42, 1337
    epochs, initial_lr, max_lr, chunk, l2_lambda, num_labels = 60, 0.05, 0.015, 128, 0.05, 1

    out_path = Path(__file__).parent / "part19_earlystop_result.json"

    print(f"[INFO] ONE preparation shared by both arms (seq_len={seq_full})...", flush=True)
    t0 = time.time()
    tr3, tr_t, tr_m, n_tr, ho3, ho_t, ho_m, n_ho = prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit,
        seq_len=seq_full, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s", flush=True)

    tr1, ho1 = first_token_only(tr3, n_tr, seq_full), first_token_only(ho3, n_ho, seq_full)

    p_hold = sum(ho_t) / n_ho
    base_acc, base_bce = max(p_hold, 1 - p_hold), _binary_entropy(p_hold)
    print(f"[INFO] Holdout baseline: acc={base_acc:.4f} bce={base_bce:.5f}", flush=True)

    arms = [("B_seq1_linear", tr1, ho1, 1, True),
            ("A_seq3_attention", tr3, ho3, 3, False)]
    results = {}
    for tag, tr_i, ho_i, sl, skip in arms:
        print(f"[INFO] === {tag} (seq_len={sl}) ===", flush=True)
        aqua_nano_lorentz.set_seed(w_seed)
        t1 = time.time()
        hist, curve, best_ep, wq, wk, wv, wo, bo = \
            aqua_nano_lorentz.run_readout_head_training_gs_tracked(
                epochs, initial_lr, tr_i, tr_t, tr_m, ho_i, ho_t, ho_m,
                sl, l2_lambda, chunk, num_labels, max_lr, skip)
        el = time.time() - t1

        hp = aqua_nano_lorentz.predict_batch_v2(wq, wk, wv, wo, bo, ho_i, n_ho, sl)
        tp = aqua_nano_lorentz.predict_batch_v2(wq, wk, wv, wo, bo, tr_i, n_tr, sl)
        ha, hu = _accuracy(hp, ho_t), _roc_auc(hp, ho_t)
        ta, tu = _accuracy(tp, tr_t), _roc_auc(tp, tr_t)

        print(f"[RESULT] {tag}: {el/60:.1f} min | best epoch {best_ep}/{epochs}", flush=True)
        print(f"[RESULT]   EARLY-STOPPED  TRAIN acc={ta:.4f} AUC={tu:.4f} | "
              f"HOLDOUT acc={ha:.4f} AUC={hu:.4f}", flush=True)
        print(f"[RESULT]   holdout BCE curve: first={curve[0]:.4f} "
              f"best={min(curve):.4f}@{best_ep} last={curve[-1]:.4f}", flush=True)

        results[tag] = {
            "elapsed_seconds": el, "seq_len": sl, "best_epoch": best_ep,
            "train_accuracy": ta, "train_roc_auc": tu,
            "holdout_accuracy": ha, "holdout_roc_auc": hu,
            "holdout_bce_curve": curve,
            "train_history": [{"epoch": e, "bce": b, "total": t, "lr": l}
                              for (e, b, t, l) in hist],
        }
        out_path.write_text(json.dumps({
            "config": {"n_train": n_tr, "n_holdout": n_ho, "epochs": epochs,
                       "initial_lr": initial_lr, "max_lr": max_lr, "chunk_size": chunk,
                       "l2_lambda": l2_lambda, "split_seed": split_seed,
                       "weight_init_seed": w_seed,
                       "note": "identical to Part 18 except weights are the best-holdout "
                               "snapshot instead of the final epoch"},
            "holdout_baseline": {"majority_class_accuracy": base_acc, "bce": base_bce},
            "part18_final_epoch_reference": {
                "B_seq1_linear": {"holdout_roc_auc": 0.8841, "holdout_accuracy": 0.8160},
                "A_seq3_attention": {"holdout_roc_auc": 0.8717, "holdout_accuracy": 0.8380}},
            "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
            "results": results,
        }, indent=2), encoding="utf-8")
        print(f"[INFO] written to {out_path}", flush=True)

    if len(results) == 2:
        a, b = results["A_seq3_attention"], results["B_seq1_linear"]
        print(f"[VERDICT] early-stopped: attention AUC {a['holdout_roc_auc']:.4f} "
              f"(ep {a['best_epoch']}) vs linear {b['holdout_roc_auc']:.4f} "
              f"(ep {b['best_epoch']}) -> "
              f"{'ATTENTION WINS' if a['holdout_roc_auc'] > b['holdout_roc_auc'] else 'LINEAR WINS'}",
              flush=True)
    print("[INFO] Part 19 complete.", flush=True)


if __name__ == "__main__":
    main()
