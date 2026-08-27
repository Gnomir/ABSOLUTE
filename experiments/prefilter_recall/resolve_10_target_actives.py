"""Partner request (28.08.2026): expand real, live-verified recall from 3
targets (K-138/139/140: EGFR, BRAF, VEGFR2) to 10 -- reusing the 5
already-curated-but-not-yet-tested targets (HER2, ABL1, JAK2, mTOR, PARP1)
plus 2 newly-added ones (ALK, MET; see scripts/build_target_reference_ligands.py).

Same methodology as resolve_new_target_actives.py: resolve real, FDA-approved
inhibitors live via PubChem (api/utils/molecule_resolver.py), confirm each is
leak-free (similarity_to_own_reference_set < 0.999) before treating it as a
genuine positive control.
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.utils.molecule_resolver import resolve
from core.target_reference_screening import target_similarity_score

CANDIDATES = {
    "HER2": ["Lapatinib", "Tucatinib", "Neratinib"],
    "ABL1": ["Imatinib", "Nilotinib", "Dasatinib", "Bosutinib", "Ponatinib"],
    "JAK2": ["Ruxolitinib", "Fedratinib", "Pacritinib"],
    "MTOR": ["Everolimus", "Temsirolimus", "Sirolimus"],
    "PARP1": ["Olaparib", "Rucaparib", "Niraparib", "Talazoparib"],
    "ALK": ["Crizotinib", "Ceritinib", "Alectinib", "Brigatinib", "Lorlatinib"],
    "MET": ["Capmatinib", "Tepotinib"],
}


async def main():
    results = {}
    for target, names in CANDIDATES.items():
        print(f"[INFO] === {target} ===")
        results[target] = {}
        for name in names:
            info = await resolve(name)
            if not info.ok:
                print(f"  {name}: RESOLUTION FAILED -- {info.error}")
                results[target][name] = {"error": info.error}
                continue
            sim = target_similarity_score(info.smiles, target)
            leak_free = sim is not None and sim["similarity"] < 0.999
            print(f"  {name:<14} cid={info.cid} smiles={info.smiles[:50]}")
            print(f"    similarity_to_own_reference_set={sim['similarity'] if sim else None} "
                  f"leak_free={leak_free}")
            results[target][name] = {
                "cid": info.cid, "smiles": info.smiles,
                "similarity_to_reference": sim["similarity"] if sim else None,
                "leak_free": leak_free,
            }

    out = Path(__file__).parent / "ten_target_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    asyncio.run(main())
