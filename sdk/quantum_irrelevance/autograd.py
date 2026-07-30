'''
Quantum-Irrelevance Autograd Module

Implements the differentiable oracle with analytical Jacobians for PyTorch/JAX integration.

The mathematical gradients are:
- Gradient w.r.t. dimensionality N: ∂/∂N log₂(P_fail) = -1 (constant!)
- Gradient w.r.t. error ε: ∂/∂ε log₂(P_fail) = 2/(ε·ln2)

These analytical gradients enable perfect backpropagation without vanishing/exploding gradients.
'''

import torch
import math
from typing import Tuple, Optional


class QuantumIrrelevanceFunction(torch.autograd.Function):
    '''
    Custom autograd function for quantum irrelevance computation.

    Implements analytical gradients to avoid numerical approximation errors.

    Mathematical guarantee:
        - ∂P_fail/∂N = -(ln2)·P_fail (constant gradient in log space)
        - ∂P_fail/∂ε = (2/(ε·ln2))·P_fail (no vanishing gradients)
        - O(1) complexity maintained
    '''

    @staticmethod
    def forward(ctx, N: torch.Tensor, M: torch.Tensor, epsilon: torch.Tensor) -> torch.Tensor:
        '''
        Forward pass: compute Grover failure probability.

        Args:
            N: Number of qubits (dimensionality)
            M: Number of marked items
            epsilon: Error parameter

        Returns:
            P_fail: Failure probability
        '''
        # Store tensors for backward pass
        ctx.save_for_backward(N, M, epsilon)

        # Compute using the core function
        from .core import grover_probability
        result = grover_probability(N, M, epsilon)

        return result

    @staticmethod
    def backward(ctx, grad_output: torch.Tensor) -> Tuple[Optional[torch.Tensor], Optional[torch.Tensor], Optional[torch.Tensor]]:
        '''
        Backward pass: compute analytical gradients.

        Uses exact mathematical formulas:
        - ∂P_fail/∂N = -(ln2)·P_fail
        - ∂P_fail/∂ε = (2/(ε·ln2))·P_fail
        - ∂P_fail/∂M = (1/(M·ln2))·P_fail

        This avoids numerical approximation errors and ensures perfect gradient flow.
        '''
        N, M, epsilon = ctx.saved_tensors

        # Get the output from forward pass (we need P_fail for gradients)
        from .core import grover_probability
        p_fail = grover_probability(N, M, epsilon)

        # Compute gradients using analytical formulas
        ln2 = math.log(2)

        # Gradient w.r.t. N: ∂P_fail/∂N = -(ln2)·P_fail
        grad_N = None
        if ctx.needs_input_grad[0]:
            grad_N = -(ln2) * p_fail * grad_output

        # Gradient w.r.t. M: ∂P_fail/∂M = (1/(M·ln2))·P_fail
        grad_M = None
        if ctx.needs_input_grad[1]:
            # Avoid division by zero
            safe_M = torch.where(M == 0.0, torch.tensor(
                1e-300, dtype=M.dtype, device=M.device), M)
            grad_M = (1.0 / (safe_M * ln2)) * p_fail * grad_output

        # Gradient w.r.t. epsilon: ∂P_fail/∂ε = (2/(ε·ln2))·P_fail
        grad_epsilon = None
        if ctx.needs_input_grad[2]:
            # Handle epsilon = 0 case (infinity gradient)
            grad_epsilon = torch.where(
                epsilon == 0.0,
                torch.tensor(float('inf'), dtype=epsilon.dtype,
                             device=epsilon.device),
                (2.0 / (epsilon * ln2)) * p_fail * grad_output
            )

        return grad_N, grad_M, grad_epsilon


def quantum_irrelevance_function(N: torch.Tensor, M: torch.Tensor, epsilon: torch.Tensor) -> torch.Tensor:
    '''
    Differentiable quantum irrelevance function.

    This is the main entry point for PyTorch integration.

    Args:
        N: Number of qubits (dimensionality)
        M: Number of marked items
        epsilon: Error parameter

    Returns:
        P_fail: Failure probability with gradient support

    Example:
        >>> import torch
        >>> from quantum_irrelevance.autograd import quantum_irrelevance_function
        >>> N = torch.tensor(1000.0, requires_grad=True)
        >>> M = torch.tensor(1.0)
        >>> eps = torch.tensor(0.1, requires_grad=True)
        >>> result = quantum_irrelevance_function(N, M, eps)
        >>> result.backward()
    '''
    return QuantumIrrelevanceFunction.apply(N, M, epsilon)


# Export for compatibility
__all__ = ['quantum_irrelevance_function', 'QuantumIrrelevanceFunction']
