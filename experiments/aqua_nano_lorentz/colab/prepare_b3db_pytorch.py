"""ISOLATED EXPERIMENT — Colab/CPU-portable B3DB data prep for the PyTorch
Lorentz-attention port (aqua_lorentz_pytorch.py), Part 21 (22.09.2026).

Reuses the exact same feature construction as
experiments/aqua_nano_lorentz/prepare_b3db_multitoken.py (RDKit descriptor
groups -> per-token hyperboloid embedding) so results are comparable to the
Rust Gauss-Seidel runs (Parts 17-20). The only difference is the output
type (torch tensors instead of flat Python lists, since lib.rs's PyO3
binding wants flat Vec<f32>) and the data source: this file downloads the
real B3DB TSV from its public source if the local repo copy is not present
(the case on a fresh Colab runtime), instead of assuming
D:\\A.B.S.O.L.U.T.E\\data\\b3db\\ exists.

Source: https://raw.githubusercontent.com/theochem/B3DB/master/B3DB/B3DB_classification.tsv
(theochem/B3DB, Scientific Data 2021, 7807 real BBB+/BBB- compounds --
already the documented source for this project's local copy, see
experiments/aqua_nano_lorentz/prepare_b3db_data.py line 15).
"""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.request import urlretrieve

import torch

_THIS_DIR = Path(__file__).parent
_LOCAL_TSV = _THIS_DIR.parent.parent.parent / "data" / "b3db" / "B3DB_classification.tsv"
_COLAB_TSV = Path("/content/B3DB_classification.tsv")
_B3DB_URL = "https://raw.githubusercontent.com/theochem/B3DB/master/B3DB/B3DB_classification.tsv"


def resolve_b3db_tsv() -> Path:
    """Local repo copy first (this project's own venv/CPU run); otherwise
    downloads a fresh copy next to this script (Colab, or any environment
    without the local D:\\...\\data\\b3db\\ path)."""
    if _LOCAL_TSV.exists():
        return _LOCAL_TSV
    if _COLAB_TSV.exists():
        return _COLAB_TSV
    target = _COLAB_TSV if Path("/content").exists() else (_THIS_DIR / "B3DB_classification.tsv")
    print(f"[INFO] B3DB TSV not found locally -- downloading real data from {_B3DB_URL}", flush=True)
    urlretrieve(_B3DB_URL, target)
    print(f"[INFO] Saved to {target}", flush=True)
    return target


def prepare_batch_tensors(
    n_train: int = 2000, n_holdout: int = 500, scan_limit: int = 7807,
    seq_len: int = 3, split_seed: int = 42,
):
    """Same 4 tensors run() needs, built via the identical RDKit descriptor
    pipeline as prepare_b3db_multitoken.py (imported directly, with the TSV
    path patched to whatever resolve_b3db_tsv() found -- no duplicated
    feature-construction logic to drift out of sync)."""
    sys.path.insert(0, str(_THIS_DIR.parent))
    import prepare_b3db_multitoken as _b3db
    _b3db.B3DB_TSV = resolve_b3db_tsv()

    (train_inp, train_tgt, train_msk, n_tr,
     hold_inp, hold_tgt, hold_msk, n_ho) = _b3db.prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit,
        seq_len=seq_len, split_seed=split_seed)

    d_head = _b3db.D_HEAD
    train_x = torch.tensor(train_inp, dtype=torch.float32).view(n_tr, seq_len, d_head)
    train_y = torch.tensor(train_tgt, dtype=torch.float32).view(n_tr, 1)
    hold_x = torch.tensor(hold_inp, dtype=torch.float32).view(n_ho, seq_len, d_head)
    hold_y = torch.tensor(hold_tgt, dtype=torch.float32).view(n_ho, 1)
    return train_x, train_y, hold_x, hold_y


def compute_normalization_stats(seq_len: int = 3, scan_limit: int = 7807):
    """Recomputes the exact same per-descriptor mean/stdev that
    prepare_batch_tensors() used internally (prepare_b3db_multitoken.
    prepare_batch computes them over the FULL scanned+cleaned dataset,
    before the train/holdout split -- independent of split_seed), so
    inference on a NEW compound (bbb_screener_tool/predict_smiles.py) can
    z-score it identically to how the model was trained. Deliberately a
    separate function rather than changing prepare_batch_tensors()'s return
    signature -- that signature is already relied on, unchanged, by
    run_part21-24_*.py's reproducible results.
    """
    import math
    import statistics

    sys.path.insert(0, str(_THIS_DIR.parent))
    import prepare_b3db_multitoken as _b3db
    _b3db.B3DB_TSV = resolve_b3db_tsv()

    names = _b3db.descriptor_names_for(seq_len)
    rows = _b3db.load_valid_rows(limit_scan=scan_limit)
    desc_matrix = []
    for row in rows:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(row["SMILES"].strip())
        try:
            vals = _b3db.compute_descriptors_n(mol, names)
        except Exception:
            continue
        if any(math.isnan(v) or math.isinf(v) or abs(v) > 1e12 for v in vals):
            continue
        desc_matrix.append(vals)

    n_total_desc = len(names)
    means = [statistics.mean(d[i] for d in desc_matrix) for i in range(n_total_desc)]
    stdevs = [statistics.pstdev(d[i] for d in desc_matrix) or 1.0 for i in range(n_total_desc)]
    return names, means, stdevs


def smiles_to_tensor(smiles: str, seq_len: int, names, means, stdevs) -> torch.Tensor:
    """Builds ONE compound's (seq_len, D_HEAD) input tensor from a raw
    SMILES string, using precomputed normalization stats -- the same
    hyperboloid-embedding logic as prepare_batch_tensors(), factored out
    for single-molecule inference."""
    from rdkit import Chem
    sys.path.insert(0, str(_THIS_DIR.parent))
    import prepare_b3db_multitoken as _b3db

    mol = Chem.MolFromSmiles(smiles.strip())
    if mol is None:
        raise ValueError(f"RDKit could not parse SMILES: {smiles!r}")
    raw = _b3db.compute_descriptors_n(mol, names)
    n_total_desc = len(names)
    normed = [(raw[i] - means[i]) / stdevs[i] for i in range(n_total_desc)]

    tokens = []
    for t in range(seq_len):
        group = normed[t * _b3db.N_DESC:(t + 1) * _b3db.N_DESC]
        tokens.extend(_b3db.hyperboloid_embed(group))
    return torch.tensor(tokens, dtype=torch.float32).view(1, seq_len, _b3db.D_HEAD)
