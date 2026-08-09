# -*- coding: utf-8 -*-
"""
Target-aware binding score for /pharma/screen — closes the root-cause gap
found in docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md §4-5/7.3-7.4:
virtual_screening()'s binding_energy formula never read ScreenRequest.
target_protein at all, so the same compound scored identically against
any two named targets (empirically confirmed: 0/5 real EGFR inhibitors
passed a "hit" threshold against their own real target; Ibuprofen and
Paracetamol did, purely because the formula only ever compared MW/logP
to fixed generic constants).

This module provides real, ligand-based similarity: 2D Tanimoto
similarity (Morgan fingerprints) between a candidate compound and a
curated set of real ChEMBL potent actives (IC50/Ki <= 100nM) for a
target — NOT physical docking, no receptor 3D structure used or implied.
Built offline by scripts/build_target_reference_ligands.py, covering 8
well-documented oncology/kinase targets (see core/ml_models/
target_reference_ligands.joblib's manifest for the exact list).

For any target NOT in the curated set, or when the compound has no
parseable SMILES, this returns None — callers fall back to the existing
_target_profile() SHA-256 proxy (or the plain generic formula), never a
hard failure.
"""
from __future__ import annotations

import logging
import re
import threading
from pathlib import Path
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

_MODEL_PATH = Path(__file__).resolve().parent / "ml_models" / "target_reference_ligands.joblib"

_lock = threading.Lock()
_data: Optional[dict] = None
_alias_map: Optional[dict] = None
_manifest: Optional[dict] = None
_load_attempted = False


def _load() -> bool:
    global _data, _alias_map, _manifest, _load_attempted
    if _load_attempted:
        return _data is not None
    with _lock:
        if _load_attempted:
            return _data is not None
        _load_attempted = True
        try:
            import joblib
            if not _MODEL_PATH.exists():
                logger.info("target_reference_screening: %s not found — "
                            "target_protein falls back to the generic/hash "
                            "profile", _MODEL_PATH)
                return False
            payload = joblib.load(_MODEL_PATH)
            _data = payload["data"]
            _alias_map = payload["alias_map"]
            _manifest = payload["manifest"]
            logger.info("target_reference_screening: loaded %d curated targets",
                        len(_data))
            return True
        except Exception as e:
            logger.warning("target_reference_screening: failed to load: %r", e)
            _data = None
            return False


def known_targets() -> list:
    _load()
    return sorted((_manifest or {}).get("targets", {}).keys())


def get_manifest() -> Optional[dict]:
    _load()
    return _manifest


_NORMALIZE_RE = re.compile(r"[\s_-]+")


def _normalize_target_name(name: str) -> str:
    return _NORMALIZE_RE.sub("", (name or "").strip().lower())


def _resolve_target_key(target_protein: str) -> Optional[str]:
    if not _load():
        return None
    norm = _normalize_target_name(target_protein)
    for alias, key in _alias_map.items():
        if _normalize_target_name(alias) == norm:
            return key
    return None


def _morgan_fp(mol) -> np.ndarray:
    from rdkit.Chem import rdFingerprintGenerator
    fp_gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    fp = fp_gen.GetFingerprint(mol)
    arr = np.zeros((2048,), dtype=np.int8)
    for idx in fp.GetOnBits():
        arr[idx] = 1
    return arr


def _tanimoto_max(query_fp: np.ndarray, ref_fps: np.ndarray) -> float:
    """Max Tanimoto similarity of query against every reference fingerprint."""
    query = query_fp.astype(bool)
    refs = ref_fps.astype(bool)
    intersection = np.logical_and(refs, query).sum(axis=1)
    union = np.logical_or(refs, query).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        sims = np.where(union > 0, intersection / union, 0.0)
    return float(sims.max()) if len(sims) else 0.0


def target_similarity_score(smiles: Optional[str], target_protein: str) -> Optional[dict]:
    """
    Returns None when the target isn't in the curated set, or the SMILES
    is missing/unparseable — callers must have a fallback for None.

    Otherwise returns:
        {"similarity": float in [0,1],   # max Tanimoto vs known potent actives
         "target_key": str,
         "target_name": str,             # real ChEMBL preferred name
         "chembl_target_id": str,
         "n_reference_compounds": int}
    """
    if not smiles:
        return None
    key = _resolve_target_key(target_protein)
    if key is None:
        return None
    if not _load() or key not in _data:
        return None

    try:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return None
        query_fp = _morgan_fp(mol)
        entry = _data[key]
        similarity = _tanimoto_max(query_fp, entry["fingerprints"])
        return {
            "similarity": round(similarity, 4),
            "target_key": key,
            "target_name": entry["target_name"],
            "chembl_target_id": entry["chembl_target_id"],
            "n_reference_compounds": entry["n_compounds"],
        }
    except Exception as e:
        logger.warning("target_reference_screening: scoring failed for target=%r: %r",
                        target_protein, e)
        return None
