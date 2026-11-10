# -*- coding: utf-8 -*-
"""ENI validation study — Krok 1.

Does the Entanglement Necessity Index predict anything observable about how
hard a QUBO instance actually is for the 7 solvers in this repository?

Ground truth: exact optimum by numpy brute force (n <= 20).
Observables per instance:
    n_opt     -- how many of the 7 solvers reach the exact optimum
    bb_ms     -- ExactNPHardSolver (branch & bound) wall time
    best_gap  -- relative gap of the best heuristic to the exact optimum
    total_ms  -- total solver time
Predictors per instance:
    eni, kappa_cv, ruggedness, spectral, sparsity, density, treewidth_approx

Reported: Spearman rho for every (predictor, observable) pair.
Conditions are printed at the end (P6).
"""
import json
import math
import platform
import random
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.entanglement_necessity_oracle import (  # noqa: E402
    compute_entanglement_necessity,
    compute_landscape_topology,
    _make_grover_search_qubo,
    _make_maxcut_qubo,
    _make_qap_like_qubo,
    _make_molecular_like_qubo,
    _make_manybody_qubo,
)
from experiments.alo_calibration.run_all_solvers import (  # noqa: E402
    SOLVERS,
    edges_from_qubo,
)

TOL = 1e-6


# ---------------------------------------------------------------- generators
def _sym(n, fill):
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            v = fill(i, j)
            Q[i][j] = v
            Q[j][i] = v
    return Q


def g_dense(n, seed):
    rng = random.Random(seed)
    Q = _sym(n, lambda i, j: rng.uniform(-10, 10))
    for i in range(n):
        Q[i][i] = rng.uniform(-10, 10)
    return Q


def g_sparse(n, seed, p):
    rng = random.Random(seed)
    return _sym(n, lambda i, j: rng.uniform(-10, 10) if rng.random() < p else 0.0)


def g_spinglass(n, seed):
    rng = random.Random(seed)
    return _sym(n, lambda i, j: rng.choice([-1.0, 1.0]))


def g_maxcut_random(n, seed, p=0.5):
    rng = random.Random(seed)
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < p:
                Q[i][j] += 2.0
                Q[j][i] += 2.0
                Q[i][i] -= 1.0
                Q[j][j] -= 1.0
    return Q


def g_maxcut_cycle(n, seed):
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        j = (i + 1) % n
        Q[i][j] += 2.0
        Q[j][i] += 2.0
        Q[i][i] -= 1.0
        Q[j][j] -= 1.0
    return Q


