"""ISOLATED EXPERIMENT -- Mordred-descriptor B3DB prep, Part 29 (24.09.2026).

WHY THIS FILE EXISTS: Part 22 (seq_len=3, 189 real RDKit descriptors --
"first 63" x3 out of the 217 RDKit exposes in this venv) is the current
holdout-AUC reference (0.9268, still below the sklearn RandomForest
baseline of 0.9593, ROADMAP_PHASES.md priority #3). Regularization (K-387)
and ensembling (K-391) are both exhausted; Morgan/ECFP fingerprint tokens
were tried as an alternative feature source (Part 28) and made things
WORSE (holdout AUC 0.887 vs 0.927). This file tests the one architectural
lever not yet tried: a genuinely larger, different real chemical-descriptor
catalogue, not a different representation of the same ~217 RDKit numbers.

Mordred (github.com/mordred-descriptor/mordred, JCheminf 2018) is a free,
CPU-only, strict SUPERSET of RDKit's own descriptors (includes RDKit's
seven descriptor modules plus 42 original ones -- autocorrelation, BCUT,
topological, electronic, 3D-family descriptors when enabled) -- 1613
distinct 2D descriptors confirmed live in this venv (2026-09-24 smoke
test), vs RDKit's 217. `ignore_3D=True` is used deliberately: it skips
conformer generation entirely, keeping this CPU-only/no-datacenter
(project mission) and avoiding RDKit 3D-embedding instability as a new
failure mode -- same "no GPU required" property Priority #3 asked for.

METHODOLOGY, same principle as prepare_b3db_multitoken.py (deterministic,
not hand-picked per molecule), adapted for a heterogeneous descriptor
catalogue:
  1. Compute ALL 1613 Mordred 2D descriptors for every RDKit-parseable,
     labeled B3DB molecule (Calculator.pandas(), multiprocess).
  2. A descriptor is "stable" iff it is numeric and finite (no NaN/inf/
     |v|>1e12) for EVERY molecule in the scanned set -- the Mordred
     analogue of RDKit's per-molecule NaN/inf guard, just applied
     column-wise up front instead of dropping rows later (many Mordred
     descriptors are structurally undefined for whole molecule classes,
     e.g. ring-only descriptors on acyclic compounds -- picking "first N"
     blind would silently poison z-score stats the way Ipc did for RDKit,
     documented in prepare_b3db_multitoken.py line ~115).
  3. Take the first seq_len*63 stable descriptors in Mordred's own fixed
     catalogue order (Calculator iteration order == registration order,
     never re-sorted by score/importance) -- same non-cherry-picking
     principle as the RDKit pipeline.
  4. Same z-score + per-token hyperboloid embedding (x_0 = sqrt(1 + sum
     x_i^2)) as prepare_tox21_data.py / prepare_b3db_multitoken.py, so the
     Lorentz attention receives tokens on the same manifold it already
     assumes.

Because column selection already guarantees every kept molecule has valid
values for every chosen column, no molecule needs to be dropped at
z-score time (unlike the RDKit pipeline, which drops rows) -- the full
count of RDKit-parseable, labeled B3DB rows survives.
"""
import math
import statistics
import sys
import time
from pathlib import Path

from rdkit import Chem
from mordred import Calculator, descriptors as mordred_descriptors

sys.path.insert(0, str(Path(__file__).parent))
from prepare_tox21_data import D_HEAD, N_DESC, hyperboloid_embed  # noqa: E402
from prepare_b3db_multitoken import B3DB_TSV, load_valid_rows  # noqa: E402

_CALC = Calculator(mordred_descriptors, ignore_3D=True)
_CATALOGUE_ORDER = [str(d) for d in _CALC.descriptors]  # fixed registration order

_CACHE_PATH = Path(__file__).parent / "_mordred_b3db_cache.json"


def _is_finite_number(v) -> bool:
    if isinstance(v, bool):
        return False
    if not isinstance(v, (int, float)):
        return False
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return False
    return abs(v) <= 1e12


def compute_mordred_matrix(rows: list, nproc=None):
    """Returns (desc_names_in_catalogue_order, raw_matrix) where raw_matrix
    is a list of dicts {name: value} (mordred Result), one per row, in the
    SAME order as `rows` (mordred's Calculator.map preserves input order)."""
    mols = [Chem.MolFromSmiles(r["SMILES"].strip()) for r in rows]
    t0 = time.time()
    results = list(_CALC.map(mols, nproc=nproc, quiet=True))
    print(f"[INFO] Mordred: computed {len(_CATALOGUE_ORDER)} descriptors x "
          f"{len(mols)} molecules in {time.time()-t0:.1f}s", flush=True)
    return [dict(zip(_CATALOGUE_ORDER, res.fill_missing(float("nan")))) for res in results]


