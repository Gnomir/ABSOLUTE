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
curated set of real ChEMBL potent actives (IC50/Ki/EC50 <= 100nM --
EC50 added K-376, 21.09.2026, see fetch_potent_activities()'s docstring
in scripts/build_target_reference_ligands.py for the live-verified root
cause: excluding EC50 silently dropped allosteric-modulator drug classes
such as CFTR correctors/potentiators from their own target's reference
set) for a target — NOT physical docking, no receptor 3D structure used
or implied. Built offline by scripts/build_target_reference_ligands.py,
covering 133 curated targets (see core/ml_models/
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


# 30.08.2026 (K-185 follow-up, partner's compliance ask): flag reference
# targets whose curated ligand set belongs to a controlled-substance class,
# rather than excluding them (audit/findings/K.md K-166/K-183 addenda,
# PAPER_TARGET_TRIAGE_DOSSIER_2026.md §8.3 -- full legal citation, verified
# via WebFetch against the actual statute text, not from memory). Scoped
# deliberately to targets this project has ACTUALLY used as reference data
# so far -- extend only when a new target is deliberately added, not by
# guessing a broader pharmacology list.
_CONTROLLED_SUBSTANCE_TARGET_CLASS: dict = {
    "dat": "стимулятори амфетамінового класу",
    "oprm1": "опіоїдні анальгетики",
}

_CONTROLLED_SUBSTANCE_LEGAL_BASIS = (
    'Закон України №60/95-ВР "Про наркотичні засоби, психотропні речовини '
    'і прекурсори" (15.02.1995), ст. 1 і 20'
)

_CONTROLLED_SUBSTANCE_EXPLANATION = (
    'Довідкові ліганди цієї цілі належать до класу контрольованих речовин. '
    'Ст. 1 закону визначає "обіг" вичерпним переліком фізичних операцій '
    '(культивування, виробництво, зберігання, перевезення, використання, '
    'збут тощо); ст. 20 покладає ліцензійну вимогу на юридичних осіб, що '
    'здійснюють фізичне використання цих речовин у наукових/навчальних '
    'цілях. Ця платформа виконує виключно комп\'ютерний, розрахунковий '
    'аналіз хімічної структури (2D Tanimoto-подібність) на публічних '
    'ChEMBL SMILES-записах уже затверджених препаратів -- жодного синтезу, '
    'фізичного зберігання, придбання чи розповсюдження речовини не '
    'здійснюється, тож ця діяльність не підпадає під визначення "обігу" '
    'і ліцензійна вимога статті 20 на неї не поширюється.'
)


def controlled_substance_notice(target_key: Optional[str]) -> Optional[dict]:
    """Returns a flagging dict when `target_key` (the canonical key from
    _resolve_target_key, e.g. "dat"/"oprm1") is a controlled-substance-class
    reference target, else None. Never guesses/classifies from the raw
    input string -- only ever matches the explicit, deliberately curated
    _CONTROLLED_SUBSTANCE_TARGET_CLASS mapping above."""
    if not target_key:
        return None
    target_class = _CONTROLLED_SUBSTANCE_TARGET_CLASS.get(target_key)
    if target_class is None:
        return None
    return {
        "flagged": True,
        "target_class": target_class,
        "legal_basis": _CONTROLLED_SUBSTANCE_LEGAL_BASIS,
        "explanation": _CONTROLLED_SUBSTANCE_EXPLANATION,
        "reference": "docs/papers/PAPER_TARGET_TRIAGE_DOSSIER_2026.md §8.3",
    }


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


def target_similarity_scores_batch(smiles_list: list, target_protein: str) -> list:
    """Batched equivalent of calling target_similarity_score() once per
    compound in smiles_list -- identical per-compound semantics and return
    shape (None for missing/unparseable SMILES or an unmapped target), but
    the dominant per-call cost is paid once instead of N times.

    Root cause this fixes: api/routes/pharma.py's virtual_screening() calls
    target_similarity_score() in a plain Python loop over every one of
    ScreenRequest.compounds (up to 1_000_000 by the model's own max_length).
    Profiled live 2026-08-11 against the real EGFR reference set: 0.448
    ms/call total, of which _tanimoto_max's per-query numpy call against
    the 150-compound reference matrix was 0.280ms (62%) -- projecting to
    ~45s for a 100_000-compound targeted screen (the platform's own
    documented effective payload ceiling from MAX_PAYLOAD_SIZE=10MB),
    blocking the async event loop for the whole gunicorn worker that whole
    time. Tanimoto similarity for binary fingerprints reduces to a dot
    product (AND-count) and popcount sums (OR-count = |A|+|B|-AND), so the
    whole (M queries x n_ref references) similarity matrix is one BLAS
    matmul instead of M separate small numpy calls -- verified
    bit-for-bit identical to target_similarity_score()'s per-compound
    result (see tests/unit/test_target_reference_screening.py).
    """
    n = len(smiles_list)
    key = _resolve_target_key(target_protein)
    if key is None or not _load() or key not in _data:
        return [None] * n

    from rdkit import Chem
    entry = _data[key]
    # float32, not int -- numpy's @ only uses BLAS for floating-point dtypes;
    # int32 matmul silently falls back to a slow generic loop (confirmed
    # empirically: int32 gave only ~1.8x speedup over the per-compound loop
    # at N=50_000 instead of the expected near-elimination of this cost).
    # Exact-integer-valued floats up to 2048 are exactly representable in
    # float32 (well within its 24-bit mantissa), so no precision is lost.
    ref_int = entry["fingerprints"].astype(np.float32)  # (n_ref, 2048), 0/1
    ref_sum = ref_int.sum(axis=1)                        # (n_ref,)

    valid_idx = []
    fps = []
    for i, smi in enumerate(smiles_list):
        if not smi:
            continue
        try:
            mol = Chem.MolFromSmiles(smi)
            if mol is None:
                continue
            fps.append(_morgan_fp(mol))
            valid_idx.append(i)
        except Exception as e:
            logger.warning("target_reference_screening: batch scoring failed for "
                            "one compound, target=%r: %r", target_protein, e)
            continue

    results: list = [None] * n
    if not valid_idx:
        return results

    query_int = np.stack(fps).astype(np.float32)        # (M, 2048), 0/1
    query_sum = query_int.sum(axis=1)                    # (M,)
    intersection = query_int @ ref_int.T                # (M, n_ref) -- AND-count, BLAS matmul
    union = query_sum[:, None] + ref_sum[None, :] - intersection
    with np.errstate(divide="ignore", invalid="ignore"):
        sims = np.where(union > 0, intersection / union, 0.0)
    max_sims = sims.max(axis=1)

    for pos, i in enumerate(valid_idx):
        results[i] = {
            "similarity": round(float(max_sims[pos]), 4),
            "target_key": key,
            "target_name": entry["target_name"],
            "chembl_target_id": entry["chembl_target_id"],
            "n_reference_compounds": entry["n_compounds"],
        }
    return results


def custom_reference_similarity_scores_batch(
    smiles_list: list, reference_active_smiles: list,
) -> list:
    """Batched max-Tanimoto similarity against an ARBITRARY, caller-supplied
    set of reference active SMILES -- not limited to the curated 8-target
    joblib database above (target_similarity_scores_batch), which only
    covers pre-built ChEMBL reference sets for named targets.

    K-257 (12.09.2026, audit/findings/K.md): built for the Batch Grover
    Pre-Filter cascade's optional "Target-Aware Tanimoto" boost, so a
    researcher who already knows real active compounds for their OWN
    target (not one of the 8 curated ones) can supply them directly. This
    is the same vectorized bitwise-Tanimoto math as
    target_similarity_scores_batch() (BLAS matmul AND-count + popcount
    OR-count), generalized to take reference fingerprints computed live
    from the caller's SMILES instead of a pre-built joblib entry -- no
    other part of this module's curated-target machinery is touched.

    Returns a list the same length as smiles_list; each entry is either
    None (unparseable SMILES) or a float in [0, 1] (max Tanimoto against
    any of the supplied reference actives). Returns an all-None list of
    the input length (never raises) if reference_active_smiles is empty
    or none of its entries parse -- the caller decides how to treat that
    (K-257's cascade integration falls back to no boost, not an error).
    """
    n = len(smiles_list)
    valid_refs = [s for s in (reference_active_smiles or []) if s and s.strip()]
    if not valid_refs:
        return [None] * n

    from rdkit import Chem

    ref_fps = []
    for smi in valid_refs:
        try:
            mol = Chem.MolFromSmiles(smi)
            if mol is not None:
                ref_fps.append(_morgan_fp(mol))
        except Exception as e:
            logger.warning("target_reference_screening: reference SMILES failed to "
                            "parse, skipped: %r", e)
    if not ref_fps:
        return [None] * n

    ref_int = np.stack(ref_fps).astype(np.float32)   # (n_ref, 2048), 0/1
    ref_sum = ref_int.sum(axis=1)                     # (n_ref,)

    valid_idx = []
    query_fps = []
    for i, smi in enumerate(smiles_list):
        if not smi:
            continue
        try:
            mol = Chem.MolFromSmiles(smi)
            if mol is None:
                continue
            query_fps.append(_morgan_fp(mol))
            valid_idx.append(i)
        except Exception as e:
            logger.warning("target_reference_screening: custom-reference batch "
                            "scoring failed for one compound: %r", e)
            continue

    results: list = [None] * n
    if not valid_idx:
        return results

    query_int = np.stack(query_fps).astype(np.float32)   # (M, 2048), 0/1
    query_sum = query_int.sum(axis=1)                     # (M,)
    intersection = query_int @ ref_int.T                  # (M, n_ref)
    union = query_sum[:, None] + ref_sum[None, :] - intersection
    with np.errstate(divide="ignore", invalid="ignore"):
        sims = np.where(union > 0, intersection / union, 0.0)
    max_sims = sims.max(axis=1)

    for pos, i in enumerate(valid_idx):
        results[i] = round(float(max_sims[pos]), 4)
    return results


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


def _warm_reference_ligands() -> None:
    """K-299 (18.09.2026, audit/findings/K.md): eagerly pay _load()'s
    one-time joblib.load() cost (target_reference_ligands.joblib, 133
    curated targets) at worker startup instead of on whichever real
    request happens to be first. Live-profiled: the first-ever call in a
    fresh process costs ~176ms; every call after that costs ~0.9ms. This
    is very likely the real explanation for K-294's original live-verify
    measurement of target_similarity_ms=243.164ms on a freshly rebuilt
    container -- corrected in docs/papers/
    CANDIDATE_REFERAT_DISCOVERY_ORACLE_ADMET_CERT_2026.md once this fix
    was verified. Same class of fix as api/utils/cheminformatics.py::
    _warm_sascorer() and core/approved_drug_novelty.py::
    _warm_novelty_reference() (both K-299) -- each of the 4 gunicorn
    workers pays this once at its own startup, never at request time.
    Safe to call multiple times (no-op once _data is set)."""
    try:
        target_similarity_scores_batch(["C"], "egfr")  # methane -- trivial, always parses
        logger.info("target_reference_screening: reference-ligand warm-up succeeded")
    except Exception as e:
        logger.warning("target_reference_screening: warm-up failed (non-fatal): %s", e)


# Trigger pre-warm at import time, same convention as _engine_shared.py's
# WASM engine, cheminformatics.py's sascorer, and approved_drug_novelty.py's
# reference set -- skipped in TEST_MODE.
import os as _os
if _os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_reference_ligands()
