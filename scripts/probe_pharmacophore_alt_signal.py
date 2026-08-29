"""K-183 (29.08.2026): feasibility probe for an alternative similarity
signal on the "far miss" subset K-177 quantified (43.6% of all missed
actives, rank >=10x n_sample -- structurally beyond any realistic
sample_multiplier, see PAPER_TARGET_TRIAGE_DOSSIER_2026.md §6.8.3/7.4
and recommendation 11.7).

Question this answers: does a 2D pharmacophore fingerprint (Gobbi_Pharm2D
-- pattern-of-pharmacophoric-features, not exact substructure, so it can
recognize "these are both stimulant amines" even when the 2D Morgan
(exact-substructure) fingerprint sees them as dissimilar) rank any of
these known far-misses meaningfully closer to the top against the SAME
reference ligand set and SAME B3DB decoy pool Stage 2 already uses in
production? If yes for a real fraction of cases, a hybrid signal is worth
pursuing. If no, the far-miss ceiling is real for this fingerprint class
too, not just Morgan -- a different, larger finding.

Scope, deliberately bounded (feasibility probe, not production rollout):
5 targets with the most far-misses (DAT, ACHE, CHRM1, OPRM1, CFTR --
identified from experiments/prefilter_recall/miss_rank_distribution.json,
K-177), covering 34/75 (45%) of all "10x+" far misses across the full
111-target study. Reference ligand SMILES for these 5 targets are
re-fetched live from ChEMBL (core/target_reference_screening.py's cached
joblib stores only Morgan fingerprint bit-arrays, not the underlying
SMILES, so they cannot be reused for a different fingerprint type) via
the SAME functions scripts/build_target_reference_ligands.py already
uses (fetch_potent_activities/canonical_smiles) -- not reimplemented.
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

from build_target_reference_ligands import (  # noqa: E402
    fetch_potent_activities, canonical_smiles, _POTENCY_THRESHOLD_NM, _MAX_REFS_PER_TARGET,
)
from diagnose_stage2_precognition_loss import (  # noqa: E402
    build_actives_index, build_recall_index, load_b3db_decoys,
)

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"
_FACTORY = Gobbi_Pharm2D.factory

# 5 targets with the most K-177 "10x+" far misses (34/75 = 45.3% of all
# far misses across the full 111-target study) -- chembl_id pinned the
# same way build_target_reference_ligands.py pins every target added
# since K-148, not a fresh free-text search.
_TEST_TARGETS = {
    "DAT":   "CHEMBL238",
    "ACHE":  "CHEMBL220",
    "CHRM1": "CHEMBL216",
    "OPRM1": "CHEMBL233",
    "CFTR":  "CHEMBL4051",
}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fetch_reference_smiles(target_id: str) -> list:
    """Same filter/canonicalize logic as build_target_reference_ligands.py's
    _build_from_resolved(), but returns SMILES instead of fingerprints --
    that function discards the SMILES after fingerprinting, and the joblib
    cache never stores them (core/target_reference_screening.py has no
    'smiles' key), so a fresh live fetch is the only way to get them for a
    different fingerprint type."""
    activities = fetch_potent_activities(target_id)
    best_by_cid = {}
    for a in activities:
        val, smi, cid = a.get("standard_value"), a.get("canonical_smiles"), a.get("molecule_chembl_id")
        if val is None or smi is None or cid is None:
            continue
        try:
            val_f = float(val)
        except (TypeError, ValueError):
            continue
        if val_f <= 0:
            continue
        if cid not in best_by_cid or val_f < best_by_cid[cid][1]:
            best_by_cid[cid] = (smi, val_f)
    potent = sorted(
        ((smi, val) for smi, val in best_by_cid.values() if val <= _POTENCY_THRESHOLD_NM),
        key=lambda t: t[1],
    )
    out, seen = [], set()
    for smi, _ in potent:
        csmi = canonical_smiles(smi)
        if csmi is None or csmi in seen:
            continue
        seen.add(csmi)
        out.append(csmi)
        if len(out) >= _MAX_REFS_PER_TARGET:
            break
    return out


def pharm_fp(smi: str):
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None
    try:
        return Generate.Gen2DFingerprint(mol, _FACTORY)
    except Exception:
        return None


def max_pharm_similarity(query_fp, ref_fps: list) -> float:
    if query_fp is None or not ref_fps:
        return 0.0
    return max(DataStructs.TanimotoSimilarity(query_fp, rfp) for rfp in ref_fps)


async def main():
    actives_idx = build_actives_index()
    recall_idx = build_recall_index()

    # Existing K-177 result -- the Morgan-based rank of every far miss,
    # already computed and on disk. Re-derived here only for the 5 targets
    # in scope, not recomputed (reused as the "before" baseline).
    morgan_dist = json.loads((BASE / "miss_rank_distribution.json").read_text(encoding="utf-8"))
    morgan_by_target_compound = {
        (m["target"], m["compound"].upper()): m for m in morgan_dist["all_misses"]
    }

    log("Loading real B3DB decoy pool (shared across all 5 targets)...")
    decoys = load_b3db_decoys()
    log(f"{len(decoys)} real decoys")

    log("Pharmacophore-fingerprinting the shared decoy pool once...")
    t0 = time.perf_counter()
    decoy_rows = []  # (name, fp)
    for i, smi in enumerate(decoys):
        fp = pharm_fp(smi)
        if fp is not None:
            decoy_rows.append((f"DECOY_{i}", fp))
    log(f"{len(decoy_rows)}/{len(decoys)} decoys fingerprinted in "
        f"{time.perf_counter() - t0:.1f}s")

    results = []
    for target, chembl_id in _TEST_TARGETS.items():
        log(f"=== {target} ({chembl_id}) ===")
        ref_smiles = fetch_reference_smiles(chembl_id)
        log(f"  {len(ref_smiles)} live-fetched reference ligands")
        ref_fps = [fp for fp in (pharm_fp(s) for s in ref_smiles) if fp is not None]
        if not ref_fps:
            log("  no valid reference fingerprints -- skipping")
            continue

        actives_smiles = actives_idx.get(target, {})
        actual = recall_idx.get(target, {})
        missed_names = [m.upper() for m in actual.get("missed", [])]
        far_misses_here = [
            name for name in missed_names
            if (target, name) in morgan_by_target_compound
            and morgan_by_target_compound[(target, name)]["bucket"].startswith("10x+")
        ]
        if not far_misses_here:
            log("  no K-177 far misses recorded for this target -- skipping")
            continue

        # Full candidate pool: this target's actives + the shared decoy pool.
        active_rows = []
        for name, smi in actives_smiles.items():
            fp = pharm_fp(smi)
            if fp is not None:
                active_rows.append((name.upper(), fp))
        all_rows = active_rows + decoy_rows

        scored = sorted(
            ((max_pharm_similarity(fp, ref_fps), name) for name, fp in all_rows),
            reverse=True,
        )
        pharm_rank_by_name = {name: rank for rank, (_, name) in enumerate(scored, start=1)}

        for name in far_misses_here:
            morgan_row = morgan_by_target_compound[(target, name)]
            pharm_rank = pharm_rank_by_name.get(name)
            row = {
                "target": target,
                "compound": name,
                "n_sample": morgan_row["n_sample"],
                "morgan_rank": morgan_row["rank"],
                "morgan_ratio_to_n_sample": morgan_row["ratio_to_n_sample"],
                "pharm_rank": pharm_rank,
                "pharm_ratio_to_n_sample": (
                    round(pharm_rank / morgan_row["n_sample"], 2) if pharm_rank else None
                ),
                "improved": (
                    pharm_rank is not None and pharm_rank < morgan_row["rank"]
                ),
                "would_now_be_caught_at_n_sample": (
                    pharm_rank is not None and pharm_rank <= morgan_row["n_sample"]
                ),
            }
            results.append(row)
            log(f"    {name}: Morgan rank={morgan_row['rank']} "
                f"({morgan_row['ratio_to_n_sample']}x) -> "
                f"Pharm2D rank={pharm_rank} "
                f"({row['pharm_ratio_to_n_sample']}x) "
                f"{'CAUGHT' if row['would_now_be_caught_at_n_sample'] else ''}")

    n = len(results)
    n_improved = sum(1 for r in results if r["improved"])
    n_caught = sum(1 for r in results if r["would_now_be_caught_at_n_sample"])
    print(f"\n{'='*78}\nPHARMACOPHORE ALT-SIGNAL PROBE -- {n} far-miss compounds tested "
          f"({len(_TEST_TARGETS)} targets)\n{'='*78}")
    print(f"  Rank improved vs Morgan: {n_improved}/{n} ({round(100*n_improved/n, 1) if n else 0}%)")
    print(f"  Would now clear n_sample cutoff: {n_caught}/{n} "
          f"({round(100*n_caught/n, 1) if n else 0}%)")

    out_path = BASE / "pharmacophore_alt_signal_probe.json"
    out_path.write_text(json.dumps({
        "note": (
            "K-183 feasibility probe: Gobbi 2D pharmacophore fingerprint vs "
            "Morgan (2D Tanimoto, production signal) rank on the known K-177 "
            "far-miss compounds (rank >=10x n_sample) for the 5 targets with "
            "the most far misses. NOT a production change -- diagnostic only."
        ),
        "targets_tested": list(_TEST_TARGETS.keys()),
        "n_far_misses_tested": n,
        "n_rank_improved": n_improved,
        "n_now_caught_at_n_sample": n_caught,
        "rows": results,
    }, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
