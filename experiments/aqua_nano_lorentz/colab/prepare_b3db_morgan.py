"""ISOLATED EXPERIMENT — Morgan-fingerprint-token variant of the B3DB data
pipeline, Part 28 (22.09.2026).

WHY THIS FILE EXISTS: Part 22-24 (RESULTS.md) established a real, honest
ceiling for the Lorentz-attention architecture fed 189 real RDKit
physicochemical descriptors (~0.927-0.935 holdout ROC-AUC, ensembled) --
regularization (Part 23) and ensembling (Part 26/27) were both ruled out
as ways to close the remaining ~0.024-0.03 gap against the sklearn
RandomForest reference, which is itself trained on a 2048-bit Morgan
fingerprint, a categorically different (and much higher-dimensional)
feature representation. This is the direct, bounded next experiment that
follows from that ceiling: swap the FEATURE SOURCE only (RDKit
descriptors -> Morgan fingerprint bits) while keeping the exact same
model architecture, token count, and D_HEAD -- an architecture-only
comparison, not a new architecture.

Honest, stated-upfront limitation: this uses only the FIRST 189 bits of
the standard 2048-bit Morgan fingerprint (radius=2, same convention as
core/target_reference_screening.py's _morgan_fp), split into 3 tokens of
63 bits each -- the same token budget the RDKit-descriptor pipeline uses,
for a fair like-for-like comparison. This discards ~90% of the
fingerprint's information; it is a first, bounded test of "does this
feature TYPE help at all", not a claim that 189 bits is the right amount.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).parent))
from prepare_b3db_pytorch import resolve_b3db_tsv  # noqa: E402

D_HEAD = 64
N_BITS_PER_TOKEN = D_HEAD - 1  # 63, same convention as the RDKit pipeline's N_DESC


def _morgan_bits(mol, n_bits: int = 2048):
    from rdkit.Chem import rdFingerprintGenerator
    fp_gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=n_bits)
    fp = fp_gen.GetFingerprint(mol)
    return [1.0 if fp.GetBit(i) else 0.0 for i in range(n_bits)]


def _hyperboloid_embed(bits_63: list) -> list:
    """Same x_0 = sqrt(1 + sum(x_i^2)) convention as prepare_tox21_data.py/
    prepare_b3db_multitoken.py -- for 0/1 bits, sum(x_i^2) = popcount."""
    sq_sum = sum(b * b for b in bits_63)
    x0 = math.sqrt(1.0 + sq_sum)
    return [x0] + bits_63


def prepare_batch_tensors_morgan(
    n_train: int = 6031, n_holdout: int = 1508, scan_limit: int = 7807,
    seq_len: int = 3, split_seed: int = 42,
):
    import csv
    from rdkit import Chem

    tsv = resolve_b3db_tsv()
    print(f"[INFO] Reading real B3DB data from {tsv} (Morgan-bit token variant)", flush=True)

    rows = []
    with open(tsv, encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for i, row in enumerate(reader):
            if i >= scan_limit:
                break
            if row["BBB+/BBB-"].strip() not in ("BBB+", "BBB-"):
                continue
            if Chem.MolFromSmiles(row["SMILES"].strip()) is None:
                continue
            rows.append(row)
    print(f"[INFO] {len(rows)} RDKit-parseable, labeled molecules scanned", flush=True)

    if split_seed is not None:
        import random
        random.Random(split_seed).shuffle(rows)

    need = n_train + n_holdout
    if len(rows) < need:
        raise ValueError(f"only {len(rows)} usable rows, need {need}")
    train_rows = rows[:n_train]
    holdout_rows = rows[n_train:n_train + n_holdout]

    n_bits_total = seq_len * N_BITS_PER_TOKEN

    def build(rows_):
        inp, tgt = [], []
        for row in rows_:
            mol = Chem.MolFromSmiles(row["SMILES"].strip())
            bits = _morgan_bits(mol, n_bits=n_bits_total)
            for t in range(seq_len):
                group = bits[t * N_BITS_PER_TOKEN:(t + 1) * N_BITS_PER_TOKEN]
                inp.extend(_hyperboloid_embed(group))
            tgt.append(1.0 if row["BBB+/BBB-"].strip() == "BBB+" else 0.0)
        return inp, tgt

    tr_inp, tr_tgt = build(train_rows)
    ho_inp, ho_tgt = build(holdout_rows)

    n_pos_train = sum(tr_tgt)
    n_pos_hold = sum(ho_tgt)
    print(f"[INFO] TRAIN: {n_train} molecules, {int(n_pos_train)}/{n_train} "
          f"BBB+ ({100*n_pos_train/n_train:.1f}%)", flush=True)
    print(f"[INFO] HOLDOUT: {n_holdout} molecules, {int(n_pos_hold)}/{n_holdout} "
          f"BBB+ ({100*n_pos_hold/n_holdout:.1f}%)", flush=True)

    train_x = torch.tensor(tr_inp, dtype=torch.float32).view(n_train, seq_len, D_HEAD)
    train_y = torch.tensor(tr_tgt, dtype=torch.float32).view(n_train, 1)
    hold_x = torch.tensor(ho_inp, dtype=torch.float32).view(n_holdout, seq_len, D_HEAD)
    hold_y = torch.tensor(ho_tgt, dtype=torch.float32).view(n_holdout, 1)
    return train_x, train_y, hold_x, hold_y
