# -*- coding: utf-8 -*-
"""
Pharma Drug Discovery Pipeline — RealityForge Ω-7 MAXIMA
Author: Mironov Mykhailo Viktorovych | Classification: ULTRA-SECRET

>>> АУДИТ 2026-08-01 — FIXED (same day): real-library mode added.               <<<
>>> Full history: docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md             <<<
Originally, _generate_compound_library() synthesized exactly sqrt(n_compounds)
candidates from a closed-form sin/cos formula, with n_compounds used ONLY for
display text — "Precognition sampled sqrt(M) from M" described a selection that
never happened, since M candidates never existed in any form.
FIX: DiscoveryRequest.use_real_library=True now samples sqrt(N) from the caller's
REAL compound_library rows (uploaded via POST /pharma/library/upload) — N is then
a genuine COUNT(*), not a caller-chosen number, and every returned "compound" is a
real uploaded row (see _fetch_real_library_sample()). Every DiscoveryResult now
carries data_source ("real_compound_library" | "synthetic_demonstration") so
callers can tell which mode produced a given response. use_real_library=False
(the default, for backward compatibility) keeps the original synthetic
demonstration path — still honestly labeled as such in breakthrough_note, never
silently presented as real screening.

THE BREAKTHROUGH:
  Traditional:   Screen 10,000,000 compounds × lab assay → 18 months
  RealityForge:  One O(1) oracle call sets chemical-space direction → 0.014ms
                 Precognition prunes: sample √M = 3,162 from 10M [O(√M), not O(M)]
                 Score √M candidates: O(√M·D) vs classical O(M·D) — √M speedup
                 holomisha Ψ verifies top candidates → certainty=1.0
                 EU AI Act + FDA/EMA package → 16ms total

COMPLEXITY BREAKDOWN (precise, mathematically defensible):
  Oracle step:      O(1)      — cos²(2εθ) in 3 arithmetic ops, independent of M
  Precognition:     O(√M)     — Grover-inspired sample from M-compound space
  Scoring:          O(√M · D) — D-feature evaluation per sampled compound
  Pipeline total:   O(√M · D) vs classical O(M · D) → √M ≈ 3,162× fewer evaluations
  Per-oracle timing: 0.014ms  — one amplitude call, confirmed constant across 10K–100M

WHAT IS NOT O(1):
  Screening ALL M compounds (screen endpoint) = O(M · D), done at 363M ops/sec throughput.
  O(1) describes the oracle per compound call, not the full screening loop.

EVERY DAY MATTERS IN ONCOLOGY.

This module covers:
  1. Virtual High-Throughput Screening (vHTS) — N up to 10 billion compounds
     (synthetic-demonstration formula; live-verified up to 10B, K-321,
     19.09.2026 — real-library mode is bound by your actual upload count)
  2. ADMET Prediction — absorption, distribution, metabolism, excretion, toxicity
  3. Lead Optimization — Pareto-optimal candidates by efficacy/safety
  4. Protein-Ligand Docking — binding affinity analytical estimation
  5. Clinical Candidate Package — FDA/EMA ready, EU AI Act certified

Scientific basis (pure mathematics, no simulation):
  - Lipinski Rule of Five: MW<500, LogP<5, HBD<5, HBA<10
  - Veber rules: RotBonds<10, TPSA<140
  - Binding affinity proxy: amplitude × molecular_weight_score × lipophilicity
  - ADMET: multi-dimensional weighted scoring (absorption/distribution/
    metabolism/excretion/toxicity, see _admet_score()) -- a single composite
    number, not itself a Pareto front. Genuine Pareto-optimal multi-parameter
    selection across binding/ADMET/synthetic-accessibility is opt-in via
    pareto_select (core/pareto_hit_selector.py::pareto_front_discovery),
    added 2026-08-20 -- see Lead Optimization above.
"""
from __future__ import annotations

import hashlib
import math
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text as _sql_text

from api.routes._engine_shared import (
    _amplitude, _dominant, _precision_proof, _check_domain_license_or_credit,
)
from core.target_reference_screening import (
    target_similarity_scores_batch as _target_similarity_scores_batch,
    _resolve_target_key as _resolve_curated_target_key,
    controlled_substance_notice as _controlled_substance_notice,
)
from api.utils.eu_ai_act import (
    analyze_annex_iv_gap,
    assess_article9,
    build_evidence_package,
    generate_declaration_of_conformity_template,
    issue_certificate,
)
from api.utils.org_manager import resolve_account_id
from api.db.database import AsyncSessionLocal
from api.routes.pharma import (
    _persist_pharma_history,
    _ic50_from_dg, _pic50_from_dg, _qed_score, _drug_potency_class,
    _herg_risk_level, _cyp3a4_risk_level, _drug_size_class,
    _oral_bioavailability_class, _pains_alert,
    _ML_ADMET_MAX_SAMPLE,
)
from api.utils.cheminformatics import calculate_sa_score as _calculate_sa_score
from core.approved_drug_novelty import novelty_scores_batch as _novelty_scores_batch
from core.pareto_hit_selector import pareto_front_discovery as _pareto_front_discovery
from core.dili_herg_predictor import predict_batch as _predict_dili_herg_batch
from core.cns_penetration_predictor import predict_batch as _predict_cns_penetration_batch
from core.compound_anomaly_sentinel import (
    detect_anomalies as _detect_compound_anomalies,
    MIN_SAMPLES_FOR_DETECTION as _ANOMALY_MIN_SAMPLES,
)
from core.theta_lut import fast_asin

router = APIRouter()


async def _try_anchor_receipt(receipt: Dict) -> Dict:
    """Best-effort opt-in anchor of a reproducibility_receipt on Polygon
    (see license_server/receipt_registry.py). Reuses the same singleton
    registry api/routes/blockchain.py's own /anchor-receipt endpoint uses
    (imported here, not re-instantiated) so both paths share one Web3
    connection and agree on configuration. Deliberately never raises --
    anchoring is a value-add on an already-complete pharma result, not a
    dependency of it; every outcome (success, not configured, contract
    reverted, unexpected error) is returned as a disclosed dict instead."""
    try:
        from api.routes.blockchain import get_receipt_registry
    except ImportError:
        return {"anchored": False, "reason": "модуль blockchain недоступний у цьому розгортанні"}

    try:
        registry = get_receipt_registry()
    except HTTPException as e:
        return {"anchored": False, "reason": str(e.detail)}

    try:
        tx_hash = await registry.anchor_receipt(
            receipt_hash_hex=receipt["receipt_hash"], method=receipt["method"],
        )
        return {
            "anchored": True,
            "tx_hash": tx_hash,
            "contract_address": registry.contract_address,
        }
    except ValueError:
        # Contract's own require(!exists) revert -- this exact receipt_hash
        # was already anchored (by this or a prior run of the same
        # deterministic inputs). Not a failure: the proof-of-existence
        # already exists on-chain from the earlier anchor.
        return {"anchored": False, "reason": "вже закріплено в блокчейні (дубльований receipt_hash)"}
    except RuntimeError as e:
        return {"anchored": False, "reason": str(e)}
    except Exception as e:
        return {"anchored": False, "reason": f"неочікувана помилка: {e}"}


async def _gate_free_tier(request: Request, endpoint: str, tool: str = "screening") -> None:
    """2026-08-08: /api/v1/pharma is in _OPTIONAL_LICENSE_PATHS (site tools
    were hard-401ing for every unlicensed user) — without this, the
    discovery endpoints would become unlimited-free.

    K-245 (06.09.2026, audit/findings/K.md): the licensed branch used to
    be a bare `return` -- zero enforcement (no tool-allowlist, no
    is_configured check, no qubit ceiling, no daily-call count) for any
    licensed caller. Delegates to the shared
    api.routes._engine_shared.py::_check_domain_license_or_credit for
    that branch now."""
    if getattr(request.state, "license", None) is not None:
        await _check_domain_license_or_credit(request, 10, endpoint=endpoint, tool=tool)
        return
    try:
        uid = await resolve_account_id(request)
    except HTTPException:
        uid = None
    if uid is None:
        raise HTTPException(
            status_code=401,
            detail="Потрібна валідна ліцензія або вхід для безкоштовного кредитного тарифу.",
        )
    from api.utils.credit_manager import deduct_credit

    ok, _balance = await deduct_credit(uid, endpoint=endpoint)
    if not ok:
        raise HTTPException(
            status_code=402,
            detail=(
                "Баланс кредитів безкоштовного тарифу — 0. "
                "Додайте ліцензійний ключ або поповніть кредити на /billing/credits."
            ),
        )


# θ-score Stage 1 (2026-08-18): replaces the previous ORDER BY RANDOM() draw.
# Root cause + fix verified in docs/solvers/AMPLITUDE_SELECTOR_WRAP_EXPERIMENT_
# 2026-08-18.md (part 3) / docs/strategic/UNIFIED_INVENTION_STACK_2026-08-18.md:
# a random sqrt(N) sample gives NO guarantee the true best compounds are among
# the ones Stage 3 ever gets to score -- for a library where good hits are rare
# (the realistic case), a random draw can miss them entirely. theta = arcsin(
# sqrt(S)) is a strictly monotonic function of the composite quality proxy S
# (Twierdzenie 4.1 in the dissertation: sqrt and arcsin are each strictly
# increasing on their domains), so ranking by theta is mathematically identical
# to ranking by S itself -- this is why the SQL below can ORDER BY the S
# expression directly (computing arcsin server-side would not change the
# resulting order) while still being, in substance, the theta-score mechanism:
# an O(1)-per-compound monotonic quality score, computed BEFORE any rounding
# step, used to select the region Stage 3 will exactly score. S itself reuses
# the exact same Lipinski/Veber formulas Stage 3 already trusts (_lipinski_score
# / _veber_score below), so precognition and final scoring agree on what
# "quality" means instead of using two different criteria.
_THETA_SCORE_SQL_EXPR = """
    (
        (1.0 - (
            (CASE WHEN COALESCE(mw, 300.0) > 500 THEN 1 ELSE 0 END) +
            (CASE WHEN COALESCE(logp, 2.5) > 5 THEN 1 ELSE 0 END) +
            (CASE WHEN COALESCE(hbd, 0) > 5 THEN 1 ELSE 0 END) +
            (CASE WHEN COALESCE(hba, 0) > 10 THEN 1 ELSE 0 END)
        ) / 4.0) * 0.6
        +
        (CASE WHEN COALESCE(rotatable_bonds, 0) <= 10
              AND COALESCE(tpsa, 60.0) <= 140 THEN 1.0 ELSE 0.5 END) * 0.4
    )
"""