def g_block(n, seed, block=4):
    rng = random.Random(seed)
    return _sym(n, lambda i, j: rng.gauss(0, 50 if (i // block) == (j // block) else 0.05))


def g_heavy(n, seed, alpha=2.0):
    rng = random.Random(seed)
    return _sym(n, lambda i, j: rng.choice([-1, 1]) * (rng.random() ** -(1.0 / alpha)))


def g_dominant(n, seed):
    rng = random.Random(seed)
    Q = _sym(n, lambda i, j: rng.gauss(0, 0.01))
    Q[0][1] = Q[1][0] = 1000.0
    return Q


ARCHETYPES = {
    "arch_grover": lambda n: _make_grover_search_qubo(n),
    # same cycle adjacency the paper's reference library uses
    "arch_maxcut": lambda n: _make_maxcut_qubo(
        [(i, (i + 1) % n) for i in range(n)], n),
    "arch_qap": lambda n: _make_qap_like_qubo(n),
    "arch_molecular": lambda n: _make_molecular_like_qubo(n),
    "arch_manybody": lambda n: _make_manybody_qubo(n),
}


def build_instances(n):
    """Return [(family, label, Q), ...]."""
    out = []
    seeds = (101, 202, 303, 404)
    for s in seeds:
        out.append(("dense", f"dense/s{s}", g_dense(n, s)))
        out.append(("spinglass", f"spinglass/s{s}", g_spinglass(n, s)))
        out.append(("maxcut_rand", f"maxcut_rand/s{s}", g_maxcut_random(n, s)))
        out.append(("block", f"block/s{s}", g_block(n, s)))
        out.append(("heavy", f"heavy/s{s}", g_heavy(n, s)))
        out.append(("dominant", f"dominant/s{s}", g_dominant(n, s)))
    for p in (0.05, 0.1, 0.2, 0.4, 0.7):
        for s in (11, 22, 33):
            out.append(("sparse", f"sparse/p{p}/s{s}", g_sparse(n, s, p)))
    out.append(("maxcut_cycle", "maxcut_cycle", g_maxcut_cycle(n, 0)))
    for name, fn in ARCHETYPES.items():
        out.append(("archetype", name, fn(n)))
    return out


# ------------------------------------------------------------- ground truth
_X_CACHE = {}


def _all_states(n):
    if n not in _X_CACHE:
        idx = np.arange(1 << n, dtype=np.uint32)
        bits = ((idx[:, None] >> np.arange(n, dtype=np.uint32)) & 1).astype(np.float64)
        _X_CACHE[n] = bits
    return _X_CACHE[n]


def exact_optimum(Q, n, chunk=1 << 17):
    """min over all 2^n binary vectors of x^T Q x, by brute force."""
    Qa = np.asarray(Q, dtype=np.float64)
    X = _all_states(n)
    best = math.inf
    for start in range(0, X.shape[0], chunk):
        xb = X[start:start + chunk]
        e = np.einsum("bi,ij,bj->b", xb, Qa, xb, optimize=True)
        m = float(e.min())
        if m < best:
            best = m
    return best


# -------------------------------------------------------------- predictors
def treewidth_approx(Q, n):
    import networkx as nx
    from networkx.algorithms.approximation import treewidth_min_fill_in
    G = nx.Graph()
    G.add_nodes_from(range(n))
    for i in range(n):
        for j in range(i + 1, n):
            if abs(Q[i][j]) > 0.0:
                G.add_edge(i, j)
    tw, _ = treewidth_min_fill_in(G)
    return tw


def kappa_cv(Q, n):
    v = [abs(Q[i][j]) for i in range(n) for j in range(n) if i != j]
    m = sum(v) / len(v)
    if m <= 1e-15:
        return 0.0
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / len(v))
    return min(sd / m / 3.0, 1.0)


def density(Q, n):
    nz = sum(1 for i in range(n) for j in range(n) if i != j and abs(Q[i][j]) > 0.0)
    return nz / (n * (n - 1))


# ------------------------------------------------------------------- study
def run(n):
    rows = []
    insts = build_instances(n)
    print(f"n={n}: {len(insts)} instances, 7 solvers each", flush=True)
    for k, (family, label, Q) in enumerate(insts, 1):
        topo = compute_landscape_topology(Q)
        rep = compute_entanglement_necessity(Q, topo)
        e_opt = exact_optimum(Q, n)

        edges = edges_from_qubo(Q, n)
        results = []
        total_ms = 0.0
        bb_ms = float("nan")
        for name, fn in SOLVERS:
            try:
                r = fn(Q, n, edges)
            except Exception as exc:          # P6: a crash is a result, not a skip
                results.append((name, float("inf"), float("nan"), f"FAILED {exc!r}"))
                continue
            results.append((name, float(r["energy"]), float(r["elapsed_ms"]), ""))
            total_ms += float(r["elapsed_ms"])
            if name == "ExactNPHardSolver":
                bb_ms = float(r["elapsed_ms"])

        scale = max(abs(e_opt), 1.0)
        n_opt = sum(1 for _, e, _, _ in results if e - e_opt <= TOL * scale)
        n_below = sum(1 for _, e, _, _ in results if e < e_opt - TOL * scale)
        best = min(e for _, e, _, _ in results)
        best_gap = (best - e_opt) / scale
        failed = [nm for nm, _, _, f in results if f]

        rows.append({
            "n": n, "family": family, "label": label,
            "eni": rep.eni, "domain": rep.domain,
            "kappa_cv": kappa_cv(Q, n),
            "ruggedness": topo.ruggedness,
            "spectral": (rep.eni - 0.40 * kappa_cv(Q, n) - 0.35 * topo.ruggedness) / 0.25,
            "sparsity": topo.sparsity,
            "density": density(Q, n),
            "treewidth": treewidth_approx(Q, n),
            "e_opt": e_opt, "best": best, "best_gap": best_gap,
            "n_opt": n_opt, "n_below_opt": n_below,
            "bb_ms": bb_ms, "total_ms": total_ms,
            "failed": failed,
        })
        if k % 10 == 0 or k == len(insts):
            print(f"  {k}/{len(insts)}", flush=True)
    return rows


def corr_table(rows, predictors, observables):
    print(f"\n{'predictor':<12}", end="")
    for o in observables:
        print(f"{o:>14}", end="")
    print()
    print("-" * (12 + 14 * len(observables)))
    for p in predictors:
        print(f"{p:<12}", end="")
        xs = [r[p] for r in rows]
        for o in observables:
            ys = [r[o] for r in rows]
            if len(set(xs)) < 2 or len(set(ys)) < 2:
                print(f"{'n/a':>14}", end="")
                continue
            rho, pv = spearmanr(xs, ys)
            star = "*" if pv < 0.05 else " "
            print(f"{rho:>12.3f}{star} ", end="")
        print()


def main():
    t_start = time.time()
    all_rows = []
    for n in (12, 16, 20):
        all_rows += run(n)

    out = (Path(sys.argv[1]) if len(sys.argv) > 1
           else Path(__file__).resolve().parent / "results_latest.json")
    out.write_text(json.dumps(all_rows, indent=1), encoding="utf-8")

    PRED = ["eni", "kappa_cv", "ruggedness", "spectral", "sparsity", "density", "treewidth"]
    OBS = ["n_opt", "bb_ms", "best_gap", "total_ms"]

    print("\n" + "=" * 78)
    print("SPEARMAN rho  (* = p < 0.05)   n_opt: HIGH = easy;  bb_ms/best_gap: HIGH = hard")
    print("=" * 78)
    print(f"\nALL instances (N={len(all_rows)})")
    corr_table(all_rows, PRED, OBS)
    for n in (12, 16, 20):
        sub = [r for r in all_rows if r["n"] == n]
        print(f"\nn={n} only (N={len(sub)})")
        corr_table(sub, PRED, OBS)

    print("\n" + "=" * 78)
    print("HARDNESS SPREAD — is there anything to predict at all?")
    print("=" * 78)
    for n in (12, 16, 20):
        sub = [r for r in all_rows if r["n"] == n]
        from collections import Counter
        c = Counter(r["n_opt"] for r in sub)
        print(f"n={n}: n_opt distribution {dict(sorted(c.items()))}  "
              f"(7 = all solvers optimal)")
        hard = [r for r in sub if r["n_opt"] < 7]
        print(f"      instances where some solver missed: {len(hard)}/{len(sub)}")
        for r in sorted(hard, key=lambda r: r["n_opt"])[:6]:
            print(f"        {r['label']:<22} n_opt={r['n_opt']}  eni={r['eni']:.3f} "
                  f"({r['domain']})  gap={r['best_gap']:.2e}")

    print("\n" + "=" * 78)
    print("ENI BY FAMILY vs OBSERVED DIFFICULTY")
    print("=" * 78)
    fams = sorted({r["family"] for r in all_rows})
    print(f"{'family':<14}{'mean eni':>10}{'mean n_opt':>12}{'mean bb_ms':>12}"
          f"{'mean gap':>12}{'crossed 0.5':>13}")
    for f in fams:
        sub = [r for r in all_rows if r["family"] == f]
        me = sum(r["eni"] for r in sub) / len(sub)
        mo = sum(r["n_opt"] for r in sub) / len(sub)
        mb = sum(r["bb_ms"] for r in sub) / len(sub)
        mg = sum(r["best_gap"] for r in sub) / len(sub)
        cr = sum(1 for r in sub if r["eni"] >= 0.5)
        print(f"{f:<14}{me:>10.3f}{mo:>12.2f}{mb:>12.1f}{mg:>12.2e}{cr:>9}/{len(sub)}")

    anyfail = [(r["label"], r["failed"]) for r in all_rows if r["failed"]]
    below = [(r["label"], r["n_below_opt"]) for r in all_rows if r["n_below_opt"]]
    print(f"\nsolver crashes: {len(anyfail)}", anyfail[:5])
    print(f"energies reported BELOW the exact optimum (ISS-071 regression check): "
          f"{len(below)}", below[:5])

    print("\n" + "=" * 78)
    print("CONDITIONS (P6)")
    print("=" * 78)
    print(f"  wall clock total       : {time.time() - t_start:.1f} s")
    print(f"  python                 : {sys.version.split()[0]}")
    print(f"  platform               : {platform.platform()}")
    print(f"  numpy / scipy          : {np.__version__} / "
          f"{__import__('scipy').__version__}")
    print(f"  ground truth           : exhaustive 2^n enumeration (numpy einsum)")
    print(f"  solver tolerance        : {TOL} relative to max(|E_opt|, 1)")
    print(f"  solver configs          : as in experiments/alo_calibration/"
          f"run_all_solvers.py (fixed seeds)")
    print(f"  NOT controlled          : CPU frequency/thermal state, background load")
    print(f"  json                   : {out}")


if __name__ == "__main__":
    main()
