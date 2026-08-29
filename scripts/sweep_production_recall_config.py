"""K-169: Step 1 of the recall-improvement plan (partner, 28.08.2026:
"давай створи план, за яким ми вдосконалимо та організуємо
автоматизовану послугу, з мінімум кроків").

Two real, independent narrowing stages exist in the production
pipeline (api/routes/pharma_discovery.py):
  Stage 2 (_fetch_and_rank_by_target_similarity): keeps only the top
    n_sample = sqrt(real_total) * sample_multiplier by Tanimoto rank.
  Stage 5 (top_k slice in run_discovery_pipeline): re-ranks the Stage-2
    survivors by a target-BLIND Lipinski/Veber/binding-affinity score
    and keeps only top_k.

K-167's 111/111-match diagnostic used top_k > n_sample specifically to
isolate Stage 2 -- it does NOT represent what a default-configured
customer sees. DiscoveryRequest.top_k defaults to 10, not "n_sample+5".

This script measures the HONEST recall a default customer gets today
(top_k=10, multiplier=1.0), and sweeps top_k x sample_multiplier to
find the cheapest way to close the gap -- calling the REAL
run_discovery_pipeline end to end (not a Stage-2-only shortcut), reusing
already-downloaded actives/decoys, zero new ChEMBL calls.
"""
import asyncio
import csv
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rdkit import Chem

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_recall_root_cause import RESOLVED_FILES, RECALL_FILES, load_json  # noqa: E402

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"
B3DB_TSV = Path(__file__).resolve().parent.parent / "data" / "b3db" / "B3DB_classification.tsv"
USER = "k169-sweep-diagnostic"

CURATED_TARGETS = {
    "EGFR", "HER2", "BRAF", "ABL1", "JAK2", "VEGFR2", "MTOR", "PARP1",
    "ALK", "MET", "FLT3", "BTK", "RET", "MAP2K1", "FGFR1", "ROS1", "KIT",
    "PIK3CA", "NTRK1", "CDK4", "AR", "ESR1", "TOP1", "DPP4", "PTGS2",
}

# K-177 follow-up (29.08.2026): K-170's multiplier-alone sweep held top_k
# FIXED at 30 while raising sample_multiplier -- found ~0 improvement. But
# K-177's rank diagnostic (miss_rank_distribution.json) found 37.8% of
# missed actives sit within 1-4x n_sample of the cutoff, squarely in the
# range K-170 tested. Contradiction resolved by re-reading K-170's own
# mechanism: sample_multiplier only widens Stage 2's pool feeding INTO
# Stage 3 -- top_k=30 (Stage 3's OUTPUT slice) stayed fixed, so a newly-
# included near-miss active still has to out-rank hundreds of new
# competitors for the same 30 final slots. This grid raises top_k WITH
# the multiplier (top_k ~= n_sample, i.e. Stage 3 drops nobody, only
# re-ranks for display) to test whether that -- not the pool size alone
# -- was the missing half of the lever. Paired, not a cross-product:
# each (top_k, multiplier) pair is tested together, not all combinations.
# K-178 continued (29.08.2026): partner pushed back on settling for the
# top_k~=88 "reviewable shortlist" default -- correctly: this is a
# pre-screening stage feeding ADMET/VQE downstream, not a final synthesis
# list, so a bigger candidate pool is strictly more valuable there, not
# less. 8x->16x still gained +5.1pp with latency still under 3s. Pushing
# further to find where the curve actually plateaus (K-177's rank
# diagnostic put 43.6% of misses at 10x+ n_sample away from the ORIGINAL
# n_sample=88 -- but that bucket was relative to the OLD baseline; a much
# larger multiplier changes what counts as "reachable" too, so the real
# asymptote is still unmeasured).
GRID_PAIRS = [
    (1413, 16.0),   # previous best -- reference point
    (2825, 32.0),
    (4238, 48.0),
    (5651, 64.0),   # ~72% of a ~7800-compound library
]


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


