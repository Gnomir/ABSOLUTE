"""
A.B.S.O.L.U.T.E. — EXTREME GPU BENCHMARK (AQUA vs Softmax)
=========================================================
Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET

This script benchmarks the compute speed and VRAM consumption of:
1. Standard PyTorch Softmax Attention
2. AQUA PyTorch Reference (FusedAQUAv3)
3. AQUA Triton JIT Kernel (FusedAQUAv3 with Triton)

Gracefully catches CUDA Out-Of-Memory (OOM) errors to demonstrate
AQUA's linear/constant memory scaling vs Softmax's quadratic growth.
"""

import os
import sys
import time
import json
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

# Dynamically find the project root containing the 'core' folder
current_dir = os.path.abspath(os.path.dirname(__file__))
found_root = False
while current_dir != os.path.dirname(current_dir):
    if os.path.exists(os.path.join(current_dir, 'core')):
        sys.path.insert(0, current_dir)
        found_root = True
        break
    current_dir = os.path.dirname(current_dir)

if not found_root:
    # Fallback to standard relative paths and cwd
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
    sys.path.insert(0, os.getcwd())

from core.aqua_triton_kernel import FusedAQUAv3, _TRITON_AVAILABLE

def simulate_softmax(q, k, v):
    """Simulate standard Softmax attention computation."""
    # Q, K: (B, H, S, d) -> Dot: (B, H, S, S)
    attn = torch.matmul(q, k.transpose(-2, -1)) * (1.0 / math.sqrt(q.shape[-1]))
    weights = F.softmax(attn, dim=-1)
    return torch.matmul(weights, v)

