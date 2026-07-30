"""
holomisha Digital Specnaz — Real Adapters
==========================================

Real-work adapters for Digital Specnaz agents using linear_math_lib.
No numpy, no simulation — deterministic Decimal(50) analysis.

Adapters:
  ScoutAdapter      — secret/credential scanning via regex + LinearVector
  GhostHunterAdapter — eval/exec/timebomb/obfuscation detection + LinearCertaintyChecker
  InquisitorAdapter  — supply-chain audit (requirements.txt) + LinearProofSystem
  ValidatorAdapter   — AST syntax validation + DeterministicVerifier
  SentinelAdapter    — route/middleware integrity + LinearMatrix deviation
  AegisAdapter       — auth/CSRF/header validation + LinearVerificationProtocol
  JudgeAdapter       — formal verdict aggregation + Security Passport proof chain
"""
from .scout_adapter import ScoutAdapter, scan_secrets
from .ghost_hunter_adapter import GhostHunterAdapter, hunt_ghosts
from .inquisitor_adapter import InquisitorAdapter, audit_supply_chain
from .validator_adapter import ValidatorAdapter, validate_syntax
from .sentinel_adapter import SentinelAdapter, check_route_integrity
from .aegis_adapter import AegisAdapter, validate_security_posture
from .judge_adapter import JudgeAdapter, render_verdict

__all__ = [
    "ScoutAdapter", "scan_secrets",
    "GhostHunterAdapter", "hunt_ghosts",
    "InquisitorAdapter", "audit_supply_chain",
    "ValidatorAdapter", "validate_syntax",
    "SentinelAdapter", "check_route_integrity",
    "AegisAdapter", "validate_security_posture",
    "JudgeAdapter", "render_verdict",
]
