"""Part 36 (24.09.2026): research-only comparison against TabICLv2
(soda-inria/tabicl, ICML 2026) -- a genuinely OPEN tabular foundation
model (BSD-3-Clause code AND weights, no license gate, no account/API-key
needed, confirmed live: `pip install tabicl` + unauthenticated HuggingFace
checkpoint download, no login prompt). Chosen specifically because
Prior Labs' TabPFN-3.5 weights carry a non-commercial license that blocks
production use for this project (K-420) and require an account/API-key
login this session was explicitly told NOT to work around.

Context: K-420 found the literature explanation (Grinsztajn et al.,
NeurIPS 2022) for why sklearn RandomForest (0.9593) consistently beats
LorentzNanoAttention (0.92-0.93) on this exact B3DB/molecular-descriptor
task -- dense rotation-mixing linear layers (w_q/w_k/w_v) lose to
tree-friendly / in-context tabular models on tabular data with partially
uninformative columns. TabICLv2 is an in-context-learning tabular
foundation model (not our architecture) -- this tests whether the
literature's claimed advantage actually holds on THIS specific dataset,
research-only, same split as every other run in this series.

Same 189 RDKit descriptors, same split (n_train=6031, n_holdout=1508,
split_seed=42) as Part 22 -- reuses prepare_b3db_pytorch.py's tensor
pipeline, converted to numpy since TabICL is sklearn-style (no PyTorch
training loop of our own).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colab"))
sys.path.insert(0, str(Path(__file__).parent))


def _roc_auc(scores, labels):
    """Same rank-based AUC as aqua_lorentz_pytorch.py's _roc_auc, standalone
    (no torch dependency needed for this comparison script)."""
    pairs = sorted(zip(scores, labels))
    n = len(pairs)
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for r in range(i, j + 1):
            ranks[r] = avg_rank
        i = j + 1
    n_pos = sum(1 for _, y in pairs if y == 1)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.5
    sum_ranks_pos = sum(r for r, (_, y) in zip(ranks, pairs) if y == 1)
    return (sum_ranks_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def main():
    from prepare_b3db_pytorch import prepare_batch_tensors
    from tabicl import TabICLClassifier

    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 3, 42

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s "
          f"(train_x={tuple(train_x.shape)}, hold_x={tuple(hold_x.shape)})", flush=True)

    # LorentzNanoAttention consumes (N, seq_len, D_HEAD) hyperboloid-embedded
    # tokens; TabICL is a plain sklearn-style tabular classifier and wants
    # (N, features) -- drop the computed hyperboloid x_0 coordinate (index 0
    # of each token, not a real descriptor) and flatten the 3 real-descriptor
    # groups back into one 189-wide row, same underlying z-scored values the
    # attention model sees.
    def to_numpy_features(x):
        arr = x.numpy()  # (N, seq_len, D_HEAD)
        real = arr[:, :, 1:]  # drop hyperboloid x_0 -> (N, seq_len, 63)
        return real.reshape(real.shape[0], -1)  # (N, seq_len*63=189)

    X_train = to_numpy_features(train_x)
    y_train = train_y.numpy().ravel().astype(int)
    X_hold = to_numpy_features(hold_x)
    y_hold = hold_y.numpy().ravel().astype(int)
    print(f"[INFO] TabICL input shapes: X_train={X_train.shape} X_hold={X_hold.shape}", flush=True)

    t0 = time.time()
    clf = TabICLClassifier()
    clf.fit(X_train, y_train)
    fit_time = time.time() - t0
    print(f"[INFO] TabICL fit in {fit_time:.1f}s", flush=True)

    t0 = time.time()
    probs = clf.predict_proba(X_hold)[:, 1]
    predict_time = time.time() - t0
    print(f"[INFO] TabICL predict in {predict_time:.1f}s", flush=True)

    preds = (probs >= 0.5).astype(int)
    acc = float((preds == y_hold).mean())
    auc = _roc_auc(list(probs), list(y_hold))

    print(f"[RESULT] TabICLv2 holdout: accuracy={acc:.4f} roc_auc={auc:.4f}", flush=True)
    print(f"[REFERENCE] Part 22 LorentzNanoAttention (RDKit, seq_len=3): holdout auc=0.9270", flush=True)
    print(f"[REFERENCE] sklearn RandomForest (N=7803): holdout auc=0.9593 acc=0.8917", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "split_seed": split_seed,
                    "model": "TabICLv2 (soda-inria/tabicl, BSD-3-Clause, no license gate)",
                    "feature_source": "same 189 RDKit descriptors as Part 22, hyperboloid x_0 dropped",
                    "fit_seconds": fit_time, "predict_seconds": predict_time,
                    "note": "Part 36: research-only comparison, K-420 follow-up. TabPFN-3.5 "
                            "(Prior Labs) requires a non-commercial license + account/API-key "
                            "login, explicitly declined by partner -- TabICLv2 is the fully "
                            "open (code+weights, BSD-3-Clause, no gate) alternative found "
                            "instead, confirmed live via an unauthenticated HF download"},
        "part22_lorentz_reference": {"holdout_roc_auc": 0.9270},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "result": {"holdout_accuracy": acc, "holdout_roc_auc": auc},
    }
    out_path = Path(__file__).parent / "part36_tabicl_vs_lorentz_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
