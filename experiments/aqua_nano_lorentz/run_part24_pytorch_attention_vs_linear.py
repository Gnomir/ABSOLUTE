"""Part 24 (22.09.2026): does Lorentz attention (seq_len=3) still beat the
degenerate linear case (seq_len=1) at the full N=6031/1508 B3DB scale?

Parts 17-19 (Rust Gauss-Seidel) answered this only at N=2000/500 and found
a marginal, early-stop-dependent edge for attention (Part 19: AUC 0.9002
attention vs ~0.884 linear at final epoch, closer once both are judged at
their own optimum). lib.rs's own docstring (prepare_b3db_multitoken.py)
proves attention is mathematically inert at seq_len=1 (softmax weight is
1.0 by construction, output = pure value projection) -- so seq_len=1 here
IS the "no attention" baseline, not a separate architecture. Now that
Part 22/23 confirmed the full-scale ceiling (~0.927) and ruled out
regularization as the bottleneck, this checks whether attention's
contribution holds, grows, or shrinks with more data -- direct extension
of the Part 18/19 question to the scale where it matters most.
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

    n_train, n_holdout, split_seed = 6031, 1508, 42
    epochs, lr, l2_lambda = 4500, 1e-3, 0.05

    arms = [("A_seq3_attention", 3), ("B_seq1_linear", 1)]
    results = {}

    for tag, seq_len in arms:
        print(f"\n[INFO] === {tag} (seq_len={seq_len}) ===", flush=True)
        t0 = time.time()
        train_x, train_y, hold_x, hold_y = prepare_batch_tensors(
            n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
            seq_len=seq_len, split_seed=split_seed)
        print(f"[INFO] Data ready in {time.time()-t0:.1f}s", flush=True)

        torch.manual_seed(1337)
        model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
        result = train(model, train_x, train_y, hold_x, hold_y,
                        epochs=epochs, lr=lr, l2_lambda=l2_lambda, device=device, log_every=500)

        model.load_state_dict(result.best_state_dict)
        model = model.to(device)
        best_train = evaluate(model, train_x.to(device), train_y.to(device))
        best_hold = evaluate(model, hold_x.to(device), hold_y.to(device))

        n_live_weights = sum(p.numel() for p in model.parameters())
        print(f"[RESULT] {tag}: elapsed={result.elapsed_seconds:.1f}s | "
              f"best_epoch={result.best_epoch}/{epochs} | live_weights={n_live_weights} | "
              f"train auc={best_train['roc_auc']:.4f} | holdout auc={best_hold['roc_auc']:.4f} "
              f"acc={best_hold['accuracy']:.4f}", flush=True)

        results[tag] = {
            "seq_len": seq_len, "elapsed_seconds": result.elapsed_seconds,
            "best_epoch": result.best_epoch, "live_weights": n_live_weights,
            "best_epoch_train": best_train, "best_epoch_holdout": best_hold,
        }

    a, b = results["A_seq3_attention"], results["B_seq1_linear"]
    print(f"\n[VERDICT] N=6031: attention AUC {a['best_epoch_holdout']['roc_auc']:.4f} vs "
          f"linear AUC {b['best_epoch_holdout']['roc_auc']:.4f} -> "
          f"{'ATTENTION WINS' if a['best_epoch_holdout']['roc_auc'] > b['best_epoch_holdout']['roc_auc'] else 'LINEAR WINS OR TIE'}",
          flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "split_seed": split_seed,
                    "epochs": epochs, "lr": lr, "l2_lambda": l2_lambda, "device": str(device),
                    "note": "Part 24: attention (seq_len=3) vs linear (seq_len=1) at the "
                            "full N=6031/1508 scale -- extends Part 18/19's N=2000 comparison"},
        "part19_n2000_reference": {"A_seq3_attention": {"holdout_roc_auc": 0.9002},
                                     "B_seq1_linear": {"holdout_roc_auc": 0.8841}},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "results": results,
    }
    out_path = Path(__file__).parent / "part24_pytorch_attention_vs_linear_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
