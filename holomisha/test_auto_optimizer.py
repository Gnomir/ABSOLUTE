#!/usr/bin/env python3
"""Test Linear Mathematics Auto-Optimizer"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
from skills.linear_mathematics_auto_apply import LinearMathAutoOptimizer, LinearMathCodeTransformer

def test_auto_optimizer():
    print("=" * 70)
    print("LINEAR MATHEMATICS AUTO-OPTIMIZER TEST")
    print("=" * 70)
    
    optimizer = LinearMathAutoOptimizer()
    
    # Test 1: Matrix optimization
    print("\n[Test 1] Auto Matrix Optimization")
    np.random.seed(42)
    a = np.random.rand(50, 50).astype(np.float32)
    b = np.random.rand(50, 50).astype(np.float32)
    
    result = optimizer.optimize_matrix_operation(a, b)
    print(f"  Execution: {result['execution_time_ns']:,} ns")
    print(f"  Complexity: {result['complexity']}")
    print(f"  Cache hit: {result['cache_hit']}")
    print(f"  Optimized by: {result['optimized_by']}")
    
    # Test 2: Code transformer
    print("\n[Test 2] Code Complexity Analysis")
    transformer = LinearMathCodeTransformer()
    
    sample_code = """
def slow_function(data):
    result = []
    for i in range(len(data)):
        result.append(data[i] * 2)
    return result

def matrix_op(a, b):
    return np.dot(a, b)
"""
    
    analysis = transformer.analyze_complexity(sample_code)
    print(f"  Loops found: {analysis['loops_found']}")
    print(f"  Matrix ops found: {analysis['matrix_ops_found']}")
    print(f"  Estimated complexity: {analysis['estimated_complexity']}")
    print(f"  Suggestions: {len(analysis['suggested_optimizations'])}")
    for suggestion in analysis['suggested_optimizations']:
        print(f"    - {suggestion}")
    
    # Test 3: Stats
    print("\n[Test 3] Optimizer Statistics")
    stats = optimizer.get_stats()
    print(f"  Functions optimized: {stats['functions_optimized']}")
    print(f"  Matrix ops enhanced: {stats['matrix_ops_enhanced']}")
    
    print("\n" + "=" * 70)
    print("AUTO-OPTIMIZER: OPERATIONAL")
    print("=" * 70)

if __name__ == "__main__":
    test_auto_optimizer()
