# -*- coding: utf-8 -*-
"""
K-293 (15.09.2026): scale K-292's approved-drug-vs-Tox21 audit from 5
hand-curated targets to ALL 133 curated targets in
core/ml_models/target_reference_ligands.joblib, and from ~52
hand-picked drug SMILES to the FULL real set of 2641 distinct
max_phase=4 (launched) molecule_chembl_ids already present locally in
experiments/prefilter_recall/_chembl_approved_mechanisms_raw.json.

No hand-curation this time: structures for all 2641 distinct approved
drugs are fetched live, in batch, from the real ChEMBL REST API
(molecule.json?molecule_chembl_id__in=...&only=molecule_chembl_id,
molecule_structures) -- same public endpoint/pattern already used by
scripts/build_target_reference_ligands.py, batched 50 IDs/request.

Each fetched drug's canonical PARENT structure (salt-stripped, RDKit)
is compared against all 7831 real Tox21 compounds' canonical parent
structures. This directly answers: across the platform's ENTIRE
curated-target catalogue (not just the 5 targets tested so far this
session), how many independently-known real approved drugs does the
real Tox21 reference library already contain?
"""
from __future__ import annotations

import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
import joblib
from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")

_TOX21_CSV = Path("D:/A.B.S.O.L.U.T.E/ABSOLUTE_COLAB/data/tox21/tox21.csv")
_MECH_JSON = Path("D:/A.B.S.O.L.U.T.E/experiments/prefilter_recall/_chembl_approved_mechanisms_raw.json")
_OUT_DIR = Path(__file__).resolve().parent
_CACHE_FILE = _OUT_DIR / "_chembl_drug_structures_cache.json"

# ---------------------------------------------------------------- step 1 --
# Build target -> set(approved molecule_chembl_id) for ALL curated targets.
mechanisms = json.loads(_MECH_JSON.read_text(encoding="utf-8"))
approved_for_target: dict[str, set[str]] = {}
for entry in mechanisms:
    if entry.get("max_phase") == 4:
        mol, tgt = entry.get("molecule_chembl_id"), entry.get("target_chembl_id")
        if mol and tgt:
            approved_for_target.setdefault(tgt, set()).add(mol)

p = joblib.load("core/ml_models/target_reference_ligands.joblib")
curated_targets = p["data"]
print(f"Curated targets in platform: {len(curated_targets)}")

target_chembl_to_our_key = {}
for our_key, entry in curated_targets.items():
    target_chembl_to_our_key.setdefault(entry["chembl_target_id"], []).append(our_key)

all_distinct_mol_ids = sorted({m for s in approved_for_target.values() for m in s})
print(f"Distinct approved (max_phase=4) drug ChEMBL IDs across all curated targets: {len(all_distinct_mol_ids)}")

# ---------------------------------------------------------------- step 2 --
# Live batch fetch of real canonical SMILES from the ChEMBL REST API.
structure_cache: dict[str, str] = {}
if _CACHE_FILE.exists():
    structure_cache = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
    print(f"Loaded {len(structure_cache)} cached structures from a prior run")

to_fetch = [m for m in all_distinct_mol_ids if m not in structure_cache]
print(f"Need to fetch {len(to_fetch)} new structures live from ChEMBL REST API")

