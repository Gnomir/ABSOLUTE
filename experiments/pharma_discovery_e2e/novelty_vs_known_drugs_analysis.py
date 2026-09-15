# -*- coding: utf-8 -*-
"""
K-295 (16.09.2026): exploratory analysis -- among compounds this
pipeline already ranks well for a real target (target_similarity to
KNOWN curated actives), how many are ALSO structurally distinct from
EVERY known approved drug (not a close analog of an existing medicine)?

Partner's real point (16.09.2026, verbatim): "Ліки вже існують, їх
знають. Іше знайти не відомі лолекули для створення ліків якіх ще
не має" -- the target-aware Tanimoto scoring this pipeline validated
(K-282-294) ranks by similarity to KNOWN active ligands BY
CONSTRUCTION -- a molecule scoring highly there is, almost by
definition, a close structural analog of something already known.
That is exactly why it reliably re-finds Erlotinib/Dasatinib/Sorafenib
(K-282/283). It is NOT, by itself, a tool for surfacing structurally
NEW chemotypes.

This script does not build new infrastructure -- it is a bounded,
honest check on data already computed this session:
  - 3000 real leads from the K-284 blind DUD-E DPP4 test (real SMILES,
    real target_similarity, real ground_truth_label), already saved in
    discovery_pipeline_dude_dpp4_scale_test_result.json.
  - 2111 real approved (max_phase=4, "launched") drug structures,
    live-fetched from ChEMBL REST API for K-293, already cached in
    _chembl_drug_structures_cache.json (covers approved drugs across
    ALL 133 curated targets, not just DPP4 -- a broad "already-known
    medicine" reference, not narrowly DPP4-specific).

For each CLEAN (leak-excluded) active lead, computes max Tanimoto
similarity to ANY of the 2111 known approved drugs (not just DPP4's
own reference set) -- a real measure of "how close is this to an
existing medicine", independent of the target-similarity score that
got it ranked in the first place.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
import numpy as np
from rdkit import Chem, RDLogger

from core.target_reference_screening import _morgan_fp

RDLogger.DisableLog("rdApp.*")

_OUT_DIR = Path(__file__).resolve().parent
_LEADS_FILE = _OUT_DIR / "discovery_pipeline_dude_dpp4_scale_test_result.json"
_APPROVED_CACHE_FILE = _OUT_DIR / "_chembl_drug_structures_cache.json"

_NOVELTY_THRESHOLD = 0.30  # max Tanimoto to ANY known approved drug below this = "structurally distinct"


def canonical_parent_mol(smi: str):
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None
    frags = Chem.GetMolFrags(mol, asMols=True)
    return max(frags, key=lambda m: m.GetNumHeavyAtoms())


print("Loading real DUD-E DPP4 blind-test leads (K-284)...")
leads_data = json.loads(_LEADS_FILE.read_text(encoding="utf-8"))
all_leads = leads_data["all_leads_with_labels"]
clean_actives = [l for l in all_leads if l.get("ground_truth_label") == "active"]
print(f"  {len(all_leads)} total leads, {len(clean_actives)} clean (leak-excluded) real actives")

print("\nLoading 2111 real approved-drug structures (K-293 ChEMBL cache)...")
approved_cache = json.loads(_APPROVED_CACHE_FILE.read_text(encoding="utf-8"))
approved_fps = []
approved_ids = []
n_parse_fail = 0
for mol_id, smi in approved_cache.items():
    mol = canonical_parent_mol(smi)
    if mol is None:
        n_parse_fail += 1
        continue
    approved_fps.append(_morgan_fp(mol))
    approved_ids.append(mol_id)
approved_fp_matrix = np.array(approved_fps, dtype=np.float32)  # (n_approved, 2048)
approved_sum = approved_fp_matrix.sum(axis=1)
print(f"  {len(approved_ids)} real approved-drug fingerprints built ({n_parse_fail} failed to parse)")

print(f"\nComputing max Tanimoto similarity of each clean active vs ALL {len(approved_ids)} known approved drugs...")
results = []
for lead in clean_actives:
    mol = Chem.MolFromSmiles(lead["smiles"])
    if mol is None:
        continue
    query_fp = _morgan_fp(mol).astype(np.float32)
    query_sum = query_fp.sum()
    intersection = approved_fp_matrix @ query_fp
    union = approved_sum + query_sum - intersection
    sims = np.where(union > 0, intersection / union, 0.0)
    max_sim_idx = int(np.argmax(sims))
    max_sim = float(sims[max_sim_idx])
    results.append({
        "compound_id": lead["compound_id"],
        "smiles": lead["smiles"],
        "target_similarity_to_dpp4": lead["target_similarity"],
        "pipeline_score": lead["score"],
        "potency_class": lead["potency_class"],
        "max_similarity_to_any_approved_drug": round(max_sim, 4),
        "closest_approved_drug_chembl_id": approved_ids[max_sim_idx],
        "is_structurally_novel": max_sim < _NOVELTY_THRESHOLD,
    })

n_novel = sum(1 for r in results if r["is_structurally_novel"])
n_total = len(results)
print(f"\n{'='*70}\nRESULT\n{'='*70}")
print(f"Clean active leads checked: {n_total}")
print(f"Structurally novel (max similarity to ANY of {len(approved_ids)} known "
      f"approved drugs < {_NOVELTY_THRESHOLD}): {n_novel} ({100*n_novel/n_total:.1f}%)")
print(f"Close analogs of an existing approved drug (>= {_NOVELTY_THRESHOLD}): "
      f"{n_total - n_novel} ({100*(n_total-n_novel)/n_total:.1f}%)")

# Correlation check: does high pipeline rank correlate with LOW novelty (i.e.
# does the scoring formula, by construction, favor known-drug-like structures)?
sims_arr = np.array([r["max_similarity_to_any_approved_drug"] for r in results])
scores_arr = np.array([r["pipeline_score"] for r in results])
target_sim_arr = np.array([r["target_similarity_to_dpp4"] for r in results])
from scipy import stats
pearson_r, pearson_p = stats.pearsonr(target_sim_arr, sims_arr)
print(f"\nPearson correlation (target_similarity_to_dpp4 vs max_similarity_to_any_"
      f"approved_drug): r={pearson_r:.4f} (p={pearson_p:.4g})")

results.sort(key=lambda r: r["max_similarity_to_any_approved_drug"])
print(f"\nTop 5 MOST structurally novel clean actives (lowest similarity to any approved drug):")
for r in results[:5]:
    print(f"  {r['compound_id']}: max_sim_to_approved={r['max_similarity_to_any_approved_drug']:.4f} "
          f"(closest: {r['closest_approved_drug_chembl_id']}), "
          f"target_sim_dpp4={r['target_similarity_to_dpp4']:.4f}, "
          f"pipeline_score={r['pipeline_score']:.4f}, potency={r['potency_class']}")

out = {
    "methodology": (
        "3000 real DUD-E DPP4 blind-test leads (K-284) -> filtered to clean "
        "(leak-excluded) actives -> for each, max Tanimoto similarity vs all "
        "2111 real approved-drug structures fetched for K-293 (across all 133 "
        "curated targets, not just DPP4)."
    ),
    "novelty_threshold": _NOVELTY_THRESHOLD,
    "n_clean_actives_checked": n_total,
    "n_structurally_novel": n_novel,
    "pct_structurally_novel": round(100 * n_novel / n_total, 1),
    "pearson_r_target_similarity_vs_approved_drug_similarity": round(pearson_r, 4),
    "pearson_p": pearson_p,
    "results": results,
}
out_file = _OUT_DIR / "novelty_vs_known_drugs_analysis_result.json"
out_file.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved to {out_file}")
