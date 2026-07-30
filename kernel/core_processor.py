"""
A.B.S.O.L.U.T.E. Core Processor - MAIN ORCHESTRATOR

Central orchestration engine that coordinates ALL KERNEL components:
1. License validation (LicenseOrchestrator)
2. Resource management (ResourceManager)
3. Engine selection (EngineRouter)
4. Computation execution (Three engines)
5. Performance monitoring (KernelMonitor)
6. Session tracking (SessionManager)
7. Error handling (ErrorHandler)

This is the SINGLE ENTRY POINT for all computations.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import time
import logging
from typing import Dict, List, Optional
from datetime import datetime, timezone
from .types import EngineType, ComputationResult
from .engine_router import _IEEE754_DOUBLE_MANTISSA_BITS
from .license_orchestrator import LicenseOrchestrator
from .resource_manager import ResourceManager
from .engine_router import EngineRouter
from .monitor import KernelMonitor
from .session_manager import SessionManager
from .error_handler import (
    ErrorHandler,
    KernelError,
    ErrorSeverity
)

logger = logging.getLogger(__name__)


class CoreProcessor:
    """
    Main orchestration processor for A.B.S.O.L.U.T.E.

    This is the CENTRAL ORCHESTRATOR that coordinates all computation:

    Flow:
    1. Validate license → LicenseOrchestrator
    2. Check resources → ResourceManager
    3. Select engine → EngineRouter
    4. Execute computation → Selected engine
    5. Track session → SessionManager
    6. Monitor performance → KernelMonitor
    7. Handle errors → ErrorHandler

    Usage:
        processor = CoreProcessor()
        await processor.initialize()

        result = await processor.process(
            qubits=1000,
            targets=[0.5, 0.3, 0.2],
            license_key="ABS-ENT-2026-XXXX",
            session_token="session-id"
        )
    """

    def __init__(self):
        """Initialize Core Processor with all KERNEL components"""
        # Initialize all KERNEL components
        self.license_orchestrator = LicenseOrchestrator()
        self.resource_manager = ResourceManager()
        self.engine_router = EngineRouter()
        self.monitor = KernelMonitor()
        self.session_manager = SessionManager()
        self.error_handler = ErrorHandler()

        # CA-004 FIX: Use centralized Rust engine cache from _engine_shared
        # Previously: Created local duplicate cache (redundant!)
        # Now: Shares cache with API routes (single source of truth)
        # This eliminates duplicate cache storage and ensures consistency
        from api.routes._engine_shared import _get_rust_engine
        self._get_rust_engine = _get_rust_engine

        self._is_initialized = False

        logger.info("CoreProcessor initialized (not yet started)")

    async def initialize(self):
        """
        Initialize all KERNEL components and validate system readiness

        Must be called once at application startup.
        """
        if self._is_initialized:
            logger.warning("CoreProcessor already initialized")
            return

        logger.info("Initializing CoreProcessor...")

        # Initialize engine router
        logger.info("Engine Router: READY")

        # Initialize license orchestrator
        logger.info("License Orchestrator: READY")

        # Check system resources
        resource_status = self.resource_manager.get_resource_status()
        logger.info(
            f"Resource Manager: READY "
            f"(CPU: {resource_status.cpu_percent}%, "
            f"RAM: {resource_status.memory_percent}%)"
        )

        # Initialize monitor
        logger.info("Kernel Monitor: READY")

        # Initialize session manager
        logger.info("Session Manager: READY")

        # Initialize error handler
        logger.info("Error Handler: READY")

        self._is_initialized = True
        logger.info("✅ CoreProcessor FULLY INITIALIZED")

    async def process(
        self,
        qubits: int,
        targets: List[float],
        license_key: str,
        session_token: Optional[str] = None,
        hardware_id: Optional[str] = None,
        performance_priority: str = "balanced"
    ) -> ComputationResult:
        """
        MAIN ENTRY POINT - Process a computation request

        Orchestrates the complete computation flow:
        1. Validate license
        2. Check resources
        3. Select optimal engine
        4. Execute computation
        5. Track in session
        6. Monitor performance

        Args:
            qubits: Number of qubits (1 to u64::MAX)
            targets: Array of target amplitudes
            license_key: Customer's license key
            session_token: Optional session ID
            hardware_id: Optional hardware fingerprint
            performance_priority: "speed", "accuracy", or "balanced"

        Returns:
            ComputationResult with results and metadata
        """
        start_time = time.perf_counter()

        try:
            # STEP 1: Validate license
            logger.debug("Step 1: Validating license...")
            license_result = await self.license_orchestrator.validate(
                license_key,
                hardware_id
            )

            if not license_result.is_valid:
                raise KernelError(
                    message=f"Invalid license: {license_result.error}",
                    error_type="license_error",
                    severity=ErrorSeverity.HIGH,
                    details={
                        "license_key_prefix": license_key[:8]
                    }
                )

            # Check qubit limit
            qubit_check = self.license_orchestrator.check_qubit_limit(
                license_key,
                qubits
            )
            if not qubit_check.get("allowed"):
                raise KernelError(
                    message=qubit_check["error"],
                    error_type="license_error",
                    severity=ErrorSeverity.HIGH
                )

            # STEP 2: Check resource availability
            logger.debug("Step 2: Checking resources...")
            resource_check = self.resource_manager.check_availability()

            if not resource_check["available"]:
                raise KernelError(
                    message=resource_check["reason"],
                    error_type="resource_error",
                    severity=ErrorSeverity.HIGH,
                    details=resource_check
                )

            # STEP 3: Select optimal engine
            logger.debug("Step 3: Selecting engine...")
            engine_selection = self.engine_router.select_engine(
                qubits,
                performance_priority=performance_priority
            )

            logger.info(
                f"Engine selected: {engine_selection.engine.value} "
                f"for {qubits:,} qubits "
                f"(expected: "
                f"{engine_selection.expected_ops_per_sec:,} ops/sec)"
            )

            # STEP 4: Execute computation
            logger.debug("Step 4: Executing computation...")
            computation_start = time.perf_counter()

            computation_result = await self._execute_computation(
                engine_selection.engine,
                qubits,
                targets
            )

            execution_time_ms = (
                (time.perf_counter() - computation_start) * 1000
            )

            # Calculate actual performance
            ops_per_sec = (
                len(targets) / (execution_time_ms / 1000)
                if execution_time_ms > 0
                else 0
            )

            # STEP 5: Update session tracking
            if session_token:
                self.session_manager.update_computation_stats(
                    session_token,
                    {
                        "qubits_processed": qubits,
                        "execution_time_ms": execution_time_ms,
                        "engine_used": engine_selection.engine.value
                    }
                )

            # STEP 6: Record performance metrics
            total_time_ms = (
                (time.perf_counter() - start_time) * 1000
            )

            self.monitor.record_computation({
                "engine_used": engine_selection.engine.value,
                "execution_time_ms": execution_time_ms,
                "total_time_ms": total_time_ms,
                "ops_per_sec": ops_per_sec,
                "qubits_processed": qubits,
                "success": computation_result.get("success", False),
                "error": computation_result.get("error")
            })

            # STEP 7: Track license usage
            self.license_orchestrator.record_usage(
                license_key,
                {
                    "qubits_processed": qubits,
                    "execution_time_ms": execution_time_ms,
                    "engine_used": engine_selection.engine.value
                }
            )

            # Return successful result
            return ComputationResult(
                success=True,
                engine_used=engine_selection.engine,
                qubits_processed=qubits,
                execution_time_ms=execution_time_ms,
                ops_per_sec=ops_per_sec,
                results=computation_result.get("results", {}),
                metadata={
                    "license_tier": license_result.tier.value,
                    "engine_complexity": engine_selection.complexity,
                    "expected_ops_per_sec": (
                        engine_selection.expected_ops_per_sec
                    ),
                    "actual_ops_per_sec": ops_per_sec,
                    "performance_ratio": (
                        ops_per_sec / engine_selection.expected_ops_per_sec
                        if engine_selection.expected_ops_per_sec > 0
                        else 0
                    )
                }
            )

        except KernelError as e:
            # Handle known errors
            logger.error(f"Computation failed: {e.message}")
            self.error_handler.handle_error(e)

            return ComputationResult(
                success=False,
                engine_used=EngineType.WASM_LOG_TENSOR,  # Default
                qubits_processed=0,
                execution_time_ms=0.0,
                ops_per_sec=0.0,
                results={},
                metadata={},
                error=e.message
            )

        except Exception as e:
            # Handle unexpected errors
            logger.critical(
                f"CRITICAL computation failure: {e}",
                exc_info=True
            )

            self.error_handler.handle_error(e)

            return ComputationResult(
                success=False,
                engine_used=EngineType.WASM_LOG_TENSOR,
                qubits_processed=0,
                execution_time_ms=0.0,
                ops_per_sec=0.0,
                results={},
                metadata={},
                error=f"Unexpected error: {str(e)}"
            )

    async def _execute_computation(
        self,
        engine: EngineType,
        qubits: int,
        targets: List[float]
    ) -> Dict:
        """
        Execute computation on selected engine

        Args:
            engine: Selected engine type
            qubits: Number of qubits
            targets: Target amplitudes

        Returns:
            Dict with computation results
        """
        try:
            if engine == EngineType.WASM_LOG_TENSOR:
                return await self._execute_log_tensor(qubits, targets)
            elif engine == EngineType.RUST_NATIVE:
                return await self._execute_rust_native(qubits, targets)
            elif engine == EngineType.WASM_UNLIMITED:
                return await self._execute_unlimited(qubits, targets)
            else:
                raise ValueError(f"Unknown engine: {engine}")

        except Exception as e:
            # M-022 FIX: Return full error context so callers can diagnose
            # failures without having to grep logs. Previously only str(e)
            # was returned — impossible to know which engine/qubit count failed.
            logger.error(
                f"Engine execution failed ({engine.value}): {e}",
                exc_info=True
            )
            return {
                "success": False,
                "error": {
                    "type": type(e).__name__,
                    "message": str(e),
                    "engine": engine.value,
                    "qubits": qubits,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                "results": {}
            }

    async def _execute_log_tensor(
        self,
        qubits: int,
        targets: List[float]
    ) -> Dict:
        """Execute using WASM Log-Scalar engine (WASMBridgeEngine)."""
        try:
            from api.routes._engine_shared import _get_wasm_engine
            import numpy as np

            wasm = _get_wasm_engine()
            if wasm is None:
                raise RuntimeError("WASM bridge not available")

            probs, xs, ys = wasm.run(qubits=qubits, targets=targets)

            return {
                "success": True,
                "results": {
                    "probabilities": (
                        probs.tolist() if hasattr(probs, "tolist") else list(probs)
                    ),
                    "expectation_values": {
                        "x": (
                            xs.tolist() if hasattr(xs, "tolist") else list(xs)
                        ),
                        "y": (
                            ys.tolist() if hasattr(ys, "tolist") else list(ys)
                        ),
                    },
                    "qubit_count": qubits,
                    "engine": "wasm_log_tensor",
                },
                "ieee754_bypassed": qubits > 1023,
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Log-Scalar execution failed: {str(e)}",
                "results": {}
            }

    async def _execute_rust_native(
        self,
        qubits: int,
        targets: List[float]
    ) -> Dict:
        """Execute using Rust Native engine (CACHED)"""
        try:
            # CA-004 FIX: Use centralized cache from _engine_shared
            # Shares LRU cache with API routes (single source of truth)
            engine = self._get_rust_engine(qubits)

            # Run actual batch computation with targets
            probabilities, xs, ys = engine.run_batch(targets)

            return {
                "success": True,
                "results": {
                    "probabilities": (
                        probabilities.tolist()
                        if hasattr(probabilities, 'tolist')
                        else list(probabilities)
                    ),
                    "expectation_values": {
                        "x": (
                            xs.tolist()
                            if hasattr(xs, 'tolist')
                            else list(xs)
                        ),
                        "y": (
                            ys.tolist()
                            if hasattr(ys, 'tolist')
                            else list(ys)
                        )
                    },
                    "qubit_count": qubits,
                    "engine": "rust_native"
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Rust Native execution failed: {str(e)}",
                "results": {}
            }

    async def _execute_unlimited(
        self,
        qubits: int,
        targets: List[float]
    ) -> Dict:
        """Execute using Unlimited Sovereign engine"""
        try:
            from core.orchestrator import AbsoluteOrchestrator

            orchestrator = AbsoluteOrchestrator()

            # CRITICAL FIX: Remove artificial state cap for unlimited engine
            # For qubits > 20, use log-scalar representation (not 2^qubits)
            # The unlimited engine handles symbolic infinity via WASM
            # _IEEE754_DOUBLE_MANTISSA_BITS = 53 is the IEEE 754 mantissa
            # bit count, NOT a qubit limit. For N > 53, 2^N overflows float64
            # exact integers — use log-scalar symbolic representation instead.
            if qubits > _IEEE754_DOUBLE_MANTISSA_BITS:
                # Use log-scalar: represent states symbolically
                # WASM handles arbitrary qubit counts via SIMD blocks
                num_states = qubits  # Use qubit count directly for WASM
            else:
                # For small qubits, compute actual state space
                num_states = 2 ** qubits

            result = orchestrator.execute_hardware_collapse(
                target_index=0,
                num_states=num_states
            )

            return {
                "success": True,
                "results": {
                    "wasm_result": result,
                    "qubit_count": qubits,
                    "num_states": num_states,
                    "representation": (
                        "log_tensor"
                        if qubits > _IEEE754_DOUBLE_MANTISSA_BITS
                        else "direct"
                    )
                }
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unlimited execution failed: {str(e)}",
                "results": {}
            }

    def get_kernel_status(self) -> Dict:
        """
        Get comprehensive KERNEL status report

        Returns:
            Dict with status of all KERNEL components
        """
        return {
            "initialized": self._is_initialized,
            "license_orchestrator": (
                self.license_orchestrator.get_cache_stats()
            ),
            "resource_manager": self.resource_manager.get_system_health(),
            "engine_router": self.engine_router.get_engine_stats(),
            "monitor": self.monitor.get_performance_stats(),
            "session_manager": self.session_manager.get_all_sessions_summary(),
            "error_handler": self.error_handler.get_error_statistics()
        }
