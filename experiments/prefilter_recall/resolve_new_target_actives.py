"""Task 1 (autonomous plan, 26.08.2026): resolve real, canonical SMILES for
known FDA-approved inhibitors of BRAF and VEGFR2 via live PubChem (same
resolver api/utils/molecule_resolver.py already used in production, same
method the existing EGFR leak-free set's own docstring cites -- "not
hand-typed, to avoid transcription errors"), then confirm each is absent
from its own curated reference set (leak-free), exactly mirroring
tests/unit/test_target_reference_screening.py's EGFR methodology.
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.utils.molecule_resolver import resolve
from core.target_reference_screening import target_similarity_score

# Real, FDA-approved inhibitors -- well-documented in oncology literature,
# resolved live (not hand-typed) to avoid transcription error in complex
# kinase-inhibitor SMILES.
CANDIDATES = {
    "BRAF": ["Vemurafenib", "Dabrafenib", "Encorafenib"],
    "VEGFR2": ["Sunitinib", "Sorafenib", "Regorafenib", "Axitinib",
               "Pazopanib", "Cabozantinib", "Lenvatinib", "Nintedanib"],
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
            # 0.999+ similarity to itself would indicate an exact/near-exact
            # match already in the reference set -- a leak, not genuine
            # structural generalization (same threshold logic as the EGFR
            # module docstring's "confirmed ABSENT (0 exact matches)").
            print(f"  {name:<14} cid={info.cid} smiles={info.smiles[:50]}")
            print(f"    similarity_to_own_reference_set={sim['similarity'] if sim else None} "
                  f"leak_free={leak_free}")
            results[target][name] = {
                "cid": info.cid, "smiles": info.smiles,
                "similarity_to_reference": sim["similarity"] if sim else None,
                "leak_free": leak_free,
            }

    out = Path(__file__).parent / "new_target_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    asyncio.run(main())
