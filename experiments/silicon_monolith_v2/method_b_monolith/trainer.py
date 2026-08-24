"""
Method B: Silicon Monolith v2.0.0 Training Method

CORRECTED Implementation with:
1. Shadow Weights (f32 liquid → binary crystal)
2. Q-ADAM Optimizer (HYBRID: preserves Adam's second moment)
3. Entropy Cooling (cosine annealing with warm restarts)
4. Topological Pruning (CORRECTED: 64.0 normalization)
5. Output scale (alpha) + bias (2026-08-24, docs/reports/
   THEORETICAL_PARADIGMS_AUDIT_2026-08-24.md Крок 13/14): the real,
   previously-unrun comparison (reports/comparison_results.json) showed
   this trainer catastrophically failing (accuracy 1.0 -> 0.0156, loss
   0.000169 -> 66.73) versus Method A. Root cause: binary weights are
   always exactly +/-1 (np.sign(), never small-magnitude like Method
   A's Xavier init) and the forward pass had NO bias/scale term at all
   -- none of fixes 1-4 above (all about HOW to train) address WHAT the
   model can represent. Real BNN literature (XNOR-Net et al.) always
   pairs a binary weight layer with a learned per-layer scale factor;
   added here as alpha (Xavier-scaled init) + bias (zero init), trained
   by plain SGD alongside the existing Q-ADAM step for the binary
   weights -- fixes 1-4 are otherwise UNCHANGED, isolating the effect
   of this one addition.

This is a NEW experimental method - isolated from production system.
"""

import numpy as np
from typing import Tuple, Dict, Any
import math


class ShadowWeights:
    """
    Shadow Weight System: f32 liquid state → {-1, +1} binary crystal

    CORRECTION from master-class.md:
    - Added L2 regularization to prevent drift
    - Proper gradient scaling for backprop
    """

    def __init__(self, dimension: int):
        self.dimension = dimension
        self.shadow = np.random.randn(dimension).astype(
            np.float32)  # Liquid state
        self.binary = np.sign(self.shadow)  # Binary crystal {-1, +1}
        # Normalize to hypersphere
        self.shadow = self.shadow / (np.linalg.norm(self.shadow) + 1e-8)

        # Q-ADAM moments
        self.moment_first = np.zeros(dimension, dtype=np.float32)
        self.moment_second = np.zeros(dimension, dtype=np.float32)

        # Metrics
        self.crystallization_history = []

    def crystallize(self):
        """Forward pass: collapse shadow to binary"""
        self.binary = np.sign(self.shadow)
        # Handle zeros
        self.binary[self.binary == 0] = 1
        return self.binary

    def get_shadow_state(self) -> np.ndarray:
        """Get liquid state"""
        return self.shadow.copy()

    def get_binary_state(self) -> np.ndarray:
        """Get crystalline state"""
        return self.binary.copy()


class EntropyCooling:
    """
    Entropy Cooling Schedule: Simulated Annealing

    CORRECTION from master-class.md:
    - Uses cosine annealing (not linear)
    - Warm restarts to escape local minima
    - Explicit epsilon bounds: 10⁻³ → 10⁻⁹
    """

    def __init__(self, total_epochs: int, warm_restarts: bool = True):
        self.epsilon_min = 1e-9
        self.epsilon_max = 1e-3
        self.total_epochs = total_epochs
        self.warm_restarts = warm_restarts
        self.restart_period = total_epochs // 4 if warm_restarts else total_epochs
        self.current_epoch = 0

    def get_epsilon(self) -> float:
        """
        Cosine annealing: ε = ε_min + 0.5(ε_max - ε_min)(1 + cos(π·t/T))
        """
        t = self.current_epoch % self.restart_period if self.warm_restarts else self.current_epoch
        T = self.restart_period if self.warm_restarts else self.total_epochs

        epsilon = self.epsilon_min + 0.5 * (self.epsilon_max - self.epsilon_min) * \
            (1 + math.cos(math.pi * t / T))

        return max(epsilon, self.epsilon_min)  # Ensure minimum

    def step(self):
        """Advance to next epoch"""
        self.current_epoch += 1

    def is_liquid(self) -> bool:
        """High entropy state (exploration)"""
        return self.get_epsilon() > (self.epsilon_max + self.epsilon_min) / 2

    def is_crystalline(self) -> bool:
        """Low entropy state (exploitation)"""
        return self.get_epsilon() < self.epsilon_min * 10


