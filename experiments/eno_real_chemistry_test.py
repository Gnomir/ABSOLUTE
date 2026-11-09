# -*- coding: utf-8 -*-
"""
Entanglement Necessity Oracle (core/entanglement_necessity_oracle.py) run
against a REAL matrix instead of its own synthetic Q generators.

Context: /pharma/screen, /pharma/fold, /pharma/vqe all call ENO through
analyze_molecular_problem/analyze_screening_problem/analyze_folding_problem,
which build a SYNTHETIC QUBO purely from qubit/residue COUNT (fixed formula
or seed=123 Gaussian noise) -- never the actual chemistry of the request.
The module's own docstring admits this. This script instead feeds ENO's
real, unmodified statistics (compute_landscape_topology /
compute_entanglement_necessity) a REAL n x n matrix: pairwise Tanimoto
similarity between real ChEMBL potent actives for a real target, from
core/ml_models/target_reference_ligands.joblib (built by
scripts/build_target_reference_ligands.py, already used live by
core/target_reference_screening.py).

Question being tested (not assumed): does ENO's spectral-entropy /
ruggedness / curvature toolkit say anything real and distinguishing about
a real chemical series' scaffold diversity -- e.g. does a kinase inhibitor
set (EGFR, dominated by a few known scaffolds) look measurably different
from PARP1 (not a kinase, structurally distinct chemotype family)?

Does NOT modify core/entanglement_necessity_oracle.py or any live route --
isolated read-only experiment, per the project's "isolate before touching
shared code" convention.
"""
from __future__ import annotations

import sys
from pathlib import Path

import joblib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.entanglement_necessity_oracle import (
    compute_entanglement_necessity,
    compute_landscape_topology,
)

_PAYLOAD_PATH = Path(__file__).resolve().parent.parent / "core" / "ml_models" / "target_reference_ligands.joblib"


def tanimoto_matrix(fps: np.ndarray) -> np.ndarray:
    """Real pairwise Tanimoto similarity matrix, n x n, from n x 2048
    Morgan-fingerprint bit vectors (int8, 0/1)."""
    fps_bool = fps.astype(bool)
    n = fps_bool.shape[0]
    sim = np.zeros((n, n), dtype=np.float64)
    for i in range(n):
        inter = np.logical_and(fps_bool, fps_bool[i]).sum(axis=1)
        union = np.logical_or(fps_bool, fps_bool[i]).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            sim[i] = np.where(union > 0, inter / union, 0.0)
    return sim


def run_target(data: dict, key: str) -> None:
    entry = data[key]
    fps = entry["fingerprints"]
    name = entry["target_name"]
    n = entry["n_compounds"]

    sim = tanimoto_matrix(fps)
    # Q must not be trivially self-dominated by the diagonal (similarity=1.0
    # on the diagonal always) -- ENO's own topology fn already excludes the
    # diagonal for curvature (i != j), and ruggedness/spectral use the full
    # symmetric matrix as-is, matching how it treats any other Q it's given.
    topo = compute_landscape_topology(sim.tolist())
    report = compute_entanglement_necessity(sim.tolist(), topology=topo)

    mean_offdiag_sim = float((sim.sum() - np.trace(sim)) / (n * (n - 1)))

    print(f"\n=== {key.upper()} ({name}, n={n} real ChEMBL actives) ===")
    print(f"  mean pairwise Tanimoto similarity : {mean_offdiag_sim:.4f}")
    print(f"  curvature_mean (topology)         : {topo.curvature_mean:.4f}")
    print(f"  curvature_variance                : {topo.curvature_variance:.6f}")
    print(f"  spectral_gap (lambda2/lambda1)    : {topo.spectral_gap:.4f}")
    print(f"  ruggedness                        : {topo.ruggedness:.4f}")
    print(f"  sparsity                          : {topo.sparsity:.4f}")
    print(f"  ENI                               : {report.eni:.4f}")
    print(f"  domain                            : {report.domain}")


if __name__ == "__main__":
    payload = joblib.load(_PAYLOAD_PATH)
    data = payload["data"]
    print(f"Loaded {len(data)} real curated targets: {list(data.keys())}")

    # All 8 real curated targets this time -- 4-target sample showed a
    # possible spectral_gap/diversity signal but was too small to trust.
    for key in data.keys():
        run_target(data, key)