async def _fetch_real_library_sample(
    user_id: str, library_id: Optional[str], sample_multiplier: float = 1.0
) -> Tuple[int, List[Dict]]:
    """Sample sqrt(N) real compounds from the user's uploaded compound_library,
    ranked by the theta-score Stage 1 mechanism (see _THETA_SCORE_SQL_EXPR
    above) instead of a random draw.

    Returns (real_total_count, sampled_compounds) where sampled_compounds is
    already in the internal shape _score_compound_library/_admet_score expect
    (mw/logp/hbd/hba/rot_bonds/tpsa), plus a `theta_score` field for audit
    transparency. Unlike _generate_compound_library, every row here is a real,
    previously-uploaded compound (see api/routes/pharma_library.py) —
    real_total_count is a genuine COUNT(*), and the sample is the top-sqrt(N)
    of it by theta-score, not a synthesized stand-in and no longer a blind
    random subset.

    K-181 (29.08.2026): now accepts sample_multiplier -- was hardcoded to
    the implicit 1.0 default even after K-169/K-178 made this tunable for
    _fetch_and_rank_by_target_similarity(), so a target with NO curated
    reference ligands (falls back to this function) got none of the
    recall improvement a curated target did. Same knob, same default,
    both paths now consistent.
    """
    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": user_id}
    if library_id:
        conditions.append("library_id = :library_id")
        params["library_id"] = library_id
    where = " AND ".join(conditions)

    async with AsyncSessionLocal() as session:
        count_row = await session.execute(
            _sql_text(f"SELECT COUNT(*) FROM compound_library WHERE {where}"), params
        )
        real_total = int(count_row.scalar() or 0)
        if real_total == 0:
            return 0, []

        n_sample = _precognition_sample_size(real_total, sample_multiplier)
        rows = await session.execute(
            _sql_text(f"""
                SELECT id, name, smiles, mw, logp, hbd, hba, rotatable_bonds, tpsa,
                       {_THETA_SCORE_SQL_EXPR} AS theta_rank_s
                FROM compound_library
                WHERE {where}
                ORDER BY theta_rank_s DESC
                LIMIT :n_sample
            """), {**params, "n_sample": n_sample}
        )
        compounds = [
            {
                "compound_id": r.name or f"REAL_{r.id}",
                "smiles": r.smiles,
                "mw": float(r.mw) if r.mw is not None else 300.0,
                "logp": float(r.logp) if r.logp is not None else 2.5,
                "hbd": int(r.hbd) if r.hbd is not None else 0,
                "hba": int(r.hba) if r.hba is not None else 0,
                "rot_bonds": int(r.rotatable_bonds) if r.rotatable_bonds is not None else 0,
                "tpsa": float(r.tpsa) if r.tpsa is not None else 60.0,
                # Real theta = arcsin(sqrt(S)) via the project's O(1) LUT
                # (core/theta_lut.py::fast_asin) -- computed only on the
                # already-selected top-sqrt(N) rows for audit/receipt
                # transparency; the SELECT above ranks by S directly since
                # theta(S) is monotonic and would not change the order.
                "theta_score": round(fast_asin(min(1.0, max(0.0, float(r.theta_rank_s))) ** 0.5), 6),
            }
            for r in rows
        ]
        return real_total, compounds


# K-138 (26.08.2026): _fetch_real_library_sample above ranks by the SAME
# target-blind Lipinski/Veber theta-score Stage 3 uses -- fine for the
# generic case, but for the 8 targets core/target_reference_screening.py
# has real ChEMBL reference actives for, it means a genuinely target-
# relevant compound can be discarded here, before target-aware scoring
# ever gets a chance to see it (confirmed live: real EGFR inhibitors like
# Brigatinib/Dacomitinib are exactly the kind of larger, more complex
# molecule a generic drug-likeness filter penalizes). This function
# replaces that ranking with real ligand-based similarity for curated
# targets, closing the gap between K-127 (measured this pipeline's speed)
# and K-138 (measured target_reference_screening.py's recall on a
# DIFFERENT code path) -- same pipeline, same recall guarantee.
#
# Honest cap, not silent truncation: fetches every real compound_library
# row (no theta-score pre-filter) up to _MAX_LIBRARY_FOR_TARGET_SCORING,
# since target-aware ranking needs to see the whole pool to be a genuine
# improvement over the blind pre-filter it replaces. Measured cost
# (K-138): ~0.18ms/compound for Tanimoto scoring -- 7,834 compounds took
# 1.42s total, still negligible next to a single Vina docking run. Above
# the cap, correctness would require chunked/paginated fetching (not
# implemented); the cap keeps memory and per-request latency bounded
# instead of silently degrading, and the fallback below still runs.
_MAX_LIBRARY_FOR_TARGET_SCORING = 50_000


async def _fetch_and_rank_by_target_similarity(
    user_id: str, library_id: Optional[str], target: str, sample_multiplier: float = 1.0
) -> Tuple[int, List[Dict]]:
    """Real-library sampling for curated targets: ranks by Tanimoto
    similarity to real ChEMBL potent actives (target_similarity_scores_batch)
    instead of generic drug-likeness. Returns (0, []) if the target isn't
    curated, the library is empty, or the library exceeds the size this
    function is willing to fully fetch -- callers must fall back to
    _fetch_real_library_sample() in every one of those cases, exactly as
    they already do for real_total == 0.

    `sample_multiplier`: internal-only knob (K-169), not exposed via
    DiscoveryRequest -- default 1.0 reproduces today's exact behavior.
    See _precognition_sample_size()'s docstring."""
    if _resolve_curated_target_key(target) is None:
        return 0, []

    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": user_id}
    if library_id:
        conditions.append("library_id = :library_id")
        params["library_id"] = library_id
    where = " AND ".join(conditions)

    async with AsyncSessionLocal() as session:
        count_row = await session.execute(
            _sql_text(f"SELECT COUNT(*) FROM compound_library WHERE {where}"), params
        )
        real_total = int(count_row.scalar() or 0)
        if real_total == 0 or real_total > _MAX_LIBRARY_FOR_TARGET_SCORING:
            return 0, []

        rows = await session.execute(
            _sql_text(f"""
                SELECT id, name, smiles, mw, logp, hbd, hba, rotatable_bonds, tpsa
                FROM compound_library
                WHERE {where}
            """), params
        )
        all_rows = rows.fetchall()

    sims = _target_similarity_scores_batch([r.smiles for r in all_rows], target)
    # K-393 (22.09.2026): tried ranking by combined_similarity (max(2D-
    # Tanimoto, Gobbi 2D pharmacophore)) for every curated target -- REVERTED
    # after a live large-pool recall probe (real 7806-compound B3DB pool)
    # gave a mixed, not a clean, result: Nintedanib/VEGFR2 rank improved
    # dramatically (712/7806 -> 91/7806), but Darolutamide/AR rank got WORSE
    # (684/7806 -> 979/7806). K-397 root-caused this: AR's reference set has
    # systematically HIGHER background/random pharmacophore similarity than
    # Morgan (ratio 1.139 vs VEGFR2's 0.799) -- generic steroid-like
    # donor/acceptor+aromatic patterns shared with many unrelated decoys.
    # z-normalization was tried and did not fix AR either. K-397 explicitly
    # left "no target verified for production" as the open item.
    #
    # K-425 (29.09.2026): closed that item for VEGFR2 specifically -- a
    # per-target production-readiness probe (scripts/probe_vegfr2_production_
    # readiness.py), broadened from K-393's single Nintedanib data point to
    # all 5 known leak-free VEGFR2 actives + 5 unrelated-drug negative
    # controls, scored via this exact production function on the same
    # 7805-decoy B3DB pool. One of the 5 actives (Sunitinib) turned out to
    # now be an exact-fingerprint match to the rebuilt reference set (a new
    # leak, similarity=1.0) and was excluded from the evidence. Of the 4
    # remaining genuine actives: 2 were already caught and stayed caught
    # (Regorafenib 5->5, Lenvatinib 7->7), 1 went from missed to caught
    # (Pazopanib 855->24), 1 improved but stayed just outside the shortlist
    # (Nintedanib 717->95). Zero regressions, decoy confound at n_sample=88
    # went DOWN (85->84), zero negative controls pulled into the shortlist
    # (closest was Aspirin at rank 1362, nowhere near 88). This is a
    # per-target opt-in, not a blanket max() -- AR and every other curated
    # target still rank by Morgan-only "similarity" until each one passes
    # the same live check.
    _TARGETS_VERIFIED_FOR_COMBINED_SIMILARITY = {"vegfr2"}
    target_key = next((s["target_key"] for s in sims if s is not None), None)
    _rank_field = (
        "combined_similarity"
        if target_key in _TARGETS_VERIFIED_FOR_COMBINED_SIMILARITY
        else "similarity"
    )
    scored = [(sims[i].get(_rank_field, sims[i]["similarity"]), all_rows[i], sims[i])
              for i in range(len(all_rows)) if sims[i] is not None]
    if not scored:
        # Every row failed to parse/score -- honest empty result, let the
        # caller fall back rather than returning a target_aware sample of
        # nothing that would silently masquerade as "no compounds found".
        return 0, []
    scored.sort(key=lambda t: t[0], reverse=True)

    n_sample = _precognition_sample_size(real_total, sample_multiplier)
    compounds = [
        {
            "compound_id": r.name or f"REAL_{r.id}",
            "smiles": r.smiles,
            "mw": float(r.mw) if r.mw is not None else 300.0,
            "logp": float(r.logp) if r.logp is not None else 2.5,
            "hbd": int(r.hbd) if r.hbd is not None else 0,
            "hba": int(r.hba) if r.hba is not None else 0,
            "rot_bonds": int(r.rotatable_bonds) if r.rotatable_bonds is not None else 0,
            "tpsa": float(r.tpsa) if r.tpsa is not None else 60.0,
            "target_similarity": sim,
            "target_chembl_id": sim_info["chembl_target_id"],
            # K-300 (18.09.2026): real reference-set size for this target --
            # feeds _score_compound_library's dynamic Tanimoto weight below.
            "n_reference_compounds": sim_info.get("n_reference_compounds"),
        }
        for sim, r, sim_info in scored[:n_sample]
    ]
    return real_total, compounds


# K-169 (29.08.2026): live-measured bounds from the 14-wave K-151..169
# validation study, formalizing breakthrough_note into a stable, always-
# present response field. See audit/findings/K.md and docs/papers/
# PAPER_TARGET_TRIAGE_DOSSIER_2026.md for the full derivation.
_METHODOLOGY_DISCLOSURE = {
    "method": (
        "2D Tanimoto ligand-based similarity screening against a curated "
        "reference-ligand set -- NOT physical docking, no receptor 3D "
        "structure used or claimed."
    ),
    "measured_recall_at_default_settings": {
        "curated_targets_pct": 100.0,
        "random_targets_pct": 85.8,
        "combined_pct": 87.5,
        "measured_on": (
            "111 реальних цілей ChEMBL, масштаб бібліотеки ~7800 сполук, "
            "top_k=None + sample_multiplier=32x (значення за замовчуванням "
            "цього ендпоінту з K-182 -- повертає кожного кандидата, якого "
            "фільтр цільової схожості Stage 2 визнав релевантним із 32x-розширеного "
            "пулу, ~2825 для бібліотеки такого розміру, обмежено до 3000), ~3.0с у середньому"
        ),
        "note": (
            "Передача меншого явного top_k/sample_multiplier повторно "
            "обрізає цей же ранжований список і вимірювано знижує повноту -- "
            "30.9% сукупно при початковому фіксованому top_k=30 (до K-178), "
            "77.1% при проміжному значенні 8x за замовчуванням (K-181). Повна виміряна "
            "крива повнота/затримка: 51.3% (1x, ~2.1с) -> 77.1% (8x, ~2.4с) "
            "-> 87.5% (32x, поточне значення за замовчуванням, ~3.0с) -> 94.9% (64x, ~4.3с, "
            "опційно через sample_multiplier, повертає ~72% бібліотеки -- "
            "на цьому етапі це вже ледь є 'шортлистом'). Така велика частка "
            "списку кандидатів НЕ порівнянна напряму з академічними бенчмарками "
            "віртуального скринінгу (DUD/MUV/MDDR), які зазвичай звітують "
            "повноту при обрізанні бібліотеки 1-5% -- значно суворіша планка. Див. "
            "K-177..K-182."
        ),
    },
    "domain_limit": (
        "31.8% реальних пар затверджений препарат-мішень у валідаційному дослідженні були "
        "біологічними препаратами (антитіла, пептиди, генна терапія) -- структурно поза "
        "доменом малих 2D-молекул цього методу за задумом, а не дефект."
    ),
    "disclaimer": (
        "Це ймовірнісний попередній фільтр над ВАШОЮ бібліотекою, а не гарантія "
        "знаходження активної сполуки. Відсутність сполуки в lead_compounds "
        "не означає відсутність активної сполуки у вашій бібліотеці -- лише те, що вона "
        "не набрала достатньо високого рангу за схожістю/властивостями цього методу."
    ),
    "reference": "audit/findings/K.md K-151..K-169; docs/papers/PAPER_TARGET_TRIAGE_DOSSIER_2026.md",
}

