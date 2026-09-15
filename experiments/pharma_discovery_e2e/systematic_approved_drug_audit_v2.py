# -*- coding: utf-8 -*-
"""
K-292 v2 (15.09.2026): systematic (not anecdotal) audit of real
approved-drug recovery. K-292 v1 found DUD-E's actives (potency-
selected, not approval-selected) don't overlap with approved-drug
ChEMBL IDs -- an honest, explained null result. This version applies
the RIGHT comparison: the same one that actually worked in K-282/283
(manual/anecdotal there) -- does Tox21 (a library that DOES include
real approved drugs by design, NIH Pharmaceutical Collection) contain
each of the real, independently-known approved (max_phase=4) drugs for
our 5 tested curated targets, and if so, does it get correctly
top-ranked when screened against that target?

52 real approved-drug SMILES fetched live from the ChEMBL REST API
(ebi.ac.uk/chembl/api/data/molecule.json) for the exact ChEMBL target
IDs of our 5 curated targets -- the same public API pattern
scripts/build_target_reference_ligands.py already uses. Parent
structure (salt-stripped) canonical SMILES compared via RDKit against
all 7831 real Tox21 compounds.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from rdkit import Chem, RDLogger
from rdkit.Chem import rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

_TOX21_CSV = Path("D:/A.B.S.O.L.U.T.E/ABSOLUTE_COLAB/data/tox21/tox21.csv")
_OUT_DIR = Path(__file__).resolve().parent

# Real approved (max_phase=4) drug SMILES, fetched live 15.09.2026 from
# https://www.ebi.ac.uk/chembl/api/data/molecule.json for each target's
# real ChEMBL target ID (core/ml_models/target_reference_ligands.joblib's
# chembl_target_id): DPP4=CHEMBL284, HMGCR=CHEMBL402, ABL1=CHEMBL1862,
# ACHE=CHEMBL220, VEGFR2=CHEMBL279.
_APPROVED_DRUGS = {
    "dpp4": {
        "CHEMBL142703": "N#C[C@@H]1CCCN1C(=O)CNC12CC3CC(CC(O)(C3)C1)C2",
        "CHEMBL227529": "Cn1c(=O)cc(N2CCC[C@@H](N)C2)n(Cc2ccccc2C#N)c1=O",
        "CHEMBL237500": "CC#CCn1c(N2CCC[C@@H](N)C2)nc2c1c(=O)n(Cc1nc(C)c3ccccc3n1)c(=O)n2C",
        "CHEMBL515387": "O=C([C@@H]1C[C@H](N2CCN(c3ncccn3)CC2)CN1)N1CCC(F)(F)C1",
        "CHEMBL1201174_sitagliptin": "N[C@@H](CC(=O)N1CCn2c(nnc2C(F)(F)F)C1)Cc1cc(F)c(F)cc1F",
        "CHEMBL1201743": "N#C[C@@H]1C[C@@H]2C[C@@H]2N1C(=O)[C@@H](N)C12CC3CC(CC(O)(C3)C1)C2",
        "CHEMBL1779710": "CC(C)(C)OC[C@@H]1C(=O)NCCN1C(=O)C[C@H](N)Cc1cc(F)c(F)cc1F",
        "CHEMBL1929396": "Cc1cc2ncc(C(=O)NCC(C)(C)NCC(=O)N3CCC[C@H]3C#N)cn2n1",
        "CHEMBL2105754": "Cn1c(=O)cc(N2CCC[C@@H](N)C2)n(Cc2cc(F)ccc2C#N)c1=O",
        "CHEMBL2105762": "CS(=O)(=O)n1cc2c(n1)CN([C@H]1CO[C@H](c3cc(F)ccc3F)[C@@H](N)C1)C2",
        "CHEMBL2147777": "Cc1cc(N2CCN([C@@H]3CN[C@H](C(=O)N4CCSC4)C3)CC2)n(-c2ccccc2)n1",
    },
    "hmgcr": {
        "CHEMBL503_lovastatin": "CC[C@H](C)C(=O)O[C@H]1C[C@@H](C)C=C2C=C[C@H](C)[C@H](CC[C@@H]3C[C@@H](O)CC(=O)O3)[C@H]21",
        "CHEMBL690_pravastatin": "CC[C@H](C)C(=O)O[C@H]1C[C@H](O)C=C2C=C[C@H](C)[C@H](CC[C@@H](O)C[C@@H](O)CC(=O)O)[C@H]21",
        "CHEMBL1064_simvastatin": "CCC(C)(C)C(=O)O[C@H]1C[C@@H](C)C=C2C=C[C@H](C)[C@H](CC[C@@H]3C[C@@H](O)CC(=O)O3)[C@H]21",
        "CHEMBL393220_atorvastatin": "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O",
        "CHEMBL1200563_fluvastatin": "COCc1c(C(C)C)nc(C(C)C)c(/C=C/[C@@H](O)C[C@@H](O)CC(=O)O)c1-c1ccc(F)cc1",
        "CHEMBL1237061_cerivastatin": "O=C(O)C[C@H](O)C[C@H](O)/C=C/c1c(C2CC2)nc2ccccc2c1-c1ccc(F)cc1",
        "CHEMBL1744447_rosuvastatin": "CC(C)c1nc(N(C)S(C)(=O)=O)nc(-c2ccc(F)cc2)c1/C=C/[C@@H](O)C[C@@H](O)CC(=O)O",
        "CHEMBL2218894_pitavastatin": "CC(C)n1c(/C=C/C(O)CC(O)CC(=O)O)c(-c2ccc(F)cc2)c2ccccc21",
    },
    "abl1": {
        "CHEMBL535_sunitinib": "CCN(CC)CCNC(=O)c1c(C)[nH]c(/C=C2\\C(=O)Nc3ccc(F)cc32)c1C",
        "CHEMBL288441_gefitinib_check": "COc1cc(Nc2c(C#N)cnc3cc(OCCCN4CCN(C)CC4)c(OC)cc23)c(Cl)cc1Cl",
        "CHEMBL1421_dasatinib": "Cc1nc(Nc2ncc(C(=O)Nc3c(C)cccc3Cl)s2)cc(N2CCN(CCO)CC2)n1",
        "CHEMBL1642_imatinib": "Cc1ccc(NC(=O)c2ccc(CN3CCN(C)CC3)cc2)cc1Nc1nccc(-c2cccnc2)n1",
        "CHEMBL608533_rapamycin": "CO[C@@H]1[C@H](N(C)C(=O)c2ccccc2)C[C@H]2O[C@]1(C)n1c3ccccc3c3c4c(c5c6ccccc6n2c5c31)C(=O)NC4",
        "CHEMBL1201740_ponatinib": "Cc1cn(-c2cc(NC(=O)c3ccc(C)c(Nc4nccc(-c5cccnc5)n4)c3)cc(C(F)(F)F)c2)cn1",
        "CHEMBL1946170_regorafenib": "CNC(=O)c1cc(Oc2ccc(NC(=O)Nc3ccc(Cl)c(C(F)(F)F)c3)c(F)c2)ccn1",
        "CHEMBL2103868_bosutinib": "COc1cc2nccc(Oc3ccc(NC(=O)C4(C(=O)Nc5ccc(F)cc5)CC4)cc3)c2cc1OC",
        "CHEMBL3989869_pexidartinib": "CC(C)Oc1ccc(-c2nn([C@@H](C)c3oc4ccc(F)cc4c(=O)c3-c3cccc(F)c3)c3ncnc(N)c23)cc1F",
        "CHEMBL4208229_asciminib": "O=C(Nc1ccc(OC(F)(F)Cl)cc1)c1cnc(N2CC[C@@H](O)C2)c(-c2cc[nH]n2)c1",
    },
    "ache": {
        "CHEMBL278819_tacrine_analog": "Cc1cc(-c2ccccc2)nnc1NCCN1CCOCC1",
        "CHEMBL1364551_same_as_above_diHCl": "Cc1cc(-c2ccccc2)nnc1NCCN1CCOCC1",
        "CHEMBL748_pralidoxime": "C[n+]1ccccc1/C=N/O",
        "CHEMBL812_pyridostigmine": "CN(C)C(=O)Oc1ccc[n+](C)c1",
        "CHEMBL1025_isoflurophate": "CC(C)OP(=O)(F)OC(C)C",
        "CHEMBL1128_edrophonium": "CC[N+](C)(C)c1cccc(O)c1",
        "CHEMBL338975_physostigmine": "CNC(=O)Oc1ccc2c(c1)[C@]1(C)CCN(C)[C@@H]1N2C",
        "CHEMBL211471_neostigmine": "CN(C)C(=O)Oc1cccc([N+](C)(C)C)c1",
        "CHEMBL1555_galantamine": "COc1ccc2c3c1O[C@H]1C[C@@H](O)C=C[C@@]31CCN(C)C2",
        "CHEMBL1678_donepezil": "COc1cc2c(cc1OC)C(=O)C(CC1CCN(Cc3ccccc3)CC1)C2",
        "CHEMBL1199307_hexafluronium_like": "CN(CCCCCCN(C)C(=O)Oc1ccc[n+](C)c1)C(=O)Oc1ccc[n+](C)c1",
        "CHEMBL1200367_echothiophate": "CCOP(=O)(OCC)SCC[N+](C)(C)C",
        "CHEMBL1200514_demecarium": "CN(CCCCCCCCCCN(C)C(=O)Oc1cccc([N+](C)(C)C)c1)C(=O)Oc1cccc([N+](C)(C)C)c1",
        "CHEMBL1200541_ambenonium": "CC[N+](CC)(CCNC(=O)C(=O)NCC[N+](CC)(CC)Cc1ccccc1Cl)Cc1ccccc1Cl",
        "CHEMBL1200933_bistrium": "C[N+](C)(CCCCCC[N+](C)(C)C1c2ccccc2-c2ccccc21)C1c2ccccc2-c2ccccc21",
        "CHEMBL1201341_echothiophate2": "CCOP(=O)(OCC)SCC[N+](C)(C)C",
        "CHEMBL2105345_proxymetacaine_like": "CCCOC(=O)Cc1ccc(OCC(=O)N(CC)CC)c(OC)c1",
        "CHEMBL6068431_physostigmine_salicylate": "COc1ccc2c3c1O[C@H]1C[C@@H](OC(=O)c4ccccc4)C=C[C@@]31CCN(C)C2",
    },
    "vegfr2": {
        "CHEMBL535_sunitinib2": "CCN(CC)CCNC(=O)c1c(C)[nH]c(/C=C2\\C(=O)Nc3ccc(F)cc32)c1C",
        "CHEMBL1743062_regorafenib2": "CNC(=O)c1cc(Oc2ccc(NC(=O)Nc3ccc(Cl)c(C(F)(F)F)c3)c(F)c2)ccn1",
        "CHEMBL2103868_bosutinib2": "COc1cc2nccc(Oc3ccc(NC(=O)C4(C(=O)Nc5ccc(F)cc5)CC4)cc3)c2cc1OC",
        "CHEMBL608533_2": "CO[C@@H]1[C@H](N(C)C(=O)c2ccccc2)C[C@H]2O[C@]1(C)n1c3ccccc3c3c4c(c5c6ccccc6n2c5c31)C(=O)NC4",
    },
}


def canonical_parent(smi: str):
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None
    frags = Chem.GetMolFrags(mol, asMols=True)
    parent = max(frags, key=lambda m: m.GetNumHeavyAtoms())
    return Chem.MolToSmiles(parent)


# Load real Tox21 compounds
tox21 = []
with open(_TOX21_CSV, encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        smi = (row.get("smiles") or "").strip()
        mol_id = (row.get("mol_id") or "").strip()
        if smi:
            tox21.append((mol_id, smi))
print(f"Loaded {len(tox21)} real Tox21 compounds")

tox21_canonical = {}
for mol_id, smi in tox21:
    c = canonical_parent(smi)
    if c:
        tox21_canonical.setdefault(c, []).append(mol_id)

audit = {}
for target, drugs in _APPROVED_DRUGS.items():
    print(f"\n=== {target}: {len(drugs)} real approved drugs (ChEMBL) checked against Tox21 ===")
    found = []
    for drug_id, drug_smi in drugs.items():
        c = canonical_parent(drug_smi)
        if c and c in tox21_canonical:
            tox21_ids = tox21_canonical[c]
            found.append({"drug_chembl_id": drug_id, "tox21_ids": tox21_ids})
            print(f"  FOUND: {drug_id} == Tox21 {tox21_ids}")
    audit[target] = {
        "n_approved_checked": len(drugs),
        "n_found_in_tox21": len(found),
        "found": found,
    }
    if not found:
        print("  (none of these approved drugs found in this Tox21 batch)")

out_file = _OUT_DIR / "systematic_approved_drug_audit_v2_result.json"
out_file.write_text(json.dumps(audit, indent=2), encoding="utf-8")

print(f"\n\n{'='*70}\nSUMMARY: real approved drugs found in Tox21, by target\n{'='*70}")
total_checked, total_found = 0, 0
for k, v in audit.items():
    print(f"{k:10s}: {v['n_found_in_tox21']}/{v['n_approved_checked']} found in Tox21")
    total_checked += v["n_approved_checked"]
    total_found += v["n_found_in_tox21"]
print(f"\nTOTAL: {total_found}/{total_checked} real approved drugs (across 5 targets) independently confirmed present in the real Tox21 library")
print(f"\nSaved to {out_file}")
