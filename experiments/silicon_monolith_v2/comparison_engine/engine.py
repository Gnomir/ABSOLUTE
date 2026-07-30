"""
Comparison Engine: Parallel Execution of Method A vs Method B

Runs BOTH training methods simultaneously on identical data
for fair comparison without affecting production system.
"""

import numpy as np
import time
import json
from typing import Dict, Any, List
from method_a_current.trainer import ExistingTrainer
from method_b_monolith.trainer import SiliconMonolithTrainer


class ComparisonMetrics:
    """Collects and analyzes metrics from both methods"""
    
    def __init__(self):
        self.method_a_metrics = {
            'loss': [],
            'accuracy': [],
            'time_per_step': [],
            'gradient_norm': [],
        }
        
        self.method_b_metrics = {
            'loss': [],
            'accuracy': [],
            'time_per_step': [],
            'gradient_norm': [],
            'entropy': [],
            'symmetry_ratio': [],
            'p_regulator': [],
        }
        
        self.epoch_count = 0
    
    def record(self, metrics_a: Dict[str, float], metrics_b: Dict[str, float], time_a: float, time_b: float):
        """Record metrics from one step of both methods"""
        self.method_a_metrics['loss'].append(metrics_a['loss'])
        self.method_a_metrics['accuracy'].append(metrics_a['accuracy'])
        self.method_a_metrics['time_per_step'].append(time_a)
        self.method_a_metrics['gradient_norm'].append(metrics_a['gradient_norm'])
        
        self.method_b_metrics['loss'].append(metrics_b['loss'])
        self.method_b_metrics['accuracy'].append(metrics_b['accuracy'])
        self.method_b_metrics['time_per_step'].append(time_b)
        self.method_b_metrics['gradient_norm'].append(metrics_b['gradient_norm'])
        self.method_b_metrics['entropy'].append(metrics_b.get('entropy', 0))
        self.method_b_metrics['symmetry_ratio'].append(metrics_b.get('symmetry_ratio', 0))
        self.method_b_metrics['p_regulator'].append(metrics_b.get('p_regulator', 0))
        
        self.epoch_count += 1
    
    def generate_summary(self) -> Dict[str, Any]:
        """Generate comparison summary"""
        summary = {
            'total_epochs': self.epoch_count,
            'method_a': {
                'final_loss': float(np.mean(self.method_a_metrics['loss'][-10:])),  # Last 10 epochs
                'final_accuracy': float(np.mean(self.method_a_metrics['accuracy'][-10:])),
                'avg_time_per_step': float(np.mean(self.method_a_metrics['time_per_step'])),
                'max_gradient_norm': float(np.max(self.method_a_metrics['gradient_norm'])),
                'loss_variance': float(np.var(self.method_a_metrics['loss'])),
                'epochs_to_95_accuracy': self._find_epochs_to_threshold(
                    self.method_a_metrics['accuracy'], 0.95
                ),
            },
            'method_b': {
                'final_loss': float(np.mean(self.method_b_metrics['loss'][-10:])),
                'final_accuracy': float(np.mean(self.method_b_metrics['accuracy'][-10:])),
                'avg_time_per_step': float(np.mean(self.method_b_metrics['time_per_step'])),
                'max_gradient_norm': float(np.max(self.method_b_metrics['gradient_norm'])),
                'loss_variance': float(np.var(self.method_b_metrics['loss'])),
                'final_entropy': float(np.mean(self.method_b_metrics['entropy'][-10:])),
                'final_symmetry': float(np.mean(self.method_b_metrics['symmetry_ratio'][-10:])),
                'epochs_to_95_accuracy': self._find_epochs_to_threshold(
                    self.method_b_metrics['accuracy'], 0.95
                ),
            },
        }
        
        # Compute improvements
        loss_improvement = (
            (summary['method_a']['final_loss'] - summary['method_b']['final_loss']) /
            summary['method_a']['final_loss'] * 100
        )
        accuracy_improvement = (
            (summary['method_b']['final_accuracy'] - summary['method_a']['final_accuracy']) /
            summary['method_a']['final_accuracy'] * 100
        )
        speed_improvement = (
            (summary['method_a']['avg_time_per_step'] - summary['method_b']['avg_time_per_step']) /
            summary['method_a']['avg_time_per_step'] * 100
        )
        
        summary['improvements'] = {
            'loss_change_percent': float(loss_improvement),
            'accuracy_change_percent': float(accuracy_improvement),
            'speed_change_percent': float(speed_improvement),
            'method_b_faster': speed_improvement > 0,
            'method_b_more_accurate': accuracy_improvement > 0,
        }
        
        return summary
    
    def _find_epochs_to_threshold(self, values: List[float], threshold: float) -> int:
        """Find first epoch where value exceeds threshold"""
        for i, val in enumerate(values):
            if val >= threshold:
                return i + 1
        return -1  # Threshold not reached
    
    def export_json(self, filepath: str):
        """Export metrics to JSON"""
        data = {
            'summary': self.generate_summary(),
            'method_a_detailed': {
                k: [float(x) for x in v]
                for k, v in self.method_a_metrics.items()
            },
            'method_b_detailed': {
                k: [float(x) for x in v]
                for k, v in self.method_b_metrics.items()
            },
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"[Comparison] Metrics exported to {filepath}")


