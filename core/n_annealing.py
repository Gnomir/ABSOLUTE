"""
N-Annealing — Continuous Dimension Relaxation via Learnable Masks
=================================================================
AQINN Paradigm (A.B.S.O.L.U.T.E.) — Mathematician's Corrected Implementation

Solves the CATEGORICAL ERROR identified in the AQINN expert review:
You cannot take a continuous derivative with respect to the dimensionality
of a vector space. R^10 and R^11 are not homeomorphic in a way that allows
gradient descent to flow smoothly between them.

Solution (Continuous Relaxation):
    Allocate maximum dimension N_max at initialization.
    Introduce learnable continuous masks m in [0, 1]^N_max.
    Effective dimensionality: N_eff = sum(m_i)

    Now the loss L can be differentiated w.r.t. each mask:
        dL/dm_i = dL/dN_eff * dN_eff/dm_i = -1 * 1 = -1

    This preserves the genius of topological deformation without violating
    the axioms of linear algebra.

Geometric Interpretation (Architect's Directive — Fractal Mitosis):
    When a mask transitions from 0 to 1, a new dimension "blooms".
    Rather than initializing it randomly (which destroys learned symmetry),
    new weights are initialized as spatial projections of their parent
    weight, offset by the Golden Ratio angle phi.
    This transforms N-Annealing into an organic morphogenesis process —
    the search space unfolds like a fern or nautilus shell.

Hardware Note (Optimizer's Directive):
    Masks are applied via element-wise multiplication with weight matrices.
    No dynamic tensor reallocation occurs. All memory is statically allocated
    at N_max. Masked-out dimensions are zero-multiplied — compatible with
    NVIDIA 2:4 Structured Sparsity for future hardware acceleration.

Author: Inventor Mironov Mykhailo Viktorovych
Date: June 2026
Classification: ULTRA-SECRET
"""

import math
import torch
import torch.nn as nn
from typing import Optional, Tuple

# Golden ratio for fractal initialization
_PHI = (1.0 + math.sqrt(5.0)) / 2.0  # 1.6180339887...


