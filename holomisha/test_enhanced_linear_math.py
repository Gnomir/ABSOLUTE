#!/usr/bin/env python3
"""
Test script for Enhanced Linear Mathematics Engine
Demonstrates nanosecond-level performance with sacred constants optimization
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from server.core.advanced_linear_math import AdvancedLinearMathematicsEngine
import numpy as np

def test_enhanced_matrix_multiplication():
    """Test the enhanced matrix multiplication with sacred constants"""
    print("=" * 80)
    print("TESTING ENHANCED LINEAR MATHEMATICS ENGINE")
    print("=" * 80)
    
    # Initialize engine
    engine = AdvancedLinearMathematicsEngine()
    print("\n✅ Engine initialized with sacred constants:")
    print(f"   Golden Ratio (φ): {engine.golden_ratio:.15f}")
    print(f"   Pi (π): {engine.pi_constant:.15f}")
    print(f"   Euler's Number (e): {engine.eulers_number:.15f}")
    
    # Test matrix multiplication
    print("\n" + "-" * 50)
    print("TEST 1: Sparse Matrix Multiplication")
    print("-" * 50)
    
    # Create test matrices with fixed seed for reproducibility
    np.random.seed(42)
    a = np.random.rand(50, 50)
    b = np.random.rand(50, 50)
    
    # First call (no cache)
    result1 = engine.advanced_sparse_matrix_multiply(a, b)
    print(f"\nFirst call (no cache):")
    print(f"   Execution time: {result1['performance_metrics']['execution_time_ns']:,} ns")
    print(f"   Complexity: {result1['complexity_analysis']['theoretical_complexity']}")
    print(f"   Fractal depth: {result1['complexity_analysis']['fractal_depth']}")
    print(f"   Fractal boost: {result1['complexity_analysis']['fractal_boost']:.4f}")
    print(f"   Sacred optimization: {result1['performance_metrics']['sacred_optimization']}")
    print(f"   Cache hit: {result1['performance_metrics']['cache_hit']}")
    
    # Second call (with cache)
    result2 = engine.advanced_sparse_matrix_multiply(a, b)
    print(f"\nSecond call (cached):")
    print(f"   Execution time: {result2['performance_metrics']['execution_time_ns']:,} ns")
    print(f"   Cache hit: {result2['performance_metrics']['cache_hit']}")
    if result2['performance_metrics']['cache_hit']:
        print(f"   Retrieval time: {result2.get('retrieval_time_ns', 'N/A')} ns")
    
    print("\n" + "=" * 80)
    print("ENHANCED LINEAR MATHEMATICS ENGINE: OPERATIONAL")
    print("=" * 80)
    
    return True

if __name__ == "__main__":
    test_enhanced_matrix_multiplication()
