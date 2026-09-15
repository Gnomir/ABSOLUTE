# -*- coding: utf-8 -*-
"""
K-292 (15.09.2026): systematic (not anecdotal) audit of real approved-
drug recovery -- partner selected this as one of 4 next steps. K-282/
283 found real drugs (Erlotinib, Gefitinib, Dasatinib, Sorafenib) by
manual RDKit identity-matching against molecules Claude happened to
recognize by structure. This script instead does it SYSTEMATICALLY and
locally (no new network calls): cross-references the real, already-
downloaded DUD-E actives' ChEMBL IDs (5 targets, K-284/286/290) against
the real, already-downloaded ChEMBL "approved mechanisms" dataset
(experiments/prefilter_recall/_chembl_approved_mechanisms_raw.json,
max_phase=4 = launched drug) for the SAME target, then checks each
approved drug's actual rank in the already-fetched live Discovery
Pipeline results for that target.

This is a real, ground-truth cross-reference -- not dependent on
Claude recognizing a SMILES by memory (as in K-282/283), so it can
catch approved drugs Claude would NOT have recognized on sight.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
import joblib
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

_TEMP = Path("C:/Users/Lenovo/AppData/Local/Temp")
_OUT_DIR = Path(__file__).resolve().parent

_TARGETS = [
    ("dpp4", "DPP4", "1b4950d8"),
    ("hmgcr", "HMGCR", "09593b66"),
    ("abl1", "ABL1", "8fb4e3cd"),
    ("ache", "ACHE", "6cd0c3d8"),
    ("vegfr2", "VEGFR2", "fc348d33"),
]

# ── Build approved-drug lookup: molecule_chembl_id -> set(target_chembl_id) ──
mechanisms = json.load(open("experiments/prefilter_recall/_chembl_approved_mechanisms_raw.json", encoding="utf-8"))
approved_for_target: dict[str, set[str]] = {}
for entry in mechanisms:
    if entry.get("max_phase") == 4:
        mol, tgt = entry.get("molecule_chembl_id"), entry.get("target_chembl_id")
        if mol and tgt:
            approved_for_target.setdefault(tgt, set()).add(mol)

p = joblib.load("core/ml_models/target_reference_ligands.joblib")
client = _new_authenticated_client()

audit = {}

for our_key, discovery_name, library_id in _TARGETS:
    entry = p["data"][our_key]
    target_chembl_id = entry["chembl_target_id"]
    approved_mol_ids = approved_for_target.get(target_chembl_id, set())
    print(f"\n=== {our_key} (ChEMBL target {target_chembl_id}) — "
          f"{len(approved_mol_ids)} independently-known approved (max_phase=4) drugs for this exact target ===")

    # Load this target's real DUD-E actives with their ChEMBL IDs (already downloaded)
    dude_folder = {"dpp4": "dude_dpp4", "hmgcr": "dude_hmdh", "abl1": "dude_abl1",
                    "ache": "dude_aces", "vegfr2": "dude_vgfr2"}[our_key]
    active_chembl_ids = {}  # our compound_id (ACT_<chembl>) -> chembl_id
    with open(_TEMP / dude_folder / "actives_final.ism", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 2:
                active_chembl_ids[f"ACT_{parts[1]}"] = parts[1]

    # Which of THIS target's DUD-E actives are independently confirmed approved drugs?
    matches = {cid: chembl for cid, chembl in active_chembl_ids.items() if chembl in approved_mol_ids}
    print(f"  {len(matches)} of {len(active_chembl_ids)} real DUD-E actives are independently "
          f"confirmed approved drugs for {our_key}: {list(matches.values())[:10]}")

    if not matches:
        audit[our_key] = {"target_chembl_id": target_chembl_id, "n_approved_in_dude_set": 0}
        continue

    # Fetch live Discovery Pipeline results for this target (reuse uploaded library)
    body = {"target": discovery_name, "certify": False,
            "use_real_library": True, "library_id": library_id}
    r = client.post("/pharma/discovery/screen", json=body, timeout=180.0)
    r.raise_for_status()
    leads = r.json().get("lead_compounds", [])
    rank_of = {c["compound_id"]: i + 1 for i, c in enumerate(leads)}

    drug_ranks = []
    for cid, chembl in matches.items():
        rank = rank_of.get(cid)
        drug_ranks.append({"compound_id": cid, "chembl_id": chembl,
                            "rank": rank, "of_leads": len(leads),
                            "found_in_leads": rank is not None})
        status = f"rank {rank} of {len(leads)}" if rank else "NOT in leads (rejected/unscored)"
        print(f"    {cid} (approved drug, ChEMBL {chembl}): {status}")

    n_found = sum(1 for d in drug_ranks if d["found_in_leads"])
    audit[our_key] = {
        "target_chembl_id": target_chembl_id,
        "n_dude_actives_total": len(active_chembl_ids),
        "n_approved_in_dude_set": len(matches),
        "n_recovered_in_leads": n_found,
        "recovery_rate_pct": round(100 * n_found / len(matches), 1),
        "drug_ranks": drug_ranks,
    }

out_file = _OUT_DIR / "systematic_approved_drug_audit_result.json"
out_file.write_text(json.dumps(audit, indent=2), encoding="utf-8")

print(f"\n\n{'='*70}\nSYSTEMATIC AUDIT SUMMARY\n{'='*70}")
total_approved, total_recovered = 0, 0
for k, v in audit.items():
    n_app = v.get("n_approved_in_dude_set", 0)
    n_rec = v.get("n_recovered_in_leads", 0)
    total_approved += n_app
    total_recovered += n_rec
    print(f"{k:10s}: {n_rec}/{n_app} independently-confirmed approved drugs recovered in leads")
print(f"\nTOTAL: {total_recovered}/{total_approved} across all 5 targets")
print(f"\nSaved to {out_file}")