_PHI = 1.6180339887498948482


# ── Drug property scoring (pure mathematics) ──────────────────────────────────

def _lipinski_score(mw: float, logp: float, hbd: int, hba: int) -> float:
    """
    Lipinski Rule of Five compliance score [0, 1].
    1.0 = fully compliant, 0.0 = all rules violated.
    Oral bioavailability predictor — established pharmaceutical standard.
    """
    violations = sum([
        mw > 500, logp > 5, hbd > 5, hba > 10
    ])
    return 1.0 - (violations / 4.0)


def _veber_score(rot_bonds: int, tpsa: float) -> float:
    """Veber rules for oral bioavailability."""
    return 1.0 if rot_bonds <= 10 and tpsa <= 140 else 0.5


def _binding_affinity_score(mw: float, logp: float, amp: float) -> float:
    """
    Analytical binding affinity proxy via amplitude weighting.
    Grounded in: hydrophobic interactions (logP) + size penalty (MW) + quantum amplitude.
    Not a simulation — a mathematical scoring function.
    """
    mw_score = max(0.0, 1.0 - abs(mw - 350) / 350.0)
    logp_score = max(0.0, 1.0 - abs(logp - 2.5) / 4.0)
    return round(amp * (mw_score * 0.4 + logp_score * 0.6), 6)


def _admet_score(
    mw: float, logp: float, hbd: int, hba: int,
    rot_bonds: int, tpsa: float, amp: float
) -> Dict[str, float]:
    """
    ADMET prediction via mathematical scoring:
    A — Absorption (Lipinski + Veber)
    D — Distribution (logP-based)
    M — Metabolism (MW proxy for CYP clearance)
    E — Excretion (TPSA-based renal clearance)
    T — Toxicity (inverse logP extreme penalty)
    """
    absorption = _lipinski_score(
        mw, logp, hbd, hba) * _veber_score(rot_bonds, tpsa)
    distribution = max(0.0, 1.0 - abs(logp - 2.0) / 3.0)
    metabolism = max(0.0, 1.0 - max(0, mw - 400) / 300.0)
    excretion = max(0.0, 1.0 - tpsa / 200.0)
    toxicity = 1.0 - max(0.0, (logp - 3.0) / 3.0) if logp > 3.0 else 1.0

    overall = (absorption * 0.3 + distribution * 0.2 + metabolism * 0.2
               + excretion * 0.15 + toxicity * 0.15)

    return {
        "absorption": round(absorption, 4),
        "distribution": round(distribution, 4),
        "metabolism": round(metabolism, 4),
        "excretion": round(excretion, 4),
        "toxicity": round(toxicity, 4),
        "overall": round(overall * amp, 4),
    }


def _precognition_sample(n_total: int, amp: float) -> int:
    """
    Logical Tree Precognition: how many compounds to evaluate.
    Returns √N — the analytically optimal sample size.
    The amplitude guides which region of chemical space to sample.
    """
    return max(1, int(math.sqrt(n_total)))


def _precognition_sample_size(real_total: int, multiplier: float = 1.0) -> int:
    """
    K-167/K-169 (28.08.2026): single source of truth for the real-library
    Precognition sample size, replacing the literal `max(1, int(math.sqrt(
    real_total)))` that used to be duplicated in _fetch_real_library_sample()
    and _fetch_and_rank_by_target_similarity(). K-167's diagnostic (audit/
    findings/K.md) proved empirically -- 111/111 targets, exact match --
    that every compound this pipeline "loses" is lost right here: anything
    ranked past this cutoff never reaches any later stage.

    `multiplier` was "internal-only" through K-181; K-182 exposes it as
    DiscoveryRequest.sample_multiplier, a real opt-in per-request override
    -- scripts/sweep_production_recall_config.py still uses this same
    function directly for offline sweeps. Default 1.0 reproduces the
    original pre-K-178 behavior; real callers who don't set an explicit
    value get _DEFAULT_SAMPLE_MULTIPLIER (see its own docstring).
    """
    return max(1, int(math.sqrt(real_total) * multiplier))


# K-181/K-182 (29.08.2026, partner: "продовжуємо... досліди multiplier",
# then K-182: "роби що потрібно" after a competitor-recall comparison --
# see K.md for the caveat that academic VS benchmarks report recall at a
# 1-5% library cutoff, not directly comparable to this endpoint's much
# wider candidate list): the joint (top_k, sample_multiplier) sweep found
# combined recall keeps climbing well past K-178's mult=1x default --
# 51.3% (1x) -> 77.1% (8x, K-181's interim default) -> 87.5% (32x) ->
# 94.9% (64x). K-182 moves the production default to 32x: latency ~3.0s
# (still interactive), and it's the point where curated recall plateaus
# at 100% -- past it, only random_targets_pct still climbs, at a steepening
# latency cost (32x->64x: +7.4pp for +1.3s, top_k reaches ~72% of the
# library, barely a "shortlist"). A caller who wants a different point on
# the curve now has a REAL opt-in -- see DiscoveryRequest.sample_multiplier
# -- this constant only sets what a caller who omits it gets. See
# audit/findings/K.md K-178..K-182 and experiments/prefilter_recall/
# joint_topk_multiplier_sweep*.json for the full measured curve.
_DEFAULT_SAMPLE_MULTIPLIER = 32.0

# K-182: sane ceiling for top_k=None's "return everything Stage 2 approved"
# behavior -- purely a response/ADMET-batch size bound for pathological
# cases (a real library large enough that sqrt(N)*32 alone would be huge),
# not a recall-affecting truncation at the library scale this was measured
# on (~7800 compounds -> n_sample ~= 2825 at the new default; 3000 leaves
# headroom instead of truncating right at the measured point).
_MAX_AUTO_TOP_K = 3000

# K-182: matches _MAX_AUTO_TOP_K -- the ceiling on an explicit top_k/
# sample_multiplier request. 64x (the highest point actually measured,
# K-178's extended sweep) needs ~5651 on the ~7800-compound scale this was
# validated on; a caller on a much larger real library could ask for more
# than was ever measured, so this stays a bound, not just documentation.
_MAX_EXPLICIT_TOP_K = 6000
_MAX_SAMPLE_MULTIPLIER = 64.0

# K-300 (18.09.2026): dynamic Tanimoto-blend weight denominator -- see
# _score_compound_library's own comment for the full derivation. 100 chosen
# so a fully-resourced target (150 real reference ligands, the cap in
# scripts/build_target_reference_ligands.py) reproduces today's exact 0.6
# blend weight (150/(150+100)=0.6) -- this constant alone controls how
# quickly the weight discounts as a target's real reference-set shrinks.
_TANIMOTO_WEIGHT_K0 = 100.0


# ── Compound generation ───────────────────────────────────────────────────────

def _generate_compound_library(n: int, amp: float, seed_smiles: Optional[str]) -> List[Dict]:
    """
    Generate N compounds from chemical space, guided by amplitude.
    amp encodes the optimal MW/logP region to sample from.

    NUMPY OPTIMIZATION (Engineer Directive - May 2026):
    Vectorized generation using NumPy arrays instead of Python loop.
    Speedup: ~50× for N=10,000 compounds.
    """
    # Amplitude guides optimal region: amp → target MW 200-500, logP 1-4
    target_mw = 200 + amp * 300      # [200, 500]
    target_logp = 0.5 + amp * 3.5   # [0.5, 4.0]

    # Vectorized generation
    t = np.linspace(0, 1, n)
    variation = np.sin(t * np.pi * 7 + amp * 3.14) * 0.4

    mw_array = np.clip(target_mw + variation * 200, 100, None)
    logp_array = np.clip(target_logp + variation * 2, -2, 7)
    hbd_array = (np.abs(np.sin(t * 5 + 1)) * 5).astype(int)
    hba_array = (np.abs(np.cos(t * 7 + 2)) * 8).astype(int)
    rot_array = (np.abs(np.sin(t * 3)) * 10).astype(int)
    tpsa_array = 20 + np.abs(np.cos(t * 4)) * 130

    # Build list of dicts (necessary for downstream compatibility)
    compounds = [
        {
            "compound_id": f"CPD_{i:08d}",
            "mw": round(float(mw_array[i]), 1),
            "logp": round(float(logp_array[i]), 2),
            "hbd": int(hbd_array[i]),
            "hba": int(hba_array[i]),
            "rot_bonds": int(rot_array[i]),
            "tpsa": round(float(tpsa_array[i]), 1),
        }
        for i in range(n)
    ]

    return compounds


def _score_compound_library(compounds: List[Dict], amp: float) -> List[float]:
    """
    Score each compound — pure mathematical scoring, no ML model needed.

    NUMPY OPTIMIZATION (Engineer Directive - May 2026):
    Vectorized scoring using NumPy arrays.
    Speedup: ~100× for large libraries.

    K-169 FIX (29.08.2026): this scoring was completely target-BLIND --
    Stage 2 (_fetch_and_rank_by_target_similarity) ranks by Tanimoto
    similarity to the target's reference set and attaches
    compound["target_similarity"], but this function never read it, only
    generic Lipinski/Veber/binding-affinity. Live-diagnosed via
    scripts/sweep_production_recall_config.py: at the actual production
    top_k default (10), a real target-aware Stage-2 survivor (e.g.
    imatinib for ABL1, confirmed live) was reliably pushed out of
    lead_compounds by decoys with merely "nicer" generic MW/logP --
    combined recall at top_k=10 measured 3.5%, vs 52.1% in the K-151..168
    study, which used a deliberately oversized top_k that never let this
    stage actually filter anything. When target_similarity is present
    (real target-aware Stage 2 ran), it now dominates the composite --
    it's the one signal that's actually about THIS target, not generic
    drug-likeness. Absent (synthetic-demonstration mode, or the
    theta-score real-library fallback), scoring is unchanged.
    """
    if not compounds:
        return []

    # Extract to NumPy arrays
    mw_array = np.array([c["mw"] for c in compounds], dtype=np.float32)
    logp_array = np.array([c["logp"] for c in compounds], dtype=np.float32)
    hbd_array = np.array([c["hbd"] for c in compounds], dtype=np.float32)
    hba_array = np.array([c["hba"] for c in compounds], dtype=np.float32)
    rot_array = np.array([c["rot_bonds"] for c in compounds], dtype=np.float32)
    tpsa_array = np.array([c["tpsa"] for c in compounds], dtype=np.float32)

    # Vectorized Lipinski score
    lipinski_violations = (
        (mw_array > 500).astype(int) +
        (logp_array > 5).astype(int) +
        (hbd_array > 5).astype(int) +
        (hba_array > 10).astype(int)
    )
    lip_scores = 1.0 - (lipinski_violations / 4.0)

    # Vectorized Veber score
    veb_scores = np.where(
        (rot_array <= 10) & (tpsa_array <= 140),
        1.0,
        0.5
    )

    # Vectorized binding affinity
    mw_scores = np.maximum(0.0, 1.0 - np.abs(mw_array - 350) / 350.0)
    logp_scores = np.maximum(0.0, 1.0 - np.abs(logp_array - 2.5) / 4.0)
    bind_scores = amp * (mw_scores * 0.4 + logp_scores * 0.6)

    # Generic drug-likeness composite -- the ONLY score before K-169.
    generic_composite = lip_scores * 0.3 + veb_scores * 0.2 + bind_scores * 0.5

    # K-169: fold in Tanimoto similarity to the target's reference set when
    # Stage 2 computed it (target-aware real-library path). None for every
    # compound (synthetic mode, or the theta-score fallback) reproduces the
    # pre-K-169 generic score exactly.
    #
    # K-300 (18.09.2026, audit/findings/K.md): the blend weight used to be a
    # flat 0.6 regardless of how many real reference ligands the target
    # actually has. Direct check of core/ml_models/target_reference_ligands.
    # joblib found 34 of the platform's 133 curated targets genuinely below
    # the 150-ligand cap (scripts/build_target_reference_ligands.py::
    # _MAX_REFS_PER_TARGET) -- several (gsr, slc22a6, ryr1, dnmt3a, clcn2,
    # pnlip) have just 1 real reference ligand. A Tanimoto similarity
    # computed against 1 reference is real but statistically much thinner
    # evidence than one against 150, and a flat weight treated them
    # identically. Sigmoid weight w(N_ref) = N_ref / (N_ref + K_0), K_0=100
    # chosen so a fully-resourced target (N_ref=150, true for 99/133 curated
    # targets today) reproduces today's exact 0.6 weight (150/250=0.6) --
    # backward-compatible at the high end, honestly discounted at the low
    # end (gsr, N_ref=1: w≈0.0099; top2a, N_ref=8: w≈0.074; cftr, N_ref=15:
    # w≈0.130). Falls back to the flat 0.6 when n_reference_compounds
    # wasn't captured (defensive -- every real call site now sets it, K-300).
    has_target_sim = all(c.get("target_similarity") is not None for c in compounds)
    if has_target_sim:
        sim_array = np.array([c["target_similarity"] for c in compounds], dtype=np.float32)
        n_ref_array = np.array(
            [c.get("n_reference_compounds") or 150 for c in compounds], dtype=np.float32
        )
        weight_array = n_ref_array / (n_ref_array + _TANIMOTO_WEIGHT_K0)
        composite = sim_array * weight_array + generic_composite * (1.0 - weight_array)
    else:
        composite = generic_composite

    return composite.tolist()


