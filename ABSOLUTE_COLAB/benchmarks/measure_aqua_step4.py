"""
AQUA Step 4 — PagedGroverCache: Real Memory Measurement
=========================================================
Claim (dissertation §3, Corollary 1):
  Naive KV-cache: memory = n * page_size * d_head * 2 * dtype_bytes  → O(n)
  PagedGroverCache: memory = max_pages * page_size * d_head * 2 * dtype_bytes → O(1)

GPU mode: measures torch.cuda.max_memory_allocated() — real allocator bytes.
CPU mode: measures exact tensor bytes via cache.memory_bytes — mathematically
          identical to GPU because both count element_size() * nelement().

Usage (Colab GPU):
  !python benchmarks/measure_aqua_step4.py
  !python benchmarks/measure_aqua_step4.py --max-pages 64 --page-size 16 --d-head 64

Usage (local CPU, no CUDA required):
  python benchmarks/measure_aqua_step4.py --cpu
  python benchmarks/measure_aqua_step4.py --cpu --dtype float32

Author: Inventor Mironov Mykhailo Viktorovych | June 2026
"""

import argparse
import math
import sys
import os

import torch

# ── allow running from /content/ABSOLUTE_COLAB root ──────────────────────────
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.paged_grover_cache import PagedGroverCache


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--max-pages", type=int,   default=64)
    p.add_argument("--page-size", type=int,   default=16)
    p.add_argument("--d-head",    type=int,   default=64)
    p.add_argument("--n-qubits",  type=float, default=64.0)
    p.add_argument("--tau",       type=float, default=0.5)
    p.add_argument("--dtype",     type=str,   default="float16",
                   choices=["float16", "float32"])
    p.add_argument("--cpu",       action="store_true",
                   help="Run on CPU without CUDA (exact tensor-byte counting)")
    return p.parse_args()


def mb(n_bytes: int) -> float:
    return n_bytes / (1024 ** 2)


# ── GPU implementations ────────────────────────────────────────────────────────

def simulate_naive_cache_gpu(n_tokens: int, page_size: int, d_head: int,
                              dtype: torch.dtype, device: torch.device) -> int:
    torch.cuda.reset_peak_memory_stats(device)
    torch.cuda.synchronize(device)
    keys, values = [], []
    for _ in range(0, n_tokens, page_size):
        keys.append(torch.randn(page_size, d_head, dtype=dtype, device=device))
        values.append(torch.randn(page_size, d_head, dtype=dtype, device=device))
    torch.cuda.synchronize(device)
    peak = torch.cuda.max_memory_allocated(device)
    del keys, values
    torch.cuda.empty_cache()
    return peak


def simulate_paged_cache_gpu(n_tokens: int, max_pages: int, page_size: int,
                              d_head: int, n_qubits: float, tau: float,
                              dtype: torch.dtype, device: torch.device) -> int:
    torch.cuda.reset_peak_memory_stats(device)
    torch.cuda.synchronize(device)
    cache = PagedGroverCache(max_pages=max_pages, page_size=page_size,
                             d_head=d_head, N=n_qubits, tau=tau)
    for _ in range(0, n_tokens, page_size):
        q = torch.randn(d_head, dtype=dtype, device=device)
        k = torch.randn(page_size, d_head, dtype=dtype, device=device)
        v = torch.randn(page_size, d_head, dtype=dtype, device=device)
        cache.update(q, k, v)
    torch.cuda.synchronize(device)
    peak = torch.cuda.max_memory_allocated(device)
    del cache
    torch.cuda.empty_cache()
    return peak


# ── CPU implementations (exact tensor-byte counting) ─────────────────────────

def simulate_naive_cache_cpu(n_tokens: int, page_size: int, d_head: int,
                              dtype: torch.dtype) -> int:
    """
    Exact byte count: accumulate ALL pages (no eviction).
    Peak = final state = n_tokens * d_head * 2 * element_size.
    """
    keys, values = [], []
    peak = 0
    for _ in range(0, n_tokens, page_size):
        k = torch.empty(page_size, d_head, dtype=dtype)
        v = torch.empty(page_size, d_head, dtype=dtype)
        keys.append(k)
        values.append(v)
        current = sum(t.element_size() * t.nelement()
                      for t in keys + values)
        peak = max(peak, current)
    return peak


