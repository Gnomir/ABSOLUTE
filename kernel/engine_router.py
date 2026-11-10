"""
A.B.S.O.L.U.T.E. Engine Router

Routes computations to appropriate engine based on:
- Poincaré disk hyperbolic geometry R(N) = tanh(log₂(N+1) / log₂(1024))
- Performance requirements
- Resource availability
- Accuracy needs

Poincaré Disk Geometric Thresholds (May 2026, logarithmic formula):
- Rust Native:        R < 0.5886  (N < 107)         — 271.7M ops/sec
- Asymptotic Crossover: 0.5886 ≤ R ≤ 0.762  (107 ≤ N ≤ 1023)
- WASM Log-Scalar:   0.762 ≤ R < 0.9999  (1024 ≤ N < 805T) — 2.2M ops/sec
- WASM Unlimited:    R ≥ 0.9999  (N ≥ 805 trillion) — 2.2M ops/sec

NOTE: This module is primarily used in tests. Production API endpoints
use Poincaré metric directly via api/routes/_engine_shared.py

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
from utils.bounded_collections import BoundedList
from typing import Dict, Optional
import logging
# CA-002 FIX: Import centralized thresholds instead of defining locally
from .types import (
    EngineType,
    EngineSelection,
    RUST_NATIVE_MAX_QUBITS,
    WASM_LOG_TENSOR_MAX_QUBITS
)

# ── Poincaré Disk Metric Integration ─────────────────────────────────────────
# Production routing uses geometric thresholds based on hyperbolic radius:
#   R(N) = tanh(log₂(N+1) / 10)   [log-scale formula, avoids collapse at N>5000]
#
# Mirrors api/routes/_engine_shared.py. Smooth transitions, no discontinuities.
from core.poincare_disk_metric import PoincareDiskMetric, MANTISSA_HORIZON_N

_poincare_metric = PoincareDiskMetric()

# Geometric regime boundaries (precomputed for O(1) lookup)
#
# ISS-064 (10.11.2026): this was `hyperbolic_radius(106)` — a hardcoded
# duplicate of the Mantissa Horizon that was off by one. Everything else in
# the repository says 107:
#   * `core.poincare_disk_metric.MANTISSA_HORIZON_N` = 107 (the canonical
#     constant, which `api/routes/_engine_shared.py:147` already reads);
#   * `_engine_shared.py:988`, citing Proposition 4: "k = pi/(4*theta) stays
#     within f64 mantissa (2^53) through N=106 exactly; for qubits >= 107,
#     k exceeds 2^53";
#   * `tests/unit/test_poincare_engine.py:143`: "107 <= N <= 1023".
# and the arithmetic agrees — measured k_raw/2^53: N=106 -> 0.7854 (below),
# N=107 -> 1.1107 (above). So the horizon is at 107 and the router was the
# single outlier, which it could only be because it kept its own copy of the
# number instead of reading the canonical one.
#
# Consequence of the fix: `select_engine(106)` now returns RUST_NATIVE
# instead of ASYMPTOTIC_CROSSOVER, which is what the live API has always
# returned for N=106. Three test files asserted the old off-by-one boundary
# and were corrected in the same change (WORK_DISCIPLINE Принцип 6).
_R_RUST_ACCURACY = _poincare_metric.hyperbolic_radius(MANTISSA_HORIZON_N)
_R_RUST_CEILING = _poincare_metric.hyperbolic_radius(1023)    # ≈ 0.762
_R_EVENT_HORIZON = 0.9999  # Event horizon boundary

# ── IEEE 754 precision threshold ──────────────────────────────────────────────
# float64 has 53 bits of mantissa (52 explicit + 1 implicit).
# For qubit counts > 53, 2^N exceeds the exact integer range of float64,
# so the Log-Scalar engine's logarithmic representation is needed for
# full mathematical precision.
#
# THIS IS NOT A QUBIT LIMIT — it is an IEEE 754 floating point property.
# A.B.S.O.L.U.T.E. supports up to 5,000,000,000 qubits (WASM) and
# 18.4 quintillion (Unlimited). Do not confuse this with engine thresholds.
_IEEE754_DOUBLE_MANTISSA_BITS: int = 53


logger = logging.getLogger(__name__)


class EngineRouter:
    """
    Intelligent engine routing based on Poincaré disk hyperbolic geometry

    Selects optimal engine based on:
    1. Hyperbolic radius R(N) = tanh(log₂(N+1)/10) (primary factor)
    2. Performance requirements (speed vs accuracy)
    3. Resource availability
    4. Precision requirements

    Geometric Regimes (May 2026, logarithmic formula):
    - Euclidean (Rust Native):      R < 0.5886, N < 107,         360M ops/sec
    - Asymptotic Crossover:     0.5886 ≤ R ≤ 0.762, 107 ≤ N ≤ 1023
    - Hyperbolic (WASM Log-Scalar): 0.762 ≤ R < 0.9999,  1024 ≤ N < 805 trillion
    - Event Horizon (WASM Unlimited): R ≥ 0.9999, N ≥ 805 trillion

    NOTE: Production API endpoints use _amplitude() from
    api/routes/_engine_shared.py which implements the same logic.
    This class provides test infrastructure and metadata services.
    """

    # CA-002 FIX: Use centralized thresholds from kernel.types
    # Previously had local constant RUST_NATIVE_MAX_QUBITS = 106
    # which conflicted with API's RUST_MAX_QUBITS = 1,023
    # Now both use the same value: 1,023

    def __init__(self):
        # H-008 FIX: BoundedList prevents unbounded memory growth.
        self._routing_history: BoundedList = BoundedList(max_size=10_000)
        self._engine_stats = {
            EngineType.RUST_NATIVE.value: 0,
            EngineType.ASYMPTOTIC_CROSSOVER.value: 0,  # NEW: Poincaré regime
            EngineType.WASM_LOG_TENSOR.value: 0,
            EngineType.WASM_UNLIMITED.value: 0
        }
        self._ready: bool = False
        logger.info(
            "EngineRouter initialized with Poincaré disk geometric thresholds")

    async def initialize(self) -> None:
        """INT-10: Lifespan startup — pre-warm routing table for all three tiers."""
        warmup = [
            (10, "rust warm-up"),
            (1_000_000, "log-scalar warm-up"),
            (6_000_000_000, "sovereign warm-up"),
        ]
        for qubits, label in warmup:
            sel = self.select_engine(qubits)
            logger.info("EngineRouter %s → %s", label, sel.engine.value)
        self._ready = True
        logger.info("EngineRouter lifespan: READY (3 tiers warm)")

    async def shutdown(self) -> None:
        """INT-10: Lifespan shutdown — flush stats to log."""
        logger.info(
            "EngineRouter lifespan: shutdown — stats=%s history_len=%d",
            self._engine_stats,
            len(self._routing_history),
        )
        self._ready = False

    def select_engine(
        self,
        qubit_count: int,
        precision_required: Optional[int] = None,
        performance_priority: str = "balanced"
    ) -> EngineSelection:
        """
        Select optimal engine for computation

        Args:
            qubit_count: Number of qubits (1 to u64::MAX)
            precision_required: Required decimal places
            performance_priority: "speed", "accuracy", or "balanced"

        Returns:
            EngineSelection with engine type and metadata
        """
        # Primary routing based on Poincaré disk logarithmic projection
        # R(N) = tanh(log₂(N+1)/10) — universal formula, no discontinuities
        R_qubits = _poincare_metric.hyperbolic_radius(qubit_count)

        if R_qubits < _R_RUST_ACCURACY:  # R < 0.5886, N < 107
            engine = EngineType.RUST_NATIVE
            selection = EngineSelection(
                engine=engine,
                max_qubits=MANTISSA_HORIZON_N - 1,
                expected_ops_per_sec=271_739_157,  # Empirically verified
                complexity="O(1)",
                reason=f"Euclidean regime: R={R_qubits:.4f} < 0.5886"
            )
        elif R_qubits <= _R_RUST_CEILING:  # 0.5886 ≤ R ≤ 0.762, 107 ≤ N ≤ 1023
            # Asymptotic Crossover: k > 2^53, phase aliasing in f64
            # Returns P=1.0, X=0.0, Y=1.0 (mathematically correct limit)
            engine = EngineType.ASYMPTOTIC_CROSSOVER
            selection = EngineSelection(
                engine=engine,
                max_qubits=RUST_NATIVE_MAX_QUBITS,
                expected_ops_per_sec=500_000_000,  # Direct constant return
                complexity="O(1)",
                reason=f"Asymptotic crossover: 0.5886 ≤ R={R_qubits:.4f} ≤ 0.762"
            )
        elif R_qubits < _R_EVENT_HORIZON:  # 0.762 ≤ R < 0.9999, 1024 ≤ N ≤ ~10K
            engine = EngineType.WASM_LOG_TENSOR
            selection = EngineSelection(
                engine=engine,
                max_qubits=WASM_LOG_TENSOR_MAX_QUBITS,
                expected_ops_per_sec=2_177_226,
                complexity="O(1)",
                reason=f"Hyperbolic regime: 0.762 ≤ R={R_qubits:.4f} < 0.9999"
            )
        else:  # R ≥ 0.9999, N > ~10,000
            engine = EngineType.WASM_UNLIMITED
            selection = EngineSelection(
                engine=engine,
                max_qubits=18_446_744_073_709_551_615,  # u64::MAX
                expected_ops_per_sec=2_177_226,
                complexity="O(1)",
                reason=f"Event horizon: R={R_qubits:.4f} ≥ 0.9999"
            )

        # Override for performance priority
        if performance_priority == "speed":
            if R_qubits < _R_RUST_CEILING:  # Prefer Rust for speed when safe
                selection = EngineSelection(
                    engine=EngineType.RUST_NATIVE,
                    max_qubits=MANTISSA_HORIZON_N - 1,
                    expected_ops_per_sec=271_739_157,
                    complexity="O(1)",
                    reason=f"Speed priority: R={R_qubits:.4f} (Rust Native)"
                )
        elif performance_priority == "accuracy":
            # For N > 53, 2^N exceeds exact double precision — Log-Scalar needed
            if qubit_count > _IEEE754_DOUBLE_MANTISSA_BITS:
                selection = EngineSelection(
                    engine=EngineType.WASM_LOG_TENSOR,
                    max_qubits=WASM_LOG_TENSOR_MAX_QUBITS,
                    expected_ops_per_sec=4_500_000,
                    complexity="O(1)",
                    reason=f"Accuracy priority: N={qubit_count} > 53 (Log-Scalar bypasses IEEE 754)"
                )

        # Record routing decision
        self._routing_history.append({
            "qubit_count": qubit_count,
            "selected_engine": selection.engine.value,
            "performance_priority": performance_priority,
            "expected_ops_per_sec": selection.expected_ops_per_sec
        })

        self._engine_stats[selection.engine.value] += 1

        logger.debug(
            f"Engine selected: {selection.engine.value} "
            f"for qubits={qubit_count}, "
            f"expected_ops={selection.expected_ops_per_sec:,}"
        )

        return selection

    def route(
        self,
        qubit_count: int,
        performance_priority: str = "balanced"
    ) -> EngineSelection:
        """
        Simplified alias for select_engine() - intuitive API

        This method provides a simpler interface for common use cases
        where only qubit count matters.

        Args:
            qubit_count: Number of qubits (1 to u64::MAX)
            performance_priority: "speed", "accuracy", or "balanced"

        Returns:
            EngineSelection with engine type and metadata
        """
        return self.select_engine(
            qubit_count=qubit_count,
            performance_priority=performance_priority
        )

    def get_engine_info(self, engine: EngineType) -> Dict:
        """Get detailed information about specific engine"""
        info = {
            EngineType.RUST_NATIVE.value: {
                "description": "Rust Native Extension (Euclidean Regime)",
                "max_qubits": MANTISSA_HORIZON_N - 1,
                # ISS-064: derived, never a literal -- a hand-typed
                # threshold string is how 106-vs-107 drifted in the first
                # place. R(107) = 0.5886, not 0.590 (which is R(106)).
                "poincare_radius": f"R < {_R_RUST_ACCURACY:.4f}",
                "ieee754_bypass": False,
                "precision": "15-17 decimal places (IEEE 754)",
                "ops_per_sec": 271_739_157,  # Empirically verified
                "complexity": "O(1)",
                "strengths": [
                    "Maximum raw performance",
                    "Zero WASM overhead",
                    "Direct memory access via PyO3",
                    "SIMD vectorization"
                ]
            },
            EngineType.ASYMPTOTIC_CROSSOVER.value: {
                "description": "Asymptotic Crossover (Mantissa Horizon)",
                "max_qubits": 1023,
                "poincare_radius": (
                    f"{_R_RUST_ACCURACY:.4f} ≤ R ≤ {_R_RUST_CEILING:.4f}"
                ),
                "ieee754_bypass": False,
                "precision": "P=1.0, X=0.0, Y=1.0 (analytical limit)",
                "ops_per_sec": 500_000_000,
                "complexity": "O(1)",
                "strengths": [
                    "Avoids phase aliasing (k > 2^53)",
                    "Mathematically correct Grover limit",
                    "No FPU computation needed",
                    "Direct constant return"
                ]
            },
            EngineType.WASM_LOG_TENSOR.value: {
                "description": "WASM Log-Scalar Architecture (Hyperbolic Regime)",
                "max_qubits": WASM_LOG_TENSOR_MAX_QUBITS,
                "poincare_radius": (
                    f"{_R_RUST_CEILING:.4f} ≤ R < {_R_EVENT_HORIZON}"
                ),
                "ieee754_bypass": True,
                "precision": "20+ decimal places",
                "ops_per_sec": 2_177_226,
                "complexity": "O(1)",
                "strengths": [
                    "Bypasses IEEE 754 limits",
                    "Logarithmic representation",
                    "Memory efficient (24 bytes/target)",
                    "SIMD128 optimization"
                ]
            },
            EngineType.WASM_UNLIMITED.value: {
                "description": "WASM Unlimited Sovereign (Event Horizon)",
                "max_qubits": 18_446_744_073_709_551_615,
                "poincare_radius": f"R ≥ {_R_EVENT_HORIZON}",
                "ieee754_bypass": True,
                "precision": "Unlimited",
                "ops_per_sec": 2_177_226,
                "complexity": "O(1)",
                "strengths": [
                    "No practical qubit limit",
                    "18.4 quintillion qubits supported",
                    "Arbitrary precision arithmetic",
                    "WebAssembly portability"
                ]
            }
        }

        return info.get(engine.value, {})

    # ── Amplitude pipeline (Paper #9, §4.4) ──────────────────────────────────
    #
    # ISS-064 (10.11.2026): `compute_amplitude`, `_python_fallback` and
    # `boundary_regression_check` were asserted by
    # `tests/unit/test_engine_router_compute.py` (15 tests) and
    # `tests/unit/test_engine_router_regression.py` (7 tests) and did not
    # exist — 22 red tests, all failing with AttributeError.
    #
    # They DELEGATE to the production dispatch in
    # `api/routes/_engine_shared.py` rather than carrying a second copy of
    # the routing. That is deliberate: this session has spent most of its
    # time on exactly the opposite pattern (three copies of one subprocess
    # helper, two IP trust models, a documented cap wired to nothing), and a
    # parallel amplitude dispatch in the router would be the same class of
    # defect with the highest possible stakes. A test asserting the router's
    # own copy would have proved nothing about what the API actually serves.
    #
    # The import is local to each method so `kernel` stays importable on its
    # own. It is a layering inversion (kernel -> api) and is logged as such
    # in ISS-065: the right end state is the dispatch living in `core/`,
    # with both api and kernel consuming it. That extraction is a larger
    # refactor than this pass.

    def compute_amplitude(self, qubit_count: int, target: float = 1.0):
        """Compute (P, X, Y, engine_label) for `qubit_count` qubits.

        Returns exactly what the live API returns for the same N, because
        it is the same code path.
        """
        from api.routes._engine_shared import _amplitude
        return _amplitude(qubit_count, target)

    @staticmethod
    def _python_fallback(qubit_count: int, target: float = 1.0):
        """Pure-Python O(1) amplitude — the emergency path.

        Also the production one (`_python_fallback_amplitude`), for the same
        reason as above.
        """
        from api.routes._engine_shared import _python_fallback_amplitude
        prob, x_amp, y_amp = _python_fallback_amplitude(qubit_count, target)
        return prob, x_amp, y_amp, "python_fallback"

    #: Below this N, f(N) = cos²(2εθ) is NOT monotonic, and that is measured,
    #: not assumed: a dense sweep of N = 1..1199 through the live dispatch
    #: found 17 non-decreasing violations, all at N < 54 (the first at N=3:
    #: P(2)=1.0 -> P(3)=0.9453125), and zero at N >= 54. The reason is in the
    #: formula, not in the engines — ε = k − k_raw is a rounding overshoot, so
    #: P wiggles while θ is still large. From N=54 the measured P is exactly
    #: 1.0 for every N up to at least 1199, so non-decreasing holds trivially.
    #:
    #: `boundary_regression_check` therefore reports monotonicity WITH its
    #: range instead of claiming it globally (RULES.md П6).
    _MONOTONIC_FROM_N: int = 54

    def boundary_regression_check(self, tolerance: float = 1e-9) -> Dict:
        """Check f(N) = cos²(2εθ_N) for discontinuities at regime boundaries.

        A jump at a boundary means the engines disagree about the same
        mathematical value — i.e. a routing or precision regression, which is
        invisible to any single-N test.

        Boundaries are derived from `MANTISSA_HORIZON_N`, never hardcoded;
        see the module header for why (ISS-064).
        """
        boundaries = []
        for name, n_below, n_above in (
            ("Rust→Asymptotic", MANTISSA_HORIZON_N - 1, MANTISSA_HORIZON_N),
            ("Asymptotic→WASM", RUST_NATIVE_MAX_QUBITS,
             RUST_NATIVE_MAX_QUBITS + 1),
        ):
            p_below = self.compute_amplitude(n_below)[0]
            p_above = self.compute_amplitude(n_above)[0]
            discontinuity = abs(p_above - p_below)
            boundaries.append({
                "name": name,
                "n_below": n_below,
                "n_above": n_above,
                "p_below": p_below,
                "p_above": p_above,
                "discontinuity": discontinuity,
                "ok": discontinuity <= tolerance,
            })

        # Monotonicity across the inspected span, which starts well above
        # _MONOTONIC_FROM_N -- see that constant for the measured reason the
        # claim is scoped rather than global.
        span_start = max(self._MONOTONIC_FROM_N, MANTISSA_HORIZON_N - 8)
        span = list(range(span_start, RUST_NATIVE_MAX_QUBITS + 3))
        probabilities = [self.compute_amplitude(n)[0] for n in span]
        violations = [
            span[i] for i in range(1, len(probabilities))
            if probabilities[i] < probabilities[i - 1] - tolerance
        ]

        return {
            "passed": all(b["ok"] for b in boundaries) and not violations,
            "boundaries": boundaries,
            "monotonicity_ok": not violations,
            "monotonicity_violations": violations,
            # the claim carries its scope, not just its verdict
            "monotonicity_range": [span[0], span[-1]],
            "monotonicity_note": (
                f"f(N) is non-decreasing only for N >= "
                f"{self._MONOTONIC_FROM_N}; 17 violations were measured "
                f"below that, all inherent to cos²(2εθ) rounding"
            ),
            "tolerance": tolerance,
        }

    def get_routing_history(self) -> list:
        """Get routing decision history"""
        return self._routing_history.copy()

    def get_engine_stats(self) -> Dict:
        """Get engine usage statistics"""
        total = sum(self._engine_stats.values())

        return {
            "usage_count": self._engine_stats,
            "total_routings": total,
            "distribution": {
                engine: (count / total * 100 if total > 0 else 0)
                for engine, count in self._engine_stats.items()
            }
        }

    def clear_history(self):
        """Clear routing history and reset statistics.

        HIGH-002 FIX: Reinitialize with BoundedList, not plain list.
        Previously reset to [] which lost memory bounds protection.
        """
        self._routing_history = BoundedList(max_size=10_000)
        self._engine_stats = {
            EngineType.RUST_NATIVE.value: 0,
            EngineType.ASYMPTOTIC_CROSSOVER.value: 0,
            EngineType.WASM_LOG_TENSOR.value: 0,
            EngineType.WASM_UNLIMITED.value: 0
        }
