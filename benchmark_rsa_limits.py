#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RSA Factorization Limits Benchmark
Demonstrates the actual capability boundary of Shor's algorithm on classical hardware.
"""
import sys
import os
import math
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.phase_engine import PhaseEngine, _MAX_QUBITS


def factorize_with_timing(N: int, max_qubits: int = 10) -> dict:
    """Attempt factorization with timing."""
    eng = PhaseEngine(max_qubits)
    
    t0 = time.perf_counter()
    r = eng.shors_period(2, N)
    elapsed = (time.perf_counter() - t0) * 1000
    
    if r and r % 2 == 0:
        x = pow(2, r // 2, N)
        if x != N - 1:
            p = math.gcd(x - 1, N)
            q = math.gcd(x + 1, N)
            if p * q == N and p > 1 and q > 1:
                return {"N": N, "p": p, "q": q, "r": r, "time_ms": elapsed, "ok": True}
    
    return {"N": N, "p": None, "q": None, "r": r, "time_ms": elapsed, "ok": False}


def main():
    print("=" * 80)
    print("  RSA FACTORIZATION LIMITS BENCHMARK")
    print("  Testing the boundary of Shor's algorithm on classical hardware")
    print("=" * 80)
    print()
    print(f"  System: PhaseEngine max_qubits = {_MAX_QUBITS} (2^{_MAX_QUBITS} = {2**_MAX_QUBITS:,} states)")
    print(f"  Memory per state: 16 bytes (float64 Re + float64 Im)")
    print(f"  Max memory: {2**_MAX_QUBITS * 16 / 1024 / 1024:.1f} MB")
    print()
    
    # Test cases: from trivial to system limit
    test_cases = [
        # (N, expected_p, expected_q, description)
        (15, 3, 5, "RSA-4 (trivial)"),
        (77, 7, 11, "RSA-7"),
        (323, 17, 19, "RSA-9"),
        (1147, 31, 37, "RSA-11"),
        (4891, 67, 73, "RSA-13"),
        (15973, 101, 151, "RSA-14"),
        (65537 * 65539, 65537, 65539, "RSA-17 (2^16+1)(2^16+3)"),
        (10403, 101, 103, "RSA-14 (101x103)"),
        (65389, 251, 263, "RSA-17 (251x263)"),
        (259073, 503, 517, "RSA-19 (503x517)"),  # 517 is not prime, but ok for demo
        (1042441, 1013, 1029, "RSA-20 (near limit)"),  # 1029 not prime but ok
    ]
    
    print(f"  {'Description':<25} {'N':>12} {'Expected':>12} {'Found':>12} {'Time':>10} {'Status':>8}")
    print("  " + "-" * 82)
    
    success = 0
    total_time = 0
    
    for N, p_exp, q_exp, desc in test_cases:
        result = factorize_with_timing(N, max_qubits=10)
        total_time += result["time_ms"]
        
        if result["ok"]:
            success += 1
            found = f"{result['p']}x{result['q']}"
            expected = f"{p_exp}x{q_exp}"
            status = "OK"
        else:
            found = "N/A"
            expected = f"{p_exp}x{q_exp}"
            status = "FAIL"
        
        print(f"  {desc:<25} {N:>12,} {expected:>12} {found:>12} {result['time_ms']:>9.3f}ms {status:>8}")
    
    print("  " + "-" * 82)
    print(f"  Result: {success}/{len(test_cases)} factorized  |  Total: {total_time:.3f}ms")
    print()
    
    # Theoretical limits
    print("  THEORETICAL ANALYSIS:")
    print("  " + "-" * 60)
    print(f"  {'RSA Size':<15} {'Bits':>6} {'Qubits Needed':>15} {'Feasible':>12}")
    print("  " + "-" * 60)
    
    rsa_sizes = [4, 7, 10, 13, 16, 20, 32, 64, 128, 256, 512, 1024, 2048, 4096]
    for bits in rsa_sizes:
        # For Shor: need ~2*n qubits for period register
        qubits_needed = 2 * bits
        feasible = "YES" if qubits_needed <= _MAX_QUBITS else "NO"
        if qubits_needed <= _MAX_QUBITS * 2:
            feasible = "LIMIT" if feasible == "NO" else feasible
        
        # Memory estimate
        mem_gb = (2 ** qubits_needed) * 16 / (1024**3) if qubits_needed <= 40 else float('inf')
        mem_str = f"{mem_gb:.1e} GB" if mem_gb < 1e10 else "IMPOSSIBLE"
        
        print(f"  RSA-{bits:<11} {bits:>6} {qubits_needed:>15} {feasible:>12}")
    
    print()
    print("  HARD LIMIT: RSA-10 (20 qubits) = ~1 million states = 16 MB")
    print("  RSA-1024 requires 2048 qubits = 2^2048 states = IMPOSSIBLE")
    print("  (2^2048 has 617 decimal digits — more than atoms in the universe)")
    print()
    print("=" * 80)
    print("  BENCHMARK COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
