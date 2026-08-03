# -*- coding: utf-8 -*-
"""Dissertation audit Phase 5: fresh benchmarks.

Claims under test (Appendix D instances, deterministic seed=42):
  Z: QAP N=20 (build_random_qap) solved "in < 5 seconds"
  Z: Max Clique N=100, G(100, 0.5) solved "in < 10 seconds", omega(G) ~ 13 expected
Hardware note: actual machine is 12 cores / 2.1 GHz / 16 GB (text claims 2-core 2.4GHz 4GB).
"""
import sys
import time

sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")

from core.qap_solver import build_random_qap, solve_qap, compute_qap_cost
from core.max_clique_solver import build_random_graph, solve_max_clique, is_valid_clique, build_adjacency

print("=== QAP N=20, seed=42 (claim: < 5 s) ===")
inst = build_random_qap(n=20, seed=42)
t0 = time.perf_counter()
res = solve_qap(inst.flow, inst.distance, max_passes=50)
dt = time.perf_counter() - t0
perm = res.assignment
cost = compute_qap_cost(perm, inst.flow, inst.distance)
feasible = sorted(perm) == list(range(20))
print(f"time = {dt:.3f} s | cost = {cost:.1f} | feasible permutation = {feasible} (res.is_feasible={res.is_feasible})")
print(f"certificate: convergence_guaranteed = {res.convergence_guaranteed}, "
      f"passes = {res.passes_used}, amplitude = {res.amplitude:.6f}, difficulty = {res.difficulty}")

print()
print("=== Max Clique N=100, G(100,0.5), seed=42 (claim: < 10 s) ===")
g = build_random_graph(n=100, p=0.5, seed=42)
t0 = time.perf_counter()
cres = solve_max_clique(g.n, g.edges, max_passes=50)
dt = time.perf_counter() - t0
adj = build_adjacency(g.n, g.edges)
valid = is_valid_clique(cres.clique, adj)
print(f"time = {dt:.3f} s | clique size = {len(cres.clique)} | valid clique = {valid} (cres.is_valid_clique={cres.is_valid_clique})")
print(f"certificate: convergence_guaranteed = {cres.convergence_guaranteed}, "
      f"passes = {cres.passes_used}, difficulty = {cres.difficulty}, improvement_over_greedy = {cres.improvement_over_greedy}")
print("reference: E[omega(G(100,0.5))] ~ 13 (exact MC is NP-hard); dissertation says finds >= 5")
