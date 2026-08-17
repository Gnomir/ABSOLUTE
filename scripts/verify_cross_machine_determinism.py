#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_cross_machine_determinism.py
====================================
Single-file, stdlib-only reproduction of the core Grover amplitude formula
(P = cos^2(2*epsilon*theta), the same math as core/utils/grover_math.py +
core/amplitude_engine.py) for a fixed set of qubit counts spanning all three
numerical regimes. No dependency on the rest of the repo, numpy, or Docker --
this is meant to run on a bare "borrowed laptop" with nothing installed but
Python 3.8+.

Purpose: empirically test whether the platform's core deterministic-compute
claim ("same input -> bit-identical output, independent of hardware") holds
across genuinely different machines/CPUs/OS -- not just across runs on the
same process, which core/amplitude_engine.py's own verify_determinism()
already checks but cannot answer.

Usage:
    python verify_cross_machine_determinism.py

Run this on each machine, then compare the single "RESULT HASH" line printed
at the end -- if it matches across all machines, the O(1) analytical formula
is confirmed hardware-independent for this input set. The per-qubit table
above it is there so a mismatch (if one ever occurs) can be localized to a
specific N / regime rather than just "something differs somewhere."

This intentionally reimplements the formula inline rather than importing
core/* so the script has zero external file dependencies -- keep it in sync
with core/utils/grover_math.py by hand if that file's formulas ever change.
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import sys

EXACT_THRESHOLD = 53
LOG_SCALE_THRESHOLD = 1023


def compute_grover_theta(n: int, numerator: float = 1.0):
    if n <= EXACT_THRESHOLD:
        v_s = math.ldexp(1.0, n)
        r = max(0.0, min(1.0, numerator / v_s))
        if r <= 0.0:
            return None
        return math.asin(math.sqrt(r))
    elif n <= LOG_SCALE_THRESHOLD:
        log_theta = 0.5 * math.log(max(numerator, 1e-300)) - n * 0.5 * math.log(2)
        theta = math.exp(log_theta)
        if theta <= 0.0 or not math.isfinite(theta):
            return None
        return theta
    else:
        return None  # Regime III: N > 1023 -> P = 1.0 analytically


def compute_k_raw(theta: float) -> float:
    return math.pi / (4.0 * theta) - 0.5


def compute_optimal_iterations(theta: float, cap: int = 10**9) -> int:
    if theta <= 0.0 or not math.isfinite(theta):
        return cap
    raw_k = compute_k_raw(theta)
    if not math.isfinite(raw_k) or raw_k > 1e17:
        return cap
    return int(round(raw_k))


def compute_epsilon(k: int, theta: float) -> float:
    k_raw = compute_k_raw(theta)
    eps = k - k_raw
    return max(-0.5, min(0.5, eps))


def compute_phase_deviation(epsilon: float, theta: float) -> float:
    return 2.0 * epsilon * theta


def compute_amplitude_stable(phase_dev: float) -> float:
    cos_val = math.cos(phase_dev)
    return max(0.0, min(1.0, cos_val * cos_val))


def compute_amplitude_direct(k: int, theta: float) -> float:
    return math.sin((2 * k + 1) * theta)


def amplitude(n: int) -> float:
    """Same regime dispatch as core/amplitude_engine.py::AmplitudeEngine.__init__."""
    theta = compute_grover_theta(n)
    if theta is None:
        return 1.0  # Regime III: certainty
    k = compute_optimal_iterations(theta)
    if n >= 54:
        epsilon = compute_epsilon(k, theta)
        phase = compute_phase_deviation(epsilon, theta)
        return round(compute_amplitude_stable(phase), 20)
    else:
        return round(compute_amplitude_direct(k, theta) ** 2, 20)


# Fixed test set spanning all three regimes + their exact boundaries.
#
# 2026-08-17: the first version of this list was mostly N>=54 values, which
# (for the default single-target numerator=1.0) all saturate to exactly 1.0
# -- confirmed byte-identical against the real AmplitudeEngine.run(), so not
# a bug, but a WEAK cross-platform test: Regime II/III collapse to P=1.0 by
# construction (theta underflows), so almost any implementation would agree
# there regardless of platform. The real discriminating power -- where
# math.asin/math.sqrt/math.sin/math.cos actually run on non-trivial inputs
# and could theoretically diverge between libm implementations -- is in
# Regime I (N<=53). Spread more points there; keep just enough >=54 points
# to still cover the regime boundaries themselves.
TEST_QUBITS = [
    1, 2, 3, 5, 8, 13, 15, 20, 21, 25, 30, 34, 35, 40, 45, 50, 53,  # Regime I
    54, 60, 100, 1023, 1024, 5000, 100_000, 5_000_000_000,          # Regime II/III boundaries
]


def _canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, default=str)


def compute_receipt(method: str, inputs, output, seed=None) -> dict:
    """Exact reimplementation of core/reproducibility_receipt.py::compute_receipt()
    (verified line-for-line against that module before use) -- code_version is
    hardcoded to "unknown" here since a bare laptop running just this file has
    no .git to derive it from. That's not a compromise: get_code_version() in
    the real module falls back to the exact same "unknown" string whenever
    .git is unavailable (e.g. every production Docker image, confirmed live
    via GET /pharma/admet's own reproducibility_receipt.code_version field
    during this session) -- so this matches real deployed behavior exactly,
    not a simplified stand-in for it."""
    code_version = "unknown"
    input_hash = hashlib.sha256(_canonical_json(inputs).encode("utf-8")).hexdigest()
    output_hash = hashlib.sha256(_canonical_json(output).encode("utf-8")).hexdigest()
    receipt_payload = f"{method}|{seed}|{input_hash}|{output_hash}|{code_version}"
    receipt_hash = hashlib.sha256(receipt_payload.encode("utf-8")).hexdigest()
    return {
        "method": method, "seed": seed, "code_version": code_version,
        "input_hash": input_hash, "output_hash": output_hash,
        "receipt_hash": receipt_hash,
    }


def main() -> int:
    results = {str(n): amplitude(n) for n in TEST_QUBITS}
    result_hash = hashlib.sha256(_canonical_json(results).encode("utf-8")).hexdigest()

    # Second layer: exercise the actual RECEIPT mechanism the product sells
    # (core/reproducibility_receipt.py), not just the raw amplitude formula --
    # this depends on json.dumps(sort_keys=True) + sha256 behaving identically
    # across Python installs/OSes too, which hasn't been separately checked
    # until now.
    receipt = compute_receipt(
        method="cross_machine_check",
        inputs={"qubits_tested": TEST_QUBITS},
        output=results,
    )

    print("=" * 72)
    print("A.B.S.O.L.U.T.E. cross-machine determinism check")
    print("=" * 72)
    print(f"Python:   {sys.version.split()[0]} ({sys.implementation.name})")
    print(f"Platform: {platform.platform()}")
    print(f"Machine:  {platform.machine()} / {platform.processor() or 'unknown'}")
    print("-" * 72)
    print(f"{'qubits':>12}  {'P (amplitude)':>26}")
    print("-" * 72)
    for n in TEST_QUBITS:
        print(f"{n:>12}  {results[str(n)]!r:>26}")
    print("-" * 72)
    print(f"RESULT HASH:  {result_hash}")
    print(f"RECEIPT HASH: {receipt['receipt_hash']}")
    print("=" * 72)
    print("Compare BOTH hash lines across all machines. Identical RESULT HASH")
    print("= the O(1) formula is hardware-independent (raw math). Identical")
    print("RECEIPT HASH = the actual reproducibility_receipt mechanism the")
    print("product ships (JSON canonicalization + SHA-256) is ALSO hardware-")
    print("independent, not just the underlying formula. A mismatch in either")
    print("will show exactly where via the table above.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
