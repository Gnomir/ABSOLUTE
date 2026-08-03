#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RSA Factorization via Shor's Algorithm (Phase Engine)
Demonstrates real period finding and factorization on classical hardware.
"""
import sys
import os
import math
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.phase_engine import PhaseEngine


def factorize(N: int, a: int = 2) -> dict:
    """Factorize N using Shor's period finding."""
    if math.gcd(a, N) != 1:
        return {"N": N, "a": a, "r": None, "p": None, "q": None, "ok": False}

    eng = PhaseEngine(10)  # 10 qubits = 1024 states
    r = eng.shors_period(a, N)

    if r is None or r % 2 != 0:
        return {"N": N, "a": a, "r": r, "p": None, "q": None, "ok": False}

    x = pow(a, r // 2, N)
    if x == N - 1:
        return {"N": N, "a": a, "r": r, "p": None, "q": None, "ok": False}

    p = math.gcd(x - 1, N)
    q = math.gcd(x + 1, N)
    return {"N": N, "a": a, "r": r, "p": p, "q": q, "ok": p * q == N and p > 1 and q > 1}


def main():
    print("=" * 72)
    print("  RSA FACTORIZATION VIA SHOR'S ALGORITHM (Phase Engine)")
    print("  P = cos^2(2*epsilon*theta)  ->  QFT  ->  Period  ->  Factors")
    print("=" * 72)
    print()

    # Test semiprimes (RSA-like moduli)
    targets = [
        (15,   3, 5),
        (21,   3, 7),
        (35,   5, 7),
        (77,   7, 11),
        (143,  11, 13),
        (323,  17, 19),
        (1147, 31, 37),
        (2701, 37, 73),
        (3599, 59, 61),
        (4891, 67, 73),
    ]

    print(f"{'N':>6}  {'Expected':>10}  {'Base a':>6}  {'Period r':>9}  {'p':>5}  {'q':>5}  {'Status':>6}  {'Time':>8}")
    print("-" * 72)

    success = 0
    t_total = time.perf_counter()

    for N, p_exp, q_exp in targets:
        t0 = time.perf_counter()
        # Try multiple bases
        result = None
        for a in [2, 3, 5, 7, 11]:
            r = factorize(N, a)
            if r["ok"]:
                result = r
                break
        elapsed = (time.perf_counter() - t0) * 1000

        if result and result["ok"]:
            success += 1
            status = "OK"
            p, q, r = result["p"], result["q"], result["r"]
            a = result["a"]
        else:
            p, q, r, a = "?", "?", "?", "-"
            status = "FAIL"

        print(f"{N:>6}  {p_exp:>3}x{q_exp:<5}  {a:>6}  {r!s:>9}  {p!s:>5}  {q!s:>5}  {status:>6}  {elapsed:>7.2f}ms")

    total_ms = (time.perf_counter() - t_total) * 1000
    print("-" * 72)
    print(f"  Result: {success}/{len(targets)} factorized  |  Total: {total_ms:.2f}ms")
    print()

    # Complexity analysis
    print("  Complexity Analysis:")
    print(f"  {'N':>6}  {'bits':>4}  {'Classical O(N)':>16}  {'Grover O(sqrt(N))':>18}  {'Speedup':>10}")
    print(f"  {'-'*58}")
    for num, _, _ in targets:
        n_bits = num.bit_length()
        classical = num
        grover = int(math.pi / 4 * math.sqrt(num))
        speedup = classical / grover if grover > 0 else 0
        print(f"  {num:>6}  {n_bits:>4}  {classical:>16,}  {grover:>18,}  {speedup:>9.1f}x")

    print()
    print("=" * 72)
    print("  BENCHMARK COMPLETE")
    print("=" * 72)


if __name__ == "__main__":
    main()
