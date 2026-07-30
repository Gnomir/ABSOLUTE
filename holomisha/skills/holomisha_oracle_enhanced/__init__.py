"""
Enhanced Oracle Agent for Linear Mathematics Verification
Integrates original RealityForge Oracle capabilities with new transcendent mathematical concepts
"""

import hashlib
import logging
from .oracle_agent import EnhancedOracleAgent
from .linear_equation_transformer import LinearEquationTransformer
from .transcendent_verifier import TranscendentVerifier
from .resource_constrained_analyzer import ResourceConstrainedAnalyzer

__version__ = "2.0.0"
__author__ = "HoloMisha RealityForge Team"
__license__ = "Proprietary"

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

__all__ = [
    'EnhancedOracleAgent',
    'LinearEquationTransformer',
    'TranscendentVerifier',
    'ResourceConstrainedAnalyzer'
]