def build_actives_index():
    idx = {}
    for fn in RESOLVED_FILES:
        data = load_json(fn)
        if not data:
            continue
        for target, compounds in data.items():
            tkey = target.upper()
            idx.setdefault(tkey, {})
            for name, info in compounds.items():
                if info.get("leak_free") and info.get("smiles"):
                    idx[tkey][name.upper()] = info["smiles"]
    return idx


def build_recall_index():
    idx = {}
    for fn in RECALL_FILES:
        data = load_json(fn)
        if not data:
            continue
        for target, r in data.items():
            if isinstance(r, dict) and "caught" in r:
                idx[target.upper()] = r
    return idx


async def insert_library_once(target, actives_smiles, decoys, parse_smiles, _RDDescriptors,
                               AsyncSessionLocal, engine, sql_text):
    """K-169 fix: the original version of this script re-inserted the same
    ~7800-row library from scratch for EVERY (top_k, multiplier) grid cell --
    9x more DB work than necessary, since decoys+actives don't change across
    the grid, only the pipeline call parameters do. Insert ONCE per target
    here; run_one() below reuses this same library across all grid cells.
    Also switched from one execute() per row (thousands of awaited round
    trips) to a single batched execute() with a list of param dicts."""
    library = f"k169-{target.lower()}-pool"
    rows = list(actives_smiles.items()) + [(f"DECOY_{i}", smi) for i, smi in enumerate(decoys)]

    params = []
    for name, smi in rows:
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        d = parse_smiles(smi)
        if d.get("error"):
            continue
        tpsa = float(_RDDescriptors.TPSA(mol))
        params.append({
            "user_id": USER, "library_id": library, "name": name, "smiles": smi,
            "mw": d["mw"], "logp": d["logp"], "hbd": d["hbd"], "hba": d["hba"],
            "rb": d["rot_bonds"], "tpsa": tpsa, "lp": (d["mw"] or 0) <= 500,
        })

    await engine.dispose()
    async with AsyncSessionLocal() as session:
        await session.execute(sql_text(
            "DELETE FROM compound_library WHERE user_id = :u AND library_id = :l"),
            {"u": USER, "l": library})
        await session.execute(sql_text("""
            INSERT INTO compound_library
              (user_id, library_id, name, smiles, mw, logp, hbd, hba,
               rotatable_bonds, tpsa, lipinski_pass)
            VALUES
              (:user_id, :library_id, :name, :smiles, :mw, :logp, :hbd, :hba,
               :rb, :tpsa, :lp)
        """), params)  # single batched execute -- one round trip, not len(params)
        await session.commit()
    await engine.dispose()
    return library, len(params)


async def run_one(target, library, actives_smiles, top_k, multiplier):
    import api.routes.pharma_discovery as pd_mod
    real_fn = pd_mod._fetch_and_rank_by_target_similarity

    async def _patched(user_id, library_id, target_, sample_multiplier=1.0):
        return await real_fn(user_id, library_id, target_, sample_multiplier=multiplier)

    t0 = time.perf_counter()
    with patch.object(pd_mod, "_fetch_and_rank_by_target_similarity", _patched):
        result = await pd_mod.run_discovery_pipeline(
            target=target, n_compounds=999_999_999, qubits=512, certify=False,
            system_id=f"k169-{target.lower()}", top_k=top_k,
            user_id=USER, library_id=library,
        )
    elapsed_ms = (time.perf_counter() - t0) * 1000

    lead_names = {lc["compound_id"].upper() for lc in result.lead_compounds}
    caught = set(actives_smiles.keys()) & lead_names
    return len(caught), len(actives_smiles), elapsed_ms