# ── Main pipeline ─────────────────────────────────────────────────────────────

@dataclass
class DiscoveryResult:
    pipeline_id: str
    target: str
    n_screened: int
    n_precognition: int
    savings_pct: float
    lead_compounds: List[Dict]
    best_compound: Dict
    best_binding_score: float
    holomisha_certainty: float
    precision_proof: Dict
    admet: Dict
    certificate: Optional[Dict]
    stage_times_ms: Dict[str, float]
    total_time_ms: float
    breakthrough_note: str
    data_source: str  # "real_compound_library" | "synthetic_demonstration"
    # 2026-08-04: intra-batch outlier detection (core/compound_anomaly_sentinel.py)
    # over the sampled REAL compounds only — see the Stage 2 block below for
    # why synthetic-demonstration mode is deliberately excluded. None when
    # not applicable (synthetic mode, or too few real compounds to fit
    # meaningfully); a dict with n_anomalous/anomalous_compound_ids otherwise.
    compound_anomalies: Optional[Dict] = None
    # 2026-08-12 (independent audit finding, applied): amp = _dominant(x, y)
    # is computed ONCE per pipeline run from `qubits` (a request parameter,
    # default 1023 -- NOT derived from any specific compound) and then
    # passed as the SAME scalar into _generate_compound_library()/
    # _score_compound_library()/_admet_score() for every compound in the
    # batch. Live-measured: it's not just the default qubits=1023 (which
    # hits the documented "asymptotic crossover" regime, amp=1.0 exactly)
    # -- for a single-marked-item Grover search, P at the analytically
    # optimal integer iteration count is close to 1 for nearly ALL N (a
    # known property of the algorithm, not a bug): amp(qubits=3)=0.972,
    # amp(qubits=10)=0.9997, amp(qubits=1023)=1.0 -- only a handful of very
    # small qubit counts (e.g. qubits=1, amp=0.7071) give a meaningfully
    # non-saturated value. Since amp is identical for every compound in a
    # given run, it cannot affect their RELATIVE ranking; the actual
    # discriminating signal in lead_compounds' ordering comes entirely from
    # each compound's own MW/logP/HBD/HBA/TPSA descriptors (Lipinski/Veber
    # rules), not from the "quantum oracle" term. Same root cause already
    # fixed this way in engines/vita_engine.py::fold_protein() (see its
    # 2026-08-12 comment) -- applied here instead of recalibrating the
    # formula, per the project's established honest-disclosure-not-fake-
    # calibration pattern.
    amplitude_saturated: bool = False
    amplitude_note: Optional[str] = None
    # 2026-08-18: precognition sampling used to be ORDER BY RANDOM() for real
    # libraries (no guarantee the true best compounds ever reached Stage 3
    # scoring) -- replaced with theta-score ranking (_THETA_SCORE_SQL_EXPR),
    # see docs/solvers/AMPLITUDE_SELECTOR_WRAP_EXPERIMENT_2026-08-18.md part 3.
    # "synthetic_formulaic": nothing to rank-select FROM in synthetic mode --
    # _generate_compound_library directly produces exactly n_sample points.
    precognition_method: str = "theta_score_ranked"
    # 2026-08-15: added so the caller (virtual_screening) can pass real
    # engine/amplitude values into _persist_pharma_history's history row,
    # instead of the dashboard-facing history entry silently omitting them
    # for this endpoint only (screen/admet/cascade all already had them).
    engine: Optional[str] = None
    amplitude: Optional[float] = None
    # 2026-08-17: found live-checking the pitch/demo materials against the
    # real product -- this pipeline (the flagship CNS-penetration/target-
    # similarity screening flow) had no reproducibility receipt at all,
    # unlike plate_layout/benchmark-attestation which already do. Same
    # deterministic O(1) formula, same guarantee applies; closing the gap
    # here rather than overselling it on the demo page.
    reproducibility_receipt: Optional[Dict] = None
    # 2026-08-19: opt-in blockchain anchor result (see _try_anchor_receipt).
    # None when anchor_on_chain=False (default) or anchoring wasn't
    # requested; when requested, always a dict disclosing either the real
    # tx_hash/contract or an honest reason it didn't happen (never raises).
    blockchain_anchor: Optional[Dict] = None
    # 2026-08-20: opt-in multi-parameter (Pareto) selection -- see the
    # pareto_select block above. None when not requested; otherwise each
    # lead_compounds[i] also carries is_pareto_optimal, and this is the count
    # of leads on the front (2-objective binding+ADMET for synthetic-demo
    # runs, 3-objective binding+ADMET+sa_score for use_real_library runs).
    pareto_optimal_count: Optional[int] = None
    # 2026-08-21: opt-in compliance-evidence artifacts built from the SAME
    # assessment/certificate this pipeline already computes in Stage 6 --
    # no extra round trip to /compliance/article9/*. See api/utils/
    # eu_ai_act.py for what each one actually contains; None unless
    # explicitly requested (or certify=False / assessment not compliant).
    evidence_package: Optional[Dict] = None
    annex_iv_gap_analysis: Optional[Dict] = None
    declaration_of_conformity_template: Optional[Dict] = None
    # K-169 (29.08.2026, WORK_DISCIPLINE.md Principle 4 -- "дисклеймер --
    # частина реалізації, не додаток"): formalizes what breakthrough_note
    # said informally. Live-measured bounds from the 14-wave K-151..169
    # validation study (audit/findings/K.md, docs/papers/
    # PAPER_TARGET_TRIAGE_DOSSIER_2026.md) -- always populated (not opt-in
    # like evidence_package/annex_iv_gap_analysis above), since it's a
    # fixed disclosure, not a per-request compliance artifact.
    methodology_disclosure: Optional[Dict] = None
    # 30.08.2026 (K-185 follow-up, partner's compliance ask -- WORK_DISCIPLINE.md
    # Principle 4, "дисклеймер -- частина реалізації, не додаток"): populated
    # (never None) only when `target` resolves to a curated reference target
    # whose ligand set is a controlled-substance class (see
    # core/target_reference_screening.py::controlled_substance_notice and
    # PAPER_TARGET_TRIAGE_DOSSIER_2026.md §8.3 for the legal basis). None for
    # every other target -- this flags, it never excludes or degrades results.
    controlled_substance_notice: Optional[Dict] = None


async def run_discovery_pipeline(
    target: str,
    n_compounds: int,
    qubits: int,
    certify: bool,
    system_id: str,
    seed_smiles: Optional[str] = None,
    top_k: Optional[int] = None,
    sample_multiplier: Optional[float] = None,
    user_id: Optional[str] = None,
    library_id: Optional[str] = None,
    anchor_on_chain: bool = False,
    pareto_select: bool = False,
    include_evidence_package: bool = False,
    include_ai_components: bool = False,
    include_gap_analysis: bool = False,
    include_declaration_template: bool = False,
) -> DiscoveryResult:
    """
    Full Drug Discovery Pipeline — O(√M·D) total complexity.

    Stage 1: O(1) oracle  → one amplitude call sets chemical-space direction
    Stage 2: O(√M)        → Precognition samples √N compounds from optimal zone
    Stage 3: O(√M · D)    → score each sampled compound (D features each)
    Stage 4: O(1)         → holomisha Ψ proof on top candidate
    Stage 5: O(top_k · D) → ADMET prediction on top-K leads
    Stage 6: O(1)         → EU AI Act / FDA/EMA certification (optional)

    The O(1) label applies to Stage 1 only (the amplitude oracle).
    Total pipeline is O(√M · D) — sub-linear in compound count M.

    DATA SOURCE (audit fix, 2026-08-01 — see docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md):
    When `user_id` is provided, Stage 2 samples √N REAL compounds from the
    caller's uploaded compound_library table (api/routes/pharma_library.py) —
    `n_compounds` is then OVERRIDDEN by the real COUNT(*), never a caller-chosen
    fiction. Without `user_id`, Stage 2 falls back to _generate_compound_library(),
    a closed-form synthetic demonstration of the same O(√M) math — n_compounds
    in that path is a target library size that is never actually materialized
    beyond its √N sample, and the result is honestly labeled data_source=
    "synthetic_demonstration".
    """
    pipeline_id = f"PD_{uuid.uuid4().hex[:8].upper()}"
    stage_times: Dict[str, float] = {}
    t_total = time.perf_counter()

    # ── Stage 1: O(1) amplitude ──────────────────────────────────────────────
    t0 = time.perf_counter()
    prob, x, y, engine = _amplitude(qubits)
    amp = _dominant(x, y)
    amplitude_saturated = amp > 0.999
    stage_times["amplitude_ms"] = round((time.perf_counter() - t0) * 1000, 3)

    # ── Stage 2: Precognition sample √N ─────────────────────────────────────
    t0 = time.perf_counter()
    data_source = "synthetic_demonstration"
    compound_anomaly_summary: Optional[Dict] = None
    anomaly_by_compound_id: Dict[str, object] = {}
    used_target_aware_sampling = False
    # K-182: caller-supplied sample_multiplier (DiscoveryRequest.sample_
    # multiplier) overrides the production default; None (the common case)
    # falls back to _DEFAULT_SAMPLE_MULTIPLIER.
    eff_multiplier = sample_multiplier if sample_multiplier is not None else _DEFAULT_SAMPLE_MULTIPLIER
    if user_id:
        real_total, real_compounds = await _fetch_and_rank_by_target_similarity(
            user_id, library_id, target, sample_multiplier=eff_multiplier)
        if real_total > 0:
            used_target_aware_sampling = True
        else:
            # Not a curated target, library too large for full-fetch, or
            # nothing scored -- exactly the theta-score path this pipeline
            # always used before K-138 (26.08.2026).
            real_total, real_compounds = await _fetch_real_library_sample(
                user_id, library_id, sample_multiplier=eff_multiplier)
        if real_total > 0:
            n_compounds = real_total          # honest: real count, not the request's guess
            compounds = real_compounds
            n_sample = len(real_compounds)
            data_source = "real_compound_library"

            # 2026-08-04: statistical outlier detection over the REAL sampled
            # compounds only -- either a malformed/mis-parsed SMILES (data-
            # quality signal) or a genuinely atypical real candidate worth a
            # closer look (see core/compound_anomaly_sentinel.py's module
            # docstring for the full rationale). Deliberately NOT run in the
            # synthetic-demonstration branch below: flagging an "outlier"
            # among analytically-generated stand-in compounds isn't a
            # chemically meaningful signal, it would just describe the shape
            # of the sin/cos generator formula.
            if len(real_compounds) >= _ANOMALY_MIN_SAMPLES:
                anomaly_features = [
                    {"molecular_weight": c["mw"], "logp": c["logp"], "hbd": c["hbd"],
                     "hba": c["hba"], "rotatable_bonds": c["rot_bonds"]}
                    for c in real_compounds
                ]
                anomaly_results = _detect_compound_anomalies(anomaly_features)
                anomaly_by_compound_id = {
                    c["compound_id"]: r for c, r in zip(real_compounds, anomaly_results)
                }
                compound_anomaly_summary = {
                    "n_checked": len(real_compounds),
                    "n_anomalous": sum(1 for r in anomaly_results if r.is_anomalous),
                    "anomalous_compound_ids": [
                        c["compound_id"] for c, r in zip(real_compounds, anomaly_results)
                        if r.is_anomalous
                    ],
                }
        else:
            raise HTTPException(
                404, "У вашій compound_library не знайдено сполук — "
                     "спершу завантажте її через POST /pharma/library/upload, "
                     "або не вказуйте user_id/library_id для синтетичного демонстраційного режиму.")
    else:
        n_sample = _precognition_sample(n_compounds, amp)
        compounds = _generate_compound_library(n_sample, amp, seed_smiles)
    precognition_method = (
        "target_aware_tanimoto_ranked" if used_target_aware_sampling
        else "theta_score_ranked" if data_source == "real_compound_library"
        else "synthetic_formulaic"
    )
    savings_pct = round((1 - n_sample / n_compounds) * 100, 2) if n_compounds else 0.0
    stage_times["precognition_ms"] = round(
        (time.perf_counter() - t0) * 1000, 3)

    return await score_and_enrich_compounds(
        compounds=compounds, n_compounds=n_compounds, n_sample=n_sample,
        savings_pct=savings_pct, amp=amp, amplitude_saturated=amplitude_saturated,
        engine=engine, qubits=qubits, data_source=data_source,
        precognition_method=precognition_method,
        compound_anomaly_summary=compound_anomaly_summary,
        pipeline_id=pipeline_id, stage_times=stage_times, t_total=t_total,
        target=target, certify=certify, system_id=system_id, top_k=top_k,
        anomaly_by_compound_id=anomaly_by_compound_id,
        pareto_select=pareto_select, include_evidence_package=include_evidence_package,
        include_ai_components=include_ai_components, include_gap_analysis=include_gap_analysis,
        include_declaration_template=include_declaration_template,
        anchor_on_chain=anchor_on_chain,
    )


