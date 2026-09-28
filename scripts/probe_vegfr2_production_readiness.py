"""K-425 (29.09.2026): per-target production-readiness check for VEGFR2's
combined_similarity signal (Gobbi 2D pharmacophore max-fused with Morgan
2D-Tanimoto) -- the exact "next step (not done)" K-393 left open after its
mixed VEGFR2/AR result, and the specific gap K-397 named explicitly:
"VEGFR2 сам не перевірявся на production-впровадження після цього
уточнення" (VEGFR2 itself was never separately verified for production
after the z-normalization clarification).

K-393 only tested ONE compound (Nintedanib). This script broadens that to
all 5 real, leak-free VEGFR2 actives already resolved in this session's own
history (K-140's multi-target recall test: Sunitinib, Regorafenib,
Pazopanib, Lenvatinib, Nintedanib -- build_actives_index()['VEGFR2']), plus
5 unrelated-drug negative controls (same UNRELATED_DRUGS convention as
tests/unit/test_target_reference_screening.py), scored against the REAL
production function core.target_reference_screening.target_similarity_
scores_batch() (not a reimplementation) on the same 7805-decoy B3DB pool
K-379/380/393/397 all used.

Decision rule (stated up front, not fitted after seeing the result):
combined_similarity is safe to enable for vegfr2 in production ranking iff
(a) no active's rank gets WORSE under combined vs Morgan-only, (b) the
decoy count in the top-n_sample shortlist doesn't increase, and (c) no
negative control gets pulled into the top-n_sample shortlist that wasn't
already there under Morgan-only.

Reuses, does not reimplement: build_actives_index/load_b3db_decoys
(diagnose_stage2_precognition_loss.py, K-167), core.target_reference_
screening.target_similarity_scores_batch (the actual production code path,
not a hand-rolled fingerprint loop). Writes to experiments/prefilter_recall/,
does not touch production code (feedback_isolate_before_touching_shared_code)
-- that step only happens after this script's result is read and a decision
made.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from diagnose_stage2_precognition_loss import build_actives_index, load_b3db_decoys  # noqa: E402
from core.target_reference_screening import target_similarity_scores_batch  # noqa: E402

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"

# Same convention/values as tests/unit/test_target_reference_screening.py's
# UNRELATED_DRUGS -- negative controls, not expected to match VEGFR2.
UNRELATED_DRUGS = {
    "Aspirin": "CC(=O)OC1=CC=CC=C1C(=O)O",
    "Metformin": "CN(C)C(=N)N=C(N)N",
    "Caffeine": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
    "Ibuprofen": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
    "Paracetamol": "CC(=O)NC1=CC=C(C=C1)O",
}

N_SAMPLE = 88  # same fixed threshold as K-138/140/379/380/393/397 for direct comparability


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def main():
    actives = build_actives_index().get("VEGFR2", {})
    log(f"VEGFR2 leak-free actives: {sorted(actives.keys())}")
    assert len(actives) == 5, f"expected 5 known VEGFR2 actives, got {len(actives)}"

    log("Loading real B3DB decoy pool (same file K-379/380/393/397 use)...")
    decoys = load_b3db_decoys()
    log(f"{len(decoys)} real decoys")

    names, smiles_list, kind = [], [], []
    for name, smi in actives.items():
        names.append(name); smiles_list.append(smi); kind.append("active")
    for name, smi in UNRELATED_DRUGS.items():
        names.append(name); smiles_list.append(smi); kind.append("negative_control")
    for i, smi in enumerate(decoys):
        names.append(f"DECOY_{i}"); smiles_list.append(smi); kind.append("decoy")

    log(f"Scoring full pool ({len(smiles_list)} compounds) via the REAL production "
        f"function target_similarity_scores_batch(..., 'vegfr2')...")
    t0 = time.perf_counter()
    sims = target_similarity_scores_batch(smiles_list, "vegfr2")
    log(f"  done in {time.perf_counter()-t0:.1f}s")

    rows = [
        {"name": n, "kind": k, "morgan": s["similarity"], "combined": s.get("combined_similarity")}
        for n, k, s in zip(names, kind, sims) if s is not None
    ]
    n_dropped = len(names) - len(rows)
    if n_dropped:
        log(f"  WARNING: {n_dropped} compounds failed to parse/score, excluded")
    assert all(r["combined"] is not None for r in rows), "vegfr2 must carry pharm_fingerprints (K-393)"

    morgan_sorted = sorted(rows, key=lambda r: r["morgan"], reverse=True)
    morgan_rank = {r["name"]: i + 1 for i, r in enumerate(morgan_sorted)}
    combined_sorted = sorted(rows, key=lambda r: r["combined"], reverse=True)
    combined_rank = {r["name"]: i + 1 for i, r in enumerate(combined_sorted)}

    print(f"\n{'='*86}\nVEGFR2 PRODUCTION-READINESS PROBE (K-425) -- "
          f"{len(actives)} known actives, {len(UNRELATED_DRUGS)} negative controls, "
          f"{len(rows) - len(actives) - len(UNRELATED_DRUGS)} decoys\n{'='*86}")

    print(f"\n-- Known VEGFR2 actives --")
    active_regressions = 0
    leak_suspects = []
    active_detail = []
    for n in actives:
        r = next(x for x in rows if x["name"] == n)
        mr, cr = morgan_rank[n], combined_rank[n]
        regressed = cr > mr
        if regressed:
            active_regressions += 1
        if r["morgan"] >= 0.9999:
            leak_suspects.append(n)
        active_detail.append({
            "name": n, "morgan_similarity": r["morgan"], "morgan_rank": mr,
            "combined_similarity": r["combined"], "combined_rank": cr,
            "regressed": regressed,
            "caught_morgan": mr <= N_SAMPLE, "caught_combined": cr <= N_SAMPLE,
        })
        print(f"  {n}: Morgan sim={r['morgan']:.4f} rank={mr}/{len(rows)} "
              f"-> combined sim={r['combined']:.4f} rank={cr}/{len(rows)} "
              f"{'REGRESSED' if regressed else ('improved' if cr < mr else 'unchanged')} "
              f"{'[SUSPECTED LEAK]' if r['morgan'] >= 0.9999 else ''}")

    print(f"\n-- Negative controls (unrelated drugs) --")
    negative_promoted = 0
    negative_detail = []
    for n in UNRELATED_DRUGS:
        r = next(x for x in rows if x["name"] == n)
        mr, cr = morgan_rank[n], combined_rank[n]
        newly_in_shortlist = cr <= N_SAMPLE and mr > N_SAMPLE
        if newly_in_shortlist:
            negative_promoted += 1
        negative_detail.append({
            "name": n, "morgan_rank": mr, "combined_rank": cr,
            "newly_in_shortlist": newly_in_shortlist,
        })
        print(f"  {n}: Morgan rank={mr}/{len(rows)} -> combined rank={cr}/{len(rows)} "
              f"{'*** PULLED INTO SHORTLIST ***' if newly_in_shortlist else '(still outside shortlist)' if cr > N_SAMPLE else '(already inside shortlist)'}")

    decoy_names = [n for n, k in zip(names, kind) if k == "decoy"]
    n_decoys_morgan_top = sum(1 for n in decoy_names if morgan_rank.get(n, 10**9) <= N_SAMPLE)
    n_decoys_combined_top = sum(1 for n in decoy_names if combined_rank.get(n, 10**9) <= N_SAMPLE)
    confound_delta = n_decoys_combined_top - n_decoys_morgan_top

    print(f"\n-- Decoy confound (n_sample={N_SAMPLE}) --")
    print(f"  Decoys in Morgan-only top-{N_SAMPLE}: {n_decoys_morgan_top}")
    print(f"  Decoys in combined top-{N_SAMPLE}: {n_decoys_combined_top} (delta={confound_delta:+d})")

    verdict_safe = (active_regressions == 0) and (confound_delta <= 0) and (negative_promoted == 0)
    print(f"\n-- Decision rule --")
    print(f"  (a) 0 actives regressed: {'PASS' if active_regressions == 0 else f'FAIL ({active_regressions} regressed)'}")
    print(f"  (b) decoy confound <= 0: {'PASS' if confound_delta <= 0 else f'FAIL (delta={confound_delta:+d})'}")
    print(f"  (c) 0 negative controls promoted into shortlist: {'PASS' if negative_promoted == 0 else f'FAIL ({negative_promoted} promoted)'}")
    print(f"  Leak suspects (similarity>=0.9999, exclude from evidence if any): {leak_suspects or 'none'}")
    print(f"\n  VERDICT: {'SAFE to enable combined_similarity for vegfr2 in production' if verdict_safe else 'NOT safe -- do not enable'}")

    out_path = BASE / "vegfr2_production_readiness_probe.json"
    out_path.write_text(json.dumps({
        "note": (
            "K-425: per-target production-readiness check for VEGFR2's "
            "combined_similarity signal -- the K-393/K-397 'not done' next "
            "step, broadened from 1 compound (Nintedanib) to all 5 known "
            "leak-free VEGFR2 actives + 5 negative controls, scored via the "
            "real production function target_similarity_scores_batch()."
        ),
        "n_sample": N_SAMPLE,
        "pool_size": len(rows),
        "leak_suspects": leak_suspects,
        "active_regressions": active_regressions,
        "decoy_confound_delta": confound_delta,
        "negative_controls_promoted": negative_promoted,
        "verdict_safe_for_production": verdict_safe,
        "actives": active_detail,
        "negative_controls": negative_detail,
    }, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")


if __name__ == "__main__":
    main()
