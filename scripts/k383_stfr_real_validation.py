# -*- coding: utf-8 -*-
"""
K-383 (22.09.2026): real, SMILES-based implementation and validation of the
STFR (Spectral-Topological Field Resonance) method proposed in
D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\stfr\\метод-stfr.md.

Why a fresh implementation instead of running the provided scripts: none of
the 4 .py files in that folder (stfr_spectral_prototype.py,
stfr_layer2_engine.py, stfr_layer6_generator.py, stfr_unified_system.py)
import RDKit or contain any SMILES-parsing code at all (grep-confirmed) --
despite the method's own pipeline diagram explicitly starting from
"[Поле Кандидата / SMILES]". Every "experimental validation" in the source
document runs on hand-typed networkx.Graph() toy topologies (e.g.
nx.disjoint_union(nx.cycle_graph(5), nx.cycle_graph(6))) and hand-typed
charge arrays (np.array([-0.4, 0.5, -0.6, ...])) labeled as
"Nintedanib-like" but never derived from the real molecule. This is not a
tested prototype, it is an unverified design document (partner-confirmed,
22.09.2026: "цей метод ніколи ще не застосовувався в первинному скринінгу").

This script keeps the document's actual MATH (nothing here disputes the
Laplace-Beltrami / spectral graph theory itself, which is real, standard
mathematics) but replaces every toy input with real chemistry:
  - graph: RDKit heavy-atom bond graph from a real SMILES (not a hand-drawn
    networkx toy graph)
  - charges q_i: real Gasteiger partial charges (AllChem.ComputeGasteigerCharges),
    not hand-typed numbers
  - distance d_ij: RDKit's real topological (bond-path) distance matrix
    (Chem.GetDistanceMatrix), matching the document's own
    nx.floyd_warshall_numpy(graph) convention (graph-path distance, not 3D)

Tested against the exact same real data this session already has ground
truth for (K-376/K-379/K-380): Nintedanib vs VEGFR2's real 150-ligand
ChEMBL reference set (still-unresolved genuine scaffold-hopping case), a
real unrelated-drug negative control set, and the same VEGFR2 positive
controls (Sunitinib) already tested with 2D Tanimoto and Pharm2D.
"""
import json
import sys
import time

sys.path.insert(0, "/app")

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem

sys.path.insert(0, "/app/scripts")
from build_target_reference_ligands import fetch_potent_activities, canonical_smiles

