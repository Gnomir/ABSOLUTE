"""
Hardware Integrity Guardian Skill
Advanced agent for detecting and eliminating malicious implementations at hardware/firmware level
"""

import hashlib
import logging
from .guardian_agent import HardwareIntegrityGuardian
from .firmware_analyzer import FirmwareAnalyzer
from .hardware_backdoor_detector import HardwareBackdoorDetector
from .integrity_verifier import IntegrityVerifier

__version__ = "1.0.0"
__author__ = "HoloMisha RealityForge Team"
__license__ = "Proprietary"

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

__all__ = [
    'HardwareIntegrityGuardian',
    'FirmwareAnalyzer',
    'HardwareBackdoorDetector',
    'IntegrityVerifier'
]