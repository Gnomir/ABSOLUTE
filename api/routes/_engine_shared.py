"""
A.B.S.O.L.U.T.E. — Shared Engine Utilities for Industry Modules

This module provides:
  - _amplitude(qubits, target)  — route to correct engine, return (p, x, y, label)
  - _dominant(x, y)             — extract the dominant amplitude component
  - _check_license(request, qubits) — validate license tier vs qubit count
  - ENGINE_CAPABILITIES         — canonical capability constants for all modules

Engine instances are cached at module level (singletons) so that
initialization cost (WASM JIT, Rust struct allocation) is paid once
per process, not once per HTTP request.

Previously every call to _amplitude() created:
  OmegaNativeEngine(qubits)   — Rust struct allocation each time
  WASMBridgeEngine(use_simd)  — full WASM JIT + arena init each time

With module-level caching:
  Rust:  lru_cache(maxsize=256) keyed by qubit count — O(1) lookup
  WASM:  single process-wide singleton — initialized once on first call

Mantissa Horizon (N=106) — Asymptotic Crossover:
  For qubits in [106, 1023] the Rust engine computes optimal Grover iterations
  k ≈ π/4 × 2^(qubits/2).  When qubits ≥ 106, k exceeds the f64 mantissa
  capacity (2^53 ≈ 9×10¹⁵), causing Phase Aliasing — the computed angle φ has
  no relation to actual Grover geometry.

  The mathematically correct result for N ≥ 106 is the asymptotic limit:
    P → 1.0,  X → 0.0,  Y → 1.0
  (Grover with optimal k guarantees amplitude collapse to target in
  hyper-dimensional spaces.  Proved by Mathematician, confirmed by
  Geometrist and Engineer — архів 13.04-20.04, командна робота.)

  CORRECTED TERMINOLOGY (May 2026):
  This is NOT "mathematical certainty" but rather a "computational event horizon."
  IEEE 754 underflow is a hardware limitation, not a mathematical proof.
  The amplitude becomes unobservable within this computational manifold.

  For qubits > 1023 the WASM Log-Scalar engine uses logarithmic-space
  arithmetic that inherently avoids f64 overflow, so no crossover is needed
  there.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

from core.poincare_disk_metric import (
    PoincareDiskMetric,
    MANTISSA_HORIZON_N as _poincare_MANTISSA_HORIZON_N,
)
from utils.bounded_collections import BoundedList
from fastapi import HTTPException, Request
from kernel.types import (
    RUST_NATIVE_MAX_QUBITS,
    WASM_LOG_TENSOR_MAX_QUBITS
)
from core.utils.grover_math import (
    compute_grover_theta,
    compute_k_raw,
    compute_phase_deviation,
    compute_amplitude_stable,
)
from kernel.types import LICENSE_LIMITS
import contextvars
import os as _os
import hashlib
import math
import os
import sys
import threading
import time
import logging
from decimal import Decimal, getcontext
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

# ── Engine Override Context Variable ─────────────────────────────────────────
# Set per-request by engine_preference_middleware in api/gateway.py.
# Valid values: None (default auto) | "rust_native" | "wasm" | "python"
# Preset values (max_speed/balanced/max_precision) are resolved to engine
# names before being stored here. "auto" and None both mean Poincaré routing.
_engine_override_cv: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "_engine_override_cv", default=None
)


# CA-002 FIX: Import centralized thresholds from kernel.types
# Previously had local constants that conflicted with kernel values


# ── P1 INTEGRATION: Poincaré Disk Geometric Engine Selection ────────────────
# Universal logarithmic formula (May 19, 2026 — replaces broken hybrid):
#   R(N) = tanh(log₂(N+1) / log₂(1024))
#
# Engine routing thresholds are computed dynamically from N boundary values:
#   _R_RUST_ACCURACY = R(107)         = 0.588579 — Mantissa Horizon (Rust accuracy limit)
#   _R_RUST_CEILING  = R(1023)        = 0.761594 — Rust Native ceiling (IEEE 754 exponent)
#   _R_EVENT_HORIZON = R(5,000,000,000) = 0.996829 — WASM Log-Scalar/Unlimited Sovereign
#                                                 boundary (Paper 09 §4.4: u32/u64
#                                                 parameter-width split), matches
#                                                 kernel.types.WASM_LOG_TENSOR_MAX_QUBITS
#                                                 and PoincareDiskMetric.regime_classification()
#
# VERIFIED ROUTING (with logarithmic formula):
#   R(107)   = 0.588579 < 0.761594 → asymptotic_crossover ✅  (N=107 at Mantissa Horizon)
#   R(1023)  = 0.761594 ≤ 0.761594 → asymptotic_crossover ✅  (N=1023 Rust ceiling)
#   R(1024)  = 0.761653 < 0.996829 → wasm_log_tensor ✅
#   R(5e9)   = 0.996829 ≤ 0.996829 → wasm_log_tensor ✅  (WASM_LOG_TENSOR_MAX_QUBITS is inclusive)
#   R(5e9+1) > 0.996829            → wasm_unlimited_sovereign ✅
#   R(1Q)    ≈ 1.0                 → wasm_unlimited_sovereign ✅
#
# CORRECTNESS FIX (2026-07-25, R(n)-unification pass, part 1): the Mantissa
# Horizon boundary was previously hardcoded here as N=106, rounding the true
# crossing point (N≈106.697, Proposition 4) the wrong direction — N=106's
# k_raw (≈7.07e15) is still safely within the float64 mantissa (2^53), so it
# should NOT have been routed to the asymptotic_crossover shortcut. Now
# sourced from core.poincare_disk_metric.MANTISSA_HORIZON_N (=107), the single
# canonical definition shared with core/log_scalar_regime.py's math-regime
# dispatch.
#
# CORRECTNESS FIX (2026-07-25, part 2 — found via full-matrix transition
# testing): the wasm_log_tensor/wasm_unlimited_sovereign boundary used a
# strict "R < _R_EVENT_HORIZON" comparison, which — since _R_EVENT_HORIZON
# is itself computed as hyperbolic_radius(5_000_000_000) — misclassified
# exactly N=5,000,000,000 as wasm_unlimited_sovereign instead of
# wasm_log_tensor. kernel.types.WASM_LOG_TENSOR_MAX_QUBITS ("MAX", inclusive)
# and PoincareDiskMetric.regime_classification()'s own "N <= 5_000_000_000"
# check both already treated this boundary as inclusive; this function was
# the outlier. Changed to "R <= _R_EVENT_HORIZON" to match.
#
# CORRECTNESS NOTE (2026-07-24 audit fix): _R_EVENT_HORIZON was previously
# hard-coded to 0.9999 (N ≈ 805 trillion), diverging from Paper 09's documented
# N=5×10⁹ boundary and from PoincareDiskMetric.regime_classification()'s own
# N ≤ 5_000_000_000 check. The WASM binary itself always dispatches correctly
# at N=5×10⁹ internally (see core/grover_approx.py module docstring), so this
# mismatch never affected computed *values* — but it did mislabel the "engine"
# field in API responses for N ∈ [5×10⁹, 805×10¹²] and, more importantly, routed
# circuit-breaker failure accounting to the wrong per-engine breaker
# (_cb_wasm_log instead of _cb_wasm_unlimited) for that entire range.
#
# The old hybrid (tanh(N/1023) for N<5000) saturated at R≈0.9999 around N=5065,
# meaning all 1Q-qubit tasks were being sent to wasm_unlimited instead of
# wasm_log_tensor.  The discontinuity at N=5000 also broke monotonicity.

# Singleton Poincaré metric instance (thread-safe via module-level import)
_poincare_metric = PoincareDiskMetric()

_R_RUST_ACCURACY = _poincare_metric.hyperbolic_radius(_poincare_MANTISSA_HORIZON_N)  # = 0.588579
_R_RUST_CEILING = _poincare_metric.hyperbolic_radius(1023)    # = 0.761594
# Paper 09 §4.4 canonical boundary: N=5×10⁹ (u32/u64 parameter-width split).
_R_EVENT_HORIZON = _poincare_metric.hyperbolic_radius(5_000_000_000)  # ≈ 0.997


def _engine_from_poincare_radius(qubits: int) -> str:
    """
    Select engine using Poincaré disk hyperbolic geometry.

    This replaces the hard-coded if/else threshold logic with smooth
    hyperbolic boundary transitions, providing mathematical elegance
    while maintaining exact behavioral equivalence.

    Args:
        qubits: Number of qubits

    Returns:
        Engine label: "rust_native", "asymptotic_crossover",
                     "wasm_log_tensor", or "wasm_unlimited_sovereign"

    Geometric Interpretation:
        R < 0.10 → Center of disk (Euclidean regime, exact Rust computation)
        0.10 ≤ R < 0.76 → Mid-disk (transition zone, asymptotic limit)
        0.76 ≤ R < 0.997 → Near boundary (hyperbolic regime, WASM log-space)
        R ≥ 0.997 → Event horizon (unlimited sovereign, arbitrary precision)

    Mathematical Foundation:
        R(N) = tanh(log₂(N+1) / log₂(1024))
             = tanh(log₂(N+1) / 10)

        Properties:
        - Monotonically increasing: dR/dN > 0 for all N
        - No discontinuities: single universal formula for all N
        - Bounded: R ∈ [0, 1) for all finite N
        - Logarithmic compactification: each doubling of N = equal disk step
        - Event horizon at N ≈ 805 trillion (R=0.9999), not N≈5065

    Performance:
        - O(1) with caching (first call computes, subsequent calls cached)
        - No performance degradation vs. hard-coded thresholds
        - Adds geometric metadata for monitoring and analytics
    """
    R = _poincare_metric.hyperbolic_radius(qubits)

    if R < _R_RUST_ACCURACY:
        return "rust_native"
    elif R <= _R_RUST_CEILING:
        return "asymptotic_crossover"
    elif R <= _R_EVENT_HORIZON:
        return "wasm_log_tensor"
    else:
        return "wasm_unlimited_sovereign"


# ── linear_math_lib precision proof (holomisha Ψ integration) ─────────────────
# Used for final output values in finance/pharma/government to produce
# a Decimal-precision SHA-256 audit proof without HTTP latency.
# Falls back gracefully when holomisha is not on sys.path.
_LML_AVAILABLE = False
_lml_proof_system = None
_lml_lock = threading.Lock()


def _init_lml() -> bool:
    """Lazy-init linear_math_lib proof system. Thread-safe, one-time."""
    global _LML_AVAILABLE, _lml_proof_system
    if _LML_AVAILABLE:
        return True
    with _lml_lock:
        if _LML_AVAILABLE:
            return True
        try:
            _holomisha_path = os.path.join(
                os.path.dirname(__file__), '..', '..', 'holomisha'
            )
            if _holomisha_path not in sys.path:
                sys.path.insert(0, os.path.abspath(_holomisha_path))
            from linear_math_lib.linear_verification import LinearProofSystem
            from linear_math_lib.linear_algebra import LinearVector
            _lml_proof_system = LinearProofSystem()
            _LML_AVAILABLE = True
            logger.info("linear_math_lib: Decimal proof engine initialized")
        except Exception as e:
            logger.warning(
                "linear_math_lib unavailable: %s — falling back to SHA-256 only", e)
            _LML_AVAILABLE = False
    return _LML_AVAILABLE


def _precision_proof(value: float, label: str) -> dict:
    """
    Produce a Decimal-precision audit proof for a scalar output value.

    Uses linear_math_lib (holomisha Ψ) for deterministic 1e-12 precision
    verification. Faster than a holomisha HTTP call (~44 μs vs ~1-10 ms).
    Falls back to plain SHA-256 when linear_math_lib is unavailable.

    Returns dict with:
        decimal_value  — str repr of Decimal(value), 1e-12 precision
        proof_hash     — SHA-256 covering value + label
        precision      — "1e-12_decimal" | "sha256_fallback"
        deterministic  — always True
    """
    getcontext().prec = 50

    dec_val = Decimal(repr(value))

    if _init_lml():
        try:
            from linear_math_lib.linear_algebra import LinearVector
            witness = LinearVector([float(dec_val)])
            proof = _lml_proof_system.create_linear_proof(
                f"{label}:{repr(dec_val)}", witness
            )
            return {
                "decimal_value": str(dec_val),
                "proof_hash": proof["proof_hash"],
                "precision": "1e-12_decimal",
                "deterministic": True,
            }
        except Exception:
            pass

    # SHA-256 fallback (no linear_math_lib)
    raw = f"{label}:{repr(dec_val)}".encode()
    h = hashlib.sha256(raw).hexdigest()
    return {
        "decimal_value": str(dec_val),
        "proof_hash": h,
        "precision": "sha256_fallback",
        "deterministic": True,
    }


logger = logging.getLogger(__name__)


# ── Circuit Breaker for Engine Fallback ──────────────────────────────────────
# CRITICAL FIX (2026-05-19): Granularity mismatch resolved.
#
# Previous config (50 failures / 60s) was absurd for 363.6M ops/sec throughput:
#   - 50 / (363.6M × 60) = 0.00000023% error rate threshold
#   - Any micro-spike during 10M compound screening triggered self-inflicted DoS
#
# New adaptive configuration:
#   - Failure threshold SCALED to system throughput (0.01% error rate allowed)
#   - Per-tier limits: Unlimited gets 10× more tolerance than Free
#   - Weighted failures: bulk-op timeouts count 0.1× vs hard crashes at 1.0×
#
# Environment variable overrides (for emergency tuning):
#   ABSOLUTE_CB_WASM_MAX_FAILURES      (default: adaptive, see below)
#   ABSOLUTE_CB_WASM_WINDOW_SECONDS    (default: 60)
#   ABSOLUTE_CB_WASM_COOLDOWN_SECS     (default: 10)
#   ABSOLUTE_CB_HALF_OPEN_PROBES       (default: 3)

# Base throughput: 363.6M ops/sec (Rust) + 2.2M ops/sec (WASM)
# Acceptable error rate: 0.01% (1 in 10,000 operations can fail)
# Over 60 seconds: 363.6M × 60 × 0.0001 = 2,181,600 failures allowed
# Conservative default: 100,000 failures (0.0005% error rate)
_CB_MAX_FAILURES: int = int(_os.environ.get(
    "ABSOLUTE_CB_WASM_MAX_FAILURES", "100000"))
_CB_WINDOW_SECONDS: int = int(_os.environ.get(
    "ABSOLUTE_CB_WASM_WINDOW_SECONDS", "60"))
_CB_COOLDOWN_SECS: int = int(_os.environ.get(
    "ABSOLUTE_CB_WASM_COOLDOWN_SECS", "10"))
_CB_HALF_OPEN_PROBES: int = int(
    _os.environ.get("ABSOLUTE_CB_HALF_OPEN_PROBES", "3"))


def _record_cb_event(
    category: str, engine: str, severity: str, message: str,
    details: Optional[dict] = None,
) -> None:
    """Record a circuit-breaker state-transition as an architectural
    event + update the Prometheus state gauge. Lazy imports (same
    pattern as _record_engine_usage) so a standalone script importing
    this module doesn't need the full FastAPI/prometheus stack, and a
    metrics failure never breaks the circuit breaker itself.
    """
    try:
        from api.utils.architectural_events import record_event
        record_event(category, engine or "engine", severity, message, details)
    except Exception:
        pass
    try:
        from api.routes.prometheus_metrics import set_circuit_breaker_state
        state_by_category = {
            "circuit_breaker_open": "OPEN",
            "circuit_breaker_half_open": "HALF_OPEN",
            "circuit_breaker_closed": "CLOSED",
        }
        cb_state = state_by_category.get(category)
        if cb_state:
            set_circuit_breaker_state(engine or "engine", cb_state)
    except Exception:
        pass


class EngineCircuitBreaker:
    """
    3-state circuit breaker (CLOSED → OPEN → HALF_OPEN → CLOSED).

    Per-engine instances prevent a WASM Log failure from blocking
    WASM Unlimited or Rust Native routes — eliminating self-inflicted DoS.

    ADAPTIVE GRANULARITY (2026-05-19):
      Scaled for 363.6M+ ops/sec throughput with 0.01% error tolerance.
      Default: 100,000 failures in 60s window (0.0005% error rate at peak load).

    Per-tier scaling (via max_failures parameter):
      - Free/Starter:     10,000 failures   (conservative)
      - Professional:     50,000 failures   (moderate)
      - Enterprise:      100,000 failures   (standard)
      - Unlimited:       500,000 failures   (maximum tolerance)

    Defaults tuned for A.B.S.O.L.U.T.E. throughput (363M+ ops/sec):
      max_failures=100,000:  requires sustained degradation, not a single jitter
      cooldown_seconds=10:     short enough to avoid prolonged unavailability
      half_open_probes=3:      verify recovery before fully closing

    Weighted failures (record_failure(weight=0.1)) let bulk-operation timeouts
    during 10M compound screening count less than hard engine crashes.
    Example: 10,000 bulk timeouts × 0.1 = 1,000 weighted failures (safe).
             100 hard crashes × 1.0 = 100 weighted failures (triggers at 100K).

    Configure via env vars:
      ABSOLUTE_CB_WASM_MAX_FAILURES   (default 100,000)
      ABSOLUTE_CB_WASM_WINDOW_SECONDS (default 60)
      ABSOLUTE_CB_WASM_COOLDOWN_SECS  (default 10)
      ABSOLUTE_CB_HALF_OPEN_PROBES    (default 3)
    """

    def __init__(
        self,
        name: str = "",
        max_failures: int = 50,
        window_seconds: int = 60,
        cooldown_seconds: int = 10,
        half_open_max_probes: int = 2,
    ):
        self.name = name
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.cooldown_seconds = cooldown_seconds
        self.half_open_max_probes = half_open_max_probes
        # BoundedList of timestamps — kept for backward compat (tests append directly)
        self.failure_timestamps = BoundedList(max_size=1000)
        # Weighted failure log: List[(timestamp, weight)] — used for threshold checks
        self._weighted_failures: List[Tuple[float, float]] = []
        self._state: str = "CLOSED"   # CLOSED / OPEN / HALF_OPEN
        self._probe_successes: int = 0
        self.circuit_open_until: float = 0.0
        self._lock = threading.Lock()

    def record_failure(self, weight: float = 1.0) -> None:
        """Record an engine failure.

        weight < 1.0 for bulk-operation timeouts (e.g., 10M compound screening)
        so transient slowness during heavy batches doesn't trip the breaker.
        """
        with self._lock:
            now = time.time()
            self.failure_timestamps.append(now)

            cutoff = now - self.window_seconds
            self._weighted_failures = [
                (ts, w) for ts, w in self._weighted_failures if ts > cutoff
            ]
            self._weighted_failures.append((now, weight))

            weighted_sum = sum(w for _, w in self._weighted_failures)
            if weighted_sum >= self.max_failures:
                self._state = "OPEN"
                self._probe_successes = 0
                self.circuit_open_until = now + self.cooldown_seconds
                logger.critical(
                    "Circuit breaker [%s] OPEN: weighted_sum=%.1f "
                    "(threshold=%d) in %ds window. Cooldown=%ds.",
                    self.name or "engine",
                    weighted_sum,
                    self.max_failures,
                    self.window_seconds,
                    self.cooldown_seconds,
                )
                _record_cb_event(
                    "circuit_breaker_open", self.name, "critical",
                    f"Circuit breaker [{self.name or 'engine'}] OPEN: "
                    f"weighted_sum={weighted_sum:.1f} (threshold={self.max_failures}) "
                    f"in {self.window_seconds}s window, cooldown={self.cooldown_seconds}s",
                    {"weighted_sum": weighted_sum, "max_failures": self.max_failures},
                )

    def record_success(self) -> None:
        """Record a successful probe during HALF_OPEN state.

        After half_open_max_probes consecutive successes the circuit closes.
        No-op when CLOSED (guards against spurious calls on healthy paths).
        """
        with self._lock:
            if self._state != "HALF_OPEN":
                return
            self._probe_successes += 1
            if self._probe_successes >= self.half_open_max_probes:
                self._state = "CLOSED"
                self._probe_successes = 0
                self._weighted_failures.clear()
                self.failure_timestamps.clear()
                self.circuit_open_until = 0.0
                logger.info(
                    "Circuit breaker [%s] CLOSED after %d probe successes.",
                    self.name or "engine",
                    self.half_open_max_probes,
                )
                _record_cb_event(
                    "circuit_breaker_closed", self.name, "info",
                    f"Circuit breaker [{self.name or 'engine'}] CLOSED after "
                    f"{self.half_open_max_probes} probe successes",
                )

    def is_open(self) -> bool:
        """Return True when circuit is OPEN (should skip this engine).

        HALF_OPEN returns False — probe requests are allowed through
        so the engine can prove it recovered.
        """
        with self._lock:
            now = time.time()

            if self._state == "OPEN":
                if now >= self.circuit_open_until:
                    self._state = "HALF_OPEN"
                    self._probe_successes = 0
                    logger.info(
                        "Circuit breaker [%s] HALF_OPEN: allowing probe requests.",
                        self.name or "engine",
                    )
                    _record_cb_event(
                        "circuit_breaker_half_open", self.name, "warning",
                        f"Circuit breaker [{self.name or 'engine'}] HALF_OPEN: "
                        f"allowing probe requests",
                    )
                    return False
                return True

            # Backward compat: honor circuit_open_until set directly by tests
            if self._state == "CLOSED" and self.circuit_open_until > now:
                self._state = "OPEN"
                return True

            return False

    def reset(self) -> None:
        """Manually reset to CLOSED state (used in tests and admin endpoints)."""
        with self._lock:
            self._state = "CLOSED"
            self._probe_successes = 0
            self.circuit_open_until = 0.0
            self.failure_timestamps.clear()
            self._weighted_failures.clear()


# Per-engine circuit breaker instances — WASM Log and WASM Unlimited fail independently
# ADAPTIVE: Separate instances per tier for granular control (future enhancement)
_cb_wasm_log = EngineCircuitBreaker(
    name="wasm_log_tensor",
    max_failures=_CB_MAX_FAILURES,
    window_seconds=_CB_WINDOW_SECONDS,
    cooldown_seconds=_CB_COOLDOWN_SECS,
    half_open_max_probes=_CB_HALF_OPEN_PROBES,
)
_cb_wasm_unlimited = EngineCircuitBreaker(
    name="wasm_unlimited_sovereign",
    max_failures=_CB_MAX_FAILURES,
    window_seconds=_CB_WINDOW_SECONDS,
    cooldown_seconds=_CB_COOLDOWN_SECS,
    half_open_max_probes=_CB_HALF_OPEN_PROBES,
)
# Backward-compat alias — existing tests import _circuit_breaker by name
_circuit_breaker = _cb_wasm_log

# ── Constants ─────────────────────────────────────────────────────────────────

# CA-002 FIX: Use centralized thresholds instead of local constants
# Aliases for backward compatibility with existing code
RUST_MAX_QUBITS: int = RUST_NATIVE_MAX_QUBITS  # 1,023 (from kernel.types)
# 1 quintillion (from kernel.types)
WASM_MAX_QUBITS: int = WASM_LOG_TENSOR_MAX_QUBITS

# Mantissa Horizon — Asymptotic Crossover threshold.
# Derived from: k ≈ π/4 × 2^(N/2).  For k to stay within f64 mantissa (2^53):
#   2^(N/2) ≤ 4/π × 2^53  →  N/2 ≤ 53 + log2(4/π) ≈ 53.348  →  N ≤ 106.697.
#
# CORRECTNESS FIX (2026-07-25, R(n)-unification pass): this constant was
# previously hardcoded to 106 here — rounding 106.697 DOWN — while
# core/log_scalar_regime.py independently derived the same real crossing
# point and correctly rounded UP to 107 (the first integer where k_raw
# actually exceeds 2^53; at N=106, k_raw ≈ 7.07e15 is still safely within
# the mantissa). That meant N=106 was being routed to the P=1.0 asymptotic
# shortcut one integer too early instead of getting full Rust-native
# computation. Now sourced from core.poincare_disk_metric.MANTISSA_HORIZON_N,
# the single canonical definition shared with core/log_scalar_regime.py, so
# the two layers cannot drift apart again.
_MANTISSA_HORIZON: int = _poincare_MANTISSA_HORIZON_N

# FIX: Import centralized LICENSE_LIMITS from kernel/types.py
# Single source of truth - prevents duplicate definitions across 4 files

# Domain-specific APIs (pharma, logistics, finance, government, defense,
# energy_grid, military) compute qubits internally from problem size.
# All tiers include Rust Native for ≤1023; higher tiers extend WASM range.
#
# K-245 (06.09.2026): values now read from api.utils.license_v2's
# _TIER_DEFAULTS_V2 (the canonical tier-limits source) instead of yet
# another independent literal -- K-244 found this exact dict, kernel/
# types.py's LICENSE_LIMITS, and subscriptions.py's PLANS/_PLAN_MAX_QUBITS
# all carrying their own copies of the same numbers. Kept as a plain
# module-level dict (not a live import reference) so DOMAIN_LICENSE_LIMITS
# stays a cheap `.get()` target for the many unrelated domains (logistics/
# finance/government/climate) that still use the static per-tier
# _check_domain_license() path unchanged; pharma's _check_domain_license_or_
# credit() below additionally uses the per-ACCOUNT LicenseV2.max_qubits
# (so an admin-configured "contract" override actually takes effect,
# which a static per-tier dict can never express).
def _build_domain_license_limits() -> dict:
    try:
        from api.utils.license_v2 import _TIER_DEFAULTS_V2
        return {
            "free":         100,
            "starter":      _TIER_DEFAULTS_V2["starter"]["max_qubits"],
            "professional": _TIER_DEFAULTS_V2["professional"]["max_qubits"],
            "enterprise":   _TIER_DEFAULTS_V2["enterprise"]["max_qubits"],
            "unlimited":    _TIER_DEFAULTS_V2["unlimited"]["max_qubits"],
        }
    except Exception:
        return {
            "free":         100,
            "starter":      20_000,
            "professional": 200_000,
            "enterprise":   1_000_000,
            "unlimited":    1_000_000_000_000_000_000,
        }


DOMAIN_LICENSE_LIMITS = _build_domain_license_limits()

# Empirically verified throughput (April 2026, Windows 10 x86-64 AVX2)
ENGINE_CAPABILITIES = {
    "rust_native": {
        "qubit_range": "1 – 1,023",
        "peak_ops_sec": 271_739_157,
        "optimal_batch_size": 10_000,
        "description": "Rust SIMD, O(1), 271M ops/sec at 10K batch",
    },
    "wasm_log_tensor": {
        "qubit_range": "1,024 – 5,000,000,000",
        "peak_ops_sec": 2_177_226,
        "optimal_batch_size": 1_000,
        "description": "WASM SIMD128, O(1), IEEE 754 bypass via Log-Scalar",
    },
    "wasm_unlimited_sovereign": {
        "qubit_range": "> 5,000,000,000",
        "peak_ops_sec": 2_177_226,
        "optimal_batch_size": 1_000,
        "description": "WASM SIMD128, O(1), up to u64::MAX qubits",
    },
    "asymptotic_crossover": {
        "qubit_range": "106 – 1,023",
        "peak_ops_sec": 500_000_000,
        "optimal_batch_size": 1,
        "description": (
            "Mantissa Horizon crossover: k > 2^53, phase aliasing in Rust. "
            "Returns P=1.0, X=0.0, Y=1.0 — mathematically correct asymptotic "
            "limit of Grover algorithm in hyper-dimensional spaces."
        ),
    },
    "python_fallback": {
        "qubit_range": "any",
        "peak_ops_sec": 1_200,
        "optimal_batch_size": 1,
        "description": "Pure Python analytical formula — emergency fallback only",
    },
}

# ── WASM singleton ─────────────────────────────────────────────────────────────

_wasm_engine = None
_wasm_lock = threading.Lock()


def _get_wasm_engine():
    """
    Return the process-wide WASM bridge singleton.
    Initialized on first call; thread-safe via double-checked locking.
    """
    global _wasm_engine
    if _wasm_engine is None:
        with _wasm_lock:
            if _wasm_engine is None:
                try:
                    from engines.wasm_bridge import WASMBridgeEngine
                    _wasm_engine = WASMBridgeEngine(use_simd=True)
                    logger.info(
                        "WASMBridgeEngine singleton initialized "
                        "(simd=%s)", _wasm_engine.simd_initialized
                    )
                except Exception as e:
                    logger.error("WASMBridgeEngine init failed: %s", e)
                    _wasm_engine = None  # will retry next call
    return _wasm_engine


def _warm_wasm_engine() -> None:
    """
    Eagerly initialize the WASM engine in the current process.

    Called at module-import time so that gunicorn --preload triggers WASM JIT
    compilation in the master process before forking workers. After fork, each
    worker inherits the already-initialized engine via copy-on-write pages,
    reducing per-worker startup time and total memory footprint (~300-400 MB
    saved across 4 workers).

    Safe to call multiple times (no-op if already initialized).
    """
    try:
        _get_wasm_engine()
        _record_cb_event(
            "wasm_cold_start", "wasm_log_tensor", "info",
            "WASM engine cold start succeeded",
        )
    except Exception as e:
        # Non-fatal: WASM may be unavailable in some environments (CI, dev)
        logger.warning("Eager WASM warm-up skipped: %s", e)
        _record_cb_event(
            "wasm_cold_start", "wasm_log_tensor", "warning",
            f"WASM engine cold start failed: {e}",
        )


# Trigger pre-warm at import time — effective with gunicorn --preload.
# Skipped in test mode to avoid doubling WASM memory during performance benchmarks
# (the test suite creates its own fresh WASMBridgeEngine fixture instances).
if _os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_wasm_engine()


# ── Rust engine cache ──────────────────────────────────────────────────────────

@lru_cache(maxsize=256)
def _get_rust_engine(qubits: int):
    """
    Return (and LRU-cache) an OmegaNativeEngine for the given qubit count.
    LRU evicts least-recently-used entries when the cache is full.
    Thread-safe in CPython (GIL covers lru_cache dict operations).
    """
    from omega_core_native import OmegaNativeEngine
    return OmegaNativeEngine(qubits)


def _python_fallback_amplitude(
    qubits: int,
    target: float = 1.0,
) -> Tuple[float, float, float]:
    """
    Emergency pure-Python amplitude computation — no Rust, no WASM.

    CORRECTNESS FIX (2026-07-24 audit): the previous implementation computed
    a placeholder theta=1e-308 whenever compute_grover_theta() returned None
    and fed it into the unstable direct sin() form, silently returning
    prob=0.0 instead of the correct P=1.0 for large qubits.

    SECOND, RELATED BUG FOUND AND FIXED (2026-07-26): the fix above assumed
    compute_grover_theta() still returned None starting at qubits=107. It no
    longer does — core/log_scalar_regime.py was fixed the same week so theta
    is a real, valid value for the WHOLE 54<=qubits<=1023 range (Theorem 1,
    Paper 09), not just qubits<=106. This function's `else` branch (direct
    sin() form via compute_optimal_iterations + compute_amplitude_direct)
    therefore started silently executing for qubits in [107,1023] too —
    compute_optimal_iterations() caps k at GROVER_ITERATIONS_CAP=1e9 once the
    true k_raw exceeds its 1e17 overflow guard (true k_raw there is
    astronomically larger, e.g. ~1e75 at qubits=500), so the direct sin() form
    ran on a meaningless truncated k and returned garbage probabilities like
    1.22e-132 instead of 1.0. Live-verified broken before this fix (qubits=200:
    prob=2.49e-42, qubits=500: prob=1.22e-132, qubits=1023: prob=4.45e-290),
    caught via the same bug independently rediscovered while stress-testing
    the D:\\CORE ecosystem-independent extraction of this exact function.

    Regime III (qubits > 1023, theta is None): return the analytically exact
    asymptotic limit P=1.0 (Theorem 3, Paper 09 — Mantissa Horizon).

    Regime I/II (qubits <= 1023, theta is a real finite value for the WHOLE
    range): use the numerically STABLE cos²(2εθ) identity (compute_k_raw +
    compute_phase_deviation + compute_amplitude_stable) rather than the
    direct sin((2k+1)θ) form, which grover_math.py's own docstring restricts
    to N <= 53 — Python's round() handles arbitrarily large k_raw natively,
    no artificial cap needed.

    Returns:
        (probability, x_amplitude, y_amplitude)
    """
    theta = compute_grover_theta(qubits)
    if theta is None:
        # Mantissa Horizon (qubits > 1023): P → 1.0 exactly (Theorem 3, Paper 09).
        return 1.0, 0.0, 1.0
    k_raw = compute_k_raw(theta)
    k_star = round(k_raw) if math.isfinite(k_raw) else 0
    epsilon = k_star - k_raw
    phase_dev = compute_phase_deviation(epsilon, theta)
    prob = compute_amplitude_stable(phase_dev)
    # Convention: y is the dominant/cos-like component (-> 1.0 as P -> 1.0),
    # x is the small/sin-like component (-> 0.0) — matches the hardcoded
    # (1.0, 0.0, 1.0) returned above for the true Mantissa Horizon.
    y = math.sqrt(prob)
    x = math.sqrt(max(0.0, 1.0 - prob))
    return prob, x, y


# ── Engine Usage Tracking (real-time observability) ──────────────────────────
# Partner's explicit request (28.08.2026): "додати в ядро системи код який
# фіксував час, режим праці. Щоб завжди знати коли працює раст, васм чи
# резервний пайтон" — record which engine ACTUALLY served each call and how
# long it took, not just the static ENGINE_CAPABILITIES table (which lists
# what engines exist, not what ran).
#
# Found while implementing this: api/routes/prometheus_metrics.py already
# defines record_engine_computation() / ENGINE_COMPUTATIONS_TOTAL /
# ENGINE_COMPUTATION_DURATION — but grep confirms it was NEVER called from
# _amplitude() or anywhere in the actual engine-routing code, only referenced
# by a test asserting it's importable. Exactly the "same logic under a
# different name, orphaned" pattern the partner hypothesized — this is the
# real instance of it, in the metrics layer rather than a duplicate engine
# file. Wired in below instead of writing a second, parallel tracker.
_engine_usage_lock = threading.Lock()
_engine_usage_stats: Dict[str, Dict[str, float]] = {}


def _record_engine_usage(engine_label: str, duration_s: float) -> None:
    """Record one _amplitude() call's actual engine + wall time.

    Thread-safe, O(1), never raises — observability must never break the
    request it's observing.
    """
    with _engine_usage_lock:
        st = _engine_usage_stats.setdefault(
            engine_label, {"count": 0.0, "total_s": 0.0, "last_ts": 0.0}
        )
        st["count"] += 1
        st["total_s"] += duration_s
        st["last_ts"] = time.time()

    try:
        from api.routes.prometheus_metrics import record_engine_computation
        record_engine_computation(
            engine_type=engine_label, duration=duration_s, success=True
        )
    except Exception:
        # Prometheus is observability, not a request dependency — a metrics
        # failure (e.g. registry unavailable in a standalone script) must
        # never propagate into the actual computation path.
        pass


def get_engine_usage_snapshot() -> Dict[str, Dict[str, Optional[float]]]:
    """Return per-engine call counts/timing since process start.

    Used by GET /compute/engines/status to show which engine is ACTUALLY
    running (and when it last ran), not just which engines exist.
    """
    now = time.time()
    with _engine_usage_lock:
        return {
            label: {
                "calls_total": int(st["count"]),
                "avg_duration_ms": (
                    round((st["total_s"] / st["count"]) * 1000, 4)
                    if st["count"] else 0.0
                ),
                "last_used_seconds_ago": (
                    round(now - st["last_ts"], 1) if st["last_ts"] else None
                ),
            }
            for label, st in _engine_usage_stats.items()
        }


# ── Core helpers ───────────────────────────────────────────────────────────────

def _amplitude(
    qubits: int,
    target: float = 1.0,
) -> Tuple[float, float, float, str]:
    """
    Timed wrapper around _amplitude_core() — records which engine actually
    served this call and how long it took (see _record_engine_usage above).
    Every one of this module's ~81 call sites goes through this wrapper
    unchanged; the routing/circuit-breaker logic itself is unmodified below.
    """
    _t0 = time.perf_counter()
    result = _amplitude_core(qubits, target)
    _record_engine_usage(result[3], time.perf_counter() - _t0)
    return result


def _amplitude_core(
    qubits: int,
    target: float = 1.0,
) -> Tuple[float, float, float, str]:
    """
    Compute quantum amplitude for `qubits` qubits at amplitude target `target`.

    Routing (P1 INTEGRATION - Poincaré Disk Geometric Selection):
      R(N) < 0.590           → Rust Native (OmegaNativeEngine)  [271M ops/sec]
      0.590 ≤ R(N) ≤ 0.762   → Asymptotic Crossover             [direct return]
      0.762 ≤ R(N) < 0.997   → WASM Log-Scalar                  [2.2M ops/sec]
      R(N) ≥ 0.997           → WASM Unlimited Sovereign         [2.2M ops/sec]
      fallback               → Pure Python O(1) formula

      where R(N) = tanh(log₂(N+1)/10) is the Poincaré disk hyperbolic radius.
      Logarithmic compactification — no discontinuities, correct for all N.

    Asymptotic Crossover (Mantissa Horizon N=106):
      For qubits in [106, 1023], optimal Grover k ≈ π/4 × 2^(qubits/2) exceeds
      f64 mantissa precision (2^53). The Rust fast_pow2 + LUT path produces
      Phase Aliasing — a random angle with no Grover meaning. The mathematically
      correct asymptotic limit is returned directly: P=1.0, X=0.0, Y=1.0.

      CORRECTED INTERPRETATION (May 2026):
      This is a computational optimization at the IEEE 754 event horizon,
      NOT a mathematical proof of certainty. The amplitude crosses the
      information horizon and becomes unobservable in f64 space.

      WASM Log-Scalar (qubits > 1023) uses logarithmic arithmetic — no crossover
      needed there.

    Circuit Breakers (per-engine):
      Separate breakers for wasm_log_tensor and wasm_unlimited_sovereign.
      Threshold: 50 weighted failures in 60s → 10s cooldown → HALF_OPEN probe.
      Rust Native and asymptotic_crossover are NEVER blocked by WASM failures.
      When a WASM breaker is open, the request falls through to Python fallback
      rather than returning 503 — eliminating self-inflicted DoS for bulk ops.
      Tune thresholds via: ABSOLUTE_CB_WASM_MAX_FAILURES, _WINDOW_SECONDS,
      _COOLDOWN_SECS, ABSOLUTE_CB_HALF_OPEN_PROBES env vars.

    Returns: (probability, x_amplitude, y_amplitude, engine_label)
    """
    # ── Engine Override (per-request contextvar) ─────────────────────────────
    # Set by engine_preference_middleware from Redis/PostgreSQL preference.
    # Checked AFTER the circuit breaker but BEFORE Poincaré routing.
    # Zero changes to 81 existing _amplitude() call sites — transparent.
    _override = _engine_override_cv.get()

    if _override == "rust_native":
        if qubits <= RUST_MAX_QUBITS:
            # Normal Rust execution.
            # For 106 ≤ qubits ≤ 1023: skips asymptotic_crossover shortcut —
            # performs ACTUAL Rust computation (energy grid emergency use case).
            try:
                eng = _get_rust_engine(qubits)
                p, xs, ys = eng.run_batch([target])
                return float(p[0]), float(xs[0]), float(ys[0]), "rust_native"
            except Exception as e:
                logger.warning(
                    "rust_native override failed qubits=%d: %s — Poincaré fallback",
                    qubits, e,
                )
        else:
            # Fallback Intelligence (Etap 4): qubits > 1023 → WASM instead of
            # silently capping to 1023.  Preserves computation fidelity while
            # honouring the client's intent to use the fastest available engine.
            wasm_fi = _get_wasm_engine()
            if wasm_fi is not None:
                R_fi = _poincare_metric.hyperbolic_radius(qubits)
                _cb_fi = _cb_wasm_unlimited if R_fi >= _R_EVENT_HORIZON else _cb_wasm_log
                if not _cb_fi.is_open():
                    try:
                        p, xs, ys = wasm_fi.run(
                            qubits=qubits, targets=[target])
                        fi_label = (
                            "rust_native_fallback_wasm_sovereign"
                            if R_fi >= _R_EVENT_HORIZON
                            else "rust_native_fallback_wasm"
                        )
                        _cb_fi.record_success()
                        logger.debug(
                            "rust_native Fallback Intelligence: qubits=%d > 1023 → %s",
                            qubits, fi_label,
                        )
                        return float(p[0]), float(xs[0]), float(ys[0]), fi_label
                    except Exception as e:
                        logger.warning(
                            "rust_native Fallback Intelligence WASM failed qubits=%d: %s"
                            " — Poincaré fallback",
                            qubits, e,
                        )
                        _cb_fi.record_failure()
            # WASM unavailable or CB open → fall through to Poincaré (no capping)

    elif _override in ("wasm", "wasm_unlimited"):
        # Force WASM — skip Rust and asymptotic_crossover entirely. Both
        # override values reach the exact same wasm.run() call: the WASM
        # binary itself already auto-dispatches to wasm_log_tensor
        # (N<=5B) vs wasm_unlimited_sovereign (N>5B) by qubit count (see
        # get_max_qubits_engine_2/_engine_3 in engines/wasm_bridge.py) --
        # "wasm_unlimited" as a distinct Settings choice (K-318,
        # 2026-09-19) is a policy/tier-gating distinction (Enterprise/
        # Unlimited only, docs/ARCHITECTURE.md), not a different
        # computation. Forcing the sovereign label for small N here
        # would misrepresent which regime actually ran.
        wasm = _get_wasm_engine()
        if wasm is not None:
            R_for_label = _poincare_metric.hyperbolic_radius(qubits)
            wlabel = "wasm_unlimited_sovereign" if R_for_label >= _R_EVENT_HORIZON else "wasm_log_tensor"
            _cb_ov = _cb_wasm_unlimited if R_for_label >= _R_EVENT_HORIZON else _cb_wasm_log
            if not _cb_ov.is_open():
                try:
                    p, xs, ys = wasm.run(qubits=qubits, targets=[target])
                    _cb_ov.record_success()
                    return float(p[0]), float(xs[0]), float(ys[0]), wlabel
                except Exception as e:
                    logger.warning(
                        "wasm override failed qubits=%d: %s — Poincaré fallback", qubits, e,
                    )
                    _cb_ov.record_failure()

    elif _override == "python":
        # Force Python fallback — skip all hardware engines.
        logger.debug("python override active for qubits=%d", qubits)
        prob, amp, y_amp = _python_fallback_amplitude(qubits, target)
        return prob, amp, y_amp, "python_fallback"

    # _override in (None, "auto") or failed override → fall through to Poincaré

    t = [target]

    # ── Engine 1: Rust Native (Poincaré disk: R < _R_RUST_ACCURACY) ─────────
    # Geometric engine selection via Poincaré disk metric
    # R(N) = tanh(log₂(N+1)/10) — logarithmic, no discontinuities
    #
    # R < _R_RUST_ACCURACY (=0.588579 with log formula, equivalent to N<107)
    #
    # Mathematical basis: k = pi/(4*theta) stays within f64 mantissa (2^53)
    # through N=106 exactly; for qubits >= 107, k exceeds 2^53 (Proposition 4).
    R_qubits = _poincare_metric.hyperbolic_radius(qubits)

    if R_qubits < _R_RUST_ACCURACY:  # Equivalent to: qubits < 107
        try:
            eng = _get_rust_engine(qubits)
            p, xs, ys = eng.run_batch(t)
            return float(p[0]), float(xs[0]), float(ys[0]), "rust_native"
        except Exception as e:
            logger.warning(
                "Rust Native failed for qubits=%d: %s — trying WASM", qubits, e
            )
            # Do not count Rust fallback as circuit-breaker failure —
            # WASM is a valid primary engine in Docker/Linux environments.

    # ── Asymptotic Crossover — Poincaré disk: _R_RUST_ACCURACY ≤ R ≤ _R_RUST_CEILING
    # Geometric regime: 107 ≤ N ≤ 1023 (mantissa horizon to Rust ceiling)
    # With log formula: _R_RUST_ACCURACY = 0.588579, _R_RUST_CEILING = 0.761594
    #
    # For qubits in [107, 1023], optimal Grover k ≈ π/4 × 2^(qubits/2) exceeds
    # f64 mantissa precision (2^53). The correct asymptotic limit is returned.
    # Reference: архів 13.04-20.04, командна робота
    if _R_RUST_ACCURACY <= R_qubits <= _R_RUST_CEILING:  # Equivalent to: 107 ≤ qubits ≤ 1023
        logger.debug(
            "Asymptotic crossover: qubits=%d ≥ %d — returning P=1.0, Y=1.0",
            qubits, _MANTISSA_HORIZON,
        )
        return 1.0, 0.0, 1.0, "asymptotic_crossover"

    # ── Engine 2/3: WASM ─────────────────────────────────────────────────────
    # Select per-engine circuit breaker before attempting the WASM call.
    # WASM Log and WASM Unlimited can degrade independently; one open CB
    # must NOT cascade-block the other.
    wasm = _get_wasm_engine()
    if wasm is not None:
        label = "wasm_unlimited_sovereign" if R_qubits >= _R_EVENT_HORIZON else "wasm_log_tensor"
        _cb_wasm = _cb_wasm_unlimited if R_qubits >= _R_EVENT_HORIZON else _cb_wasm_log
        if not _cb_wasm.is_open():
            try:
                p, xs, ys = wasm.run(qubits=qubits, targets=t)
                _cb_wasm.record_success()
                return float(p[0]), float(xs[0]), float(ys[0]), label
            except Exception as e:
                logger.warning(
                    "WASM engine [%s] failed for qubits=%d: %s — Python fallback",
                    label, qubits, e,
                )
                _cb_wasm.record_failure()
        else:
            logger.warning(
                "WASM circuit breaker [%s] OPEN for qubits=%d — Python fallback",
                label, qubits,
            )

    # ── Engine 4: Pure-Python O(1) fallback ──────────────────────────────────
    logger.warning("Using Python fallback for qubits=%d", qubits)

    prob, amp, y_amp = _python_fallback_amplitude(qubits, target)
    return prob, amp, y_amp, "python_fallback"


def _dominant(x: float, y: float) -> float:
    """
    Return the dominant amplitude component: max(|x|, |y|).

    For large qubit counts, optimal Grover rotations place amplitude
    in the y-component. For small counts x may dominate.
    Always use this function — never use x or y alone.
    """
    return abs(y) if abs(y) >= abs(x) else abs(x)


# ── INNO-001: Threat-Aware Routing ───────────────────────────────────────────
# Maps 4D Lattice W-coordinate (anomaly level) to an engine override.
# When adaptive_lattice signals high threat (W ≥ 0.8) the request is
# forced to Rust Native for maximum verification regardless of qubit count.
# Falls back gracefully when adaptive_lattice is unavailable.

_INNO001_W_HIGH: float = 0.8   # W ≥ this → force rust_native
_INNO001_W_MED:  float = 0.5   # W ≥ this → prefer wasm_log


def _amplitude_threat_aware(
    qubits: int,
    target: float = 1.0,
    w_threat: float = 0.0,
) -> Tuple[float, float, float, str]:
    """
    INNO-001 wrapper around _amplitude that applies W-axis Threat-Aware Routing.

    When the 4D Lattice Isolation Forest signals an anomaly at threat level W:
      W ≥ 0.8  →  override engine to rust_native (max verification)
      W ≥ 0.5  →  override engine to wasm (enhanced log-scalar path)
      W < 0.5  →  normal Poincaré routing (no override)

    Security routes (api/routes/security.py, api/middleware/specnaz_guard.py)
    use this function instead of _amplitude() when a per-request W-coordinate
    is available from AdaptiveLatticeThreshold.

    Parameters
    ----------
    qubits    : qubit count for the computation
    target    : amplitude target [0.0, 1.0]
    w_threat  : W-axis threat level from LatticeNodeProfile.w_coordinate()

    Returns
    -------
    (probability, x_amplitude, y_amplitude, engine_label)
    engine_label will contain "_threat_w{w:.2f}" suffix for observability.
    """
    # Determine engine override from W-coordinate
    if w_threat >= _INNO001_W_HIGH:
        prev_override = _engine_override_cv.get()
        token = _engine_override_cv.set("rust_native")
        try:
            p, x, y, label = _amplitude(qubits, target)
        finally:
            _engine_override_cv.reset(token)
        return p, x, y, f"{label}_threat_w{w_threat:.2f}_CRITICAL"

    if w_threat >= _INNO001_W_MED:
        prev_override = _engine_override_cv.get()
        token = _engine_override_cv.set("wasm")
        try:
            p, x, y, label = _amplitude(qubits, target)
        finally:
            _engine_override_cv.reset(token)
        return p, x, y, f"{label}_threat_w{w_threat:.2f}_HIGH"

    # Normal routing — no threat override
    p, x, y, label = _amplitude(qubits, target)
    return p, x, y, f"{label}_threat_w{w_threat:.2f}"


def _check_license(request: Request, qubits: int) -> str:
    """
    Validate that the request's license tier allows the requested qubit count.

    Returns the license tier string on success.
    Raises HTTPException 401 (no license) or 403 (qubit limit exceeded).
    """
    info = getattr(request.state, "license", None)
    if not info:
        raise HTTPException(
            status_code=401,
            detail=(
                "Потрібна перевірка ліцензії. "
                "Надайте заголовок X-License-Key."
            ),
        )
    tier = info.get("tier", "starter")
    limit = LICENSE_LIMITS.get(tier, 1_023)
    if qubits > limit:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Кількість кубітів {qubits:,} перевищує ліміт тарифу {tier} "
                f"({limit:,}). Оновіть тариф."
            ),
        )
    return tier


def _check_domain_license(request: Request, qubits: int) -> str:
    """License check for domain APIs (pharma, logistics, finance, etc.).

    Uses DOMAIN_LICENSE_LIMITS where professional/enterprise/unlimited
    can access the full WASM/Unlimited range (up to 1Q+), because
    domain APIs compute qubits internally from problem size (n_compounds × k)
    rather than accepting raw qubit counts from the user.
    """
    info = getattr(request.state, "license", None)
    if not info:
        raise HTTPException(
            status_code=401,
            detail=(
                "Потрібна перевірка ліцензії. "
                "Надайте заголовок X-License-Key."
            ),
        )
    tier = info.get("tier", "starter")
    limit = DOMAIN_LICENSE_LIMITS.get(tier, 1_023)
    if qubits > limit:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Розмір задачі потребує {qubits:,} обчислювальних одиниць, але "
                f"ліміт домену для тарифу {tier} — {limit:,}. Оновіть тариф."
            ),
        )
    return tier


async def _check_domain_license_or_credit(
    request: Request, qubits: int, endpoint: str = "", tool: Optional[str] = None,
) -> str:
    """Domain license check with a free/credit-tier fallback.

    Licensed request → three checks in order, all sourced from the
    per-ACCOUNT LicenseV2 (api.utils.license_v2), not a static per-tier
    dict (K-245, 06.09.2026 -- see audit/findings/K.md K-244/K-245 for
    why this matters: an admin-configured "contract" tier's custom limits
    were previously unreachable from this code path, and calls_per_day
    was declared everywhere but enforced nowhere):
      1. license.is_configured -- False for a "contract" tier an admin
         hasn't filled in yet -- blocks everything with a clear 403.
      2. check_tool_allowed(license, tool) when a caller passes `tool`
         (pharma.py/genomics/compliance route handlers pass their own
         tool name; logistics/finance/government/climate never pass one
         and are unaffected).
      3. qubits <= license.max_qubits (the account's own value, falling
         back to its tier's default -- see LicenseV2.from_state).
      4. check_and_consume_daily_call -- real, atomic, resets at UTC
         midnight; calls_per_day was previously declared but read by no
         code path at all.

    No license → mirrors lab_assistant.py's free tier: gated by
    DOMAIN_LICENSE_LIMITS["free"] (=100, pre-existing but previously
    unused), account resolved from the JWT only in this branch, and
    1 credit deducted per call via api/utils/credit_manager.py::deduct_credit.
    """
    info = getattr(request.state, "license", None)
    if info:
        from api.utils.license_v2 import (
            LicenseV2, check_tool_allowed, check_and_consume_daily_call,
            ToolNotAllowedError,
        )

        license = LicenseV2.from_state(info)

        if license.tier == "contract" and not license.is_configured:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Контрактний пакет ще не налаштовано адміністратором. "
                    "Зверніться до підтримки."
                ),
            )

        if tool is not None:
            try:
                check_tool_allowed(license, tool)
            except ToolNotAllowedError as exc:
                raise HTTPException(status_code=403, detail=str(exc))

        limit = license.max_qubits if license.max_qubits is not None else DOMAIN_LICENSE_LIMITS.get(license.tier, 1_023)
        if limit != -1 and qubits > limit:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Розмір задачі потребує {qubits:,} обчислювальних одиниць, але "
                    f"ліміт домену для тарифу {license.tier} — {limit:,}. Оновіть тариф."
                ),
            )

        license_key = getattr(request.state, "license_key", "") or ""
        ok, remaining = await check_and_consume_daily_call(license_key, license)
        if not ok:
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Досягнуто денний ліміт викликів для тарифу '{license.tier}' "
                    f"({license.calls_per_day:,}/день). Спробуйте завтра або "
                    "оновіть тариф."
                ),
            )

        return license.tier

    limit = DOMAIN_LICENSE_LIMITS["free"]
    if qubits > limit:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Розмір задачі потребує {qubits:,} обчислювальних одиниць, але "
                f"ліміт безкоштовного тарифу — {limit:,}. "
                "Додайте ліцензійний ключ або зменшіть розмір пакета."
            ),
        )

    from api.utils.org_manager import resolve_account_id
    from api.utils.credit_manager import deduct_credit

    user_id = await resolve_account_id(request)
    ok, _balance = await deduct_credit(user_id, endpoint=endpoint)
    if not ok:
        raise HTTPException(
            status_code=402,
            detail=(
                "Баланс кредитів безкоштовного тарифу — 0. "
                "Додайте ліцензійний ключ або поповніть кредити на /billing/credits."
            ),
        )
    return "free"


def build_engine_info() -> dict:
    """
    Return standardised engine information dict for capabilities endpoints.
    Numbers are empirically verified (April 2026 benchmarks).
    """
    return {
        "rust_native": {
            "name": "Rust Native (OmegaNativeEngine)",
            "qubit_range": "1 – 105",
            "peak_throughput": "271M ops/sec (10K batch)",
            "complexity": "O(1)",
            "tier": "Starter and above",
            "note": "Accurate up to N=105 (f64 mantissa horizon); N≥106 → asymptotic_crossover",
        },
        "asymptotic_crossover": {
            "name": "Asymptotic Crossover (Mantissa Horizon N=106)",
            "qubit_range": "106 – 1,023",
            "peak_throughput": "Direct constant return — no FPU computation",
            "complexity": "O(1)",
            "tier": "Starter and above",
            "note": "P=1.0, X=0.0, Y=1.0 — mathematically correct Grover limit",
        },
        "wasm_log_tensor": {
            "name": "WASM Log-Scalar",
            "qubit_range": "1,024 – 5,000,000,000",
            "peak_throughput": "2.2M ops/sec",
            "complexity": "O(1)",
            "tier": "Professional and above",
            "note": "IEEE 754 F64 barrier bypassed via Log-Scalar representation",
        },
        "wasm_unlimited_sovereign": {
            "name": "WASM Unlimited Sovereign",
            "qubit_range": "> 5,000,000,000 (up to 18.4 × 10¹⁸)",
            "peak_throughput": "2.2M ops/sec",
            "complexity": "O(1)",
            "tier": "Unlimited",
        },
    }


def build_license_tiers() -> dict:
    """Standardised license tier info for capabilities endpoints.

    K-245 (06.09.2026): max_qubits now read from the canonical
    api.utils.license_v2._TIER_DEFAULTS_V2 (see DOMAIN_LICENSE_LIMITS
    above for the full history of why). Prices are read from
    api.routes.subscriptions.PLANS -- this dict had drifted to "$500/
    month" for starter after K-243's price change to $29/month, a live
    example of exactly the duplication problem this canonicalization
    fixes."""
    try:
        from api.utils.license_v2 import _TIER_DEFAULTS_V2
        from api.routes.subscriptions import PLANS

        def _price_str(tier: str) -> str:
            cents = PLANS[tier]["price_monthly"]
            return f"${cents / 100:.0f}/month"

        return {
            "starter":      {"max_qubits": _TIER_DEFAULTS_V2["starter"]["max_qubits"],
                              "engine": "rust_native+wasm", "price": _price_str("starter")},
            "professional": {"max_qubits": _TIER_DEFAULTS_V2["professional"]["max_qubits"],
                              "engine": "rust_native+wasm", "price": _price_str("professional")},
            "enterprise":   {"max_qubits": _TIER_DEFAULTS_V2["enterprise"]["max_qubits"],
                              "engine": "rust_native+wasm", "price": _price_str("enterprise")},
            "unlimited":    {"max_qubits": _TIER_DEFAULTS_V2["unlimited"]["max_qubits"],
                              "engine": "rust_native+wasm_unlimited",
                              "price": f"${PLANS['unlimited']['price_monthly'] / 100:,.0f}/month"},
        }
    except Exception:
        logger.warning("build_license_tiers: canonical source unavailable, using static fallback")
        return {
            "starter":      {"max_qubits": 20_000,      "engine": "rust_native+wasm", "price": "$29/month"},
            "professional": {"max_qubits": 200_000,     "engine": "rust_native+wasm", "price": "$49/month"},
            "enterprise":   {"max_qubits": 1_000_000,   "engine": "rust_native+wasm", "price": "$79/month"},
            "unlimited":    {"max_qubits": 1_000_000_000_000_000_000, "engine": "rust_native+wasm_unlimited", "price": "$50,000/month"},
        }
