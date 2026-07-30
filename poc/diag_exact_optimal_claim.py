# -*- coding: utf-8 -*-
"""Diagnostic: is_optimal claim vs better solution found by another solver.

Reproduces the comprehensive_solver_benchmark MaxCut n=50 case where
ExactNPHardSolver reported is_optimal=True with E=-255 while
CompleteNPHardSolver found E=-265 on the IDENTICAL Q.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from experiments.alo_calibration.comprehensive_solver_benchmark import (
    generate_maxcut_qubo,
)
from core.exact_solver import ExactNPHardSolver
from core.np_hard_complete import CompleteNPHardSolver
from core.qubo_ops import compute_energy

n = 50
Q = generate_maxcut_qubo(n)

exact = ExactNPHardSolver().solve_exact(Q, n, max_time_ms=5000)
e_exact = compute_energy(Q, list(exact.solution), n)
print(f"Exact:    E={exact.energy}  recomputed={e_exact}  "
      f"is_optimal={exact.is_optimal}  lower_bound={exact.lower_bound}  "
      f"gap={exact.gap}")

complete = CompleteNPHardSolver().solve_qubo(Q, n)
e_complete = compute_energy(Q, list(complete.solution), n)
print(f"Complete: E={complete.energy}  recomputed={e_complete}")

if exact.is_optimal and e_complete < e_exact - 1e-6:
    print("CONTRADICTION: is_optimal=True but a strictly better solution exists!")
else:
    print("No contradiction on this run.")
