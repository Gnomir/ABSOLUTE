"""Part 26 (22.09.2026): does ensembling close some of the gap against the
sklearn RandomForest reference?

Honest framing check: the sklearn baseline throughout this project
(Parts 11/14/15/22/23/24, ~0.9593 holdout AUC) is itself an ensemble of
many trees -- comparing it against ONE 12,353-parameter nano-model
(Part 22: 0.9270) is not fully apples-to-apples. This trains N independent
nano-models (same architecture, same data split, DIFFERENT weight-init
seeds) and averages their predicted probabilities -- the standard, cheap
variance-reduction technique bagging/RF itself relies on -- to test
whether the gap narrows once this model class is also given the benefit
of ensembling, honestly measured rather than assumed.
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
    seeds = [1337, 2024, 7, 555, 99]

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s (shared across all {len(seeds)} members)", flush=True)

    all_probs = []  # each: (n_holdout, 1) sigmoid probabilities
    individual_aucs = []

    for i, seed in enumerate(seeds, 1):
        print(f"\n[INFO] === Member {i}/{len(seeds)} (weight_init_seed={seed}) ===", flush=True)
        torch.manual_seed(seed)
        model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
        result = train(model, train_x, train_y, hold_x, hold_y,
                        epochs=epochs, lr=lr, l2_lambda=l2_lambda, device=device, log_every=2000)

        model.load_state_dict(result.best_state_dict)
        model = model.to(device)
        model.eval()
        with torch.no_grad():
            probs = torch.sigmoid(model(hold_x.to(device))).cpu()
        auc = _roc_auc(probs, hold_y)
        individual_aucs.append(auc)
        all_probs.append(probs)
        print(f"[RESULT] member {i}: elapsed={result.elapsed_seconds:.1f}s | "
              f"best_epoch={result.best_epoch}/{epochs} | holdout auc={auc:.4f}", flush=True)

    ensemble_probs = torch.stack(all_probs).mean(dim=0)
    ensemble_auc = _roc_auc(ensemble_probs, hold_y)
    ensemble_acc = ((ensemble_probs >= 0.5).float() == hold_y).float().mean().item()

    mean_individual = sum(individual_aucs) / len(individual_aucs)
    print(f"\n[SUMMARY] individual AUCs: {[round(a, 4) for a in individual_aucs]}")
    print(f"[SUMMARY] mean individual AUC: {mean_individual:.4f}")
    print(f"[SUMMARY] ENSEMBLE ({len(seeds)} members, averaged probabilities) AUC: {ensemble_auc:.4f} "
          f"acc={ensemble_acc:.4f}", flush=True)
    print(f"[REFERENCE] Part 22 single model: holdout auc=0.9270", flush=True)
    print(f"[REFERENCE] sklearn RandomForest (many trees): holdout auc=0.9593", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "l2_lambda": l2_lambda,
                    "seeds": seeds, "device": str(device),
                    "note": "Part 26: ensemble of independently-weight-initialized nano-models "
                            "(same architecture/data as Part 22), averaged holdout probabilities"},
        "part22_single_model_reference": {"holdout_roc_auc": 0.9270},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "individual_member_aucs": individual_aucs,
        "mean_individual_auc": mean_individual,
        "ensemble_holdout_roc_auc": ensemble_auc,
        "ensemble_holdout_accuracy": ensemble_acc,
    }
    out_path = Path(__file__).parent / "part26_pytorch_ensemble_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