class TopologicalPenalty:
    """
    Topological Pruning: SWAR Symmetry Penalty

    CORRECTION from master-class.md:
    - FIXED: Normalize by 64.0 (not 32.0)
    - ADDED: Spectral entropy as alternative
    - ADDED: Combined penalty (mirror + spectral)
    """

    @staticmethod
    def mirror_symmetry(mask_int: int) -> float:
        """
        Mirror symmetry penalty (CORRECTED)

        Original bug: divided by 32.0
        Fixed: divides by 64.0

        PARADIGM INSIGHT: This is where mathematical symmetry meets
        computational reality. We use pure Python int (arbitrary precision)
        instead of numpy uint64 to preserve bit manipulation semantics.
        """
        # Use pure Python int for bit operations (numpy doesn't support >> on uint64)
        left = (mask_int >> 32) & 0xFFFFFFFF
        right = mask_int & 0xFFFFFFFF

        # Reverse bits of right half using string manipulation
        # This is the "mathematical involution" — spatial reflection
        right_bin = format(right, '032b')  # 32-bit binary string
        right_rev = int(right_bin[::-1], 2)  # Reverse string → reverse bits

        # XOR and count differences (Hamming distance)
        diff = left ^ right_rev
        symmetry_diff = bin(diff).count('1')

        # FIXED: Normalize by 64.0 (full mask, not half)
        return symmetry_diff / 64.0

    @staticmethod
    def spectral_entropy(mask_int: int) -> float:
        """
        Spectral entropy penalty
        Penalizes deviation from 50% activation
        """
        mask = np.uint64(mask_int)
        pop_count = bin(int(mask)).count('1')

        p = pop_count / 64.0

        if p <= 0.0 or p >= 1.0:
            return 1.0  # Minimum entropy

        # Binary entropy: -p·log₂(p) - (1-p)·log₂(1-p)
        entropy = -(p * math.log2(p) + (1 - p) * math.log2(1 - p))

        return 1.0 - entropy  # 0 = max entropy, 1 = min entropy

    @staticmethod
    def combined_penalty(mask_int: int, mirror_weight: float = 0.5) -> float:
        """Combined penalty: mirror symmetry + spectral entropy"""
        mirror = TopologicalPenalty.mirror_symmetry(mask_int)
        spectral = TopologicalPenalty.spectral_entropy(mask_int)

        return mirror_weight * mirror + (1.0 - mirror_weight) * spectral


