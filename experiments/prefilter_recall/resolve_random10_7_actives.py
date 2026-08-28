"""K-151..161 continuation, tenth random wave (28.08.2026): leak-free
check for mmp13/tbxa2r/mapk11/trpm8/ptk6/sigmar1/paics.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.target_reference_screening import target_similarity_score

KEY_BY_CHEMBL_ID = {
    "CHEMBL280": "mmp13", "CHEMBL2069": "tbxa2r", "CHEMBL3961": "mapk11",
    "CHEMBL1075319": "trpm8", "CHEMBL4601": "ptk6", "CHEMBL287": "sigmar1",
    "CHEMBL3972": "paics",
}


def main():
    sample = json.loads(
        (Path(__file__).parent / "random_sample10_10_targets.json").read_text(encoding="utf-8"))
    mol_meta = json.loads(
        (Path(__file__).parent / "_random10j_molecule_meta.json").read_text(encoding="utf-8"))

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

    out = Path(__file__).parent / "random10_7_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    main()
