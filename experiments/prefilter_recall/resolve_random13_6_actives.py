"""K-151..164 continuation, thirteenth random wave (28.08.2026): leak-free
check for htr3a/dnmt1/rxra/cgrpr1/agtr1/drd1. (cyp11a1/ryr3/slc12a1 had
zero usable ChEMBL IC50/Ki records -- confirmed real data sparsity, same
pattern as dio1/pah/slc12a3/ddc in prior waves -- excluded, no reference
ligand set built.)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.target_reference_screening import target_similarity_score

KEY_BY_CHEMBL_ID = {
    "CHEMBL1899": "htr3a", "CHEMBL1993": "dnmt1", "CHEMBL2061": "rxra",
    "CHEMBL3798": "cgrpr1", "CHEMBL227": "agtr1", "CHEMBL2056": "drd1",
}


def main():
    sample = json.loads(
        (Path(__file__).parent / "random_sample13_10_targets.json").read_text(encoding="utf-8"))
    mol_meta = json.loads(
        (Path(__file__).parent / "_random10m_molecule_meta.json").read_text(encoding="utf-8"))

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

    out = Path(__file__).parent / "random13_6_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    main()
