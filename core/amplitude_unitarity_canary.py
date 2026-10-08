# -*- coding: utf-8 -*-
"""
Amplitude Unitarity Canary — inline silent-corruption detector for the
pharma prefilter hot loop (K-465, 08.10.2026, audit/findings/K.md).

Methodology ported (not code) from D:\\CORE's Compute Integrity Canary
(CIC, github.com/Gnomir/Compute-Integrity-Canary, audited read-only
08.10.2026 at the partner's request): an algebraic identity that any
healthy IEEE-754 substrate reproduces exactly is a free SDC (silent
data corruption) oracle — no reference hardware, no calibration,
checked DURING real production work instead of only at CI/deploy time
on a handful of fixed test values.

A.B.S.O.L.U.T.E. already trusts this exact invariant for its own
amplitude engine: x**2 + y**2 == 1.0 for _amplitude()'s (x, y) pair —
tests/test_engine_integration_stress.py has an inline "Unitarity
check" assertion, and core/math_invariant_sentinel.py's I1 probe
checks the same identity. Both run on a handful of FIXED test values
(theta=0.12345 etc.), on-demand, on whichever machine happens to
execute pytest or hit a diagnostic endpoint — never on the actual
worker node mid-way through an actual customer's real screening job.
_amplitude() is designed to NEVER raise (cascade fallback,
core/CORE_FREEZE_CERTIFICATE.md's "always returns a valid-looking
float" contract) — so a cosmic-ray bit-flip or aging-silicon FPU
defect on THAT worker, mid-job, would silently mis-score real
compounds (a true hit dropped below threshold, or a non-binder
promoted) with zero exception and zero log line, forever.

This module checks the SAME x, y that _amplitude() already returns on
every real call — no new computation, no new engine invocation, no
measurable latency cost (the only wiring point that matters at scale,
core/hilbert_tree_prefilter.py::_cached_amplitude_score, is itself
lru_cache'd, so the check runs once per distinct qubits value in a
batch, not once per compound).

R1-style persistence filter (CIC §9, "transient vs persistent"): a
single deviation is logged as transient — a lone legitimate floating-
point rounding surprise should never page anyone. _PERSISTENCE_
THRESHOLD consecutive violations is the actual signal worth escalating.
"""
from __future__ import annotations

import logging
import threading
from typing import Dict, List

logger = logging.getLogger(__name__)

# Same bound as core/math_invariant_sentinel.py's I1_UNITARITY probe —
# one invariant, one tolerance, not two independently-chosen numbers.
UNITARITY_TOLERANCE = 1e-9

# CIC's R1 ladder: 3 consecutive mismatches = persistent, not transient.
_PERSISTENCE_THRESHOLD = 3

_lock = threading.Lock()
_consecutive_violations = 0
_total_checks = 0
_total_violations = 0
_persistent_events: List[Dict] = []


def check_unitarity(x: float, y: float, qubits: int, engine: str) -> bool:
    """Zero-cost canary: x**2 + y**2 should equal 1.0 exactly (the same
    trigonometric identity the project already trusts) for any real
    _amplitude() result. Returns True if this call was clean.

    Never raises — detection must never itself become a new failure
    mode in the hot loop, matching _amplitude()'s own never-crash
    contract. A single violation is logged as a warning (transient);
    _PERSISTENCE_THRESHOLD consecutive violations escalates to a
    logged critical event and is recorded for diagnostics.
    """
    global _consecutive_violations, _total_checks, _total_violations

    deviation = abs(x * x + y * y - 1.0)
    clean = deviation <= UNITARITY_TOLERANCE

    with _lock:
        _total_checks += 1
        if clean:
            _consecutive_violations = 0
            return True

        _total_violations += 1
        _consecutive_violations += 1
        event = {
            "qubits": qubits,
            "engine": engine,
            "x": x,
            "y": y,
            "deviation": deviation,
            "consecutive": _consecutive_violations,
        }
        if _consecutive_violations >= _PERSISTENCE_THRESHOLD:
            logger.critical(
                "Amplitude unitarity canary: PERSISTENT deviation "
                "(%d consecutive) qubits=%d engine=%s deviation=%.3e — "
                "possible silent numerical/hardware corruption",
                _consecutive_violations, qubits, engine, deviation,
            )
            _persistent_events.append(event)
        else:
            logger.warning(
                "Amplitude unitarity canary: transient deviation "
                "qubits=%d engine=%s deviation=%.3e",
                qubits, engine, deviation,
            )
        return False


def canary_status() -> Dict:
    """Snapshot for diagnostics/health endpoints (e.g.
    api/routes/pharma.py::_pharma_math_certification)."""
    with _lock:
        return {
            "total_checks": _total_checks,
            "total_violations": _total_violations,
            "consecutive_violations": _consecutive_violations,
            "persistent_events": list(_persistent_events),
        }


def _reset_for_tests() -> None:
    """Test-only: clear module-level counters between test cases.
    Never called from production code."""
    global _consecutive_violations, _total_checks, _total_violations, _persistent_events
    with _lock:
        _consecutive_violations = 0
        _total_checks = 0
        _total_violations = 0
        _persistent_events = []
