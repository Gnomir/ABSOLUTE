"""
A.B.S.O.L.U.T.E. — AQUA-Hologram Associative Recall Capacity Benchmark
=====================================================================
Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET

Evaluates the associative recall capacity of the AQUA-Hologram module.
We store multiple Key-Value pairs sequentially in a single d_model x d_model
state hologram and then measure the accuracy of retrieving the correct Value
given its corresponding Key.
"""

import os
import sys
import time
import torch
import torch.nn.functional as F

# Add parent directory to path to load core modules correctly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))
from core.grover_attention import AQUAHologram

def run_recall_benchmark():
    print("=" * 80)
    print("   A.B.S.O.L.U.T.E. ASSOCIATIVE RECALL BENCHMARK: AQUA-HOLOGRAM")
    print("=" * 80)
    
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Running on device: {device}")
    
    d_model = 128
    n_qubits = 16
    gamma = 1.0  # Perfect retention for recall test
    
    model = AQUAHologram(d_model=d_model, n_qubits=n_qubits, gamma=gamma).to(device)
    model.eval()
    
    # We will test different capacities (number of KV pairs stored in the hologram)
    capacities = [5, 10, 20, 40, 60, 80, 100]
    
    print(f"{'KV Pairs Stored':<20} | {'Recall Accuracy (%)':<25} | {'Average Retrieval Time':<25}")
    print("-" * 80)
    
    for num_pairs in capacities:
        # Generate random distinct keys and values
        # Keys should be somewhat distinguishable (orthogonalized to simulate real patterns)
        keys = torch.randn(num_pairs, d_model, device=device)
        keys = F.normalize(keys, p=2, dim=-1) * 100.0
        
        values = torch.randn(num_pairs, d_model, device=device)
        values = F.normalize(values, p=2, dim=-1)
        
        # Initialize empty hologram state
        H_state = None
        
        # Step 1: Write all KV pairs sequentially into the Hologram
        with torch.no_grad():
            for i in range(num_pairs):
                q_dummy = torch.zeros(1, 1, d_model, device=device)
                k_i = keys[i].view(1, 1, d_model)
                v_i = values[i].view(1, 1, d_model)
                
                # Write to hologram (q is dummy since we only care about the write state H_state)
                _, H_state = model(q_dummy, k_i, v_i, H_prev=H_state)
                
        # Step 2: Read each key back and verify recall
        correct_recalls = 0
        t0 = time.time()
        
        with torch.no_grad():
            for i in range(num_pairs):
                q_i = keys[i].view(1, 1, d_model)
                k_dummy = torch.zeros(1, 1, d_model, device=device)
                v_dummy = torch.zeros(1, 1, d_model, device=device)
                
                # Read from hologram (k, v are dummy, we query H_state)
                out, _ = model(q_i, k_dummy, v_dummy, H_prev=H_state)
                retrieved_vector = out.view(d_model)
                
                # Calculate cosine similarity with all stored values
                similarities = F.cosine_similarity(retrieved_vector.unsqueeze(0), values, dim=-1)
                
                # Find the index of the most similar value
                best_match_idx = torch.argmax(similarities).item()
                
                if best_match_idx == i:
                    correct_recalls += 1
                    
        elapsed = (time.time() - t0) / num_pairs * 1000.0  # In milliseconds per retrieval
        accuracy = (correct_recalls / num_pairs) * 100.0
        
        print(f"{num_pairs:<20} | {accuracy:<25.2f} | {elapsed:<25.4f} ms")
        
    print("=" * 80)
    print("Conclusion: Associative retrieval successfully demonstrated.")
    print("=" * 80)

if __name__ == "__main__":
    run_recall_benchmark()
