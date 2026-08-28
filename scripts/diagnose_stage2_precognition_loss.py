"""K-167: purely empirical, per-stage breakdown of WHERE the Target
Triage Dossier pipeline loses recall (partner, 28.08.2026: "будеммо
імперично тестувати кожен крок окремо, щоб розуміти де ми втрачаємо").

CODE-READ FINDING that motivates this script (api/routes/pharma_
discovery.py):
  Stage 2 (_fetch_and_rank_by_target_similarity, line ~298): ranks
    EVERY inserted compound by Tanimoto similarity to the target's
    reference set, keeps ONLY the top n_sample = floor(sqrt(real_total))
    -- everything past that rank is discarded here, before any later
    stage ever sees it.
  Stage 3 (_score_compound_library) / Stage 5 (top_k slice): re-ranks
    the already-narrowed n_sample compounds by a DIFFERENT score
    (Lipinski/ADMET/binding-affinity, not Tanimoto) and returns
    top_k_actual = min(top_k, len(sorted_pairs)). Every recall test in
    this session's K-151..166 cycle called run_discovery_pipeline with
    top_k = n_sample_expected + 5, i.e. top_k > n_sample -- so
    top_k_actual == n_sample == len(compounds) EVERY TIME: Stage 3/5
    only re-orders the Stage-2 survivors for display, it never drops
    any of them in our test setup.

HYPOTHESIS this script checks directly (not by proxy correlation, by
literally re-calling the real production function):
  A leak-free active compound is "caught" in the full pipeline test
  if and only if it survives Stage 2's Tanimoto top-sqrt(N) cut.
  Nothing downstream of Stage 2 changes the outcome in this harness.

Method: for every target that already has a REAL executed recall
result (caught/missed lists from run_discovery_pipeline, all 14 random
waves + Stage A), re-insert the exact same active+decoy library (same
B3DB pool, same order, same user/library convention as the original
test) and call _fetch_and_rank_by_target_similarity directly -- the
REAL Stage-2 function, not a reimplementation -- to see which actives
survive the cut. Compare that Stage-2-only prediction against the
already-recorded actual caught/missed from the full live pipeline run.
"""
import asyncio
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rdkit import Chem

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_recall_root_cause import RESOLVED_FILES, RECALL_FILES, load_json  # noqa: E402

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"
B3DB_TSV = Path(__file__).resolve().parent.parent / "data" / "b3db" / "B3DB_classification.tsv"
USER = "k167-stage2-diagnostic"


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
    """{target_upper: {name_upper: smiles}} for every leak-free active,
    across every resolved-actives file this session produced."""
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
    """{target_upper: recall_result_dict} for every target with a REAL
    executed live-pipeline result."""
    idx = {}
    for fn in RECALL_FILES:
        data = load_json(fn)
        if not data:
            continue
        for target, r in data.items():
            if isinstance(r, dict) and "caught" in r:
                idx[target.upper()] = r
    return idx


async def check_target(target, actives_smiles, decoys, parse_smiles, _RDDescriptors,
                        AsyncSessionLocal, engine, sql_text):
    from api.routes.pharma_discovery import _fetch_and_rank_by_target_similarity

    library = f"k167-{target.lower()}-pool"
    rows = list(actives_smiles.items()) + [(f"DECOY_{i}", smi) for i, smi in enumerate(decoys)]

    await engine.dispose()
    async with AsyncSessionLocal() as session:
        await session.execute(sql_text(
            "DELETE FROM compound_library WHERE user_id = :u AND library_id = :l"),
            {"u": USER, "l": library})
        await session.commit()

        n_inserted = 0
        for name, smi in rows:
            mol = Chem.MolFromSmiles(smi)
            if mol is None:
                continue
            d = parse_smiles(smi)
            if d.get("error"):
                continue
            tpsa = float(_RDDescriptors.TPSA(mol))
            await session.execute(sql_text("""
                INSERT INTO compound_library
                  (user_id, library_id, name, smiles, mw, logp, hbd, hba,
                   rotatable_bonds, tpsa, lipinski_pass)
                VALUES
                  (:user_id, :library_id, :name, :smiles, :mw, :logp, :hbd, :hba,
                   :rb, :tpsa, :lp)
            """), {
                "user_id": USER, "library_id": library, "name": name, "smiles": smi,
                "mw": d["mw"], "logp": d["logp"], "hbd": d["hbd"], "hba": d["hba"],
                "rb": d["rot_bonds"], "tpsa": tpsa, "lp": (d["mw"] or 0) <= 500,
            })
            n_inserted += 1
        await session.commit()
    await engine.dispose()

    # THE REAL Stage-2 function, called directly -- not reimplemented.
    real_total, compounds = await _fetch_and_rank_by_target_similarity(USER, library, target)
    survived_stage2 = {c["compound_id"].upper() for c in compounds}
    n_sample = max(1, int(real_total ** 0.5))

    return {
        "n_inserted": n_inserted,
        "real_total": real_total,
        "n_sample_stage2": n_sample,
        "survived_stage2": sorted(survived_stage2 & {n.upper() for n in actives_smiles}),
    }


