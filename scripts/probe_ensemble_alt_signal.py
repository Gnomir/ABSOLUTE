"""K-184 (29.08.2026): tests K-183's own follow-up hypothesis directly --
partner: "ти казав що ще є одна гіпотеза яка може покращити нас" (the
max-of-signals ensemble idea K-183's writeup proposed as the reasoned
next step, not a signal swap).

K-183 only compared each far-miss compound's Morgan rank to its
PHARMACOPHORE rank in isolation -- two separate rankings of the same
pool. That is NOT the same as testing an ensemble: an ensemble score
(max(morgan_sim, pharm_sim) per compound, then re-ranking the WHOLE pool
by that combined score) can place a compound higher than either signal's
individual rank, because other competing candidates that score well on
ONE axis but not the other get pushed down in the combined ranking too --
a real, distinct hypothesis from "swap the signal", not a restatement of
K-183's numbers.

Reuses, does not reimplement: fetch_reference_smiles (K-183),
build_actives_index/build_recall_index/load_b3db_decoys (K-167),
core.target_reference_screening._morgan_fp (production Morgan fp),
RDKit Gobbi_Pharm2D (K-183).
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rdkit import Chem, DataStructs
from rdkit.Chem.Pharm2D import Gobbi_Pharm2D, Generate

from core.target_reference_screening import _morgan_fp  # noqa: E402
from probe_pharmacophore_alt_signal import fetch_reference_smiles, _TEST_TARGETS  # noqa: E402
from diagnose_stage2_precognition_loss import (  # noqa: E402
    build_actives_index, build_recall_index, load_b3db_decoys,
)

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"
_FACTORY = Gobbi_Pharm2D.factory


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def both_fps(smi: str):
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None, None
    try:
        morgan = _morgan_fp(mol)
    except Exception:
        morgan = None
    try:
        pharm = Generate.Gen2DFingerprint(mol, _FACTORY)
    except Exception:
        pharm = None
    return morgan, pharm


def morgan_tanimoto_max(query, refs) -> float:
    if query is None or not refs:
        return 0.0
    import numpy as np
    q = query.astype(bool)
    best = 0.0
    for r in refs:
        rb = r.astype(bool)
        inter = (q & rb).sum()
        union = (q | rb).sum()
        sim = inter / union if union else 0.0
        if sim > best:
            best = sim
    return float(best)


def pharm_tanimoto_max(query, refs) -> float:
    if query is None or not refs:
        return 0.0
    return max(DataStructs.TanimotoSimilarity(query, r) for r in refs)


async def main():
    actives_idx = build_actives_index()
    recall_idx = build_recall_index()
    morgan_dist = json.loads((BASE / "miss_rank_distribution.json").read_text(encoding="utf-8"))
    far_by_target_compound = {
        (m["target"], m["compound"].upper()): m for m in morgan_dist["all_misses"]
        if m["bucket"].startswith("10x+")
    }

    log("Loading shared B3DB decoy pool + fingerprinting both signals once...")
    decoys = load_b3db_decoys()
    t0 = time.perf_counter()
    decoy_rows = []  # (name, morgan_fp, pharm_fp)
    for i, smi in enumerate(decoys):
        m_fp, p_fp = both_fps(smi)
        if m_fp is not None and p_fp is not None:
            decoy_rows.append((f"DECOY_{i}", m_fp, p_fp))
    log(f"{len(decoy_rows)}/{len(decoys)} decoys dual-fingerprinted in "
        f"{time.perf_counter() - t0:.1f}s")

    results = []
    for target, chembl_id in _TEST_TARGETS.items():
        log(f"=== {target} ({chembl_id}) ===")
        ref_smiles = fetch_reference_smiles(chembl_id)
        ref_morgan, ref_pharm = [], []
        for smi in ref_smiles:
            m_fp, p_fp = both_fps(smi)
            if m_fp is not None:
                ref_morgan.append(m_fp)
            if p_fp is not None:
                ref_pharm.append(p_fp)
        log(f"  {len(ref_smiles)} live reference ligands "
            f"({len(ref_morgan)} morgan / {len(ref_pharm)} pharm valid)")
        if not ref_morgan or not ref_pharm:
            log("  insufficient reference fingerprints -- skipping")
            continue

        actives_smiles = actives_idx.get(target, {})
        actual = recall_idx.get(target, {})
        missed_names = [m.upper() for m in actual.get("missed", [])]
        far_here = [n for n in missed_names if (target, n) in far_by_target_compound]
        if not far_here:
            log("  no K-177 far misses recorded -- skipping")
            continue

        active_rows = []
        for name, smi in actives_smiles.items():
            m_fp, p_fp = both_fps(smi)
            if m_fp is not None and p_fp is not None:
                active_rows.append((name.upper(), m_fp, p_fp))
        all_rows = active_rows + decoy_rows

        scored = []
        for name, m_fp, p_fp in all_rows:
            m_sim = morgan_tanimoto_max(m_fp, ref_morgan)
            p_sim = pharm_tanimoto_max(p_fp, ref_pharm)
            ens_sim = max(m_sim, p_sim)
            scored.append((name, m_sim, p_sim, ens_sim))

        morgan_ranked = sorted(scored, key=lambda r: r[1], reverse=True)
        ensemble_ranked = sorted(scored, key=lambda r: r[3], reverse=True)
        morgan_rank_by_name = {n: i for i, (n, *_rest) in enumerate(morgan_ranked, start=1)}
        ensemble_rank_by_name = {n: i for i, (n, *_rest) in enumerate(ensemble_ranked, start=1)}

        for name in far_here:
            k177 = far_by_target_compound[(target, name)]
            n_sample = k177["n_sample"]
            fresh_morgan_rank = morgan_rank_by_name.get(name)  # sanity check vs K-177's cached rank
            ens_rank = ensemble_rank_by_name.get(name)
            row = {
                "target": target,
                "compound": name,
                "n_sample": n_sample,
                "k177_morgan_rank": k177["rank"],
                "fresh_morgan_rank_sanity_check": fresh_morgan_rank,
                "ensemble_rank": ens_rank,
                "ensemble_ratio_to_n_sample": (
                    round(ens_rank / n_sample, 2) if ens_rank else None
                ),
                "improved_vs_morgan": (
                    ens_rank is not None and ens_rank < k177["rank"]
                ),
                "would_now_be_caught_at_n_sample": (
                    ens_rank is not None and ens_rank <= n_sample
                ),
            }
            results.append(row)
            log(f"    {name}: K-177 Morgan rank={k177['rank']} -> "
                f"Ensemble rank={ens_rank} ({row['ensemble_ratio_to_n_sample']}x) "
                f"{'CAUGHT' if row['would_now_be_caught_at_n_sample'] else ''}")

    n = len(results)
    n_improved = sum(1 for r in results if r["improved_vs_morgan"])
    n_caught = sum(1 for r in results if r["would_now_be_caught_at_n_sample"])
    print(f"\n{'='*78}\nENSEMBLE (max Morgan/Pharm2D) PROBE -- {n} far-miss compounds "
          f"({len(_TEST_TARGETS)} targets)\n{'='*78}")
    print(f"  Ensemble rank improved vs original Morgan-only rank: "
          f"{n_improved}/{n} ({round(100*n_improved/n,1) if n else 0}%)")
    print(f"  Would now clear n_sample cutoff: {n_caught}/{n} "
          f"({round(100*n_caught/n,1) if n else 0}%)")

    out_path = BASE / "ensemble_alt_signal_probe.json"
    out_path.write_text(json.dumps({
        "note": (
            "K-184: tests the max(Morgan, Pharm2D) ensemble hypothesis K-183's "
            "writeup proposed as the reasoned next step -- a full pool re-rank "
            "by the combined score, not just comparing each signal's isolated "
            "rank (which is what K-183 itself measured)."
        ),
        "targets_tested": list(_TEST_TARGETS.keys()),
        "n_far_misses_tested": n,
        "n_ensemble_rank_improved": n_improved,
        "n_now_caught_at_n_sample": n_caught,
        "rows": results,
    }, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
