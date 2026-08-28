"""K-151 (28.08.2026): leak-free check for the 15 successfully-built
random/systematic targets (ptger2/scn4a/ptgdr/ptafr/chrm1/akr1b1/
slc9a3/pklr/xpo1/ntrk3/ntrk2/f2/htr1b/map2k2/htr1a). Unlike the earlier
manual rounds (K-140/K-147/K-148/K-150), candidate SMILES come DIRECTLY
from ChEMBL's own /molecule endpoint (already fetched into
_random30_molecule_meta.json during the census) -- no PubChem name
lookup, no drug names typed from memory. Fully systematic end to end.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.target_reference_screening import target_similarity_score

KEY_BY_CHEMBL_ID = {
    "CHEMBL1881": "ptger2", "CHEMBL2072": "scn4a", "CHEMBL4427": "ptgdr",
    "CHEMBL250": "ptafr", "CHEMBL216": "chrm1", "CHEMBL1900": "akr1b1",
    "CHEMBL3273": "slc9a3", "CHEMBL1075126": "pklr", "CHEMBL5661": "xpo1",
    "CHEMBL5608": "ntrk3", "CHEMBL4898": "ntrk2", "CHEMBL204": "f2",
    "CHEMBL1898": "htr1b", "CHEMBL2964": "map2k2", "CHEMBL214": "htr1a",
}


def main():
    sample = json.loads(
        (Path(__file__).parent / "random_sample_30_targets.json").read_text(encoding="utf-8"))
    mol_meta = json.loads(
        (Path(__file__).parent / "_random30_molecule_meta.json").read_text(encoding="utf-8"))

    results = {}
    for chembl_id, key in KEY_BY_CHEMBL_ID.items():
        target_display = key.upper()
        cands = sample[chembl_id]["approved_molecule_ids"]
        print(f"[INFO] === {target_display} ({chembl_id}) ===")
        results[target_display] = {}
        for mid in cands:
            meta = mol_meta.get(mid, {})
            if meta.get("molecule_type") != "Small molecule" or not meta.get("canonical_smiles"):
                continue
            smiles = meta["canonical_smiles"]
            name = meta.get("pref_name") or mid
            sim = target_similarity_score(smiles, key)
            leak_free = sim is not None and sim["similarity"] < 0.999
            print(f"  {name:<30} cid={mid} smiles={smiles[:50]}")
            print(f"    similarity_to_own_reference_set={sim['similarity'] if sim else None} "
                  f"leak_free={leak_free}")
            results[target_display][name] = {
                "chembl_molecule_id": mid, "smiles": smiles,
                "similarity_to_reference": sim["similarity"] if sim else None,
                "leak_free": leak_free,
            }

    out = Path(__file__).parent / "random17_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    main()
