"""
Trains the two real, leak-audited ML models behind CNS-penetration prediction:

  1. BBB permeability classifier — B3DB (theochem/B3DB, Scientific Data 2021),
     Morgan fingerprints (r=2, 2048 bit) + 8 RDKit descriptors, RandomForest.
  2. P-gp substrate classifier — ChEMBL bidirectional efflux-ratio assays
     across 6 ABCB1-family targets (human/rat/mouse ABCB1 + MDCK-MDR1),
     ER > 2 = substrate (FDA/ITC transporter-substrate convention), Morgan
     fingerprints alone, RandomForest.

Methodology replicated from docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md
sections 10-18 (§14 dataset for P-gp, §11.2's best-performing feature
combination for BBB). That investigation found the composite score
net_cns_score = P(BBB+) * (1 - P(pgp_substrate)) scores 4/6 (66.7%) on
compounds verified absent from BOTH training sets — strong on passive
diffusion and P-gp recognition, systematically wrong on LAT1-mediated
active influx transport (0/2, Methyldopa/Fluorodopa) because neither
model has any signal for that third, distinct mechanism.

Run inside the absolute-api container (has RDKit, sklearn, and internet
access to raw.githubusercontent.com + www.ebi.ac.uk):

    docker cp scripts/train_cns_penetration_models.py absolute-api:/tmp/train.py
    docker exec absolute-api python /tmp/train.py
    docker cp absolute-api:/app/core/ml_models/. core/ml_models/

Outputs to core/ml_models/:
    bbb_classifier.joblib
    pgp_substrate_classifier.joblib
    cns_penetration_metadata.json   (accuracy/AUC/dataset size/date, for
                                      honest disclosure in API responses)
"""
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split

from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors
from rdkit.Chem import rdFingerprintGenerator

OUT_DIR = Path(__file__).resolve().parent.parent / "core" / "ml_models"
OUT_DIR.mkdir(parents=True, exist_ok=True)

_FP_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)

# ChEMBL targets from PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md §14.1 —
# ABCB1 orthologs + one direct cell-line efflux assay; excludes
# CHEMBL2111404 (MDR1a/MDR1b mouse), which had 0 qualifying records.
PGP_TARGETS = [
    "CHEMBL4302",     # ABCB1 (human)
    "CHEMBL1075229",  # ABCB1 (rat)
    "CHEMBL3467",     # ABCB1 (mouse)
    "CHEMBL2573",     # ABCB1 (mouse, alt ID)
    "CHEMBL4296467",  # MDCK-MDR1 (cell line, standard efflux assay)
]

# Matches "Efflux ratio", "ER", "Ratio", "Papp ratio", "B/A" style
# standard_type strings while excluding inhibition-type assays (IC50, Ki,
# %inhibition) — the trap documented in report §12.1.
_RATIO_TYPE_RE = re.compile(r"(efflux.?ratio|^er$|ratio|papp.*b.*a|b.?a.?ratio)", re.I)
_EXCLUDE_TYPE_RE = re.compile(r"(ic50|ki$|inhibit|ec50)", re.I)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ══════════════════════════════════════════════════════════════════════════
# Featurization — shared by both models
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


def featurize_bbb(smiles_list):
    """Morgan fingerprint + 8 descriptors, concatenated (best variant, §11.2)."""
    feats, kept_idx = [], []
    for i, smi in enumerate(smiles_list):
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        feats.append(np.concatenate([morgan_fp(mol), descriptors_8(mol)]))
        kept_idx.append(i)
    return np.array(feats), kept_idx


def featurize_pgp(smiles_list):
    """Morgan fingerprint alone (matches §12-14 methodology)."""
    feats, kept_idx = [], []
    for i, smi in enumerate(smiles_list):
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        feats.append(morgan_fp(mol))
        kept_idx.append(i)
    return np.array(feats), kept_idx


# ══════════════════════════════════════════════════════════════════════════
# BBB dataset — B3DB
# ══════════════════════════════════════════════════════════════════════════

