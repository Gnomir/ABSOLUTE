"""
AQUA-3 Triton Kernel Performance Profiler
==========================================
Benchmarks Triton Fused Grover Attention vs PyTorch Reference vs Softmax Baseline.
Measures forward + backward time and peak HBM memory consumption at various sequence lengths.

Usage:
    python benchmarks/profile_triton_attention.py
"""

import math
import sys
import time
from pathlib import Path
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.aqua_triton_kernel import FusedAQUAv3

# Force CUDA
if not torch.cuda.is_available():
    print("WARNING: CUDA is not available. Running on CPU (Triton will fall back to PyTorch).")
    device = torch.device("cpu")
else:
    device = torch.device("cuda")

# Standard Softmax Attention module for fair comparison
class SoftmaxAttention(nn.Module):
    def __init__(self, d_model, n_heads):
        super().__init__()
        self.d_model = d_model
        self.n_heads = n_heads
        self.q_proj = nn.Linear(d_model, d_model, bias=False)
        self.k_proj = nn.Linear(d_model, d_model, bias=False)
        self.v_proj = nn.Linear(d_model, d_model, bias=False)
        self.out_proj = nn.Linear(d_model, d_model, bias=False)

    def forward(self, x):
        B, S, D = x.shape
        H = self.n_heads
        d_head = D // H
        
        Q = self.q_proj(x).view(B, S, H, d_head).transpose(1, 2)
        K = self.k_proj(x).view(B, S, H, d_head).transpose(1, 2)
        V = self.v_proj(x).view(B, S, H, d_head).transpose(1, 2)
        
        # Native PyTorch SDPA (uses FlashAttention on GPU)
        out = F.scaled_dot_product_attention(Q, K, V, is_causal=False)
        
        out = out.transpose(1, 2).contiguous().view(B, S, D)
        return self.out_proj(out)


def profile_module(model, x, steps=50):
    # Warmup
    for _ in range(5):
        out = model(x)
        out.sum().backward()
        model.zero_grad()
        if x.grad is not None:
            x.grad.zero_()
            
    if device.type == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        
    t0 = time.perf_counter()
    for _ in range(steps):
        model.zero_grad()
        if x.grad is not None:
            x.grad.zero_()
        out = model(x)
        loss = out.sum()
        loss.backward()
    elapsed_ms = (time.perf_counter() - t0) * 1000 / steps
    
    if device.type == "cuda":
        peak_mem = torch.cuda.max_memory_allocated() / 1024 / 1024
    else:
        peak_mem = 0.0
        
    return elapsed_ms, peak_mem


def main():
    batch = 32
    d_model = 128
    n_heads = 4
    n_qubits = 16
    tau = 1.0
    steps = 50
    
    seq_lens = [128, 256, 512, 1024, 2048]
    
    print("====================================================================")
    # Print GPU info if available
    if device.type == "cuda":
        print(f"  AQUA-3 TRITON PERFORMANCE PROFILER | GPU: {torch.cuda.get_device_name(0)}")
    else:
        print("  AQUA-3 TRITON PERFORMANCE PROFILER (CPU Fallback Mode)")
    print(f"  Batch={batch} | d_model={d_model} | heads={n_heads} | steps={steps}")
    print("====================================================================")
    
    print(f"\n  {'seq_len':<8} | {'Softmax (FA)':<18} | {'AQUA PyTorch':<18} | {'AQUA Triton':<18}")
    print(f"  {'-'*75}")
    
    for seq in seq_lens:
        x = torch.randn(batch, seq, d_model, device=device, requires_grad=True)
        
        # Softmax
        try:
            softmax_model = SoftmaxAttention(d_model, n_heads).to(device)
            s_time, s_mem = profile_module(softmax_model, x, steps)
            s_str = f"{s_time:.1f}ms/{s_mem:.0f}M"
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                torch.cuda.empty_cache()
                s_str = "OOM"
            else:
                s_str = f"ERR: {type(e).__name__}"
        except Exception as e:
            s_str = f"ERR: {type(e).__name__}"
        
        # AQUA PyTorch (fallback by disabling Triton temporarily)
        try:
            import core.aqua_triton_kernel as atk
            atk._TRITON_AVAILABLE = False
            aqua_py_model = FusedAQUAv3(d_model, n_heads, n_qubits, tau).to(device)
            py_time, py_mem = profile_module(aqua_py_model, x, steps)
            py_str = f"{py_time:.1f}ms/{py_mem:.0f}M"
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                torch.cuda.empty_cache()
                py_str = "OOM"
            else:
                py_str = f"ERR: {type(e).__name__}"
        except Exception as e:
            py_str = f"ERR: {type(e).__name__}"
            
        # AQUA Triton (enable Triton JIT if package imported)
        try:
            import core.aqua_triton_kernel as atk
            try:
                import triton
                atk._TRITON_AVAILABLE = True
            except ImportError:
                atk._TRITON_AVAILABLE = False
                
            aqua_triton_model = FusedAQUAv3(d_model, n_heads, n_qubits, tau).to(device)
            tr_time, tr_mem = profile_module(aqua_triton_model, x, steps)
            tr_str = f"{tr_time:.1f}ms/{tr_mem:.0f}M"
        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                torch.cuda.empty_cache()
                tr_str = "OOM"
            else:
                tr_str = f"ERR: {type(e).__name__}"
        except Exception as e:
            tr_str = f"ERR: {type(e).__name__}"
        
        print(f"  {seq:<8} | {s_str:<18} | {py_str:<18} | {tr_str:<18}")

if __name__ == "__main__":
    main()

