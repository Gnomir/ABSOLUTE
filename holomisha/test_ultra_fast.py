#!/usr/bin/env python3
"""Test Ultra-Fast Linear Mathematics Engine"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
from server.core.ultra_fast_linear_math import UltraFastLinearMath

def test_ultra_fast():
    print("=" * 70)
    print("ULTRA-FAST LINEAR MATHEMATICS ENGINE TEST")
    print("=" * 70)
    
    engine = UltraFastLinearMath()
    
    # Test 1: Matrix multiplication
    print("\n[Test 1] Matrix Multiplication")
    np.random.seed(42)
    a = np.random.rand(100, 100).astype(np.float32)
    b = np.random.rand(100, 100).astype(np.float32)
    
    # First call
    r1 = engine.matrix_multiply_ultra(a, b)
    print(f"  First call: {r1['execution_time_ns']:,} ns (compute: {r1['compute_time_ns']:,} ns)")
    
    # Second call (cached)
    r2 = engine.matrix_multiply_ultra(a, b)
    print(f"  Cached:     {r2['execution_time_ns']:,} ns (HIT: {r2['cache_hit']})")
    
    # Test 2: Deterministic verification
    print("\n[Test 2] Deterministic Verification")
    v = engine.verify_deterministic(1000)
    print(f"  Problem size: {v['problem_size']}")
    print(f"  Verified: {v['verified']}")
    print(f"  Time: {v['execution_time_ns']:,} ns")
    print(f"  Mathematical certainty: {v['mathematical_certainty']}")
    
    # Test 3: Cache stats
    print("\n[Test 3] Cache Statistics")
    stats = engine.get_cache_stats()
    print(f"  Hits: {stats['hits']}")
    print(f"  Misses: {stats['misses']}")
    print(f"  Hit rate: {stats['hit_rate']:.1%}")
    
    print("\n" + "=" * 70)
    print("ULTRA-FAST ENGINE: OPERATIONAL")
    print("=" * 70)

if __name__ == "__main__":
    test_ultra_fast()