def fetch_b3db():
    log("Fetching B3DB classification TSV...")
    url = "https://raw.githubusercontent.com/theochem/B3DB/master/B3DB/B3DB_classification.tsv"
    with urllib.request.urlopen(url, timeout=60) as r:
        text = r.read().decode("utf-8")
    lines = text.strip().split("\n")
    header = lines[0].split("\t")
    smi_idx = header.index("SMILES")
    label_idx = header.index("BBB+/BBB-")

    smiles_raw, labels_raw = [], []
    for line in lines[1:]:
        cols = line.split("\t")
        if len(cols) <= max(smi_idx, label_idx):
            continue
        smi, label = cols[smi_idx].strip(), cols[label_idx].strip()
        if not smi or label not in ("BBB+", "BBB-"):
            continue
        smiles_raw.append(smi)
        labels_raw.append(1 if label == "BBB+" else 0)

    log(f"B3DB raw rows: {len(smiles_raw)}")

    # Canonicalize + dedupe (median vote on conflicting labels for the same
    # canonical structure, matching §11.1's strict-canonicalization approach).
    canon_map = {}
    for smi, lab in zip(smiles_raw, labels_raw):
        csmi = canonical_smiles(smi)
        if csmi is None:
            continue
        canon_map.setdefault(csmi, []).append(lab)

    smiles_final = list(canon_map.keys())
    labels_final = [1 if (sum(v) / len(v)) >= 0.5 else 0 for v in canon_map.values()]
    log(f"B3DB unique canonical compounds: {len(smiles_final)} "
        f"(BBB+={sum(labels_final)}, BBB-={len(labels_final)-sum(labels_final)})")
    return smiles_final, labels_final


# ══════════════════════════════════════════════════════════════════════════
# P-gp substrate dataset — ChEMBL efflux-ratio assays, 5 targets
# ══════════════════════════════════════════════════════════════════════════

def fetch_chembl_activities(target_id: str, attempts: int = 4):
    """Paginate through ALL activities for a target, return raw list of dicts.

    ISS-042 (10.11.2026): this used to `break` out of the pagination loop on
    any exception, so a single read timeout silently truncated the dataset --
    the caller then trained on the partial data and wrote metadata claiming
    the full dataset size (observed live: CHEMBL4302 cut off at offset 5000,
    P-gp n_total 1277 -> 605, and nothing but one log line said so). A
    training set is not something to guess at, so a page is retried with
    backoff and an unrecoverable page or a short final count raises.
    """
    activities = []
    offset = 0
    limit = 1000
    total = None
    while True:
        url = (f"https://www.ebi.ac.uk/chembl/api/data/activity.json"
               f"?target_chembl_id={target_id}&limit={limit}&offset={offset}")
        data = None
        for attempt in range(1, attempts + 1):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    data = json.loads(r.read())
                break
            except Exception as e:
                log(f"  ChEMBL page {target_id}@{offset} attempt {attempt}/{attempts} failed: {e!r}")
                if attempt == attempts:
                    raise RuntimeError(
                        f"ChEMBL fetch for {target_id} failed at offset {offset} after "
                        f"{attempts} attempts -- refusing to train on a truncated dataset"
                    ) from e
                time.sleep(2 ** attempt)
        batch = data.get("activities", [])
        activities.extend(batch)
        total = data.get("page_meta", {}).get("total_count", total or 0)
        offset += limit
        if offset >= total or not batch:
            break
    if total and len(activities) < total:
        raise RuntimeError(
            f"ChEMBL returned {len(activities)} of {total} activities for {target_id} "
            f"-- incomplete dataset, refusing to train"
        )
    return activities


def fetch_pgp_substrate_data():
    log("Fetching ChEMBL P-gp efflux-ratio data across 5 targets...")
    all_records = []
    for target in PGP_TARGETS:
        acts = fetch_chembl_activities(target)
        log(f"  {target}: {len(acts)} total activity records")
        for a in acts:
            stype = (a.get("standard_type") or "")
            if not _RATIO_TYPE_RE.search(stype) or _EXCLUDE_TYPE_RE.search(stype):
                continue
            val = a.get("standard_value")
            smi = a.get("canonical_smiles")
            cid = a.get("molecule_chembl_id")
            if val is None or smi is None or cid is None:
                continue
            try:
                val_f = float(val)
            except (TypeError, ValueError):
                continue
            units = (a.get("standard_units") or "").lower()
            # Ratio-type assays are dimensionless or '%' or 'ratio' — reject
            # anything reported in concentration units (nM/uM), which would
            # indicate this slipped past the type filter as an IC50-like assay.
            if units not in ("", "ratio", "%", "no unit"):
                continue
            all_records.append((cid, smi, val_f, target))
    log(f"Qualifying ratio-type records across all targets: {len(all_records)}")

    # Per-compound median ratio across all records/targets (dedup key = ChEMBL ID)
    by_cid = {}
    for cid, smi, val, target in all_records:
        by_cid.setdefault(cid, {"smiles": smi, "values": []})
        by_cid[cid]["values"].append(val)

    canon_map = {}  # canonical SMILES -> list of median-per-cid values
    for cid, rec in by_cid.items():
        csmi = canonical_smiles(rec["smiles"])
        if csmi is None:
            continue
        median_val = float(np.median(rec["values"]))
        canon_map.setdefault(csmi, []).append(median_val)

    smiles_final, labels_final = [], []
    for csmi, vals in canon_map.items():
        v = float(np.median(vals))
        smiles_final.append(csmi)
        labels_final.append(1 if v > 2.0 else 0)  # FDA/ITC ER>2 substrate convention

    log(f"P-gp unique canonical compounds: {len(smiles_final)} "
        f"(substrate={sum(labels_final)}, non-substrate={len(labels_final)-sum(labels_final)})")
    return smiles_final, labels_final


