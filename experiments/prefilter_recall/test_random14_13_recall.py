"""K-151..165 continuation, fourteenth random wave (28.08.2026): live
pipeline recall test on PARP2, TACR3, PDGFRB, IRAK1, ADRA1D, PPARD,
S1PR5, ITK, OPRM1, TXNRD1, CHRM4, CYP11B2, GHSR.
(COMT and ADA resolved 0 leak-free actives -- every one of their
approved drugs IS a reference ligand itself -- excluded, same
convention as every prior 0-leak-free target.)
"""
import asyncio
import csv
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from rdkit import Chem

B3DB_TSV = Path(__file__).resolve().parents[2] / "data" / "b3db" / "B3DB_classification.tsv"
RESOLVED = json.loads(
    (Path(__file__).parent / "random14_15_actives_resolved.json").read_text(encoding="utf-8"))

USER = "k151-random14-test"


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


async def run_for_target(target, decoys, parse_smiles, _RDDescriptors, AsyncSessionLocal, engine, sql_text):
    from api.routes.pharma_discovery import run_discovery_pipeline

    actives = {name: info["smiles"] for name, info in RESOLVED[target].items()
               if info.get("leak_free")}
    print(f"\n{'='*78}\n{target} -- {len(actives)} leak-free real actives\n{'='*78}")
    if not actives:
        print(f"[SKIP] no leak-free actives for {target}")
        return None

    library = f"k151n-{target.lower()}-pool"
    rows = list(actives.items()) + [(f"DECOY_{i}", smi) for i, smi in enumerate(decoys)]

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

    n_sample_expected = max(1, int(math.isqrt(n_inserted)))
    t0 = time.perf_counter()
    result = await run_discovery_pipeline(
        target=target, n_compounds=999_999_999, qubits=512, certify=False,
        system_id=f"k151n-{target.lower()}", top_k=n_sample_expected + 5,
        user_id=USER, library_id=library,
    )
    elapsed = time.perf_counter() - t0

    lead_names = {lc["compound_id"] for lc in result.lead_compounds}
    caught = set(actives.keys()) & lead_names
    print(f"  n_inserted={n_inserted} precognition_method={result.precognition_method} "
          f"n_precognition={result.n_precognition} elapsed={elapsed*1000:.0f}ms")
    print(f"  recall: {len(caught)}/{len(actives)}  caught={sorted(caught)} "
          f"missed={sorted(set(actives.keys())-caught)}")

    return {
        "target": target, "n_actives": len(actives), "n_inserted": n_inserted,
        "precognition_method": result.precognition_method,
        "n_precognition": result.n_precognition,
        "elapsed_ms": elapsed * 1000,
        "recall_hits": len(caught), "recall_pct": len(caught) / len(actives) * 100,
        "caught": sorted(caught), "missed": sorted(set(actives.keys()) - caught),
    }


async def main():
    from api.db.database import AsyncSessionLocal, engine
    from sqlalchemy import text as sql_text
    from api.utils.cheminformatics import parse_smiles
    from rdkit.Chem import Descriptors as _RDDescriptors

    print("[INFO] Loading real B3DB decoy pool (shared across targets)...")
    decoys = load_b3db_decoys()
    print(f"[INFO] {len(decoys)} real decoys")

    results = {}
    for target in ("PARP2", "TACR3", "PDGFRB", "IRAK1", "ADRA1D", "PPARD",
                    "S1PR5", "ITK", "OPRM1", "TXNRD1", "CHRM4", "CYP11B2", "GHSR"):
        r = await run_for_target(target, decoys, parse_smiles, _RDDescriptors,
                                  AsyncSessionLocal, engine, sql_text)
        if r:
            results[target] = r

    out = Path(__file__).parent / "random14_13_recall_result.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n{'='*78}\nSUMMARY (13 testable fourteenth-wave targets)\n{'='*78}")
    for t, r in results.items():
        print(f"  {t:<10} {r['recall_hits']}/{r['n_actives']} = {r['recall_pct']:.1f}%")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    asyncio.run(main())
