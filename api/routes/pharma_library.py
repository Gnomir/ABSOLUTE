"""
Personal Compound Library — API Routes

Allows scientists to upload, manage and screen their own compound databases.

Endpoints:
  POST   /api/v1/pharma/library/upload   — CSV/TSV upload (multipart)
  GET    /api/v1/pharma/library          — list entries (paginated, filterable)
  DELETE /api/v1/pharma/library/{id}     — delete one compound
  DELETE /api/v1/pharma/library/batch    — delete entire library_id
  POST   /api/v1/pharma/library/screen   — AQOE screen against personal library
  POST   /api/v1/pharma/library/similar  — find compounds similar to a reference (2026-08-01)
  GET    /api/v1/pharma/library/stats    — library statistics
  GET    /api/v1/pharma/library/export   — export as CSV

Author: Inventor Mironov Mykhailo Viktorovych
"""

import csv
import io
import logging
import time
import uuid
from typing import List, Optional

import numpy as np

from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from api.routes._engine_shared import _amplitude
from core.compound_similarity import find_similar_compounds

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Constants ─────────────────────────────────────────────────────────────────

_MAX_ROWS_PER_UPLOAD = 10_000
_REQUIRED_COLS = {"name", "smiles"}
_OPTIONAL_COLS = {"formula", "mw", "logp", "hbd",
                  "hba", "rotatable_bonds", "tpsa", "source", "notes"}

_LIPINSKI_MW = 500.0
_LIPINSKI_HBD = 5
_LIPINSKI_HBA = 10
_LIPINSKI_LOGP = 5.0


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_user_id(request: Request) -> str:
    jwt = getattr(request.state, "jwt_payload", None)
    if jwt and jwt.get("sub"):
        return jwt["sub"]
    return request.headers.get("X-License-Key", "anonymous")


def _isoformat(value) -> str:
    """Normalize a created_at column value to an ISO-8601 string.

    SQLite (used in dev/test) returns TIMESTAMP columns as plain str via
    raw text() queries, while Postgres (production) returns a real
    datetime — this endpoint's raw-SQL path bypasses SQLAlchemy's ORM
    type coercion, so both shapes reach here depending on backend.
    """
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _lipinski(mw, logp, hbd, hba) -> Optional[bool]:
    try:
        return (
            float(mw or 0) <= _LIPINSKI_MW and
            int(hbd or 0) <= _LIPINSKI_HBD and
            int(hba or 0) <= _LIPINSKI_HBA and
            float(logp or 0) <= _LIPINSKI_LOGP
        )
    except Exception:
        return None


def _parse_csv(content: bytes) -> List[dict]:
    text_content = content.decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text_content[:2048], delimiters=",;\t")
    reader = csv.DictReader(io.StringIO(text_content), dialect=dialect)

    cols = {c.strip().lower() for c in (reader.fieldnames or [])}
    if not _REQUIRED_COLS.issubset(cols):
        missing = _REQUIRED_COLS - cols
        raise ValueError(
            f"Missing required columns: {missing}. Required: name, smiles")

    rows = []
    for i, row in enumerate(reader):
        if i >= _MAX_ROWS_PER_UPLOAD:
            break
        norm = {k.strip().lower(): (v.strip() if v else None)
                for k, v in row.items()}
        if not norm.get("name"):
            continue
        rows.append(norm)
    return rows


# ── Upload ────────────────────────────────────────────────────────────────────

@router.post("/pharma/library/upload")
async def upload_compound_library(
    request: Request,
    file: UploadFile = File(...),
):
    """Upload CSV/TSV with personal compounds. Required columns: name, smiles."""
    t0 = time.perf_counter()
    user_id = _get_user_id(request)

    if not file.filename or not file.filename.lower().endswith((".csv", ".tsv", ".txt")):
        raise HTTPException(400, "Only CSV/TSV files are supported")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 10 MB)")

    try:
        rows = _parse_csv(content)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"Failed to parse file: {e}")

    if not rows:
        raise HTTPException(400, "No valid rows found in file")

    library_id = str(uuid.uuid4())[:8]

    inserted = 0
    async with AsyncSessionLocal() as session:
        for row in rows:
            mw = _safe_float(row.get("mw"))
            logp = _safe_float(row.get("logp"))
            hbd = _safe_int(row.get("hbd"))
            hba = _safe_int(row.get("hba"))
            await session.execute(text("""
                INSERT INTO compound_library
                  (user_id, library_id, name, smiles, formula, mw, logp,
                   hbd, hba, rotatable_bonds, tpsa, source, notes, lipinski_pass)
                VALUES
                  (:user_id, :library_id, :name, :smiles, :formula, :mw, :logp,
                   :hbd, :hba, :rotatable_bonds, :tpsa, :source, :notes, :lipinski_pass)
            """), {
                "user_id":         user_id,
                "library_id":      library_id,
                "name":            row.get("name", "")[:256],
                "smiles":          row.get("smiles"),
                "formula":         (row.get("formula") or "")[:128] or None,
                "mw":              mw,
                "logp":            logp,
                "hbd":             hbd,
                "hba":             hba,
                "rotatable_bonds": _safe_int(row.get("rotatable_bonds")),
                "tpsa":            _safe_float(row.get("tpsa")),
                "source":          (row.get("source") or "")[:256] or None,
                "notes":           row.get("notes"),
                "lipinski_pass":   _lipinski(mw, logp, hbd, hba),
            })
            inserted += 1
        await session.commit()

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "status": "ok",
        "library_id": library_id,
        "inserted": inserted,
        "filename": file.filename,
        "elapsed_ms": elapsed_ms,
    }


