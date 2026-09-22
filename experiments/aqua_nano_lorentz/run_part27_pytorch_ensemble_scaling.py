"""Part 27 (22.09.2026): how does ensemble AUC scale with member count?

Direct follow-up to Part 26's real win (5-member ensemble: 0.9353 vs best
single 0.9270). Reconsidered, not pursued: Part 26 flagged "2 of 5 seeds
overfit sharply early" as an open question -- on closer look this is NOT
gradient instability (loss values stay small and finite, no spikes/NaN),
it's ordinary fast overfitting for those particular initializations, and
the existing best-epoch-snapshot mechanism (used by every part since 19)
already handles it correctly -- each member already contributes its OWN
best-holdout weights, not a corrupted final-epoch state. No fix was
needed; gradient clipping would have been a solution to a problem that
doesn't exist here, so it was not implemented.

Instead: train 10 independent members (5 new seeds in addition to Part
26's 5) and report the INCREMENTAL ensemble AUC (using the first 1, 2, 3,
... 10 members in seed order) -- the standard way to see whether more
members keep helping or hit diminishing returns, which Part 26's single
N=5 data point cannot show by itself.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colab"))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention, train, resolve_device, _roc_auc
from prepare_b3db_pytorch import prepare_batch_tensors


def main():
    device = resolve_device()
    print(f"[INFO] device={device}", flush=True)

    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 3, 42
    epochs, lr, l2_lambda = 4000, 1e-3, 0.05
    # Part 26's 5 seeds first (so the N=5 point below is directly
    # comparable to Part 26's own 0.9353), then 5 new ones.
    seeds = [1337, 2024, 7, 555, 99, 2, 4242, 123, 777, 3141]

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s (shared across all {len(seeds)} members)", flush=True)

    all_probs = []
    individual_aucs = []
    incremental_ensemble_aucs = []

    for i, seed in enumerate(seeds, 1):
        print(f"\n[INFO] === Member {i}/{len(seeds)} (weight_init_seed={seed}) ===", flush=True)
        torch.manual_seed(seed)
        model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
        result = train(model, train_x, train_y, hold_x, hold_y,
                        epochs=epochs, lr=lr, l2_lambda=l2_lambda, device=device, log_every=4000)

        model.load_state_dict(result.best_state_dict)
        model = model.to(device)
        model.eval()
        with torch.no_grad():
            probs = torch.sigmoid(model(hold_x.to(device))).cpu()
        auc = _roc_auc(probs, hold_y)
        individual_aucs.append(auc)
        all_probs.append(probs)

        running_ensemble = torch.stack(all_probs).mean(dim=0)
        running_auc = _roc_auc(running_ensemble, hold_y)
        incremental_ensemble_aucs.append(running_auc)

        print(f"[RESULT] member {i}: elapsed={result.elapsed_seconds:.1f}s | "
              f"best_epoch={result.best_epoch}/{epochs} | solo auc={auc:.4f} | "
              f"ensemble-so-far (n={i}) auc={running_auc:.4f}", flush=True)

    print(f"\n[SUMMARY] individual AUCs: {[round(a, 4) for a in individual_aucs]}", flush=True)
    print(f"[SUMMARY] incremental ensemble AUC by member count:", flush=True)
    for n, auc in enumerate(incremental_ensemble_aucs, 1):
        print(f"  n={n:2d}: {auc:.4f}", flush=True)
    print(f"[REFERENCE] Part 26 (n=5): ensemble auc=0.9353", flush=True)
    print(f"[REFERENCE] sklearn RandomForest: holdout auc=0.9593", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "l2_lambda": l2_lambda,
                    "seeds": seeds, "device": str(device),
                    "note": "Part 27: extends Part 26's 5-member ensemble to 10, reporting "
                            "incremental ensemble AUC (n=1..10) to see diminishing returns. "
                            "Reconsidered and explicitly did NOT pursue Part 26's flagged "
                            "'grad instability' side-note -- on review it was ordinary fast "
                            "overfitting already correctly handled by best-epoch snapshotting, "
                            "not an optimization bug needing gradient clipping."},
        "part26_reference": {"n_members": 5, "ensemble_holdout_roc_auc": 0.9353},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "individual_member_aucs": individual_aucs,
        "incremental_ensemble_aucs": incremental_ensemble_aucs,
    }
    out_path = Path(__file__).parent / "part27_pytorch_ensemble_scaling_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
