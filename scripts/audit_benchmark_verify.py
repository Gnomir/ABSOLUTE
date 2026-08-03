# -*- coding: utf-8 -*-
"""Quick benchmark verification."""
from scripts.benchmark_qaplib import (
    CHR12A_FLOW, CHR12A_DIST,
    CHR15A_FLOW, CHR15A_DIST,
    THO30_DIST, THO30_OPTIMAL,
)
from core.qap_solver import QAPSolver, QAPInstance
import sys
sys.path.insert(0, r"e:\A.B.S.O.L.U.T.E")


def make_tho30_flow():
    n = 30
    flow = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            d = abs(i - j)
            flow[i][j] = (d % 10) + (d // 10)
    return flow


# Import data from benchmark
THO30_FLOW = make_tho30_flow()

instances = [
    ("chr12a", CHR12A_FLOW, CHR12A_DIST, 9552),
    ("chr15a", CHR15A_FLOW, CHR15A_DIST, 9896),
    ("tho30",  THO30_FLOW,  THO30_DIST,  THO30_OPTIMAL),
]

print("=" * 50)
print("BENCHMARK VERIFICATION (n_restarts=10, max_passes=50, 10 runs)")
print("=" * 50)
for name, flow, dist, opt in instances:
    N = len(flow)
    costs = []
    for run in range(10):
        solver = QAPSolver(n_restarts=10, max_passes=50, seed=42 + run)
        inst = QAPInstance(flow=flow, distance=dist, n=N, name=name)
        r = solver.solve(inst)
        costs.append(r.cost)
    best = min(costs)
    gap = (best - opt) / opt * 100
    print(f"  {name:8s}: best={best:8.0f}, optimal={opt:8d}, gap={gap:+.2f}%")
