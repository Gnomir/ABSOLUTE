"""
Hybrid Training Pipeline: Silicon Monolith → Method A

Paradigm:
1. Phase 1: Silicon Monolith discovers optimal architecture through self-organization
2. Phase 2: Method A fine-tunes with high-precision training

This combines:
- Architecture search capability of Silicon Monolith
- High accuracy of traditional SGD training
- Interpretable symmetric structures
- Production-ready deterministic models
"""

from experiments.silicon_monolith_v2.method_a_current.trainer import ExistingTrainer
from experiments.silicon_monolith_v2.method_b_monolith_v21.trainer import SiliconMonolithV21
import numpy as np
import time
import json
from typing import Dict, Any, List, Tuple, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class HybridPipelineConfig:
    """Configuration for hybrid pipeline"""

    def __init__(
        self,
        # Phase 1: Silicon Monolith
        monolith_epochs: int = 500,
        monolith_K: int = 8,
        target_symmetry: float = 0.85,

        # Phase 2: Method A
        training_epochs: int = 100,
        learning_rate: float = 0.001,
        batch_size: int = 32,

        # Pipeline
        # 'binary_mask' or 'multi_binary'
        architecture_extraction_method: str = 'binary_mask',
        verbose: bool = True
    ):
        self.monolith_epochs = monolith_epochs
        self.monolith_K = monolith_K
        self.target_symmetry = target_symmetry

        self.training_epochs = training_epochs
        self.learning_rate = learning_rate
        self.batch_size = batch_size

        self.architecture_extraction_method = architecture_extraction_method
        self.verbose = verbose


class ArchitectureExtractor:
    """Extract architecture from Silicon Monolith's self-organized state"""

    @staticmethod
    def extract_binary_mask(shadow_weights: np.ndarray, threshold: float = 0.0) -> np.ndarray:
        """
        Extract binary architecture mask from shadow weights

        Returns: Binary mask indicating important features (+1/-1)
        """
        mask = np.where(shadow_weights > threshold, 1, -1)
        return mask

    @staticmethod
    def extract_multi_binary(mbd, K: int = 8) -> List[np.ndarray]:
        """
        Extract multi-binary decomposition matrices

        Returns: List of K binary matrices
        """
        return mbd.binary_matrices.copy()

    @staticmethod
    def extract_importance_scores(shadow_weights: np.ndarray) -> np.ndarray:
        """
        Extract feature importance scores from shadow weights magnitude

        Returns: Importance score for each dimension
        """
        return np.abs(shadow_weights)

    @staticmethod
    def create_architecture_summary(
        shadow_weights: np.ndarray,
        symmetry: float,
        loss: float,
        epoch: int
    ) -> Dict[str, Any]:
        """Create comprehensive architecture summary"""
        importance = ArchitectureExtractor.extract_importance_scores(
            shadow_weights)

        return {
            'dimension': len(shadow_weights),
            'symmetry': symmetry,
            'final_loss': loss,
            'search_epochs': epoch,
            'mean_importance': float(np.mean(importance)),
            'std_importance': float(np.std(importance)),
            'top_10_percent_features': int(np.sum(importance > np.percentile(importance, 90))),
            'sparsity': float(np.sum(np.abs(shadow_weights) < 0.01) / len(shadow_weights)),
            'architecture_hash': hash(shadow_weights.tobytes()) % (10**8)
        }