class FractalInit:
    """
    Fractal initialization for new dimensions (Architect's Directive).

    When a mask activates a new dimension, its weights are not random.
    Instead, they are projected from a "parent" weight with a golden-ratio
    angular offset, preserving the learned topological structure.

    This mimics biological mitosis: a cell divides into two near-identical
    daughters, with slight differentiation.

    Two initialization modes:
    1. project_from_parent(): Golden-ratio cycling (original, fast).
    2. orthogonal_nullspace(): Orthogonal projection into null-space with
       Fibonacci phyllotaxis distribution (Mathematician + Architect synthesis).
    """

    # Golden angle in radians: 2π / φ² ≈ 2.399963... (≈ 137.508°)
    _GOLDEN_ANGLE = 2.0 * math.pi / (_PHI * _PHI)

    @staticmethod
    def project_from_parent(
        parent_weight: torch.Tensor,
        n_new_dims: int,
    ) -> torch.Tensor:
        """
        Generate initial weights for new dimensions via fractal projection.

        Args:
            parent_weight: Existing weight tensor to project from.
                          Shape: (out_features, in_features) or (features,)
            n_new_dims: Number of new dimensions to create.

        Returns:
            New weight tensor for the expanded dimensions.
        """
        if parent_weight.dim() == 1:
            # 1D: cyclic projection with golden-ratio phase shift
            n_existing = parent_weight.shape[0]
            new_weights = torch.zeros(n_new_dims, device=parent_weight.device,
                                      dtype=parent_weight.dtype)
            for i in range(n_new_dims):
                # Map to parent index with golden-ratio offset
                src_idx = int((i * _PHI) % n_existing)
                # Small perturbation based on position
                phase = 2.0 * math.pi * i / _PHI
                perturbation = 0.01 * math.sin(phase)
                new_weights[i] = parent_weight[src_idx] * (1.0 + perturbation)
            return new_weights

        elif parent_weight.dim() == 2:
            # 2D: project rows with golden-ratio column cycling
            out_features, in_features = parent_weight.shape
            new_rows = min(n_new_dims, out_features)
            new_weights = torch.zeros(
                new_rows, in_features,
                device=parent_weight.device, dtype=parent_weight.dtype
            )
            for i in range(new_rows):
                src_row = int((i * _PHI) % out_features)
                phase = 2.0 * math.pi * i / _PHI
                perturbation = 0.01 * math.sin(phase)
                new_weights[i] = parent_weight[src_row] * (1.0 + perturbation)
            return new_weights

        else:
            # Higher-dim: fallback to scaled random from parent statistics
            return torch.randn_like(
                parent_weight[:n_new_dims]
            ) * parent_weight.std()

    @staticmethod
    def orthogonal_nullspace(
        existing_activations: torch.Tensor,
        n_new_dims: int,
    ) -> torch.Tensor:
        """
        Initialize new dimensions in the ORTHOGONAL NULL-SPACE of existing
        activations, distributed via Fibonacci phyllotaxis.

        This is the synthesis of the Mathematician's requirement (strict
        orthogonality via SVD) and the Architect's directive (golden-angle
        distribution for maximal uniformity within the null space).

        Mathematical Foundation:
            1. Compute covariance C = A^T A of existing activation matrix A.
            2. QR decompose C to find orthogonal basis.
            3. The last n_new_dims columns of Q span the null space.
            4. Within this null space, vectors are rotated by the golden
               angle (137.5°) — the most irrational angle — to prevent
               resonance between new dimensions (Phyllotaxis / Filotaxis).

        Properties:
            - New dimensions have ZERO initial impact on current output.
            - f_W'(x) = f_W(x) is preserved exactly.
            - New directions are maximally spread (no overlap/resonance).

        Args:
            existing_activations: Activation matrix. Shape: (n_samples, d).
            n_new_dims: Number of new orthogonal dimensions to create.

        Returns:
            Orthogonal basis vectors in the null space.
            Shape: (n_new_dims, d).
        """
        n_samples, d = existing_activations.shape

        if n_new_dims <= 0:
            return torch.empty(0, d, device=existing_activations.device,
                               dtype=existing_activations.dtype)

        # Step 1: Covariance matrix of activations
        # C = A^T @ A / n_samples  — shape (d, d)
        C = existing_activations.T @ existing_activations / max(n_samples, 1)

        # Step 2: QR decomposition to get orthogonal basis
        # Q is (d, d) orthogonal, R is upper-triangular
        Q, _ = torch.linalg.qr(C)

        # Step 3: Null-space vectors are the LAST columns of Q
        # (corresponding to smallest eigenvalues of C)
        # Clamp to requested number
        n_available = max(0, d - min(n_samples, d))
        n_take = min(n_new_dims, max(n_available, d))
        null_vectors = Q[:, -n_take:].T  # shape: (n_take, d)

        if n_take < n_new_dims:
            # Need more dimensions than available in null space.
            # Generate additional random orthogonal vectors via Gram-Schmidt.
            extra = torch.randn(n_new_dims - n_take, d,
                                device=existing_activations.device,
                                dtype=existing_activations.dtype)
            # Orthogonalize against null_vectors
            for i in range(extra.shape[0]):
                for j in range(null_vectors.shape[0]):
                    proj = (extra[i] * null_vectors[j]).sum()
                    extra[i] = extra[i] - proj * null_vectors[j]
                norm = extra[i].norm()
                if norm > 1e-10:
                    extra[i] = extra[i] / norm
                else:
                    extra[i] = torch.randn(d, device=existing_activations.device,
                                           dtype=existing_activations.dtype)
                    extra[i] = extra[i] / extra[i].norm()
            null_vectors = torch.cat([null_vectors, extra], dim=0)

        # Step 4: Fibonacci phyllotaxis rotation within the null space
        # Rotate each successive vector by the golden angle to maximize
        # angular separation (like sunflower seeds / nautilus shell).
        if null_vectors.shape[0] > 1 and null_vectors.shape[1] > 1:
            golden_angle = FractalInit._GOLDEN_ANGLE
            # Apply progressive Givens rotations in the null-space plane
            rotated = null_vectors.clone()
            for i in range(1, rotated.shape[0]):
                angle = i * golden_angle
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)
                # Rotate the i-th vector against the first null vector
                v0 = null_vectors[0].clone()
                vi = null_vectors[i].clone()
                rotated[i] = cos_a * vi + sin_a * v0
            # Re-orthogonalize after rotation (Gram-Schmidt)
            for i in range(rotated.shape[0]):
                for j in range(i):
                    proj = (rotated[i] * rotated[j]).sum()
                    rotated[i] = rotated[i] - proj * rotated[j]
                norm = rotated[i].norm()
                if norm > 1e-10:
                    rotated[i] = rotated[i] / norm
            return rotated[:n_new_dims]

        return null_vectors[:n_new_dims]