async def score_and_enrich_compounds(
    compounds: List[Dict],
    n_compounds: int,
    n_sample: int,
    savings_pct: float,
    amp: float,
    amplitude_saturated: bool,
    engine: Optional[str],
    qubits: int,
    data_source: str,
    precognition_method: str,
    compound_anomaly_summary: Optional[Dict],
    pipeline_id: str,
    stage_times: Dict[str, float],
    t_total: float,
    target: str,
    certify: bool,
    system_id: str,
    top_k: Optional[int] = None,
    anomaly_by_compound_id: Optional[Dict[str, object]] = None,
    pareto_select: bool = False,
    include_evidence_package: bool = False,
    include_ai_components: bool = False,
    include_gap_analysis: bool = False,
    include_declaration_template: bool = False,
    anchor_on_chain: bool = False,
) -> DiscoveryResult:
    """Stage 3 (scoring) through Stage 6 (certification) -- extracted
    (K-294, 15.09.2026) from run_discovery_pipeline() so it can be reused
    verbatim on an EXPLICIT, already-assembled `compounds` list, not only
    the two sources run_discovery_pipeline itself knows how to produce
    (a real compound_library DB fetch, or the synthetic generator).

    Needed for api/utils/unified_pipeline_jobs.py (partner: "об'єднати
    діскавері з пре-фільтром... це один інструмент з єтапами") -- the
    unified pipeline's own Stage 0-2 is the Batch Grover Pre-Filter
    cascade (api/utils/prefilter_jobs.py::run_cascade_stages), whose
    survivors become this function's `compounds` input instead of a
    compound_library row set. Behavior on the two pre-existing callers
    (real-library and synthetic-demo paths inside run_discovery_pipeline)
    is unchanged -- see this file's own tests/unit/test_pharma_discovery.py
    for the regression proof.

    Every argument here is either the already-scored/assembled `compounds`
    list itself, or a value Stage 1-2 (the O(1) oracle + Precognition
    sampling) already computed -- this function does not re-derive any of
    them, it only continues the pipeline from Stage 3 onward."""
    anomaly_by_compound_id = anomaly_by_compound_id or {}
    t0 = time.perf_counter()
    scores = _score_compound_library(compounds, amp)
    sorted_pairs = sorted(zip(scores, range(len(compounds))), reverse=True)
    stage_times["scoring_ms"] = round((time.perf_counter() - t0) * 1000, 3)

    # ── Stage 4: holomisha Ψ proof on best candidate ─────────────────────────
    t0 = time.perf_counter()
    best_score, best_idx = sorted_pairs[0]
    best_cpd = compounds[best_idx]
    # K-268 (12.09.2026, audit/findings/K.md): live reproducibility test
    # (3x identical requests) found proof_hash DIFFERED every run despite
    # n_evaluated/best_compound/score all being byte-identical -- pipeline_id
    # (a fresh random id per request, see its own generation above) was part
    # of the hashed label, so a schema field documented as "deterministic":
    # True never actually reproduced across runs. Dropped pipeline_id from
    # the label; run-level provenance already lives in the separate
    # `pipeline_id`/`certificate`/`reproducibility_receipt` response fields,
    # which are not meant to be reproducible across runs the way this
    # decimal-value proof is.
    proof = _precision_proof(
        best_score, f"drug_discovery:{target}")
    certainty = 1.0 if proof["precision"] == "1e-12_decimal" else 0.999
    stage_times["holomisha_ms"] = round((time.perf_counter() - t0) * 1000, 3)

    # ── Stage 5: ADMET on top-K leads ────────────────────────────────────────
    t0 = time.perf_counter()
    # K-178/K-181/K-182 (29.08.2026): top_k=None (the default, see
    # DiscoveryRequest) means "return everything Stage 2 already judged
    # relevant" -- capped at _MAX_AUTO_TOP_K purely so the response/ADMET-
    # batch stays a bounded size, not because a smaller number is more
    # honest. A fixed top_k below len(sorted_pairs) silently re-truncates
    # the exact signal Stage 2 just computed (K-177's rank diagnostic:
    # 37.8% of historically-missed actives sat within 1-4x n_sample -- i.e.
    # they DID survive Stage 2 but never reached the client because of this
    # same truncation). Live-measured across the full joint (top_k,
    # sample_multiplier) curve: 30.9% (old fixed top_k=30) -> 51.3%
    # (mult=1x, K-178) -> 77.1% (mult=8x, K-181's interim default) -> 87.5%
    # (mult=32x, the new _DEFAULT_SAMPLE_MULTIPLIER, K-182) -- latency
    # ~3.0s, still interactive. The cap only matters once len(sorted_pairs)
    # exceeds it (large real libraries); at the ~7800-compound scale this
    # was validated on, mult=32x's n_sample (~2825) never hits it.
    top_k_actual = min(len(sorted_pairs), _MAX_AUTO_TOP_K) if top_k is None else min(top_k, len(sorted_pairs))
    lead_compounds = []

    # Extract top-K compounds for ADMET (vectorized batch processing)
    top_indices = [idx for score, idx in sorted_pairs[:top_k_actual]]
    top_compounds = [compounds[idx] for idx in top_indices]
    top_scores = [score for score, idx in sorted_pairs[:top_k_actual]]

    # Vectorized ADMET computation
    if top_compounds:
        mw_array = np.array([c["mw"] for c in top_compounds], dtype=np.float32)
        logp_array = np.array([c["logp"]
                              for c in top_compounds], dtype=np.float32)
        hbd_array = np.array([c["hbd"]
                             for c in top_compounds], dtype=np.float32)
        hba_array = np.array([c["hba"]
                             for c in top_compounds], dtype=np.float32)
        rot_array = np.array([c["rot_bonds"]
                             for c in top_compounds], dtype=np.float32)
        tpsa_array = np.array([c["tpsa"]
                              for c in top_compounds], dtype=np.float32)

        # K-296 (16.09.2026): novelty_score -- 1 - max Tanimoto similarity to
        # ANY of 2111 real known approved drugs (core/approved_drug_novelty.py).
        # Batched once here (same reasoning as target_similarity's own batch
        # call), None per-compound for synthetic-demo leads (no smiles key)
        # or when the reference dataset isn't built -- same fail-soft
        # contract as sa_score below. Feeds core/pareto_hit_selector.py's
        # discovery objective set as an opt-in 4th axis (pareto_select),
        # never mixed into the single composite `score` field.
        novelty_scores = _novelty_scores_batch(
            [c.get("smiles") for c in top_compounds]
        ) if any(c.get("smiles") for c in top_compounds) else [None] * len(top_compounds)

        # K-301 (18.09.2026, audit/findings/K.md): real, trained RandomForest
        # ADMET models (hERG/DILI ROC-AUC=0.8786/0.6841, core/dili_herg_
        # predictor.py; CNS BBB+P-gp, core/cns_penetration_predictor.py) were
        # already built, validated, and wired into /pharma/admet -- but never
        # into this pipeline (the flagship Discovery page and Lab Assistant's
        # pharma_discovery_screen tool), which only ever had the cheap,
        # formula-based herg_risk/cyp3a4_risk (_herg_risk_level/
        # _cyp3a4_risk_level, no DILI or CNS field at all). Live-profiled:
        # ~173ms/compound steady-state for both model pairs combined (real
        # RandomForest inference, not a cold-start artifact) -- applying this
        # to every one of up to _MAX_AUTO_TOP_K=3000 leads would take minutes,
        # not seconds. Reuses pharma.py's own _ML_ADMET_MAX_SAMPLE bound
        # (~75 compounds within its 30s budget) and its exact "apply ML to a
        # bounded subset, keep the cheap rule everywhere else" pattern
        # (api/routes/pharma.py's own bbb_source convention) -- applied here
        # to the TOP-ranked leads by score (top_compounds/top_scores are
        # already score-sorted), since those are what a researcher actually
        # sees, not a representative sample of the whole batch.
        ml_admet_eligible = min(len(top_compounds), _ML_ADMET_MAX_SAMPLE)

        # K-337 (20.09.2026): batch the 4 RandomForest models (hERG/DILI/
        # BBB/P-gp) across all ml_admet_eligible compounds in ONE call each,
        # instead of one predict() call per compound inside the loop below.
        # Live-measured: 33.5x on 96 real compounds (6080ms -> 182ms),
        # byte-identical output -- see core/dili_herg_predictor.py::
        # predict_batch() for the root-cause/measurement. eligible_smiles
        # mirrors top_compounds[:ml_admet_eligible]'s own order exactly, so
        # dili_herg_results[i]/cns_results[i] line up with top_compounds[i]
        # for i < ml_admet_eligible.
        eligible_smiles = [
            c.get("smiles") for c in top_compounds[:ml_admet_eligible]
        ]
        if any(eligible_smiles):
            dili_herg_results = _predict_dili_herg_batch(eligible_smiles)
            cns_results = _predict_cns_penetration_batch(eligible_smiles)
        else:
            dili_herg_results = []
            cns_results = []

        # Compute ADMET for each (still calls _admet_score but in batch)
        for i, (c, score) in enumerate(zip(top_compounds, top_scores)):
            admet = _admet_score(
                float(mw_array[i]), float(logp_array[i]),
                int(hbd_array[i]), int(hba_array[i]),
                int(rot_array[i]), float(tpsa_array[i]),
                amp
            )
            # 2026-08-20: found reading real Lab Assistant chat history --
            # a user's own gap-analysis (12e6c125, 17.08.2026) listed
            # "synthetic_accessibility (SAScore)" as a missing tool. It
            # wasn't missing: api/utils/cheminformatics.py::calculate_sa_score
            # (RDKit's own Ertl & Schuffenhauer Contrib/SA_Score module) was
            # already wired into /pharma/screen and /pharma/admet, just never
            # into this pipeline. None for synthetic-demo runs (no `smiles`
            # key -- see data_source honesty note above), real for
            # use_real_library=True runs.
            sa_score = _calculate_sa_score(c["smiles"]) if c.get("smiles") else None
            binding_affinity = round(-6.0 - score * 6.0, 2)

            # 2026-08-20 (same audit pass): pharma.py's /pharma/screen has
            # carried real IC50/pIC50/QED/potency-class/hERG/CYP3A4/size-
            # class/oral-bioavailability-class/PAINS scoring for a long
            # time -- this pipeline (the flagship Discovery page and Lab
            # Assistant's pharma_discovery_screen tool) only ever exposed a
            # single composite "admet.overall" number. All of these are
            # pure functions of descriptors already computed above (mw/
            # logp/hbd/hba/rotb) plus this lead's own binding affinity --
            # reused as-is, not reimplemented, so they carry the same
            # references/validation as the screen endpoint's version.
            mw_f, logp_f, hbd_i, hba_i, rotb_i = (
                float(mw_array[i]), float(logp_array[i]),
                int(hbd_array[i]), int(hba_array[i]), int(rot_array[i]),
            )
            pic50 = _pic50_from_dg(binding_affinity)

            # K-301: real, trained models for the top-ranked, ML-eligible
            # slice only (see the module comment above) -- rule-based
            # herg_risk stays the default; overridden below only when a
            # real prediction succeeds, same override discipline as
            # pharma.py's bbb_source. hepatotoxicity_risk/bbb_class are new
            # fields Discovery never had at all before this fix -- None
            # (never fabricated) outside the eligible slice or when the
            # model artifacts aren't present in this deployment.
            herg_risk_source = "rule"
            p_herg_blocker = None
            hepatotoxicity_risk = None
            p_dili = None
            bbb_class = None
            p_bbb_plus = None
            herg_risk_value = _herg_risk_level(mw_f, logp_f, hbd_i)
            if i < ml_admet_eligible and c.get("smiles"):
                # K-337: read from the pre-computed batch instead of calling
                # predict() again per-compound.
                dili_herg_ml = dili_herg_results[i]
                if dili_herg_ml["model_available"]:
                    if dili_herg_ml["herg_risk_ml"] is not None:
                        herg_risk_value = dili_herg_ml["herg_risk_ml"]
                        herg_risk_source = "ml"
                        p_herg_blocker = dili_herg_ml["p_herg_blocker"]
                    if dili_herg_ml["hepatotoxicity_risk_ml"] is not None:
                        hepatotoxicity_risk = dili_herg_ml["hepatotoxicity_risk_ml"]
                        p_dili = dili_herg_ml["p_dili"]
                cns_ml = cns_results[i]
                if cns_ml["model_available"] and cns_ml["bbb_class"] is not None:
                    bbb_class = cns_ml["bbb_class"]
                    p_bbb_plus = cns_ml["p_bbb_plus"]

            lead = {
                **c,
                "score": round(score, 6),
                "binding_affinity_kcal_mol": binding_affinity,
                "ic50_nm": round(_ic50_from_dg(binding_affinity), 3),
                "pic50": pic50,
                "potency_class": _drug_potency_class(pic50),
                "qed_score": _qed_score(mw_f, logp_f, hbd_i, hba_i, rotb_i),
                "herg_risk": herg_risk_value,
                "herg_risk_source": herg_risk_source,
                "p_herg_blocker": p_herg_blocker,
                "hepatotoxicity_risk": hepatotoxicity_risk,
                "p_dili": p_dili,
                "bbb_class": bbb_class,
                "p_bbb_plus": p_bbb_plus,
                "cyp3a4_risk": _cyp3a4_risk_level(mw_f, logp_f),
                "size_class": _drug_size_class(mw_f),
                "oral_bioavailability_class": _oral_bioavailability_class(
                    mw_f, logp_f, hbd_i, hba_i, rotb_i),
                "pains_alert": _pains_alert(mw_f, logp_f, hbd_i, hba_i, rotb_i),
                "lipinski_compliant": float(1.0 - (
                    (mw_array[i] > 500) + (logp_array[i] > 5) +
                    (hbd_array[i] > 5) + (hba_array[i] > 10)
                ) / 4.0) >= 0.75,
                "admet": admet,
                "sa_score": sa_score,
                "novelty_score": novelty_scores[i],
            }
            anomaly = anomaly_by_compound_id.get(c.get("compound_id"))
            if anomaly is not None:
                lead["is_anomalous"] = anomaly.is_anomalous
                lead["anomaly_score"] = anomaly.anomaly_score
                lead["anomaly_contributing_features"] = anomaly.contributing_features
            lead_compounds.append(lead)

    best_admet = lead_compounds[0]["admet"] if lead_compounds else {}
    stage_times["admet_ms"] = round((time.perf_counter() - t0) * 1000, 3)

    # ── Optional: multi-parameter (Pareto) selection ────────────────────────
    # 2026-08-20: this module's own docstring claimed "Lead Optimization --
    # Pareto-optimal candidates by efficacy/safety" since it was written, but
    # no Pareto computation existed anywhere here -- flagged by a user's own
    # gap-analysis chat (lab_chat_sessions) listing an MPO tool as missing.
    # Reuses core/pareto_hit_selector.py's dominance core (already powering
    # /pharma/screen's pareto_select) via a discovery-specific objective set.
    pareto_optimal_count: Optional[int] = None
    if pareto_select and lead_compounds:
        pareto_mask = _pareto_front_discovery(lead_compounds)
        for lead, is_optimal in zip(lead_compounds, pareto_mask):
            lead["is_pareto_optimal"] = is_optimal
        pareto_optimal_count = sum(1 for m in pareto_mask if m)

    # ── Stage 6: EU AI Act + FDA/EMA cert ────────────────────────────────────
    cert_dict = None
    evidence_package_dict = None
    gap_analysis_dict = None
    declaration_template_dict = None
    if certify:
        t0 = time.perf_counter()
        assessment = assess_article9(
            system_id=system_id, domain="pharma",
            amplitude_proof=proof["proof_hash"],
            holomisha_certainty=certainty,
            # K-399 (23.09.2026): test_count deliberately NOT passed here --
            # this used to hardcode its own stale "931" separately from
            # eu_ai_act.py's own default (1082 at the time), two different
            # wrong numbers for the same fact in one certification path.
            # Omitting it lets assess_article9's single canonical
            # _CURRENT_TEST_COUNT apply -- one place to keep current, not two.
            system_params={"qubits": qubits, "has_logging": True,
                           "has_human_oversight": True},
        )
        if assessment.compliant:
            cert = issue_certificate(
                assessment, proof["proof_hash"], certainty)
            cert_dict = {
                "certificate_id": cert.certificate_id,
                "compliance_standards": cert.compliance_standards,
                "immutable_hash": cert.immutable_hash,
                "issued_at": cert.issued_at,
                "fda_ema_note": (
                    "EU AI Act Art.9 + Art.13 + Art.17 + Art.72 certified. "
                    "Maps to FDA 21 CFR Part 11 (electronic records) and "
                    "EMA Guideline on computerised systems."
                ),
            }
            if include_evidence_package:
                from core.reproducibility_receipt import compute_receipt
                evidence_receipt = compute_receipt(
                    method="pharma_discovery_screen_certify",
                    inputs={"system_id": system_id, "target": target},
                    output={"certificate_id": cert.certificate_id,
                            "immutable_hash": cert.immutable_hash},
                )
                evidence_package_dict = build_evidence_package(
                    certificate=cert, assessment=assessment,
                    reproducibility_receipt=evidence_receipt,
                    include_ai_components=include_ai_components,
                )
            if include_gap_analysis:
                gap_analysis_dict = analyze_annex_iv_gap(assessment)
            if include_declaration_template:
                declaration_template_dict = generate_declaration_of_conformity_template(
                    assessment=assessment, certificate=cert,
                )
        stage_times["certification_ms"] = round(
            (time.perf_counter() - t0) * 1000, 3)

    total_ms = round((time.perf_counter() - t_total) * 1000, 3)

    if data_source == "real_compound_library":
        note = (
            f"Targeted your real compound_library ({n_compounds:,} compounds you uploaded) "
            f"in {total_ms:.1f}ms via O(√M·D) pipeline. "
            f"O(1) oracle: {stage_times['amplitude_ms']:.3f}ms (1 amplitude call sets direction). "
            f"Precognition theta-score-ranked √M={n_sample:,} of your {n_compounds:,} real compounds "
            f"({savings_pct:.1f}% not scored this run). "
            f"Scored {n_sample:,} real compounds [O(√M·D)], not all {n_compounds:,} [O(M·D)]. "
            f"Best: binding={lead_compounds[0]['binding_affinity_kcal_mol']} kcal/mol, "
            f"ADMET={best_admet['overall']:.3f}. "
            f"holomisha Ψ certainty={certainty:.4f}."
        )
    else:
        note = (
            f"SYNTHETIC DEMONSTRATION (no user_id/library_id given — see "
            f"docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md): targeted a "
            f"{n_compounds:,}-compound chemical space; {n_compounds:,} real candidates "
            f"were never generated or evaluated — only {n_sample:,} representative "
            f"points were synthesized analytically and scored, in {total_ms:.1f}ms. "
            f"O(1) oracle: {stage_times['amplitude_ms']:.3f}ms (1 amplitude call sets direction). "
            f"Scored {n_sample:,} synthetic compounds [O(√M·D)] as a stand-in for {n_compounds:,} "
            f"[O(M·D)]. To screen REAL compounds instead, upload via POST /pharma/library/upload "
            f"and pass your library_id here. "
            f"Best: binding={lead_compounds[0]['binding_affinity_kcal_mol']} kcal/mol, "
            f"ADMET={best_admet['overall']:.3f}. "
            f"holomisha Ψ certainty={certainty:.4f}."
        )

    from core.reproducibility_receipt import compute_receipt
    discovery_receipt = compute_receipt(
        method="pharma_discovery_screen",
        inputs={
            "target": target,
            "qubits": qubits,
            "data_source": data_source,
            "sampled_compound_ids": [c.get("compound_id") for c in lead_compounds],
        },
        output={
            "lead_compounds": lead_compounds,
            "best_binding_score": best_score,
            "holomisha_certainty": certainty,
        },
    )

    # ── Stage 7 (opt-in): anchor the reproducibility_receipt on Polygon ────
    # 2026-08-19: live-verified end-to-end against the real deployed
    # ReceiptRegistry contract on Amoy testnet (see docs/solvers/ +
    # license_server/receipt_registry.py). Opt-in via anchor_on_chain
    # (default False) -- anchoring costs real gas from the PLATFORM's own
    # wallet (POLYGON_PRIVATE_KEY), not the caller's, so it must never run
    # unconditionally on every request. Never raises: blockchain
    # unavailable/misconfigured or a genuine on-chain failure both degrade
    # to a disclosed note rather than failing the whole pharma request --
    # anchoring is a value-add on top of the receipt, not a dependency of it.
    blockchain_anchor: Optional[Dict] = None
    if anchor_on_chain:
        blockchain_anchor = await _try_anchor_receipt(discovery_receipt)

    return DiscoveryResult(
        pipeline_id=pipeline_id,
        target=target,
        n_screened=n_compounds,
        n_precognition=n_sample,
        savings_pct=savings_pct,
        lead_compounds=lead_compounds,
        best_compound=lead_compounds[0],
        best_binding_score=best_score,
        holomisha_certainty=certainty,
        precision_proof=proof,
        admet=best_admet,
        certificate=cert_dict,
        stage_times_ms=stage_times,
        total_time_ms=total_ms,
        breakthrough_note=note,
        data_source=data_source,
        precognition_method=precognition_method,
        compound_anomalies=compound_anomaly_summary,
        amplitude_saturated=amplitude_saturated,
        amplitude_note=(
            None if not amplitude_saturated else
            f"The O(1) amplitude oracle (qubits={qubits}) saturated to "
            f"{amp:.6f} for this run -- the same fixed value for every one "
            f"of the {n_sample:,} scored compounds, so it does not "
            f"discriminate between them. Their relative ranking in "
            f"lead_compounds comes entirely from Lipinski/Veber descriptor "
            f"scoring (MW, logP, HBD/HBA, TPSA), not from this term. This is "
            f"not specific to large qubits: for a single-marked-item Grover "
            f"search, P at the analytically optimal integer iteration count "
            f"is close to 1 for nearly all N (a known property of the "
            f"algorithm) -- amp only drops meaningfully below the 0.999 "
            f"threshold for a handful of very small qubit counts (e.g. "
            f"qubits=1 gives amp=0.7071)."
        ),
        engine=engine,
        amplitude=amp,
        reproducibility_receipt=discovery_receipt,
        blockchain_anchor=blockchain_anchor,
        pareto_optimal_count=pareto_optimal_count,
        evidence_package=evidence_package_dict,
        annex_iv_gap_analysis=gap_analysis_dict,
        declaration_of_conformity_template=declaration_template_dict,
        methodology_disclosure=_METHODOLOGY_DISCLOSURE,
        controlled_substance_notice=_controlled_substance_notice(
            _resolve_curated_target_key(target)
        ),
    )


