"""
Async job queue for large compound-library screens.

Root-cause fix for the documented, physically-unreachable enterprise-tier
screening ceiling: POST /pharma/screen takes compounds inline in the JSON
body, and MAX_PAYLOAD_SIZE=10MB (api/gateway.py) caps that around
100-150K compounds regardless of tier. /pharma/library/screen already
sidesteps this structurally (compounds live in compound_library, not the
request body) but capped itself at LIMIT 5000 rows for no real reason.

Screening itself is fast vectorized NumPy (~15ms even at ~1M rows per the
existing code comments) — the bottleneck was payload size and an arbitrary
cap, not compute time. So this is deliberately NOT a real task-queue/worker
system (no Celery/RQ, no new Docker service): FastAPI BackgroundTasks
running the same fast vectorized path is proportionate. See
docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md §14.4 for the design
rationale.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, Optional

import numpy as np
from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from api.utils.eu_ai_act import (
    analyze_annex_iv_gap,
    assess_article9,
    build_evidence_package,
    generate_declaration_of_conformity_template,
    issue_certificate,
)
from core.reproducibility_receipt import compute_receipt
from core.compound_anomaly_sentinel import (
    detect_anomalies as _detect_compound_anomalies,
    MIN_SAMPLES_FOR_DETECTION as _ANOMALY_MIN_SAMPLES,
)
from api.routes.pharma import (
    _ic50_from_dg, _pic50_from_dg, _qed_score, _drug_potency_class,
    _herg_risk_level, _cyp3a4_risk_level, _drug_size_class,
    _oral_bioavailability_class, _pains_alert,
)
from api.utils.cheminformatics import calculate_sa_score as _calculate_sa_score

logger = logging.getLogger(__name__)

# Matches the enterprise-tier compound ceiling (1M qubits / 5 qubits-per-compound).
_MAX_SCREEN_LIBRARY_ROWS = 1_000_000


def _isoformat(dt) -> Optional[str]:
    return dt.isoformat() if dt else None


# ─── Core screening logic (shared by sync endpoint + async job) ────────────

async def execute_library_screen(account_id: str, payload: Any) -> dict:
    """Vectorized Lipinski/binding-energy screen against compound_library.

    Single source of truth for both the synchronous /pharma/library/screen
    endpoint and run_screen_job() below — identical behavior either way.
    `payload` is a pharma_library.ScreenLibraryRequest, duck-typed here to
    avoid a circular import between this module and pharma_library.py.

    Raises ValueError (not HTTPException — this also runs with no request
    context inside a background task) if no compounds match.
    """
    t0 = time.perf_counter()

    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": account_id, "row_limit": _MAX_SCREEN_LIBRARY_ROWS}
    if payload.library_id:
        conditions.append("library_id = :library_id")
        params["library_id"] = payload.library_id
    if payload.lipinski_only:
        conditions.append("lipinski_pass = TRUE")

    async with AsyncSessionLocal() as session:
        rows = await session.execute(text(f"""
            SELECT id, name, smiles, mw, logp, hbd, hba, rotatable_bonds, lipinski_pass
            FROM compound_library
            WHERE {" AND ".join(conditions)}
            LIMIT :row_limit
        """), params)
        compounds = [dict(r._mapping) for r in rows]

    if not compounds:
        raise ValueError("No compounds found for this library")

    # 2026-08-20 (same "deepen existing tools" pass): pharma_discovery_screen
    # runs statistical outlier detection (core/compound_anomaly_sentinel.py)
    # over its real-library sample -- deliberately NOT over synthetic-demo
    # compounds, since "outlier" isn't a chemically meaningful signal for
    # analytically-generated stand-ins (see that module's own comment).
    # execute_library_screen only ever operates on real uploaded compounds,
    # so it's exactly the case that check is FOR -- yet it never ran here.
    # Run over the full fetched batch (same population pharma_discovery.py
    # checks), not just the eventual top-50 hits, so a malformed/outlier
    # compound is flagged even if it never becomes a top pick.
    anomaly_by_id: dict = {}
    if len(compounds) >= _ANOMALY_MIN_SAMPLES:
        anomaly_features = [
            {"molecular_weight": c.get("mw") or 300, "logp": c.get("logp") or 2.5,
             "hbd": c.get("hbd") or 0, "hba": c.get("hba") or 0,
             "rotatable_bonds": c.get("rotatable_bonds") or 0}
            for c in compounds
        ]
        anomaly_results = _detect_compound_anomalies(anomaly_features)
        anomaly_by_id = {c["id"]: r for c, r in zip(compounds, anomaly_results)}

    from api.routes._engine_shared import _amplitude
    prob, x, y, engine = _amplitude(payload.qubits)

    # Extract to NumPy arrays (Structure of Arrays - SoA) — same vectorized
    # path as the sync endpoint (10-300x faster than a per-compound loop).
    mw_array = np.array([(c.get("mw") or 300) for c in compounds], dtype=np.float32)
    logp_array = np.array([(c.get("logp") or 2.5) for c in compounds], dtype=np.float32)
    hbd_array = np.array([(c.get("hbd") or 0) for c in compounds], dtype=np.float32)
    hba_array = np.array([(c.get("hba") or 0) for c in compounds], dtype=np.float32)
    # 2026-08-20: rotatable_bonds was already selected by the SQL query above
    # but silently dropped here -- never turned into an array, never reached
    # any hit. Needed for QED/oral-bioavailability/PAINS below.
    rot_array = np.array([(c.get("rotatable_bonds") or 0) for c in compounds], dtype=np.float32)
    id_array = [c["id"] for c in compounds]
    name_array = [c["name"] for c in compounds]
    smiles_array = [c.get("smiles") for c in compounds]
    lipinski_array = [bool(c.get("lipinski_pass")) for c in compounds]

    lipinski_mask = (
        (mw_array <= payload.max_mw) &
        (logp_array <= payload.max_logp) &
        (hbd_array <= payload.max_hbd) &
        (hba_array <= payload.max_hba)
    )
    filtered_indices = np.where(lipinski_mask)[0]

    if len(filtered_indices) == 0:
        return {
            "status": "ok",
            "quantum_engine": engine,
            "qubits_used": payload.qubits,
            "library_size": len(compounds),
            "after_lipinski_filter": 0,
            "hits": [],
            "best_binding_energy": 0.0,
            "hit_rate_pct": 0.0,
            "computation_time_ms": round((time.perf_counter() - t0) * 1000, 2),
            # Consistent response shape whether or not any hits were found --
            # nothing to certify/receipt for an empty run.
            "reproducibility_receipt": None,
            "certificate": None,
            "compound_anomalies": None,
            "blockchain_anchor": None,
            "evidence_package": None,
            "annex_iv_gap_analysis": None,
            "declaration_of_conformity_template": None,
        }

    mw_filtered = mw_array[filtered_indices]
    logp_filtered = logp_array[filtered_indices]

    mw_scores = 1.0 - np.minimum(1.0, mw_filtered / 600.0)
    logp_scores = 1.0 - np.abs(logp_filtered - 2.5) / 5.0
    scores = prob * 0.4 + mw_scores * 0.3 + logp_scores * 0.3
    binding_energies = -5.0 - scores * 8.0

    hit_mask = binding_energies <= payload.binding_threshold_kcal
    hit_indices = np.where(hit_mask)[0]

    hits = []
    for idx in hit_indices:
        orig_idx = filtered_indices[idx]
        hits.append({
            "id": name_array[orig_idx],
            "compound_id": id_array[orig_idx],
            "smiles": smiles_array[orig_idx],
            "binding_energy_kcal_mol": round(float(binding_energies[idx]), 3),
            "drug_likeness_score": round(float(scores[idx]), 4),
            "lipinski_compliant": lipinski_array[orig_idx],
            "mw": float(mw_array[orig_idx]),
            "logp": float(logp_array[orig_idx]),
            "hbd": int(hbd_array[orig_idx]),
            "hba": int(hba_array[orig_idx]),
            "rot_bonds": int(rot_array[orig_idx]),
        })

    hits.sort(key=lambda h: h["binding_energy_kcal_mol"])
    best = hits[0]["binding_energy_kcal_mol"] if hits else 0.0
    top_hits = hits[:50]

    # 2026-08-20 (partner: "deepen existing tools, not new external
    # integrations"): pharma.py's /pharma/screen has long carried real
    # IC50/pIC50/QED/potency-class/hERG/CYP3A4-risk/size-class/oral-
    # bioavailability-class/PAINS/SA scoring -- this endpoint (real
    # uploaded-library screening, used by both the sync and async/job
    # paths) only ever returned binding_energy + a generic drug_likeness_
    # score. Computed only for the top 50 already returned (not the full
    # hit list, which can be up to _MAX_SCREEN_LIBRARY_ROWS=1,000,000 rows)
    # to keep this proportionate to the existing per-hit dict-building cost
    # rather than adding an O(library size) Python-level pass.
    for h in top_hits:
        pic50 = _pic50_from_dg(h["binding_energy_kcal_mol"])
        h["ic50_nm"] = round(_ic50_from_dg(h["binding_energy_kcal_mol"]), 3)
        h["pic50"] = pic50
        h["potency_class"] = _drug_potency_class(pic50)
        h["qed_score"] = _qed_score(h["mw"], h["logp"], h["hbd"], h["hba"], h["rot_bonds"])
        h["herg_risk"] = _herg_risk_level(h["mw"], h["logp"], h["hbd"])
        h["cyp3a4_risk"] = _cyp3a4_risk_level(h["mw"], h["logp"])
        h["size_class"] = _drug_size_class(h["mw"])
        h["oral_bioavailability_class"] = _oral_bioavailability_class(
            h["mw"], h["logp"], h["hbd"], h["hba"], h["rot_bonds"])
        h["pains_alert"] = _pains_alert(h["mw"], h["logp"], h["hbd"], h["hba"], h["rot_bonds"])
        h["sa_score"] = _calculate_sa_score(h["smiles"]) if h.get("smiles") else None
        anomaly = anomaly_by_id.get(h["compound_id"])
        if anomaly is not None:
            h["is_anomalous"] = anomaly.is_anomalous
            h["anomaly_score"] = anomaly.anomaly_score
            h["anomaly_contributing_features"] = anomaly.contributing_features

    compound_anomalies = None
    if anomaly_by_id:
        compound_anomalies = {
            "n_checked": len(anomaly_by_id),
            "n_anomalous": sum(1 for r in anomaly_by_id.values() if r.is_anomalous),
            "anomalous_compound_ids": [
                cid for cid, r in anomaly_by_id.items() if r.is_anomalous
            ],
        }

    # 2026-08-20 (same audit pass): unlike its synthetic-demo siblings
    # (pharma_discovery_screen, cascade_screen, /pharma/screen), this
    # endpoint -- the one that screens a scientist's actual uploaded
    # compounds -- had neither a reproducibility receipt nor EU AI Act
    # certification support. reproducibility_receipt is always computed
    # (cheap, pure hashing); certify stays opt-in (runs a real Article 9
    # assessment). Hashes only deterministic content -- top_hits carries no
    # wall-clock timing field, so nothing needs stripping before hashing
    # (unlike cascade_screen's stage_results, which did).
    screen_id = f"LIBSCREEN_{uuid.uuid4().hex[:8].upper()}"
    receipt = compute_receipt(
        method="pharma_library_screen",
        inputs={"library_id": payload.library_id, "qubits": payload.qubits,
                "max_mw": payload.max_mw, "max_logp": payload.max_logp,
                "max_hbd": payload.max_hbd, "max_hba": payload.max_hba,
                "binding_threshold_kcal": payload.binding_threshold_kcal},
        output={"hits": top_hits, "best_binding_energy": best},
    )

    cert = None
    evidence_package = None
    gap_analysis = None
    declaration_template = None
    if getattr(payload, "certify", False):
        assessment = assess_article9(system_id=screen_id, domain="pharma")
        if assessment.compliant:
            cert_obj = issue_certificate(assessment, screen_id, 1.0)
            cert = {
                "certificate_id": cert_obj.certificate_id,
                "issued_at": cert_obj.issued_at,
                "domain": cert_obj.domain,
                "risk_level": cert_obj.risk_level,
                "overall_score": cert_obj.overall_score,
                "immutable_hash": cert_obj.immutable_hash,
            }
            if getattr(payload, "include_evidence_package", False):
                ep_receipt = compute_receipt(
                    method="pharma_library_screen_certify",
                    inputs={"screen_id": screen_id, "library_id": payload.library_id},
                    output={"certificate_id": cert_obj.certificate_id,
                            "immutable_hash": cert_obj.immutable_hash},
                )
                evidence_package = build_evidence_package(
                    certificate=cert_obj, assessment=assessment,
                    reproducibility_receipt=ep_receipt,
                    include_ai_components=getattr(payload, "include_ai_components", False),
                )
            if getattr(payload, "include_gap_analysis", False):
                gap_analysis = analyze_annex_iv_gap(assessment)
            if getattr(payload, "include_declaration_template", False):
                declaration_template = generate_declaration_of_conformity_template(
                    assessment=assessment, certificate=cert_obj,
                )

    # 2026-08-20 (same pass): POST /pharma/discovery/screen offers
    # anchor_on_chain; this sibling endpoint already computes an identical
    # reproducibility_receipt but never let a caller anchor it. Reuses
    # pharma_discovery.py's _try_anchor_receipt as-is (generic over any
    # receipt dict) -- local import to avoid a module-load-time circular
    # import between pharma_discovery.py and this module.
    blockchain_anchor = None
    if getattr(payload, "anchor_on_chain", False):
        from api.routes.pharma_discovery import _try_anchor_receipt
        blockchain_anchor = await _try_anchor_receipt(receipt)

    return {
        "status": "ok",
        "quantum_engine": engine,
        "qubits_used": payload.qubits,
        "library_size": len(compounds),
        "after_lipinski_filter": int(np.sum(lipinski_mask)),
        "hits": top_hits,
        "best_binding_energy": best,
        "hit_rate_pct": round(len(hits) / max(1, len(compounds)) * 100, 1),
        "computation_time_ms": round((time.perf_counter() - t0) * 1000, 2),
        "reproducibility_receipt": receipt,
        "certificate": cert,
        "compound_anomalies": compound_anomalies,
        "blockchain_anchor": blockchain_anchor,
        "evidence_package": evidence_package,
        "annex_iv_gap_analysis": gap_analysis,
        "declaration_of_conformity_template": declaration_template,
    }


# ─── Job CRUD ────────────────────────────────────────────────────────────

async def create_job(account_id: str, payload: Any, callback_url: Optional[str]) -> str:
    job_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            INSERT INTO screening_jobs (id, account_id, status, request_params, callback_url)
            VALUES (:id, :account_id, 'queued', :params, :callback_url)
        """), {
            "id": job_id,
            "account_id": account_id,
            "params": json.dumps(payload.model_dump()),
            "callback_url": callback_url,
        })
        await session.commit()
    return job_id


