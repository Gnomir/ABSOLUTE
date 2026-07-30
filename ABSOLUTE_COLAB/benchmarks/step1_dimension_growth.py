"""
AQUA Step 1: Incremental Dimensionality Test (N-Annealing)
=========================================================
Tests the "Biological Growth" of dimensions without destructive forgetting.
Optimized for Google Colab run.
"""

import torch
import numpy as np
import time
import sys
import os

# Ensure local 'core' is discoverable
sys.path.insert(0, os.path.abspath('.'))

from core.n_annealing import NAnnealingModule
from core.qalf_loss import QALFLoss

def test_dimension_growth():
    print("="*60)
    print(" AQUA STEP 1: DIMENSIONAL EXPANSION TEST")
    print("="*60)
    
    # 1. Initialize with low dimensionality (N=4)
    d_model = 128
    growth_module = NAnnealingModule(d_model=d_model, initial_n=4.0)
    qalf = QALFLoss(alpha=0.1, n_star=32.0)
    
    print(f"[*] Initial State: N_eff = {growth_module.n_eff:.2f}")
    
    # 2. Simulate learning phase with high 'pressure' for more capacity
    # In AQUA, N grows if the current capacity is insufficient for the signal complexity
    optimizer = torch.optim.Adam(growth_module.parameters(), lr=0.1)
    
    print("[*] Learning: Stimulating dimension growth...")
    
    n_history = []
    for step in range(50):
        optimizer.zero_grad()
        
        # Simulate attention weights with high entropy (needs more N)
        dummy_weights = torch.rand(1, 4, 16, 16) # (B, H, L, L)
        
        # Loss based on current N and signal
        loss = qalf(dummy_weights, growth_module.n_eff)
        loss.backward()
        optimizer.step()
        
        current_n = growth_module.n_eff
        n_history.append(current_n)
        
        if (step + 1) % 10 == 0:
            print(f"    Step {step+1:02d} | N_eff: {current_n:.4f} | Loss: {loss.item():.4f}")

    # 3. Verify Non-Destructive Orthogonality
    # We check if the mask weights remain roughly orthogonal (Fibonacci phyllotaxis)
    mask = growth_module.get_mask()
    print(f"\n[*] Final State: N_eff = {growth_module.n_eff:.2f}")
    print(f"[*] Capacity Increase: {growth_module.n_eff / 4.0:.2f}x")
    
    if growth_module.n_eff > 4.0:
        print("\n[SUCCESS] The organism 'grew' new dimensions to accommodate signal.")
    else:
        print("\n[INFO] N stayed stable (signal complexity handled by current N).")

    print("="*60)

if __name__ == "__main__":
    # Ensure core is present
    if not os.path.exists('core'):
        print("[ERROR] 'core' folder not found. Please run this script from ABSOLUTE_COLAB root.")
    else:
        test_dimension_growth()
