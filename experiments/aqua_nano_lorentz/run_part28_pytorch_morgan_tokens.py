"""Part 28 (22.09.2026): does swapping the feature SOURCE (RDKit
physicochemical descriptors -> Morgan fingerprint bits) close any of the
gap against the sklearn RandomForest reference, which is itself trained
on the full 2048-bit Morgan fingerprint?

Direct, bounded follow-up to Part 22-27's finding that regularization and
ensembling are both exhausted at the RDKit-descriptor ceiling (~0.927
single model, ~0.935 ensembled). Same architecture, same N=6031/1508
split, same hyperparameters as Part 22 -- only the input feature source
changes (colab/prepare_b3db_morgan.py, first 189 of 2048 Morgan bits,
honest limitation stated in that module's docstring).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "colab"))
sys.path.insert(0, str(Path(__file__).parent))

import torch

from aqua_lorentz_pytorch import LorentzNanoAttention, train, evaluate, resolve_device
from prepare_b3db_morgan import prepare_batch_tensors_morgan


def main():
    device = resolve_device()
    print(f"[INFO] device={device}", flush=True)

    torch.manual_seed(1337)
    n_train, n_holdout, seq_len, split_seed = 6031, 1508, 3, 42
    epochs, lr, l2_lambda = 4000, 1e-3, 0.05

    t0 = time.time()
    train_x, train_y, hold_x, hold_y = prepare_batch_tensors_morgan(
        n_train=n_train, n_holdout=n_holdout, scan_limit=7807,
        seq_len=seq_len, split_seed=split_seed)
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s "
          f"(train_x={tuple(train_x.shape)}, hold_x={tuple(hold_x.shape)})", flush=True)

    model = LorentzNanoAttention(seq_len=seq_len, num_labels=1)
    result = train(model, train_x, train_y, hold_x, hold_y,
                    epochs=epochs, lr=lr, l2_lambda=l2_lambda, device=device, log_every=500)

    model.load_state_dict(result.best_state_dict)
    model = model.to(device)
    best_train = evaluate(model, train_x.to(device), train_y.to(device))
    best_hold = evaluate(model, hold_x.to(device), hold_y.to(device))

    print(f"[RESULT] elapsed={result.elapsed_seconds:.1f}s | best_epoch={result.best_epoch}/{epochs}", flush=True)
    print(f"[RESULT] Morgan-bit tokens: train auc={best_train['roc_auc']:.4f} | "
          f"holdout auc={best_hold['roc_auc']:.4f} acc={best_hold['accuracy']:.4f}", flush=True)
    print(f"[REFERENCE] Part 22 (RDKit descriptors, same split/hparams): holdout auc=0.9270", flush=True)
    print(f"[REFERENCE] sklearn RandomForest (full 2048-bit Morgan): holdout auc=0.9593", flush=True)

    out = {
        "config": {"n_train": n_train, "n_holdout": n_holdout, "seq_len": seq_len,
                    "split_seed": split_seed, "epochs": epochs, "l2_lambda": l2_lambda,
                    "device": str(device), "feature_source": "morgan_bits_first_189_of_2048",
                    "note": "Part 28: same architecture/hparams as Part 22, only the feature "
                            "source changed (RDKit descriptors -> Morgan fingerprint bits)"},
        "part22_rdkit_descriptor_reference": {"holdout_roc_auc": 0.9270},
        "sklearn_reference": {"roc_auc": 0.9593, "accuracy": 0.8917},
        "result": {
            "elapsed_seconds": result.elapsed_seconds, "best_epoch": result.best_epoch,
            "best_epoch_train": best_train, "best_epoch_holdout": best_hold,
        },
    }
    out_path = Path(__file__).parent / "part28_pytorch_morgan_tokens_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