class HybridTrainer:
    """
    Hybrid Training Pipeline

    Combines Silicon Monolith architecture search with high-precision training.
    """

    def __init__(self, config: HybridPipelineConfig = None):
        self.config = config or HybridPipelineConfig()

        # Phase 1 components
        self.monolith_trainer = None
        self.architecture = None
        self.architecture_summary = None

        # Phase 2 components
        self.production_trainer = None
        self.training_history = None

        # Metrics
        self.pipeline_metrics = {
            'phase1_time': 0.0,
            'phase2_time': 0.0,
            'total_time': 0.0,
            'phase1_symmetry': 0.0,
            'phase1_loss': 0.0,
            'phase2_final_loss': 0.0,
            'phase2_final_accuracy': 0.0,
        }

    def phase1_architecture_search(
        self,
        X: np.ndarray,
        y: np.ndarray
    ) -> Dict[str, Any]:
        """
        Phase 1: Use Silicon Monolith to discover optimal architecture

        Returns: Architecture configuration
        """
        if self.config.verbose:
            print("\n" + "=" * 100)
            print("PHASE 1: ARCHITECTURE SEARCH (Silicon Monolith v2.1.0)")
            print("=" * 100)
            print(f"  Input: {X.shape[0]} samples, {X.shape[1]} features")
            print(f"  Target symmetry: {self.config.target_symmetry}")
            print(f"  Max epochs: {self.config.monolith_epochs}")
            print()

        start_time = time.time()

        # Initialize Silicon Monolith
        self.monolith_trainer = SiliconMonolithV21(config={
            'dimension': X.shape[1],
            'learning_rate': self.config.learning_rate,
            'epochs': self.config.monolith_epochs,
            'K': self.config.monolith_K,
        })

        # Run architecture search
        n_samples = X.shape[0]

        for epoch in range(self.config.monolith_epochs):
            # Shuffle data
            indices = np.random.permutation(n_samples)
            X_shuffled = X[indices]
            y_shuffled = y[indices]

            # Mini-batch training
            for i in range(0, n_samples, self.config.batch_size):
                X_batch = X_shuffled[i:i+self.config.batch_size]
                y_batch = y_shuffled[i:i+self.config.batch_size]

                self.monolith_trainer.train_step(X_batch, y_batch)

            # Check if we reached target symmetry
            if epoch % 50 == 0 and self.config.verbose:
                current_symmetry = self.monolith_trainer.symmetry_history[-1]
                current_loss = self.monolith_trainer.loss_history[-1]

                print(f"  Epoch {epoch:4d}/{self.config.monolith_epochs} - "
                      f"Loss: {current_loss:.6f}, Symmetry: {current_symmetry:.3f}")

                # Early stopping if symmetry target reached
                if current_symmetry >= self.config.target_symmetry and epoch > 100:
                    if self.config.verbose:
                        print(
                            f"  ✓ Target symmetry {self.config.target_symmetry} reached!")
                    break

        elapsed = time.time() - start_time
        self.pipeline_metrics['phase1_time'] = elapsed

        # Extract architecture
        if self.config.architecture_extraction_method == 'binary_mask':
            self.architecture = ArchitectureExtractor.extract_binary_mask(
                self.monolith_trainer.shadow_weights
            )
        else:
            self.architecture = ArchitectureExtractor.extract_multi_binary(
                self.monolith_trainer.mbd,
                K=self.config.monolith_K
            )

        # Create architecture summary
        self.architecture_summary = ArchitectureExtractor.create_architecture_summary(
            self.monolith_trainer.shadow_weights,
            self.monolith_trainer.symmetry_history[-1],
            self.monolith_trainer.loss_history[-1],
            self.monolith_trainer.epoch
        )

        if self.config.verbose:
            print(f"\n  Phase 1 complete in {elapsed:.2f}s")
            print(f"  Architecture discovered:")
            print(f"    - Dimension: {self.architecture_summary['dimension']}")
            print(
                f"    - Symmetry: {self.architecture_summary['symmetry']:.3f}")
            print(
                f"    - Sparsity: {self.architecture_summary['sparsity']:.3f}")
            print(
                f"    - Top features: {self.architecture_summary['top_10_percent_features']}")

        return self.architecture_summary

    def phase2_high_precision_training(
        self,
        X: np.ndarray,
        y: np.ndarray,
        architecture_mask: np.ndarray = None
    ) -> Dict[str, list]:
        """
        Phase 2: High-precision training using discovered architecture

        Args:
            X: Training features
            y: Training targets
            architecture_mask: Optional mask from Phase 1 (if None, uses discovered architecture)

        Returns: Training history
        """
        if self.config.verbose:
            print("\n" + "=" * 100)
            print("PHASE 2: HIGH-PRECISION TRAINING (Method A - SGD)")
            print("=" * 100)
            print(
                f"  Architecture: From Phase 1 (Symmetry={self.architecture_summary['symmetry']:.3f})")
            print(f"  Training epochs: {self.config.training_epochs}")
            print(f"  Learning rate: {self.config.learning_rate}")
            print()

        start_time = time.time()

        # Initialize production trainer
        self.production_trainer = ExistingTrainer(config={
            'learning_rate': self.config.learning_rate,
        })

        # Initialize weights using architecture from Phase 1
        if architecture_mask is None:
            architecture_mask = self.architecture

        # Smart initialization: use architecture to guide weight initialization
        if isinstance(architecture_mask, np.ndarray) and architecture_mask.ndim == 1:
            # Binary mask: use as initialization pattern
            initial_weights = architecture_mask.astype(
                np.float32) * 0.01  # Small random perturbation
            self.production_trainer.weights = initial_weights.copy()
        else:
            # Default initialization
            self.production_trainer.initialize_weights(X.shape[1])

        # High-precision training
        n_samples = X.shape[0]
        self.training_history = {
            'loss': [],
            'accuracy': [],
            'gradient_norm': [],
        }

        for epoch in range(self.config.training_epochs):
            # Shuffle data
            indices = np.random.permutation(n_samples)
            X_shuffled = X[indices]
            y_shuffled = y[indices]

            epoch_losses = []
            epoch_accuracies = []

            # Mini-batch training
            for i in range(0, n_samples, self.config.batch_size):
                X_batch = X_shuffled[i:i+self.config.batch_size]
                y_batch = y_shuffled[i:i+self.config.batch_size]

                metrics = self.production_trainer.train_step(X_batch, y_batch)
                epoch_losses.append(metrics['loss'])
                epoch_accuracies.append(metrics['accuracy'])
                self.training_history['gradient_norm'].append(
                    metrics['gradient_norm'])

            self.training_history['loss'].append(np.mean(epoch_losses))
            self.training_history['accuracy'].append(np.mean(epoch_accuracies))

            # Log progress
            if epoch % 10 == 0 and self.config.verbose:
                avg_loss = np.mean(epoch_losses)
                avg_accuracy = np.mean(epoch_accuracies)

                print(f"  Epoch {epoch:4d}/{self.config.training_epochs} - "
                      f"Loss: {avg_loss:.6f}, Accuracy: {avg_accuracy:.4f}")

        elapsed = time.time() - start_time
        self.pipeline_metrics['phase2_time'] = elapsed
        self.pipeline_metrics['phase2_final_loss'] = self.training_history['loss'][-1]
        self.pipeline_metrics['phase2_final_accuracy'] = self.training_history['accuracy'][-1]

        if self.config.verbose:
            print(f"\n  Phase 2 complete in {elapsed:.2f}s")
            print(f"  Final loss: {self.training_history['loss'][-1]:.6f}")
            print(
                f"  Final accuracy: {self.training_history['accuracy'][-1]:.4f}")

        return self.training_history

    def run_pipeline(
        self,
        X: np.ndarray,
        y: np.ndarray
    ) -> Dict[str, Any]:
        """
        Run complete hybrid pipeline

        Returns: Comprehensive results
        """
        total_start = time.time()

        # Phase 1: Architecture Search
        architecture = self.phase1_architecture_search(X, y)

        # Phase 2: High-Precision Training
        training_history = self.phase2_high_precision_training(X, y)

        total_elapsed = time.time() - total_start
        self.pipeline_metrics['total_time'] = total_elapsed

        # Compile final results
        results = {
            'architecture': architecture,
            'training_summary': {
                'final_loss': self.training_history['loss'][-1],
                'final_accuracy': self.training_history['accuracy'][-1],
                'total_epochs': self.config.training_epochs,
            },
            'pipeline_metrics': self.pipeline_metrics,
            'history': self.training_history,
        }

        if self.config.verbose:
            print("\n" + "=" * 100)
            print("HYBRID PIPELINE COMPLETE — FINAL RESULTS")
            print("=" * 100)
            print(
                f"\n  Phase 1 (Architecture Search): {self.pipeline_metrics['phase1_time']:.2f}s")
            print(
                f"    - Symmetry achieved: {self.pipeline_metrics['phase1_symmetry']:.3f}")
            print(
                f"    - Architecture loss: {self.pipeline_metrics['phase1_loss']:.6f}")
            print(
                f"\n  Phase 2 (High-Precision Training): {self.pipeline_metrics['phase2_time']:.2f}s")
            print(
                f"    - Final loss: {self.pipeline_metrics['phase2_final_loss']:.6f}")
            print(
                f"    - Final accuracy: {self.pipeline_metrics['phase2_final_accuracy']:.4f}")
            print(f"\n  Total pipeline time: {total_elapsed:.2f}s")
            print("=" * 100)

        return results

    def export_results(self, filepath: str):
        """Export pipeline results to JSON"""
        # Convert numpy types to native Python types
        def convert_to_serializable(obj):
            if hasattr(obj, 'item'):  # numpy scalar
                return obj.item()
            elif hasattr(obj, 'tolist'):  # numpy array
                return obj.tolist()
            elif isinstance(obj, dict):
                return {k: convert_to_serializable(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_to_serializable(item) for item in obj]
            else:
                return obj

        results = {
            'config': {
                'monolith_epochs': self.config.monolith_epochs,
                'monolith_K': self.config.monolith_K,
                'target_symmetry': self.config.target_symmetry,
                'training_epochs': self.config.training_epochs,
                'learning_rate': self.config.learning_rate,
            },
            'architecture': convert_to_serializable(self.architecture_summary),
            'metrics': convert_to_serializable(self.pipeline_metrics),
            'training_history': {
                'loss': [float(x) for x in self.training_history['loss']],
                'accuracy': [float(x) for x in self.training_history['accuracy']],
            } if self.training_history else None,
        }

        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        with open(filepath, 'w') as f:
            json.dump(results, f, indent=2)

        print(f"[Pipeline] Results exported to {filepath}")