def stable_descriptor_names(raw_matrix: list, need: int) -> list:
    """Descriptor names that are a finite number for EVERY row, in Mordred's
    own catalogue order, truncated to the first `need`."""
    stable = []
    for name in _CATALOGUE_ORDER:
        if all(_is_finite_number(row.get(name)) for row in raw_matrix):
            stable.append(name)
            if len(stable) >= need:
                break
    if len(stable) < need:
        raise ValueError(
            f"only {len(stable)} Mordred descriptors are finite across the "
            f"whole scanned set, need {need}")
    return stable


def select_by_correlation(cache: dict, train_idx: list, need: int,
                           redundancy_threshold: float = 0.95) -> list:
    """Ranks ALL cached stable descriptors by |Pearson correlation with the
    BBB+/BBB- label|, computed ONLY on train_idx rows (no holdout leakage),
    then greedily takes the top `need` while skipping any candidate whose
    |correlation with an already-selected descriptor| (also train-only)
    exceeds `redundancy_threshold` -- standard QSAR feature-selection
    practice (label-correlation ranking + inter-descriptor redundancy
    control, e.g. Lopez-Vallejo/Fresneda 2021, ScienceDirect S0022286021013788),
    not a from-scratch invention. numpy-vectorized (this experiment already
    depends on torch/numpy; the core/linear_math_lib numpy ban doesn't apply
    to experiments/)."""
    import numpy as np

    names = cache["stable_descriptor_names"]
    X = np.asarray(cache["matrix"], dtype=np.float64)[train_idx]  # (n_train, n_desc)
    y = np.asarray([1.0 if lbl == "BBB+" else 0.0 for lbl in cache["labels"]],
                    dtype=np.float64)[train_idx]

    Xc = X - X.mean(axis=0, keepdims=True)
    yc = y - y.mean()
    Xstd = Xc.std(axis=0)
    Xstd[Xstd == 0] = 1.0
    corr_with_label = np.abs((Xc.T @ yc) / (Xstd * len(y) * yc.std()))

    # Full descriptor-descriptor correlation matrix, once, for the
    # redundancy filter (n_desc x n_desc -- 729x729 here, trivial for numpy).
    Xn = Xc / (Xstd * math.sqrt(len(y)))
    corr_matrix = np.abs(Xn.T @ Xn)

    ranked = list(np.argsort(-corr_with_label))

    selected: list = []
    for k in ranked:
        if len(selected) >= need:
            break
        if selected and corr_matrix[k, selected].max() > redundancy_threshold:
            continue
        selected.append(k)
    if len(selected) < need:
        for k in ranked:
            if len(selected) >= need:
                break
            if k not in selected:
                selected.append(k)

    return [names[k] for k in selected]


