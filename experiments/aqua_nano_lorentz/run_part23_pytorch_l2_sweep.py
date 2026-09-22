"""Part 23 (22.09.2026): l2_lambda sweep at the full N=6031/1508 B3DB scale
via the PyTorch/Adam port -- direct follow-up to Part 22's flagged honest
limit ("l2_lambda=0.05 carried over from Part 19/20's N=2000 tuning
without being re-tuned for this larger N"). Data is prepared ONCE and
reused across all three l2_lambda values (same train/holdout split, same
weight-init seed per run) so this is a clean, apples-to-apples comparison,
not three independent noisy draws.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colab"))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention, train, evaluate, resolve_device
from prepare_b3db_pytorch import prepare_batch_tensors


def main():
    device = resolve_device()
    print(f"[INFO] device={device}", flush=True)

    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 3, 42
    epochs, lr = 4500, 1e-3
    l2_values = [0.02, 0.05, 0.1]

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s "
          f"(train_x={tuple(train_x.shape)}, hold_x={tuple(hold_x.shape)})", flush=True)

    results = {}
    for l2_lambda in l2_values:
        print(f"\n[INFO] === l2_lambda={l2_lambda} ===", flush=True)
        torch.manual_seed(1337)
        model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
        result = train(model, train_x, train_y, hold_x, hold_y,
                        epochs=epochs, lr=lr, l2_lambda=l2_lambda, device=device, log_every=500)

        model.load_state_dict(result.best_state_dict)
        model = model.to(device)
        best_train = evaluate(model, train_x.to(device), train_y.to(device))
        best_hold = evaluate(model, hold_x.to(device), hold_y.to(device))

        print(f"[RESULT] l2={l2_lambda}: elapsed={result.elapsed_seconds:.1f}s | "
              f"best_epoch={result.best_epoch}/{epochs} | "
              f"train auc={best_train['roc_auc']:.4f} | holdout auc={best_hold['roc_auc']:.4f} "
              f"acc={best_hold['accuracy']:.4f}", flush=True)

        results[str(l2_lambda)] = {
            "elapsed_seconds": result.elapsed_seconds,
            "best_epoch": result.best_epoch,
            "best_epoch_train": best_train,
            "best_epoch_holdout": best_hold,
        }

    print("\n[SUMMARY]", flush=True)
    for l2_lambda in l2_values:
        r = results[str(l2_lambda)]
        print(f"  l2={l2_lambda:.2f}: holdout auc={r['best_epoch_holdout']['roc_auc']:.4f} "
              f"acc={r['best_epoch_holdout']['accuracy']:.4f} @ epoch {r['best_epoch']}", flush=True)
    print(f"  [REFERENCE] Part 22 (l2=0.05, 5000 epochs): holdout auc=0.9270 @ epoch 4063", flush=True)
    print(f"  [REFERENCE] sklearn RandomForest: holdout auc=0.9593", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "lr": lr,
                    "l2_values": l2_values, "device": str(device),
                    "note": "Part 23: l2_lambda sweep at Part 22's full N=6031/1508 scale -- "
                            "one shared data preparation reused across all three arms"},
        "part22_reference": {"l2_lambda": 0.05, "epochs": 5000, "holdout_roc_auc": 0.9270, "best_epoch": 4063},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "results": results,
    }
    out_path = Path(__file__).parent / "part23_pytorch_l2_sweep_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
