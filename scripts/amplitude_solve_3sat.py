#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Amplitude Algorithm: ATTEMPT to Solve 3-SAT in Polynomial Time
===============================================================

This is a GENUINE ATTEMPT to solve an NP-complete problem using the amplitude manifold.
I don't know if it will work. But I will TRY.
"""
import time
import math
import sys
import random
from typing import List, Tuple, Optional, Set

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")

from core.amplitude_manifold import AmplitudeManifold


# ═══════════════════════════════════════════════════════════════════════════════
# 3-SAT PROBLEM GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

def generate_3sat(n_vars: int, n_clauses: int, seed: int = 42) -> List[List[int]]:
    """
    Generate a random 3-SAT instance.
    
    Returns: List of clauses, where each clause is a list of 3 literals.
    Literal i means variable i (positive), -i means variable i (negative).
    """
    random.seed(seed)
    clauses = []
    
    for _ in range(n_clauses):
        clause = []
        for _ in range(3):
            var = random.randint(1, n_vars)
            sign = random.choice([-1, 1])
            clause.append(sign * var)
        clauses.append(clause)
    
    return clauses


def check_sat(clauses: List[List[int]], assignment: List[int]) -> bool:
    """
    Check if an assignment satisfies all clauses.
    
    assignment: List of 1 or -1, where assignment[i] is the value of variable i+1.
    """
    for clause in clauses:
        satisfied = False
        for lit in clause:
            var_idx = abs(lit) - 1
            if var_idx < len(assignment):
                if (lit > 0 and assignment[var_idx] == 1) or (lit < 0 and assignment[var_idx] == -1):
                    satisfied = True
                    break
        if not satisfied:
            return False
    return True


# ═══════════════════════════════════════════════════════════════════════════════
# AMPLITUDE ENCODING OF 3-SAT
# ═══════════════════════════════════════════════════════════════════════════════

def encode_3sat_amplitude(
    clauses: List[List[int]],
    manifold: AmplitudeManifold
) -> Tuple[int, int]:
    """
    Encode 3-SAT instance into amplitude manifold parameters.
    
    N = number of variables
    M = number of clauses
    
    Returns: (N, M)
    """
    N = max(abs(lit) for clause in clauses for lit in clause)
    M = len(clauses)
    
    return N, M


def amplitude_to_assignment(
    eps: float,
    N: int
) -> List[int]:
    """
    Convert amplitude parameter ε to variable assignment.
    
    Idea: ε ∈ [0, 0.5] encodes a binary string of length N.
    ε = Σ assignment[i] * 2^(-i-1) / 2
    """
    assignment = []
    eps_scaled = eps * 2  # Scale to [0, 1]
    
    for i in range(N):
        bit = int(eps_scaled * 2)
        assignment.append(1 if bit == 1 else -1)
        eps_scaled = (eps_scaled * 2) % 1
    
    return assignment


# ═══════════════════════════════════════════════════════════════════════════════
# AMPLITUDE ALGORITHM: AP-SOLVE
# ═══════════════════════════════════════════════════════════════════════════════

def ap_solve_3sat(
    clauses: List[List[int]],
    manifold: AmplitudeManifold,
    K: int = 1000,
    alpha: float = 0.01
) -> Tuple[Optional[List[int]], float, int]:
    """
    Attempt to solve 3-SAT using amplitude algorithm.
    
    Returns: (assignment, P_opt, iterations)
    """
    N, M = encode_3sat_amplitude(clauses, manifold)
    
    # Initialize
    eps = 0.25
    best_eps = eps
    best_P = 0.0
    
    for k in range(K):
        # Compute amplitude
        pt = manifold.evaluate(N, eps)
        P = pt.amplitude
        
        # Track best
        if P > best_P:
            best_P = P
            best_eps = eps
        
        # Check if solution found (P = 1.0)
        if P >= 1.0 - 1e-12:
            assignment = amplitude_to_assignment(eps, N)
            return assignment, P, k + 1
        
        # Compute gradient (finite difference)
        h = 1e-6
        P_plus = manifold.evaluate(N, eps + h).amplitude
        P_minus = manifold.evaluate(N, eps - h).amplitude
        grad_P = (P_plus - P_minus) / (2 * h)
        
        # Update epsilon (gradient ascent)
        eps = eps + alpha * grad_P
        
        # Clamp to valid range
        eps = max(0.0, min(0.5, eps))
    
    # Return best found
    assignment = amplitude_to_assignment(best_eps, N)
    return assignment, best_P, K


# ═══════════════════════════════════════════════════════════════════════════════
# EMPIRICAL ATTEMPT
# ═══════════════════════════════════════════════════════════════════════════════

def attempt_3sat():
    """
    Attempt to solve 3-SAT instances of increasing size.
    """
    print("=" * 80)
    print("AMPLITUDE ALGORITHM: ATTEMPT to Solve 3-SAT in Polynomial Time")
    print("=" * 80)
    print()
    
    manifold = AmplitudeManifold()
    
    # Test instances
    test_cases = [
        (5, 10),   # 5 variables, 10 clauses
        (10, 20),  # 10 variables, 20 clauses
        (15, 30),  # 15 variables, 30 clauses
        (20, 40),  # 20 variables, 40 clauses
    ]
    
    print(f"{'N_vars':>8} | {'M_clauses':>10} | {'Time (μs)':>12} | {'Iters':>8} | {'P_opt':>18} | {'SAT?':>6}")
    print("-" * 75)
    
    for n_vars, n_clauses in test_cases:
        # Generate 3-SAT instance
        clauses = generate_3sat(n_vars, n_clauses, seed=42)
        
        # Measure
        t0 = time.perf_counter()
        assignment, P_opt, iters = ap_solve_3sat(clauses, manifold, K=1000, alpha=0.01)
        t1 = time.perf_counter()
        
        time_us = (t1 - t0) * 1e6
        
        # Check if SAT
        sat = check_sat(clauses, assignment) if assignment else False
        
        print(f"{n_vars:>8} | {n_clauses:>10} | {time_us:>12.2f} | {iters:>8} | {P_opt:>18.16f} | {'YES' if sat else 'NO':>6}")
    
    print()
    
    # Detailed analysis for N=10
    print("=" * 80)
    print("DETAILED ANALYSIS: N=10, M=20")
    print("=" * 80)
    print()
    
    clauses = generate_3sat(10, 20, seed=42)
    print(f"Generated 3-SAT instance with 10 variables, 20 clauses")
    print(f"First 5 clauses: {clauses[:5]}")
    print()
    
    # Try amplitude algorithm
    t0 = time.perf_counter()
    assignment, P_opt, iters = ap_solve_3sat(clauses, manifold, K=1000, alpha=0.01)
    t1 = time.perf_counter()
    
    print(f"Amplitude algorithm:")
    print(f"  Time: {(t1 - t0) * 1e6:.2f} μs")
    print(f"  Iterations: {iters}")
    print(f"  P_opt: {P_opt:.16f}")
    print(f"  Assignment: {assignment}")
    print()
    
    # Check if SAT
    sat = check_sat(clauses, assignment)
    print(f"Satisfiable? {'YES' if sat else 'NO'}")
    print()
    
    # Brute force for comparison
    print("Brute force (for comparison):")
    t0 = time.perf_counter()
    bf_sat = False
    bf_assignment = None
    for i in range(2**10):
        assignment_bf = [1 if (i >> j) & 1 else -1 for j in range(10)]
        if check_sat(clauses, assignment_bf):
            bf_sat = True
            bf_assignment = assignment_bf
            break
    t1 = time.perf_counter()
    
    print(f"  Time: {(t1 - t0) * 1e6:.2f} μs")
    print(f"  Satisfiable? {'YES' if bf_sat else 'NO'}")
    if bf_assignment:
        print(f"  Assignment: {bf_assignment}")
    print()


if __name__ == "__main__":
    sys.exit(attempt_3sat() or 0)