async def get_job(job_id: str) -> Optional[dict]:
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT id, account_id, status, request_params, result, error,
                   callback_url, created_at, started_at, completed_at
            FROM screening_jobs WHERE id = :id
        """), {"id": job_id})
        rec = row.fetchone()
    if not rec:
        return None

    m = rec._mapping
    return {
        "job_id": m["id"],
        "account_id": m["account_id"],
        "status": m["status"],
        "request_params": json.loads(m["request_params"]) if m["request_params"] else None,
        "result": json.loads(m["result"]) if m["result"] else None,
        "error": m["error"],
        "callback_url": m["callback_url"],
        "created_at": _isoformat(m["created_at"]),
        "started_at": _isoformat(m["started_at"]),
        "completed_at": _isoformat(m["completed_at"]),
    }


async def list_jobs(account_id: str, limit: int = 20, offset: int = 0) -> list[dict]:
    """Job history for one account, newest first.

    `screening_jobs` was created with an `idx_screening_jobs_account (account_id,
    created_at DESC)` index specifically for this query, but no endpoint ever
    read it back — GET /pharma/library/screen/jobs/{job_id} only supports
    looking up a single, already-known job_id. `result`/`request_params` are
    excluded here (full JSON blobs, fine for a single-job GET but wasteful for
    a list) — callers wanting the full result still go through get_job().
    """
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT id, status, created_at, started_at, completed_at, error
            FROM screening_jobs
            WHERE account_id = :account_id
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), {"account_id": account_id, "limit": limit, "offset": offset})
        records = rows.fetchall()

    return [
        {
            "job_id": r._mapping["id"],
            "status": r._mapping["status"],
            "created_at": _isoformat(r._mapping["created_at"]),
            "started_at": _isoformat(r._mapping["started_at"]),
            "completed_at": _isoformat(r._mapping["completed_at"]),
            "error": r._mapping["error"],
        }
        for r in records
    ]


async def mark_running(job_id: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE screening_jobs SET status = 'running', started_at = NOW()
            WHERE id = :id
        """), {"id": job_id})
        await session.commit()