class ComparisonEngine:
    """
    Parallel comparison engine
    
    Runs Method A and Method B simultaneously on identical data
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.dimension = self.config.get('dimension', 64)
        self.metrics = ComparisonMetrics()
    
    def run_comparison(
        self,
        X: np.ndarray,
        y: np.ndarray,
        epochs: int = 100,
        batch_size: int = 32,
        verbose: bool = True
    ) -> ComparisonMetrics:
        """
        Run parallel comparison of Method A vs Method B
        
        Args:
            X: Input features
            y: Target values
            epochs: Number of training epochs
            batch_size: Mini-batch size
            verbose: Print progress
        
        Returns:
            ComparisonMetrics object with all results
        """
        print("=" * 80)
        print("SILICON MONOLITH v2.0.0 - COMPARATIVE EXPERIMENT")
        print("=" * 80)
        print(f"Dataset: {X.shape[0]} samples, {X.shape[1]} features")
        print(f"Epochs: {epochs}, Batch size: {batch_size}")
        print("=" * 80)
        
        # Initialize both trainers
        method_a = ExistingTrainer(config={'learning_rate': 0.001})
        method_a.initialize_weights(X.shape[1])
        
        method_b = SiliconMonolithTrainer(config={
            'dimension': X.shape[1],
            'learning_rate': 0.001,
            'topological_lambda': 0.001,
            'epochs': epochs,
        })
        
        # Ensure identical starting conditions
        np.random.seed(42)
        n_samples = X.shape[0]
        
        if verbose:
            print("\nStarting parallel training...\n")
        
        # Run both methods step-by-step
        for epoch in range(epochs):
            # Shuffle (same seed for both)
            np.random.seed(epoch)
            indices = np.random.permutation(n_samples)
            X_shuffled = X[indices]
            y_shuffled = y[indices]
            
            epoch_metrics_a = []
            epoch_metrics_b = []
            
            # Process mini-batches
            for i in range(0, n_samples, batch_size):
                X_batch = X_shuffled[i:i+batch_size]
                y_batch = y_shuffled[i:i+batch_size]
                
                # Method A: Current Production
                start_a = time.time()
                metrics_a = method_a.train_step(X_batch, y_batch)
                time_a = time.time() - start_a
                
                # Method B: Silicon Monolith v2.0.0
                start_b = time.time()
                metrics_b = method_b.train_step(X_batch, y_batch)
                time_b = time.time() - start_b
                
                # Record metrics
                self.metrics.record(metrics_a, metrics_b, time_a, time_b)
                epoch_metrics_a.append(metrics_a)
                epoch_metrics_b.append(metrics_b)
            
            # Log progress
            if verbose and epoch % 10 == 0:
                avg_loss_a = np.mean([m['loss'] for m in epoch_metrics_a])
                avg_acc_a = np.mean([m['accuracy'] for m in epoch_metrics_a])
                avg_loss_b = np.mean([m['loss'] for m in epoch_metrics_b])
                avg_acc_b = np.mean([m['accuracy'] for m in epoch_metrics_b])
                entropy_b = np.mean([m.get('entropy', 0) for m in epoch_metrics_b])
                symmetry_b = np.mean([m.get('symmetry_ratio', 0) for m in epoch_metrics_b])
                
                print(f"Epoch {epoch:4d}/{epochs}")
                print(f"  Method A (Current):  Loss={avg_loss_a:.6f}, Acc={avg_acc_a:.4f}, Time={time_a*1000:.2f}ms")
                print(f"  Method B (Monolith): Loss={avg_loss_b:.6f}, Acc={avg_acc_b:.4f}, Time={time_b*1000:.2f}ms")
                print(f"  Silicon Monolith:    Entropy={entropy_b:.2e}, Symmetry={symmetry_b:.3f}")
                print()
        
        # Generate summary
        summary = self.metrics.generate_summary()
        
        print("=" * 80)
        print("COMPARISON RESULTS")
        print("=" * 80)
        print(f"Method A (Current Production):")
        print(f"  Final Loss:     {summary['method_a']['final_loss']:.6f}")
        print(f"  Final Accuracy: {summary['method_a']['final_accuracy']:.4f}")
        print(f"  Avg Time/Step:  {summary['method_a']['avg_time_per_step']*1000:.2f}ms")
        print()
        print(f"Method B (Silicon Monolith v2.0.0):")
        print(f"  Final Loss:     {summary['method_b']['final_loss']:.6f}")
        print(f"  Final Accuracy: {summary['method_b']['final_accuracy']:.4f}")
        print(f"  Avg Time/Step:  {summary['method_b']['avg_time_per_step']*1000:.2f}ms")
        print(f"  Final Entropy:  {summary['method_b']['final_entropy']:.2e}")
        print(f"  Final Symmetry: {summary['method_b']['final_symmetry']:.3f}")
        print()
        print("IMPROVEMENTS (Method B vs Method A):")
        print(f"  Loss:     {summary['improvements']['loss_change_percent']:+.2f}%")
        print(f"  Accuracy: {summary['improvements']['accuracy_change_percent']:+.2f}%")
        print(f"  Speed:    {summary['improvements']['speed_change_percent']:+.2f}%")
        print("=" * 80)
        
        return self.metrics
