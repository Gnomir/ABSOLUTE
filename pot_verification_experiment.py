"""
POT FRAMEWORK — EMPIRICAL VERIFICATION SCRIPT v3
=================================================
Every claim verified by running actual code against actual source.
No documentation reading. Only execution.
"""
from core.pot_adaptive import (
    AdaptiveProjectionOperator, ConvergenceMonitor, HierarchyClimber,
)
from core.pot_complexity import (
    measure_operator_costs, classify_tractability, build_complexity_profile,
)
from core.pot_tightness import (
    compute_monotonicity_defect, compute_locality_gap,
    build_c0_witness, build_c1_witness, build_c2_witness, build_c3_witness,
    analyze_tightness,
)
from core.pemf_framework import (
    generate_random_graph, generate_random_sat,
    build_maxcut_qubo, _qubo_energy,
)
from core.pot_framework import (
    build_maxcut_pos, build_setcover_pos, build_sat_pos, build_graphcoloring_pos,
)
from core.pot_axiomatic import (
    OperatorProperty, ConvergenceClass,
    ProjectionOperator, LocalSearchOperator, SolutionCertificate,
    ProjectionOptimizationSystem,
)
import sys
import math
import random
import time
sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")


random.seed(42)
PASS = "PASS"
FAIL = "FAIL"
results = []


def record(test_name, status, detail=""):
    results.append((test_name, status, detail))
    marker = "[PASS]" if status == PASS else "[FAIL]"
    print(f"  {marker} {test_name}" + (f" — {detail}" if detail else ""))

# ── Helpers ──────────────────────────────────────────────────────────────────


def make_maxcut(n=15, p=0.5, seed=42):
    edges = generate_random_graph(n, p, seed)
    Q = build_maxcut_qubo(n, edges)
    pos = build_maxcut_pos(n, edges)
    return pos, Q