# ══════════════════════════════════════════════════════════════════════════
# Training
# ══════════════════════════════════════════════════════════════════════════

def train_and_eval(X, y, model_name: str):
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    clf = RandomForestClassifier(
        n_estimators=300, max_depth=None, random_state=42,
        class_weight="balanced", n_jobs=-1,
    )
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)
    y_proba = clf.predict_proba(X_test)[:, 1]
    acc = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, y_proba)
    log(f"{model_name}: held-out accuracy={acc:.4f}, ROC-AUC={auc:.4f} (n_test={len(y_test)})")

    # Refit on 100% of data for the production artifact — same practice the
    # original research used (§16.2 documents this explicitly as the reason
    # held-out metrics and real-compound spot-checks are NOT the same thing).
    clf_final = RandomForestClassifier(
        n_estimators=300, max_depth=None, random_state=42,
        class_weight="balanced", n_jobs=-1,
    )
    clf_final.fit(X, y)
    return clf_final, {"accuracy": round(float(acc), 4), "roc_auc": round(float(auc), 4),
                        "n_train": len(y_train), "n_test": len(y_test), "n_total": len(y)}


def main():
    import joblib

    log("=" * 70)
    log("Training BBB permeability classifier")
    log("=" * 70)
    bbb_smiles, bbb_labels = fetch_b3db()
    X_bbb, kept = featurize_bbb(bbb_smiles)
    y_bbb = np.array([bbb_labels[i] for i in kept])
    bbb_model, bbb_metrics = train_and_eval(X_bbb, y_bbb, "BBB")
    joblib.dump(bbb_model, OUT_DIR / "bbb_classifier.joblib")

    log("=" * 70)
    log("Training P-gp substrate classifier")
    log("=" * 70)
    pgp_smiles, pgp_labels = fetch_pgp_substrate_data()
    X_pgp, kept = featurize_pgp(pgp_smiles)
    y_pgp = np.array([pgp_labels[i] for i in kept])
    pgp_model, pgp_metrics = train_and_eval(X_pgp, y_pgp, "P-gp substrate")
    joblib.dump(pgp_model, OUT_DIR / "pgp_substrate_classifier.joblib")

    metadata = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "methodology_source": "docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md (sections 10-18)",
        "bbb_model": {
            **bbb_metrics,
            "dataset": "B3DB (theochem/B3DB, Scientific Data 2021)",
            "features": "Morgan fingerprint (r=2, 2048 bit) + 8 RDKit descriptors (MW, LogP, HBD, HBA, TPSA, RotBonds, RingCount, AromaticRings)",
            "algorithm": "RandomForestClassifier(n_estimators=300, class_weight=balanced)",
        },
        "pgp_model": {
            **pgp_metrics,
            "dataset": "ChEMBL bidirectional efflux-ratio assays, 5 ABCB1-family targets (human/rat/mouse ABCB1 + MDCK-MDR1)",
            "features": "Morgan fingerprint (r=2, 2048 bit)",
            "algorithm": "RandomForestClassifier(n_estimators=300, class_weight=balanced)",
            "label_threshold": "ER > 2 (FDA/ITC transporter-substrate convention)",
        },
        "known_limitations": [
            "LAT1-mediated active influx transport is a systematic, confirmed blind "
            "spot for the composite score (0/2 on leak-free real compounds: "
            "Methyldopa, Fluorodopa — see report section 18.3-18.4). Neither model "
            "has any training signal for this third CNS-penetration mechanism, "
            "distinct from both passive diffusion (BBB model) and P-gp efflux "
            "(P-gp model). Composite net_score = P(BBB+) * (1 - P(pgp_substrate)) "
            "can only ever multiply an already-low base permeability down for "
            "these compounds, never raise it to reflect active transport.",
            "Held-out accuracy/ROC-AUC above are computed on a stratified 20% "
            "split of each model's own training distribution, not on independent "
            "real compounds. The leak-free empirical validation (compounds "
            "verified absent from both training sets before testing) scored "
            "4/6 (66.7%): 3/3 hydrophilic/polar, 1/1 P-gp substrate, 0/2 LAT1 — "
            "see report section 17-18 for the exact compounds and reasoning.",
        ],
    }
    with open(OUT_DIR / "cns_penetration_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    log("=" * 70)
    log(f"Done. Artifacts written to {OUT_DIR}")
    log(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