async def main():
    from api.db.database import AsyncSessionLocal, engine
    from sqlalchemy import text as sql_text
    from api.utils.cheminformatics import parse_smiles
    from rdkit.Chem import Descriptors as _RDDescriptors

    actives_idx = build_actives_index()
    recall_idx = build_recall_index()
    all_targets = sorted(set(actives_idx) & set(recall_idx))

    # K-177 follow-up (joint top_k x multiplier sweep, 29.08.2026): 4 paired
    # cells, run against the FULL 111-target set -- same rigor as K-169's
    # before/after measurement, not the 15-random subsample used for the
    # original 9-cell (3x3) grid exploration.
    targets = sorted(all_targets)
    curated_present = [t for t in targets if t in CURATED_TARGETS]
    print(f"[INFO] {len(all_targets)} targets available; sweeping the full set "
          f"({len(curated_present)} curated + {len(targets) - len(curated_present)} random)",
          flush=True)

    print("[INFO] Loading real B3DB decoy pool...", flush=True)
    decoys = load_b3db_decoys()
    print(f"[INFO] {len(decoys)} real decoys", flush=True)

    grid_keys = [f"top_k={tk},mult={m}" for tk, m in GRID_PAIRS]
    accum = {k: {"curated_hits": 0, "curated_n": 0, "random_hits": 0, "random_n": 0, "total_ms": 0.0}
             for k in grid_keys}

    for i, target in enumerate(targets, 1):
        actives_smiles = actives_idx[target]
        t_ins0 = time.perf_counter()
        try:
            library, n_inserted = await insert_library_once(
                target, actives_smiles, decoys, parse_smiles, _RDDescriptors,
                AsyncSessionLocal, engine, sql_text)
        except Exception as e:
            print(f"[{i}/{len(targets)}] {target}: INSERT ERROR {e!r}", flush=True)
            continue
        ins_ms = (time.perf_counter() - t_ins0) * 1000
        print(f"[{i}/{len(targets)}] {target}: inserted {n_inserted} compounds in {ins_ms:.0f}ms, "
              f"running {len(grid_keys)} grid cells...", flush=True)

        for top_k, multiplier in GRID_PAIRS:
            key = f"top_k={top_k},mult={multiplier}"
            try:
                hits, n, ms = await run_one(target, library, actives_smiles, top_k, multiplier)
            except Exception as e:
                print(f"    {key}: ERROR {e!r}", flush=True)
                continue
            a = accum[key]
            a["total_ms"] += ms
            if target in CURATED_TARGETS:
                a["curated_hits"] += hits
                a["curated_n"] += n
            else:
                a["random_hits"] += hits
                a["random_n"] += n

    grid_results = {}
    for key, a in accum.items():
        combined_hits = a["curated_hits"] + a["random_hits"]
        combined_n = a["curated_n"] + a["random_n"]
        top_k_str, mult_str = key.replace("top_k=", "").replace("mult=", "").split(",")
        row = {
            "top_k": int(top_k_str), "sample_multiplier": float(mult_str),
            "curated_recall_pct": round(a["curated_hits"] / a["curated_n"] * 100, 1) if a["curated_n"] else None,
            "random_recall_pct": round(a["random_hits"] / a["random_n"] * 100, 1) if a["random_n"] else None,
            "combined_recall_pct": round(combined_hits / combined_n * 100, 1) if combined_n else None,
            "combined_hits": combined_hits, "combined_n": combined_n,
            "avg_pipeline_ms": round(a["total_ms"] / len(targets), 1),
        }
        grid_results[key] = row
        print(f"{key}: curated={row['curated_recall_pct']}% random={row['random_recall_pct']}% "
              f"combined={row['combined_recall_pct']}% avg_ms={row['avg_pipeline_ms']}", flush=True)

    print(f"\n{'='*100}\nSUMMARY TABLE\n{'='*100}")
    print(f"{'top_k':>6} {'mult':>5} {'curated%':>9} {'random%':>8} {'combined%':>10} {'avg_ms':>8}")
    for key, row in grid_results.items():
        print(f"{row['top_k']:>6} {row['sample_multiplier']:>5} {row['curated_recall_pct']:>9} "
              f"{row['random_recall_pct']:>8} {row['combined_recall_pct']:>10} {row['avg_pipeline_ms']:>8}")

    out_path = BASE / "joint_topk_multiplier_sweep_32to64x.json"
    out_path.write_text(json.dumps({
        "note": "K-178 continued: pushes the joint top_k/multiplier sweep past 16x "
                "(82.2% combined) to 32x/48x/64x to find the true asymptote before "
                "finalizing a production default, per partner pushback that the "
                "88-candidate 'reviewable shortlist' default undersold what's achievable "
                "for a pre-screening stage that feeds ADMET/VQE downstream.",
        "grid": grid_results,
    }, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
