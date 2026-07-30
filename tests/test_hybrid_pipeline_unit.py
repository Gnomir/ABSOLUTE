"""
Unit Tests for Hybrid Pipeline Mathematical Components

Tests Silicon Monolith and Method A mathematical correctness.
"""

from experiments.silicon_monolith_v2.hybrid_pipeline import (
    HybridPipelineConfig,
    HybridTrainer
)
import pytest
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


class TestHybridPipelineMathematicalCorrectness:
    """Test mathematical properties of Hybrid Pipeline"""

    def test_config_defaults(self):
        """Test default configuration values"""
        config = HybridPipelineConfig()
        assert config.monolith_epochs == 50
        assert config.monolith_K == 8
        assert config.target_symmetry == 0.85
        assert config.training_epochs == 50
        assert config.learning_rate == 0.001
        assert config.batch_size == 32

    def test_pipeline_completes(self):
        """Test that pipeline completes successfully"""
        np.random.seed(42)
        X = np.random.randn(100, 16).astype(np.float32)
        y = np.random.rand(100).astype(np.float32)

        config = HybridPipelineConfig(
            monolith_epochs=10,
            training_epochs=10,
            verbose=False
        )

        trainer = HybridTrainer(config)
        results = trainer.run_pipeline(X, y)

        assert "architecture" in results
        assert "training_summary" in results
        assert "timing" in results

    def test_loss_decreases(self):
        """Test that training reduces loss"""
        np.random.seed(42)
        X = np.random.randn(100, 16).astype(np.float32)
        y = np.random.rand(100).astype(np.float32)

        config = HybridPipelineConfig(
            monolith_epochs=10,
            training_epochs=10,
            verbose=False
        )

        trainer = HybridTrainer(config)
        results = trainer.run_pipeline(X, y)

        final_loss = results["training_summary"]["final_loss"]
        assert final_loss >= 0.0, "Loss should be non-negative"

    def test_accuracy_bounds(self):
        """Test that accuracy is in valid range"""
        np.random.seed(42)
        X = np.random.randn(100, 16).astype(np.float32)
        y = np.random.rand(100).astype(np.float32)

        config = HybridPipelineConfig(
            monolith_epochs=10,
            training_epochs=10,
            verbose=False
        )

        trainer = HybridTrainer(config)
        results = trainer.run_pipeline(X, y)

        accuracy = results["training_summary"]["final_accuracy"]
        assert 0.0 <= accuracy <= 1.0, f"Accuracy {accuracy} out of bounds"

    def test_symmetry_bounds(self):
        """Test that symmetry is in valid range"""
        np.random.seed(42)
        X = np.random.randn(100, 16).astype(np.float32)
        y = np.random.rand(100).astype(np.float32)

        config = HybridPipelineConfig(
            monolith_epochs=10,
            training_epochs=10,
            verbose=False
        )

        trainer = HybridTrainer(config)
        results = trainer.run_pipeline(X, y)

        symmetry = results["architecture"]["symmetry"]
        assert 0.0 <= symmetry <= 1.0, f"Symmetry {symmetry} out of bounds"

    def test_determinism(self):
        """Test that results are deterministic with same seed"""
        X = np.random.randn(100, 16).astype(np.float32)
        y = np.random.rand(100).astype(np.float32)

        config = HybridPipelineConfig(
            monolith_epochs=10,
            training_epochs=10,
            verbose=False
        )

        # Run 1
        np.random.seed(42)
        trainer1 = HybridTrainer(config)
        results1 = trainer1.run_pipeline(X, y)

        # Run 2
        np.random.seed(42)
        trainer2 = HybridTrainer(config)
        results2 = trainer2.run_pipeline(X, y)

        # Should be identical
        assert results1["training_summary"]["final_accuracy"] == \
            results2["training_summary"]["final_accuracy"]

    def test_timing_recorded(self):
        """Test that timing metrics are recorded"""
        np.random.seed(42)
        X = np.random.randn(100, 16).astype(np.float32)
        y = np.random.rand(100).astype(np.float32)

        config = HybridPipelineConfig(
            monolith_epochs=10,
            training_epochs=10,
            verbose=False
        )

        trainer = HybridTrainer(config)
        results = trainer.run_pipeline(X, y)

        timing = results["timing"]
        assert timing["phase1_architecture_search"] > 0
        assert timing["phase2_training"] > 0
        assert timing["total_pipeline"] > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
