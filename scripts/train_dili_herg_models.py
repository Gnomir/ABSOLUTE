"""
Trains two real, leak-audited ML models to replace the rule-based heuristics
in api/routes/pharma.py::predict_admet() (_herg_risk_level, hep_score) —
the two ADMET endpoints most consistently named in the literature as the
leading causes of Phase II/III clinical failure and post-market withdrawal
(see docs/reports/PHARMA_COMPETITIVE_ANALYSIS_2026-08-10.md).

  1. hERG cardiotoxicity classifier — ChEMBL target CHEMBL240 (human hERG /
     KCNH2), IC50 assays. Blocker threshold IC50 <= 10 uM, matching the
     Redfern et al. 2003 safety-margin convention already cited in
     _herg_risk_level()'s own docstring. Morgan fingerprint alone (matches
     the P-gp model's feature choice — hERG blockade correlates strongly
     with the lipophilic-basic-amine pharmacophore, a purely structural
     signal).

  2. DILI (drug-induced liver injury) classifier — DILI_Goldstandard_1111
     (Seal et al., srijitseal/DILI repo — DILIst-refined FDA DILIrank),
     1111 compounds, binary TOXICITY label. Morgan fingerprint + 8 RDKit
     descriptors (matches the BBB model's feature choice — DILI mechanisms
     are heterogeneous: mitochondrial toxicity, BSEP inhibition, reactive
     metabolites, immune-mediated — a broader feature set than FP-alone is
     the literature-supported choice here).

Same methodology, same honesty discipline as scripts/train_cns_penetration_models.py:
held-out 20% split for real accuracy/AUC numbers, refit on 100% for the
production artifact, metadata.json documents both plus known limitations.

Run inside the absolute-api container (has RDKit, sklearn, and internet
access to raw.githubusercontent.com + www.ebi.ac.uk):

    docker cp scripts/train_dili_herg_models.py absolute-api:/tmp/train.py
    docker exec absolute-api python /tmp/train.py
    docker cp absolute-api:/app/core/ml_models/. core/ml_models/
"""
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, roc_auc_score, brier_score_loss
from sklearn.model_selection import train_test_split

from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors
from rdkit.Chem import rdFingerprintGenerator

OUT_DIR = Path(__file__).resolve().parent.parent / "core" / "ml_models"
OUT_DIR.mkdir(parents=True, exist_ok=True)

_FP_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)

HERG_TARGET = "CHEMBL240"       # human hERG / KCNH2
HERG_BLOCKER_UM = 10.0          # IC50 <= 10 uM -> blocker (Redfern 2003)

# K-382 follow-up (22.09.2026): cv=5 pushed herg_classifier.joblib to
# 104.5MB, over GitHub's hard 100MB-per-file push limit (confirmed live --
# `git push` rejected with GH001). compress=9 alone only got to 99.6MB,
# too close to the ceiling to be a safe margin. cv=3 (partner-confirmed
# tradeoff) keeps CalibratedClassifierCV's real benefit (K-382's fix
# depends on it, not on the exact fold count) at a safely smaller size.
_CV_FOLDS = 3

DILI_URL = ("https://raw.githubusercontent.com/srijitseal/DILI/main/data/"
            "DILI_Goldstandard_1111.csv")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ══════════════════════════════════════════════════════════════════════════
# Featurization — shared helpers
# ══════════════════════════════════════════════════════════════════════════

def canonical_smiles(smiles: str):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return Chem.MolToSmiles(mol, canonical=True)


def descriptors_8(mol) -> np.ndarray:
    """MW, LogP, HBD, HBA, TPSA, RotatableBonds, RingCount, AromaticRings."""
    return np.array([
        Descriptors.MolWt(mol),
        Descriptors.MolLogP(mol),
        rdMolDescriptors.CalcNumHBD(mol),
        rdMolDescriptors.CalcNumHBA(mol),
        rdMolDescriptors.CalcTPSA(mol),
        rdMolDescriptors.CalcNumRotatableBonds(mol),
        rdMolDescriptors.CalcNumRings(mol),
        rdMolDescriptors.CalcNumAromaticRings(mol),
    ], dtype=float)


def morgan_fp(mol) -> np.ndarray:
    fp = _FP_GEN.GetFingerprint(mol)
    arr = np.zeros((2048,), dtype=np.int8)
    for idx in fp.GetOnBits():
        arr[idx] = 1
    return arr


