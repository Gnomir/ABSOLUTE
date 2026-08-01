"""
Train and checkpoint a real AQUAClassifier on Tox21 for production inference.

Reuses the exact model/data pipeline already benchmarked in
benchmarks/tox21_aqua_benchmark.py (AQUAClassifier = GroverMultiHeadAttention
transformer, cos²(2εθ) instead of Softmax) — this script does not redefine
the architecture, it only trains one instance of it and persists the result
so core/aqua_toxicity_predictor.py can load it for real-time inference
instead of re-training on every request.

Usage:
    python scripts/train_aqua_toxicity_model.py
    python scripts/train_aqua_toxicity_model.py --epochs 12 --d-model 96
"""
import argparse
import sys
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader, random_split

_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from benchmarks.tox21_aqua_benchmark import (  # noqa: E402
    TOX21_TASKS, SmilesTokenizer, Tox21Dataset, MaskedBCELoss,
    AQUAClassifier, load_tox21_csv, train_epoch, evaluate, _download_tox21,
)

_CHECKPOINT_PATH = _ROOT / "core" / "checkpoints" / "aqua_tox21_classifier.pt"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--d-model", type=int, default=64)
    parser.add_argument("--n-heads", type=int, default=4)
    parser.add_argument("--n-layers", type=int, default=2)
    parser.add_argument("--d-ff", type=int, default=256)
    parser.add_argument("--max-len", type=int, default=150)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--n-qubits", type=int, default=4)
    parser.add_argument("--train-frac", type=float, default=0.85)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = torch.device("cpu")

    print("Loading Tox21 dataset...")
    csv_path = _download_tox21()
    smiles, labels = load_tox21_csv(csv_path)
    print(f"  {len(smiles)} molecules, {len(TOX21_TASKS)} tasks")

    tokenizer = SmilesTokenizer()
    tokenizer.build_vocab(smiles)
    print(f"  Vocabulary: {tokenizer.vocab_size} tokens")

    full_ds = Tox21Dataset(smiles, labels, tokenizer, args.max_len)
    n_train = int(len(full_ds) * args.train_frac)
    n_test = len(full_ds) - n_train
    train_ds, test_ds = random_split(
        full_ds, [n_train, n_test],
        generator=torch.Generator().manual_seed(args.seed),
    )
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size, shuffle=False, num_workers=0)
    print(f"  Train: {n_train}  |  Test (held-out): {n_test}")

    model_config = dict(
        vocab_size=tokenizer.vocab_size,
        d_model=args.d_model, n_heads=args.n_heads, n_layers=args.n_layers,
        d_ff=args.d_ff, max_len=args.max_len, n_tasks=len(TOX21_TASKS),
        n_qubits=args.n_qubits,
    )
    model = AQUAClassifier(**model_config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    loss_fn = MaskedBCELoss()

    print(f"\nTraining AQUAClassifier ({model.count_params():,} params) for {args.epochs} epochs...")
    for ep in range(1, args.epochs + 1):
        t0 = time.perf_counter()
        loss_val = train_epoch(model, train_loader, optimizer, loss_fn, device)
        scheduler.step()
        print(f"  Epoch {ep:>2}/{args.epochs}  loss={loss_val:.4f}  t={time.perf_counter() - t0:.1f}s")

    print("\nEvaluating on held-out test split...")
    metrics = evaluate(model, test_loader, device)
    print(f"  Macro ROC-AUC: {metrics['macro_auc']:.4f} ({metrics['valid_tasks']}/{len(TOX21_TASKS)} tasks)")
    for task in TOX21_TASKS:
        print(f"    {task:>15}: {metrics.get(f'task_{task}_auc', float('nan')):.4f}")

    _CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "model_state_dict": model.state_dict(),
        "model_config": model_config,
        "tokenizer_vocab": tokenizer._tok2id,
        "max_len": args.max_len,
        "tasks": TOX21_TASKS,
        "metrics": metrics,
        "n_train": n_train,
        "n_test": n_test,
        "dataset": "Tox21 (MoleculeNet, deepchemdata.s3-us-west-1.amazonaws.com)",
    }, _CHECKPOINT_PATH)
    print(f"\nCheckpoint saved: {_CHECKPOINT_PATH}")


if __name__ == "__main__":
    main()
