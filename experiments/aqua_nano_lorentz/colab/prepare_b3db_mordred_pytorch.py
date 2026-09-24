"""ISOLATED EXPERIMENT -- torch-tensor wrapper around prepare_b3db_mordred.py
(Part 29, 24.09.2026), mirroring prepare_b3db_pytorch.py's role for the
RDKit pipeline. Same PyTorch/Adam training loop (aqua_lorentz_pytorch.py)
consumes either feature source unmodified -- only the tensor SOURCE
differs, not the model.
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch

_THIS_DIR = Path(__file__).parent


def prepare_batch_tensors(
    n_train: int = 6031, n_holdout: int = 1508, scan_limit: int = 7807,
    seq_len: int = 3, split_seed: int = 42, nproc=None,
    feature_selection: str = "first",
):
    sys.path.insert(0, str(_THIS_DIR.parent))
    import prepare_b3db_mordred as _mrd

    (train_inp, train_tgt, train_msk, n_tr,
     hold_inp, hold_tgt, hold_msk, n_ho, names) = _mrd.prepare_batch(
        n_train=n_train, n_holdout=n_holdout, scan_limit=scan_limit,
        seq_len=seq_len, split_seed=split_seed, nproc=nproc,
        feature_selection=feature_selection)

    d_head = _mrd.D_HEAD
    train_x = torch.tensor(train_inp, dtype=torch.float32).view(n_tr, seq_len, d_head)
    train_y = torch.tensor(train_tgt, dtype=torch.float32).view(n_tr, 1)
    hold_x = torch.tensor(hold_inp, dtype=torch.float32).view(n_ho, seq_len, d_head)
    hold_y = torch.tensor(hold_tgt, dtype=torch.float32).view(n_ho, 1)
    return train_x, train_y, hold_x, hold_y, names
