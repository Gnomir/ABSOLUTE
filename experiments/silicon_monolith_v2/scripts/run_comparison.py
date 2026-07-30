#!/usr/bin/env python3
"""
Run parallel comparison: Method A (Current) vs Method B (Silicon Monolith v2.0.0)

Usage:
    python scripts/run_comparison.py --epochs 100
    python scripts/run_comparison.py --epochs 1000 --output reports/full_comparison.json
"""

import sys
import os
import time
import numpy as np

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from comparison_engine.engine import ComparisonEngine
from test_datasets.generate_synthetic import generate_synthetic_dataset


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Compare Method A (Current) vs Method B (Silicon Monolith v2.0.0)"
    )
    parser.add_argument("--epochs", type=int, default=100, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=32, help="Mini-batch size")
    parser.add_argument("--samples", type=int, default=10000, help="Number of samples")
    parser.add_argument("--features", type=int, default=64, help="Number of features")
    parser.add_argument("--output", type=str, default="reports/comparison_results.json",
                       help="Output JSON path")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("SILICON MONOLITH v2.0.0 - COMPARATIVE EXPERIMENT")
    print("=" * 80)
    print()
    
    # Load or generate data
    data_path = "test_datasets/synthetic/dataset.npz"
    if not os.path.exists(data_path):
        print("[1/3] Generating synthetic dataset...")
        X, y, _ = generate_synthetic_dataset(
            n_samples=args.samples,
            n_features=args.features,
            noise_level=0.1,
            output_path=data_path
        )
    else:
        print(f"[1/3] Loading dataset from {data_path}")
        data = np.load(data_path)
        X = data['X']
        y = data['y']
    
    print(f"  ✓ Dataset: {X.shape[0]} samples, {X.shape[1]} features")
    print()
    
    # Run comparison
    print("[2/3] Running parallel comparison...")
    print(f"  • Method A: Current Production (SGD)")
    print(f"  • Method B: Silicon Monolith v2.0.0 (Shadow Weights + Q-ADAM)")
    print(f"  • Epochs: {args.epochs}")
    print(f"  • Batch size: {args.batch_size}")
    print()
    
    config = {'dimension': X.shape[1]}
    engine = ComparisonEngine(config)
    
    start_time = time.time()
    metrics = engine.run_comparison(
        X=X,
        y=y,
        epochs=args.epochs,
        batch_size=args.batch_size,
        verbose=True
    )
    
    elapsed = time.time() - start_time
    print(f"\n  ✓ Comparison complete in {elapsed:.2f}s")
    print()
    
    # Export results
    print("[3/3] Exporting results...")
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    metrics.export_json(args.output)
    
    # Print final summary
    summary = metrics.generate_summary()
    
    print("\n" + "=" * 80)
    print("EXPERIMENT COMPLETE — FINAL RESULTS")
    print("=" * 80)
    print(f"\n{'Metric':<30} {'Method A':<15} {'Method B':<15} {'Change':<10}")
    print("-" * 80)
    print(f"{'Final Loss':<30} {summary['method_a']['final_loss']:<15.6f} {summary['method_b']['final_loss']:<15.6f} {summary['improvements']['loss_change_percent']:<+9.2f}%")
    print(f"{'Final Accuracy':<30} {summary['method_a']['final_accuracy']:<15.4f} {summary['method_b']['final_accuracy']:<15.4f} {summary['improvements']['accuracy_change_percent']:<+9.2f}%")
    print(f"{'Avg Time/Step (ms)':<30} {summary['method_a']['avg_time_per_step']*1000:<15.2f} {summary['method_b']['avg_time_per_step']*1000:<15.2f} {summary['improvements']['speed_change_percent']:<+9.2f}%")
    print(f"{'Loss Variance':<30} {summary['method_a']['loss_variance']:<15.6e} {summary['method_b']['loss_variance']:<15.6e}")
    print()
    print(f"{'Silicon Monolith Features:':<30}")
    print(f"  {'Final Entropy:':<28} {summary['method_b']['final_entropy']:.2e}")
    print(f"  {'Final Symmetry:':<28} {summary['method_b']['final_symmetry']:.3f}")
    print()
    
    # Verdict
    print("=" * 80)
    print("VERDICT")
    print("=" * 80)
    
    if summary['improvements']['accuracy_change_percent'] > 5:
        print("✅ Silicon Monolith v2.0.0 shows SIGNIFICANT improvement (>5% accuracy)")
        print("→ Recommendation: Consider integration into production")
    elif summary['improvements']['accuracy_change_percent'] > 0:
        print("⚠️ Silicon Monolith v2.0.0 shows MODERATE improvement (0-5% accuracy)")
        print("→ Recommendation: Further optimization needed before integration")
    else:
        print("❌ Silicon Monolith v2.0.0 underperforms current method")
        print("→ Recommendation: Analyze failures, iterate on design")
    
    print()
    print(f"Results saved to: {args.output}")
    print("=" * 80)


if __name__ == "__main__":
    main()