async def mark_completed(job_id: str, result: dict) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE screening_jobs
            SET status = 'completed', result = :result, completed_at = NOW()
            WHERE id = :id
        """), {"id": job_id, "result": json.dumps(result)})
        await session.commit()


async def mark_failed(job_id: str, error: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            UPDATE screening_jobs
            SET status = 'failed', error = :error, completed_at = NOW()
            WHERE id = :id
        """), {"id": job_id, "error": error[:2000]})
        await session.commit()


# ─── Background execution ────────────────────────────────────────────────

async def run_screen_job(job_id: str, account_id: str, payload: Any) -> None:
    """Runs as a FastAPI BackgroundTasks callback, after the 202 response
    was already sent. Never raises — failures are recorded on the job row,
    not propagated (there is no request to propagate them to)."""
    await mark_running(job_id)

    status = "failed"
    result: Optional[dict] = None
    try:
        result = await execute_library_screen(account_id, payload)
        await mark_completed(job_id, result)
        status = "completed"
    except Exception as exc:
        logger.error("Screening job %s failed: %s", job_id, exc)
        await mark_failed(job_id, str(exc))

    job = await get_job(job_id)
    callback_url = job.get("callback_url") if job else None
    if not callback_url:
        return

    try:
        from api.utils.webhook_queue import WebhookQueue
        WebhookQueue().enqueue(
            event_type="pharma.screen.completed",
            key_id=account_id,
            payload={
                "job_id": job_id,
                "status": status,
                "hit_rate_pct": (result or {}).get("hit_rate_pct"),
                "library_size": (result or {}).get("library_size"),
            },
            webhook_url=callback_url,
        )
    except Exception as exc:
        logger.error("Webhook enqueue failed for job %s: %s", job_id, exc)