BATCH = 50
n_fetched, n_errors = 0, 0
for i in range(0, len(to_fetch), BATCH):
    chunk = to_fetch[i:i + BATCH]
    ids_param = urllib.parse.quote(",".join(chunk))
    url = (f"https://www.ebi.ac.uk/chembl/api/data/molecule.json"
           f"?molecule_chembl_id__in={ids_param}"
           f"&only=molecule_chembl_id,molecule_structures&limit={BATCH}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ABSOLUTE-pharma-research/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read())
        for m in data.get("molecules", []):
            struct = m.get("molecule_structures") or {}
            smi = struct.get("canonical_smiles")
            if smi:
                structure_cache[m["molecule_chembl_id"]] = smi
                n_fetched += 1
    except Exception as e:
        n_errors += 1
        print(f"  batch {i//BATCH} error: {e}")
    if (i // BATCH) % 10 == 0:
        print(f"  fetched batch {i//BATCH+1}/{(len(to_fetch)+BATCH-1)//BATCH} "
              f"({n_fetched} structures so far, {n_errors} batch errors)")
    time.sleep(0.15)  # be polite to the free public API

_CACHE_FILE.write_text(json.dumps(structure_cache, indent=2), encoding="utf-8")
print(f"\nFetched {n_fetched} new real structures this run ({n_errors} batch errors). "
      f"Total cached: {len(structure_cache)} of {len(all_distinct_mol_ids)} distinct IDs.")


def canonical_parent(smi: str):
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None
    frags = Chem.GetMolFrags(mol, asMols=True)
    parent = max(frags, key=lambda m: m.GetNumHeavyAtoms())
    return Chem.MolToSmiles(parent)


# ---------------------------------------------------------------- step 3 --
# Real canonical parent structures for the 2641 approved drugs.
drug_canonical: dict[str, str] = {}
n_parse_fail = 0
for mol_id, smi in structure_cache.items():
    c = canonical_parent(smi)
    if c:
        drug_canonical[mol_id] = c
    else:
        n_parse_fail += 1
print(f"\nRDKit-parsed canonical parent structures: {len(drug_canonical)} "
      f"({n_parse_fail} failed to parse)")

# ---------------------------------------------------------------- step 4 --
# Real Tox21 canonical parent structures (7831 compounds).
tox21 = []
with open(_TOX21_CSV, encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        smi = (row.get("smiles") or "").strip()
        mol_id = (row.get("mol_id") or "").strip()
        if smi:
            tox21.append((mol_id, smi))
print(f"Loaded {len(tox21)} real Tox21 compounds")

tox21_canonical: dict[str, list[str]] = {}
for mol_id, smi in tox21:
    c = canonical_parent(smi)
    if c:
        tox21_canonical.setdefault(c, []).append(mol_id)

# ---------------------------------------------------------------- step 5 --
# Cross-reference: for every curated target, how many of its independently
# known real approved drugs are present in the real Tox21 library?
per_target = {}
total_checked, total_found, total_targets_with_hit = 0, 0, 0
found_drug_ids: set[str] = set()

for target_chembl_id, mol_ids in approved_for_target.items():
    our_keys = target_chembl_to_our_key.get(target_chembl_id)
    if not our_keys:
        continue  # not one of our 133 curated targets
    hits = []
    for mol_id in mol_ids:
        c = drug_canonical.get(mol_id)
        if c and c in tox21_canonical:
            hits.append({"drug_chembl_id": mol_id, "tox21_ids": tox21_canonical[c]})
            found_drug_ids.add(mol_id)
    n_checked = len(mol_ids)
    n_found = len(hits)
    total_checked += n_checked
    total_found += n_found
    if n_found:
        total_targets_with_hit += 1
    for our_key in our_keys:
        per_target[our_key] = {
            "target_chembl_id": target_chembl_id,
            "n_approved_known": n_checked,
            "n_found_in_tox21": n_found,
            "hits": hits,
        }

out = {
    "n_curated_targets": len(curated_targets),
    "n_distinct_approved_drug_ids_checked": len(all_distinct_mol_ids),
    "n_structures_resolved": len(drug_canonical),
    "n_targets_with_at_least_1_hit": total_targets_with_hit,
    "n_distinct_approved_drugs_found_in_tox21": len(found_drug_ids),
    "sum_target_drug_pairs_checked": total_checked,
    "sum_target_drug_pairs_found": total_found,
    "per_target": per_target,
}
out_file = _OUT_DIR / "systematic_approved_drug_audit_v3_full_scale_result.json"
out_file.write_text(json.dumps(out, indent=2), encoding="utf-8")

print(f"\n\n{'='*70}\nFULL-SCALE SUMMARY (all {len(curated_targets)} curated targets)\n{'='*70}")
print(f"Distinct approved drugs checked: {len(all_distinct_mol_ids)}")
print(f"Distinct approved drugs found present in real Tox21: {len(found_drug_ids)}")
print(f"Targets with >=1 recognized approved drug in Tox21: {total_targets_with_hit} / {len(curated_targets)}")
print(f"(target, drug) pairs checked: {total_checked}, found: {total_found}")
top = sorted(per_target.items(), key=lambda kv: -kv[1]["n_found_in_tox21"])[:20]
print("\nTop targets by number of approved drugs found in Tox21:")
for k, v in top:
    if v["n_found_in_tox21"]:
        print(f"  {k:15s} {v['n_found_in_tox21']:3d} / {v['n_approved_known']:3d}")
print(f"\nSaved to {out_file}")