class QAdamOptimizer:
    """
    Q-ADAM: Quantum-Inspired Adaptive Momentum

    CORRECTION from master-class.md:
    - HYBRID approach: preserves Adam's second moment
    - Formula: Δθ = -α · m_hat · p_regulator / (√v_hat + ε)
    - Added L2 regularization to prevent drift
    """

    def __init__(self, learning_rate: float = 0.001, topological_lambda: float = 0.001):
        self.learning_rate = learning_rate
        self.beta1 = 0.9  # First moment decay
        self.beta2 = 0.999  # Second moment decay
        self.epsilon = 1e-3  # Will be updated by cooling schedule
        self.topological_lambda = topological_lambda
        self.timestep = 0

    def update(
        self,
        shadow_weights: ShadowWeights,
        gradients: np.ndarray,
        p_regulator: float,
        topology_mask: int
    ):
        """
        Q-ADAM update step (HYBRID version)

        Args:
            shadow_weights: ShadowWeights object
            gradients: Computed gradients
            p_regulator: Grover success probability (0.0 to 1.0)
            topology_mask: 64-bit architecture mask
        """
        g = gradients.astype(np.float64)

        # Update biased first moment
        shadow_weights.moment_first = (
            self.beta1 * shadow_weights.moment_first +
            (1.0 - self.beta1) * g
        ).astype(np.float32)

        # Update biased second moment (PRESERVED - unlike original document)
        shadow_weights.moment_second = (
            self.beta2 * shadow_weights.moment_second +
            (1.0 - self.beta2) * g * g
        ).astype(np.float32)

        self.timestep += 1

        # Bias correction
        m_hat = shadow_weights.moment_first / \
            (1.0 - self.beta1 ** self.timestep)
        v_hat = shadow_weights.moment_second / \
            (1.0 - self.beta2 ** self.timestep)

        # Q-ADAM: modulate with Grover amplitude
        update = (
            self.learning_rate *
            m_hat.astype(np.float64) *
            p_regulator /
            (np.sqrt(v_hat.astype(np.float64)) + self.epsilon)
        )

        # Topological penalty gradient
        topo_penalty = TopologicalPenalty.combined_penalty(topology_mask, 0.5)
        topo_grad = self.topological_lambda * topo_penalty * shadow_weights.shadow

        # Apply update
        shadow_weights.shadow -= (update + topo_grad).astype(np.float32)

        # L2 regularization (prevents drift)
        shadow_weights.shadow *= 0.999