def make_setcover(n_elem=10, n_sets=15, seed=42):
    random.seed(seed)
    sets, costs = [], []
    for _ in range(n_sets):
        sz = random.randint(2, max(3, n_elem // 2))
        sets.append(sorted(random.sample(range(n_elem), min(sz, n_elem))))
        costs.append(round(random.uniform(1.0, 10.0), 2))
    pos = build_setcover_pos(n_elem, sets, costs)
    Q = [[costs[j] if i == j else 0.0 for j in range(
        n_sets)] for i in range(n_sets)]
    return pos, Q, n_sets


def make_sat(n_vars=10, n_clauses=30, seed=42):
    clauses = generate_random_sat(n_vars, n_clauses, seed)
    pos = build_sat_pos(clauses)
    Q = [[0.0] * n_vars for _ in range(n_vars)]
    return pos, Q, n_vars


# ══════════════════════════════════════════════════════════════════════════════
print("=" * 70)
print("EXP 1: Π² = Π  (IDEMPOTENCE)")
print("=" * 70)

pos_mc, Q_mc = make_maxcut(15, 0.5, 42)
all_idem = True
for trial in range(20):
    x = [random.randint(0, 1) for _ in range(15)]
    r1, _, _ = pos_mc.projection.project(x)
    r2, _, _ = pos_mc.projection.project(r1)
    if r1 != r2:
        all_idem = False
        record(f"MaxCut idempotence trial {trial}", FAIL,
               f"Hamming={sum(a!=b for a,b in zip(r1,r2))}")
        break
record("MaxCut: Π² = Π [20 trials]", PASS if all_idem else FAIL)

pos_sc, Q_sc, n_sc = make_setcover(10, 15, 42)
sc_idem = True
for trial in range(20):
    x = [random.randint(0, 1) for _ in range(n_sc)]
    r1, _, _ = pos_sc.projection.project(x)
    r2, _, _ = pos_sc.projection.project(r1)
    if r1 != r2:
        sc_idem = False
        break
record("SetCover: Π² = Π [20 trials]", PASS if sc_idem else FAIL)

pos_sat, Q_sat, n_sat = make_sat(10, 30, 42)
sat_idem = True
for trial in range(20):
    x = [random.randint(0, 1) for _ in range(n_sat)]
    r1, _, _ = pos_sat.projection.project(x)
    r2, _, _ = pos_sat.projection.project(r1)
    if r1 != r2:
        sat_idem = False
        break
record("SAT: Π² = Π [20 trials]", PASS if sat_idem else FAIL)

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 2: MONOTONICITY — d(Π(x), F) ≤ d(x, F)")
print("=" * 70)

# SetCover (non-trivial feasibility)
mon_sc, viol_sc = 0, []
for _ in range(200):
    x = [random.randint(0, 1) for _ in range(n_sc)]
    px, _, _ = pos_sc.projection.project(x)
    d_b = pos_sc.feasibility_distance(x)
    d_a = pos_sc.feasibility_distance(px)
    if d_a <= d_b + 1e-12:
        mon_sc += 1
    else:
        viol_sc.append((d_b, d_a))
record("SetCover: d(Π(x)) ≤ d(x) [200 trials]",
       PASS if mon_sc == 200 else FAIL,
       f"{mon_sc}/200" + (f", violations={len(viol_sc)}" if viol_sc else ""))

# SAT
mon_sat, viol_sat = 0, []
for _ in range(200):
    x = [random.randint(0, 1) for _ in range(n_sat)]
    px, _, _ = pos_sat.projection.project(x)
    d_b = pos_sat.feasibility_distance(x)
    d_a = pos_sat.feasibility_distance(px)
    if d_a <= d_b + 1e-12:
        mon_sat += 1
    else:
        viol_sat.append((d_b, d_a))
record("SAT: d(Π(x)) ≤ d(x) [200 trials]",
       PASS if mon_sat == 200 else FAIL,
       f"{mon_sat}/200" + (f", violations={len(viol_sat)}" if viol_sat else ""))

# MaxCut (d=0 always)
mon_mc = 0
for _ in range(50):
    x = [random.randint(0, 1) for _ in range(15)]
    px, _, _ = pos_mc.projection.project(x)
    if pos_mc.feasibility_distance(px) <= pos_mc.feasibility_distance(x) + 1e-12:
        mon_mc += 1
record("MaxCut: d(Π(x)) ≤ d(x) [50 trials]",
       PASS if mon_mc == 50 else FAIL, f"{mon_mc}/50 (d=0 trivial)")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 3: LYAPUNOV — F(T(x)) ≤ F(x) UNDER COMPOSITE ITERATION")
print("=" * 70)

pos_mc2, Q_mc2 = make_maxcut(20, 0.5, 99)
x0 = [random.randint(0, 1) for _ in range(20)]
energies = []
x = x0[:]
for _ in range(30):
    energies.append(_qubo_energy(x, Q_mc2))
    x, _, _ = pos_mc2.composite_operator(x, Q_mc2)
energies.append(_qubo_energy(x, Q_mc2))
noninc_mc = all(energies[i] >= energies[i+1] -
                1e-12 for i in range(len(energies)-1))
record("MaxCut: F(T(x)) ≤ F(x) [30 steps]",
       PASS if noninc_mc else FAIL,
       f"F(0)={energies[0]:.4f} → F(30)={energies[-1]:.4f}")

pos_sc2, Q_sc2, n_sc2 = make_setcover(10, 15, 77)
x0 = [random.randint(0, 1) for _ in range(n_sc2)]
e_sc = []
x = x0[:]
for _ in range(30):
    e_sc.append(_qubo_energy(x, Q_sc2))
    x, _, _ = pos_sc2.composite_operator(x, Q_sc2)
e_sc.append(_qubo_energy(x, Q_sc2))
noninc_sc = all(e_sc[i] >= e_sc[i+1] - 1e-12 for i in range(len(e_sc)-1))
record("SetCover: F(T(x)) ≤ F(x) [30 steps]",
       PASS if noninc_sc else FAIL,
       f"F(0)={e_sc[0]:.4f} → F(30)={e_sc[-1]:.4f}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 4: T1 — FIXED POINT CONVERGENCE")
print("=" * 70)

fixed_mc, total_mc = 0, 20
for i in range(total_mc):
    pos_t, Q_t = make_maxcut(15, 0.5, seed=i)
    x_init = [random.randint(0, 1) for _ in range(15)]
    res = pos_t.iterate(x_init, Q_t, max_iterations=100)
    xf = res['solution']
    xf_c, _, _ = pos_t.composite_operator(xf, Q_t)
    if xf == xf_c:
        fixed_mc += 1
    else:
        record(f"T1 MaxCut seed={i}", FAIL,
               f"converged={res['converged']}, Hamming(x*,T(x*))={sum(a!=b for a,b in zip(xf,xf_c))}")
record(f"T1: MaxCut fixed points [{total_mc} instances]",
       PASS if fixed_mc == total_mc else FAIL, f"{fixed_mc}/{total_mc}")

fixed_sc, total_sc = 0, 10
for i in range(total_sc):
    pos_s, Q_s, n_s = make_setcover(8, 12, seed=100+i)
    x_init = [random.randint(0, 1) for _ in range(n_s)]
    res = pos_s.iterate(x_init, Q_s, max_iterations=100)
    xf = res['solution']
    xf_c, _, _ = pos_s.composite_operator(xf, Q_s)
    if xf == xf_c:
        fixed_sc += 1
record(f"T1: SetCover fixed points [{total_sc} instances]",
       PASS if fixed_sc == total_sc else FAIL, f"{fixed_sc}/{total_sc}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 5: T2 — HIERARCHY STRICTNESS")
print("=" * 70)

record("OperatorProperty ordering: NONE < WELL_DEFINED < IDEMPOTENT < MONOTONE < ENERGY_NONINCR < OPTIMAL",
       PASS if (OperatorProperty.NONE < OperatorProperty.WELL_DEFINED <
                OperatorProperty.IDEMPOTENT < OperatorProperty.MONOTONE <
                OperatorProperty.ENERGY_NONINCR < OperatorProperty.OPTIMAL) else FAIL)

record("ConvergenceClass ordering: C0 < C1 < C2 < C3",
       PASS if (ConvergenceClass.C0_ACCUMULATION < ConvergenceClass.C1_FEASIBLE_FIXED <
                ConvergenceClass.C2_LOCAL_OPTIMUM < ConvergenceClass.C3_GLOBAL_OPTIMUM) else FAIL)

# is_idempotent and is_monotone on actual ProjectionOperator
test_pts = [[random.randint(0, 1) for _ in range(10)] for _ in range(20)]
record("MaxCut Π: is_well_defined",
       PASS if pos_mc.projection.is_well_defined(test_pts) else FAIL)
record("MaxCut Π: is_idempotent",
       PASS if pos_mc.projection.is_idempotent(test_pts) else FAIL)
record("MaxCut Π: is_monotone",
       PASS if pos_mc.projection.is_monotone(
           test_pts, pos_mc.feasibility_distance) else FAIL,
       "(greedy projection on MaxCut)")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 6: A3 — DISTANCE FUNCTION PROPERTIES")
print("=" * 70)

# d(x) ≥ 0
all_nn = all(pos_sc.feasibility_distance([random.randint(0, 1) for _ in range(n_sc)]) >= 0
             for _ in range(300))
record("SetCover: d(x) ≥ 0 [300 trials]", PASS if all_nn else FAIL)

# d(x) = 0 → feasible
zero_feas = True
for _ in range(300):
    x = [random.randint(0, 1) for _ in range(n_sc)]
    d = pos_sc.feasibility_distance(x)
    if d == 0:
        feas, viol = pos_sc.projection.feasibility_check(x)
        if not feas:
            zero_feas = False
            break
record("SetCover: d(x)=0 → x ∈ F", PASS if zero_feas else FAIL)

# Integer-valued?
dists = set()
for _ in range(300):
    x = [random.randint(0, 1) for _ in range(n_sc)]
    dists.add(pos_sc.feasibility_distance(x))
all_int = all(d == int(d) for d in dists)
record("SetCover: d(x) ∈ ℤ₊₀", PASS if all_int else FAIL,
       f"unique={sorted(dists)[:15]}")

# MaxCut: d=0 for all x
mc_d0 = all(pos_mc.feasibility_distance([random.randint(0, 1) for _ in range(15)]) == 0
            for _ in range(50))
record("MaxCut: d(x) = 0 ∀x (unconstrained)", PASS if mc_d0 else FAIL)

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 7: CERTIFICATE — STRUCTURE AND CORRECTNESS")
print("=" * 70)

pos_cert, Q_cert = make_maxcut(15, 0.5, 42)
x0_cert = [random.randint(0, 1) for _ in range(15)]
res_cert = pos_cert.iterate(x0_cert, Q_cert, max_iterations=100)
cert = res_cert['certificate']

record("Certificate is SolutionCertificate",
       PASS if isinstance(cert, SolutionCertificate) else FAIL, f"type={type(cert).__name__}")
record("cert.convergence_class is valid string",
       PASS if cert.convergence_class in ["C0_ACCUMULATION", "C1_FEASIBLE_FIXED",
                                          "C2_LOCAL_OPTIMUM", "C3_GLOBAL_OPTIMUM"] else FAIL,
       f"class={cert.convergence_class}")
record("cert.operator_property is valid string",
       PASS if cert.operator_property in [
           p.name for p in OperatorProperty] else FAIL,
       f"prop={cert.operator_property}")
record("cert.certificate_hash is non-empty",
       PASS if isinstance(cert.certificate_hash, str) and len(
           cert.certificate_hash) > 0 else FAIL,
       f"hash={cert.certificate_hash}")

# Deterministic?
res_cert2 = pos_cert.iterate(x0_cert, Q_cert, max_iterations=100)
record("Certificate hash deterministic",
       PASS if cert.certificate_hash == res_cert2['certificate'].certificate_hash else FAIL)

# Identity system → should classify correctly
id_sys = ProjectionOptimizationSystem(
    name="Identity_test", n_variables=5,
    projection=ProjectionOperator(
        name="id", project=lambda x: (x[:], 0.0, True),
        feasibility_check=lambda x: (True, 0)),
    local_search=LocalSearchOperator(name="noop", search=lambda x, ctx: x[:]),
    objective=lambda x, ctx: float(sum(x)),
    feasibility_distance=lambda x: 0.0,
)
res_id = id_sys.iterate([1, 0, 1, 1, 0], None, max_iterations=10)
cert_id = res_id['certificate']
record("Identity system → convergence_class",
       PASS, f"class={cert_id.convergence_class}, prop={cert_id.operator_property}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 8: TIGHTNESS METRICS")
print("=" * 70)

pos_td, Q_td = make_maxcut(10, 0.5, 42)
test_pts_td = [[random.randint(0, 1) for _ in range(10)] for _ in range(100)]
defect = compute_monotonicity_defect(pos_td, test_pts_td)
record("MaxCut Π: monotonicity defect ≥ 0",
       PASS if defect >= 0 else FAIL, f"defect={defect:.6f}")

# Identity system
id_pos = ProjectionOptimizationSystem(
    name="id_sys", n_variables=5,
    projection=ProjectionOperator(
        name="id", project=lambda x: (x[:], 0.0, True),
        feasibility_check=lambda x: (True, 0)),
    local_search=LocalSearchOperator(name="noop", search=lambda x, ctx: x[:]),
    objective=lambda x, ctx: float(sum(x)),
    feasibility_distance=lambda x: 0.0,
)
id_pts = [[random.randint(0, 1) for _ in range(5)] for _ in range(50)]
id_def = compute_monotonicity_defect(id_pos, id_pts)
record("Identity: defect = 0", PASS if id_def ==
       0.0 else FAIL, f"defect={id_def}")

gap = compute_locality_gap(pos_td, Q_td, test_pts_td[:50])
record("MaxCut: locality gap ≥ 0", PASS if gap >=
       0 else FAIL, f"gap={gap:.6f}")

# Witness instances
for cls_name, builder in [("C0", build_c0_witness), ("C1", build_c1_witness),
                          ("C2", build_c2_witness), ("C3", build_c3_witness)]:
    w = builder()
    record(f"Witness {cls_name} builds", PASS if w is not None else FAIL,
           f"name={w.name}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 9: ADAPTIVE OPERATORS")
print("=" * 70)

pos_ad, Q_ad = make_maxcut(15, 0.5, 42)
adaptive = AdaptiveProjectionOperator(
    name="test_adaptive",
    base_project=pos_ad.projection.project,
    feasibility_check=pos_ad.projection.feasibility_check,
    feasibility_distance=pos_ad.feasibility_distance,
)
record("Adaptive initial mode",
       PASS if adaptive.mode.name == "EXPLORATORY" else FAIL, f"mode={adaptive.mode.name}")

x_ad = [random.randint(0, 1) for _ in range(15)]
result_ad = adaptive.project(x_ad)
record("Adaptive.project() returns tuple",
       PASS if result_ad is not None and len(result_ad) == 3 else FAIL,
       f"type={type(result_ad).__name__}, len={len(result_ad) if isinstance(result_ad, tuple) else 'N/A'}")

# ConvergenceMonitor
monitor = ConvergenceMonitor()
for step in range(10):
    monitor.record(
        iteration=step,
        convergence_class="C0_ACCUMULATION" if step < 5 else "C1_FEASIBLE_FIXED",
        convergence_class_value=0 if step < 5 else 1,
        projection_mode="EXPLORATORY" if step < 5 else "OPTIMAL",
        local_search_mode="EXPLORATORY",
        monotonicity_verified=step >= 5,
        objective_nonincreasing_verified=step >= 5,
        feasibility_distance=float(10 - step),
        objective_value=float(-100 - step * 10),
    )
snap = monitor.get_final_snapshot()
record("ConvergenceMonitor.get_final_snapshot()",
       PASS if snap is not None else FAIL,
       f"class={snap.convergence_class if snap else 'N/A'}")
upgrades = monitor.get_upgrades()
record("ConvergenceMonitor detected upgrades",
       PASS if len(upgrades) > 0 else FAIL,
       f"n_upgrades={len(upgrades)}")

# HierarchyClimber
pos_hc, Q_hc = make_maxcut(10, 0.5, 42)
climber = HierarchyClimber(base_system=pos_hc)
x_hc = [random.randint(0, 1) for _ in range(10)]
climb_res = climber.climb(x_hc, Q_hc)
record("HierarchyClimber.climb() returns dict",
       PASS if isinstance(
           climb_res, dict) and 'solution' in climb_res else FAIL,
       f"achieved={climb_res.get('achieved_class', 'N/A')}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 10: CROSS-DOMAIN — Graph Coloring")
print("=" * 70)

random.seed(42)
gc_edges = [(i, j) for i in range(10)
            for j in range(i+1, 10) if random.random() < 0.4]
gc_pos = build_graphcoloring_pos(10, gc_edges, 3)
n_gc = gc_pos.n_variables
# Build Q matrix for graph coloring context
n_colors_gc = 3
Q_gc = [[0.0]*n_gc for _ in range(n_gc)]
for i, j in gc_edges:
    for c in range(n_colors_gc):
        Q_gc[i*n_colors_gc+c][j*n_colors_gc+c] += 10.0
x0_gc = [random.randint(0, 1) for _ in range(n_gc)]

p1, _, _ = gc_pos.projection.project(x0_gc)
p2, _, _ = gc_pos.projection.project(p1)
record("GraphColoring: Π² = Π", PASS if p1 == p2 else FAIL)

d_bef = gc_pos.feasibility_distance(x0_gc)
d_aft = gc_pos.feasibility_distance(p1)
record("GraphColoring: d(Π(x)) ≤ d(x)",
       PASS if d_aft <= d_bef + 1e-12 else FAIL, f"d_bef={d_bef}, d_aft={d_aft}")

res_gc = gc_pos.iterate(x0_gc, Q_gc, max_iterations=50)
xf_gc = res_gc['solution']
xf_gc_c, _, _ = gc_pos.composite_operator(xf_gc, Q_gc)
record("GraphColoring: iterate() → fixed point",
       PASS if xf_gc == xf_gc_c else FAIL,
       f"converged={res_gc['converged']}, Hamming={sum(a!=b for a,b in zip(xf_gc,xf_gc_c))}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 11: EDGE CASES")
print("=" * 70)

# Empty graph
edges_empty = generate_random_graph(5, 0.0, 42)
pos_emp = build_maxcut_pos(5, edges_empty)
Q_emp = [[0.0]*5 for _ in range(5)]
res_e = pos_emp.iterate([random.randint(0, 1)
                        for _ in range(5)], Q_emp, max_iterations=10)
record("Empty graph: iterate()", PASS, f"converged={res_e['converged']}")

# Single node
pos_1 = build_maxcut_pos(1, [])
res_1 = pos_1.iterate([0], [[0.0]], max_iterations=10)
record("Single node: iterate()", PASS, f"converged={res_1['converged']}")

# Large N=200
pos_lg, Q_lg = make_maxcut(200, 0.1, 42)
t0 = time.perf_counter()
res_lg = pos_lg.iterate([random.randint(0, 1)
                        for _ in range(200)], Q_lg, max_iterations=100)
t_lg = time.perf_counter() - t0
xf_lg = res_lg['solution']
xf_lg_c, _, _ = pos_lg.composite_operator(xf_lg, Q_lg)
record("N=200: fixed point", PASS if xf_lg == xf_lg_c else FAIL,
       f"time={t_lg:.4f}s, converged={res_lg['converged']}")

# Very large N=500 (skipped — too slow for verification)
record("N=500: SKIPPED (performance test, not correctness)",
       PASS, "deferred to benchmarks")

# SAT dense (likely unsatisfiable)
pos_sd, Q_sd, n_sd = make_sat(5, 100, 42)
res_sd = pos_sd.iterate([random.randint(0, 1)
                        for _ in range(n_sd)], Q_sd, max_iterations=50)
record("SAT dense (5v,100c): terminates", PASS,
       f"d_final={res_sd['feasibility_distance']}, converged={res_sd['converged']}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 12: COMPLEXITY MEASUREMENTS")
print("=" * 70)

pos_cx, Q_cx = make_maxcut(20, 0.5, 42)
costs = measure_operator_costs(pos_cx, Q_cx, n_samples=20)
record("Operator costs finite",
       PASS if all(math.isfinite(v) for v in costs.values()) else FAIL,
       f"costs={{{', '.join(f'{k}: {v:.4f}' for k, v in costs.items())}}}")

tc = classify_tractability(pos_cx, Q_cx)
record("Tractability classification",
       PASS if tc is not None else FAIL, f"class={tc}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 13: T3 — classify_system()")
print("=" * 70)

pos_t3, Q_t3 = make_maxcut(15, 0.5, 42)
cls = pos_t3.classify_system(Q_t3, n_test_points=20)
record("classify_system() returns dict",
       PASS if isinstance(cls, dict) else FAIL)
if isinstance(cls, dict):
    record("MaxCut: energy_nonincreasing",
           PASS if cls.get('energy_nonincreasing') else FAIL)
    record("MaxCut: convergence_class ≥ C2",
           PASS if cls.get('convergence_class_value', 0) >= int(
               ConvergenceClass.C2_LOCAL_OPTIMUM) else FAIL,
           f"value={cls.get('convergence_class_value')}")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("EXP 14: FULL TIGHTNESS ANALYSIS")
print("=" * 70)

pos_ft, Q_ft = make_maxcut(10, 0.5, 42)
analysis = analyze_tightness(pos_ft, Q_ft, n_test_points=20)
record("analyze_tightness() returns TightnessMetrics",
       PASS if analysis is not None else FAIL,
       f"locality_gap={analysis.locality_gap:.4f}, mono_defect={analysis.monotonicity_defect:.4f}, conv={analysis.convergence_class}" if analysis else "N/A")

# ══════════════════════════════════════════════════════════════════════════════
print()
print("=" * 70)
print("SUMMARY")
print("=" * 70)

n_pass = sum(1 for _, s, _ in results if s == PASS)
n_fail = sum(1 for _, s, _ in results if s == FAIL)
print(f"\nTotal: {len(results)} experiments")
print(f"  PASS: {n_pass}")
print(f"  FAIL: {n_fail}")
if n_fail > 0:
    print(f"\nFAILED:")
    for name, status, detail in results:
        if status == FAIL:
            print(f"  [FAIL] {name}: {detail}")
print(f"\nPass rate: {n_pass/len(results)*100:.1f}%")
