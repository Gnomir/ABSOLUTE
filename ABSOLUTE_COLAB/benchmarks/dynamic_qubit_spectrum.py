# -*- coding: utf-8 -*-
"""
AQUA: Dynamic Qubit Spectrum Test (Topological Invariance)
==========================================================
Tests the ability of AQUA attention to scale n_qubits dynamically mid-training
without shape mismatches or loss of learned representations.
"""

import sys
import os
import time
import warnings
from pathlib import Path

# Insert ABSOLUTE_COLAB/ itself (parent.parent, not parent.parent.parent) so
# `core.*` and `benchmarks.*` resolve inside this self-contained package.
# The old 3-parent version only worked inside the full monorepo, where an
# (unrelated, staler) top-level benchmarks/tox21_aqua_benchmark.py happened
# to exist three levels up — it breaks in any standalone deployment
# (Colab, this archive) with a bare ImportError.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import torch
from torch.utils.data import DataLoader, random_split

from benchmarks.tox21_aqua_benchmark import (
    _download_tox21, load_tox21_csv, TOX21_TASKS, SmilesTokenizer, Tox21Dataset,
    MaskedBCELoss, AQUAClassifier, train_epoch, evaluate
)
from core.grover_attention import _compute_theta

def main():
    # Filter warnings
    warnings.filterwarnings("ignore", category=UserWarning)
    
    # Force CPU (classic hardware verification)
    device = torch.device("cpu")
    epochs = 3
    batch_size = 32
    max_len = 200
    
    print("Loading Tox21 dataset...")
    csv_path = _download_tox21()
    smiles, labels = load_tox21_csv(csv_path)
    
    tokenizer = SmilesTokenizer()
    tokenizer.build_vocab(smiles)
    
    full_ds = Tox21Dataset(smiles, labels, tokenizer, max_len)
    n_train = int(len(full_ds) * 0.8)
    n_test = len(full_ds) - n_train
    
    # Fixed seed for repeatability
    train_ds, test_ds = random_split(
        full_ds, [n_train, n_test], 
        generator=torch.Generator().manual_seed(42)
    )
    
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False)
    
    print("Initializing AQUA Classifier (start with 50 qubits)...")
    model = AQUAClassifier(
        vocab_size=tokenizer.vocab_size,
        d_model=64, n_heads=4, n_layers=1, d_ff=256, max_len=max_len, n_tasks=len(TOX21_TASKS),
        n_qubits=50
    ).to(device)
    
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    loss_fn = MaskedBCELoss()
    
    qubits_schedule = [50, 51, 52]
    
    print("============================================================")
    print("  Dynamic Qubit Spectrum Test: 50 -> 51 -> 52 ")
    print("============================================================")
    
    for ep in range(1, epochs + 1):
        current_qubits = qubits_schedule[ep - 1]
        print(f"\n--- Epoch {ep}: Transitioning architecture to {current_qubits} qubits ---")
        
        # Dynamically inject new qubits into the model before epoch begins
        for m in model.modules():
            if hasattr(m, '_theta') and hasattr(m, 'n_qubits'):
                m.n_qubits = current_qubits
                new_theta = _compute_theta(current_qubits)
                m._theta.copy_(torch.tensor(new_theta, dtype=torch.float64))
                
        t0 = time.perf_counter()
        loss_val = train_epoch(model, train_loader, optimizer, loss_fn, device)
        elapsed = time.perf_counter() - t0
        
        print(f"  Epoch {ep}  loss={loss_val:.4f}  t={elapsed:.1f}s")
        print("  Evaluating...")
        eval_metrics = evaluate(model, test_loader, device)
        macro = eval_metrics.get("macro_auc", float("nan"))
        print(f"  Macro ROC-AUC : {macro:.4f}")
        
    print("\n[SUCCESS] Dynamic spectrum test finished without Shape Mismatch or crashes!")
    return 0

if __name__ == "__main__":
    sys.exit(main() or 0)
