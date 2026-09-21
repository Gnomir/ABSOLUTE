# -*- coding: utf-8 -*-
"""
K-378 follow-up (21.09.2026): does the "missed-and-novel" rescue set contain
compounds with REAL, independent ChEMBL VEGFR2 activity that the curated
150-ligand reference set simply didn't have room for (capped at the most
potent 150 by scripts/build_target_reference_ligands.py, at <=100nM)? Same
spirit as K-295's DUD-E DPP4 check (Pearson r=0.29 between target_similarity
and novelty on real actives), applied to K-378's specific VEGFR2/COCONUT
result via a direct, falsifiable ChEMBL cross-check instead of a literature-
sourced "known NP-VEGFR2 inhibitors" list.

Efficient version: ONE full pull of every IC50/Ki/EC50 VEGFR2 (CHEMBL279)
activity record ever deposited in ChEMBL (any potency, not just <=100nM --
18,901 records as of this run), reduced to a set of unique InChIKeys, then a
fast local set-intersection against the 6129 missed-and-novel compounds'
InChIKeys -- one paginated pull instead of 6129 individual API calls.
"""
import json
import sys
import time
import urllib.request

sys.path.insert(0, "/app")

from sqlalchemy import create_engine, text
from rdkit import Chem

from core.target_reference_screening import target_similarity_scores_batch
from core.approved_drug_novelty import novelty_scores_batch

LIBRARY_ID = "coconut-natural-2026"
TARGET = "vegfr2"
VEGFR2_CHEMBL_ID = "CHEMBL279"  # KDR
SIMILARITY_MISSED_THRESHOLD = 0.43
NOVELTY_INTERESTING_THRESHOLD = 0.70

DB_URL = "postgresql://absolute:absolute_dev_password_2026@pgbouncer:6432/absolute"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fetch_all_vegfr2_activities():
    """Every IC50/Ki/EC50 record ever deposited for CHEMBL279 -- any
    potency, not the curated <=100nM cutoff -- so this cross-check catches
    real but weak/uncharacterized activity too, not just potent hits."""
    records = []
    offset = 0
    limit = 1000
    while True:
        url = (f"https://www.ebi.ac.uk/chembl/api/data/activity.json"
               f"?target_chembl_id={VEGFR2_CHEMBL_ID}&standard_type__in=IC50,Ki,EC50"
               f"&limit={limit}&offset={offset}")
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.loads(r.read())
        except Exception as e:
            log(f"  fetch failed at offset {offset}: {e!r} -- stopping pagination here")
            break
        batch = data.get("activities", [])
        records.extend(batch)
        total = data.get("page_meta", {}).get("total_count", 0)
        offset += limit
        if offset % 5000 == 0:
            log(f"  ...{offset}/{total} fetched")
        if offset >= total or not batch:
            break
    return records


def main():
    engine = create_engine(DB_URL)
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, name, smiles, mw, logp, hbd, hba, rotatable_bonds, tpsa, source "
            "FROM compound_library WHERE library_id = :lib"
        ), {"lib": LIBRARY_ID}).fetchall()
    compounds = [dict(r._mapping) for r in rows]
    smiles_list = [c["smiles"] for c in compounds]
    log(f"Loaded {len(compounds)} compounds, re-deriving missed-and-novel set...")

    sims = target_similarity_scores_batch(smiles_list, TARGET)
    novelties = novelty_scores_batch(smiles_list)
    for c, sim, nov in zip(compounds, sims, novelties):
        c["target_similarity"] = sim["similarity"] if sim else None
        c["novelty_score"] = nov

    missed_and_novel = [
        c for c in compounds
        if c["target_similarity"] is not None and c["novelty_score"] is not None
        and c["target_similarity"] < SIMILARITY_MISSED_THRESHOLD
        and c["novelty_score"] > NOVELTY_INTERESTING_THRESHOLD
    ]
    log(f"Missed-and-novel set: {len(missed_and_novel)} compounds")

    log("Computing InChIKeys for the missed-and-novel set...")
    for c in missed_and_novel:
        mol = Chem.MolFromSmiles(c["smiles"])
        c["inchikey"] = Chem.InchiToInchiKey(Chem.MolToInchi(mol)) if mol else None
    key_to_compound = {c["inchikey"]: c for c in missed_and_novel if c["inchikey"]}
    log(f"  {len(key_to_compound)} unique InChIKeys")

    log("Fetching ALL real ChEMBL VEGFR2 (CHEMBL279) activity records (any potency)...")
    activities = fetch_all_vegfr2_activities()
    log(f"  {len(activities)} real activity records fetched")

    # Build InChIKey set from activity records' canonical_smiles (activity
    # records don't carry InChIKey directly -- compute from SMILES, same
    # RDKit path as everywhere else in this codebase).
    log("Computing InChIKeys for all real VEGFR2-active ChEMBL compounds...")
    vegfr2_active_keys = {}
    seen_smiles = set()
    for a in activities:
        smi = a.get("canonical_smiles")
        if not smi or smi in seen_smiles:
            continue
        seen_smiles.add(smi)
        try:
            mol = Chem.MolFromSmiles(smi)
            if mol is None:
                continue
            key = Chem.InchiToInchiKey(Chem.MolToInchi(mol))
            vegfr2_active_keys.setdefault(key, []).append(a)
        except Exception:
            continue
    log(f"  {len(vegfr2_active_keys)} unique real VEGFR2-active compounds (by InChIKey) in ChEMBL")

    overlap = set(key_to_compound.keys()) & set(vegfr2_active_keys.keys())
    log(f"OVERLAP: {len(overlap)} of the {len(key_to_compound)} missed-and-novel compounds "
        f"have REAL, independent ChEMBL VEGFR2 activity data")

    hits = []
    for key in overlap:
        c = key_to_compound[key]
        real_acts = vegfr2_active_keys[key]
        hits.append({
            "name": c["name"], "source": c["source"], "smiles": c["smiles"],
            "inchikey": key,
            "target_similarity": c["target_similarity"],
            "novelty_score": c["novelty_score"],
            "n_real_vegfr2_activities": len(real_acts),
            "activity_values": [
                {"type": a.get("standard_type"), "value": a.get("standard_value"),
                 "units": a.get("standard_units")}
                for a in real_acts[:5]
            ],
        })
    hits.sort(key=lambda h: h["novelty_score"], reverse=True)

    with open("/app/k378b_validation.json", "w", encoding="utf-8") as f:
        json.dump({
            "n_missed_and_novel": len(missed_and_novel),
            "n_real_vegfr2_active_in_chembl_total": len(vegfr2_active_keys),
            "n_overlap": len(overlap),
            "hits": hits,
        }, f, indent=2, ensure_ascii=False)
    log("Wrote /app/k378b_validation.json")


if __name__ == "__main__":
    main()
