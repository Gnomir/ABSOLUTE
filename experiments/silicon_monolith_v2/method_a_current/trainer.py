"""
Method A: Existing Training Method (Current Production System)

This is a COPY of the current training method from A.B.S.O.L.U.T.E.
DO NOT modify the original system - this is for comparison only.

Purpose: Baseline for comparing against Silicon Monolith v2.0.0
"""

import numpy as np
from typing import Tuple, Dict, Any


class ExistingTrainer:
    """
    Current production training method.
    
    Uses standard gradient descent with existing optimization.
    This serves as the baseline for comparison.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.learning_rate = self.config.get('learning_rate', 0.001)
        self.weights = None
        self.bias = 0.0
        self.epoch = 0
        
        # Metrics tracking
        self.loss_history = []
        self.accuracy_history = []
        self.gradient_norms = []
    
    def initialize_weights(self, input_dim: int):
        """Initialize weights using current production strategy"""
        # Standard Xavier initialization
        limit = np.sqrt(6.0 / (input_dim + 1))
        self.weights = np.random.uniform(-limit, limit, size=input_dim)
        self.bias = 0.0
        print(f"[Method A] Initialized weights: {input_dim} dimensions")
    
    def compute_loss(self, predictions: np.ndarray, targets: np.ndarray) -> float:
        """Current loss computation (MSE)"""
        return np.mean((predictions - targets) ** 2)
    
    def compute_gradients(self, X: np.ndarray, y: np.ndarray, predictions: np.ndarray) -> Tuple[np.ndarray, float]:
        """Current gradient computation"""
        batch_size = X.shape[0]
        error = predictions - y
        
        # Gradient for weights
        grad_weights = np.dot(X.T, error) / batch_size
        
        # Gradient for bias
        grad_bias = np.mean(error)
        
        return grad_weights, grad_bias
    
    def update_weights(self, grad_weights: np.ndarray, grad_bias: float):
        """Current weight update (standard SGD)"""
        # Gradient clipping to prevent explosion
        grad_norm = np.linalg.norm(grad_weights)
        if grad_norm > 5.0:
            grad_weights = grad_weights * (5.0 / grad_norm)
        
        # Standard SGD update
        self.weights -= self.learning_rate * grad_weights
        self.bias -= self.learning_rate * grad_bias
        
        # Track gradient norms
        self.gradient_norms.append(grad_norm)
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Forward pass"""
        return np.dot(X, self.weights) + self.bias
    
    def train_step(self, X_batch: np.ndarray, y_batch: np.ndarray) -> Dict[str, float]:
        """
        Single training step (current production method)
        
        Returns:
            Dictionary with loss, accuracy, and metrics
        """
        # Forward pass
        predictions = self.predict(X_batch)
        
        # Compute loss
        loss = self.compute_loss(predictions, y_batch)
        
        # Compute accuracy
        accuracy = self.compute_accuracy(predictions, y_batch)
        
        # Compute gradients
        grad_weights, grad_bias = self.compute_gradients(X_batch, y_batch, predictions)
        
        # Update weights
        self.update_weights(grad_weights, grad_bias)
        
        # Track metrics
        self.loss_history.append(loss)
        self.accuracy_history.append(accuracy)
        self.epoch += 1
        
        return {
            'loss': loss,
            'accuracy': accuracy,
            'gradient_norm': float(np.linalg.norm(grad_weights)),
            'learning_rate': self.learning_rate,
            'epoch': self.epoch
        }
    
    def compute_accuracy(self, predictions: np.ndarray, targets: np.ndarray) -> float:
        """Simple accuracy metric"""
        # For regression: percentage within tolerance
        tolerance = 0.1
        correct = np.abs(predictions - targets) < tolerance
        return np.mean(correct)
    
    def get_state(self) -> Dict[str, Any]:
        """Get current trainer state"""
        return {
            'weights': self.weights.copy(),
            'bias': self.bias,
            'epoch': self.epoch,
            'loss_history': self.loss_history.copy(),
            'accuracy_history': self.accuracy_history.copy(),
        }
    
    def train(self, X: np.ndarray, y: np.ndarray, epochs: int = 100, batch_size: int = 32) -> Dict[str, list]:
        """
        Full training loop (current production method)
        
        Returns:
            Training history
        """
        print(f"[Method A] Starting training: {epochs} epochs, batch_size={batch_size}")
        
        n_samples = X.shape[0]
        
        for epoch in range(epochs):
            # Shuffle data
            indices = np.random.permutation(n_samples)
            X_shuffled = X[indices]
            y_shuffled = y[indices]
            
            # Mini-batch training
            epoch_losses = []
            epoch_accuracies = []
            
            for i in range(0, n_samples, batch_size):
                X_batch = X_shuffled[i:i+batch_size]
                y_batch = y_shuffled[i:i+batch_size]
                
                metrics = self.train_step(X_batch, y_batch)
                epoch_losses.append(metrics['loss'])
                epoch_accuracies.append(metrics['accuracy'])
            
            # Log every 10 epochs
            if epoch % 10 == 0:
                avg_loss = np.mean(epoch_losses)
                avg_accuracy = np.mean(epoch_accuracies)
                print(f"  Epoch {epoch:4d}/{epochs} - Loss: {avg_loss:.6f}, Accuracy: {avg_accuracy:.4f}")
        
        print(f"[Method A] Training complete. Final loss: {self.loss_history[-1]:.6f}")
        
        return {
            'loss_history': self.loss_history,
            'accuracy_history': self.accuracy_history,
            'gradient_norms': self.gradient_norms,
        }