async def main():
    from api.db.database import AsyncSessionLocal, engine
    from sqlalchemy import text as sql_text
    from api.utils.cheminformatics import parse_smiles
    from rdkit.Chem import Descriptors as _RDDescriptors

    actives_idx = build_actives_index()
    recall_idx = build_recall_index()
    print(f"[INFO] {len(actives_idx)} targets with leak-free actives, "
          f"{len(recall_idx)} targets with a real executed recall result")

    print("[INFO] Loading real B3DB decoy pool...")
    decoys = load_b3db_decoys()
    print(f"[INFO] {len(decoys)} real decoys")

    agree, disagree = 0, 0
    rows = []
    targets = sorted(set(actives_idx) & set(recall_idx))
    print(f"[INFO] {len(targets)} targets have BOTH actives and a real recall result -- checking each")

    for i, target in enumerate(targets, 1):
        actives_smiles = actives_idx[target]
        actual = recall_idx[target]
        actual_caught = {c.upper() for c in actual.get("caught", [])}
        actual_missed = {m.upper() for m in actual.get("missed", [])}
        if not actual_caught and not actual_missed:
            continue

        try:
            r = await check_target(target, actives_smiles, decoys, parse_smiles, _RDDescriptors,
                                    AsyncSessionLocal, engine, sql_text)
        except Exception as e:
            print(f"  [{i}/{len(targets)}] {target}: ERROR {e!r}")
            continue

        predicted_caught = set(r["survived_stage2"])
        match = predicted_caught == actual_caught
        agree += int(match)
        disagree += int(not match)
        status = "MATCH" if match else "MISMATCH"
        print(f"  [{i}/{len(targets)}] {target}: n_actives={len(actives_smiles)} "
              f"stage2_survivors={len(predicted_caught)} actual_caught={len(actual_caught)} "
              f"n_sample={r['n_sample_stage2']}/{r['real_total']} [{status}]")
        if not match:
            print(f"      predicted-only: {sorted(predicted_caught - actual_caught)}")
            print(f"      actual-only:    {sorted(actual_caught - predicted_caught)}")

        rows.append({
            "target": target,
            "n_actives": len(actives_smiles),
            "stage2_survivors": sorted(predicted_caught),
            "actual_caught": sorted(actual_caught),
            "actual_missed": sorted(actual_missed),
            "n_sample_stage2": r["n_sample_stage2"],
            "real_total": r["real_total"],
            "stage2_matches_actual": match,
        })

    print(f"\n{'='*78}\nSUMMARY: {agree}/{agree+disagree} targets where Stage-2-only "
          f"prediction EXACTLY matches the real live pipeline's caught set\n{'='*78}")

    out_path = BASE / "stage2_precognition_diagnostic.json"
    out_path.write_text(json.dumps({
        "hypothesis": "caught <=> survives Stage 2 Tanimoto top-sqrt(N) cut; nothing downstream drops a survivor",
        "n_targets_checked": agree + disagree,
        "n_exact_match": agree,
        "n_mismatch": disagree,
        "rows": rows,
    }, indent=2), encoding="utf-8")
    print(f"[INFO] Written {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
