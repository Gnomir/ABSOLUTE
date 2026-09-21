"""K-380 (22.09.2026): decisive full-pool recall-at-n_sample test of a
Morgan+Pharm2D RANK-FUSION signal, on the two targets with a real, still-
open genuine-structural-novelty blind spot (VEGFR2/Nintedanib, AR/
Apalutamide+Darolutamide -- K-376's "deepening" check, confirmed NOT
explained by the EC50 reference-set fix).

Why rank-fusion, not max(score) (K-184's approach, which made things
WORSE: 28.1% improved vs K-183's isolated 50.0%): raw Tanimoto scores
from Morgan (exact-substructure) and Pharm2D (pharmacophore-pattern)
fingerprints are on different, non-comparable scales -- max() lets
whichever axis a decoy happens to score high on dominate, inflating decoy
competition. Ranks (this compound's position among the full pool, sorted
by that axis's own similarity) ARE comparable across fingerprint types.
fusion_rank = 0.5*morgan_rank + 0.5*pharm_rank, pool re-sorted by
fusion_rank ascending (lower = better) -- a real, established rank-fusion
(Borda-count-style) technique, not reinvented.

Why NOT K-183's original 5 targets (DAT/ACHE/CHRM1/OPRM1/CFTR): CFTR's
K-183/184 "positive" result predates K-376 (its reference set was 15
IC50/Ki-only ligands then; now 150 EC50-inclusive ligands, and Ivacaftor
already scores 1.0 on plain Morgan -- CFTR is no longer evidence for this
signal, it was rescued by an unrelated fix). DAT/OPRM1 are also
controlled-substance-class reference targets (K-183's own addendum) --
avoided here to keep this probe's evidence base clean of that caveat.

Why NOT the full 111-target census: explicitly declined this pass
(partner, 22.09.2026) -- same scope discipline as K-376/K-378's own
"not redone this session" limitations sections. A positive Δrecall here
justifies that larger re-run later; a negative one closes this line the
same way K-184 closed the 5-target max-ensemble line, without spending
the 111-target cost first.

Reuses, does not reimplement: build_actives_index/build_recall_index/
load_b3db_decoys (diagnose_stage2_precognition_loss.py, K-167),
fetch_reference_smiles/pharm_fp pattern (probe_pharmacophore_alt_signal.py,
K-183), core/target_reference_screening.py's own _morgan_fp convention for
the Morgan side. Writes to a new, isolated experiments/ file -- does not
touch core/target_reference_screening.py or any production code
(feedback_isolate_before_touching_shared_code).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator
from rdkit.Chem.Pharm2D import Gobbi_Pharm2D, Generate

from build_target_reference_ligands import (  # noqa: E402
    fetch_potent_activities, canonical_smiles, _POTENCY_THRESHOLD_NM, _MAX_REFS_PER_TARGET,
)
from diagnose_stage2_precognition_loss import (  # noqa: E402
    build_actives_index, build_recall_index, load_b3db_decoys,
)

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"
_PHARM_FACTORY = Gobbi_Pharm2D.factory
_MORGAN_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)

# VEGFR2 (Nintedanib far miss, K-376's own live-confirmed unresolved case)
# and AR (Apalutamide/Darolutamide, same K-376 finding) -- NOT K-183's
# original 5 (CFTR since-fixed by K-376; DAT/OPRM1 controlled-substance
# caveat, see module docstring).
_TEST_TARGETS = {
    "VEGFR2": "CHEMBL279",
    "AR": "CHEMBL1871",
}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fetch_reference_smiles(target_id: str) -> list:
    """Identical filter/canonicalize logic to build_target_reference_ligands.py
    (and K-183's own fetch_reference_smiles) -- SMILES, not fingerprints,
    since the production joblib never stores the underlying SMILES."""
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


def morgan_fp(smi: str):
    mol = Chem.MolFromSmiles(smi)
    return _MORGAN_GEN.GetFingerprint(mol) if mol is not None else None


def pharm_fp(smi: str):
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None
    try:
        return Generate.Gen2DFingerprint(mol, _PHARM_FACTORY)
    except Exception:
        return None


def full_pool_ranks(all_rows, ref_morgan_fps, ref_pharm_fps):
    """all_rows: list of (name, morgan_fp, pharm_fp). Returns
    {name: (morgan_rank, pharm_rank, fusion_rank)}, 1-indexed, best=1,
    computed by three SEPARATE full-pool sorts (Morgan-only, Pharm2D-only,
    and 0.5*morgan_rank+0.5*pharm_rank re-sorted) -- not a single combined
    score, per this probe's own rank-fusion rationale."""
    morgan_scored = sorted(
        ((max(DataStructs.BulkTanimotoSimilarity(mfp, ref_morgan_fps)) if mfp else 0.0, name)
         for name, mfp, _ in all_rows),
        reverse=True,
    )
    morgan_rank = {name: r for r, (_, name) in enumerate(morgan_scored, start=1)}

    pharm_scored = sorted(
        ((max(DataStructs.BulkTanimotoSimilarity(pfp, ref_pharm_fps)) if pfp else 0.0, name)
         for name, _, pfp in all_rows),
        reverse=True,
    )
    pharm_rank = {name: r for r, (_, name) in enumerate(pharm_scored, start=1)}

    fusion_scored = sorted(
        ((0.5 * morgan_rank[name] + 0.5 * pharm_rank[name], name) for name, _, _ in all_rows),
    )
    fusion_rank = {name: r for r, (_, name) in enumerate(fusion_scored, start=1)}

    return morgan_rank, pharm_rank, fusion_rank


def main():
    actives_idx = build_actives_index()
    recall_idx = build_recall_index()

    morgan_dist = json.loads((BASE / "miss_rank_distribution.json").read_text(encoding="utf-8"))
    known_by_target_compound = {
        (m["target"], m["compound"].upper()): m for m in morgan_dist["all_misses"]
    }

    log("Loading real B3DB decoy pool (shared across both targets, same file K-183/K-167 use)...")
    decoys = load_b3db_decoys()
    log(f"{len(decoys)} real decoys")

    log("Fingerprinting the shared decoy pool once (Morgan + Pharm2D)...")
    t0 = time.perf_counter()
    decoy_rows = []
    for i, smi in enumerate(decoys):
        mfp = morgan_fp(smi)
        pfp = pharm_fp(smi)
        if mfp is not None and pfp is not None:
            decoy_rows.append((f"DECOY_{i}", mfp, pfp))
    log(f"{len(decoy_rows)}/{len(decoys)} decoys fingerprinted in {time.perf_counter()-t0:.1f}s")

    all_results = []
    confound_summary = {}

    for target, chembl_id in _TEST_TARGETS.items():
        log(f"=== {target} ({chembl_id}) ===")
        ref_smiles = fetch_reference_smiles(chembl_id)
        log(f"  {len(ref_smiles)} live-fetched reference ligands")
        ref_morgan_fps = [fp for fp in (morgan_fp(s) for s in ref_smiles) if fp is not None]
        ref_pharm_fps = [fp for fp in (pharm_fp(s) for s in ref_smiles) if fp is not None]

        actives_smiles = actives_idx.get(target, {})
        active_rows = []
        for name, smi in actives_smiles.items():
            mfp, pfp = morgan_fp(smi), pharm_fp(smi)
            if mfp is not None and pfp is not None:
                active_rows.append((name.upper(), mfp, pfp))
        all_rows = active_rows + decoy_rows
        log(f"  full pool: {len(active_rows)} actives + {len(decoy_rows)} decoys = {len(all_rows)}")

        log("  computing full-pool Morgan / Pharm2D / fusion ranks...")
        morgan_rank, pharm_rank, fusion_rank = full_pool_ranks(all_rows, ref_morgan_fps, ref_pharm_fps)

        known_here = {name: v for (t, name), v in known_by_target_compound.items() if t == target}
        n_sample = next(iter(known_here.values()))["n_sample"] if known_here else None

        for name, v in known_here.items():
            mr, pr, fr = morgan_rank.get(name), pharm_rank.get(name), fusion_rank.get(name)
            row = {
                "target": target, "compound": name, "n_sample": n_sample,
                "morgan_rank_k177_baseline": v["rank"],
                "morgan_rank_this_run": mr,
                "pharm_rank_this_run": pr,
                "fusion_rank": fr,
                "fusion_ratio_to_n_sample": round(fr / n_sample, 2) if fr and n_sample else None,
                "improved_vs_morgan": fr is not None and mr is not None and fr < mr,
                "now_caught_at_n_sample": fr is not None and n_sample is not None and fr <= n_sample,
            }
            all_results.append(row)
            log(f"    {name}: Morgan rank={mr} -> fusion rank={fr} "
                f"({row['fusion_ratio_to_n_sample']}x n_sample={n_sample}) "
                f"{'CAUGHT' if row['now_caught_at_n_sample'] else ''}")

        # Confound check: does rank-fusion let MORE decoys into the
        # n_sample shortlist too (diluting/negating any real benefit)?
        if n_sample:
            decoy_names = {name for name, _, _ in decoy_rows}
            n_decoys_in_morgan_top = sum(1 for name in decoy_names if morgan_rank.get(name, 10**9) <= n_sample)
            n_decoys_in_fusion_top = sum(1 for name in decoy_names if fusion_rank.get(name, 10**9) <= n_sample)
            confound_summary[target] = {
                "n_sample": n_sample,
                "n_decoys_in_morgan_top_n_sample": n_decoys_in_morgan_top,
                "n_decoys_in_fusion_top_n_sample": n_decoys_in_fusion_top,
                "decoy_confound_delta": n_decoys_in_fusion_top - n_decoys_in_morgan_top,
            }
            log(f"  confound check: decoys in top-{n_sample} -- Morgan={n_decoys_in_morgan_top}, "
                f"fusion={n_decoys_in_fusion_top} (delta={confound_summary[target]['decoy_confound_delta']:+d})")

    n = len(all_results)
    n_improved = sum(1 for r in all_results if r["improved_vs_morgan"])
    n_caught = sum(1 for r in all_results if r["now_caught_at_n_sample"])
    print(f"\n{'='*78}\nRANK-FUSION ALT-SIGNAL PROBE (K-380) -- {n} known compounds, "
          f"{len(_TEST_TARGETS)} targets\n{'='*78}")
    print(f"  Rank improved vs Morgan-only: {n_improved}/{n}")
    print(f"  Now clears n_sample cutoff: {n_caught}/{n}")
    print(f"  Confound (decoys pulled into shortlist by fusion, not by real relevance):")
    for t, c in confound_summary.items():
        print(f"    {t}: {c['decoy_confound_delta']:+d} decoys (Morgan={c['n_decoys_in_morgan_top_n_sample']} -> fusion={c['n_decoys_in_fusion_top_n_sample']})")

    out_path = BASE / "rank_fusion_alt_signal_probe.json"
    out_path.write_text(json.dumps({
        "note": (
            "K-380: decisive full-pool recall-at-n_sample test of "
            "0.5*morgan_rank+0.5*pharm_rank fusion on VEGFR2/AR's real, "
            "K-376-confirmed genuine-structural-novelty blind spot. NOT a "
            "production change -- diagnostic only."
        ),
        "targets_tested": list(_TEST_TARGETS.keys()),
        "n_compounds_tested": n,
        "n_rank_improved": n_improved,
        "n_now_caught_at_n_sample": n_caught,
        "confound_summary": confound_summary,
        "rows": all_results,
    }, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")


if __name__ == "__main__":
    main()
