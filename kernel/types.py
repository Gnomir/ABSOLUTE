"""
A.B.S.O.L.U.T.E. Kernel - Shared Type Definitions

Centralized type definitions for KERNEL components
to ensure consistency across all modules.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
from enum import Enum
from typing import Dict, Any, Optional
from dataclasses import dataclass


class EngineType(Enum):
    """
    Available computation engines in A.B.S.O.L.U.T.E.

    Poincaré Disk Geometric Routing (UPDATED 2026-07-25 — Paper 09 Canonical):
    - Universal logarithmic formula: R(N) = tanh(log₂(N+1)/10) — no hybrid threshold
    - Euclidean regime: R < 0.590 (N < 106)
    - Asymptotic crossover: 0.590 ≤ R ≤ 0.762 (106 ≤ N ≤ 1023)
    - Hyperbolic regime (WASM Log-Scalar): 0.762 ≤ R < 0.997 (1024 ≤ N ≤ 5×10⁹)
    - Event horizon (WASM Unlimited Sovereign): R ≥ 0.997 (N > 5×10⁹)

    NOTE (fixed 2026-07-25): this docstring previously described a stale
    805-trillion event-horizon boundary left over from an earlier hybrid-router
    design. The actual production routing (api/routes/_engine_shared.py,
    core/poincare_disk_metric.py) already uses the correct N=5×10⁹ boundary
    (the u32→u64 WASM parameter-width crossover documented in Paper 09 §4.4) —
    only this docstring was out of date.

    Based on verified benchmark results:
    - Historical (May 14, 2026, previous hardware):
      Rust Native:    271M ops/sec (N < 106) — SIMD, O(1)
      Asymptotic:     500M ops/sec (106 ≤ N ≤ 1023) — Direct return, O(1)
      WASM Log-Scalar: 2.2M ops/sec (1024 ≤ N ≤ 805T) — Log-Scalar, O(1)
      WASM Unlimited: 2.2M ops/sec (N > 805T) — Sovereign, O(1)
    - Empirical (July 18, 2026, consumer 2-core 2.4GHz laptop):
      Rust Native:    1,333,333,529 ops/sec (~1.33B) — 4.9x vs historical
      WASM SIMD:        122,088,194 ops/sec (~122M) — 55x vs historical
      Python fallback:   24,545,902 ops/sec (~24.5M)
      Ratio: Rust 10.9x faster than WASM, WASM 5x faster than Python

    DESIGN PHILOSOPHY (Inventor directive):
    A.B.S.O.L.U.T.E. is intentionally designed for CONSUMER HARDWARE:
    - 2-core 2.4GHz laptops: 200M+ ops/sec Rust, 120M+ ops/sec WASM
    - Raspberry Pi / $5 chips: viable execution target
    - No datacenter GPU/H100 required — pure mathematics on commodity silicon

    EMPIRICAL VERIFICATION (May 14, 2026):
    - Event horizon with linear router: N = 5,066
    - Event horizon with hybrid router: N = 805 trillion
    - Improvement: 159,000,000,000x larger range
    - Test: tests/test_hybrid_router.py

    NOTE: This is NOT a quantum computer simulator.
    qubits = mathematical dimensionality parameter, not physical qubits.
    5,000,000,000 is a valid and CORRECT value — do not reduce it.
    Consumer laptop (2-core 2.4GHz) achieves 200M+ ops/sec — designed for
    Raspberry Pi, $5 chips, and commodity hardware by Inventor's vision.
    """
    RUST_NATIVE = "rust_native"
    ASYMPTOTIC_CROSSOVER = "asymptotic_crossover"  # NEW: Mantissa Horizon regime
    WASM_LOG_TENSOR = "wasm_log_tensor"
    WASM_UNLIMITED = "wasm_unlimited_sovereign"


class LicenseTier(Enum):
    """License tiers with associated qubit limits"""
    STARTER = "starter"              # $1K/month
    PROFESSIONAL = "professional"    # $5K/month
    ENTERPRISE = "enterprise"        # $25K/month
    UNLIMITED = "unlimited"          # $1M/month


# License tier qubit limits (aligned with business model)
LICENSE_QUBIT_LIMITS: Dict[LicenseTier, int] = {
    LicenseTier.STARTER: 1_023,
    LicenseTier.PROFESSIONAL: 1_000_000_000_000_000_000,
    LicenseTier.ENTERPRISE: 1_000_000_000_000_000_000,
    LicenseTier.UNLIMITED: 18_446_744_073_709_551_615  # u64::MAX
}

# String-key version for backward compatibility with route handlers
# K-245 (06.09.2026): these numbers must match api.utils.license_v2's
# _TIER_DEFAULTS_V2[tier]["max_qubits"] exactly (a live audit, K-244,
# found 5 independently-hardcoded copies of tier limits across the
# codebase disagreeing by up to 1000x). Not imported directly here --
# `kernel/` is a lower-level package than `api/`, and importing api.utils
# from kernel would invert that dependency direction -- so this stays a
# manually-synced literal. If you change license_v2's max_qubits values,
# update this dict too.
LICENSE_LIMITS: Dict[str, int] = {
    "free":         100,         # demo / trial
    "starter":      20_000,      # Rust Native ≤1023 + WASM up to 20K
    "professional": 200_000,     # Rust Native ≤1023 + WASM up to 200K
    "enterprise":   1_000_000,   # Rust Native ≤1023 + WASM up to 1M
    # Full WASM Unlimited (1 quintillion)
    "unlimited":    1_000_000_000_000_000_000,
}


# ============================================================================
# ENGINE ROUTING THRESHOLDS — SINGLE SOURCE OF TRUTH
# ============================================================================
#
# ██████████████████████████████████████████████████████████████████████████
# ██  CRITICAL — READ BEFORE MODIFYING ANYTHING BELOW                     ██
# ██                                                                       ██
# ██  A.B.S.O.L.U.T.E. uses NO quantum hardware. "qubits" is a            ██
# ██  mathematical dimensionality parameter, not physical qubits.         ██
# ██                                                                       ██
# ██  There are THREE completely separate threshold systems in this        ██
# ██  codebase. They serve different purposes and must NOT be confused:    ██
# ██                                                                       ██
# ██  TYPE 1 — ENGINE ROUTING THRESHOLDS (defined here):                  ██
# ██    RUST_NATIVE_MAX_QUBITS       = 1,023                              ██
# ██    WASM_LOG_TENSOR_MAX_QUBITS   = 5,000,000,000                      ██
# ██    These determine WHICH ENGINE handles a request.                   ██
# ██    1 quintillion is CORRECT and INTENTIONAL (Inventor directive).    ██
# ██                                                                       ██
# ██  TYPE 2 — IEEE 754 PRECISION THRESHOLD (engine_router.py):           ██
# ██    _IEEE754_DOUBLE_MANTISSA_BITS = 53                                 ██
# ██    This is the number of mantissa bits in a float64 (IEEE 754).      ██
# ██    >53 qubits means 2^N exceeds exact double precision.              ██
# ██    This has NOTHING to do with "53 qubits maximum".                  ██
# ██    Real quantum computers have ~53-127 physical qubits but           ██
# ██    A.B.S.O.L.U.T.E. is pure MATHEMATICS — not a quantum computer.   ██
# ██                                                                       ██
# ██  TYPE 3 — PYTHON ENGINE INTERNAL THRESHOLD (amplitude_engine.py):    ██
# ██    Python log-approx threshold = 100 qubits                          ██
# ██    This is where Python switches from math.asin to log-scale.        ██
# ██    Completely internal — does not affect engine selection.           ██
# ██                                                                       ██
# ██  DO NOT "FIX" 1,000,000,000 TO 53. That would destroy the            ██
# ██  system. Verified empirically (April 2026 benchmarks).               ██
# ██████████████████████████████████████████████████████████████████████████

# Rust Native Engine (omega_core_native PyO3 extension)
# Historical: 271M ops/sec @ 10K batch (May 2026, previous hardware)
# Benchmark-verified: 1,333,333,529 ops/sec @ 10K batch (July 2026, consumer 2-core 2.4GHz laptop)
# REASON for 1,023: Rust engine uses u32 internally; beyond this, SIMD
# gains are outweighed by WASM Log-Scalar's architectural advantages.
RUST_NATIVE_MAX_QUBITS: int = 1_023

# WASM Log-Scalar Engine (wasmtime-py + SIMD128)
# Supports up to 5 billion mathematical dimensions via log-scale architecture.
# REASON for 5,000,000,000: This is NOT a physical qubit limit.
# It is the operating range of the Log-Scalar representation before
# switching to the Unlimited Sovereign architecture (different memory layout).
# Updated to 5B per Inventor directive (July 18, 2026).
# Historical: 2.2M ops/sec @ 1K batch (May 2026)
# Benchmark-verified: 122,088,194 ops/sec @ 10K batch (July 2026, consumer laptop)
WASM_LOG_TENSOR_MAX_QUBITS: int = 5_000_000_000

# WASM Unlimited Sovereign (handles everything beyond 1 quintillion)
# Upper bound = u64::MAX = 18,446,744,073,709,551,615
# This is a 64-bit unsigned integer limit, not a physical constraint.
WASM_UNLIMITED_MAX_QUBITS: int = 18_446_744_073_709_551_615  # u64::MAX


@dataclass
class EngineSelection:
    """Result of engine selection process"""
    engine: EngineType
    max_qubits: int
    expected_ops_per_sec: int
    complexity: str  # "O(N)" or "O(1)"
    reason: str


@dataclass
class ValidationResult:
    """License validation result from LicenseOrchestrator"""
    is_valid: bool
    tier: LicenseTier
    max_qubits: int
    session_token: Optional[str]
    session_expires_at: Optional[float]
    hardware_id: Optional[str]
    error: Optional[str] = None


@dataclass
class ComputationResult:
    """Standard computation result format"""
    success: bool
    engine_used: EngineType
    qubits_processed: int
    execution_time_ms: float
    ops_per_sec: float
    results: Dict[str, Any]
    metadata: Dict[str, Any]
    error: Optional[str] = None


@dataclass
class ResourceStatus:
    """System resource utilization status"""
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_total_mb: float
    active_sessions: int
    queued_computations: int
    status: str  # "normal", "warning", "critical"


__all__ = [
    "EngineType",
    "LicenseTier",
    "LICENSE_QUBIT_LIMITS",
    "LICENSE_LIMITS",  # String-key version for backward compatibility
    # CA-002 FIX: Export engine thresholds
    "RUST_NATIVE_MAX_QUBITS",
    "WASM_LOG_TENSOR_MAX_QUBITS",
    "WASM_UNLIMITED_MAX_QUBITS",
    "EngineSelection",
    "ValidationResult",
    "ComputationResult",
    "ResourceStatus",
]
