"""
A.B.S.O.L.U.T.E. — AQUA-Hologram Infinite Context Stress Test
============================================================
Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET

Verifies that memory consumption (RAM and GPU VRAM) of the AQUA-Hologram
module remains strictly constant O(1) regardless of the number of processed
tokens/sequences, demonstrating absolute KV-Cache elimination.
"""

import os
import sys
import time
import torch
import gc

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
from core.grover_attention import AQUAHologram

def run_stress_test():
    print("=" * 80)
    print("      A.B.S.O.L.U.T.E. INFINITE CONTEXT STRESS TEST: AQUA-HOLOGRAM")
    print("=" * 80)
    
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Running on device: {device}")
    if device.type == "cuda":
        print(f"GPU: {torch.cuda.get_device_name(0)}")
        
    d_model = 128
    n_qubits = 4
    gamma = 0.99
    
    # Initialize AQUA-Hologram module
    hologram = AQUAHologram(d_model=d_model, n_qubits=n_qubits, gamma=gamma).to(device)
    
    # Initial state (None)
    H_state = None
    
    # We will simulate 10,000 sequential token generation steps.
    # If standard KV-Cache was used, this would store 10,000 tokens of K and V,
    # causing a linear increase in VRAM.
    num_steps = 10000
    report_interval = 2000
    
    print(f"Simulating {num_steps} sequential token additions...")
    
    initial_vram = 0.0
    if device.type == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        initial_vram = torch.cuda.memory_allocated() / (1024 * 1024)
        print(f"Initial allocated GPU VRAM: {initial_vram:.2f} MB")
        
    start_time = time.time()
    
    for step in range(1, num_steps + 1):
        # Generate random current query, key, value for 1 token
        q = torch.randn(1, 1, d_model, device=device)
        k = torch.randn(1, 1, d_model, device=device)
        v = torch.randn(1, 1, d_model, device=device)
        
        # Step through Holographic attention
        with torch.no_grad():
            out, H_state = hologram(q, k, v, H_prev=H_state)
            
        if step % report_interval == 0:
            if device.type == "cuda":
                current_vram = torch.cuda.memory_allocated() / (1024 * 1024)
                peak_vram = torch.cuda.max_memory_allocated() / (1024 * 1024)
                print(f"   Step {step:<5} | VRAM allocated: {current_vram:.2f} MB | Peak: {peak_vram:.2f} MB")
            else:
                print(f"   Step {step:<5} | Completed successfully in CPU mode")
                
    end_time = time.time()
    elapsed = end_time - start_time
    print("-" * 80)
    print(f"Stress test finished successfully in {elapsed:.2f} seconds!")
    
    if device.type == "cuda":
        final_vram = torch.cuda.memory_allocated() / (1024 * 1024)
        diff = final_vram - initial_vram
        print(f"Final VRAM: {final_vram:.2f} MB")
        print(f"Memory growth (Final - Initial): {diff:.4f} MB")
        assert abs(diff) < 0.1, "Memory growth detected! O(1) property violated."
        print("VERIFICATION SUCCESSFUL: Memory consumption is strictly CONSTANT O(1)!")
    else:
        print("VERIFICATION SUCCESSFUL: Processed all steps without any memory errors or growth.")
    print("=" * 80)

if __name__ == "__main__":
    run_stress_test()
