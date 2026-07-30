"""
Pytest configuration for A.B.S.O.L.U.T.E. tests

Adds project root and core/ directory to Python path.
Provides shared fixtures used across all test modules.
"""
import sys
import pytest
from pathlib import Path


def pytest_configure(config):
    """Add project root and core directory to Python path."""
    project_root = Path(__file__).parent.parent
    for p in [str(project_root), str(project_root / "core")]:
        if p not in sys.path:
            sys.path.insert(0, p)


# ──────────────────────────────────────────────────────────────────────────────
# Shared fixtures
# ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def amplitude_engine():
    """Python AmplitudeEngine instance with 1 000 qubits."""
    from core.amplitude_engine import AmplitudeEngine
    return AmplitudeEngine(qubit_count=1000)


@pytest.fixture
def wasm_bridge():
    """WASMBridgeEngine instance (SIMD enabled)."""
    from engines.wasm_bridge import WASMBridgeEngine
    return WASMBridgeEngine(use_simd=True)


@pytest.fixture
def native_engine():
    """OmegaNativeEngine instance (512 qubits)."""
    from omega_core_native import OmegaNativeEngine
    return OmegaNativeEngine(512)