class SiliconMonolithTrainer:
    """
    Silicon Monolith v2.0.0 Trainer (CORRECTED)

    Combines:
    - Shadow Weights (liquid → crystal)
    - Q-ADAM Optimizer (hybrid)
    - Entropy Cooling (cosine annealing)
    - Topological Pruning (corrected)
    """

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.dimension = self.config.get('dimension', 64)
        self.learning_rate = self.config.get('learning_rate', 0.001)
        self.topological_lambda = self.config.get('topological_lambda', 0.001)
        self.epochs = self.config.get('epochs', 1000)

        # Initialize components
        self.shadow_weights = ShadowWeights(self.dimension)
        self.optimizer = QAdamOptimizer(
            self.learning_rate, self.topological_lambda)
        self.cooling = EntropyCooling(self.epochs, warm_restarts=True)

        # Output scale + bias (2026-08-24 fix, see module docstring) --
        # Xavier-like init for alpha (1/sqrt(dim), matching Method A's own
        # Xavier weight scale) so the binary layer's raw +/-1 dot product
        # starts on a comparable output scale to Method A, not an arbitrary
        # one; bias starts at 0 like Method A's.
        self.alpha = 1.0 / np.sqrt(self.dimension)
        self.bias = 0.0

        # Metrics tracking
        self.loss_history = []
        self.accuracy_history = []
        self.entropy_history = []
        self.symmetry_history = []
        self.gradient_norms = []
        self.alpha_history = []
        self.bias_history = []
        self.epoch = 0

    def compute_grover_regulator(self, loss: float) -> float:
        """
        Simulate Grover success probability as regulator

        In production, this would call omega_core_native.fast_approx_phase()
        For now, we use a simplified model:
        - High loss → low p_regulator (chaotic state)
        - Low loss → high p_regulator (stable state)
        """
        # Simplified model: p = exp(-loss)
        p_regulator = np.exp(-abs(loss))
        return float(np.clip(p_regulator, 0.0, 1.0))

    def generate_topology_mask(self) -> int:
        """
        Generate 64-bit topology mask from binary weights
        For comparison, we use a simplified encoding
        """
        # Take first 64 binary weights and convert to mask
        binary_slice = self.shadow_weights.binary[:64]
        mask = 0
        for i, bit in enumerate(binary_slice):
            if bit > 0:
                mask |= (1 << i)
        return mask

    def train_step(self, X_batch: np.ndarray, y_batch: np.ndarray) -> Dict[str, float]:
        """
        Single training step (Silicon Monolith v2.0.0)
        """
        # Forward pass with binary weights
        self.shadow_weights.crystallize()
        raw_output = np.dot(
            X_batch, self.shadow_weights.binary.astype(np.float32))
        # 2026-08-24 fix: scale + bias on the binary layer's output (see
        # module docstring) -- was `predictions = raw_output` with no
        # scale/bias at all.
        predictions = self.alpha * raw_output + self.bias

        # Compute loss
        loss = np.mean((predictions - y_batch) ** 2)

        # Compute accuracy
        accuracy = np.mean(np.abs(predictions - y_batch) < 0.1)

        # Compute gradients (with Straight-Through Estimator)
        batch_size = X_batch.shape[0]
        error = predictions - y_batch
        # Chain rule through alpha: d(loss)/d(binary) = alpha * d(loss)/d(raw_output)
        gradients = self.alpha * np.dot(X_batch.T, error) / batch_size

        # Gradient clipping
        grad_norm = np.linalg.norm(gradients)
        if grad_norm > 5.0:
            gradients = gradients * (5.0 / grad_norm)

        # Plain SGD update for alpha/bias (fixes 1-4 -- Q-ADAM, cooling,
        # topology penalty, L2 reg -- are unchanged and still apply only
        # to the binary weights themselves, isolating this addition's effect)
        grad_alpha = float(np.mean(error * raw_output))
        grad_bias = float(np.mean(error))
        self.alpha -= self.learning_rate * grad_alpha
        self.bias -= self.learning_rate * grad_bias

        # Get Grover regulator
        p_regulator = self.compute_grover_regulator(loss)

        # Generate topology mask
        topology_mask = self.generate_topology_mask()

        # Q-ADAM update
        self.optimizer.epsilon = self.cooling.get_epsilon()
        self.optimizer.update(
            self.shadow_weights,
            gradients,
            p_regulator,
            topology_mask
        )

        # Track metrics
        self.loss_history.append(loss)
        self.accuracy_history.append(accuracy)
        self.entropy_history.append(self.cooling.get_epsilon())

        symmetry_mask = topology_mask
        symmetry_ratio = 1.0 - \
            TopologicalPenalty.combined_penalty(symmetry_mask, 0.5)
        self.symmetry_history.append(symmetry_ratio)
        self.gradient_norms.append(grad_norm)
        self.alpha_history.append(self.alpha)
        self.bias_history.append(self.bias)

        # Advance cooling schedule
        self.cooling.step()
        self.epoch += 1

        return {
            'loss': float(loss),
            'accuracy': float(accuracy),
            'gradient_norm': float(grad_norm),
            'entropy': float(self.cooling.get_epsilon()),
            'symmetry_ratio': float(symmetry_ratio),
            'p_regulator': float(p_regulator),
            'alpha': float(self.alpha),
            'bias': float(self.bias),
            'epoch': self.epoch
        }

    def train(self, X: np.ndarray, y: np.ndarray, epochs: int = 100, batch_size: int = 32) -> Dict[str, list]:
        """Full training loop (Silicon Monolith v2.0.0)"""
        print(
            f"[Method B] Starting Silicon Monolith v2.0.0: {epochs} epochs, batch_size={batch_size}")
        print(
            f"[Method B] Dimension: {self.dimension}, LR: {self.learning_rate}")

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
                entropy = self.cooling.get_epsilon()
                symmetry = self.symmetry_history[-1] if self.symmetry_history else 0
                print(f"  Epoch {epoch:4d}/{epochs} - Loss: {avg_loss:.6f}, Acc: {avg_accuracy:.4f}, "
                      f"Entropy: {entropy:.2e}, Symmetry: {symmetry:.3f}")

        print(
            f"[Method B] Training complete. Final loss: {self.loss_history[-1]:.6f}")

        return {
            'loss_history': self.loss_history,
            'accuracy_history': self.accuracy_history,
            'entropy_history': self.entropy_history,
            'symmetry_history': self.symmetry_history,
            'gradient_norms': self.gradient_norms,
            'alpha_history': self.alpha_history,
            'bias_history': self.bias_history,
        }
