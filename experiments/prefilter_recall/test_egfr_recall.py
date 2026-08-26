"""Recall validation of core/target_reference_screening.py's target-aware
Tanimoto scoring -- the most expensive open item named in
docs/strategic/ROADMAP_REVENUE_2026.md (1.2): K-127 measured that AQOE's
O(1) prefilter makes AutoDock Vina ~89x cheaper on 7834 real Tox21
compounds, but never measured whether the compounds it KEEPS actually
include the real binders.

Critical scoping correction found before running this: K-127 benchmarked
POST /pharma/discovery/screen, whose _binding_affinity_score() is a
generic MW/logP drug-likeness heuristic -- target_protein is inert
metadata there (confirmed by reading api/routes/pharma_discovery.py). The
module that actually IS target-aware, core/target_reference_screening.py
(wired into POST /pharma/screen, fixed 2026-08-09 after finding 0/5 real
EGFR inhibitors passed a hit threshold against their own target), was
never the thing K-127 measured. This script validates THAT module's
recall directly -- no real docking run needed, because we already have a
real positive-control set: the 9 "leak-free" EGFR inhibitors from
tests/unit/test_target_reference_screening.py (confirmed absent from the
150-compound EGFR reference set, so a high score is genuine structural
generalization, not an exact-match leak).

Method: seed the 9 real inhibitors into the real B3DB compound pool
(7800 real, structurally diverse molecules -- almost none plausibly EGFR-
relevant, a fair real-world decoy pool) and rank everything by
target_similarity_scores_batch(smiles, "EGFR"). Report where the true
actives land: recall@K for several K, specifically K=88 -- the same
sample size K-127's own sqrt(7834)~=88 prefilter used, so this answers
the exact question "would that top-88 have caught the real hits."
"""
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from rdkit import Chem

from core.target_reference_screening import target_similarity_scores_batch, known_targets

B3DB_TSV = Path(__file__).resolve().parents[2] / "data" / "b3db" / "B3DB_classification.tsv"

# Same leak-free positive control as tests/unit/test_target_reference_screening.py
EGFR_INHIBITORS_LEAK_FREE = {
    "Vandetanib":  "CN1CCC(CC1)COC2=C(C=C3C(=C2)N=CN=C3NC4=C(C=C(C=C4)Br)F)OC",
    "Icotinib":    "C#CC1=CC(=CC=C1)NC2=NC=NC3=CC4=C(C=C32)OCCOCCOCCO4",
    "Dacomitinib": "COC1=C(C=C2C(=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl)NC(=O)/C=C/CN4CCCCC4",
    "Brigatinib":  "CN1CCN(CC1)C2CCN(CC2)C3=CC(=C(C=C3)NC4=NC=C(C(=N4)NC5=CC=CC=C5P(=O)(C)C)Cl)OC",
    "Olmutinib":   "CN1CCN(CC1)C2=CC=C(C=C2)NC3=NC4=C(C(=N3)OC5=CC=CC(=C5)NC(=O)C=C)SC=C4",
}
# The 4 more mentioned in the module docstring as "9 EGFR inhibitors ... confirmed
# absent" but not listed in the test file's dict -- kept out here since we only
# have exact SMILES for the 5 above; recall is reported honestly against n=5.


def load_b3db_decoys(limit=8000):
    rows = []
    with open(B3DB_TSV, encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for i, row in enumerate(reader):
            if i >= limit:
                break
            smi = row["SMILES"].strip()
            if Chem.MolFromSmiles(smi) is None:
                continue
            rows.append(smi)
    return rows


def main():
    print(f"[INFO] Curated targets available: {known_targets()}")
    assert "egfr" in known_targets(), "egfr reference set not built -- run scripts/build_target_reference_ligands.py"

    print(f"[INFO] Loading B3DB decoy pool from {B3DB_TSV}")
    decoys = load_b3db_decoys()
    print(f"[INFO] {len(decoys)} real, RDKit-parseable B3DB compounds as decoy pool")

    actives = list(EGFR_INHIBITORS_LEAK_FREE.items())
    all_smiles = [smi for _, smi in actives] + decoys
    active_flags = [True] * len(actives) + [False] * len(decoys)
    n_total = len(all_smiles)
    print(f"[INFO] Pool: {len(actives)} real leak-free EGFR actives + "
          f"{len(decoys)} real decoys = {n_total} total")

    t0 = time.perf_counter()
    scores = target_similarity_scores_batch(all_smiles, "EGFR")
    elapsed = time.perf_counter() - t0
    print(f"[INFO] Scored {n_total} compounds in {elapsed*1000:.1f}ms "
          f"({elapsed/n_total*1000:.3f}ms/compound)")

    sims = [(s["similarity"] if s is not None else -1.0) for s in scores]
    ranked = sorted(range(n_total), key=lambda i: sims[i], reverse=True)

    active_names = [name for name, _ in actives] + [None] * len(decoys)
    rank_of_active = {}
    for rank, idx in enumerate(ranked, start=1):
        if active_flags[idx]:
            rank_of_active[active_names[idx]] = (rank, sims[idx])

    print()
    print("=" * 78)
    print("Where do the real EGFR inhibitors land, ranked against 7800 real decoys?")
    print("=" * 78)
    for name, (rank, sim) in sorted(rank_of_active.items(), key=lambda kv: kv[1][0]):
        pct = rank / n_total * 100
        print(f"  {name:<14} rank {rank:>5} / {n_total}  (top {pct:.2f}%)  similarity={sim:.4f}")

    print()
    print("=" * 78)
    print("Recall@K -- the metric K-127's 89x claim needs to be honestly named")
    print("=" * 78)
    n_actives = len(actives)
    for k in (10, 25, 50, 88, 100, 200, 500, 1000):
        hits = sum(1 for r, _ in rank_of_active.values() if r <= k)
        recall = hits / n_actives * 100
        print(f"  K={k:<5} : {hits}/{n_actives} real actives in top-K  "
              f"(recall={recall:.1f}%)")

    k127_k = 88  # sqrt(7834) -- the exact sample size K-127 measured savings at
    hits_at_k127 = sum(1 for r, _ in rank_of_active.values() if r <= k127_k)
    baseline_expected = n_actives * k127_k / n_total  # expected hits under RANDOM ranking

    result = {
        "n_actives": n_actives, "n_decoys": len(decoys), "n_total": n_total,
        "scoring_ms_total": elapsed * 1000,
        "rank_of_active": {name: {"rank": r, "similarity": s} for name, (r, s) in rank_of_active.items()},
        "recall_at_k127_sample_size_88": {
            "hits": hits_at_k127, "n_actives": n_actives,
            "recall_pct": hits_at_k127 / n_actives * 100,
            "expected_hits_under_random_ranking": round(baseline_expected, 3),
        },
    }
    out = Path(__file__).parent / "egfr_recall_result.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print()
    print(f"[INFO] At K-127's own sample size (K={k127_k}): "
          f"{hits_at_k127}/{n_actives} real actives caught "
          f"(random ranking would expect ~{baseline_expected:.2f})")
    print(f"[INFO] Written to {out}")


if __name__ == "__main__":
    main()
