#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Amplitude Algorithm: ATTEMPT #2 — NP-Hard Optimization (TSP)
=============================================================

Instead of solving 3-SAT (decision problem), let's try to SOLVE TSP (optimization problem).

Hypothesis: Amplitude manifold can find APPROXIMATE solutions to NP-hard optimization
problems in polynomial time with verifiable accuracy.
"""
import time
import math
import sys
import random
from typing import List, Tuple, Optional
from itertools import permutations

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")

from core.amplitude_manifold import AmplitudeManifold


# ═══════════════════════════════════════════════════════════════════════════════
# TSP PROBLEM
# ═══════════════════════════════════════════════════════════════════════════════

def generate_tsp(n_cities: int, seed: int = 42) -> List[List[float]]:
    """
    Generate random TSP instance.
    
    Returns: List of (x, y) coordinates for each city.
    """
    random.seed(seed)
    cities = [(random.uniform(0, 100), random.uniform(0, 100)) for _ in range(n_cities)]
    return cities


def compute_distance(cities: List[List[float]], route: List[int]) -> float:
    """
    Compute total distance of a route.
    """
    total = 0.0
    for i in range(len(route)):
        c1 = cities[route[i]]
        c2 = cities[route[(i + 1) % len(route)]]
        total += math.sqrt((c1[0] - c2[0])**2 + (c1[1] - c2[1])**2)
    return total


def brute_force_tsp(cities: List[List[float]]) -> Tuple[List[int], float]:
    """
    Brute force TSP solver (exponential time).
    """
    n = len(cities)
    best_route = None
    best_distance = float('inf')
    
    for perm in permutations(range(n)):
        dist = compute_distance(cities, list(perm))
        if dist < best_distance:
            best_distance = dist
            best_route = list(perm)
    
    return best_route, best_distance


# ═══════════════════════════════════════════════════════════════════════════════
# AMPLITUDE ENCODING OF TSP
# ═══════════════════════════════════════════════════════════════════════════════

def encode_tsp_amplitude(
    cities: List[List[float]],
    manifold: AmplitudeManifold
) -> Tuple[int, int]:
    """
    Encode TSP instance into amplitude manifold parameters.
    
    N = number of cities
    M = average distance (as a proxy for "clauses")
    
    Returns: (N, M)
    """
    N = len(cities)
    
    # Compute average distance
    total_dist = 0.0
    count = 0
    for i in range(N):
        for j in range(i + 1, N):
            c1 = cities[i]
            c2 = cities[j]
            total_dist += math.sqrt((c1[0] - c2[0])**2 + (c1[1] - c2[1])**2)
            count += 1
    
    M = int(total_dist / count) if count > 0 else 1
    
    return N, M


def amplitude_to_route(
    eps: float,
    N: int
) -> List[int]:
    """
    Convert amplitude parameter ε to TSP route.
    
    Idea: ε ∈ [0, 0.5] encodes a permutation of cities.
    """
    # Simple encoding: use ε to generate a priority list
    route = list(range(N))
    
    # Shuffle based on ε
    random.seed(int(eps * 1e6))
    random.shuffle(route)
    
    return route


# ═══════════════════════════════════════════════════════════════════════════════
# AMPLITUDE ALGORITHM: AP-OPTIMIZE
# ═══════════════════════════════════════════════════════════════════════════════

def ap_optimize_tsp(
    cities: List[List[float]],
    manifold: AmplitudeManifold,
    K: int = 1000,
    alpha: float = 0.01
) -> Tuple[Optional[List[int]], float, float, int]:
    """
    Attempt to optimize TSP using amplitude algorithm.
    
    Returns: (best_route, best_distance, P_opt, iterations)
    """
    N, M = encode_tsp_amplitude(cities, manifold)
    
    # Initialize
    eps = 0.25
    best_eps = eps
    best_route = amplitude_to_route(eps, N)
    best_distance = compute_distance(cities, best_route)
    best_P = 0.0
    
    for k in range(K):
        # Compute amplitude
        pt = manifold.evaluate(N, eps)
        P = pt.amplitude
        
        # Decode route
        route = amplitude_to_route(eps, N)
        distance = compute_distance(cities, route)
        
        # Track best
        if distance < best_distance:
            best_distance = distance
            best_route = route
            best_eps = eps
            best_P = P
        
        # Compute gradient (finite difference)
        h = 1e-6
        P_plus = manifold.evaluate(N, eps + h).amplitude
        P_minus = manifold.evaluate(N, eps - h).amplitude
        grad_P = (P_plus - P_minus) / (2 * h)
        
        # Update epsilon (gradient ascent)
        eps = eps + alpha * grad_P
        
        # Clamp to valid range
        eps = max(0.0, min(0.5, eps))
    
    return best_route, best_distance, best_P, K


# ═══════════════════════════════════════════════════════════════════════════════
# EMPIRICAL ATTEMPT
# ═══════════════════════════════════════════════════════════════════════════════

def attempt_tsp():
    """
    Attempt to optimize TSP instances of increasing size.
    """
    print("=" * 80)
    print("AMPLITUDE ALGORITHM: ATTEMPT #2 — NP-Hard Optimization (TSP)")
    print("=" * 80)
    print()
    
    manifold = AmplitudeManifold()
    
    # Test instances (small for brute force comparison)
    test_cases = [4, 5, 6, 7, 8]
    
    print(f"{'N_cities':>10} | {'Amplitude (μs)':>16} | {'BF (μs)':>10} | {'Amp Dist':>12} | {'BF Dist':>10} | {'Ratio':>8}")
    print("-" * 75)
    
    for n_cities in test_cases:
        # Generate TSP instance
        cities = generate_tsp(n_cities, seed=42)
        
        # Brute force (for small N)
        t0 = time.perf_counter()
        bf_route, bf_distance = brute_force_tsp(cities)
        t1 = time.perf_counter()
        bf_time = (t1 - t0) * 1e6
        
        # Amplitude algorithm
        t0 = time.perf_counter()
        amp_route, amp_distance, P_opt, iters = ap_optimize_tsp(cities, manifold, K=1000, alpha=0.01)
        t1 = time.perf_counter()
        amp_time = (t1 - t0) * 1e6
        
        # Compute ratio
        ratio = amp_distance / bf_distance if bf_distance > 0 else 1.0
        
        print(f"{n_cities:>10} | {amp_time:>16.2f} | {bf_time:>10.2f} | {amp_distance:>12.2f} | {bf_distance:>10.2f} | {ratio:>8.3f}")
    
    print()
    
    # Larger instances (no brute force)
    print("=" * 80)
    print("LARGER INSTANCES (No Brute Force)")
    print("=" * 80)
    print()
    
    larger_cases = [10, 20, 50, 100]
    
    print(f"{'N_cities':>10} | {'Amplitude (μs)':>16} | {'Amp Dist':>12} | {'P_opt':>18}")
    print("-" * 60)
    
    for n_cities in larger_cases:
        cities = generate_tsp(n_cities, seed=42)
        
        t0 = time.perf_counter()
        amp_route, amp_distance, P_opt, iters = ap_optimize_tsp(cities, manifold, K=1000, alpha=0.01)
        t1 = time.perf_counter()
        amp_time = (t1 - t0) * 1e6
        
        print(f"{n_cities:>10} | {amp_time:>16.2f} | {amp_distance:>12.2f} | {P_opt:>18.16f}")
    
    print()


if __name__ == "__main__":
    sys.exit(attempt_tsp() or 0)
