"""ISOLATED EXPERIMENT -- multi-token B3DB prep, the first data pipeline in
this project that actually feeds the Lorentz attention something to attend to.

WHY THIS FILE EXISTS (verified live 2026-08-26, three independent checks):

Every AQUA training run so far -- Tox21 Parts 5-13 AND B3DB Parts 14-16 --
used seq_len=1. At seq_len=1 the attention block degenerates completely:
one query, one key, one value, so the softmax weight is 1.0 by construction
and the output is just the value projection. Proven two ways:

  1. Fully randomizing w_q and w_k (into a different value range entirely)
     leaves every prediction bit-identical -- max abs diff exactly 0.0.
  2. A hand-written formula containing NO attention at all,
     sigmoid(normalize(x @ W_v) . w_out + b_out), reproduces the Rust
     model's output to 6.5e-08 (pure f32 rounding).

So the "Lorentz attention / hyperboloid / Poincare" machinery has been
mathematically inert in every run to date: those runs trained a normalized
LINEAR model. That is the real reason the holdout ROC-AUC plateaus near
0.89 while the sklearn RandomForest baseline reaches 0.9593 -- a model-class
ceiling, not a hyperparameter that was never found. At seq_len=2 the same
randomization test moves predictions by up to 0.229, i.e. the attention is
genuinely live there.

THE DESIGN: one molecule -> SEQ_LEN tokens, each token a DIFFERENT group of
63 real RDKit descriptors, each group z-scored on its own statistics and
then hyperboloid-embedded (x_0 = sqrt(1 + sum x_i^2)) so it lands on the
upper sheet the Lorentz inner product assumes. RDKit exposes 217
descriptors in this venv and the pipeline has been using only the first 63,
so seq_len=3 costs no padding and no synthetic features: 189 real,
distinct chemical descriptors instead of 63.

This attacks both known limitations at once -- it turns the attention on,
and it triples the real chemical information the model can see (the honest
gap against a 2048-bit Morgan fingerprint).
"""
import csv
import math
import statistics
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Descriptors

from prepare_tox21_data import D_HEAD, N_DESC, hyperboloid_embed

B3DB_TSV = Path(__file__).parent.parent.parent / "data" / "b3db" / "B3DB_classification.tsv"

_ALL_DESCRIPTOR_NAMES = [name for name, _ in Descriptors._descList]
_DESCRIPTOR_FNS = dict(Descriptors._descList)


def descriptor_names_for(seq_len: int) -> list:
    """The first seq_len*63 descriptors, in RDKit's own fixed catalogue order
    (deterministic, not hand-picked per molecule -- same principle as the
    single-token pipeline, just extended)."""
    need = seq_len * N_DESC
    if need > len(_ALL_DESCRIPTOR_NAMES):
        raise ValueError(
            f"seq_len={seq_len} needs {need} descriptors, RDKit exposes only "
            f"{len(_ALL_DESCRIPTOR_NAMES)} in this environment")
    return _ALL_DESCRIPTOR_NAMES[:need]


def compute_descriptors_n(mol, names: list) -> list:
    return [_DESCRIPTOR_FNS[n](mol) for n in names]


def load_valid_rows(limit_scan: int) -> list:
    rows = []
    with open(B3DB_TSV, encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for i, row in enumerate(reader):
            if i >= limit_scan:
                break
            if row["BBB+/BBB-"].strip() not in ("BBB+", "BBB-"):
                continue
            if Chem.MolFromSmiles(row["SMILES"].strip()) is None:
                continue
            rows.append(row)
    return rows


def prepare_batch(n_train: int, n_holdout: int, scan_limit: int,
                  seq_len: int, split_seed: int = None):
    """Returns the same 8-tuple shape as prepare_b3db_data.prepare_batch(),
    but each molecule now occupies seq_len tokens of D_HEAD values.

    At seq_len=1 this is NOT guaranteed bit-identical to prepare_b3db_data --
    that module keeps its own frozen implementation so Parts 14/15/16 stay
    exactly reproducible. Use this one only for seq_len >= 2 work.
    """
    if seq_len < 1:
        raise ValueError("seq_len must be >= 1")
    names = descriptor_names_for(seq_len)
    n_total_desc = len(names)

    print(f"[INFO] Reading real B3DB data from {B3DB_TSV}")
    print(f"[INFO] seq_len={seq_len} -> {n_total_desc} real RDKit descriptors "
          f"({seq_len} tokens x {N_DESC} + 1 hyperboloid x_0 each)")
    rows = load_valid_rows(limit_scan=scan_limit)
    print(f"[INFO] {len(rows)} RDKit-parseable, labeled molecules scanned")

    desc_matrix, kept_rows = [], []
    dropped = 0
    for row in rows:
        mol = Chem.MolFromSmiles(row["SMILES"].strip())
        try:
            vals = compute_descriptors_n(mol, names)
        except Exception:
            dropped += 1
            continue
        # Guard the whole extended block, not just the first 63: some later
        # RDKit descriptors (Ipc is the classic one) can overflow to inf on
        # larger molecules, and a single inf silently poisons the z-score
        # statistics for that descriptor across the entire dataset.
        if any(math.isnan(v) or math.isinf(v) or abs(v) > 1e12 for v in vals):
            dropped += 1
            continue
        desc_matrix.append(vals)
        kept_rows.append(row)
    rows = kept_rows
    print(f"[INFO] {len(rows)} molecules kept after dropping NaN/inf/overflow "
          f"descriptor rows ({dropped} dropped)")

    means = [statistics.mean(d[i] for d in desc_matrix) for i in range(n_total_desc)]
    stdevs = [statistics.pstdev(d[i] for d in desc_matrix) or 1.0 for i in range(n_total_desc)]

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
            raw = compute_descriptors_n(mol, names)
            normed = [(raw[i] - means[i]) / stdevs[i] for i in range(n_total_desc)]
            # One token per descriptor group; each group gets its OWN
            # hyperboloid time-coordinate, so every token independently
            # satisfies -x_0^2 + sum(x_i^2) = -1.
            for t in range(seq_len):
                group = normed[t * N_DESC:(t + 1) * N_DESC]
                inp.extend(hyperboloid_embed(group))
            tgt.append(1.0 if row["BBB+/BBB-"].strip() == "BBB+" else 0.0)
            msk.append(1.0)
        return inp, tgt, msk

    train_inp, train_tgt, train_msk = build_batch(train_rows)
    hold_inp, hold_tgt, hold_msk = build_batch(holdout_rows)

    n_pos_train = sum(train_tgt)
    n_pos_hold = sum(hold_tgt)
    print(f"[INFO] TRAIN: {n_train} molecules, {int(n_pos_train)}/{n_train} "
          f"BBB+ ({100*n_pos_train/n_train:.1f}%)")
    print(f"[INFO] HOLDOUT: {n_holdout} molecules, {int(n_pos_hold)}/{n_holdout} "
          f"BBB+ ({100*n_pos_hold/n_holdout:.1f}%)")

    assert len(train_inp) == n_train * seq_len * D_HEAD
    assert len(train_tgt) == len(train_msk) == n_train
    return (train_inp, train_tgt, train_msk, n_train,
            hold_inp, hold_tgt, hold_msk, n_holdout)