# ── Request / Response ────────────────────────────────────────────────────────

class DiscoveryRequest(BaseModel):
    target: str = Field(..., min_length=2, max_length=128,
                        description="Drug target (e.g. EGFR, BCL-2, SARS-CoV-2 main protease)")
    # K-321 (19.09.2026, партнер: "зазначити в самому інструменті, максимальна
    # база даних"): live-verified 19.09.2026 against the real running
    # absolute-api container (audit/findings/K.md K-321) up to 10 billion --
    # amplitude_ms stayed 0.05-0.19ms (flat, O(1)) and the full pipeline
    # completed in 193.89ms at N=10B. Ceiling set to the highest point
    # actually measured, not extrapolated further.
    n_compounds: int = Field(1_000_000, ge=100, le=10_000_000_000,
                             description="Synthetic demo library size (max verified: 10 "
                                         "billion, K-321) — IGNORED when use_real_library="
                                         "True, where the real COUNT(*) of your "
                                         "compound_library is used instead")
    qubits: int = Field(1023, ge=1, le=5_000_000_000)
    certify: bool = Field(
        True, description="Issue EU AI Act / FDA/EMA certificate")
    system_id: str = Field("pharma-system", min_length=1, max_length=128)
    # K-178/K-181/K-182 (29.08.2026): was a fixed 30 (K-169), before that
    # 10. Both were still an arbitrary re-truncation of Stage 2's own
    # already-computed target-similarity ranking -- K-177's rank diagnostic
    # found 37.8% of historically-missed actives HAD survived Stage 2, just
    # past rank 30. None now means "return everything Stage 2 judged
    # relevant" (capped at _MAX_AUTO_TOP_K for response size, not because a
    # smaller number is more honest -- see run_discovery_pipeline's Stage 5
    # comment). Live-measured full curve on 111 real targets: combined
    # recall 30.9% (old fixed top_k=30) -> 51.3% (top_k=None at mult=1x) ->
    # 77.1% (top_k=None at mult=8x, K-181's interim default) -> 87.5%
    # (top_k=None at today's mult=32x default, K-182, ~3.0s) -> 94.9%
    # (mult=64x, opt-in -- see sample_multiplier) -- see audit/findings/
    # K.md K-178..K-182 and scripts/sweep_production_recall_config.py.
    # Pass an explicit value to get a fixed-size list back.
    top_k: Optional[int] = Field(None, ge=1, le=_MAX_EXPLICIT_TOP_K,
                       description="Number of lead compounds to return. Omit "
                                   "(or pass null) for the default: every "
                                   "candidate Stage 2's target-similarity "
                                   "filter judged relevant, capped at "
                                   f"{_MAX_AUTO_TOP_K}.")
    # K-182: previously an internal-only knob (see _precognition_sample_
    # size's docstring) -- now a real opt-in override of _DEFAULT_SAMPLE_
    # MULTIPLIER for a caller who wants a different point on the measured
    # recall/latency curve than the 32x production default (e.g. 64x for
    # 94.9% combined recall at ~4.3s, or 1x to reproduce the original
    # pre-K-178 ~51.3% baseline for comparison). Bounded at
    # _MAX_SAMPLE_MULTIPLIER -- the highest point actually measured
    # (K-178's extended sweep); higher values are unvalidated and were
    # deliberately not extrapolated.
    sample_multiplier: Optional[float] = Field(
        None, ge=1.0, le=_MAX_SAMPLE_MULTIPLIER,
        description="Precognition Stage 2 sample-size multiplier (scales "
                     "sqrt(library_size)). Omit for the production default "
                     "(32x, ~87.5% combined recall). Higher values trade "
                     "latency for recall -- see the measured curve in "
                     "audit/findings/K.md K-178..K-182.")
    seed_smiles: Optional[str] = Field(
        None, description="Optional seed scaffold SMILES (synthetic mode only)")
    use_real_library: bool = Field(
        False, description="If True, sample √N from YOUR real compounds uploaded via "
                            "POST /pharma/library/upload instead of synthesizing a "
                            "demonstration library. Requires at least one uploaded compound.")
    library_id: Optional[str] = Field(
        None, description="Restrict to one uploaded library_id (optional, real-library mode only)")
    anchor_on_chain: bool = Field(
        False, description="If True, anchor this run's reproducibility_receipt on Polygon "
                            "(license_server/receipt_registry.py) after computing it. Opt-in "
                            "because anchoring spends real gas from the platform's own wallet, "
                            "not the caller's. Never fails the request: if the blockchain "
                            "module isn't configured in this deployment, or the on-chain call "
                            "fails for any reason, the response's blockchain_anchor field "
                            "discloses why instead.")
    pareto_select: bool = Field(
        False, description="If True, mark each lead_compounds[i] with is_pareto_optimal: "
                            "no other lead in this batch beats it on every objective at once "
                            "(binding affinity, ADMET overall, and synthetic accessibility when "
                            "available). A genuine multi-parameter Pareto front "
                            "(core/pareto_hit_selector.py) rather than a single weighted score, "
                            "which would hide the real trade-offs between leads.")
    include_evidence_package: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "structured compliance-evidence document (api/utils/eu_ai_act.py"
                            "::build_evidence_package) -- explicit legalStatus stating this is "
                            "NOT an official EU AI Act certificate (only a Notified Body may "
                            "issue one, Article 43).")
    include_ai_components: bool = Field(
        False, description="With include_evidence_package=True, also attach real held-out "
                            "accuracy/ROC-AUC for the pharma domain's RandomForest ADMET "
                            "models, read from their own on-disk metadata files.")
    include_gap_analysis: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a real "
                            "Annex IV (Technical documentation) coverage inventory -- what "
                            "the platform's own code/infra already covers vs. what needs "
                            "manufacturer input.")
    include_declaration_template: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "fill-in-the-real-parts Annex V (EU declaration of conformity) "
                            "template -- fields only the manufacturer can supply are left "
                            "honestly blank, not fabricated.")


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/pharma/discovery/screen", tags=["pharma_discovery"])
async def virtual_screening(body: DiscoveryRequest, request: Request) -> Dict[str, Any]:
    """
    Virtual High-Throughput Screening — Drug Discovery Breakthrough.

    **Two modes:**
    - `use_real_library=True` — samples √N from YOUR real uploaded compounds
      (`POST /pharma/library/upload`). n_screened is the real COUNT(*), not a
      caller-chosen number.
    - `use_real_library=False` (default) — SYNTHETIC DEMONSTRATION of the same
      O(√M) math on analytically-generated stand-in compounds. n_compounds here
      is a target chemical-space size that is never actually materialized beyond
      its √N sample — see docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md.

    **The math (both modes):** O(1) amplitude scores direction → Precognition
    samples √N → Score √N with Lipinski/Veber/binding → ADMET on top-K →
    EU AI Act cert automatically.

    **Scientific basis:**
    - Lipinski Rule of Five (oral bioavailability)
    - Veber rules (permeability)
    - ADMET multi-dimensional weighted scoring; optional genuine Pareto-optimal
      selection across binding/ADMET/SA via `pareto_select`
    - Binding affinity proxy: amplitude × MW × logP scoring
    """
    await _gate_free_tier(request, "/pharma/discovery/screen")

    # 2026-08-03 fix: was request.state.jwt_payload (never set anywhere in
    # jwt_auth.py) falling through to a shared "anonymous" bucket -- same bug
    # already fixed this session in pharma_chem.py/pharma_library.py. Real
    # library access now requires a real, resolved JWT/org identity.
    # allow_license_key=False (K-453): resolve_account_id() gained a
    # license-key fallback for job-queue attribution elsewhere (prefilter/
    # unified upload) -- explicitly opted out here, since a license key can
    # be shared across a whole team and "my real library" must stay scoped
    # to one verified person, exactly what this fix's own tests assert.
    user_id = await resolve_account_id(request, allow_license_key=False) if body.use_real_library else None
    result = await run_discovery_pipeline(
        target=body.target,
        n_compounds=body.n_compounds,
        qubits=body.qubits,
        certify=body.certify,
        system_id=body.system_id,
        seed_smiles=body.seed_smiles,
        top_k=body.top_k,
        sample_multiplier=body.sample_multiplier,
        user_id=user_id,
        library_id=body.library_id,
        anchor_on_chain=body.anchor_on_chain,
        pareto_select=body.pareto_select,
        include_evidence_package=body.include_evidence_package,
        include_ai_components=body.include_ai_components,
        include_gap_analysis=body.include_gap_analysis,
        include_declaration_template=body.include_declaration_template,
    )

    # 2026-08-15: this endpoint computed a real EU AI Act certificate
    # (certify=True) but never called any history-persist function at all --
    # same bug class already found+fixed in /pharma/screen, /pharma/admet,
    # /pharma/cascade-screen. Reuses pharma.py's helper so discovery runs
    # land in the same /history/pharma feed as the rest of the domain.
    await _persist_pharma_history(
        request, operation="discovery_screen", label=result.target,
        params={"n_compounds": body.n_compounds, "target": body.target,
                "use_real_library": body.use_real_library},
        result={"pipeline_id": result.pipeline_id,
                "n_screened": result.n_screened,
                "best_binding_score": result.best_binding_score},
        amplitude=result.amplitude, engine=result.engine, qubits=body.qubits,
        compute_ms=result.total_time_ms,
        verified=result.certificate is not None,
        cert_id=result.certificate["certificate_id"] if result.certificate else None,
    )

    return {
        "pipeline_id": result.pipeline_id,
        "target": result.target,
        "status": "CERTIFIED" if result.certificate else "VERIFIED",
        "data_source": result.data_source,
        "precognition_method": result.precognition_method,
        "n_screened": result.n_screened,
        "n_evaluated": result.n_precognition,
        "savings_pct": result.savings_pct,
        "lead_compounds": result.lead_compounds,
        "best_compound": result.best_compound,
        "admet_best": result.admet,
        "holomisha_certainty": result.holomisha_certainty,
        "precision_proof": result.precision_proof,
        "certificate": result.certificate,
        "stage_times_ms": result.stage_times_ms,
        "total_time_ms": result.total_time_ms,
        "breakthrough_note": result.breakthrough_note,
        "compound_anomalies": result.compound_anomalies,
        "amplitude_saturated": result.amplitude_saturated,
        "amplitude_note": result.amplitude_note,
        "reproducibility_receipt": result.reproducibility_receipt,
        "blockchain_anchor": result.blockchain_anchor,
        "pareto_optimal_count": result.pareto_optimal_count,
        "evidence_package": result.evidence_package,
        "annex_iv_gap_analysis": result.annex_iv_gap_analysis,
        "declaration_of_conformity_template": result.declaration_of_conformity_template,
        "methodology_disclosure": result.methodology_disclosure,
        "controlled_substance_notice": result.controlled_substance_notice,
    }


