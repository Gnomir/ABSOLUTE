"""
Linear Mathematics Language Library
A new mathematical language for verification of critical systems
"""

import hashlib
import logging
from .core import LinearMathLanguageCore
from .verifier import CriticalSystemVerifier
from .matrices import ResourceConstrainedMatrix
from .constants import SacredConstants
from .transcendentals import TranscendentalOperators

__version__ = "1.0.0"
__author__ = "Linear Mathematics Innovation Team"
__license__ = "Proprietary"

# Export main classes
_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

__all__ = [
    'LinearMathLanguageCore',
    'CriticalSystemVerifier', 
    'ResourceConstrainedMatrix',
    'SacredConstants',
    'TranscendentalOperators'
]