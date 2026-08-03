import torch
import time
import argparse
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from core.aqua_injector import apply_aqua_attention

def simulate_softmax(q, k, v):
    """Simulate standard Softmax attention computation."""
    attn_weights = torch.matmul(q, k.transpose(-2, -1)) / (q.shape[-1] ** 0.5)
    attn_weights = torch.nn.functional.softmax(attn_weights, dim=-1)
    return torch.matmul(attn_weights, v)

def simulate_aqua(q, k, v):
    """Simulate AQUA O(1) attention computation."""
    class DummyLayer:
        pass
    layer = DummyLayer()
    out, _ = apply_aqua_attention(layer, q, k, v)
    return out

def run_benchmark(seq_len=8192, dim=128, heads=8, batch_size=1):
    print(f"\n--- Running Benchmark: Context={seq_len}, Dim={dim}, Heads={heads} ---")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    
    # Generate dummy QKV tensors
    q = torch.randn(batch_size, heads, seq_len, dim, device=device)
    k = torch.randn(batch_size, heads, seq_len, dim, device=device)
    v = torch.randn(batch_size, heads, seq_len, dim, device=device)
    
    # Warmup
    for _ in range(5):
        simulate_softmax(q, k, v)
        simulate_aqua(q, k, v)
        
    # Benchmark Softmax
    start = time.time()
    for _ in range(10):
        simulate_softmax(q, k, v)
    softmax_time = time.time() - start
    
    # Benchmark AQUA
    start = time.time()
    for _ in range(10):
        simulate_aqua(q, k, v)
    aqua_time = time.time() - start
    
    print(f"Softmax Time: {softmax_time:.4f}s")
    print(f"AQUA Time:    {aqua_time:.4f}s")
    
    if aqua_time > 0:
        print(f"Speedup:      {softmax_time / aqua_time:.2f}x")
        
if __name__ == "__main__":
    print("A.B.S.O.L.U.T.E. - AQUA vs Softmax Synthetic Benchmark")
    print("Testing theoretical compute overhead of denominator-free attention.")
    run_benchmark(seq_len=1024)
    run_benchmark(seq_len=4096)
    run_benchmark(seq_len=8192)
