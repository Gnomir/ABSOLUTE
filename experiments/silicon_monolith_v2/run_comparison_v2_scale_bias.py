#!/usr/bin/env python3
"""Re-run the Method A vs Method B comparison after adding scale+bias to
Method B's output (docs/reports/THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md
Крок 13/14). Reuses the SAME dataset.npz that produced the original
catastrophic reports/comparison_results.json (seed=42 baked into the
generator), same epochs/batch_size, so this is a controlled A/B on the
one change: scale (alpha) + bias added to method_b_monolith/trainer.py's
forward pass. Writes to a SEPARATE output file -- the original result is
not overwritten.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from comparison_engine.engine import ComparisonEngine
import numpy as np
import time

print("=" * 80)
print("SILICON MONOLITH v2.0.0 - RE-RUN WITH SCALE+BIAS FIX")
print("=" * 80)

data_path = "test_datasets/synthetic/dataset.npz"
data = np.load(data_path)
X, y = data['X'], data['y']
print(f"\nDataset: {X.shape[0]} samples, {X.shape[1]} features (reused from original run)\n")

config = {'dimension': X.shape[1]}
engine = ComparisonEngine(config)

start_time = time.time()
metrics = engine.run_comparison(X=X, y=y, epochs=100, batch_size=32, verbose=True)
elapsed = time.time() - start_time
print(f"\nComplete in {elapsed:.2f}s")

os.makedirs("reports", exist_ok=True)
metrics.export_json("reports/comparison_results_v2_scale_bias.json")

summary = metrics.generate_summary()
print("\n" + "=" * 80)
print("RESULTS SUMMARY (v2, scale+bias fix)")
print("=" * 80)
print(f"Method A - Final Loss: {summary['method_a']['final_loss']:.6f}, Accuracy: {summary['method_a']['final_accuracy']:.4f}")
print(f"Method B - Final Loss: {summary['method_b']['final_loss']:.6f}, Accuracy: {summary['method_b']['final_accuracy']:.4f}")
print(f"Loss change: {summary['improvements']['loss_change_percent']:+.2f}%")
print(f"Accuracy change: {summary['improvements']['accuracy_change_percent']:+.2f}%")
print("=" * 80)
