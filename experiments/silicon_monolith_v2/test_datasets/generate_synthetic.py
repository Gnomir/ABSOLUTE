"""
Generate synthetic dataset for comparison experiment

Creates controlled test data with known properties
to fairly evaluate both training methods.
"""

import numpy as np
import argparse
import os


def generate_synthetic_dataset(
    n_samples: int = 10000,
    n_features: int = 64,
    n_classes: int = 10,
    noise_level: float = 0.1,
    output_path: str = "test_datasets/synthetic/dataset.npy"
):
    """
    Generate synthetic dataset with controlled complexity

    Args:
        n_samples: Number of samples
        n_features: Number of features (dimensions)
        n_classes: Number of classes (for classification)
        noise_level: Amount of noise to add
        output_path: Path to save dataset
    """
    print(f"Generating synthetic dataset:")
    print(f"  Samples:  {n_samples}")
    print(f"  Features: {n_features}")
    print(f"  Classes:  {n_classes}")
    print(f"  Noise:    {noise_level}")

    np.random.seed(42)

    # Generate features
    X = np.random.randn(n_samples, n_features).astype(np.float32)

    # Generate true weights (for regression)
    true_weights = np.random.randn(n_features).astype(np.float32)
    true_weights = true_weights / (np.linalg.norm(true_weights) + 1e-8)

    # Generate targets with non-linear relationship
    y = np.dot(X, true_weights)

    # Add noise
    noise = np.random.randn(n_samples).astype(np.float32) * noise_level
    y = y + noise

    # Normalize targets to [0, 1]
    y_min, y_max = y.min(), y.max()
    y = (y - y_min) / (y_max - y_min + 1e-8)

    # Save dataset
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    np.savez_compressed(
        output_path,
        X=X,
        y=y,
        true_weights=true_weights,
        metadata={
            'n_samples': n_samples,
            'n_features': n_features,
            'noise_level': noise_level,
        }
    )

    print(f"\nDataset saved to: {output_path}")
    print(f"  X shape: {X.shape}")
    print(f"  y shape: {y.shape}")
    print(f"  y range: [{y.min():.4f}, {y.max():.4f}]")

    return X, y, true_weights


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic dataset")
    parser.add_argument("--samples", type=int,
                        default=10000, help="Number of samples")
    parser.add_argument("--features", type=int, default=64,
                        help="Number of features")
    parser.add_argument("--noise", type=float, default=0.1, help="Noise level")
    parser.add_argument("--output", type=str, default="test_datasets/synthetic/dataset.npy",
                        help="Output path")

    args = parser.parse_args()

    generate_synthetic_dataset(
        n_samples=args.samples,
        n_features=args.features,
        noise_level=args.noise,
        output_path=args.output
    )