def featurize_fp_plus_desc(smiles_list):
    """Morgan fingerprint + 8 descriptors (DILI model)."""
    feats, kept_idx = [], []
    for i, smi in enumerate(smiles_list):
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        feats.append(np.concatenate([morgan_fp(mol), descriptors_8(mol)]))
        kept_idx.append(i)
    return np.array(feats), kept_idx


def featurize_fp_only(smiles_list):
    """Morgan fingerprint alone (hERG model)."""
    feats, kept_idx = [], []
    for i, smi in enumerate(smiles_list):
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        feats.append(morgan_fp(mol))
        kept_idx.append(i)
    return np.array(feats), kept_idx


# ══════════════════════════════════════════════════════════════════════════
# hERG dataset — ChEMBL CHEMBL240, IC50 assays
# ══════════════════════════════════════════════════════════════════════════

def fetch_chembl_activities(target_id: str, standard_type: str):
    activities = []
    offset = 0
    limit = 1000
    while True:
        url = (f"https://www.ebi.ac.uk/chembl/api/data/activity.json"
               f"?target_chembl_id={target_id}&standard_type={standard_type}"
               f"&limit={limit}&offset={offset}")
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.loads(r.read())
        except Exception as e:
            log(f"  ChEMBL fetch failed for {target_id} at offset {offset}: {e!r}")
            break
        batch = data.get("activities", [])
        activities.extend(batch)
        total = data.get("page_meta", {}).get("total_count", 0)
        offset += limit
        if offset >= total or not batch:
            break
    return activities


def fetch_herg_data():
    log(f"Fetching ChEMBL hERG ({HERG_TARGET}) IC50 activity records...")
    acts = fetch_chembl_activities(HERG_TARGET, "IC50")
    log(f"  {HERG_TARGET}: {len(acts)} total IC50 activity records")

    by_cid = {}
    for a in acts:
        val = a.get("standard_value")
        smi = a.get("canonical_smiles")
        cid = a.get("molecule_chembl_id")
        units = (a.get("standard_units") or "").lower()
        if val is None or smi is None or cid is None:
            continue
        if units != "nm":
            continue
        try:
            val_nm = float(val)
        except (TypeError, ValueError):
            continue
        if val_nm <= 0:
            continue
        by_cid.setdefault(cid, {"smiles": smi, "values_nm": []})
        by_cid[cid]["values_nm"].append(val_nm)
    log(f"Qualifying nM IC50 records, unique compound IDs: {len(by_cid)}")

    canon_map = {}
    for cid, rec in by_cid.items():
        csmi = canonical_smiles(rec["smiles"])
        if csmi is None:
            continue
        median_nm = float(np.median(rec["values_nm"]))
        canon_map.setdefault(csmi, []).append(median_nm)

    smiles_final, labels_final = [], []
    for csmi, vals in canon_map.items():
        median_nm = float(np.median(vals))
        um = median_nm / 1000.0
        smiles_final.append(csmi)
        labels_final.append(1 if um <= HERG_BLOCKER_UM else 0)  # 1 = blocker

    log(f"hERG unique canonical compounds: {len(smiles_final)} "
        f"(blocker={sum(labels_final)}, non-blocker={len(labels_final)-sum(labels_final)})")
    return smiles_final, labels_final


# ══════════════════════════════════════════════════════════════════════════
# DILI dataset — DILI_Goldstandard_1111 (Seal et al., srijitseal/DILI)
# ══════════════════════════════════════════════════════════════════════════

def fetch_dili_data():
    log("Fetching DILI_Goldstandard_1111.csv...")
    with urllib.request.urlopen(DILI_URL, timeout=60) as r:
        text = r.read().decode("utf-8")
    lines = text.strip().split("\n")
    header = lines[0].split(",")
    smi_idx = header.index("smiles_r")
    label_idx = header.index("TOXICITY")

    smiles_raw, labels_raw = [], []
    for line in lines[1:]:
        # TOXICITY / rank columns are plain ints, no embedded commas in this
        # file's SMILES column (checked: uses '_r' RDKit-canonical SMILES,
        # no quoting needed) — simple split is safe here.
        cols = line.split(",")
        if len(cols) <= max(smi_idx, label_idx):
            continue
        smi, label = cols[smi_idx].strip(), cols[label_idx].strip()
        if not smi or label not in ("0", "1"):
            continue
        smiles_raw.append(smi)
        labels_raw.append(int(label))

    log(f"DILI raw rows: {len(smiles_raw)}")

    canon_map = {}
    for smi, lab in zip(smiles_raw, labels_raw):
        csmi = canonical_smiles(smi)
        if csmi is None:
            continue
        canon_map.setdefault(csmi, []).append(lab)

    smiles_final = list(canon_map.keys())
    labels_final = [1 if (sum(v) / len(v)) >= 0.5 else 0 for v in canon_map.values()]
    log(f"DILI unique canonical compounds: {len(smiles_final)} "
        f"(DILI+={sum(labels_final)}, DILI-={len(labels_final)-sum(labels_final)})")
    return smiles_final, labels_final


