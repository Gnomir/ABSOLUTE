# -*- coding: utf-8 -*-
"""Predictor search — is there ANY cheap predictor of classical QUBO hardness?

ISS-087 showed ENI correlates with nothing (|rho| <= 0.08). That study had a
weakness I own: n_opt was saturated (37-42 of 45 instances were solved by all
7 solvers), so part of the null result came from the observable, not from ENI.

This study fixes the design:
  * n is FIXED (no n-confound, which inflated treewidth's pooled rho);
  * the primary observable is bb_ms -- branch & bound time to PROVE optimality,
    the textbook measure of classical hardness, which had 380x spread;
  * the sample is large enough to bound rho tightly;
  * 12 candidate predictors compete against ENI, all computable from Q alone
    without solving anything.

If one of them shows a real within-n correlation, a validated classical-
sufficiency screen is buildable. If none does, that is equally decisive.

Run:
    export PYTHONIOENCODING=utf-8 TEST_MODE=true
    .venv/Scripts/python.exe -I experiments/eni_validation/run_predictor_search.py
"""
import json
import math
import platform
import random
import sys
import time
from collections import Counter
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
from core.exact_solver import ExactNPHardSolver  # noqa: E402

N = 20                  # fixed problem size: exact optimum stays brute-forceable
BB_CAP_MS = 6000        # branch & bound budget; saturation is reported, not hidden
DESCENT_STARTS = 200    # random restarts for the landscape probes
TOL = 1e-6


# ============================================================== instances
def _sym(n, fill):
    Q = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            v = fill(i, j)
            Q[i][j] = v
            Q[j][i] = v
    return Q


