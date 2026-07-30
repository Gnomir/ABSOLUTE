'''
Quantum-Irrelevance SDK

Mathematically rigorous O(1) Grover probability computation that makes physical quantum computers irrelevant
for Grover's algorithm tasks.

This SDK implements the mathematical contract:
- Smooth, continuous function f: R^3 -> R without phase transitions
- Differentiable oracle with analytical Jacobians for PyTorch/JAX integration
- Cryptographic ZK-ready proofs
- Tensor-first homomorphic design
'''

from .core import grover_probability
from .autograd import quantum_irrelevance_function
from .proofs import generate_proof

__version__ = "1.0.0"
__author__ = "A.B.S.O.L.U.T.E. Quantum Engineering Team"

# Export main functions
grover_probability = grover_probability
quantum_irrelevance_function = quantum_irrelevance_function
generate_proof = generate_proof
