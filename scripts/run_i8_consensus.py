# -*- coding: utf-8 -*-
"""I8 Cross-Engine Consensus — Full verification against paper spec."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # repo root: run as file or -m
from core.cross_engine_consensus import probe_cross_engine_consensus, DEFAULT_TEST_POINTS
import sys
sys.path.insert(0, ".")


r = probe_cross_engine_consensus()
print(f"I8 passed={r.passed}, max_div={r.max_divergence:.2e}")
print(f"Fingerprint: {r.fingerprint}")
print(f"Engines: {r.engines_available}")
print()

for rp in r.results:
    engines_str = ", ".join(
        f"{e.engine_name}={e.probability:.16f}" for e in rp.engines if e.available
    )
    status = "PASS" if rp.consensus_passed else "FAIL"
    print(
        f"  N={rp.n_qubits:>6} [{status}] div={rp.max_divergence:.2e} | {engines_str}")

print(f"\nTotal: {r.n_tested} points, elapsed={r.elapsed_us:.1f}us")