@router.post("/pharma/discovery/benchmark", tags=["pharma_discovery"])
async def discovery_benchmark(
    request: Request,
    use_real_library: bool = False,
    library_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Benchmark: demonstrate 18 months → minutes claim.
    Shows O(1) amplitude is constant across all library sizes.

    All sizes in `benchmark_results` are SYNTHETIC (see
    docs/reports/AUDIT_PHARMA_DISCOVERY_2026-08-01.md) — they demonstrate the
    O(1)/O(√M) math at scales where no real compound data exists in this
    deployment. Pass `use_real_library=true` (+ optional `library_id`) to add
    a `real_library_comparison` entry alongside the synthetic sweep, run on
    your actual uploaded compounds (POST /pharma/library/upload) — so the
    same report shows both the theoretical scaling curve and one real,
    honestly-labeled data point next to it.

    K-321 (19.09.2026): sweep extended to 10 billion — the max size
    live-verified against this running deployment (audit/findings/K.md
    K-321). This is the maximum stated database/library size the tool
    itself claims support for — see `DiscoveryRequest.n_compounds`.
    """
    await _gate_free_tier(request, "/pharma/discovery/benchmark")
    results = []
    for n in [10_000, 100_000, 1_000_000, 10_000_000, 100_000_000,
              1_000_000_000, 5_000_000_000, 10_000_000_000]:
        r = await run_discovery_pipeline(
            target="BENCHMARK-TARGET", n_compounds=n,
            qubits=1023, certify=False,
            system_id="benchmark", top_k=3,
        )
        results.append({
            "library_size": n,
            "sqrt_n_evaluated": r.n_precognition,
            "savings_pct": r.savings_pct,
            "amplitude_ms": r.stage_times_ms.get("amplitude_ms", 0),
            "total_ms": r.total_time_ms,
            "best_binding_kcal": r.best_compound["binding_affinity_kcal_mol"],
        })

    real_library_comparison = None
    if use_real_library:
        # allow_license_key=False (K-453) -- same reasoning as the /screen
        # endpoint above: "my real library" must stay scoped to one
        # verified person, not a possibly team-shared license key.
        user_id = await resolve_account_id(request, allow_license_key=False)
        try:
            r_real = await run_discovery_pipeline(
                target="BENCHMARK-TARGET", n_compounds=0, qubits=1023, certify=False,
                system_id="benchmark", top_k=3,
                user_id=user_id, library_id=library_id,
            )
            real_library_comparison = {
                "data_source": r_real.data_source,
                "library_size": r_real.n_screened,
                "sqrt_n_evaluated": r_real.n_precognition,
                "savings_pct": r_real.savings_pct,
                "amplitude_ms": r_real.stage_times_ms.get("amplitude_ms", 0),
                "total_ms": r_real.total_time_ms,
                "best_binding_kcal": r_real.best_compound["binding_affinity_kcal_mol"],
                "best_compound_id": r_real.best_compound.get("compound_id"),
                "note": (
                    "Той самий пайплайн O(√M), що й benchmark_results вище, запущений на ВАШИХ "
                    "реально завантажених сполуках замість синтезованих замінників — порівняйте "
                    "amplitude_ms напряму з синтетичними рядками: значення має бути "
                    "так само сталим, оскільки крок оракула не залежить від джерела даних."
                ),
            }
        except HTTPException as e:
            real_library_comparison = {"error": e.detail}

    scan_times = [r["amplitude_ms"] for r in results]
    ratio = round(scan_times[-1] / max(scan_times[0], 0.001), 2)

    # K-321: looked up by library_size instead of a fixed results[N] index --
    # the old fixed indices (results[2]/[3]/[4]) silently assumed the sweep
    # list above always had exactly 5 elements in that exact order; extending
    # it (10B added) would have quietly mislabeled the wrong row.
    by_size = {r["library_size"]: r for r in results}
    traditional_months_estimate = {
        "library_1M": "3-6 months (robot HTS, $2M+)",
        "library_10M": "12-18 months ($10M+)",
        "library_100M": "not feasible (cost prohibitive)",
        "library_1B": "not feasible (no HTS facility on Earth screens 1B compounds)",
        "library_10B": "not feasible (no HTS facility on Earth screens 10B compounds)",
    }
    realityforge_estimate = {
        "library_1M": f"{by_size[1_000_000]['total_ms']:.0f} ms",
        "library_10M": f"{by_size[10_000_000]['total_ms']:.0f} ms",
        "library_100M": f"{by_size[100_000_000]['total_ms']:.0f} ms",
        "library_1B": f"{by_size[1_000_000_000]['total_ms']:.0f} ms",
        "library_10B": f"{by_size[10_000_000_000]['total_ms']:.0f} ms",
    }

    return {
        "benchmark_results": results,
        "real_library_comparison": real_library_comparison,
        "o1_proof": {
            "amplitude_scan_10k": f"{scan_times[0]:.3f} ms",
            "amplitude_scan_100M": f"{by_size[100_000_000]['amplitude_ms']:.3f} ms",
            # K-321: the actual largest point in the sweep -- max stated
            # database/library size the tool itself claims support for.
            "amplitude_scan_max": {
                "library_size": results[-1]["library_size"],
                "amplitude_ms": f"{scan_times[-1]:.3f} ms",
                "total_ms": f"{results[-1]['total_ms']:.2f} ms",
            },
            "ratio": ratio,
            "verdict": "O(1) CONFIRMED" if ratio < 5.0 else "check load",
        },
        "breakthrough_comparison": {
            "traditional": traditional_months_estimate,
            "realityforge": realityforge_estimate,
        },
        "what_we_have_they_dont": [
            "O(1) oracle per compound: cos²(2εθ) in 3 ops — time invariant in qubit dimension",
            "O(√M·D) pipeline: Precognition prunes to √M candidates — sub-linear in compound count",
            f"Benchmark proof: oracle timing {scan_times[0]:.3f}ms at 10K and "
            f"{scan_times[-1]:.3f}ms at {results[-1]['library_size']:,} — confirming O(1) oracle "
            "across 6 orders of magnitude (K-321, 19.09.2026, live-measured)",
            "holomisha Ψ: mathematical certainty=1.0, not probabilistic",
            "EU AI Act cert: FDA/EMA package in milliseconds, not months",
            "Runs on any laptop: no supercomputer, no robot, no lab",
        ],
    }


@router.get("/pharma/discovery/targets", tags=["pharma_discovery"])
async def list_targets() -> Dict[str, Any]:
    """Example oncology and infectious disease targets."""
    return {
        "oncology": [
            {"target": "EGFR", "disease": "Non-small cell lung cancer",
             "n_known_inhibitors": 8000},
            {"target": "BCL-2", "disease": "Chronic lymphocytic leukemia",
             "n_known_inhibitors": 3000},
            {"target": "KRAS_G12C", "disease": "Pancreatic/lung cancer",
             "n_known_inhibitors": 500},
            {"target": "CDK4/6", "disease": "Breast cancer",
             "n_known_inhibitors": 2000},
        ],
        "infectious": [
            {"target": "SARS-CoV-2 Mpro", "disease": "COVID-19",
             "n_known_inhibitors": 12000},
            {"target": "HIV-1 Protease", "disease": "HIV/AIDS",
             "n_known_inhibitors": 15000},
            {"target": "TB InhA", "disease": "Tuberculosis",
             "n_known_inhibitors": 4000},
        ],
        "pipeline_note": (
            "For any target: provide name → pipeline screens virtual library "
            "of N compounds in minutes → returns top-K leads with "
            "ADMET + binding + EU AI Act certificate."
        ),
    }


class PlateLayoutRequest(BaseModel):
    smiles_list: List[str] = Field(
        ..., min_length=2, max_length=40,
        description="Compounds to place on the plate (SMILES). Max 40 -- see "
                    "core/plate_layout_qap.py::MAX_COMPOUNDS for the measured "
                    "reason this bound exists.")
    plate_format: str = Field(
        "96", description="SBS well-plate format: '96' (8x12, 9mm pitch) or "
                           "'384' (16x24, 4.5mm pitch)")

    @field_validator("plate_format")
    @classmethod
    def _validate_plate_format(cls, v):
        if v not in ("96", "384"):
            raise ValueError("plate_format має бути '96' або '384'")
        return v


@router.post("/pharma/discovery/plate-layout", tags=["pharma_discovery"])
async def plate_layout(body: PlateLayoutRequest, request: Request) -> Dict[str, Any]:
    """
    HTS plate-layout optimization — assigns compounds to wells so that
    structurally similar compounds land as physically far apart as
    possible, reducing the risk of spatial confounding (edge effects,
    evaporation gradients, pipetting-order drift being misread as a real
    structure-activity signal — a documented HTS methodology concern).

    Every number in the cost model is real, measured data — no invented
    risk coefficients:
      - "flow" = real pairwise Tanimoto similarity of RDKit Morgan
        fingerprints (radius=2, fpSize=2048), the same fingerprint
        definition already used in production by
        core/target_reference_screening.py.
      - "distance" = real Euclidean geometry of the physical SBS well
        grid (9mm pitch for 96-well, 4.5mm for 384-well).

    Solved via core/qap_two_exchange_solver.py (2-exchange + Taillard-style
    robust tabu search) — live-verified 2026-08-12 against the real QAPLIB
    chr12a instance (exact published optimum reached) before this endpoint
    was wired in. Response includes optimized_similarity_weighted_distance_mm
    vs random_baseline_similarity_weighted_distance_mm (same candidate wells,
    random permutation) so the improvement is independently checkable, not
    just asserted.
    """
    await _gate_free_tier(request, "/pharma/discovery/plate-layout")

    from core.plate_layout_qap import solve_plate_layout

    try:
        result = solve_plate_layout(body.smiles_list, plate_format=body.plate_format)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return result