# ── List ──────────────────────────────────────────────────────────────────────

@router.get("/pharma/library")
async def list_compounds(
    request: Request,
    library_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    lipinski_only: bool = Query(False),
    limit: int = Query(50, le=500),
    offset: int = Query(0, ge=0),
):
    """List personal compounds with optional search and filtering."""
    user_id = _get_user_id(request)

    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": user_id, "limit": limit, "offset": offset}

    if library_id:
        conditions.append("library_id = :library_id")
        params["library_id"] = library_id
    if search:
        conditions.append("(LOWER(name) LIKE :search OR smiles LIKE :search)")
        params["search"] = f"%{search.lower()}%"
    if lipinski_only:
        conditions.append("lipinski_pass = TRUE")

    where = " AND ".join(conditions)

    async with AsyncSessionLocal() as session:
        rows = await session.execute(text(f"""
            SELECT id, library_id, name, smiles, formula, mw, logp,
                   hbd, hba, rotatable_bonds, tpsa, source, notes,
                   lipinski_pass, created_at
            FROM compound_library
            WHERE {where}
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
        """), params)

        count_row = await session.execute(text(f"""
            SELECT COUNT(*) FROM compound_library WHERE {where}
        """), {k: v for k, v in params.items() if k not in ("limit", "offset")})

    total = count_row.scalar() or 0
    items = [dict(r._mapping) for r in rows]
    for item in items:
        if item.get("created_at"):
            item["created_at"] = _isoformat(item["created_at"])

    return {"status": "ok", "total": total, "limit": limit, "offset": offset, "items": items}


# ── Delete one ────────────────────────────────────────────────────────────────

@router.delete("/pharma/library/{compound_id}")
async def delete_compound(compound_id: int, request: Request):
    user_id = _get_user_id(request)
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("""
            DELETE FROM compound_library
            WHERE id = :id AND user_id = :user_id
            RETURNING id
        """), {"id": compound_id, "user_id": user_id})
        await session.commit()
        deleted = result.fetchone()
    if not deleted:
        raise HTTPException(404, "Compound not found or access denied")
    return {"status": "ok", "deleted_id": compound_id}


# ── Delete library ────────────────────────────────────────────────────────────

@router.delete("/pharma/library/batch/{library_id}")
async def delete_library(library_id: str, request: Request):
    user_id = _get_user_id(request)
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("""
            DELETE FROM compound_library
            WHERE library_id = :library_id AND user_id = :user_id
            RETURNING id
        """), {"library_id": library_id, "user_id": user_id})
        await session.commit()
        deleted = len(result.fetchall())
    return {"status": "ok", "deleted_count": deleted}


# ── Screen ────────────────────────────────────────────────────────────────────

class ScreenLibraryRequest(BaseModel):
    library_id: Optional[str] = None
    qubits: int = Field(512, ge=64, le=1023)
    max_mw: float = Field(500.0)
    max_logp: float = Field(5.0)
    max_hbd: int = Field(5)
    max_hba: int = Field(10)
    lipinski_only: bool = False
    binding_threshold_kcal: float = Field(-7.0,
                                          description="Min binding energy (kcal/mol)")


