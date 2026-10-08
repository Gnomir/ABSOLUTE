# -*- coding: utf-8 -*-
"""
Tests for api/routes/math_tools.py (K-472, 09.10.2026, audit/findings/K.md).

Regression coverage for a real, live-confirmed bug: this module's own
_R_RUST_ACCURACY was hardcoded from hyperbolic_radius(106), a second,
independently-typed copy of the Mantissa Horizon boundary that drifted
by exactly one qubit from api/routes/_engine_shared.py's SSOT-sourced
threshold (core.poincare_disk_metric.MANTISSA_HORIZON_N = 107). The
public GET /math/poincare/{qubits} diagnostic endpoint reported
"Rust -> WASM crossover" for qubits=106 while the real _amplitude(106)
call actually used rust_native -- a user-facing contradiction at
exactly the boundary this project documents most carefully.

These tests cross-check math_tools' engine classification directly
against the REAL _amplitude() routing, rather than against a hardcoded
expected string, so a future re-introduction of this exact drift class
(two independently-maintained copies of the same threshold) fails
loudly instead of silently.
"""
import pytest

from api.routes.math_tools import _poincare_radius, _engine_from_radius
from api.routes._engine_shared import _amplitude


# math_tools' 4-way engine label -> the coarser 2-category split that
# actually matters for this cross-check: does _amplitude() do real
# per-element compute (rust_native) or take the degenerate P=1.0 path
# (asymptotic_crossover/wasm_*)?
_REAL_COMPUTE_LABELS = {"rust_native"}


@pytest.mark.parametrize("qubits", [1, 2, 53, 54, 90, 105, 106, 107, 108, 500, 1023])
def test_math_tools_engine_matches_real_amplitude_routing(qubits):
    """For every qubits value in and around the documented regime
    boundaries, math_tools' reported engine classification must agree
    with the real _amplitude() routing on whether this is the real
    rust_native compute path or not."""
    R = _poincare_radius(qubits)
    reported_engine = _engine_from_radius(R)

    _prob, _x, _y, real_engine = _amplitude(qubits)

    reported_is_real_compute = reported_engine == "rust_native"
    real_is_real_compute = real_engine in _REAL_COMPUTE_LABELS

    assert reported_is_real_compute == real_is_real_compute, (
        f"qubits={qubits}: math_tools reported '{reported_engine}' "
        f"but _amplitude() actually used '{real_engine}' -- "
        f"R={R}, _R_RUST_ACCURACY boundary mismatch"
    )


def test_qubits_106_is_the_last_real_compute_value():
    """The specific, named boundary this bug was found on: qubits=106
    is documented (Mantissa Horizon N=107) as the LAST value that gets
    real Rust Native compute. math_tools must agree."""
    R = _poincare_radius(106)
    assert _engine_from_radius(R) == "rust_native"

    _prob, _x, _y, real_engine = _amplitude(106)
    assert real_engine == "rust_native"


def test_qubits_107_crosses_into_asymptotic_crossover():
    """qubits=107 is the first value past the Mantissa Horizon -- both
    math_tools and the real engine must agree it's no longer real
    rust_native compute."""
    R = _poincare_radius(107)
    assert _engine_from_radius(R) != "rust_native"

    _prob, _x, _y, real_engine = _amplitude(107)
    assert real_engine != "rust_native"


def test_r_rust_accuracy_sourced_from_ssot_not_hardcoded():
    """K-472: _R_RUST_ACCURACY must be derived from the same SSOT
    constant api/routes/_engine_shared.py uses (core.poincare_disk_metric.
    MANTISSA_HORIZON_N), not a second, independently-typed literal."""
    from core.poincare_disk_metric import MANTISSA_HORIZON_N, PoincareDiskMetric
    import api.routes.math_tools as mt

    expected = PoincareDiskMetric().hyperbolic_radius(MANTISSA_HORIZON_N)
    assert mt._R_RUST_ACCURACY == expected
