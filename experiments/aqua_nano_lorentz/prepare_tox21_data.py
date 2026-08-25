"""ISOLATED EXPERIMENT — real Tox21 data prep for aqua_nano_lorentz.

Not part of core/, never wired into production. See RESULTS.md, Part 4.

v2 (per 13.04-20.04/режим-токс.txt): D_HEAD raised 16 -> 64 with 63 real
RDKit descriptors (up from 16) + 1 computed hyperboloid time-coordinate
x_0 = sqrt(1 + sum(x_1..x_63)^2) per token, satisfying the Minkowski
constraint -x_0^2 + sum(x_i^2) = -1 the Lorentz attention's own math
assumes. Target is now BCE-compatible (real 0/1 Tox21 labels, tiled to fill
D_HEAD instead of mostly-zero padding).
"""
import csv
import math
import statistics
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Descriptors

TOX21_CSV = Path(__file__).parent.parent.parent / "data" / "tox21" / "tox21.csv"
TASKS = [
    "NR-AR", "NR-AR-LBD", "NR-AhR", "NR-Aromatase",
    "NR-ER", "NR-ER-LBD", "NR-PPAR-gamma",
    "SR-ARE", "SR-ATAD5", "SR-HSE", "SR-MMP", "SR-p53",
]

D_HEAD = 64  # must match the Rust side's D_HEAD (режим-токс.txt Requirement 3)
N_DESC = D_HEAD - 1  # 63 real descriptors + 1 computed hyperboloid x_0

# First 63 names from RDKit's own Descriptors._descList, in its own fixed
# order -- a real, deterministic 200+-descriptor catalogue, not hand-picked
# per molecule. Confirmed clean (no NaN/inf) on this project's Tox21 sample.
_DESCRIPTOR_NAMES = [name for name, _ in Descriptors._descList][:N_DESC]
_DESCRIPTOR_FNS = dict(Descriptors._descList)


def compute_descriptors(mol) -> list:
    return [_DESCRIPTOR_FNS[name](mol) for name in _DESCRIPTOR_NAMES]


def hyperboloid_embed(normed_63: list) -> list:
    """x_0 = sqrt(1 + sum(x_i^2)) -- places the token on the upper sheet of
    the two-sheeted hyperboloid (-x_0^2 + sum x_i^2 = -1), the manifold
    Lorentz attention's lorentz_dot() assumes its inputs already live on
    (режим-токс.txt Requirement 2 / "Directive A")."""
    sq_sum = sum(x * x for x in normed_63)
    x0 = math.sqrt(1.0 + sq_sum)
    return [x0] + normed_63