def prepare_batch(n_train: int, n_holdout: int, scan_limit: int,
                   seq_len: int, split_seed: int = None, nproc=None,
                   feature_selection: str = "first"):
    """Same 8-tuple return shape as prepare_b3db_multitoken.prepare_batch(),
    Mordred descriptors instead of RDKit's. `feature_selection`: "first"
    (Part 30 behaviour -- first `need` stable descriptors in Mordred's own
    catalogue order, no label information used) or "correlation" (Part 31 --
    top `need` by |correlation with label| on the TRAIN split only, with a
    redundancy filter, see select_by_correlation())."""
    if seq_len < 1:
        raise ValueError("seq_len must be >= 1")
    need = seq_len * N_DESC
    if feature_selection not in ("first", "correlation"):
        raise ValueError(f"unknown feature_selection={feature_selection!r}")

    if _CACHE_PATH.exists():
        import json
        print(f"[INFO] Loading cached Mordred matrix from {_CACHE_PATH} "
              f"(build via compute_mordred_cache.py -- avoids re-running "
              f"Mordred's multiprocessing pool from inside a torch-loaded "
              f"process, see that file's docstring)")
        cache = json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
        if cache["n_rows"] < scan_limit and cache["n_rows"] < (n_train + n_holdout):
            raise ValueError(
                f"cache has only {cache['n_rows']} rows, need {n_train + n_holdout}")
        cached_names = cache["stable_descriptor_names"]
        if need > len(cached_names):
            raise ValueError(
                f"cache has only {len(cached_names)} stable descriptors, need {need}")

        total = cache["n_rows"]
        order = list(range(total))
        if split_seed is not None:
            import random
            random.Random(split_seed).shuffle(order)
        train_idx = order[:n_train]
        holdout_idx = order[n_train:n_train + n_holdout]

        if feature_selection == "correlation":
            names = select_by_correlation(cache, train_idx, need)
            print(f"[INFO] feature_selection=correlation: selected top "
                  f"{len(names)} of {len(cached_names)} stable descriptors "
                  f"by |Pearson r| with label (train split only, redundancy "
                  f"filter |r|<=0.95)")
        else:
            names = cached_names[:need]

        name_idx = [cached_names.index(n) for n in names]
        rows = [{"SMILES": s, "BBB+/BBB-": lbl}
                for s, lbl in zip(cache["smiles"], cache["labels"])]
        desc_matrix = [[row[i] for i in name_idx] for row in cache["matrix"]]
        n_total_desc = len(names)
        print(f"[INFO] seq_len={seq_len} -> {n_total_desc} cached, stable "
              f"Mordred descriptors, 100% finite across {len(rows)} molecules "
              f"({seq_len} tokens x {N_DESC} + 1 hyperboloid x_0 each)")
    else:
        if feature_selection == "correlation":
            raise ValueError(
                "feature_selection='correlation' requires the cache "
                "(compute_mordred_cache.py) -- not implemented for the "
                "live-compute fallback path")
        print(f"[INFO] Reading real B3DB data from {B3DB_TSV}")
        rows = load_valid_rows(limit_scan=scan_limit)
        print(f"[INFO] {len(rows)} RDKit-parseable, labeled molecules scanned")

        raw_matrix = compute_mordred_matrix(rows, nproc=nproc)
        names = stable_descriptor_names(raw_matrix, need)
        n_total_desc = len(names)
        print(f"[INFO] seq_len={seq_len} -> {n_total_desc} stable Mordred "
              f"descriptors, 100% finite across {len(rows)} molecules "
              f"({seq_len} tokens x {N_DESC} + 1 hyperboloid x_0 each)")

        desc_matrix = [[row[n] for n in names] for row in raw_matrix]

        total = len(rows)
        need_rows = n_train + n_holdout
        if total < need_rows:
            raise ValueError(f"only {total} usable rows, need {need_rows}")
        order = list(range(total))
        if split_seed is not None:
            import random
            random.Random(split_seed).shuffle(order)
        train_idx = order[:n_train]
        holdout_idx = order[n_train:n_train + n_holdout]

    means = [statistics.mean(d[i] for d in desc_matrix) for i in range(n_total_desc)]
    stdevs = [statistics.pstdev(d[i] for d in desc_matrix) or 1.0 for i in range(n_total_desc)]

    def build_batch(idxs):
        inp, tgt, msk = [], [], []
        for i in idxs:
            raw = desc_matrix[i]
            normed = [(raw[k] - means[k]) / stdevs[k] for k in range(n_total_desc)]
            for t in range(seq_len):
                group = normed[t * N_DESC:(t + 1) * N_DESC]
                inp.extend(hyperboloid_embed(group))
            tgt.append(1.0 if rows[i]["BBB+/BBB-"].strip() == "BBB+" else 0.0)
            msk.append(1.0)
        return inp, tgt, msk

    train_inp, train_tgt, train_msk = build_batch(train_idx)
    hold_inp, hold_tgt, hold_msk = build_batch(holdout_idx)

    n_pos_train = sum(train_tgt)
    n_pos_hold = sum(hold_tgt)
    print(f"[INFO] TRAIN: {n_train} molecules, {int(n_pos_train)}/{n_train} "
          f"BBB+ ({100*n_pos_train/n_train:.1f}%)")
    print(f"[INFO] HOLDOUT: {n_holdout} molecules, {int(n_pos_hold)}/{n_holdout} "
          f"BBB+ ({100*n_pos_hold/n_holdout:.1f}%)")

    assert len(train_inp) == n_train * seq_len * D_HEAD
    assert len(train_tgt) == len(train_msk) == n_train
    return (train_inp, train_tgt, train_msk, n_train,
            hold_inp, hold_tgt, hold_msk, n_holdout, names)
