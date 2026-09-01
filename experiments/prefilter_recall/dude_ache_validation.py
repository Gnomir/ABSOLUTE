# -*- coding: utf-8 -*-
"""
K-198 (01.09.2026, audit/findings/K.md): first external, public-benchmark
validation of /pharma/screen's real scoring pipeline (core/
target_reference_screening.py's Tanimoto-to-curated-ChEMBL-actives term +
the generic druglikeness modulation in api/routes/pharma.py::
virtual_screening()) against DUD-E's "aces" (Acetylcholinesterase) target --
453 known actives, 26,250 property-matched decoys, dude.docking.org.

Reason this exists: partner (01.09.2026) -- "ми реально можемо перемогти,
якщо створимо новий більш потужний пре-фільтр... не залізом, не грошима,
а реальним винаходом" -- and correctly pointed out prior K-151-188/K-184/
K-185 recall work never validated against an external, independently-
labeled public benchmark, only internal synthetic tests. This script is
that first honest check.

Reproduces the EXACT binding_energy formula from api/routes/pharma.py's
virtual_screening() (lines ~1057-1064) offline, since DUD-E gives only
SMILES and that endpoint requires the caller to already supply MW/logP/
HBD/HBA/rotatable_bonds (computed here via RDKit, same descriptors a real
client would compute before calling the real endpoint). The amplitude
term `amp` is a SINGLE scalar computed once per request from the batch
size (n compounds), not per-molecule -- confirmed by reading virtual_
screening() itself -- so it is a constant multiplier here and provably
cannot affect ranking (AUC/enrichment) within one batch; hardcoded to 1.0.

Metrics: ROC-AUC and Enrichment Factor at 1%/5%/10% (EF1%/EF5%/EF10%),
the standard currency for virtual-screening prefilter quality in the
field (matches DUD-E's own published methodology). Also checks reference-
set/DUD-E-actives overlap explicitly -- if our 150-compound curated ChEMBL
AChE reference set has ANY of the same compounds as DUD-E's 453 actives,
that is data leakage and must be disclosed, not silently ignored.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, Crippen, Lipinski

RDLogger.DisableLog("rdApp.*")  # DUD-E SMILES include some RDKit-unparseable edge cases; suppress noisy warnings

import os as _os

# K-199 (01.09.2026): parametrized to re-run against any DUD-E target that
# also exists in our curated set (core/target_reference_screening.py's
# known_targets()) -- originally hardcoded to "aces"/"ache" only (K-198).
# Usage: python dude_ache_validation.py [dude_folder_name] [our_target_key]
_DUDE_FOLDER = sys.argv[1] if len(sys.argv) > 1 else "dude_aces"
_TARGET = sys.argv[2] if len(sys.argv) > 2 else "ache"

_DUDE_DIR = Path(_os.environ.get("TEMP", "/tmp")) / _DUDE_FOLDER
_ACTIVES_FILE = _DUDE_DIR / "actives_final.ism"
_DECOYS_FILE = _DUDE_DIR / "decoys_final.ism"
# K-205 (01.09.2026): a LIT-PCBA run against target "esr1" collided with
# and silently overwrote the existing DUD-E "esr1" result file (same
# _TARGET, different source benchmark) -- restored from git after the
# fact. Keep the existing dude_{target}_... filename (backward compatible
# with all committed DUD-E results) only when the source folder is
# actually a dude_* one; any other benchmark folder (e.g. litpcba_*) gets
# its own folder-prefixed filename so it can never collide again.
if _DUDE_FOLDER.startswith("dude_"):
    _OUT_FILE = Path(__file__).resolve().parent / f"dude_{_TARGET}_validation_result.json"
else:
    _OUT_FILE = Path(__file__).resolve().parent / f"{_DUDE_FOLDER}_{_TARGET}_validation_result.json"


def _load_ism(path: Path, label: int) -> list:
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            smiles, mol_id = parts[0], parts[1]
            rows.append({"smiles": smiles, "id": mol_id, "label": label})
    return rows


def _descriptors(smiles: str):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return {
        "mw": Descriptors.MolWt(mol),
        "logp": Crippen.MolLogP(mol),
        "hbd": Lipinski.NumHDonors(mol),
        "hba": Lipinski.NumHAcceptors(mol),
        "rb": Lipinski.NumRotatableBonds(mol),
    }


def _enrichment_factor(sorted_labels: np.ndarray, frac: float) -> float:
    """EF@frac = (actives found in top frac%) / (frac% * total_actives_expected_at_random)."""
    n = len(sorted_labels)
    k = max(1, int(round(n * frac)))
    top_hits = sorted_labels[:k].sum()
    total_actives = sorted_labels.sum()
    if total_actives == 0:
        return 0.0
    expected_random = k * (total_actives / n)
    return float(top_hits / expected_random) if expected_random > 0 else 0.0


def _roc_auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Rank-based AUC (Mann-Whitney U), no sklearn dependency needed."""
    order = np.argsort(scores)
    ranks = np.empty_like(order, dtype=np.float64)
    ranks[order] = np.arange(1, len(scores) + 1)
    n_pos = labels.sum()
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    sum_ranks_pos = ranks[labels == 1].sum()
    auc = (sum_ranks_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)
    return float(auc)