@router.post("/pharma/library/screen")
async def screen_library(payload: ScreenLibraryRequest, request: Request):
    """AQOE screen against personal compound library."""
    t0 = time.perf_counter()
    user_id = _get_user_id(request)

    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": user_id}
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
            LIMIT 5000
        """), params)
        compounds = [dict(r._mapping) for r in rows]

    if not compounds:
        # No compounds at all match this user/library_id — there is nothing
        # to screen, as opposed to "screened N compounds, 0 passed the
        # filter" (handled below, which is a legitimate 200/empty result).
        raise HTTPException(404, "No compounds found for this library")

    # AQOE O(1) screening amplitude — computed once compounds are known to
    # exist, used by both the post-Lipinski-filter early return below and
    # the main scoring path.
    prob, x, y, engine = _amplitude(payload.qubits)

    # ========================================
    # NUMPY VECTORIZED SCREENING (Engineer Directive - May 2026)
    # Replaced O(N) Python loop with NumPy vectorized operations
    # Expected speedup: 10-300× for personal libraries (1K-10K compounds)
    # ========================================

    # Extract to NumPy arrays (Structure of Arrays - SoA)
    mw_array = np.array([(c.get("mw") or 300)
                        for c in compounds], dtype=np.float32)
    logp_array = np.array([(c.get("logp") or 2.5)
                          for c in compounds], dtype=np.float32)
    hbd_array = np.array([(c.get("hbd") or 0)
                         for c in compounds], dtype=np.float32)
    hba_array = np.array([(c.get("hba") or 0)
                         for c in compounds], dtype=np.float32)
    id_array = [c["id"] for c in compounds]
    name_array = [c["name"] for c in compounds]
    smiles_array = [c.get("smiles") for c in compounds]
    lipinski_array = [bool(c.get("lipinski_pass")) for c in compounds]

    # Lipinski filter (vectorized boolean mask)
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
        }

    # Vectorized scoring for filtered compounds
    mw_filtered = mw_array[filtered_indices]
    logp_filtered = logp_array[filtered_indices]

    mw_scores = 1.0 - np.minimum(1.0, mw_filtered / 600.0)
    logp_scores = 1.0 - np.abs(logp_filtered - 2.5) / 5.0
    scores = prob * 0.4 + mw_scores * 0.3 + logp_scores * 0.3
    binding_energies = -5.0 - scores * 8.0

    # Hit filtering (boolean masking)
    hit_mask = binding_energies <= payload.binding_threshold_kcal
    hit_indices = np.where(hit_mask)[0]

    # Build hit list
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
        })

    hits.sort(key=lambda h: h["binding_energy_kcal_mol"])
    best = hits[0]["binding_energy_kcal_mol"] if hits else 0.0
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "status": "ok",
        "quantum_engine": engine,
        "qubits_used": payload.qubits,
        "library_size": len(compounds),
        "after_lipinski_filter": int(np.sum(lipinski_mask)),
        "hits": hits[:50],
        "best_binding_energy": best,
        "hit_rate_pct": round(len(hits) / max(1, len(compounds)) * 100, 1),
        "computation_time_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


# ── Similar ───────────────────────────────────────────────────────────────────
# Rescues the intent of the Fibonacci Hypersphere sector-pruning work (proven
# broken on real data, docs/reports/AUDIT_FIBONACCI_HYPERSPHERE_2026-07-31.md)
# with a mathematically clean brute-force alternative: cosine similarity over
# standardized MW/logP/HBD/HBA/RotBonds, no pruning shortcut to get wrong.
# See core/compound_similarity.py for the full rationale.

class SimilarCompoundsRequest(BaseModel):
    compound_id: Optional[int] = Field(
        None, description="Use an existing library entry as the query "
                           "(mutually exclusive with the raw descriptor fields below)")
    molecular_weight: Optional[float] = None
    logp: Optional[float] = None
    hbd: Optional[int] = None
    hba: Optional[int] = None
    rotatable_bonds: Optional[int] = None
    library_id: Optional[str] = Field(
        None, description="Restrict the candidate pool to one uploaded library_id")
    top_k: int = Field(10, ge=1, le=100)


@router.post("/pharma/library/similar")
async def similar_compounds(payload: SimilarCompoundsRequest, request: Request):
    """Find the compounds in your library most similar to a reference compound.

    The reference is either an existing library entry (`compound_id`) or raw
    descriptors you provide directly. Similarity is cosine similarity over
    standardized MW/logP/HBD/HBA/RotBonds — see core/compound_similarity.py.
    """
    t0 = time.perf_counter()
    user_id = _get_user_id(request)

    if payload.compound_id is None and payload.molecular_weight is None:
        raise HTTPException(
            400, "Provide either compound_id or at least molecular_weight/logp/"
                 "hbd/hba/rotatable_bonds to define the query compound.")

    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": user_id}
    if payload.library_id:
        conditions.append("library_id = :library_id")
        params["library_id"] = payload.library_id
    where = " AND ".join(conditions)

    async with AsyncSessionLocal() as session:
        query_compound: dict
        exclude_id: Optional[int] = None

        if payload.compound_id is not None:
            row = await session.execute(text(f"""
                SELECT id, name, mw, logp, hbd, hba, rotatable_bonds
                FROM compound_library
                WHERE id = :cid AND {where}
            """), {**params, "cid": payload.compound_id})
            record = row.fetchone()
            if not record:
                raise HTTPException(404, "compound_id not found in your library")
            query_compound = {
                "molecular_weight": record.mw, "logp": record.logp,
                "hbd": record.hbd, "hba": record.hba,
                "rotatable_bonds": record.rotatable_bonds,
            }
            exclude_id = record.id
        else:
            query_compound = {
                "molecular_weight": payload.molecular_weight,
                "logp": payload.logp, "hbd": payload.hbd,
                "hba": payload.hba, "rotatable_bonds": payload.rotatable_bonds,
            }

        rows = await session.execute(text(f"""
            SELECT id, name, smiles, mw, logp, hbd, hba, rotatable_bonds
            FROM compound_library
            WHERE {where}
        """), params)
        candidates = [dict(r._mapping) for r in rows]

    if exclude_id is not None:
        candidates = [c for c in candidates if c["id"] != exclude_id]

    if not candidates:
        return {
            "status": "ok", "query": query_compound, "candidates_searched": 0,
            "results": [], "computation_time_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    candidate_descriptors = [
        {"molecular_weight": c["mw"], "logp": c["logp"], "hbd": c["hbd"],
         "hba": c["hba"], "rotatable_bonds": c["rotatable_bonds"]}
        for c in candidates
    ]
    hits = find_similar_compounds(query_compound, candidate_descriptors, top_k=payload.top_k)

    results = []
    for hit in hits:
        c = candidates[hit.index]
        results.append({
            "compound_id": c["id"], "name": c["name"], "smiles": c["smiles"],
            "mw": c["mw"], "logp": c["logp"], "hbd": c["hbd"], "hba": c["hba"],
            "rotatable_bonds": c["rotatable_bonds"],
            "similarity": hit.similarity, "angular_distance": hit.angular_distance,
        })

    return {
        "status": "ok",
        "query": query_compound,
        "candidates_searched": len(candidates),
        "results": results,
        "computation_time_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


# ── Stats ─────────────────────────────────────────────────────────────────────

@router.get("/pharma/library/stats")
async def library_stats(request: Request):
    user_id = _get_user_id(request)
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT
                COUNT(*)                                    AS total,
                COUNT(DISTINCT library_id)                  AS libraries,
                COUNT(*) FILTER (WHERE lipinski_pass = TRUE) AS lipinski_ok,
                AVG(mw)                                     AS avg_mw,
                AVG(logp)                                   AS avg_logp
            FROM compound_library
            WHERE user_id = :uid
        """), {"uid": user_id})
        stats = dict(row.fetchone()._mapping)

        libs = await session.execute(text("""
            SELECT library_id, COUNT(*) AS cnt, MIN(created_at) AS created_at
            FROM compound_library
            WHERE user_id = :uid
            GROUP BY library_id
            ORDER BY created_at DESC
        """), {"uid": user_id})
        libraries = [
            {"library_id": r.library_id, "count": r.cnt,
             "created_at": _isoformat(r.created_at) if r.created_at else None}
            for r in libs
        ]

    return {
        "status": "ok",
        "total_compounds": int(stats.get("total") or 0),
        "total_libraries": int(stats.get("libraries") or 0),
        "lipinski_pass_count": int(stats.get("lipinski_ok") or 0),
        "avg_mw": round(float(stats.get("avg_mw") or 0), 2),
        "avg_logp": round(float(stats.get("avg_logp") or 0), 3),
        "libraries": libraries,
    }