import os as _os
K_HARMONICS = int(_os.environ.get("STFR_K", "8"))
SIGMA_D = 1.2
SIGMA_Q = 0.5


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def mol_to_stfr_vector(smiles: str, k: int = K_HARMONICS):
    """Real SMILES -> real charges/graph -> real spectral vector. Returns
    None on any real failure (unparseable SMILES, Gasteiger charge
    computation failure) -- never fabricates a fallback vector."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    n = mol.GetNumAtoms()
    if n < 2:
        return None
    try:
        AllChem.ComputeGasteigerCharges(mol)
        charges = np.array([
            float(a.GetProp("_GasteigerCharge")) for a in mol.GetAtoms()
        ])
    except Exception:
        return None
    if not np.all(np.isfinite(charges)):
        return None  # Gasteiger can produce NaN for some exotic valences -- honest failure, not a silent zero-fill

    dist_matrix = Chem.GetDistanceMatrix(mol)  # real topological (bond-path) distances

    q_diff = np.abs(charges[:, None] - charges[None, :])
    W = np.exp(-(dist_matrix ** 2) / (2.0 * SIGMA_D ** 2)) * np.exp(-(q_diff ** 2) / (2.0 * SIGMA_Q ** 2))
    np.fill_diagonal(W, 0.0)

    degrees = W.sum(axis=1)
    degrees[degrees == 0] = 1e-12
    D_inv_sqrt = np.diag(1.0 / np.sqrt(degrees))
    L_LB = np.eye(n) - D_inv_sqrt @ W @ D_inv_sqrt

    evals = np.linalg.eigvalsh(L_LB)
    evals = np.sort(np.real(evals))
    if len(evals) < k:
        evals = np.pad(evals, (0, k - len(evals)), mode="edge")
    else:
        evals = evals[:k]
    return np.tanh(evals)


def stfr_resonance(S1: np.ndarray, S2: np.ndarray) -> float:
    D = float(np.linalg.norm(S1 - S2))
    return max(0.0, 1.0 - D / np.sqrt(len(S1)))


def main():
    log("Fetching VEGFR2's real 150-ligand reference set (same live fetch K-376/K-379/K-380 already used)...")
    VEGFR2_CHEMBL_ID = "CHEMBL279"  # KDR -- same ID K-380's script already confirmed live
    activities = fetch_potent_activities(VEGFR2_CHEMBL_ID)
    best_by_cid = {}
    for a in activities:
        val, smi, cid = a.get("standard_value"), a.get("canonical_smiles"), a.get("molecule_chembl_id")
        if val is None or smi is None or cid is None:
            continue
        try:
            val_f = float(val)
        except (TypeError, ValueError):
            continue
        if val_f <= 0:
            continue
        if cid not in best_by_cid or val_f < best_by_cid[cid][1]:
            best_by_cid[cid] = (smi, val_f)
    potent = sorted(((s, v) for s, v in best_by_cid.values() if v <= 100.0), key=lambda t: t[1])
    ref_smiles, seen = [], set()
    for smi, _ in potent:
        c = canonical_smiles(smi)
        if c and c not in seen:
            seen.add(c)
            ref_smiles.append(c)
        if len(ref_smiles) >= 150:
            break
    log(f"  {len(ref_smiles)} reference ligands")

    log("Computing real STFR vectors for the reference set...")
    ref_vectors = []
    for smi in ref_smiles:
        v = mol_to_stfr_vector(smi)
        if v is not None:
            ref_vectors.append(v)
    log(f"  {len(ref_vectors)}/{len(ref_smiles)} computed successfully")

    test_compounds = {
        # Already-known 2D Tanimoto / Pharm2D numbers this session measured live:
        "Nintedanib (VEGFR2, T=0.2632, Pharm2D=0.3479, still below T>=0.43 threshold)":
            "COC(=O)c1ccc2c(c1)NC(=O)/C2=C(\\Nc1ccc(N(C)C(=O)CN2CCN(C)CC2)cc1)c1ccccc1",
        "Sunitinib (VEGFR2, T=1.0 already caught -- positive control)":
            None,  # fetched live below
        "Aspirin (real unrelated drug -- negative control)":
            "CC(=O)OC1=CC=CC=C1C(=O)O",
        "Metformin (real unrelated drug -- negative control)":
            "CN(C)C(=N)NC(=N)N",
        "Caffeine (real unrelated drug -- negative control)":
            "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
    }
    import urllib.request
    url = "https://www.ebi.ac.uk/chembl/api/data/molecule/CHEMBL535.json"  # Sunitinib
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    test_compounds["Sunitinib (VEGFR2, T=1.0 already caught -- positive control)"] = \
        d["molecule_structures"]["canonical_smiles"]

    log("Computing real STFR resonance for test compounds vs VEGFR2 reference set...")
    results = {}
    for name, smi in test_compounds.items():
        v = mol_to_stfr_vector(smi)
        if v is None:
            log(f"  {name}: FAILED to compute STFR vector")
            continue
        sims = [stfr_resonance(v, rv) for rv in ref_vectors]
        max_r = max(sims)
        results[name] = max_r
        log(f"  {name}: STFR max resonance = {max_r:.4f}")

    print("\n" + "=" * 78)
    print("K-383 -- REAL STFR validation results (real SMILES, real Gasteiger charges,")
    print("real RDKit topological distances, real VEGFR2 150-ligand reference set)")
    print("=" * 78)
    for name, r in results.items():
        print(f"  {name}: {r:.4f}")

    with open("/app/k383_stfr_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    log("Wrote /app/k383_stfr_results.json")


if __name__ == "__main__":
    main()
