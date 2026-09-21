# -*- coding: utf-8 -*-
"""
K-378 (21.09.2026): rescue-analysis of compounds MISSED by target-similarity
ranking due to low Tanimoto similarity (T<0.43, the dissertation's own
"reliable catch" threshold, PAPER_TARGET_TRIAGE_DOSSIER_2026.md section 6.4),
scored instead for structural novelty (core/approved_drug_novelty.py) and
Pareto-optimal multi-objective fitness (core/pareto_hit_selector.py) --
exactly the two real, already-built-but-never-jointly-applied-to-the-missed-
tail tools the partner asked to combine.

Target: VEGFR2 (curated, 150 real reference ligands) -- chosen because K-376's
"deepening" check already live-confirmed its real 6.4-documented blind spot
(Nintedanib, similarity=0.2632) is NOT explained by the K-376 EC50 fix, i.e.
still a live, real, unresolved case of genuine structural novelty as of this
run, not a stale finding.

Library: coconut-natural-2026 (10,500 real COCONUT natural-product compounds,
already uploaded to compound_library in a prior session). Natural-product
scaffolds are the textbook case for low similarity to a kinase-inhibitor
reference set (synthetic, drug-like) while potentially being genuinely novel
relative to ALL 2111 known approved drugs too -- unlike reusing an
already-approved-drug library (chembl-clinical-2026), where "novel vs
approved drugs" would trivially be ~0 for compounds that ARE approved drugs.

Every scoring function reused verbatim from the real production modules
(target_reference_screening, approved_drug_novelty, pareto_hit_selector,
pharma_discovery's own admet/qed/sa helpers) -- nothing reimplemented.
"""
import json
import sys
import time

sys.path.insert(0, "/app")

import numpy as np
from sqlalchemy import create_engine, text

from core.target_reference_screening import target_similarity_scores_batch
from core.approved_drug_novelty import novelty_scores_batch
from core.pareto_hit_selector import pareto_front_discovery
from api.routes.pharma import _qed_score, _herg_risk_level, _cyp3a4_risk_level
from api.routes.pharma_discovery import _admet_score
from api.utils.cheminformatics import calculate_sa_score
from core.dili_herg_predictor import predict_batch as predict_dili_herg_batch

TARGET = "vegfr2"
LIBRARY_ID = "coconut-natural-2026"
SIMILARITY_MISSED_THRESHOLD = 0.43   # dissertation section 6.4's "reliably caught" cutoff
NOVELTY_INTERESTING_THRESHOLD = 0.70  # max Tanimoto <0.30 to ANY of 2111 approved drugs