# ══════════════════════════════════════════════════════════════════════════
# Training
# ══════════════════════════════════════════════════════════════════════════

def train_and_eval(X, y, model_name: str, calibration_method: str):
    """K-382 (22.09.2026, audit/findings/K.md): wraps the RandomForest in
    CalibratedClassifierCV -- root-cause fix for K-381's finding (6 real
    leak-free compounds tested, 2 confirmed false positives, ALL 6 never
    got a LOW rating even for LiverTox-E-clean compounds). RandomForest
    predict_proba() is a raw tree-vote fraction, not a calibrated
    probability -- a well-documented sklearn limitation (this is exactly
    why CalibratedClassifierCV exists) -- and K-381 additionally found the
    DILI training set itself is 64.4%/35.6% class-imbalanced (716/395 of
    1111), which skews the raw vote fraction toward the majority (toxic)
    class even under class_weight="balanced" (that only reweights the
    LOSS during split selection, not the final probability calibration).

    method='isotonic' for hERG (14203 compounds, large enough per-fold
    calibration sets for isotonic's flexible, non-parametric fit) vs.
    'sigmoid' (Platt scaling) for DILI (1111 compounds -- standard ML
    guidance is isotonic needs >1000+ calibration points to avoid
    overfitting the calibration curve itself; DILI's ~178-per-fold
    calibration set is well under that, so the more constrained/robust
    sigmoid fit is the defensible choice here)."""
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    base_clf = RandomForestClassifier(
        n_estimators=300, max_depth=None, random_state=42,
        class_weight="balanced", n_jobs=-1,
    )
    # Uncalibrated baseline on the SAME split -- honest before/after, not
    # just asserted.
    base_clf.fit(X_train, y_train)
    y_proba_uncal = base_clf.predict_proba(X_test)[:, 1]
    brier_uncal = brier_score_loss(y_test, y_proba_uncal)

    clf = CalibratedClassifierCV(
        RandomForestClassifier(
            n_estimators=300, max_depth=None, random_state=42,
            class_weight="balanced", n_jobs=-1,
        ),
        method=calibration_method, cv=_CV_FOLDS,
    )
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)
    y_proba = clf.predict_proba(X_test)[:, 1]
    acc = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, y_proba)
    brier_cal = brier_score_loss(y_test, y_proba)
    log(f"{model_name}: held-out accuracy={acc:.4f}, ROC-AUC={auc:.4f} "
        f"(n_test={len(y_test)}), Brier uncalibrated={brier_uncal:.4f} -> "
        f"calibrated={brier_cal:.4f} ({calibration_method})")

    clf_final = CalibratedClassifierCV(
        RandomForestClassifier(
            n_estimators=300, max_depth=None, random_state=42,
            class_weight="balanced", n_jobs=-1,
        ),
        method=calibration_method, cv=_CV_FOLDS,
    )
    clf_final.fit(X, y)
    return clf_final, {
        "accuracy": round(float(acc), 4), "roc_auc": round(float(auc), 4),
        "brier_score_uncalibrated": round(float(brier_uncal), 4),
        "brier_score_calibrated": round(float(brier_cal), 4),
        "calibration_method": calibration_method,
        "n_train": len(y_train), "n_test": len(y_test), "n_total": len(y),
    }


