"""ISOLATED EXPERIMENT — real Tox21 data prep for aqua_nano_lorentz.

Not part of core/, never wired into production. See RESULTS.md.

The AQUA Nano-Core's forward() takes SEQ_LEN=4 "tokens" x D_HEAD=16 floats as
input, and produces an output of the same shape via Lorentz self-attention.
The original draft trained it to reconstruct a fully independent random
target from a fully independent random input -- Part 2 of RESULTS.md shows
that has a real accuracy floor with no learnable structure to find.

Real-data adaptation: 4 real Tox21 molecules become the 4 "tokens". Each
molecule's input vector is 16 real RDKit physicochemical descriptors
(z-score normalized against a real 300-molecule reference sample, not an
invented scale). Each molecule's target vector is its own 12 real Tox21
assay labels (missing label -> 0.5, the standard "unknown" convention) plus
4 zero-padding to reach 16 -- so the model is asked to learn a real,
literature-grounded relationship (physicochemical structure -> real assay
outcome for THAT exact molecule), not reconstruct arbitrary noise.
"""
import csv
import statistics
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Descriptors, QED

TOX21_CSV = Path(__file__).parent.parent.parent / "data" / "tox21" / "tox21.csv"
TASKS = [
    "NR-AR", "NR-AR-LBD", "NR-AhR", "NR-Aromatase",
    "NR-ER", "NR-ER-LBD", "NR-PPAR-gamma",
    "SR-ARE", "SR-ATAD5", "SR-HSE", "SR-MMP", "SR-p53",
]

# 16 real RDKit descriptors -- standard QSAR feature set, not invented for
# this experiment (MolWt/MolLogP/TPSA/etc. are the same properties this
# codebase already computes elsewhere, e.g. api/utils/cheminformatics.py).
def compute_descriptors(mol) -> list:
    return [
        Descriptors.MolWt(mol),
        Descriptors.MolLogP(mol),
        Descriptors.NumHDonors(mol),
        Descriptors.NumHAcceptors(mol),
        Descriptors.TPSA(mol),
        Descriptors.NumRotatableBonds(mol),
        Descriptors.NumAromaticRings(mol),
        Descriptors.RingCount(mol),
        Descriptors.HeavyAtomCount(mol),
        Descriptors.FractionCSP3(mol),
        Descriptors.NumValenceElectrons(mol),
        Descriptors.NHOHCount(mol),
        Descriptors.NOCount(mol),
        Descriptors.NumSaturatedRings(mol),
        Descriptors.NumAliphaticRings(mol),
        QED.qed(mol),
    ]


def load_valid_rows(limit_scan: int) -> list:
    rows = []
    with open(TOX21_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if i >= limit_scan:
                break
            smiles = row["smiles"].strip()
            mol = Chem.MolFromSmiles(smiles)
            if mol is None:
                continue
            rows.append(row)
    return rows


def main():
    print(f"[INFO] Reading real Tox21 data from {TOX21_CSV}")
    rows = load_valid_rows(limit_scan=400)
    print(f"[INFO] {len(rows)} RDKit-parseable molecules scanned for reference stats")

    # Reference population stats for z-score normalization -- real data,
    # not an invented scale.
    desc_matrix = []
    for row in rows:
        mol = Chem.MolFromSmiles(row["smiles"].strip())
        desc_matrix.append(compute_descriptors(mol))

    n_desc = len(desc_matrix[0])
    means = [statistics.mean(d[i] for d in desc_matrix) for i in range(n_desc)]
    stdevs = [statistics.pstdev(d[i] for d in desc_matrix) or 1.0 for i in range(n_desc)]

    # Pick 4 molecules with the MOST complete label coverage (real selection
    # criterion, not cherry-picked for a nice result) among the first 300
    # scanned -- deterministic, reproducible.
    def n_labels_present(row):
        return sum(1 for t in TASKS if row[t].strip() != "")

    candidates = sorted(rows[:300], key=n_labels_present, reverse=True)
    chosen = candidates[:4]
    # Held-out molecule: next-best candidate, NEVER used in training --
    # the real test of generalization, not memorization.
    holdout_row = candidates[4]

    def build_vectors(rows_):
        inp, tgt = [], []
        for row in rows_:
            smiles = row["smiles"].strip()
            mol = Chem.MolFromSmiles(smiles)
            raw = compute_descriptors(mol)
            normed = [(raw[i] - means[i]) / stdevs[i] for i in range(n_desc)]
            inp.extend(normed)
            labels = [float(row[t].strip()) if row[t].strip() != "" else 0.5 for t in TASKS]
            tgt.extend(labels + [0.0, 0.0, 0.0, 0.0])  # pad 12 -> 16
        return inp, tgt

    print("[INFO] Chosen 4 training molecules (most complete label coverage):")
    for row in chosen:
        print(f"  {row['mol_id']}: {row['smiles'].strip()[:40]:40s} labels_present={n_labels_present(row)}/12")
    print(f"[INFO] Held-out molecule (NOT used in training): {holdout_row['mol_id']}: "
          f"{holdout_row['smiles'].strip()[:40]} labels_present={n_labels_present(holdout_row)}/12")

    input_tokens, target_tokens = build_vectors(chosen)
    # Held-out molecule alone can't fill SEQ_LEN=4 -- pad the sequence with
    # 3 copies of the training molecules so forward() has valid shape, but
    # put the held-out molecule itself in the token-0 slot (the position
    # whose q0 drives the dynamic-beta "zoom", matching how it was trained).
    holdout_inp_single, holdout_tgt_single = build_vectors([holdout_row])
    holdout_input = holdout_inp_single + input_tokens[16:]  # slot 0 = holdout, slots 1-3 = training mols
    holdout_target = holdout_tgt_single + target_tokens[16:]

    assert len(input_tokens) == 64, len(input_tokens)
    assert len(target_tokens) == 64, len(target_tokens)
    assert len(holdout_input) == 64 and len(holdout_target) == 64
    return input_tokens, target_tokens, chosen, holdout_input, holdout_target, holdout_row


if __name__ == "__main__":
    inp, tgt, chosen, hold_inp, hold_tgt, hold_row = main()
    print()
    print("input_tokens[:8] =", [round(x, 3) for x in inp[:8]])
    print("target_tokens[:8] =", [round(x, 3) for x in tgt[:8]])