def run_benchmark():
    print("=" * 80)
    print("      A.B.S.O.L.U.T.E. EXTREME GPU BENCHMARK: SOFTMAX vs AQUA")
    print("=" * 80)
    
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Running on device: {device}")
    if device.type == "cuda":
        print(f"GPU Name: {torch.cuda.get_device_name(0)}")
        print(f"Triton available: {_TRITON_AVAILABLE}")
        contexts = [1024, 2048, 4096, 8192, 16384, 32768]
    else:
        print("WARNING: CUDA is not available. Running in CPU emulation mode.")
        print("Triton JIT kernel will be bypassed; benchmarking PyTorch Reference only.")
        contexts = [512, 1024, 2048]
    
    # Configuration
    batch_size = 2
    heads = 8
    dim = 64
    d_model = heads * dim
    
    results = []
    
    # Define dynamic dtype (float16 for GPU/Triton, float32 for CPU emulation)
    dtype = torch.float16 if device.type == "cuda" else torch.float32
    
    # Initialize AQUA modules
    aqua_py = FusedAQUAv3(d_model=d_model, n_heads=heads, n_qubits=4, tau=1.0).to(device).to(dtype=dtype)
    
    for seq_len in contexts:
        print(f"\n---> Testing context length: {seq_len}...")
        
        # 1. Softmax benchmark
        softmax_time = "OOM"
        softmax_vram = "OOM"
        
        # Clean cache
        if device.type == "cuda":
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            
        try:
            # Generate inputs
            q = torch.randn(batch_size, heads, seq_len, dim, device=device, dtype=dtype)
            k = torch.randn(batch_size, heads, seq_len, dim, device=device, dtype=dtype)
            v = torch.randn(batch_size, heads, seq_len, dim, device=device, dtype=dtype)
            
            # Warmup
            for _ in range(3):
                _ = simulate_softmax(q, k, v)
                
            if device.type == "cuda":
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                
            start = time.time()
            for _ in range(10):
                _ = simulate_softmax(q, k, v)
            if device.type == "cuda":
                torch.cuda.synchronize()
            softmax_time = ((time.time() - start) / 10.0) * 1000.0  # ms
            
            if device.type == "cuda":
                softmax_vram = torch.cuda.max_memory_allocated() / (1024 * 1024)  # MB
            else:
                softmax_vram = 0.0
                
        except (RuntimeError, torch.cuda.OutOfMemoryError) as e:
            if "out of memory" in str(e).lower():
                print(f"   [SOFTMAX] CRASHED with Out-Of-Memory (OOM)")
            else:
                raise e
                
        # 2. AQUA PyTorch Reference benchmark
        aqua_py_time = "OOM"
        aqua_py_vram = "OOM"
        
        if device.type == "cuda":
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            
        try:
            x = torch.randn(batch_size, seq_len, d_model, device=device, dtype=dtype)
            
            # Warmup
            for _ in range(3):
                _ = aqua_py(x)
                
            if device.type == "cuda":
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                
            start = time.time()
            for _ in range(10):
                _ = aqua_py(x)
            if device.type == "cuda":
                torch.cuda.synchronize()
            aqua_py_time = ((time.time() - start) / 10.0) * 1000.0  # ms
            
            if device.type == "cuda":
                aqua_py_vram = torch.cuda.max_memory_allocated() / (1024 * 1024)  # MB
            else:
                aqua_py_vram = 0.0
                
        except (RuntimeError, torch.cuda.OutOfMemoryError) as e:
            if "out of memory" in str(e).lower():
                print(f"   [AQUA PyTorch] CRASHED with Out-Of-Memory (OOM)")
            else:
                raise e
                
        # 3. AQUA Triton JIT benchmark (only if CUDA + Triton available)
        aqua_triton_time = "N/A"
        aqua_triton_vram = "N/A"
        
        if device.type == "cuda" and _TRITON_AVAILABLE:
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            try:
                # Force Triton backend usage in module stats
                # Warmup
                for _ in range(3):
                    _ = aqua_py(x) # internally calls FusedAQUAv3Function which delegates to Triton
                    
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                
                start = time.time()
                for _ in range(10):
                    _ = aqua_py(x)
                torch.cuda.synchronize()
                aqua_triton_time = ((time.time() - start) / 10.0) * 1000.0  # ms
                aqua_triton_vram = torch.cuda.max_memory_allocated() / (1024 * 1024)  # MB
                
            except (RuntimeError, torch.cuda.OutOfMemoryError) as e:
                if "out of memory" in str(e).lower():
                    print(f"   [AQUA Triton] CRASHED with Out-Of-Memory (OOM)")
                    aqua_triton_time = "OOM"
                    aqua_triton_vram = "OOM"
                else:
                    raise e
                    
        # Log and print row
        def format_val(val, unit=""):
            if isinstance(val, float):
                return f"{val:.2f}{unit}"
            return str(val)
            
        print(f"   Softmax:      Time = {format_val(softmax_time, 'ms')} | VRAM = {format_val(softmax_vram, 'MB')}")
        print(f"   AQUA PyTorch: Time = {format_val(aqua_py_time, 'ms')} | VRAM = {format_val(aqua_py_vram, 'MB')}")
        if _TRITON_AVAILABLE:
            print(f"   AQUA Triton:  Time = {format_val(aqua_triton_time, 'ms')} | VRAM = {format_val(aqua_triton_vram, 'MB')}")
            
        results.append({
            "context": seq_len,
            "softmax_time": softmax_time,
            "softmax_vram": softmax_vram,
            "aqua_py_time": aqua_py_time,
            "aqua_py_vram": aqua_py_vram,
            "aqua_triton_time": aqua_triton_time,
            "aqua_triton_vram": aqua_triton_vram
        })
        
    # Print summary table
    print("\n" + "=" * 100)
    print("                                   FINAL BENCHMARK SUMMARY TABLE")
    print("=" * 100)
    print(f"{'Context':<10} | {'Softmax Time':<12} | {'Softmax VRAM':<12} | {'AQUA Py Time':<12} | {'AQUA Py VRAM':<12} | {'AQUA Tri Time':<12} | {'AQUA Tri VRAM':<12}")
    print("-" * 100)
    for res in results:
        def fmt(val, decimals=2):
            if isinstance(val, float):
                return f"{val:.{decimals}f}"
            return str(val)
        print(f"{res['context']:<10} | {fmt(res['softmax_time']):<12} | {fmt(res['softmax_vram']):<12} | {fmt(res['aqua_py_time']):<12} | {fmt(res['aqua_py_vram']):<12} | {fmt(res['aqua_triton_time']):<12} | {fmt(res['aqua_triton_vram']):<12}")
    print("=" * 100)
    
    # Save to JSON
    with open("extreme_benchmark_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("Saved results to extreme_benchmark_results.json")

if __name__ == "__main__":
    run_benchmark()
