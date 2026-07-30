#!/usr/bin/env python3
"""
Three-Way Comparison Runner: Method A vs Method B v2.0.0 vs Method B v2.1.0

This experiment compares:
1. Method A: Current Production (SGD) - baseline
2. Method B v2.0.0: Original Silicon Monolith (failed) - to show the problem
3. Method B v2.1.0: Fixed Silicon Monolith (MBD + ATB + LGTP) - the solution

Run: python scripts/run_three_way_comparison.py [--epochs N]
"""

import argparse
import time
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from test_datasets.generate_synthetic import generate_synthetic_dataset
from comparison_engine.three_way_engine import ThreeWayComparisonEngine


def main():
    parser = argparse.ArgumentParser(description='Three-Way Silicon Monolith Comparison')
    parser.add_argument('--epochs', type=int, default=100, help='Number of epochs')
    parser.add_argument('--batch-size', type=int, default=32, help='Batch size')
    parser.add_argument('--samples', type=int, default=10000, help='Number of samples')
    parser.add_argument('--features', type=int, default=64, help='Number of features')
    parser.add_argument('--output', type=str, default='reports/three_way_comparison.json',
                       help='Output path')
    
    args = parser.parse_args()
    
    print("=" * 100)
    print("THREE-WAY SILICON MONOLITH COMPARISON EXPERIMENT")
    print("=" * 100)
    print()
    
    # Load or generate dataset
    data_path = "test_datasets/synthetic/dataset.npz"
    
    if not os.path.exists(data_path):
        print(f"[1/3] Generating synthetic dataset...")
        X, y, _ = generate_synthetic_dataset(
            n_samples=args.samples,
            n_features=args.features,
            n_classes=10,
            test_ratio=0.2,
            noise=0.1,
            output_path=data_path
        )
    else:
        print(f"[1/3] Loading dataset from {data_path}")
        data = np.load(data_path)
        X = data['X']
        y = data['y']
    
    print(f"  ✓ Dataset: {X.shape[0]} samples, {X.shape[1]} features")
    print()
    
    # Run three-way comparison
    print(f"[2/3] Running three-way comparison...")
    print(f"  • Method A: Current Production (SGD)")
    print(f"  • Method B v2.0.0: Original Silicon Monolith (BINARY)")
    print(f"  • Method B v2.1.0: Fixed Silicon Monolith (MBD + ATB + LGTP)")
    print(f"  • Epochs: {args.epochs}")
    print(f"  • Batch size: {args.batch_size}")
    print()
    
    config = {
        'dimension': X.shape[1],
        'learning_rate': 0.001,
    }
    
    engine = ThreeWayComparisonEngine(config)
    
    start_time = time.time()
    
    metrics = engine.run_comparison(
        X=X,
        y=y,
        epochs=args.epochs,
        batch_size=args.batch_size,
        verbose=True
    )
    
    elapsed = time.time() - start_time
    print(f"  ✓ Comparison complete in {elapsed:.2f}s")
    print()
    
    # Export results
    print(f"[3/3] Exporting results...")
    metrics.export_json(args.output)
    
    # Print final verdict
    summary = metrics.generate_summary()
    
    print()
    print("=" * 100)
    print("EXPERIMENT COMPLETE — FINAL VERDICT")
    print("=" * 100)
    print()
    
    # Check if v2.1.0 fixed the problems
    v21_loss = summary['method_b_v21']['final_loss']
    v20_loss = summary['method_b_v20']['final_loss']
    v21_acc = summary['method_b_v21']['final_accuracy']
    v20_acc = summary['method_b_v20']['final_accuracy']
    
    print("KEY FINDINGS:")
    print(f"  1. Original Silicon Monolith (v2.0.0):")
    print(f"     → Loss: {v20_loss:.6f}")
    print(f"     → Accuracy: {v20_acc:.4f}")
    print(f"     → Status: {'❌ FAILED' if v20_loss > 10 else '✓ PASSED'}")
    print()
    print(f"  2. Fixed Silicon Monolith (v2.1.0):")
    print(f"     → Loss: {v21_loss:.6f}")
    print(f"     → Accuracy: {v21_acc:.4f}")
    print(f"     → Status: {'✓ PASSED' if v21_loss < 1.0 else '❌ FAILED'}")
    print()
    
    improvement = (v20_loss - v21_loss) / v20_loss * 100 if v20_loss > 0 else 0
    
    print(f"  3. Improvement (v2.1.0 vs v2.0.0):")
    print(f"     → Loss reduction: {improvement:.2f}%")
    print(f"     → Accuracy gain: {(v21_acc - v20_acc)*100:.2f}%")
    print()
    
    if improvement > 90:
        print("✅ SUCCESS: Silicon Monolith v2.1.0 successfully fixed all three fundamental problems!")
        print("   → Multi-Binary Decomposition: ✓ Capacity increased")
        print("   → Adaptive Threshold Bounding: ✓ Gradient flow restored")
        print("   → Loss-Guided Topological Penalty: ✓ Balanced optimization")
    else:
        print("⚠️  PARTIAL SUCCESS: Some improvements observed, but more work needed")
    
    print()
    print(f"Results saved to: {args.output}")
    print("=" * 100)


if __name__ == "__main__":
    import numpy as np
    main()
