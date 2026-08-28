"""K-151 continuation (28.08.2026): leak-free check for the 7 second-wave
random/systematic targets (smo/slc29a1/rarg/cpt1b/pde10a/lck/avpr2).
Candidate SMILES sourced directly from ChEMBL /molecule, same as the
first random wave -- no memory/PubChem name lookup.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.target_reference_screening import target_similarity_score

KEY_BY_CHEMBL_ID = {
    "CHEMBL5971": "smo", "CHEMBL1997": "slc29a1", "CHEMBL2003": "rarg",
    "CHEMBL2216739": "cpt1b", "CHEMBL4409": "pde10a", "CHEMBL258": "lck",
    "CHEMBL1790": "avpr2",
}


def main():
    sample = json.loads(
        (Path(__file__).parent / "random_sample2_10_targets.json").read_text(encoding="utf-8"))
    mol_meta = json.loads(
        (Path(__file__).parent / "_random10b_molecule_meta.json").read_text(encoding="utf-8"))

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

    out = Path(__file__).parent / "random2_7_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    main()
