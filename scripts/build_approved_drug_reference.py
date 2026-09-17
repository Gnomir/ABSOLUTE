"""
K-296 (16.09.2026): builds a real reference dataset of known approved-drug
fingerprints for novelty scoring (core/approved_drug_novelty.py).

Root cause this addresses: K-295's exploratory analysis found that the
platform's target-aware Tanimoto scoring ranks by similarity to KNOWN
curated actives BY CONSTRUCTION -- a high-scoring compound is, almost by
definition, a close structural analog of something already known. Partner
(16.09.2026): "Ліки вже існують, їх знають. Іше знайти не відомі
молекули для створення ліків якіх ще не має." Chose (of 3 proposed
integration options) a Pareto-front extension: novelty as a 4th objective
alongside binding/ADMET/SA-score, not mixed into a single composite score.

Does NOT repeat K-293's live ChEMBL REST API fetch -- that data is already
real and already on disk (experiments/pharma_discovery_e2e/
_chembl_drug_structures_cache.json, 2111 real approved (max_phase=4)
molecule_chembl_id -> SMILES pairs, live-fetched 15.09.2026 for K-293).
This script only computes canonical-parent Morgan fingerprints from that
already-verified-real data -- runs locally (.venv has RDKit), no network.

Same convention as scripts/build_target_reference_ligands.py: RDKit
Morgan generator, radius=2, 2048 bits, parent structure only (salts/
counter-ions stripped via GetMolFrags + largest-fragment selection).

Run:
    .venv/Scripts/python.exe scripts/build_approved_drug_reference.py

Output: core/ml_models/approved_drug_reference.joblib
    {"fingerprints": np.ndarray (n, 2048) int8,
     "chembl_ids": [str, ...],
     "n_compounds": int,
     "built_at": "2026-09-16",
     "source": "K-293 ChEMBL REST API fetch (experiments/pharma_discovery_e2e/_chembl_drug_structures_cache.json)"}
"""
import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import rdFingerprintGenerator

RDLogger.DisableLog("rdApp.*")

_ROOT = Path(__file__).resolve().parent.parent
_CACHE_PATH = _ROOT / "experiments" / "pharma_discovery_e2e" / "_chembl_drug_structures_cache.json"
_OUT_DIR = _ROOT / "core" / "ml_models"
_OUT_PATH = _OUT_DIR / "approved_drug_reference.joblib"

_FP_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)


def canonical_parent_fp(smi: str):
    mol = Chem.MolFromSmiles(smi)
    if mol is None:
        return None
    frags = Chem.GetMolFrags(mol, asMols=True)
    parent = max(frags, key=lambda m: m.GetNumHeavyAtoms())
    fp = _FP_GEN.GetFingerprint(parent)
    arr = np.zeros((2048,), dtype=np.int8)
    for idx in fp.GetOnBits():
        arr[idx] = 1
    return arr


def main() -> None:
    cache = json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
    print(f"Loaded {len(cache)} real approved-drug SMILES from K-293's cache")

    chembl_ids, fps = [], []
    n_fail = 0
    for chembl_id, smi in cache.items():
        fp = canonical_parent_fp(smi)
        if fp is None:
            n_fail += 1
            continue
        chembl_ids.append(chembl_id)
        fps.append(fp)

    fingerprints = np.stack(fps).astype(np.int8)
    print(f"Built {len(chembl_ids)} real fingerprints ({n_fail} failed to parse)")

    _OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "fingerprints": fingerprints,
        "chembl_ids": chembl_ids,
        "n_compounds": len(chembl_ids),
        "built_at": date.today().isoformat(),
        "source": "K-293 ChEMBL REST API fetch (experiments/pharma_discovery_e2e/_chembl_drug_structures_cache.json)",
    }
    joblib.dump(payload, _OUT_PATH)
    print(f"Saved to {_OUT_PATH} ({_OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