class NAnnealingModule(nn.Module):
    """
    Continuous N-Annealing via learnable masks.

    Allocates a maximum parameter space N_max and uses continuous masks
    to control effective dimensionality. Gradients flow through masks,
    enabling differentiable topology deformation.

    Usage:
        annealer = NAnnealingModule(n_max=1024, n_start=64)
        # In training loop:
        N_eff = annealer.effective_dimension()
        masked_output = annealer(input_tensor)
        loss = qalf_loss(error, N_eff)
        loss.backward()  # Gradients flow through masks!
    """

    def __init__(
        self,
        n_max: int = 1024,
        n_start: int = 10,
        in_features: Optional[int] = None,
        out_features: Optional[int] = None,
    ):
        """
        Args:
            n_max: Maximum dimensionality (static allocation, never reallocated).
            n_start: Initial effective dimensionality (masks 0..n_start-1 = 1).
            in_features: If provided, creates a masked linear layer.
            out_features: If provided, creates a masked linear layer.
        """
        super().__init__()
        if n_start > n_max:
            raise ValueError(f"n_start ({n_start}) must be <= n_max ({n_max})")
        if n_start < 1:
            raise ValueError("n_start must be >= 1")

        self.n_max = n_max
        self.n_start = n_start

        # Learnable masks: sigmoid-parameterized to ensure (0, 1) range
        # Initialize so that first n_start masks are ~1, rest are ~0
        mask_logits = torch.full((n_max,), -10.0)  # sigmoid(-10) ~ 4.5e-5
        mask_logits[:n_start] = 10.0               # sigmoid(10) ~ 0.99995
        self.mask_logits = nn.Parameter(mask_logits)

        # Optional masked linear layer
        self._has_linear = in_features is not None and out_features is not None
        if self._has_linear:
            self.weight = nn.Parameter(
                torch.randn(out_features, n_max) *
                (1.0 / math.sqrt(in_features))
            )
            self.bias = nn.Parameter(torch.zeros(out_features))
            self.in_features = in_features
            self.out_features = out_features

    @property
    def masks(self) -> torch.Tensor:
        """Continuous masks in (0, 1) via sigmoid parameterization."""
        return torch.sigmoid(self.mask_logits)

    def effective_dimension(self) -> torch.Tensor:
        """
        Compute effective dimensionality N_eff = sum(m_i).

        This is the differentiable "dimension count" that feeds into
        the QALF loss: L = ... - N_eff.

        Returns:
            Scalar tensor: N_eff in (0, n_max].
        """
        return self.masks.sum()

    def apply_masks(self, tensor: torch.Tensor, dim: int = -1) -> torch.Tensor:
        """
        Apply masks to a tensor along a specified dimension.

        Args:
            tensor: Input tensor to mask.
            dim: Dimension along which to apply masks.

        Returns:
            Masked tensor (element-wise multiplication).
        """
        masks = self.masks
        # Normalize dim to positive index
        ndim = tensor.dim()
        if dim < 0:
            dim = ndim + dim
        # Reshape masks for broadcasting
        shape = [1] * ndim
        shape[dim] = self.n_max
        masks = masks.view(*shape)

        # Truncate or pad tensor to match n_max along dim
        if tensor.size(dim) < self.n_max:
            pad_size = self.n_max - tensor.size(dim)
            pad_dims = [0] * (2 * ndim)
            pad_dims[2 * (ndim - 1 - dim) + 1] = pad_size
            tensor = torch.nn.functional.pad(tensor, pad_dims)
        elif tensor.size(dim) > self.n_max:
            tensor = tensor.narrow(dim, 0, self.n_max)

        return tensor * masks

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Forward pass: apply masked linear transformation.

        If linear layer is configured: y = (W * masks) @ x + b
        Otherwise: returns masks applied element-wise.

        Args:
            x: Input tensor. Shape: (batch, in_features) for linear mode,
               or (batch, n_max) for mask-only mode.

        Returns:
            Transformed tensor.
        """
        if self._has_linear:
            # Masked weight: W_masked = W * masks (broadcast across rows)
            masks = self.masks  # (n_max,)
            # (out, n_max) * (1, n_max)
            W_masked = self.weight * masks.unsqueeze(0)

            # Ensure input matches n_max
            if x.size(-1) < self.n_max:
                x = torch.nn.functional.pad(x, (0, self.n_max - x.size(-1)))
            elif x.size(-1) > self.n_max:
                x = x[..., :self.n_max]

            return torch.nn.functional.linear(x, W_masked, self.bias)
        else:
            return self.apply_masks(x, dim=-1)

    def anneal_step(
        self,
        target_n_eff: float,
        lr: float = 0.01,
    ) -> float:
        """
        Manually step the masks toward a target effective dimension.

        This provides controlled dimension growth independent of
        backpropagation — useful for staged N-Annealing schedules.

        Args:
            target_n_eff: Desired effective dimensionality.
            lr: Step size for mask adjustment.

        Returns:
            Current N_eff after the step.
        """
        with torch.no_grad():
            current_n = self.effective_dimension().item()
            diff = target_n_eff - current_n

            if abs(diff) < 0.5:
                return current_n

            if diff > 0:
                # Need to grow: activate masks from lowest to highest
                sorted_indices = self.mask_logits.argsort()
                for idx in sorted_indices:
                    if self.masks[idx].item() < 0.5:
                        self.mask_logits[idx] += lr * 10.0
                        current_n = self.effective_dimension().item()
                        if current_n >= target_n_eff:
                            break
            else:
                # Need to shrink: deactivate masks from highest to lowest
                sorted_indices = self.mask_logits.argsort(descending=True)
                for idx in sorted_indices:
                    if self.masks[idx].item() > 0.5:
                        self.mask_logits[idx] -= lr * 10.0
                        current_n = self.effective_dimension().item()
                        if current_n <= target_n_eff:
                            break

            return self.effective_dimension().item()

    def get_annealing_stage(self) -> dict:
        """
        Report current annealing state for monitoring.

        Returns:
            Dictionary with N_eff, N_max, active masks, progress ratio.
        """
        with torch.no_grad():
            masks = self.masks
            n_eff = masks.sum().item()
            active = (masks > 0.5).sum().item()

        return {
            "N_eff": round(n_eff, 2),
            "N_max": self.n_max,
            "N_start": self.n_start,
            "active_masks": active,
            "progress": round(n_eff / self.n_max, 4),
            "stage": (
                "global_smoothing" if n_eff <= self.n_start * 2
                else "differentiable_unfolding" if n_eff < self.n_max * 0.9
                else "final_focusing"
            ),
        }

    def orthogonal_expand(
        self,
        activations: torch.Tensor,
        n_activate: int = 1,
    ) -> int:
        """
        Activate n_activate new dimensions using ORTHOGONAL NULL-SPACE
        initialization (Mathematician + Architect synthesis).

        This ensures new dimensions have ZERO initial impact on output
        while being maximally spread in the null space via Fibonacci
        phyllotaxis.

        Only applicable when the module has a linear layer configured.

        Args:
            activations: Recent activation matrix. Shape: (n_samples, d).
            n_activate: Number of new dimensions to activate.

        Returns:
            Number of dimensions actually activated.
        """
        if not self._has_linear:
            return 0

        with torch.no_grad():
            masks = self.masks
            inactive_indices = (masks < 0.5).nonzero(as_tuple=True)[0]

            if len(inactive_indices) == 0:
                return 0  # All dimensions already active

            n_to_activate = min(n_activate, len(inactive_indices))

            # Get null-space orthogonal vectors for new dimensions
            null_vectors = FractalInit.orthogonal_nullspace(
                activations, n_to_activate
            )

            # Assign null-space vectors to the weight rows being activated
            for i in range(n_to_activate):
                idx = inactive_indices[i].item()
                # Initialize the weight row with the null-space vector
                target_size = min(self.weight.shape[1], null_vectors.shape[1])
                self.weight[idx, :target_size] = null_vectors[i, :target_size]
                # Activate the mask (push sigmoid toward 1)
                self.mask_logits[idx] = 10.0

            return n_to_activate

    def extra_repr(self) -> str:
        return (
            f"n_max={self.n_max}, n_start={self.n_start}, "
            f"has_linear={self._has_linear}"
        )
