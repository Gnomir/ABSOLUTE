"""
Three-Way Comparison Engine: Method A vs Method B v2.0.0 vs Method B v2.1.0

Compares:
1. Method A: Current Production (SGD)
2. Method B v2.0.0: Original Silicon Monolith (failed)
3. Method B v2.1.0: Fixed Silicon Monolith (MBD + ATB + LGTP)
"""

import numpy as np
import time
import json
from typing import Dict, Any, List
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from method_a_current.trainer import ExistingTrainer
from method_b_monolith.trainer import SiliconMonolithTrainer
from method_b_monolith_v21.trainer import SiliconMonolithV21


class ThreeWayComparisonMetrics:
    """Collects metrics from all three methods"""
    
    def __init__(self):
        self.metrics = {
            'method_a': {'loss': [], 'accuracy': [], 'time': [], 'grad_norm': []},
            'method_b_v20': {'loss': [], 'accuracy': [], 'time': [], 'grad_norm': [], 
                            'entropy': [], 'symmetry': []},
            'method_b_v21': {'loss': [], 'accuracy': [], 'time': [], 'grad_norm': [],
                            'threshold': [], 'lambda': [], 'symmetry': []}
        }
        self.epoch_count = 0
    
    def record(self, metrics_a, metrics_b_v20, metrics_b_v21, time_a, time_b_v20, time_b_v21):
        """Record one step from all three methods"""
        self.metrics['method_a']['loss'].append(metrics_a['loss'])
        self.metrics['method_a']['accuracy'].append(metrics_a['accuracy'])
        self.metrics['method_a']['time'].append(time_a)
        self.metrics['method_a']['grad_norm'].append(metrics_a['gradient_norm'])
        
        self.metrics['method_b_v20']['loss'].append(metrics_b_v20['loss'])
        self.metrics['method_b_v20']['accuracy'].append(metrics_b_v20['accuracy'])
        self.metrics['method_b_v20']['time'].append(time_b_v20)
        self.metrics['method_b_v20']['grad_norm'].append(metrics_b_v20['gradient_norm'])
        self.metrics['method_b_v20']['entropy'].append(metrics_b_v20.get('entropy', 0))
        self.metrics['method_b_v20']['symmetry'].append(metrics_b_v20.get('symmetry_ratio', 0))
        
        self.metrics['method_b_v21']['loss'].append(metrics_b_v21['loss'])
        self.metrics['method_b_v21']['accuracy'].append(metrics_b_v21['accuracy'])
        self.metrics['method_b_v21']['time'].append(time_b_v21)
        self.metrics['method_b_v21']['grad_norm'].append(metrics_b_v21['gradient_norm'])
        self.metrics['method_b_v21']['threshold'].append(metrics_b_v21.get('threshold', 0))
        self.metrics['method_b_v21']['lambda'].append(metrics_b_v21.get('effective_lambda', 0))
        self.metrics['method_b_v21']['symmetry'].append(metrics_b_v21.get('symmetry', 0))
        
        self.epoch_count += 1
    
    def generate_summary(self) -> Dict[str, Any]:
        """Generate comparison summary"""
        def avg_last(lst, n=10):
            return float(np.mean(lst[-n:])) if lst else 0.0
        
        summary = {
            'total_epochs': self.epoch_count,
            'method_a': {
                'final_loss': avg_last(self.metrics['method_a']['loss']),
                'final_accuracy': avg_last(self.metrics['method_a']['accuracy']),
                'avg_time': float(np.mean(self.metrics['method_a']['time'])),
            },
            'method_b_v20': {
                'final_loss': avg_last(self.metrics['method_b_v20']['loss']),
                'final_accuracy': avg_last(self.metrics['method_b_v20']['accuracy']),
                'avg_time': float(np.mean(self.metrics['method_b_v20']['time'])),
                'final_entropy': avg_last(self.metrics['method_b_v20']['entropy']),
                'final_symmetry': avg_last(self.metrics['method_b_v20']['symmetry']),
            },
            'method_b_v21': {
                'final_loss': avg_last(self.metrics['method_b_v21']['loss']),
                'final_accuracy': avg_last(self.metrics['method_b_v21']['accuracy']),
                'avg_time': float(np.mean(self.metrics['method_b_v21']['time'])),
                'final_threshold': avg_last(self.metrics['method_b_v21']['threshold']),
                'final_lambda': avg_last(self.metrics['method_b_v21']['lambda']),
                'final_symmetry': avg_last(self.metrics['method_b_v21']['symmetry']),
            }
        }
        
        # Compute improvements relative to Method A
        loss_improvement_v20 = (summary['method_a']['final_loss'] - summary['method_b_v20']['final_loss']) / \
                              (summary['method_a']['final_loss'] + 1e-8) * 100
        loss_improvement_v21 = (summary['method_a']['final_loss'] - summary['method_b_v21']['final_loss']) / \
                              (summary['method_a']['final_loss'] + 1e-8) * 100
        
        summary['improvements'] = {
            'v20_vs_a_loss': loss_improvement_v20,
            'v21_vs_a_loss': loss_improvement_v21,
            'v21_vs_v20_loss': (summary['method_b_v20']['final_loss'] - summary['method_b_v21']['final_loss']) / \
                              (summary['method_b_v20']['final_loss'] + 1e-8) * 100,
        }
        
        return summary
    
    def export_json(self, filepath: str):
        """Export to JSON"""
        data = {
            'summary': self.generate_summary(),
            'detailed': {
                k: {mk: [float(x) for x in mv] for mk, mv in v.items()}
                for k, v in self.metrics.items()
            }
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"[Comparison] Metrics exported to {filepath}")