# ── Export CSV ────────────────────────────────────────────────────────────────

@router.get("/pharma/library/export")
async def export_library(request: Request, library_id: Optional[str] = Query(None)):
    user_id = _get_user_id(request)
    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": user_id}
    if library_id:
        conditions.append("library_id = :library_id")
        params["library_id"] = library_id

    async with AsyncSessionLocal() as session:
        rows = await session.execute(text(f"""
            SELECT name, smiles, formula, mw, logp, hbd, hba,
                   rotatable_bonds, tpsa, source, notes, lipinski_pass, library_id
            FROM compound_library
            WHERE {" AND ".join(conditions)}
            ORDER BY created_at
        """), params)
        data = [dict(r._mapping) for r in rows]

    output = io.StringIO()
    if data:
        writer = csv.DictWriter(output, fieldnames=list(data[0].keys()))
        writer.writeheader()
        writer.writerows(data)

    output.seek(0)
    filename = f"library_{library_id or 'all'}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _safe_float(v) -> Optional[float]:
    try:
        return float(v) if v not in (None, "", "N/A", "NA", "-") else None
    except Exception:
        return None


def _safe_int(v) -> Optional[int]:
    try:
        return int(float(v)) if v not in (None, "", "N/A", "NA", "-") else None
    except Exception:
        return None
