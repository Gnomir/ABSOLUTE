"""Partner request (28.08.2026): expand real, live-verified recall from 9
tested targets (K-147) toward 20 -- 9 newly-curated targets (FLT3, BTK,
RET, MAP2K1/MEK1, FGFR1, ROS1, KIT, PIK3CA, NTRK1; CDK4 attempted
separately, ChEMBL was unstable). Same methodology as K-140/K-147:
resolve real, FDA-approved inhibitors live via PubChem, confirm each is
leak-free (similarity_to_own_reference_set < 0.999).
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.utils.molecule_resolver import resolve
from core.target_reference_screening import target_similarity_score

CANDIDATES = {
    "FLT3": ["Midostaurin", "Gilteritinib", "Quizartinib"],
    "BTK": ["Ibrutinib", "Acalabrutinib", "Zanubrutinib"],
    "RET": ["Selpercatinib", "Pralsetinib"],
    "MAP2K1": ["Trametinib", "Cobimetinib", "Binimetinib", "Selumetinib"],
    "FGFR1": ["Erdafitinib", "Pemigatinib", "Futibatinib"],
    "ROS1": ["Entrectinib", "Crizotinib"],
    "KIT": ["Sunitinib", "Regorafenib", "Avapritinib", "Ripretinib"],
    "PIK3CA": ["Alpelisib", "Copanlisib", "Duvelisib"],
    "NTRK1": ["Larotrectinib", "Entrectinib"],
    "CDK4": ["Palbociclib", "Ribociclib", "Abemaciclib"],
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

    out = Path(__file__).parent / "twenty_target_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    asyncio.run(main())
