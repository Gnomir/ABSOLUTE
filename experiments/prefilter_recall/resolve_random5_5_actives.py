"""K-151/152/153 continuation, fifth random wave (28.08.2026): leak-free
check for cyp17a1/rock2/ryr1/keap1/slc10a2.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.target_reference_screening import target_similarity_score

KEY_BY_CHEMBL_ID = {
    "CHEMBL3522": "cyp17a1", "CHEMBL2973": "rock2", "CHEMBL1846": "ryr1",
    "CHEMBL2069156": "keap1", "CHEMBL2778": "slc10a2",
}


def main():
    sample = json.loads(
        (Path(__file__).parent / "random_sample5_10_targets.json").read_text(encoding="utf-8"))
    mol_meta = json.loads(
        (Path(__file__).parent / "_random10e_molecule_meta.json").read_text(encoding="utf-8"))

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

    out = Path(__file__).parent / "random5_5_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    main()