def load_valid_rows(limit_scan: int) -> list:
    rows = []
    with open(TOX21_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if i >= limit_scan:
                break
            mol = Chem.MolFromSmiles(row["smiles"].strip())
            if mol is None:
                continue
            rows.append(row)
    return rows


def main():
    print(f"[INFO] Reading real Tox21 data from {TOX21_CSV}")
    rows = load_valid_rows(limit_scan=400)
    print(f"[INFO] {len(rows)} RDKit-parseable molecules scanned; "
          f"D_HEAD={D_HEAD} ({N_DESC} real descriptors + 1 hyperboloid x_0)")

    desc_matrix, kept_rows = [], []
    for row in rows:
        mol = Chem.MolFromSmiles(row["smiles"].strip())
        vals = compute_descriptors(mol)
        if any(math.isnan(v) or math.isinf(v) for v in vals):
            continue  # skip molecules where any of the 63 descriptors is undefined
        desc_matrix.append(vals)
        kept_rows.append(row)
    rows = kept_rows
    print(f"[INFO] {len(rows)} molecules kept after dropping NaN/inf descriptor rows")

    means = [statistics.mean(d[i] for d in desc_matrix) for i in range(N_DESC)]
    stdevs = [statistics.pstdev(d[i] for d in desc_matrix) or 1.0 for i in range(N_DESC)]

    def n_labels_present(row):
        return sum(1 for t in TASKS if row[t].strip() != "")

    def n_positive(row):
        return sum(1 for t in TASKS if row[t].strip() == "1")

    # 2026-08-19 fix: selecting purely by "most complete label coverage"
    # (the original criterion) silently produced 4 all-negative training
    # molecules -- Tox21 is majority-negative per task (2.9-16.2% positive
    # rate), so "complete" doesn't imply "balanced". A model trained on an
    # all-zero target set can only ever learn "predict negative"; there is
    # no positive signal available to fit at all. Now explicitly requires
    # at least 2 of the 4 training molecules to carry >=1 real positive
    # label (real, not synthetic -- picked from real Tox21 rows, not
    # rebalanced/duplicated), confirmed empirically via a real BCE-vs-
    # trivial-baseline comparison (RESULTS.md Part 4).
    full_coverage = [r for r in rows[:2000] if n_labels_present(r) == 12]
    positives = sorted((r for r in full_coverage if n_positive(r) > 0),
                        key=n_positive, reverse=True)
    negatives = [r for r in full_coverage if n_positive(r) == 0]
    chosen = positives[:2] + negatives[:2]
    holdout_row = positives[2] if len(positives) > 2 else negatives[2]

    def build_vectors(rows_):
        inp, tgt = [], []
        for row in rows_:
            mol = Chem.MolFromSmiles(row["smiles"].strip())
            raw = compute_descriptors(mol)
            normed_63 = [(raw[i] - means[i]) / stdevs[i] for i in range(N_DESC)]
            inp.extend(hyperboloid_embed(normed_63))

            labels = [float(row[t].strip()) if row[t].strip() != "" else 0.5 for t in TASKS]
            # Tile the 12 real labels to fill D_HEAD=64 (12*5=60 +4 pad),
            # instead of mostly-zero padding -- harder for the model to
            # trivially satisfy with an all-near-zero output, and BCE-valid
            # (every target component is still a real label in [0,1]).
            tiled = (labels * 6)[:D_HEAD]
            tgt.extend(tiled)
        return inp, tgt

    print("[INFO] Chosen 4 training molecules (most complete label coverage):")
    for row in chosen:
        print(f"  {row['mol_id']}: {row['smiles'].strip()[:40]:40s} labels_present={n_labels_present(row)}/12")
    print(f"[INFO] Held-out molecule (NOT used in training): {holdout_row['mol_id']}: "
          f"{holdout_row['smiles'].strip()[:40]} labels_present={n_labels_present(holdout_row)}/12")

    input_tokens, target_tokens = build_vectors(chosen)
    holdout_inp_single, holdout_tgt_single = build_vectors([holdout_row])
    holdout_input = holdout_inp_single + input_tokens[D_HEAD:]
    holdout_target = holdout_tgt_single + target_tokens[D_HEAD:]

    seq_len = 4
    assert len(input_tokens) == seq_len * D_HEAD, len(input_tokens)
    assert len(target_tokens) == seq_len * D_HEAD, len(target_tokens)
    assert len(holdout_input) == seq_len * D_HEAD and len(holdout_target) == seq_len * D_HEAD
    return input_tokens, target_tokens, chosen, holdout_input, holdout_target, holdout_row


def prepare_batch(n_train: int = 150, n_holdout: int = 40, scan_limit: int = 2000,
                   split_seed: int = None):
    """Part 5 (фінал.txt): a real batch of N molecules instead of 4 -- each
    molecule is ONE token (seq_len=1, see lib.rs Part 5 comment for why),
    real 12-dim target (NOT tiled to 64 -- the whole point of the Linear
    Readout Head is that it maps D_HEAD->NUM_LABELS itself), plus a real
    mask array (1.0 = real Tox21 label present, 0.0 = missing) instead of
    silently treating missing labels as p=0.5 like Parts 3/4 did.

    split_seed (Part 13, 2026-08-25): None (default) keeps the original
    behavior every prior part (1-12) depends on -- deterministic first-N/
    next-N split in the real CSV's own row order. Passing an int instead
    shuffles the row order (Random(split_seed).shuffle) before splitting,
    so a different, still-reproducible train/holdout partition of the
    same molecules can be tested. Part 12 varied weight-init seed on a
    FIXED split; this is the complementary check the honest limit in
    RESULTS.md Part 12 called out -- split-sensitivity was never tested.
    """
    print(f"[INFO] Reading real Tox21 data from {TOX21_CSV}")
    rows = load_valid_rows(limit_scan=scan_limit)
    print(f"[INFO] {len(rows)} RDKit-parseable molecules scanned")

    desc_matrix, kept_rows = [], []
    for row in rows:
        mol = Chem.MolFromSmiles(row["smiles"].strip())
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

    # Deterministic split: first n_train rows (in the real CSV's own order,
    # not shuffled/cherry-picked, unless split_seed shuffled them above)
    # train, next n_holdout are held out.
    train_rows = rows[:n_train]
    holdout_rows = rows[n_train:n_train + n_holdout]

    def build_batch(rows_):
        inp, tgt, msk = [], [], []
        for row in rows_:
            mol = Chem.MolFromSmiles(row["smiles"].strip())
            raw = compute_descriptors(mol)
            normed_63 = [(raw[i] - means[i]) / stdevs[i] for i in range(N_DESC)]
            inp.extend(hyperboloid_embed(normed_63))  # 1 token = D_HEAD values

            for t in TASKS:
                v = row[t].strip()
                if v == "":
                    tgt.append(0.0)  # value irrelevant when mask=0
                    msk.append(0.0)
                else:
                    tgt.append(float(v))
                    msk.append(1.0)
        return inp, tgt, msk

    train_inp, train_tgt, train_msk = build_batch(train_rows)
    hold_inp, hold_tgt, hold_msk = build_batch(holdout_rows)

    n_pos_train = sum(1 for row in train_rows for t in TASKS if row[t].strip() == "1")
    n_labeled_train = sum(1 for row in train_rows for t in TASKS if row[t].strip() != "")
    n_pos_hold = sum(1 for row in holdout_rows for t in TASKS if row[t].strip() == "1")
    n_labeled_hold = sum(1 for row in holdout_rows for t in TASKS if row[t].strip() != "")
    print(f"[INFO] TRAIN: {n_train} molecules, {n_pos_train}/{n_labeled_train} "
          f"real positive labels ({100*n_pos_train/n_labeled_train:.1f}%)")
    print(f"[INFO] HOLDOUT: {n_holdout} molecules, {n_pos_hold}/{n_labeled_hold} "
          f"real positive labels ({100*n_pos_hold/n_labeled_hold:.1f}%)")

    assert len(train_inp) == n_train * D_HEAD
    assert len(train_tgt) == len(train_msk) == n_train * len(TASKS)
    return (train_inp, train_tgt, train_msk, n_train,
            hold_inp, hold_tgt, hold_msk, n_holdout)


if __name__ == "__main__":
    inp, tgt, chosen, hold_inp, hold_tgt, hold_row = main()
    print()
    print("input_tokens[:8] =", [round(x, 3) for x in inp[:8]], "  (x[0] = hyperboloid x_0)")
    print("target_tokens[:8] =", [round(x, 3) for x in tgt[:8]])
