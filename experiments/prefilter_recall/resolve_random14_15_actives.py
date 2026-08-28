"""K-151..165 continuation, fourteenth random wave (28.08.2026): leak-free
check for parp2/tacr3/pdgfrb/irak1/adra1d/ppard/s1pr5/itk/oprm1/txnrd1/
chrm4/comt/cyp11b2/ghsr/ada.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from core.target_reference_screening import target_similarity_score

KEY_BY_CHEMBL_ID = {
    "CHEMBL5366": "parp2", "CHEMBL4429": "tacr3", "CHEMBL1913": "pdgfrb",
    "CHEMBL3357": "irak1", "CHEMBL223": "adra1d", "CHEMBL3979": "ppard",
    "CHEMBL2274": "s1pr5", "CHEMBL2959": "itk", "CHEMBL233": "oprm1",
    "CHEMBL1927": "txnrd1", "CHEMBL1821": "chrm4", "CHEMBL2023": "comt",
    "CHEMBL2722": "cyp11b2", "CHEMBL4616": "ghsr", "CHEMBL1910": "ada",
}


def main():
    sample = json.loads(
        (Path(__file__).parent / "random_sample14_20_targets.json").read_text(encoding="utf-8"))
    mol_meta = json.loads(
        (Path(__file__).parent / "_random20a_molecule_meta.json").read_text(encoding="utf-8"))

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
            print(f"  {name:<35} cid={mid} leak_free={leak_free} sim={sim['similarity'] if sim else None}")
            results[target_display][name] = {
                "chembl_molecule_id": mid, "smiles": smiles,
                "similarity_to_reference": sim["similarity"] if sim else None,
                "leak_free": leak_free,
            }

    out = Path(__file__).parent / "random14_15_actives_resolved.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written to {out}")


if __name__ == "__main__":
    main()
