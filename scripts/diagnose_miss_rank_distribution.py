"""K-177: rank-distribution diagnostic for Stage-2-missed active
compounds -- the measurement K-167 stopped short of (partner,
29.08.2026: "30.9% - спробувати знайти реальну проблему, яка вирішить
та підніме %").

K-167 proved (111/111 targets, exact match) that every recall loss in
this pipeline happens at Stage 2's Tanimoto top-sqrt(N) cut
(_fetch_and_rank_by_target_similarity, api/routes/pharma_discovery.py)
-- but only recorded PASS/FAIL at the n_sample cutoff, never the
missed compound's actual rank. K-170 then swept sample_multiplier
(which scales that same cutoff) 1x-4x and found ~zero aggregate
recall change -- which sits awkwardly next to K-166's OPRM1 case,
where 33/40 real actives were missed purely because too many of them
were competing for too few slots (crowding), not structural novelty.

This script resolves the contradiction directly: for every historically
MISSED compound (already known from K-167's own diagnostic JSON), find
its EXACT similarity rank among the full inserted library -- not just
whether it cleared n_sample=88. Buckets the result into "near" misses
(would very plausibly be caught by a larger, smarter n_sample) vs
"far" misses (structural novelty -- no realistic n_sample reaches
them), and cross-checks against each target's n_actives/n_sample ratio
to see whether OPRM1-style crowding is common or rare across all 111
targets.

Reuses, does not reimplement: the same actives/decoy library-loading
functions as scripts/diagnose_stage2_precognition_loss.py (K-167), and
the same production similarity function
(core/target_reference_screening.py::target_similarity_scores_batch)
that Stage 2 itself calls -- not a reimplementation, the real thing.
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rdkit import Chem

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagnose_stage2_precognition_loss import (  # noqa: E402
    build_actives_index, build_recall_index, load_b3db_decoys, USER,
)

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"

# Rank buckets: how many n_sample-widths away is a miss? A rank of, say,
# 250 against n_sample=88 is "2-3x away" -- plausibly reachable by a
# bigger (or per-target-adaptive) slot budget without abandoning the
# O(sqrt(N)) design. A rank in the thousands is not a slot-budget
# problem at all -- it means the 2D Tanimoto fingerprint itself does
# not consider that compound similar to the reference set, no matter
# how many slots you hand out.
_BUCKETS = [
    ("<=1x n_sample (should have been caught -- investigate directly)", 1.0),
    ("1-2x n_sample (near miss)", 2.0),
    ("2-4x n_sample (near miss, matches K-170's tested multiplier range)", 4.0),
    ("4-10x n_sample (far, beyond anything tested so far)", 10.0),
    ("10x+ n_sample (far -- structural-novelty ceiling)", float("inf")),
]


def _bucket(rank: int, n_sample: int) -> str:
    ratio = rank / max(1, n_sample)
    for label, upper in _BUCKETS:
        if ratio <= upper:
            return label
    return _BUCKETS[-1][0]


def rank_target(target, actives_smiles, decoys, missed_names):
    """Pure computation, no DB -- target_similarity_scores_batch() is
    numpy/RDKit only, exactly like Stage 2 calls it. We don't need to
    insert into compound_library at all for a rank measurement (unlike
    K-167's diagnostic, which needed the DB round-trip to reuse
    _fetch_and_rank_by_target_similarity's full SQL-backed code path)."""
    from core.target_reference_screening import target_similarity_scores_batch

    rows = list(actives_smiles.items()) + [(f"DECOY_{i}", smi) for i, smi in enumerate(decoys)]

    valid_rows = []
    for name, smi in rows:
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        valid_rows.append((name, smi))

    sims = target_similarity_scores_batch([smi for _, smi in valid_rows], target)
    scored = sorted(
        (
            (sims[i]["similarity"], valid_rows[i][0])
            for i in range(len(valid_rows)) if sims[i] is not None
        ),
        reverse=True,
    )
    rank_by_name = {name.upper(): rank for rank, (_, name) in enumerate(scored, start=1)}

    real_total = len(scored)
    n_sample = max(1, int(real_total ** 0.5))

    miss_ranks = []
    for name in missed_names:
        rank = rank_by_name.get(name.upper())
        if rank is None:
            continue  # SMILES failed to parse this run -- shouldn't happen, but don't crash on it
        miss_ranks.append({
            "compound": name,
            "rank": rank,
            "n_sample": n_sample,
            "real_total": real_total,
            "ratio_to_n_sample": round(rank / n_sample, 2),
            "bucket": _bucket(rank, n_sample),
        })

    return miss_ranks, n_sample, real_total


async def main():
    actives_idx = build_actives_index()
    recall_idx = build_recall_index()
    print(f"[INFO] {len(actives_idx)} targets with leak-free actives, "
          f"{len(recall_idx)} targets with a real executed recall result")

    print("[INFO] Loading real B3DB decoy pool...")
    decoys = load_b3db_decoys()
    print(f"[INFO] {len(decoys)} real decoys")

    targets = sorted(set(actives_idx) & set(recall_idx))
    print(f"[INFO] {len(targets)} targets have both actives and a real recall result")

    all_miss_rows = []
    per_target_summary = []
    bucket_counts = {label: 0 for label, _ in _BUCKETS}

    for i, target in enumerate(targets, 1):
        actives_smiles = actives_idx[target]
        actual = recall_idx[target]
        missed_names = [m.upper() for m in actual.get("missed", [])]
        if not missed_names:
            continue

        try:
            miss_ranks, n_sample, real_total = rank_target(
                target, actives_smiles, decoys, missed_names)
        except Exception as e:
            print(f"  [{i}/{len(targets)}] {target}: ERROR {e!r}")
            continue

        n_actives = len(actives_smiles)
        crowding_ratio = round(n_actives / n_sample, 2) if n_sample else None

        for m in miss_ranks:
            m["target"] = target
            bucket_counts[m["bucket"]] += 1
        all_miss_rows.extend(miss_ranks)

        print(f"  [{i}/{len(targets)}] {target}: n_actives={n_actives} n_sample={n_sample} "
              f"crowding={crowding_ratio} misses={len(miss_ranks)} "
              f"ranks={[m['rank'] for m in miss_ranks]}")

        per_target_summary.append({
            "target": target,
            "n_actives": n_actives,
            "n_sample": n_sample,
            "crowding_ratio": crowding_ratio,
            "n_missed": len(miss_ranks),
            "miss_ranks": [m["rank"] for m in miss_ranks],
        })

    print(f"\n{'='*78}\nRANK-DISTRIBUTION SUMMARY ({len(all_miss_rows)} total misses across "
          f"{len(per_target_summary)} targets with >=1 miss)\n{'='*78}")
    for label, _ in _BUCKETS:
        n = bucket_counts[label]
        pct = round(100 * n / len(all_miss_rows), 1) if all_miss_rows else 0.0
        print(f"  {label}: {n} ({pct}%)")

    # Crowding correlation: do high-crowding targets (many actives per
    # slot, OPRM1-style) contribute disproportionately to NEAR misses?
    near_labels = {_BUCKETS[1][0], _BUCKETS[2][0]}
    high_crowd = [t for t in per_target_summary if (t["crowding_ratio"] or 0) >= 0.3]
    low_crowd = [t for t in per_target_summary if (t["crowding_ratio"] or 0) < 0.3]

    def near_share(rows_group):
        misses = [m for t in rows_group for m in all_miss_rows if m["target"] == t["target"]]
        if not misses:
            return None
        near = sum(1 for m in misses if m["bucket"] in near_labels)
        return round(100 * near / len(misses), 1)

    print(f"\n  High-crowding targets (n_actives/n_sample >= 0.3): {len(high_crowd)}, "
          f"near-miss share: {near_share(high_crowd)}%")
    print(f"  Low-crowding targets  (n_actives/n_sample <  0.3): {len(low_crowd)}, "
          f"near-miss share: {near_share(low_crowd)}%")

    out_path = BASE / "miss_rank_distribution.json"
    out_path.write_text(json.dumps({
        "note": (
            "K-177: exact Tanimoto rank of every historically-missed active "
            "compound (K-167's diagnostic only recorded pass/fail at n_sample "
            "=88ish). Answers whether K-170's null multiplier-sweep result is "
            "because misses are structurally far (real ceiling) or because the "
            "sweep itself didn't reach the compounds it needed to."
        ),
        "bucket_counts": bucket_counts,
        "n_total_misses": len(all_miss_rows),
        "high_crowding_near_miss_share_pct": near_share(high_crowd),
        "low_crowding_near_miss_share_pct": near_share(low_crowd),
        "per_target_summary": per_target_summary,
        "all_misses": all_miss_rows,
    }, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
