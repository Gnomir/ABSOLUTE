"""
Linear Mathematics Auto-Apply Skill
Automatically applies Linear Mathematics optimization to any code
"""

import hashlib
import logging
from .auto_optimizer import LinearMathAutoOptimizer
from .code_transformer import LinearMathCodeTransformer

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

__all__ = ['LinearMathAutoOptimizer', 'LinearMathCodeTransformer']
