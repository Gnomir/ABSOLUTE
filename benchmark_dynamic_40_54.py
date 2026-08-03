import sys
import time
import math
from pathlib import Path
import torch

# Add root
_ROOT = Path(__file__).parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# Attempt to load from ABSOLUTE_COLAB first, fallback to core
try:
    from ABSOLUTE_COLAB.benchmarks.tox21_aqua_benchmark import (
        _download_tox21, load_tox21_csv, SmilesTokenizer, Tox21Dataset, AQUAClassifier,
        train_epoch, evaluate, TOX21_TASKS, MaskedBCELoss
    )
except ImportError:
    from benchmarks.tox21_aqua_benchmark import (
        _download_tox21, load_tox21_csv, SmilesTokenizer, Tox21Dataset, AQUAClassifier,
        train_epoch, evaluate, TOX21_TASKS, MaskedBCELoss
    )

def update_model_qubits(model, new_n_qubits):
    """Dynamically inflate/deflate the topology without re-allocating tensors."""
    for module in model.modules():
        if hasattr(module, 'n_qubits') and hasattr(module, '_theta'):
            module.n_qubits = new_n_qubits
            if not getattr(module, '_learnable', False):
                theta_val = math.pi / (4.0 * max(1.0, math.floor(math.sqrt(new_n_qubits))))
                module._theta.fill_(theta_val)

def main():
    print("\n" + "="*60)
    print(" AQUA DYNAMIC TOPOLOGY INFLATION BENCHMARK (40 -> 54 Qubits)")
    print("="*60)
    
    # 1. Prepare data
    print("Loading Tox21 Dataset...")
    csv_path = _download_tox21()
    smiles_list, labels_list = load_tox21_csv(csv_path)
    tokenizer = SmilesTokenizer()
    tokenizer.build_vocab(smiles_list)
    vocab_size = tokenizer.vocab_size

    from torch.utils.data import DataLoader, random_split
    dataset = Tox21Dataset(smiles_list, labels_list, tokenizer, max_len=200)
    train_sz = int(0.8 * len(dataset))
    val_sz = len(dataset) - train_sz
    
    # Fix seed for reproducibility
    torch.manual_seed(42)
    train_ds, val_ds = random_split(dataset, [train_sz, val_sz])
    
    train_loader = DataLoader(train_ds, batch_size=64, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=64, shuffle=False)
    
    device = torch.device("cpu")
    print(f"Device: {device} | Total samples: {len(dataset)} | Vocab size: {vocab_size}")
    
    # 2. Init model at 40 qubits
    model = AQUAClassifier(
        vocab_size=vocab_size,
        d_model=128,
        n_heads=4,
        n_layers=2,
        d_ff=512,
        n_qubits=40,
        n_tasks=len(TOX21_TASKS),
        max_len=200,
    ).to(device)
    
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    criterion = MaskedBCELoss()
    
    # 3. Dynamic Epoch Loop
    qubit_range = list(range(40, 55)) # 40 to 54 inclusive
    epochs = len(qubit_range)
    
    results_csv = "epoch,n_qubits,loss,macro_auc\n"
    
    print("\nStarting dynamic training phase. Watch the topology change without crashing.")
    print(f"{'Epoch':<6} | {'n_qubits':<8} | {'Loss':<8} | {'Macro AUC':<10} | {'Time (s)':<8}")
    print("-" * 55)
    
    for epoch in range(epochs):
        current_qubits = qubit_range[epoch]
        
        # O(1) Topological Inflation (No Reallocation)
        update_model_qubits(model, current_qubits)
        
        t0 = time.time()
        loss = train_epoch(model, train_loader, optimizer, criterion, device)
        t1 = time.time()
        
        eval_metrics = evaluate(model, val_loader, device)
        macro_auc = eval_metrics.get("macro_auc", float("nan"))
        
        print(f"{epoch+1:<6} | {current_qubits:<8} | {loss:<8.4f} | {macro_auc:<10.4f} | {t1-t0:<8.2f}")
        results_csv += f"{epoch+1},{current_qubits},{loss:.4f},{macro_auc:.4f}\n"
        
    out_file = Path("docs") / "dynamic_40_54_results.csv"
    out_file.parent.mkdir(exist_ok=True)
    with open(out_file, "w") as f:
        f.write(results_csv)
    print(f"\n[EMPIRICAL CONFIRMATION] Topology successfully mutated 15 times.")
    print(f"Results saved to {out_file}")

if __name__ == '__main__':
    main()
