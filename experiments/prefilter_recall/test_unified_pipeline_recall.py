"""K-138 follow-up: does the UNIFIED run_discovery_pipeline() (fast
O(1)/Precognition sampling + target-aware Tanimoto ranking, wired together
in api/routes/pharma_discovery.py, 26.08.2026) preserve the 100% recall@88
the standalone target_reference_screening.py scorer showed in isolation?

Same setup as K-138's test_egfr_recall.py: 5 real leak-free EGFR inhibitors
seeded into the real 7805-compound B3DB pool -- but this time inserted into
compound_library and screened via the REAL production pipeline
(run_discovery_pipeline with target="EGFR", user_id set), not a standalone
scoring script. This is the live-endpoint-level check WORK_DISCIPLINE.md's
four-level readiness table calls for -- core logic alone isn't "done".

Uses the dev SQLite fallback DB (api.db.database.AsyncSessionLocal) exactly
like tests/unit/test_pharma_discovery.py's TestRealLibraryMode fixture.
"""
import asyncio
import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from rdkit import Chem

B3DB_TSV = Path(__file__).resolve().parents[2] / "data" / "b3db" / "B3DB_classification.tsv"

EGFR_INHIBITORS_LEAK_FREE = {
    "Vandetanib":  "CN1CCC(CC1)COC2=C(C=C3C(=C2)N=CN=C3NC4=C(C=C(C=C4)Br)F)OC",
    "Icotinib":    "C#CC1=CC(=CC=C1)NC2=NC=NC3=CC4=C(C=C32)OCCOCCOCCO4",
    "Dacomitinib": "COC1=C(C=C2C(=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl)NC(=O)/C=C/CN4CCCCC4",
    "Brigatinib":  "CN1CCN(CC1)C2CCN(CC2)C3=CC(=C(C=C3)NC4=NC=C(C(=N4)NC5=CC=CC=C5P(=O)(C)C)Cl)OC",
    "Olmutinib":   "CN1CCN(CC1)C2=CC=C(C=C2)NC3=NC4=C(C(=N3)OC5=CC=CC(=C5)NC(=O)C=C)SC=C4",
}

USER = "k138-unified-pipeline-test"
LIBRARY = "k138-egfr-decoy-pool"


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


async def main():
    from api.db.database import AsyncSessionLocal, engine
    from sqlalchemy import text as sql_text
    from api.utils.cheminformatics import parse_smiles  # same function pharma_library.py's real upload path uses
    from rdkit.Chem import Descriptors as _RDDescriptors

    await engine.dispose()

    print("[INFO] Loading real B3DB decoy pool...")
    decoys = load_b3db_decoys()
    print(f"[INFO] {len(decoys)} real decoys + {len(EGFR_INHIBITORS_LEAK_FREE)} real leak-free actives")

    rows = list(EGFR_INHIBITORS_LEAK_FREE.items()) + [
        (f"DECOY_{i}", smi) for i, smi in enumerate(decoys)
    ]

    async with AsyncSessionLocal() as session:
        await session.execute(sql_text(
            "DELETE FROM compound_library WHERE user_id = :u"), {"u": USER})
        await session.commit()

        t0 = time.perf_counter()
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
                "user_id": USER, "library_id": LIBRARY, "name": name, "smiles": smi,
                "mw": d["mw"], "logp": d["logp"], "hbd": d["hbd"], "hba": d["hba"],
                "rb": d["rot_bonds"], "tpsa": tpsa, "lp": (d["mw"] or 0) <= 500,
            })
            n_inserted += 1
        await session.commit()
    await engine.dispose()
    print(f"[INFO] Inserted {n_inserted} real compounds in {time.perf_counter()-t0:.1f}s")

    from api.routes.pharma_discovery import run_discovery_pipeline

    # top_k must cover the WHOLE Precognition sample (n_sample ~ sqrt(n_total)),
    # not just a small leaderboard slice -- Stage 3 re-ranks the sample with
    # the target-BLIND generic score before Stage 5 truncates to top_k, so a
    # small top_k could silently re-lose an active Stage 2 correctly kept.
    # K-127's own claim was "the whole ~88-compound sample goes to Vina", so
    # top_k=n_sample is the honest, matching scope for this check.
    import math as _math
    n_sample_expected = max(1, int(_math.isqrt(n_inserted)))
    t0 = time.perf_counter()
    result = await run_discovery_pipeline(
        target="EGFR", n_compounds=999_999_999, qubits=512, certify=False,
        system_id="k138-unified-test", top_k=n_sample_expected + 5,
        user_id=USER, library_id=LIBRARY,
    )
    elapsed = time.perf_counter() - t0

    print()
    print("=" * 78)
    print("LIVE production pipeline result (run_discovery_pipeline, target=EGFR)")
    print("=" * 78)
    print(f"  data_source          : {result.data_source}")
    print(f"  precognition_method  : {result.precognition_method}")
    print(f"  n_screened           : {result.n_screened}")
    print(f"  n_precognition (√N)  : {result.n_precognition}")
    print(f"  wall time            : {elapsed*1000:.1f}ms")

    lead_names = {lc["compound_id"] for lc in result.lead_compounds}
    active_names = set(EGFR_INHIBITORS_LEAK_FREE.keys())
    caught = active_names & lead_names
    print()
    print(f"  Real EGFR actives requested in top_k={n_sample_expected + 5} "
          f"(n_sample={result.n_precognition}): {len(caught)}/{len(active_names)}")
    print(f"  Caught: {sorted(caught)}")
    print(f"  Missed: {sorted(active_names - caught)}")

    assert result.precognition_method == "target_aware_tanimoto_ranked", (
        f"expected target-aware ranking, got {result.precognition_method}")
    assert result.data_source == "real_compound_library"
    print()
    if caught == active_names:
        print("[PASS] Unified pipeline preserves 100% recall on the live production code path.")
    else:
        print(f"[FAIL] Unified pipeline LOST {len(active_names)-len(caught)} real actives "
              f"that the standalone scorer (K-138) caught.")


if __name__ == "__main__":
    asyncio.run(main())
