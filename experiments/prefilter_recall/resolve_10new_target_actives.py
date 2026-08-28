"""Partner request (28.08.2026): expand real, live-verified recall from 15
tested targets (K-148) toward 30 curated -- 10 newly-curated, deliberately
non-kinase-heavy targets (AR, ESR1, BCL2, IDH1, IDH2, EZH2, TOP1, HDAC1,
DPP4, PTGS2/COX-2). Same methodology as K-140/K-147/K-148: resolve real,
FDA-approved inhibitors live via PubChem, confirm each is leak-free
(similarity_to_own_reference_set < 0.999).
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.utils.molecule_resolver import resolve
from core.target_reference_screening import target_similarity_score

CANDIDATES = {
    "AR": ["Enzalutamide", "Apalutamide", "Darolutamide", "Bicalutamide", "Flutamide", "Nilutamide"],
    "ESR1": ["Tamoxifen", "Fulvestrant", "Raloxifene", "Toremifene"],
    "BCL2": ["Venetoclax"],
    "IDH1": ["Ivosidenib", "Olutasidenib"],
    "IDH2": ["Enasidenib"],
    "EZH2": ["Tazemetostat"],
    "TOP1": ["Irinotecan", "Topotecan"],
    "HDAC1": ["Vorinostat", "Panobinostat", "Belinostat", "Romidepsin"],
    "DPP4": ["Sitagliptin", "Saxagliptin", "Vildagliptin", "Linagliptin", "Alogliptin"],
    "PTGS2": ["Celecoxib", "Rofecoxib", "Valdecoxib", "Etoricoxib"],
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
                  f"leak_free={leak_free} (None sim = target not yet curated)")
            results[target][name] = {
                "cid": info.cid, "smiles": info.smiles,
                "similarity_to_reference": sim["similarity"] if sim else None,
                "leak_free": leak_free,
            }

    out = Path(__file__).parent / "ten_new_target_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    asyncio.run(main())