def main():
    print("Loading DUD-E aces (ACHE) actives/decoys...")
    rows = _load_ism(_ACTIVES_FILE, 1) + _load_ism(_DECOYS_FILE, 0)
    print(f"  {sum(r['label'] for r in rows)} actives, "
          f"{len(rows) - sum(r['label'] for r in rows)} decoys, {len(rows)} total")

    # ── Leakage check: do our curated ChEMBL AChE reference compounds
    # overlap with DUD-E's own actives set? The joblib payload only stores
    # Morgan fingerprints, not raw SMILES (confirmed live), so this checks
    # for an EXACT fingerprint match (Tanimoto=1.0) between each of the 150
    # reference compounds and each of the 453 DUD-E actives -- strong
    # evidence of the same or a near-identical molecule (radius-2/2048-bit
    # Morgan fingerprints essentially never collide for different molecules
    # at this scale). This is a proxy, not a perfect identity check (two
    # distinct molecules could theoretically share a fingerprint), but is
    # the best available given the stored data shape.
    import core.target_reference_screening as tref
    tref._load()
    ref_entry = tref._data[_TARGET]
    ref_fps = ref_entry["fingerprints"].astype(bool)  # (150, 2048)

    print("Computing RDKit descriptors for all compounds...")
    t0 = time.perf_counter()
    valid_rows = []
    for r in rows:
        d = _descriptors(r["smiles"])
        if d is None:
            continue
        r.update(d)
        valid_rows.append(r)
    n_unparseable = len(rows) - len(valid_rows)
    print(f"  {len(valid_rows)} parsed OK, {n_unparseable} unparseable by RDKit "
          f"(excluded, not silently kept) -- {time.perf_counter()-t0:.1f}s")

    print("Checking reference-set / DUD-E-actives fingerprint overlap (leakage check)...")
    active_rows = [r for r in valid_rows if r["label"] == 1]
    leaked_ids = set()
    for r in active_rows:
        mol = Chem.MolFromSmiles(r["smiles"])
        afp = tref._morgan_fp(mol).astype(bool)
        # Exact fingerprint match against ANY of the 150 reference compounds
        if np.any(np.all(ref_fps == afp, axis=1)):
            leaked_ids.add(r["id"])
    exact_match_count = len(leaked_ids)
    overlap_info = {
        "method": "exact Morgan(radius=2,2048bit) fingerprint match, ref vs DUD-E actives",
        "dude_actives_checked": len(active_rows),
        "ref_set_size": int(ref_fps.shape[0]),
        "exact_fingerprint_matches": exact_match_count,
        "pct_of_dude_actives_overlapping_ref_set": round(100.0 * exact_match_count / len(active_rows), 2) if active_rows else 0.0,
    }
    print(f"  {exact_match_count}/{len(active_rows)} DUD-E actives exactly match a "
          f"reference-set fingerprint ({overlap_info['pct_of_dude_actives_overlapping_ref_set']}%)")

    print("Scoring via core.target_reference_screening (real /pharma/screen signal)...")
    t0 = time.perf_counter()
    smiles_list = [r["smiles"] for r in valid_rows]
    sims = tref.target_similarity_scores_batch(smiles_list, _TARGET)
    print(f"  {time.perf_counter()-t0:.2f}s for {len(smiles_list)} compounds")

    labels = np.array([r["label"] for r in valid_rows], dtype=np.int32)
    mw = np.array([r["mw"] for r in valid_rows], dtype=np.float32)
    logp = np.array([r["logp"] for r in valid_rows], dtype=np.float32)
    hbd = np.array([r["hbd"] for r in valid_rows], dtype=np.float32)
    hba = np.array([r["hba"] for r in valid_rows], dtype=np.float32)
    rb = np.array([r["rb"] for r in valid_rows], dtype=np.float32)
    similarity = np.array([s["similarity"] if s else 0.0 for s in sims], dtype=np.float32)
    n_matched = sum(1 for s in sims if s is not None)
    print(f"  target_similarity_scores_batch matched {n_matched}/{len(sims)} "
          f"(target_key resolution + RDKit parse succeeded)")

    # ── EXACT formula from api/routes/pharma.py::virtual_screening() ────
    lipinski_mask = (mw <= 500) & (logp <= 5) & (hbd <= 5) & (hba <= 10)
    lipinski_penalty = np.where(lipinski_mask, 0.0, 0.3).astype(np.float32)
    mw_factor = np.log1p(mw) / np.log1p(500.0)
    logp_factor = np.maximum(0.0, 1.0 - np.abs(logp - 2.5) / 5.0)

    sim_term = 0.3 + 0.7 * similarity
    mw_term = np.maximum(mw_factor, 0.0) ** 0.3
    logp_term = np.maximum(logp_factor, 0.0) ** 0.3
    lip_term = 1.0 - lipinski_penalty * 0.5
    flex_term = 1.0 - np.minimum(rb * 0.05, 0.3) * 0.5
    amp = 1.0  # single scalar per-request in the real endpoint -- proven not
               # to affect within-batch ranking (see module docstring above)
    binding_energy = -(amp * 12.0 * sim_term * mw_term * logp_term * lip_term * flex_term)

    # More negative binding_energy = "better" hit in the real endpoint's
    # convention (hit_mask = binding_energies <= threshold) -- so sort
    # ascending (most negative first) for ranking.
    order_full = np.argsort(binding_energy)
    sorted_labels_full = labels[order_full]

    # Baseline 1: raw similarity alone (no druglikeness modulation)
    order_sim_only = np.argsort(-similarity)  # descending similarity = best first
    sorted_labels_sim = labels[order_sim_only]

    # Baseline 2: naive random-equivalent (shuffle) -- sanity floor, EF should be ~1.0
    rng = np.random.RandomState(42)
    shuffled = labels.copy()
    rng.shuffle(shuffled)

    def _summarize(sorted_labels, name):
        return {
            "name": name,
            "ef_1pct": _enrichment_factor(sorted_labels, 0.01),
            "ef_5pct": _enrichment_factor(sorted_labels, 0.05),
            "ef_10pct": _enrichment_factor(sorted_labels, 0.10),
        }

    # _roc_auc()'s Mann-Whitney formula assumes the standard convention
    # "higher raw score = more likely positive/active" -- binding_energy is
    # the OPPOSITE (more negative = better hit, per hit_mask = energy <=
    # threshold), so it must be negated before passing in; similarity is
    # already "higher = better" so it goes in as-is. (First run of this
    # script had both signs backwards -- caught because EF (unambiguous,
    # >>1 = real enrichment) and AUC (<0.5 = anti-enrichment) contradicted
    # each other, which is what surfaced the bug -- see K-198.)
    result_full = _summarize(sorted_labels_full, "full_binding_energy_formula")
    result_full["roc_auc"] = _roc_auc(-binding_energy, labels)
    result_sim = _summarize(sorted_labels_sim, "raw_tanimoto_similarity_only")
    result_sim["roc_auc"] = _roc_auc(similarity, labels)
    result_random = _summarize(shuffled, "random_shuffle_sanity_floor")
    result_random["roc_auc"] = 0.5

    # ── Leakage-excluded control: drop the 34 DUD-E actives that exactly
    # match a reference-set fingerprint (34/453 = 7.5%), re-score with the
    # remaining actives + all 26,250 decoys. If AUC/EF collapse toward
    # random here, the numbers above were mostly measuring memorization of
    # the reference set, not real generalization -- must be disclosed
    # either way, not just when it's convenient.
    id_array = np.array([r["id"] for r in valid_rows])
    keep_mask = ~np.isin(id_array, list(leaked_ids))
    labels_ex = labels[keep_mask]
    similarity_ex = similarity[keep_mask]
    binding_energy_ex = binding_energy[keep_mask]
    order_full_ex = np.argsort(binding_energy_ex)
    order_sim_ex = np.argsort(-similarity_ex)
    result_full_ex = _summarize(labels_ex[order_full_ex], "full_binding_energy_formula__leakage_excluded")
    result_full_ex["roc_auc"] = _roc_auc(-binding_energy_ex, labels_ex)
    result_sim_ex = _summarize(labels_ex[order_sim_ex], "raw_tanimoto_similarity_only__leakage_excluded")
    result_sim_ex["roc_auc"] = _roc_auc(similarity_ex, labels_ex)
    print(f"\nLeakage-excluded control ({int(labels_ex.sum())} actives, "
          f"{keep_mask.sum() - int(labels_ex.sum())} decoys):")
    print(f"  similarity-only AUC: {result_sim_ex['roc_auc']:.4f} "
          f"(full set was {result_sim['roc_auc']:.4f})")
    print(f"  full-formula AUC:    {result_full_ex['roc_auc']:.4f} "
          f"(full set was {result_full['roc_auc']:.4f})")

    # ── Ablation: which term(s) of the full formula destroy the real
    # similarity signal? Full formula = sim_term * mw_term * logp_term *
    # lip_term * flex_term. Test dropping each non-similarity term one at
    # a time (leakage-excluded set, the honest one).
    mw_ex, logp_ex, lip_ex, flex_ex = mw_term[keep_mask], logp_term[keep_mask], lip_term[keep_mask], flex_term[keep_mask]
    sim_ex_raw = similarity[keep_mask]
    sim_term_ex = 0.3 + 0.7 * sim_ex_raw
    ablations = {
        "sim_x_lip_only": sim_term_ex * lip_ex,
        "sim_x_mw_only": sim_term_ex * mw_ex,
        "sim_x_logp_only": sim_term_ex * logp_ex,
        "sim_x_flex_only": sim_term_ex * flex_ex,
        "sim_x_lip_x_flex": sim_term_ex * lip_ex * flex_ex,
        # K-199 candidate fix: drop the two harmful terms (logp_term,
        # lip_term), keep the two harmless ones (mw_term, flex_term).
        "PROPOSED_sim_x_mw_x_flex": sim_term_ex * mw_ex * flex_ex,
    }
    ablation_results = []
    for name, score in ablations.items():
        order = np.argsort(-score)
        r = _summarize(labels_ex[order], name)
        r["roc_auc"] = _roc_auc(score, labels_ex)
        ablation_results.append(r)
        print(f"  ablation {name:20s} AUC={r['roc_auc']:.4f}  EF1%={r['ef_1pct']:.1f}")

    out = {
        "target": f"{_TARGET} (DUD-E folder '{_DUDE_FOLDER}')",
        "dude_source": f"http://dude.docking.org/targets/{_DUDE_FOLDER.replace('dude_', '')}/",
        "n_actives": int(labels.sum()),
        "n_decoys": int(len(labels) - labels.sum()),
        "n_total_scored": int(len(labels)),
        "n_unparseable_excluded": n_unparseable,
        "reference_set_leakage_check": overlap_info,
        "results": [result_full, result_sim, result_random, result_full_ex, result_sim_ex] + ablation_results,
        "formula_source": "api/routes/pharma.py::virtual_screening() lines ~945-1064, reproduced exactly",
        "note": ("EF (enrichment factor) = how many more actives than random you find "
                 "in the top X% of the ranked list. EF=1.0 is random; higher is better. "
                 "ROC-AUC 0.5 = random, 1.0 = perfect."),
    }
    _OUT_FILE.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    print(f"\nWritten to {_OUT_FILE}")


if __name__ == "__main__":
    main()
