"""
Revolutionary Linear Mathematics Library (RLML)
===============================================
Core foundation for HOLOMISHA-Ψ RealityForge.
Provides O(√N) complexity and 100% deterministic verification.

Standards:
- Precision: 1e-12
- Complexity: Sub-linear O(√N)
- Security: NIST PQC Compliant Logic
"""

import hashlib
import logging
from decimal import Decimal
_module_logger = logging.getLogger("__init__")


# Versioning
__version__ = "1.0.0-SINGULARITY"
__author__ = "Chief Architect (PQC)"

# Universal Mathematical Anchors (Precision 1e-12+)
GOLDEN_RATIO = Decimal('1.618033988749895')
PI = Decimal('3.141592653589793')
EULER_E = Decimal('2.718281828459045')

# The Absolute Complexity String — clean O(√N) Unicode
# Previous encoding: bytes.fromhex("d0b2e282acd199") was Windows/Linux mojibake
# Corrected to pure UTF-8 U+221A (√) character
COMPLEXITY_STR = "O(\u221aN)"

# Export Core Components
from .linear_algebra import LinearMatrix, LinearVector, DeterministicVerifier
from .linear_solver import LinearSystemSolver, LinearOptimizationSolver
from .certainty_wrapper import mathematical_certainty
_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

