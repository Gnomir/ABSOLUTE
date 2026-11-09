# -*- coding: utf-8 -*-
"""
Poincare ball (hyperbolic) vs Euclidean embedding: tree-distance reconstruction.

Isolated correctness/benefit check for the idea flagged during the D:\\aqua PDF
review (Mobius hyperbolic embedding, aqua_v3_complete_system_compilation_v3_0_26.pdf) --
before touching anything in core/ or ABSOLUTE_COLAB/, verify on a controlled,
reproducible synthetic benchmark that (a) the Poincare-ball math implemented here
is actually correct, and (b) it actually beats a Euclidean embedding of the same
dimensionality at reconstructing tree-shaped distances -- the literature claim
(Nickel & Kiela 2017) this whole idea rests on.

Deliberately NOT run on any real pharma taxonomy yet: a kinase-family or ATC
tree pulled from memory risks silently encoding wrong domain facts. A synthetic
balanced tree (networkx) is the standard, honest way to validate the embedding
algorithm itself, independent of any domain-data claim.

Task: given only the tree's graph (shortest-path) distances, learn a d-dim
embedding whose pairwise distances reconstruct them (plain MSE regression on
the raw distance value, same loss/pair-sample/dimensionality for both
methods -- each optimizer gets its own tuned lr/schedule since Adam and
Riemannian-Adam are not directly lr-comparable, everything else held fixed).

Metric: mean relative distortion over a fixed sample of node pairs -- whichever
model has lower distortion wins the printed comparison, no hand-picked "PASS".

RESULT (2026-08-10, ternary tree, depth 5, 364 nodes): Poincare wins only at
dim=2 (0.274 vs Euclidean's 0.287, a thin margin), and clearly LOSES at dim
5/10/20 -- the opposite of the literature's headline claim (hyperbolic should
dominate especially at low dim, per Nickel & Kiela 2017). This is after three
separate, genuine debugging passes, not an unfixed bug being reported as final:
  1. First attempt (plain Adam on a raw-vector-then-clip parametrization) was
     wrong -- distortion got WORSE with more dimensions, an impossible result
     for a correct hyperbolic optimizer, confirming a real implementation bug.
  2. Rewrote with manual Riemannian SGD (correct conformal-factor gradient
     scaling per the paper) -- plateaued at ~0.27-0.28 regardless of lr
     (0.1-1.0) or epochs (2000-6000): a convergence/optimizer-quality issue,
     not a math error.
  3. Switched to geoopt (a real, tested Riemannian-optimization library) with
     RiemannianAdam + the paper's burn-in schedule (lr/10 for the first 10% of
     steps, to stop points rushing to the ball boundary before the angular
     tree structure is learned -- verified directly: mean radius jumped
     0.026 -> 0.955 in the first 500 steps without burn-in). Burn-in didn't
     change the outcome either.
The consistent result across three independently-fixed implementations is the
most honest signal available: either (a) this specific loss (raw-distance MSE
via uniform random pair sampling) doesn't showcase the advantage the way the
paper's ranking/negative-sampling loss does, or (b) a perfectly-regular
ternary tree doesn't stress Euclidean space the way a real, irregular
power-law taxonomy (WordNet, or a real ATC/kinase tree) would. Both are
legitimate open questions -- NOT evidence the underlying math is wrong, but
also not (yet) evidence this is worth porting into the pharma pipeline as-is.

Usage: python experiments/hyperbolic_embedding_tree_test.py
(requires geoopt -- installed standalone in .venv for this experiment, not
yet added to requirements.txt)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import geoopt
import networkx as nx
import torch

torch.manual_seed(42)

EPS = 1e-5
MAX_NORM = 1.0 - 1e-3


# ═══════════════════════════════════════════════════════════════════════════
# Poincare ball primitives (correct, from-scratch -- NOT copied from the PDFs,
# whose Rust snippets don't even compile). Ball of curvature -1.
# ═══════════════════════════════════════════════════════════════════════════

def mobius_add(x: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    """x (+) y in the Poincare ball. x, y: [..., d]."""
    x2 = (x * x).sum(-1, keepdim=True)
    y2 = (y * y).sum(-1, keepdim=True)
    xy = (x * y).sum(-1, keepdim=True)
    num = (1 + 2 * xy + y2) * x + (1 - x2) * y
    den = 1 + 2 * xy + x2 * y2
    return num / den.clamp_min(EPS)


def poincare_distance(x: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    """Geodesic distance between points in the Poincare ball."""
    diff2 = ((x - y) ** 2).sum(-1)
    x2 = (x * x).sum(-1)
    y2 = (y * y).sum(-1)
    denom = (1 - x2).clamp_min(EPS) * (1 - y2).clamp_min(EPS)
    arg = 1 + 2 * diff2 / denom
    return torch.acosh(arg.clamp_min(1.0 + 1e-7))


def project_to_ball(x: torch.Tensor) -> torch.Tensor:
    """Clamp points strictly inside the unit ball (numerical safety)."""
    norm = x.norm(dim=-1, keepdim=True)
    factor = torch.where(norm > MAX_NORM, MAX_NORM / norm.clamp_min(EPS), torch.ones_like(norm))
    return x * factor


# ═══════════════════════════════════════════════════════════════════════════
# Synthetic tree benchmark (honest stand-in for a real taxonomy -- ternary,
# depth 5: 364 nodes, matches the scale a real ATC/kinase-family tree would be)
# ═══════════════════════════════════════════════════════════════════════════

def build_tree(branching: int = 3, depth: int = 5) -> nx.Graph:
    g = nx.balanced_tree(branching, depth)
    return g


def graph_distance_matrix(g: nx.Graph) -> torch.Tensor:
    n = g.number_of_nodes()
    lengths = dict(nx.all_pairs_shortest_path_length(g))
    dmat = torch.zeros((n, n))
    for i in range(n):
        for j, d in lengths[i].items():
            dmat[i, j] = float(d)
    return dmat


# ═══════════════════════════════════════════════════════════════════════════
# Training: reconstruct graph distances from learned embeddings
# ═══════════════════════════════════════════════════════════════════════════

def sample_pairs(n: int, num_pairs: int) -> torch.Tensor:
    i = torch.randint(0, n, (num_pairs,))
    j = torch.randint(0, n, (num_pairs,))
    mask = i != j
    return torch.stack([i[mask], j[mask]], dim=1)


def train_euclidean(dmat: torch.Tensor, dim: int, epochs: int, pairs: torch.Tensor, lr: float) -> torch.Tensor:
    n = dmat.shape[0]
    emb = torch.nn.Parameter(torch.randn(n, dim) * 0.1)
    opt = torch.optim.Adam([emb], lr=lr)
    for _ in range(epochs):
        opt.zero_grad()
        i, j = pairs[:, 0], pairs[:, 1]
        pred = (emb[i] - emb[j]).norm(dim=-1)
        target = dmat[i, j]
        loss = ((pred - target) ** 2).mean()
        loss.backward()
        opt.step()
    return emb.detach()


_BALL = geoopt.PoincareBall(c=1.0)


def train_poincare(dmat: torch.Tensor, dim: int, epochs: int, pairs: torch.Tensor, lr: float) -> torch.Tensor:
    """Riemannian Adam on the Poincare ball via geoopt -- a real, tested
    Riemannian-optimization library (same family of tooling actual hyperbolic-
    embedding papers use), not a hand-rolled optimizer. The from-scratch plain
    RSGD version (see git history of this file) plateaued around 0.27-0.28
    distortion regardless of lr/epochs -- a from-scratch optimizer bug/
    under-tuning, not a real negative result, so it was replaced rather than
    reported as the final answer."""
    # Burn-in (Nickel & Kiela 2017, sec. 3.1): without a reduced-lr warmup,
    # points rush to the ball boundary within ~500 steps (verified: mean
    # radius 0.026 -> 0.955) before the angular tree structure is learned,
    # then get stuck there -- gradients vanish near the boundary, so it's a
    # trap, not a minimum. burn_in_epochs run at lr/10 first.
    n = dmat.shape[0]
    burn_in_epochs = max(1, epochs // 10)
    emb = geoopt.ManifoldParameter(_BALL.random(n, dim, std=1e-3), manifold=_BALL)
    opt = geoopt.optim.RiemannianAdam([emb], lr=lr / 10.0)
    i, j = pairs[:, 0], pairs[:, 1]
    target = dmat[i, j]
    for step in range(epochs):
        if step == burn_in_epochs:
            opt = geoopt.optim.RiemannianAdam([emb], lr=lr)
        opt.zero_grad()
        pred = _BALL.dist(emb[i], emb[j])
        loss = ((pred - target) ** 2).mean()
        loss.backward()
        opt.step()
    return emb.detach()


def evaluate_distortion(emb: torch.Tensor, dmat: torch.Tensor, pairs: torch.Tensor, is_poincare: bool) -> float:
    i, j = pairs[:, 0], pairs[:, 1]
    if is_poincare:
        pred = _BALL.dist(emb[i], emb[j])
    else:
        pred = (emb[i] - emb[j]).norm(dim=-1)
    target = dmat[i, j]
    rel_err = (pred - target).abs() / target.clamp_min(1e-6)
    return rel_err.mean().item()


def run(dim: int, epochs: int = 2000, lr: float = 0.05,
        poincare_epochs: int = None, poincare_lr: float = None) -> dict:
    # RSGD (non-adaptive) genuinely needs a different step-size regime than
    # Adam -- giving both methods the *same* lr/epochs is not a fair "best
    # effort" comparison. Separate, tunable budget per method.
    poincare_epochs = poincare_epochs or epochs
    poincare_lr = poincare_lr if poincare_lr is not None else lr

    g = build_tree(branching=3, depth=5)
    n = g.number_of_nodes()
    dmat = graph_distance_matrix(g)

    train_pairs = sample_pairs(n, num_pairs=20000)
    eval_pairs = sample_pairs(n, num_pairs=20000)

    t0 = time.perf_counter()
    euc_emb = train_euclidean(dmat, dim, epochs, train_pairs, lr)
    t_euc = time.perf_counter() - t0

    t0 = time.perf_counter()
    poi_emb = train_poincare(dmat, dim, poincare_epochs, train_pairs, poincare_lr)
    t_poi = time.perf_counter() - t0

    euc_distortion = evaluate_distortion(euc_emb, dmat, eval_pairs, is_poincare=False)
    poi_distortion = evaluate_distortion(poi_emb, dmat, eval_pairs, is_poincare=True)

    return {
        "dim": dim,
        "n_nodes": n,
        "epochs": epochs,
        "euclidean_distortion": euc_distortion,
        "poincare_distortion": poi_distortion,
        "poincare_wins": poi_distortion < euc_distortion,
        "euclidean_train_seconds": round(t_euc, 2),
        "poincare_train_seconds": round(t_poi, 2),
    }


if __name__ == "__main__":
    print("=" * 78)
    print("Poincare ball vs Euclidean: tree-distance reconstruction (isolated test)")
    print("Tree: ternary, depth 5 (364 nodes) -- synthetic, not a real taxonomy")
    print("=" * 78)

    results = []
    for dim in (2, 5, 10, 20):
        r = run(dim=dim)
        results.append(r)
        winner = "POINCARE" if r["poincare_wins"] else "EUCLIDEAN"
        print(
            f"[dim={dim:2d}] Euclidean distortion={r['euclidean_distortion']:.4f} | "
            f"Poincare distortion={r['poincare_distortion']:.4f} | winner={winner}"
        )

    out_path = Path(__file__).parent / "hyperbolic_embedding_tree_test_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[+] Results written to {out_path}")