def main():
    import joblib

    log("=" * 70)
    log("Training hERG cardiotoxicity classifier")
    log("=" * 70)
    herg_smiles, herg_labels = fetch_herg_data()
    X_herg, kept = featurize_fp_only(herg_smiles)
    y_herg = np.array([herg_labels[i] for i in kept])
    herg_model, herg_metrics = train_and_eval(X_herg, y_herg, "hERG", "isotonic")
    joblib.dump(herg_model, OUT_DIR / "herg_classifier.joblib", compress=9)

    log("=" * 70)
    log("Training DILI (hepatotoxicity) classifier")
    log("=" * 70)
    dili_smiles, dili_labels = fetch_dili_data()
    X_dili, kept = featurize_fp_plus_desc(dili_smiles)
    y_dili = np.array([dili_labels[i] for i in kept])
    dili_model, dili_metrics = train_and_eval(X_dili, y_dili, "DILI", "sigmoid")
    joblib.dump(dili_model, OUT_DIR / "dili_classifier.joblib", compress=9)

    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "methodology_source": (
            "Same pattern as scripts/train_cns_penetration_models.py "
            "(session 2026-08-03/09) — held-out 20% split for honest metrics, "
            "refit on 100% for production artifact. K-382 (22.09.2026, "
            "audit/findings/K.md): added CalibratedClassifierCV (isotonic for "
            "hERG, sigmoid/Platt for DILI's smaller dataset) -- root-cause fix "
            "for K-381's finding that raw RandomForest predict_proba() is an "
            "uncalibrated tree-vote fraction, not a true probability, and "
            "rarely/never returns a LOW rating even for objectively clean "
            "compounds (LiverTox likelihood score E)."
        ),
        "herg_model": {
            **herg_metrics,
            "dataset": f"ChEMBL {HERG_TARGET} (human hERG/KCNH2) IC50 assays",
            "features": "Morgan fingerprint (r=2, 2048 bit)",
            "algorithm": "CalibratedClassifierCV(RandomForestClassifier(n_estimators=300, "
                          "class_weight=balanced), method=isotonic, cv=3)",
            "label_threshold": f"IC50 <= {HERG_BLOCKER_UM} uM = blocker (Redfern et al. 2003 "
                                "safety-margin convention, same source already cited in "
                                "_herg_risk_level()'s docstring)",
        },
        "dili_model": {
            **dili_metrics,
            "dataset": "DILI_Goldstandard_1111 (Seal et al., srijitseal/DILI repo — "
                       "DILIst-refined FDA DILIrank, 1111 FDA approved/investigational/"
                       "experimental/withdrawn drugs)",
            "dili_class_balance": "716/1111 (64.4%) TOXICITY=1, 395/1111 (35.6%) "
                                   "TOXICITY=0 -- K-381's live-verified root cause of the "
                                   "pre-calibration MEDIUM/HIGH bias (class_weight=balanced "
                                   "reweights the training LOSS, not the final probability "
                                   "scale, which still reflects this imbalance).",
            "features": "Morgan fingerprint (r=2, 2048 bit) + 8 RDKit descriptors "
                       "(MW, LogP, HBD, HBA, TPSA, RotBonds, RingCount, AromaticRings)",
            "algorithm": "CalibratedClassifierCV(RandomForestClassifier(n_estimators=300, "
                          "class_weight=balanced), method=sigmoid, cv=3)",
            "label": "TOXICITY column, DILIst-classification-derived binary DILI concern",
        },
        "known_limitations": [
            "Held-out accuracy/ROC-AUC above are computed on a stratified 20% split of "
            "each model's own training distribution, not on independent real compounds "
            "verified absent from training data. K-377/K-381 (audit/findings/K.md, "
            "21-22.09.2026) DID run a real leak-free spot-check since this note was "
            "first written -- 6 compounds confirmed absent from both training sets via "
            "live ChEMBL/DILI-CSV membership checks, real classification sourced from "
            "FDA labels and LiverTox (NIH) likelihood scores, not memory. n=6 is still "
            "too small for a rigorous statistical estimate (15-20+ needed).",
            "DILI mechanisms are heterogeneous (mitochondrial toxicity, BSEP inhibition, "
            "reactive metabolite formation, immune-mediated/idiosyncratic) — a single "
            "structure-only classifier cannot distinguish which mechanism applies, only "
            "whether the compound resembles known-DILI structures overall. Idiosyncratic "
            "DILI (immune-mediated, dose-independent, often the hardest real-world case) "
            "is the least likely mechanism to be captured by molecular structure alone.",
            "hERG IC50 <= 10 uM is a screening-safety-margin convention, not a strict "
            "biological threshold — compounds near the cutoff should not be read as a "
            "hard pass/fail; the model's own probability score (p_herg_blocker) is more "
            "informative than the binary label alone.",
            "Calibration (K-382) corrects the PROBABILITY SCALE (Brier score, "
            "predict_proba trustworthiness) -- it does not and cannot improve the "
            "model's underlying DISCRIMINATION ability (ROC-AUC), which is bounded by "
            "the training data's real information content. A structurally atypical "
            "compound can still be miscategorized; calibration only ensures that when "
            "the model says 'p=0.3', that number means what it says.",
        ],
    }
    with open(OUT_DIR / "dili_herg_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    log("=" * 70)
    log(f"Done. Artifacts written to {OUT_DIR}")
    log(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