def simulate_paged_cache_cpu(n_tokens: int, max_pages: int, page_size: int,
                              d_head: int, n_qubits: float, tau: float,
                              dtype: torch.dtype) -> int:
    """
    Exact byte count via cache.memory_bytes (sums element_size()*nelement()
    for all retained pages). Plateaus once the budget is full.
    """
    cache = PagedGroverCache(max_pages=max_pages, page_size=page_size,
                             d_head=d_head, N=n_qubits, tau=tau)
    peak = 0
    for _ in range(0, n_tokens, page_size):
        q = torch.randn(d_head, dtype=dtype)
        k = torch.randn(page_size, d_head, dtype=dtype)
        v = torch.randn(page_size, d_head, dtype=dtype)
        cache.update(q, k, v)
        peak = max(peak, cache.memory_bytes)
    return peak


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    cpu_mode = args.cpu or not torch.cuda.is_available()

    if not torch.cuda.is_available() and not args.cpu:
        print("⚠  CUDA недоступна — автоматично перемикаюсь на --cpu режим.")
        print("   Для GPU запусти в Colab: Runtime → Change runtime type → T4 GPU")
        print()

    # float16 on CPU is supported since PyTorch 1.6, but randn isn't available
    # for fp16 on CPU before 2.0 — use float32 in CPU mode for robustness.
    if cpu_mode and args.dtype == "float16":
        dtype = torch.float16
        dtype_bytes = 2
    else:
        dtype = torch.float16 if args.dtype == "float16" else torch.float32
        dtype_bytes = 2 if args.dtype == "float16" else 4

    budget_tokens = args.max_pages * args.page_size
    theory_paged_bytes = args.max_pages * args.page_size * args.d_head * 2 * dtype_bytes

    mode_label = "CPU (exact tensor bytes)" if cpu_mode else "GPU (cuda allocator)"
    print("=" * 68)
    print(f"  AQUA Step 4 — PagedGroverCache Memory Measurement  ({mode_label})")
    print("=" * 68)
    print(f"  d_head={args.d_head}  page_size={args.page_size}  "
          f"max_pages={args.max_pages}")
    print(f"  budget = {args.max_pages} × {args.page_size} = "
          f"{budget_tokens} tokens  ({mb(theory_paged_bytes):.2f} MB O(1) bound)")
    print(f"  dtype={args.dtype}  n_qubits={args.n_qubits}  tau={args.tau}")
    print()

    n_list = [256, 512, 1024, 2048, 4096, 8192, 16384]
    n_list = [n for n in n_list if n % args.page_size == 0]

    print(f"  {'n_tokens':>8}  {'naive_MB':>10}  {'paged_MB':>10}  "
          f"{'ratio':>8}  {'verdict'}")
    print(f"  {'-'*8}  {'-'*10}  {'-'*10}  {'-'*8}  {'-'*20}")

    rows = []
    for n in n_list:
        if cpu_mode:
            naive_bytes = simulate_naive_cache_cpu(
                n, args.page_size, args.d_head, dtype)
            paged_bytes = simulate_paged_cache_cpu(
                n, args.max_pages, args.page_size, args.d_head,
                args.n_qubits, args.tau, dtype)
        else:
            device = torch.device("cuda")
            naive_bytes = simulate_naive_cache_gpu(
                n, args.page_size, args.d_head, dtype, device)
            paged_bytes = simulate_paged_cache_gpu(
                n, args.max_pages, args.page_size, args.d_head,
                args.n_qubits, args.tau, dtype, device)

        naive_mb = mb(naive_bytes)
        paged_mb = mb(paged_bytes)
        ratio    = naive_mb / paged_mb if paged_mb > 0 else float("inf")

        if n <= budget_tokens:
            verdict = "filling"
        else:
            saved = (1 - paged_mb / naive_mb) * 100
            verdict = f"✅ −{saved:.0f}% saved"

        print(f"  {n:>8,}  {naive_mb:>10.4f}  {paged_mb:>10.4f}  "
              f"{ratio:>8.1f}×  {verdict}")
        rows.append((n, naive_mb, paged_mb, ratio))

    print()
    print("=" * 68)

    beyond = [(n, pm) for n, nm, pm, r in rows if n > budget_tokens]
    if len(beyond) >= 2:
        max_pm = max(pm for _, pm in beyond)
        min_pm = min(pm for _, pm in beyond)
        flat_pct = (max_pm - min_pm) / max_pm * 100 if max_pm > 0 else 0.0
        print(f"  PagedGroverCache flatness beyond budget ({budget_tokens} tokens):")
        print(f"    min={min_pm:.4f} MB  max={max_pm:.4f} MB  "
              f"variation={flat_pct:.2f}%")
        if flat_pct < 1.0:
            print("  ✅ O(1) memory CONFIRMED: variation < 1% (exact tensor bytes)")
        elif flat_pct < 5.0:
            print("  ✅ O(1) memory confirmed: variation < 5%")
        else:
            print("  ⚠  variation ≥ 5% — check allocator overhead")
    else:
        print("  (run with larger n_list or smaller max_pages to see O(1) plateau)")

    print()
    if rows:
        print(f"  Theory paged bound:  {mb(theory_paged_bytes):.4f} MB  (constant)")
        print(f"  Measured naive n={n_list[-1]:,}: {rows[-1][1]:.4f} MB  "
              f"paged: {rows[-1][2]:.4f} MB")
        print(f"  Memory reduction at n={n_list[-1]:,}: {rows[-1][3]:.1f}×")
    print("=" * 68)
    print()
    if cpu_mode:
        print("  CPU mode: числа є ТОЧНИМИ (element_size × nelement),")
        print("  не наближеними — підходять для дисертації §9.5.")
    else:
        print("  GPU mode: числа з реального CUDA-аллокатора — для Colab.")
    print("  Наступний крок: Step 5 — latency порівняння (gather час).")


if __name__ == "__main__":
    main()
