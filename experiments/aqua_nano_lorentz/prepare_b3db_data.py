"""ISOLATED EXPERIMENT -- real B3DB data prep for aqua_nano_lorentz.

Not part of core/, never wired into production. Companion to
prepare_tox21_data.py, for the partner's direct request (25.08.2026):
adapt the AQUA Nano-Core Rust architecture (Lorentz attention + Gauss-
Seidel Linear Readout Head, proven on Tox21 Parts 5-13) to a SECOND,
genuinely different real dataset, as a from-scratch Rust/WASM candidate
for the sklearn RandomForest BBB-permeability classifier currently live
in core/cns_penetration_predictor.py (accuracy=0.8917, ROC-AUC=0.9593
on the same B3DB source, see core/ml_models/cns_penetration_metadata.json).

B3DB (theochem/B3DB, Scientific Data 2021) -- real, peer-reviewed,
7807-compound blood-brain-barrier permeability dataset. Downloaded
2026-08-25 from the same URL scripts/train_cns_penetration_models.py
uses: https://raw.githubusercontent.com/theochem/B3DB/master/B3DB/B3DB_classification.tsv

Deliberate, disclosed design choice: reuses the SAME 63-RDKit-descriptor
+ hyperboloid-embedding feature basis already proven on Tox21 (D_HEAD=64
= 1 computed x_0 + 63 real descriptors), NOT the 2048-bit Morgan
fingerprint the sklearn baseline actually trains on. This is an honest
trade: it tests whether the AQUA architecture itself generalizes to a
new, real, binary task (the goal the partner asked for), but it is NOT
a strictly identical-features comparison against the sklearn baseline --
that caveat must travel with every result this script produces.

Binary task (num_labels=1): 'BBB+' -> 1.0, 'BBB-' -> 0.0. No missing
labels in B3DB (unlike Tox21's sparse multi-task setup), so the mask
array is trivially all-1.0 -- kept only because run_readout_head_training_gs's
Rust signature requires one.
"""
import csv
import math
import statistics
from pathlib import Path

from rdkit import Chem

# Reuse Tox21's proven 63-descriptor computation + hyperboloid embedding --
# same D_HEAD=64, same _DESCRIPTOR_NAMES (RDKit's own fixed catalogue
# order), zero duplication of that logic.
from prepare_tox21_data import D_HEAD, N_DESC, compute_descriptors, hyperboloid_embed

B3DB_TSV = Path(__file__).parent.parent.parent / "data" / "b3db" / "B3DB_classification.tsv"


def load_valid_rows(limit_scan: int) -> list:
    rows = []
    with open(B3DB_TSV, encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for i, row in enumerate(reader):
            if i >= limit_scan:
                break
            label = row["BBB+/BBB-"].strip()
            if label not in ("BBB+", "BBB-"):
                continue
            mol = Chem.MolFromSmiles(row["SMILES"].strip())
            if mol is None:
                continue
            rows.append(row)
    return rows


def prepare_batch(n_train: int, n_holdout: int, scan_limit: int, split_seed: int = None):
    """Mirrors prepare_tox21_data.py's prepare_batch(), adapted for a single
    binary label instead of 12 sparse multi-task labels."""
    print(f"[INFO] Reading real B3DB data from {B3DB_TSV}")
    rows = load_valid_rows(limit_scan=scan_limit)
    print(f"[INFO] {len(rows)} RDKit-parseable, labeled molecules scanned")

    desc_matrix, kept_rows = [], []
    for row in rows:
        mol = Chem.MolFromSmiles(row["SMILES"].strip())
        vals = compute_descriptors(mol)
        if any(math.isnan(v) or math.isinf(v) for v in vals):
            continue
        desc_matrix.append(vals)
        kept_rows.append(row)
    rows = kept_rows
    print(f"[INFO] {len(rows)} molecules kept after dropping NaN/inf descriptor rows")

    means = [statistics.mean(d[i] for d in desc_matrix) for i in range(N_DESC)]
    stdevs = [statistics.pstdev(d[i] for d in desc_matrix) or 1.0 for i in range(N_DESC)]

    need = n_train + n_holdout
    if len(rows) < need:
        raise ValueError(f"only {len(rows)} usable rows, need {need}")

    if split_seed is not None:
        import random
        random.Random(split_seed).shuffle(rows)

    train_rows = rows[:n_train]
    holdout_rows = rows[n_train:n_train + n_holdout]

    def build_batch(rows_):
        inp, tgt, msk = [], [], []
        for row in rows_:
            mol = Chem.MolFromSmiles(row["SMILES"].strip())
            raw = compute_descriptors(mol)
            normed_63 = [(raw[i] - means[i]) / stdevs[i] for i in range(N_DESC)]
            inp.extend(hyperboloid_embed(normed_63))  # 1 token = D_HEAD values

            tgt.append(1.0 if row["BBB+/BBB-"].strip() == "BBB+" else 0.0)
            msk.append(1.0)  # B3DB has no missing labels
        return inp, tgt, msk

    train_inp, train_tgt, train_msk = build_batch(train_rows)
    hold_inp, hold_tgt, hold_msk = build_batch(holdout_rows)

    n_pos_train = sum(train_tgt)
    n_pos_hold = sum(hold_tgt)
    print(f"[INFO] TRAIN: {n_train} molecules, {int(n_pos_train)}/{n_train} "
          f"BBB+ ({100*n_pos_train/n_train:.1f}%)")
    print(f"[INFO] HOLDOUT: {n_holdout} molecules, {int(n_pos_hold)}/{n_holdout} "
          f"BBB+ ({100*n_pos_hold/n_holdout:.1f}%)")

    assert len(train_inp) == n_train * D_HEAD
    assert len(train_tgt) == len(train_msk) == n_train
    return (train_inp, train_tgt, train_msk, n_train,
            hold_inp, hold_tgt, hold_msk, n_holdout)
