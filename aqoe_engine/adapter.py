"""
adapter.py — hardware-aware auto-configuration entry point.

`get_quantum_adapter()` probes what is ACTUALLY available on this machine
(does the Rust Native extension really import? does the WASM runtime
really initialize?) and returns a QuantumAdapter that reports it — so a
deploying microservice can fail fast at startup instead of silently
running every call through the Python fallback tier (~100x slower) and
only noticing under load.

This does NOT change per-call routing — which engine serves a given
`qubits` value is always decided dynamically by the Poincaré-geometric
router in router.py, exactly as it is when calling compute_amplitude()
directly. This module is a diagnostics/reporting layer on top of it, for
deployment-time validation (`assert_production_ready()`) and observability
(`report()`, e.g. wiring into a health-check endpoint).

No detection here is assumed or hard-coded — both probes actually import
the extension / initialize the WASM engine and catch the real result.
"""
from __future__ import annotations

import os
import platform
from dataclasses import dataclass
from typing import Optional

from .router import compute_amplitude, engine_for_qubits, AmplitudeResult


@dataclass(frozen=True)
class HardwareCapabilities:
    rust_native_available: bool
    rust_native_error: Optional[str]
    wasm_available: bool
    wasm_error: Optional[str]
    python_fallback_available: bool  # always True — the guaranteed tier
    platform_machine: str
    platform_system: str
    python_implementation: str
    python_version: str
    cpu_count: Optional[int]


def _detect_rust_native() -> tuple[bool, Optional[str]]:
    try:
        import omega_core_native  # noqa: F401
        return True, None
    except Exception as e:  # noqa: BLE001 - genuinely want any failure reason
        return False, f"{type(e).__name__}: {e}"


def _detect_wasm() -> tuple[bool, Optional[str]]:
    try:
        from .wasm_engine import WASMBridgeEngine
        engine = WASMBridgeEngine(use_simd=True)
        if not engine.simd_initialized:
            return False, "WASMBridgeEngine constructed but simd_initialized=False"
        return True, None
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


def detect_hardware() -> HardwareCapabilities:
    """Run the actual detection probes. No assumptions — this really
    imports omega_core_native and really initializes a WASM engine."""
    rust_ok, rust_err = _detect_rust_native()
    wasm_ok, wasm_err = _detect_wasm()
    try:
        cpu_count = os.cpu_count()
    except Exception:  # noqa: BLE001
        cpu_count = None
    return HardwareCapabilities(
        rust_native_available=rust_ok,
        rust_native_error=rust_err,
        wasm_available=wasm_ok,
        wasm_error=wasm_err,
        python_fallback_available=True,
        platform_machine=platform.machine(),
        platform_system=platform.system(),
        python_implementation=platform.python_implementation(),
        python_version=platform.python_version(),
        cpu_count=cpu_count,
    )


class QuantumAdapter:
    """
    Hardware-aware facade over aqoe_engine.

    Exposes the same compute_amplitude()/engine_for_qubits() as the module
    top level, plus deployment-time diagnostics (`assert_production_ready`,
    `report`). Constructing this does not skip the router's per-call
    fallback chain (Rust -> Asymptotic -> WASM -> Python) — it's still live
    even if `capabilities` says an engine is available, in case it fails
    mid-run rather than at startup.
    """

    def __init__(self, capabilities: HardwareCapabilities):
        self.capabilities = capabilities

    def compute_amplitude(self, qubits: int, target: float = 1.0) -> AmplitudeResult:
        return compute_amplitude(qubits, target)

    def engine_for_qubits(self, qubits: int) -> str:
        return engine_for_qubits(qubits)

    def assert_production_ready(self) -> None:
        """
        Raise RuntimeError if this deployment would silently serve every
        call from the Python-only fallback tier. The fallback exists so the
        ENGINE never crashes — not so a misconfigured deployment (missing
        native extension, missing wasmtime, wrong platform build) can go
        unnoticed running ~100x slower than expected until someone asks why.
        """
        if not self.capabilities.rust_native_available and not self.capabilities.wasm_available:
            raise RuntimeError(
                "Neither Rust Native nor WASM is available on this machine — "
                "every call will silently use the Python fallback tier "
                "(~1-3M ops/sec instead of ~15M-1B+ ops/sec). "
                f"Rust Native error: {self.capabilities.rust_native_error!r}. "
                f"WASM error: {self.capabilities.wasm_error!r}. "
                "See BUILDING.md to rebuild the native/WASM binaries for this platform."
            )

    def report(self) -> dict:
        """Human/JSON-serializable capability report — e.g. for a health-check endpoint."""
        c = self.capabilities
        return {
            "rust_native": {"available": c.rust_native_available, "error": c.rust_native_error},
            "wasm": {"available": c.wasm_available, "error": c.wasm_error},
            "python_fallback": {"available": c.python_fallback_available},
            "platform": f"{c.platform_system}/{c.platform_machine}",
            "python": f"{c.python_implementation} {c.python_version}",
            "cpu_count": c.cpu_count,
        }


def get_quantum_adapter() -> QuantumAdapter:
    """
    Auto-detect hardware capabilities and return a configured QuantumAdapter.

    Usage:
        adapter = get_quantum_adapter()
        adapter.assert_production_ready()   # optional: fail fast at startup
        result = adapter.compute_amplitude(1_000_000_000)
        print(adapter.report())             # e.g. for a /health endpoint
    """
    return QuantumAdapter(detect_hardware())
