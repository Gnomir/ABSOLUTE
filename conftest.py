"""
Pytest configuration for A.B.S.O.L.U.T.E. tests

Adds project root and core/ directory to Python path.
Provides shared fixtures used across all test modules.
"""
import sys
import pytest
from pathlib import Path


def pytest_configure(config):
    """
    Add project root and core directory to Python path — project_root MUST
    end up before core/ (see core/poincare_disk_metric.py's docstring note
    on the utils/ vs core/utils/ name collision this prevents).

    pytest itself already inserts the rootdir (project_root) into sys.path
    before conftest.py runs (as part of locating this very file), so a
    naive "insert(0, p) only if p not already in sys.path" guard silently
    no-ops for project_root and only freshly inserts core/ at position 0 —
    which puts core/ BEFORE the pre-existing project_root entry, the exact
    opposite of what's intended. Force project_root to the front
    unconditionally instead of trusting its prior position.
    """
    project_root = str(Path(__file__).parent)
    core_path = str(Path(__file__).parent / "core")

    sys.path[:] = [p for p in sys.path if p not in (project_root, core_path)]
    sys.path.insert(0, core_path)
    sys.path.insert(0, project_root)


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


@pytest.fixture(scope="session", autouse=True)
def seed_admin_user():
    """
    Seed admin user for integration tests.

    This fixture runs once per test session and ensures the admin user
    exists in the authentication database for integration tests that
    require admin authentication.
    """
    import os
    os.environ["TEST_MODE"] = "true"

    try:
        from api.middleware.jwt_auth import get_auth_manager
        auth = get_auth_manager()

        # Try to register admin user (will fail if already exists)
        try:
            auth.register_user('admin', 'Admin123!', role='admin')
        except Exception:
            # User already exists or other expected error
            pass
    except Exception as e:
        # If auth manager not available, skip silently
        # Tests will fail with clear error message if admin is actually needed
        pass

    yield
