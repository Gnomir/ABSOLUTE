"""
aqoe_engine — ecosystem-independent AQOE amplitude engine (LogScalar Core™).

STATUS: active development. The "frozen kernel" discipline describes the
production state after deployment; during development the kernel is open to
change, with every numeric change deliberate, tested and re-registered.

Public API (kernel, always imported eagerly):
    compute_amplitude(qubits, target=1.0) -> AmplitudeResult(probability, x, y, engine)

Public API (DDLA control plane — see TECHNICAL_SPECIFICATION_UA.md): the flat
root names below are *derived* from each control-plane module's own ``__all__``
at import time (never re-listed here, so the two cannot drift apart). Examples:
    run_closed_loop / run_closed_loop_tensor / apply_preflight  (governor)
    Ledger / verify_ledger_against_kernel / build_passport       (ledger/proof)
    enforce_domain_policy / resolve_poincare_enabled            (domain_policy)

Routing plane (compute_amplitude, LogScalar Core v2.0.1) dispatches the
Paper-09 architecture (§4.4) to exactly two engines:
    Tier 1: Rust Native              (N < 107)                    -> engine "rust_native"
    Tier 2: Asymptotic Crossover     (N >= 107)                   -> P = 1.0 (Mantissa-Horizon certainty)
    Fallback: pure Python            (guaranteed, any N, never raises)
Tiers 3/4 (WASM Log-Scalar / Unlimited Sovereign, 1024 <= N <= 5e9 and
N > 5e9) are the Paper-09 *reference* taxonomy kept as a reserved hybrid /
browser bridge (wasm_engine.py, for direct/adapter use) — they are NOT
routed through compute_amplitude as of v2.0.1, where every N >= 107
collapses to the exact certainty P = 1.0.

selected by the Poincaré disk hyperbolic radius R(N) = tanh(log2(N+1)/10).

`qubits` is a mathematical dimensionality parameter, not a physical qubit —
this package uses no quantum hardware, no quantum libraries, no simulators.

This package has zero dependencies outside the Python standard library, the
bundled compiled Rust extension (_native/omega_core_native.pyd) and WASM
binary (_native/omega_core.wasm), and the third-party `numpy` / `wasmtime`
packages — no api/, engines/, holomisha/, Redis, or FastAPI coupling.
See README.md for the extraction/freeze rationale and audit history.
"""
import os as _os
import sys as _sys

_NATIVE_DIR = _os.path.join(_os.path.dirname(__file__), "_native")
if _NATIVE_DIR not in _sys.path:
    _sys.path.insert(0, _NATIVE_DIR)

from .router import compute_amplitude, engine_for_qubits, AmplitudeResult
from .regime import (
    NumericalRegime,
    EXACT_THRESHOLD,
    MANTISSA_HORIZON_THRESHOLD,
    LOG_SCALE_THRESHOLD,
)
from .poincare import PoincareDiskMetric
from .fallback import AmplitudeEngine
from .adapter import get_quantum_adapter, QuantumAdapter, HardwareCapabilities

__version__ = "2.0.1-dev"

# Kernel fast-path names (imported eagerly above) — the historical public API.
_KERNEL_API = [
    "compute_amplitude",
    "engine_for_qubits",
    "AmplitudeResult",
    "NumericalRegime",
    "PoincareDiskMetric",
    "AmplitudeEngine",
    "get_quantum_adapter",
    "QuantumAdapter",
    "HardwareCapabilities",
    "EXACT_THRESHOLD",
    "MANTISSA_HORIZON_THRESHOLD",
    "LOG_SCALE_THRESHOLD",
]

# ── DDLA control-plane public facade (LogScalar Core v2.0.1) ─────────────────
# Importing these submodules is stdlib-only and has NO numeric effect on the
# kernel. The flat root names are generated from each module's own ``__all__``
# (single source of truth) rather than hand-copied here, so this facade cannot
# silently drift from the modules it re-exports.
from . import (
    adaptation,
    blueprint,
    batch,
    hardware,
    compliance,
    proof,
    provenance,
    ledger,
    preflight,
    tensor,
    orchestrator,
    domain_policy,
    governor,
    attestation,
    challenge,
)

_CONTROL_PLANE_MODULES = (
    adaptation, blueprint, batch, hardware, compliance, proof, provenance,
    ledger, preflight, tensor, orchestrator, domain_policy, governor, attestation,
    challenge,
)

_control_plane_api: list = []
_bound: dict = {}
for _mod in _CONTROL_PLANE_MODULES:
    for _name in _mod.__all__:
        _obj = getattr(_mod, _name)
        _prev = _bound.get(_name)
        if _prev is not None and _prev is not _obj:
            raise ImportError(
                f"aqoe_engine: control-plane export collision for {_name!r} "
                f"({_mod.__name__} vs earlier module) — refuse to shadow."
            )
        globals()[_name] = _obj
        _bound[_name] = _obj
        _control_plane_api.append(_name)

del _mod, _name, _obj, _prev

__all__ = list(_KERNEL_API) + sorted(set(_control_plane_api))