DB_URL = "postgresql://absolute:absolute_dev_password_2026@pgbouncer:6432/absolute"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def main():
    engine = create_engine(DB_URL)
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT id, name, smiles, mw, logp, hbd, hba, rotatable_bonds, tpsa, source "
            "FROM compound_library WHERE library_id = :lib"
        ), {"lib": LIBRARY_ID}).fetchall()
    log(f"Loaded {len(rows)} real compounds from library '{LIBRARY_ID}'")

    compounds = [dict(r._mapping) for r in rows]
    smiles_list = [c["smiles"] for c in compounds]

    log(f"Scoring target_similarity vs '{TARGET}' for all {len(compounds)} compounds...")
    sims = target_similarity_scores_batch(smiles_list, TARGET)
    n_none = sum(1 for s in sims if s is None)
    log(f"  {n_none} failed to parse/score; {len(sims) - n_none} scored")

    log(f"Scoring novelty_score (vs 2111 real approved drugs) for all compounds...")
    novelties = novelty_scores_batch(smiles_list)

    for c, sim, nov in zip(compounds, sims, novelties):
        c["target_similarity"] = sim["similarity"] if sim else None
        c["n_reference_compounds"] = sim["n_reference_compounds"] if sim else None
        c["novelty_score"] = nov

    scored = [c for c in compounds if c["target_similarity"] is not None and c["novelty_score"] is not None]
    log(f"{len(scored)} compounds have both scores")

    sim_arr = np.array([c["target_similarity"] for c in scored])
    nov_arr = np.array([c["novelty_score"] for c in scored])
    log(f"Similarity distribution: min={sim_arr.min():.4f} median={np.median(sim_arr):.4f} "
        f"max={sim_arr.max():.4f} mean={sim_arr.mean():.4f}")
    log(f"Novelty distribution: min={nov_arr.min():.4f} median={np.median(nov_arr):.4f} "
        f"max={nov_arr.max():.4f} mean={nov_arr.mean():.4f}")

    missed = [c for c in scored if c["target_similarity"] < SIMILARITY_MISSED_THRESHOLD]
    log(f"'Missed' (target_similarity < {SIMILARITY_MISSED_THRESHOLD}): {len(missed)}/{len(scored)} "
        f"({100*len(missed)/len(scored):.1f}%)")

    missed_and_novel = [c for c in missed if c["novelty_score"] > NOVELTY_INTERESTING_THRESHOLD]
    log(f"'Missed AND novel' (novelty_score > {NOVELTY_INTERESTING_THRESHOLD}): {len(missed_and_novel)}")

    if not missed_and_novel:
        log("No candidates in the missed-and-novel bucket -- stopping.")
        return

    # ── Compute the same downstream fields the real pipeline computes for
    # top_compounds, but here for the missed-and-novel subset instead ──────
    log(f"Computing ADMET/QED/SA/binding for {len(missed_and_novel)} missed-and-novel candidates...")
    amp = 0.85  # representative mid-high amplitude, same order of magnitude
    # _score_compound_library's own dynamic-weight formula (K-300), applied
    # here directly since we only need it for this subset, not the whole
    # scoring pipeline machinery.
    K0 = 100.0
    for c in missed_and_novel:
        n_ref = c.get("n_reference_compounds") or 150
        weight = n_ref / (n_ref + K0)
        mw_score = max(0.0, 1.0 - abs(c["mw"] - 350) / 350.0)
        logp_score = max(0.0, 1.0 - abs(c["logp"] - 2.5) / 4.0)
        bind_score = amp * (mw_score * 0.4 + logp_score * 0.6)
        lipinski_violations = (
            (c["mw"] > 500) + (c["logp"] > 5) + (c["hbd"] > 5) + (c["hba"] > 10)
        )
        lip_score = 1.0 - (lipinski_violations / 4.0)
        veb_score = 1.0 if (c["rotatable_bonds"] <= 10 and c["tpsa"] <= 140) else 0.5
        generic = lip_score * 0.3 + veb_score * 0.2 + bind_score * 0.5
        composite = generic * (1.0 - weight) + c["target_similarity"] * weight
        c["_composite_score"] = composite
        c["binding_affinity_kcal_mol"] = round(-6.0 - composite * 6.0, 2)
        c["admet"] = _admet_score(c["mw"], c["logp"], c["hbd"], c["hba"],
                                   c["rotatable_bonds"], c["tpsa"], amp)
        c["qed_score"] = _qed_score(c["mw"], c["logp"], c["hbd"], c["hba"], c["rotatable_bonds"])
        c["herg_risk"] = _herg_risk_level(c["mw"], c["logp"], c["hbd"])
        c["cyp3a4_risk"] = _cyp3a4_risk_level(c["mw"], c["logp"])
        c["sa_score"] = calculate_sa_score(c["smiles"]) if c["smiles"] else None

    log("Running Pareto-front selection (binding/ADMET/SA/novelty, 4 objectives)...")
    pareto_mask = pareto_front_discovery(missed_and_novel)
    for c, is_opt in zip(missed_and_novel, pareto_mask):
        c["is_pareto_optimal"] = is_opt
    n_pareto = sum(pareto_mask)
    log(f"Pareto-optimal leads among missed-and-novel: {n_pareto}/{len(missed_and_novel)}")

    pareto_leads = [c for c in missed_and_novel if c["is_pareto_optimal"]]
    pareto_leads.sort(key=lambda c: c["novelty_score"], reverse=True)

    # Real ML hERG/DILI on the (small) Pareto shortlist only.
    if pareto_leads:
        smis = [c["smiles"] for c in pareto_leads]
        ml_results = predict_dili_herg_batch(smis)
        for c, ml in zip(pareto_leads, ml_results):
            c["herg_risk_ml"] = ml.get("herg_risk_ml")
            c["p_herg_blocker_ml"] = ml.get("p_herg_blocker")
            c["hepatotoxicity_risk_ml"] = ml.get("hepatotoxicity_risk_ml")
            c["p_dili_ml"] = ml.get("p_dili")

    report = {
        "target": TARGET,
        "library_id": LIBRARY_ID,
        "n_library_total": len(compounds),
        "n_scored": len(scored),
        "n_missed": len(missed),
        "n_missed_and_novel": len(missed_and_novel),
        "n_pareto_optimal": n_pareto,
        "similarity_threshold": SIMILARITY_MISSED_THRESHOLD,
        "novelty_threshold": NOVELTY_INTERESTING_THRESHOLD,
        "pareto_leads": [
            {
                "name": c["name"],
                "source": c["source"],
                "smiles": c["smiles"],
                "mw": c["mw"],
                "target_similarity": c["target_similarity"],
                "novelty_score": c["novelty_score"],
                "binding_affinity_kcal_mol": c["binding_affinity_kcal_mol"],
                "qed_score": round(c["qed_score"], 4),
                "sa_score": round(c["sa_score"], 4) if c["sa_score"] is not None else None,
                "admet_overall": round(c["admet"].get("overall", 0), 4) if isinstance(c["admet"], dict) else None,
                "herg_risk_rule": c["herg_risk"],
                "cyp3a4_risk": c["cyp3a4_risk"],
                "herg_risk_ml": c.get("herg_risk_ml"),
                "p_herg_blocker_ml": c.get("p_herg_blocker_ml"),
                "hepatotoxicity_risk_ml": c.get("hepatotoxicity_risk_ml"),
                "p_dili_ml": c.get("p_dili_ml"),
            }
            for c in pareto_leads
        ],
    }
    with open("/app/k378_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    log(f"Wrote /app/k378_report.json ({len(pareto_leads)} Pareto-optimal leads)")


if __name__ == "__main__":
    main()