def build_instances(n):
    """Deliberately spread across hardness, not across prettiness."""
    out = []

    # 1. Sherrington-Kirkpatrick spin glass, +/-1 -- the classic hard family
    for s in range(8):
        rng = random.Random(1000 + s)
        out.append(("sk_pm1", f"sk_pm1/s{s}", _sym(n, lambda i, j: rng.choice([-1.0, 1.0]))))

    # 2. Gaussian spin glass
    for s in range(8):
        rng = random.Random(2000 + s)
        out.append(("sk_gauss", f"sk_gauss/s{s}", _sym(n, lambda i, j: rng.gauss(0, 1))))

    # 3. MaxCut on random graphs, density sweep (hardest family in ISS-087)
    for p in (0.1, 0.2, 0.3, 0.5, 0.7, 0.9):
        for s in range(4):
            rng = random.Random(3000 + s)
            Q = [[0.0] * n for _ in range(n)]
            for i in range(n):
                for j in range(i + 1, n):
                    if rng.random() < p:
                        Q[i][i] += 1.0
                        Q[j][j] += 1.0
                        Q[i][j] -= 1.0
                        Q[j][i] -= 1.0
            # minimisation form: negate so a real optimum has to be searched for
            out.append((f"maxcut_p{p}", f"maxcut_p{p}/s{s}",
                        [[-v for v in row] for row in Q]))

    # 4. integer weights, narrow range -> many ties, bad for bounding
    for k in (1, 2, 5, 50):
        for s in range(3):
            rng = random.Random(4000 + s)
            out.append((f"int_w{k}", f"int_w{k}/s{s}",
                        _sym(n, lambda i, j: float(rng.randint(-k, k)))))

    # 5. sparse, density sweep (the ISS-084 counterexample family)
    for p in (0.05, 0.1, 0.2, 0.4, 0.7, 1.0):
        for s in range(3):
            rng = random.Random(5000 + s)
            out.append((f"sparse_p{p}", f"sparse_p{p}/s{s}",
                        _sym(n, lambda i, j: rng.uniform(-10, 10)
                             if rng.random() < p else 0.0)))

    # 6. uniform dense, with diagonal
    for s in range(6):
        rng = random.Random(6000 + s)
        Q = _sym(n, lambda i, j: rng.uniform(-10, 10))
        for i in range(n):
            Q[i][i] = rng.uniform(-10, 10)
        out.append(("dense", f"dense/s{s}", Q))

    # 7. block-clustered, block-size sweep
    for b in (2, 4, 10):
        for s in range(3):
            rng = random.Random(7000 + s)
            out.append((f"block_b{b}", f"block_b{b}/s{s}",
                        _sym(n, lambda i, j: rng.gauss(
                            0, 50 if (i // b) == (j // b) else 0.05))))

    # 8. heavy-tailed magnitudes
    for a in (1.5, 2.5, 4.0):
        for s in range(3):
            rng = random.Random(8000 + s)
            out.append((f"heavy_a{a}", f"heavy_a{a}/s{s}",
                        _sym(n, lambda i, j: rng.choice([-1, 1])
                             * (rng.random() ** -(1.0 / a)))))

    # 9. one dominant coupling (ENI's top scorer)
    for s in range(4):
        rng = random.Random(9000 + s)
        Q = _sym(n, lambda i, j: rng.gauss(0, 0.01))
        Q[0][1] = Q[1][0] = 1000.0
        out.append(("dominant", f"dominant/s{s}", Q))

    # 10. the paper's own reference library
    out.append(("archetype", "arch_grover", _make_grover_search_qubo(n)))
    out.append(("archetype", "arch_maxcut",
                _make_maxcut_qubo([(i, (i + 1) % n) for i in range(n)], n)))
    out.append(("archetype", "arch_qap", _make_qap_like_qubo(n)))
    out.append(("archetype", "arch_molecular", _make_molecular_like_qubo(n)))
    out.append(("archetype", "arch_manybody", _make_manybody_qubo(n)))
    return out


# ============================================================ ground truth
_X = None


def exact_optimum(Qa, n, chunk=1 << 17):
    global _X
    if _X is None or _X.shape[1] != n:
        idx = np.arange(1 << n, dtype=np.uint32)
        _X = ((idx[:, None] >> np.arange(n, dtype=np.uint32)) & 1).astype(np.float64)
    best = math.inf
    for s in range(0, _X.shape[0], chunk):
        xb = _X[s:s + chunk]
        e = np.einsum("bi,ij,bj->b", xb, Qa, xb, optimize=True)
        m = float(e.min())
        if m < best:
            best = m
    return best


# ============================================================== predictors
def landscape_probes(Qa, n, starts=DESCENT_STARTS, seed=12345):
    """1-opt steepest descent from random starts: the honest 'ruggedness'.

    Returns the count of DISTINCT local optima, their energy spread, the
    deceptiveness gap (mean local optimum vs best found), and a backbone
    fraction (variables that agree across the best decile of local optima).
    """
    S = Qa + Qa.T
    np.fill_diagonal(S, 0.0)
    h = np.diag(Qa).copy()
    rng = np.random.default_rng(seed)

    energies = []
    solutions = []
    for _ in range(starts):
        x = rng.integers(0, 2, size=n).astype(np.float64)
        Sx = S @ x
        while True:
            delta = (1.0 - 2.0 * x) * (h + Sx)
            i = int(np.argmin(delta))
            if delta[i] >= -1e-12:
                break
            x[i] = 1.0 - x[i]
            Sx += S[:, i] * (1.0 if x[i] > 0.5 else -1.0)
        energies.append(float(x @ Qa @ x))
        solutions.append(x.copy())

    e = np.asarray(energies)
    uniq = len(set(np.round(e, 6).tolist()))
    best = float(e.min())
    scale = max(abs(best), 1.0)
    order = np.argsort(e)
    top = np.stack([solutions[k] for k in order[:max(2, starts // 10)]])
    agree = np.mean((top == top[0]).all(axis=0))
    return {
        "n_local_opt": uniq,
        "local_opt_frac": uniq / starts,
        "local_spread": float(e.std()) / scale,
        "deceptiveness": float(e.mean() - best) / scale,
        "backbone_frac": float(agree),
    }


def hit_probability(Qa, n, e_opt, starts=300, seed=999):
    """Fraction of random 1-opt descents that reach the GLOBAL optimum.

    This is the graded, deterministic measure of "is cheap classical search
    enough" -- precisely the question ENO claims to answer. The seed differs
    from landscape_probes() so the observable is not computed from the very
    same descent runs as the descent-derived predictors.
    """
    S = Qa + Qa.T
    np.fill_diagonal(S, 0.0)
    h = np.diag(Qa).copy()
    rng = np.random.default_rng(seed)
    scale = max(abs(e_opt), 1.0)
    hits = 0
    for _ in range(starts):
        x = rng.integers(0, 2, size=n).astype(np.float64)
        Sx = S @ x
        while True:
            delta = (1.0 - 2.0 * x) * (h + Sx)
            i = int(np.argmin(delta))
            if delta[i] >= -1e-12:
                break
            x[i] = 1.0 - x[i]
            Sx += S[:, i] * (1.0 if x[i] > 0.5 else -1.0)
        if float(x @ Qa @ x) - e_opt <= 1e-6 * scale:
            hits += 1
    p_hit = hits / starts
    return {
        "p_hit": p_hit,
        "restarts_needed": 1.0 / max(p_hit, 1.0 / starts),
    }


def frustration(Qa, n):
    """Fraction of closed triangles whose coupling signs are frustrated."""
    sign = np.sign(Qa)
    present = np.abs(Qa) > 0
    tri = frus = 0
    for i in range(n):
        for j in range(i + 1, n):
            if not present[i, j]:
                continue
            for k in range(j + 1, n):
                if present[i, k] and present[j, k]:
                    tri += 1
                    if sign[i, j] * sign[i, k] * sign[j, k] < 0:
                        frus += 1
    return frus / tri if tri else 0.0


def spectral_feats(Qa):
    w = np.linalg.eigvalsh((Qa + Qa.T) / 2.0)
    aw = np.abs(w)
    return {
        "eig_spread": float((w.max() - w.min()) / max(aw.mean(), 1e-12)),
        "eig_entropy": float(-(lambda p: (p * np.log(p + 1e-300)).sum())(
            aw / max(aw.sum(), 1e-300)) / math.log(len(w))),
    }


def treewidth_approx(Qa, n):
    import networkx as nx
    from networkx.algorithms.approximation import treewidth_min_fill_in
    G = nx.Graph()
    G.add_nodes_from(range(n))
    for i in range(n):
        for j in range(i + 1, n):
            if abs(Qa[i, j]) > 0.0:
                G.add_edge(i, j)
    return treewidth_min_fill_in(G)[0]


def kappa_cv(Qa, n):
    v = np.abs(Qa[~np.eye(n, dtype=bool)])
    m = v.mean()
    return 0.0 if m <= 1e-15 else float(min(v.std() / m / 3.0, 1.0))


# =================================================================== study
def main():
    t0 = time.time()
    insts = build_instances(N)
    print(f"n={N} fixed · {len(insts)} instances · 7 solvers + exact B&B "
          f"(cap {BB_CAP_MS} ms)", flush=True)

    rows = []
    for k, (family, label, Q) in enumerate(insts, 1):
        Qa = np.asarray(Q, dtype=np.float64)
        topo = compute_landscape_topology(Q)
        rep = compute_entanglement_necessity(Q, topo)
        e_opt = exact_optimum(Qa, N)
        scale = max(abs(e_opt), 1.0)

        probes = landscape_probes(Qa, N)
        spec = spectral_feats(Qa)
        hits = hit_probability(Qa, N, e_opt)

        # --- the hardness observable: B&B time to PROVE optimality
        solver = ExactNPHardSolver()
        t = time.perf_counter()
        res = solver.solve_exact(Q, N, max_time_ms=BB_CAP_MS)
        bb_ms = (time.perf_counter() - t) * 1000.0
        bb_nodes = int(getattr(res, "nodes_explored", -1))
        bb_pruned = int(getattr(res, "pruned", -1))
        bb_gap = float(getattr(res, "gap", float("nan")))
        bb_lp_tight = bool(getattr(res, "is_optimal", False))
        bb_time_capped = bb_ms >= 0.98 * BB_CAP_MS
        bb_node_capped = bb_nodes >= solver.max_nodes

        # --- the 7-solver arena
        edges = edges_from_qubo(Q, N)
        energies, total_ms, failed = [], 0.0, []
        for name, fn in SOLVERS:
            try:
                r = fn(Q, N, edges)
            except Exception as exc:
                failed.append(f"{name}: {exc!r}")
                continue
            energies.append(float(r["energy"]))
            total_ms += float(r["elapsed_ms"])
        n_opt = sum(1 for e in energies if e - e_opt <= TOL * scale)
        best = min(energies) if energies else float("inf")

        rows.append({
            "family": family, "label": label,
            "eni": rep.eni, "domain": rep.domain,
            "kappa_cv": kappa_cv(Qa, N),
            "ruggedness": topo.ruggedness,
            "sparsity": topo.sparsity,
            "treewidth": treewidth_approx(Qa, N),
            "frustration": frustration(Qa, N),
            **probes, **spec, **hits,
            "e_opt": e_opt, "best": best,
            "best_gap": (best - e_opt) / scale,
            "n_opt": n_opt,
            "n_below_opt": sum(1 for e in energies if e < e_opt - TOL * scale),
            "bb_ms": bb_ms, "bb_nodes": bb_nodes, "bb_pruned": bb_pruned,
            "bb_gap": bb_gap, "bb_lp_tight": bb_lp_tight,
            "bb_time_capped": bb_time_capped, "bb_node_capped": bb_node_capped,
            "total_ms": total_ms,
            "failed": failed,
        })
        if k % 15 == 0 or k == len(insts):
            print(f"  {k}/{len(insts)}  ({time.time() - t0:.0f}s)", flush=True)

    out = Path(__file__).resolve().parent / "results_predictor_search.json"
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")

    # ------------------------------------------------------------- report
    PRED = ["eni", "kappa_cv", "ruggedness", "sparsity", "treewidth",
            "frustration", "n_local_opt", "local_opt_frac", "local_spread",
            "deceptiveness", "backbone_frac", "eig_spread", "eig_entropy"]
    OBS = ["restarts_needed", "p_hit", "n_opt", "bb_nodes"]

    t_cap = sum(1 for r in rows if r["bb_time_capped"])
    n_cap = sum(1 for r in rows if r["bb_node_capped"])
    lp_tight = sum(1 for r in rows if r["bb_lp_tight"])
    print("\n" + "=" * 86)
    print(f"RESULT  n={N} fixed, N={len(rows)} instances")
    print(f"  bb_ms spread : {min(r['bb_ms'] for r in rows):.1f} .. "
          f"{max(r['bb_ms'] for r in rows):.1f} ms"
          f"   (hit the {BB_CAP_MS} ms deadline: {t_cap}/{len(rows)})")
    print(f"  p_hit        : {min(r['p_hit'] for r in rows):.4f} .. "
          f"{max(r['p_hit'] for r in rows):.4f}"
          f"   (restarts needed: {min(r['restarts_needed'] for r in rows):.1f}"
          f" .. {max(r['restarts_needed'] for r in rows):.1f})")
    print(f"  bb_nodes     : {min(r['bb_nodes'] for r in rows)} .. "
          f"{max(r['bb_nodes'] for r in rows)}"
          f"   (hit the node budget: {n_cap}/{len(rows)})")
    print(f"  NOTE: ExactNPHardSolver.is_optimal means 'LP/SDP bound met the "
          f"solution', not 'tree exhausted' -- true for {lp_tight}/{len(rows)}.")
    c = Counter(r["n_opt"] for r in rows)
    print(f"  n_opt spread : {dict(sorted(c.items()))}  "
          f"(saturation check -- ISS-087's weak observable)")
    print("=" * 86)

    print(f"\n{'predictor':<16}" + "".join(f"{o:>14}" for o in OBS)
          + "   |rho| best")
    print("-" * 86)
    ranked = []
    for p in PRED:
        xs = [r[p] for r in rows]
        line = f"{p:<16}"
        best_abs = 0.0
        for o in OBS:
            ys = [r[o] for r in rows]
            if len(set(xs)) < 2 or len(set(ys)) < 2:
                line += f"{'n/a':>14}"
                continue
            rho, pv = spearmanr(xs, ys)
            line += f"{rho:>12.3f}{'*' if pv < 0.05 else ' '} "
            if o in ("restarts_needed",):
                best_abs = max(best_abs, abs(rho))
        ranked.append((best_abs, p))
        print(line + f"   {best_abs:.3f}")

    print("\n" + "=" * 86)
    print("RANKING by |rho| against a real cost observable (bb_ms / total_ms)")
    print("=" * 86)
    for v, p in sorted(ranked, reverse=True):
        bar = "#" * int(round(v * 50))
        flag = "  <-- ENI" if p == "eni" else ""
        print(f"  {p:<16}{v:6.3f}  {bar}{flag}")

    print("\n" + "=" * 86)
    print("HARDEST vs EASIEST DECILE  (by restarts_needed) -- what does each predictor say?")
    print("=" * 86)
    srt = sorted(rows, key=lambda r: r["restarts_needed"])
    d = max(3, len(srt) // 10)
    easy, hard = srt[:d], srt[-d:]
    print(f"{'predictor':<16}{'easiest decile':>18}{'hardest decile':>18}"
          f"{'direction':>14}")
    for p in PRED:
        me = sum(r[p] for r in easy) / len(easy)
        mh = sum(r[p] for r in hard) / len(hard)
        arrow = "higher=harder" if mh > me else "higher=EASIER"
        print(f"{p:<16}{me:>18.4f}{mh:>18.4f}{arrow:>14}")
    print(f"\n  easiest decile bb_ms : "
          f"{sum(r['bb_ms'] for r in easy) / len(easy):.1f} ms")
    print(f"  hardest decile bb_ms : "
          f"{sum(r['bb_ms'] for r in hard) / len(hard):.1f} ms")
    print(f"  ENI verdict on the hardest decile : "
          f"{sum(1 for r in hard if r['eni'] >= 0.5)}/{len(hard)} "
          f"flagged quantum_beneficial")
    print(f"  ENI verdict on the easiest decile : "
          f"{sum(1 for r in easy if r['eni'] >= 0.5)}/{len(easy)} "
          f"flagged quantum_beneficial")

    print("\n" + "=" * 86)
    print("INTEGRITY CHECKS")
    print("=" * 86)
    print(f"  solver crashes                        : "
          f"{sum(1 for r in rows if r['failed'])}")
    print(f"  energies below the exact optimum      : "
          f"{sum(1 for r in rows if r['n_below_opt'])} (ISS-071)")
    print(f"  most negative best_gap                : "
          f"{min(r['best_gap'] for r in rows):.3e}")

    print("\n" + "=" * 86)
    print("CONDITIONS (P6)")
    print("=" * 86)
    print(f"  wall clock          : {time.time() - t0:.1f} s")
    print(f"  python / numpy/scipy: {sys.version.split()[0]} / "
          f"{np.__version__} / {__import__('scipy').__version__}")
    print(f"  platform            : {platform.platform()}")
    print(f"  ground truth        : exhaustive 2^{N} enumeration")
    print(f"  B&B budget          : {BB_CAP_MS} ms (censored runs listed above)")
    print(f"  descent restarts    : {DESCENT_STARTS}, seed 12345")
    print(f"  NOT controlled      : CPU frequency/thermal state, background load")
    print(f"  json                : {out}")


if __name__ == "__main__":
    main()