class ThreeWayComparisonEngine:
    """Run all three methods simultaneously"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.dimension = self.config.get('dimension', 64)
        self.metrics = ThreeWayComparisonMetrics()
    
    def run_comparison(self, X: np.ndarray, y: np.ndarray, 
                      epochs: int = 100, batch_size: int = 32,
                      verbose: bool = True) -> ThreeWayComparisonMetrics:
        """Run three-way comparison"""
        print("=" * 100)
        print("THREE-WAY COMPARISON: Method A vs Method B v2.0.0 vs Method B v2.1.0")
        print("=" * 100)
        print(f"Dataset: {X.shape[0]} samples, {X.shape[1]} features")
        print(f"Epochs: {epochs}, Batch size: {batch_size}")
        print("=" * 100)
        print()
        
        # Initialize all three trainers
        method_a = ExistingTrainer(config={'learning_rate': 0.001})
        method_a.initialize_weights(X.shape[1])
        
        method_b_v20 = SiliconMonolithTrainer(config={
            'dimension': X.shape[1],
            'learning_rate': 0.001,
            'topological_lambda': 0.001,
            'epochs': epochs,
        })
        
        method_b_v21 = SiliconMonolithV21(config={
            'dimension': X.shape[1],
            'learning_rate': 0.001,
            'epochs': epochs,
            'K': 8,  # Multi-binary decomposition
        })
        
        np.random.seed(42)
        n_samples = X.shape[0]
        
        if verbose:
            print("Starting three-way parallel training...\n")
        
        for epoch in range(epochs):
            np.random.seed(epoch)
            indices = np.random.permutation(n_samples)
            X_shuffled = X[indices]
            y_shuffled = y[indices]
            
            for i in range(0, n_samples, batch_size):
                X_batch = X_shuffled[i:i+batch_size]
                y_batch = y_shuffled[i:i+batch_size]
                
                # Method A
                start_a = time.time()
                metrics_a = method_a.train_step(X_batch, y_batch)
                time_a = time.time() - start_a
                
                # Method B v2.0.0
                start_b_v20 = time.time()
                metrics_b_v20 = method_b_v20.train_step(X_batch, y_batch)
                time_b_v20 = time.time() - start_b_v20
                
                # Method B v2.1.0
                start_b_v21 = time.time()
                metrics_b_v21 = method_b_v21.train_step(X_batch, y_batch)
                time_b_v21 = time.time() - start_b_v21
                
                self.metrics.record(metrics_a, metrics_b_v20, metrics_b_v21, 
                                  time_a, time_b_v20, time_b_v21)
            
            if verbose and epoch % 10 == 0:
                loss_a = np.mean(self.metrics.metrics['method_a']['loss'][-batch_size:])
                loss_v20 = np.mean(self.metrics.metrics['method_b_v20']['loss'][-batch_size:])
                loss_v21 = np.mean(self.metrics.metrics['method_b_v21']['loss'][-batch_size:])
                
                acc_a = np.mean(self.metrics.metrics['method_a']['accuracy'][-batch_size:])
                acc_v20 = np.mean(self.metrics.metrics['method_b_v20']['accuracy'][-batch_size:])
                acc_v21 = np.mean(self.metrics.metrics['method_b_v21']['accuracy'][-batch_size:])
                
                print(f"Epoch {epoch:4d}/{epochs}")
                print(f"  Method A:        Loss={loss_a:.6f}, Acc={acc_a:.4f}, Time={time_a*1000:.2f}ms")
                print(f"  Method B v2.0.0: Loss={loss_v20:.6f}, Acc={acc_v20:.4f}, Time={time_b_v20*1000:.2f}ms")
                print(f"  Method B v2.1.0: Loss={loss_v21:.6f}, Acc={acc_v21:.4f}, Time={time_b_v21*1000:.2f}ms")
                print()
        
        # Print summary
        summary = self.metrics.generate_summary()
        
        print("=" * 100)
        print("THREE-WAY COMPARISON RESULTS")
        print("=" * 100)
        print(f"\n{'Metric':<25} {'Method A':<15} {'Method B v2.0.0':<18} {'Method B v2.1.0':<18}")
        print("-" * 100)
        print(f"{'Final Loss':<25} {summary['method_a']['final_loss']:<15.6f} {summary['method_b_v20']['final_loss']:<18.6f} {summary['method_b_v21']['final_loss']:<18.6f}")
        print(f"{'Final Accuracy':<25} {summary['method_a']['final_accuracy']:<15.4f} {summary['method_b_v20']['final_accuracy']:<18.4f} {summary['method_b_v21']['final_accuracy']:<18.4f}")
        print(f"{'Avg Time/Step (ms)':<25} {summary['method_a']['avg_time']*1000:<15.2f} {summary['method_b_v20']['avg_time']*1000:<18.2f} {summary['method_b_v21']['avg_time']*1000:<18.2f}")
        print()
        print("IMPROVEMENTS:")
        print(f"  v2.0.0 vs A (loss):  {summary['improvements']['v20_vs_a_loss']:+.2f}%")
        print(f"  v2.1.0 vs A (loss):  {summary['improvements']['v21_vs_a_loss']:+.2f}%")
        print(f"  v2.1.0 vs v2.0.0:    {summary['improvements']['v21_vs_v20_loss']:+.2f}%")
        print("=" * 100)
        
        return self.metrics
