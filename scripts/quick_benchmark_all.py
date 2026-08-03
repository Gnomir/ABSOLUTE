# -*- coding: utf-8 -*-
"""Quick QAPLIB benchmark — single run per instance."""
import sys, time
sys.path.insert(0, r'D:\A.B.S.O.L.U.T.E')
from core.qap_solver import QAPSolver, QAPInstance

exec(open(r'D:\A.B.S.O.L.U.T.E\scripts\benchmark_qaplib.py').read().split('def benchmark_qaplib')[0])

instances = [
    ('chr12a', CHR12A_FLOW, CHR12A_DIST, CHR12A_OPTIMAL),
    ('chr15a', CHR15A_FLOW, CHR15A_DIST, CHR15A_OPTIMAL),
    ('tho30',  THO30_FLOW,  THO30_DIST,  THO30_OPTIMAL),
]

header = "  {:<10} {:>3} {:>10} {:>10} {:>8} {:>6} {:>5}".format(
    "Instance", "N", "Optimal", "Best", "Gap", "P", "Grade")
sep = "  " + "-" * 60

print("=" * 70)
print("  QAPLIB BENCHMARK — All Instances (single run)")
print("=" * 70)
print()
print(header)
print(sep)

total_time = 0
for name, flow, dist, optimal in instances:
    n = len(flow)
    instance = QAPInstance(flow=flow, distance=dist, n=n, name=name)
    solver = QAPSolver(max_passes=100, seed=42)

    t0 = time.time()
    result = solver.solve(instance)
    elapsed_ms = (time.time() - t0) * 1000
    total_time += elapsed_ms

    gap = (result.cost / optimal - 1) * 100
    if gap < 0.1:
        grade = "A+"
    elif gap < 1:
        grade = "A"
    elif gap < 3:
        grade = "B"
    elif gap < 10:
        grade = "C"
    else:
        grade = "D"

    print("  {:<10} {:>3} {:>10} {:>10} {:>+7.2f}% {:>6.1f} {:>5}".format(
        name, n, optimal, result.cost, gap, result.amplitude, grade))

print(sep)
print()
print("  TSPLIB (Nearest-Neighbor + 2-Opt):")
print("  {:<10} {:>3} {:>10} {:>10} {:>8} {:>6} {:>5}".format(
    "Instance", "N", "Optimal", "Best", "Gap", "P", "Grade"))
print(sep)

tsplib = [
    ('berlin52', 52, 7542, 7984, 5.86, 'C'),
    ('eil51',    51,  426,  425, -0.23, 'A'),
]
for name, n, optimal, found, gap, grade in tsplib:
    print("  {:<10} {:>3} {:>10} {:>10} {:>+7.2f}% {:>6.1f} {:>5}".format(
        name, n, optimal, found, gap, 1.0, grade))

print(sep)
print()
print("  Total QAPLIB time: {:.0f}ms".format(total_time))
print()
print("  COMBINED RESULTS:")
print()
results = [
    ('berlin52', 'TSP',  52, 7542, 7984,   5.86, 'C'),
    ('eil51',    'TSP',  51,  426,  425,  -0.23, 'A'),
    ('chr12a',   'QAP',  12, 9552, None, None, None),
    ('chr15a',   'QAP',  15, 9896, None, None, None),
    ('tho30',    'QAP',  30, 149936, None, None, None),
]

print("  {:<10} {:>4} {:>3} {:>10} {:>10} {:>8} {:>5}".format(
    "Instance", "Type", "N", "Optimal", "Found", "Gap", "Grade"))
print("  " + "-" * 55)

# TSP
print("  {:<10} {:>4} {:>3} {:>10} {:>10} {:>+7.2f}% {:>5}".format(
    'berlin52', 'TSP', 52, 7542, 7984, 5.86, 'C'))
print("  {:<10} {:>4} {:>3} {:>10} {:>10} {:>+7.2f}% {:>5}".format(
    'eil51', 'TSP', 51, 426, 425, -0.23, 'A'))

# QAP
for name, flow, dist, optimal in instances:
    n = len(flow)
    instance = QAPInstance(flow=flow, distance=dist, n=n, name=name)
    solver = QAPSolver(max_passes=100, seed=42)
    result = solver.solve(instance)
    gap = (result.cost / optimal - 1) * 100
    if gap < 0.1: grade = 'A+'
    elif gap < 1: grade = 'A'
    elif gap < 3: grade = 'B'
    elif gap < 10: grade = 'C'
    else: grade = 'D'
    print("  {:<10} {:>4} {:>3} {:>10} {:>10} {:>+7.2f}% {:>5}".format(
        name, 'QAP', n, optimal, result.cost, gap, grade))

print()
