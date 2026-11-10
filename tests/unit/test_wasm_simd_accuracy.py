"""WASM SIMD-path accuracy guard (ISS-038).

The SIMD loop of process_omega_batch_simd handles every pair of targets; only an
odd-length batch's last element takes the scalar remainder path (exact libm::asin).
Single-target probes (e.g. cross_engine_consensus) therefore never exercise the
SIMD loop — which is how a Remez-approximate asin (P error up to ~4e-3 at q=4)
and a missing r∈[0,1] clamp (P≈1.46e18 for M>2^q) went unnoticed.

Guards the whole class: a result must not depend on batch position, must match
P = cos²(2εθ) exactly (mpmath reference), and must stay in [0, 1] for any M.
"""
import os

import numpy as np
import pytest
from mpmath import asin, cos, floor, mp, mpf, pi, sqrt

WASM_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "core", "omega_core.wasm")
QUBITS = [2, 3, 4, 6, 8, 10, 16, 20, 30, 40, 53]
TOL = 1e-10

mp.dps = 50


def _ref_p(q: int, m: float) -> float:
    th = asin(sqrt(mpf(m) / mpf(2) ** q))
    k_raw = pi / (4 * th) - mpf(1) / 2
    return float(cos(2 * (floor(k_raw + mpf(1) / 2) - k_raw) * th) ** 2)


def _targets(q: int) -> list:
    return sorted({t for t in (1.0, 2.0, 3.0, 7.0, float(2 ** max(q - 2, 0))) if t < 2 ** q})


@pytest.fixture(scope="module")
def engine():
    if not os.path.exists(WASM_PATH):
        pytest.skip("core/omega_core.wasm not built (cargo build --target wasm32-unknown-unknown)")
    from engines.wasm_bridge import WASMBridgeEngine
    e = WASMBridgeEngine(use_simd=True)
    e.initialize_wasm(WASM_PATH)
    return e


@pytest.mark.parametrize("q", QUBITS)
def test_simd_lanes_match_exact_formula(engine, q):
    """Even-length batch → every element goes through the SIMD loop."""
    t = _targets(q)
    p = engine.run(q, np.array(t + t))[0]
    for i, m in enumerate(t + t):
        assert abs(p[i] - _ref_p(q, m)) < TOL, f"q={q} M={m}: {p[i]!r} vs {_ref_p(q, m)!r}"


@pytest.mark.parametrize("q", QUBITS)
def test_result_independent_of_batch_position(engine, q):
    """Same target as SIMD lane and as scalar remainder must give the same P."""
    for m in _targets(q):
        simd = engine.run(q, np.array([m, m]))[0][0]
        scalar = engine.run(q, np.array([m]))[0][0]
        assert abs(simd - scalar) < 1e-12, f"q={q} M={m}: SIMD {simd!r} vs scalar {scalar!r}"


@pytest.mark.parametrize("q", [2, 4, 10, 53])
def test_out_of_domain_is_nan_not_fabricated(engine, q):
    """M > 2^q is outside the Grover domain: NaN (native engine decision A-10, 2026-08-16),
    never a fabricated finite P such as 1.46e18 — in SIMD lanes and remainder.
    (M < 0 is rewritten to 1e-10 by engines/wasm_bridge.py before WASM sees it — ISS-039.)"""
    bad = np.array([float(2 ** q) * 4, 1e300])
    for batch in (np.concatenate([bad, bad]), bad):
        p = engine.run(q, batch)[0]
        assert np.all(np.isnan(p)), f"q={q}: {p}"


@pytest.mark.parametrize("q", QUBITS)
def test_wasm_simd_matches_rust_native(engine, q):
    """Cross-engine parity in-domain, measured on the SIMD path (not a single target)."""
    native = pytest.importorskip("omega_core_native")
    t = np.array(_targets(q) * 2)
    w = engine.run(q, t)[0]
    r = np.asarray(native.OmegaNativeEngine(q).run_batch(t)[0])
    assert np.max(np.abs(w - r)) < 1e-12, f"q={q}: wasm {w} vs rust {r}"
