"""Part 18: the controlled seq_len comparison Part 17 should have been.

Part 17 compared seq_len=3 (holdout AUC 0.8717) against Part 16's
seq_len=1 (0.8959) and looked like a clear regression. That comparison was
CONFOUNDED, caught immediately afterwards: the multitoken pipeline's
overflow guard drops 261 more molecules (7539 kept vs 7800), so
split_seed=42 shuffles lists of different length and the two runs were
scored on DIFFERENT holdout molecules. The numbers were never comparable.

This run fixes that by construction. Both arms are built from ONE
seq_len=3 preparation, so the molecule set, the shuffle, and the
train/holdout partition are bit-identical between them:

  arm A (seq_len=3): the full 3-token input, Lorentz attention live.
  arm B (seq_len=1): token 0 only, sliced out of the very same array --
                     the first 63 descriptors of the very same molecules,
                     attention provably inert, skip_dead_qk=True.

Everything else is held equal: 60 epochs, initial_lr=0.05, max_lr=0.015,
chunk_size=128, l2_lambda=0.05, weight_init_seed=1337, num_labels=1.

Now seq_len is genuinely the only variable, and the question "does turning
the attention on actually help?" gets an answer that means something.
"""
import ctypes
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from run_part14_b3db_binary import _binary_entropy, _roc_auc, _accuracy

D_HEAD = 64


def _disable_power_throttling() -> bool:
    if sys.platform != "win32":
        return False
    try:
        class ST(ctypes.Structure):
            _fields_ = [("Version", ctypes.c_ulong),
                        ("ControlMask", ctypes.c_ulong),
                        ("StateMask", ctypes.c_ulong)]
        state = ST(Version=1, ControlMask=0x1, StateMask=0)
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetProcessInformation.restype = ctypes.c_int
        k32.SetProcessInformation.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                              ctypes.c_void_p, ctypes.c_ulong]
        return bool(k32.SetProcessInformation(k32.GetCurrentProcess(), 4,
                                              ctypes.byref(state), ctypes.sizeof(state)))
    except Exception as exc:
        print(f"[WARN] {exc}", flush=True)
        return False


def first_token_only(inp, n_mols, seq_len):
    """Slice token 0 of every molecule out of a seq_len-token array."""
    out = []
    for m in range(n_mols):
        base = m * seq_len * D_HEAD
        out.extend(inp[base:base + D_HEAD])
    assert len(out) == n_mols * D_HEAD
    return out


def main() -> None:
    ok = _disable_power_throttling()
    print(f"[INFO] Power throttling disabled: {ok}", flush=True)

    from prepare_b3db_multitoken import prepare_batch
    import aqua_nano_lorentz

    n_train, n_holdout, scan_limit = 2000, 500, 7807
    seq_len_full, split_seed, weight_init_seed = 3, 42, 1337
    epochs, initial_lr, max_lr, chunk, l2_lambda, num_labels = 60, 0.05, 0.015, 128, 0.05, 1

    out_path = Path(__file__).parent / "part18_controlled_seqlen_result.json"

    print(f"[INFO] ONE preparation, shared by both arms (seq_len={seq_len_full})...", flush=True)
    t0 = time.time()
    tr3, tr_t, tr_m, n_tr, ho3, ho_t, ho_m, n_ho = prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit,
        seq_len=seq_len_full, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s", flush=True)

    tr1 = first_token_only(tr3, n_tr, seq_len_full)
    ho1 = first_token_only(ho3, n_ho, seq_len_full)
    print(f"[INFO] Sliced arm B: {len(tr1)} train values, {len(ho1)} holdout values "
          f"(identical molecules, identical split)", flush=True)

    p_hold = sum(ho_t) / n_ho
    base_acc, base_bce = max(p_hold, 1 - p_hold), _binary_entropy(p_hold)
    print(f"[INFO] Holdout baseline: acc={base_acc:.4f} bce={base_bce:.5f}", flush=True)

    arms = [
        ("B_seq1_linear",    tr1, ho1, 1, True),
        ("A_seq3_attention", tr3, ho3, 3, False),
    ]
    results = {}
    for tag, tr_i, ho_i, sl, skip in arms:
        print(f"[INFO] === {tag} (seq_len={sl}, skip_dead_qk={skip}) ===", flush=True)
        aqua_nano_lorentz.set_seed(weight_init_seed)
        t1 = time.time()
        hist, wq, wk, wv, wo, bo = aqua_nano_lorentz.run_readout_head_training_gs(
            epochs, initial_lr, tr_i, tr_t, tr_m, sl, l2_lambda, chunk,
            num_labels, max_lr, skip)
        el = time.time() - t1
        hp = aqua_nano_lorentz.predict_batch_v2(wq, wk, wv, wo, bo, ho_i, n_ho, sl)
        tp = aqua_nano_lorentz.predict_batch_v2(wq, wk, wv, wo, bo, tr_i, n_tr, sl)
        ha, hu = _accuracy(hp, ho_t), _roc_auc(hp, ho_t)
        ta, tu = _accuracy(tp, tr_t), _roc_auc(tp, tr_t)
        print(f"[RESULT] {tag}: {el/60:.1f} min | TRAIN acc={ta:.4f} AUC={tu:.4f} | "
              f"HOLDOUT acc={ha:.4f} AUC={hu:.4f}", flush=True)
        results[tag] = {"elapsed_seconds": el, "seq_len": sl,
                        "train_bce_final": hist[-1][1],
                        "train_accuracy": ta, "train_roc_auc": tu,
                        "holdout_accuracy": ha, "holdout_roc_auc": hu,
                        "history": [{"epoch": e, "bce": b, "total": t, "lr": l}
                                    for (e, b, t, l) in hist]}
        out_path.write_text(json.dumps({
            "config": {"n_train": n_tr, "n_holdout": n_ho, "epochs": epochs,
                       "initial_lr": initial_lr, "max_lr": max_lr,
                       "chunk_size": chunk, "l2_lambda": l2_lambda,
                       "split_seed": split_seed, "weight_init_seed": weight_init_seed,
                       "note": "both arms share ONE preparation -- identical molecules, "
                               "identical split; arm B is token 0 sliced from arm A"},
            "holdout_baseline": {"majority_class_accuracy": base_acc, "bce": base_bce},
            "results": results,
        }, indent=2), encoding="utf-8")
        print(f"[INFO] written to {out_path}", flush=True)

    if len(results) == 2:
        a = results["A_seq3_attention"]["holdout_roc_auc"]
        b = results["B_seq1_linear"]["holdout_roc_auc"]
        print(f"[VERDICT] attention(seq3) {a:.4f} vs linear(seq1) {b:.4f} -> "
              f"{'ATTENTION WINS' if a > b else 'LINEAR WINS'} by {abs(a-b):.4f} AUC",
              flush=True)
    print("[INFO] Part 18 complete.", flush=True)


if __name__ == "__main__":
    main()
