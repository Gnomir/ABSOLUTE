# -*- coding: utf-8 -*-
"""Diagnostic: measure |reported E - x^T Q x| per solver on random QUBO."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from experiments.alo_calibration.run_all_solvers import (
    generate_random_qubo, edges_from_qubo, SOLVERS,
)
from core.qubo_ops import compute_energy

for n in (20, 50):
    Q = generate_random_qubo(n)
    edges = edges_from_qubo(Q, n)
    print(f"--- n={n} ---")
    for name, fn in SOLVERS:
        r = fn(Q, n, edges)
        e_check = compute_energy(Q, r["solution"], n)
        diff = abs(r["energy"] - e_check)
        print(f"{name:22s} reported={r['energy']:.15f} "
              f"check={e_check:.15f} diff={diff:.3e}")
