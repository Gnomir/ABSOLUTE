"""
Audit Phase 5 bench #2 (2026-07-26) — decompose the B1 discrepancy.

Factors under test (POC audit artifact, Iron Rule 5):
  1. qubits regime: N=50 (exact trig) vs N=106 (rust max exact) vs N=1000
  2. batch size: 10_000 (L2 cache) vs 1_000_000 (RAM-bound)
  3. method: run_batch vs run_batch_inplace
Also prints first p-values to check whether N=1000 output is a constant fill.
"""
import time

import numpy as np

from omega_core_native import OmegaNativeEngine


def peak_ops(fn, batch, repeats):
    best = float("inf")
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        dt = time.perf_counter() - t0
        best = min(best, dt)
    return batch / best


def main() -> int:
    rng = np.random.default_rng(42)
    for qubits in (50, 106, 1000):
        eng = OmegaNativeEngine(qubits)
        for batch, reps in ((10_000, 200), (1_000_000, 10)):
            targets = (rng.random(batch) * 1000).astype(np.float64)
            out_p = np.zeros(batch, dtype=np.float64)
            out_x = np.zeros(batch, dtype=np.float64)
            out_y = np.zeros(batch, dtype=np.float64)
            # warmup
            for _ in range(3):
                eng.run_batch(targets)
                eng.run_batch_inplace(targets, out_p, out_x, out_y)
            rb = peak_ops(lambda: eng.run_batch(targets), batch, reps)
            ri = peak_ops(
                lambda: eng.run_batch_inplace(targets, out_p, out_x, out_y),
                batch, reps,
            )
            p, _, _ = eng.run_batch(targets[:5])
            p_arr = np.asarray(p)
            uniq = np.unique(np.asarray(eng.run_batch(targets)[0])).size
            print(
                f"N={qubits:5d} batch={batch:9,d}  "
                f"run_batch peak {rb/1e6:10.1f}M ops/s  "
                f"inplace peak {ri/1e6:10.1f}M ops/s  "
                f"p[:3]={np.round(p_arr[:3], 6)} uniq_p={uniq}"
            )
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main() or 0)
