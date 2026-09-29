"""
Personal Compound Library — API Routes

Allows scientists to upload, manage and screen their own compound databases.

Endpoints:
  POST   /api/v1/pharma/library/upload        — CSV/TSV upload (multipart)
  GET    /api/v1/pharma/library               — list entries (paginated, filterable)
  DELETE /api/v1/pharma/library/{id}          — delete one compound
  DELETE /api/v1/pharma/library/batch         — delete entire library_id
  POST   /api/v1/pharma/library/screen        — AQOE screen against personal library (sync)
  POST   /api/v1/pharma/library/screen/jobs   — same, async (job_id + poll/webhook, 2026-08-03)
  GET    /api/v1/pharma/library/screen/jobs/{id} — poll a screening job
  POST   /api/v1/pharma/library/similar       — find compounds similar to a reference (2026-08-01)
  GET    /api/v1/pharma/library/stats         — library statistics
  GET    /api/v1/pharma/library/export        — export as CSV
  GET    /api/v1/pharma/library/{id}/structure — 2D structure image (png/svg, 2026-08-03)
  GET    /api/v1/pharma/library/structure/preview — same, arbitrary SMILES via query params
                                                      (2026-08-22, embeddable directly as <img src>)
  POST   /api/v1/pharma/library/structure/preview — same, request body (kept for existing callers)

Author: Inventor Mironov Mykhailo Viktorovych
"""

import csv
import io
import logging
import time
import uuid
from typing import List, Optional

import numpy as np

from fastapi import (APIRouter, BackgroundTasks, HTTPException, Request,
                      Response, UploadFile, File, Query)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from api.routes._engine_shared import _check_domain_license_or_credit
from api.utils.cheminformatics import render_structure_2d, parse_smiles
from api.utils.org_manager import resolve_account_id
from api.utils.screening_jobs import (
    execute_library_screen, create_job, get_job, list_jobs, run_screen_job,
)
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
# User/account resolution moved to api.utils.org_manager.resolve_account_id
# (2026-08-03): the previous _get_user_id() checked request.state.jwt_payload,
# an attribute jwt_auth.py never sets — every call silently fell through to
# X-License-Key (shared across everyone holding that key) or "anonymous".
# resolve_account_id() uses the real verified JWT user, and additionally
# resolves to a shared org:{id} account when X-Organization-Id is present
# and the caller is a verified member.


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
    # 2026-08-23 fix: `mw or 0` (etc.) treated a genuinely missing descriptor
    # the same as a real, computed 0 -- every row uploaded without mw/logp/
    # hbd/hba columns got mw=None/logp=None/hbd=None/hba=None from the CSV
    # parser, and every one of those silently evaluated as
    # `0 <= 500 and 0 <= 5 and 0 <= 10 and 0 <= 5` = True, marking compounds
    # with zero real physicochemical data as Lipinski-compliant. Explicit
    # None-checks first so "unknown" stays unknown instead of a false pass.
    if mw is None or logp is None or hbd is None or hba is None:
        return None
    try:
        return (
            float(mw) <= _LIPINSKI_MW and
            int(hbd) <= _LIPINSKI_HBD and
            int(hba) <= _LIPINSKI_HBA and
            float(logp) <= _LIPINSKI_LOGP
        )
    except Exception:
        return None


def _parse_csv(content: bytes) -> tuple[List[dict], bool]:
    """Returns (rows, truncated). K-288 (15.09.2026, audit/findings/K.md
    K-284/K-288): _MAX_ROWS_PER_UPLOAD used to truncate silently -- a
    caller uploading e.g. 41,483 real rows got exactly 10,000 inserted
    with no way to tell from the response that 31,483 were dropped
    (found live building K-284's blind DUD-E recall test). `truncated`
    lets the endpoint disclose this honestly instead of the caller
    having to already know their own file's row count to notice.

    K-436 (30.09.2026, site-wide adversarial-input audit): a single-column
    or empty file makes csv.Sniffer().sniff() raise its own csv.Error
    ("Could not determine delimiter") -- previously not a ValueError, so
    it fell through to upload_compound_library()'s generic `except
    Exception` and was shown as "Не вдалося розібрати файл: Could not
    determine delimiter", English text glued onto a Ukrainian prefix.
    Caught here and re-raised as ValueError with a Ukrainian message so it
    takes the same clean 400 path as the missing-columns case below.

    Also K-436: `errors="replace"` below used to silently turn any
    non-UTF-8 byte into U+FFFD ("REPLACEMENT CHARACTER") with no warning
    at all -- live-reproduced by uploading a CSV with a Windows-1251-
    encoded Cyrillic compound name ("Аспірин", the common case for a
    Ukrainian researcher's Excel export): the upload returned
    "status":"ok","inserted":1, but the stored name was permanently
    "������" -- silent, irreversible data corruption with no signal to
    the researcher that anything went wrong. Rejecting a file containing
    U+FFFD up front (never a legitimate character in a real compound
    name/SMILES/CSV field) is consistent with this platform's honest-
    disclosure design -- an explicit "wrong encoding" error the user can
    act on beats a silently mangled permanent library entry."""
    text_content = content.decode("utf-8-sig", errors="replace")
    if "�" in text_content:
        raise ValueError(
            "Файл не є коректним UTF-8 (виявлено нерозпізнані байти) -- "
            "перезбережіть файл у кодуванні UTF-8 (в Excel: "
            "\"Зберегти як\" -> CSV UTF-8) і завантажте знову")
    try:
        dialect = csv.Sniffer().sniff(text_content[:2048], delimiters=",;\t")
    except csv.Error:
        raise ValueError(
            "Не вдалося визначити роздільник CSV -- перевірте, що файл "
            "містить щонайменше 2 колонки (кома, крапка з комою або "
            "табуляція) і не є порожнім")
    reader = csv.DictReader(io.StringIO(text_content), dialect=dialect)

    cols = {c.strip().lower() for c in (reader.fieldnames or [])}
    if not _REQUIRED_COLS.issubset(cols):
        missing = sorted(_REQUIRED_COLS - cols)
        raise ValueError(
            f"Відсутні обов'язкові колонки: {', '.join(missing)}. Потрібні: name, smiles")

    rows = []
    truncated = False
    for i, row in enumerate(reader):
        if i >= _MAX_ROWS_PER_UPLOAD:
            truncated = True
            break
        norm = {k.strip().lower(): (v.strip() if v else None)
                for k, v in row.items()}
        if not norm.get("name"):
            continue
        rows.append(norm)
    return rows, truncated


# ── Upload ────────────────────────────────────────────────────────────────────

@router.post("/pharma/library/upload")
async def upload_compound_library(
    request: Request,
    file: UploadFile = File(...),
):
    """Upload CSV/TSV with personal compounds. Required columns: name, smiles."""
    t0 = time.perf_counter()
    user_id = await resolve_account_id(request)

    if not file.filename or not file.filename.lower().endswith((".csv", ".tsv", ".txt")):
        raise HTTPException(400, "Підтримуються лише файли CSV/TSV")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(400, "Файл завеликий (макс. 10 МБ)")

    try:
        rows, truncated = _parse_csv(content)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"Не вдалося розібрати файл: {e}")

    if not rows:
        raise HTTPException(400, "У файлі не знайдено валідних рядків")

    library_id = str(uuid.uuid4())[:8]

    inserted = 0
    async with AsyncSessionLocal() as session:
        for row in rows:
            mw = _safe_float(row.get("mw"))
            logp = _safe_float(row.get("logp"))
            hbd = _safe_int(row.get("hbd"))
            hba = _safe_int(row.get("hba"))
            rotatable_bonds = _safe_int(row.get("rotatable_bonds"))
            formula = (row.get("formula") or "")[:128] or None

            # 2026-08-23 fix: mw/logp/hbd/hba are optional CSV columns (per
            # this router's own docstring), but nothing ever computed them
            # from the SMILES when omitted -- they stayed NULL forever, and
            # _lipinski()'s old `or 0` bug then silently marked every one of
            # these zero-data compounds Lipinski-compliant (see that fix
            # above). The platform already has real RDKit-backed descriptor
            # calculation (api/utils/cheminformatics.parse_smiles, used
            # elsewhere in /pharma-chem/*) -- reuse it here instead of
            # leaving uploaded compounds with no real physicochemical data.
            if mw is None or logp is None or hbd is None or hba is None or rotatable_bonds is None:
                smiles = row.get("smiles")
                parsed = parse_smiles(smiles) if smiles else None
                if parsed and not parsed.get("error"):
                    if mw is None:
                        mw = parsed.get("mw")
                    if logp is None:
                        logp = parsed.get("logp")
                    if hbd is None:
                        hbd = parsed.get("hbd")
                    if hba is None:
                        hba = parsed.get("hba")
                    if rotatable_bonds is None:
                        rotatable_bonds = parsed.get("rot_bonds")
                    if formula is None:
                        formula = parsed.get("formula")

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
                "formula":         formula,
                "mw":              mw,
                "logp":            logp,
                "hbd":             hbd,
                "hba":             hba,
                "rotatable_bonds": rotatable_bonds,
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
        # K-288: honest disclosure instead of silent truncation -- a
        # caller whose file exceeded _MAX_ROWS_PER_UPLOAD now sees this
        # in the response, not just a smaller-than-expected `inserted`.
        "truncated": truncated,
        "max_rows_per_upload": _MAX_ROWS_PER_UPLOAD if truncated else None,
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
    user_id = await resolve_account_id(request)

    conditions = ["user_id = :user_id"]
    params: dict = {"user_id": user_id, "limit": limit, "offset": offset}

    if library_id:
        conditions.append("library_id = :library_id")
        params["library_id"] = library_id
    if search:
        # 2026-08-15 audit: both sides of the OR shared one lowercased
        # :search param. On Postgres (production; SQLite's LIKE is
        # case-insensitive for ASCII by default, which is why this passed
        # unnoticed in dev/tests), LIKE is case-sensitive -- so `smiles LIKE
        # :search` against an unlowered column, fed a forcibly-lowered
        # param, could only ever match a SMILES that happened to be all
        # lowercase. Real SMILES use uppercase for aliphatic atoms (C, N,
        # O, Cl...) and reserve lowercase for aromatic atoms -- so any
        # search like "CCO" or "Cl" silently matched nothing. Split into
        # two params: name search stays case-insensitive (both sides
        # lowered), SMILES search now compares the original casing on both
        # sides, since case is chemically meaningful there, not a
        # formatting inconsistency to normalize away.
        conditions.append("(LOWER(name) LIKE :search_name OR smiles LIKE :search_smiles)")
        params["search_name"] = f"%{search.lower()}%"
        params["search_smiles"] = f"%{search}%"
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
    user_id = await resolve_account_id(request)
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("""
            DELETE FROM compound_library
            WHERE id = :id AND user_id = :user_id
            RETURNING id
        """), {"id": compound_id, "user_id": user_id})
        await session.commit()
        deleted = result.fetchone()
    if not deleted:
        raise HTTPException(404, "Сполуку не знайдено або доступ заборонено")
    return {"status": "ok", "deleted_id": compound_id}


# ── Delete library ────────────────────────────────────────────────────────────

@router.delete("/pharma/library/batch/{library_id}")
async def delete_library(library_id: str, request: Request):
    user_id = await resolve_account_id(request)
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
    # 2026-08-20 (partner: "deepen existing tools for everyone"): this is
    # real uploaded-library screening -- unlike its synthetic-demo siblings
    # (pharma_discovery_screen, cascade_screen), it operates on a real
    # scientist's own compounds, yet was the only major screening pipeline
    # with neither a reproducibility receipt nor EU AI Act certification.
    # reproducibility_receipt is now always computed (cheap, pure hashing,
    # same guarantee /pharma/screen and /pharma/discovery/screen already
    # give); certify stays opt-in since it runs a real Article 9 assessment.
    certify: bool = Field(
        False, description="Issue an EU AI Act Article 9 compliance certificate "
                            "for this screening run")
    anchor_on_chain: bool = Field(
        False, description="If True, anchor this run's reproducibility_receipt on "
                            "Polygon (license_server/receipt_registry.py) after "
                            "computing it -- same opt-in guarantee POST /pharma/"
                            "discovery/screen offers. Never fails the request: any "
                            "failure surfaces as a disclosed reason in "
                            "blockchain_anchor instead.")
    include_evidence_package: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "structured compliance-evidence document.")
    include_ai_components: bool = Field(
        False, description="With include_evidence_package=True, also attach real "
                            "held-out ADMET model metrics.")
    include_gap_analysis: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "real Annex IV coverage inventory.")
    include_declaration_template: bool = Field(
        False, description="With certify=True and a compliant assessment, attach a "
                            "fill-in-the-real-parts Annex V declaration template.")


@router.post("/pharma/library/screen")
async def screen_library(payload: ScreenLibraryRequest, request: Request):
    """AQOE screen against personal (or shared org) compound library.

    Synchronous — for large libraries where a single request/response round
    trip is impractical, use POST /pharma/library/screen/jobs instead (same
    body, returns a job_id to poll). Both share the identical vectorized
    core (api/utils/screening_jobs.py::execute_library_screen).
    """
    account_id = await resolve_account_id(request)

    # K-245 (06.09.2026, audit/findings/K.md): this endpoint had NO
    # license/qubit/tool gate at all before -- the sibling async endpoint
    # below (POST /pharma/library/screen/jobs) already had one; this,
    # its synchronous twin (the one actually exercised during K-244's live
    # audit demo), did not. Same count-then-gate pattern as the async job.
    async with AsyncSessionLocal() as _session:
        _conditions = ["user_id = :user_id"]
        _params: dict = {"user_id": account_id}
        if payload.library_id:
            _conditions.append("library_id = :library_id")
            _params["library_id"] = payload.library_id
        _count_row = await _session.execute(text(f"""
            SELECT COUNT(*) FROM compound_library WHERE {" AND ".join(_conditions)}
        """), _params)
        _row_count = _count_row.scalar() or 0
    _qubits = min(_row_count * 5, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, _qubits, endpoint="/pharma/library/screen", tool="screening"
    )

    try:
        return await execute_library_screen(account_id, payload)
    except ValueError as e:
        # No compounds at all match this account/library_id — there is
        # nothing to screen, as opposed to "screened N compounds, 0 passed
        # the filter" (a legitimate 200/empty result, handled inside
        # execute_library_screen).
        raise HTTPException(404, str(e))


# ── Screen (async job) ───────────────────────────────────────────────────────
# Root-cause fix for the documented, physically unreachable enterprise-tier
# screening ceiling (§14.4 of the referat): job_id + polling (+ optional
# webhook) so a large library doesn't need to fit in one HTTP round trip.
# See api/utils/screening_jobs.py for the design rationale.

class ScreenLibraryJobRequest(ScreenLibraryRequest):
    callback_url: Optional[str] = Field(
        None, description="Optional HTTPS URL to notify (via the existing "
                           "developer webhook queue) once the job completes")


@router.post("/pharma/library/screen/jobs", status_code=202)
async def submit_screen_library_job(payload: ScreenLibraryJobRequest,
                                     request: Request,
                                     background_tasks: BackgroundTasks):
    account_id = await resolve_account_id(request)

    async with AsyncSessionLocal() as session:
        conditions = ["user_id = :user_id"]
        params: dict = {"user_id": account_id}
        if payload.library_id:
            conditions.append("library_id = :library_id")
            params["library_id"] = payload.library_id
        count_row = await session.execute(text(f"""
            SELECT COUNT(*) FROM compound_library WHERE {" AND ".join(conditions)}
        """), params)
        row_count = count_row.scalar() or 0

    if row_count == 0:
        raise HTTPException(404, "Для цієї бібліотеки не знайдено сполук")

    qubits = min(row_count * 5, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/pharma/library/screen/jobs", tool="screening"
    )

    job_id = await create_job(account_id, payload, payload.callback_url)
    background_tasks.add_task(run_screen_job, job_id, account_id, payload)

    return {"status": "ok", "job_id": job_id, "job_status": "queued",
            "library_size": row_count}


@router.get("/pharma/library/screen/jobs")
async def list_screen_library_jobs(
    request: Request,
    limit: int = 20,
    offset: int = 0,
):
    """Screening-run history for the caller's account, newest first.

    Was missing entirely: the account could submit async jobs and poll one
    by job_id, but had no way to browse past runs — the job_id, once lost
    client-side, was unrecoverable even though every run was already
    durably stored in Postgres. Excludes each job's full request_params/
    result JSON (use GET .../jobs/{job_id} for that) to keep the list
    cheap regardless of how large an individual screen's payload was.
    """
    account_id = await resolve_account_id(request)
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    jobs = await list_jobs(account_id, limit=limit, offset=offset)
    return {"status": "ok", "jobs": jobs, "count": len(jobs)}


@router.get("/pharma/library/screen/jobs/{job_id}")
async def get_screen_library_job(job_id: str, request: Request):
    account_id = await resolve_account_id(request)

    job = await get_job(job_id)
    if job is None:
        raise HTTPException(404, "Завдання не знайдено")
    if job["account_id"] != account_id:
        raise HTTPException(403, "У вас немає доступу до цього завдання")

    return {"status": "ok", **job}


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
    user_id = await resolve_account_id(request)

    if payload.compound_id is None and payload.molecular_weight is None:
        raise HTTPException(
            400, "Вкажіть compound_id або принаймні molecular_weight/logp/"
                 "hbd/hba/rotatable_bonds, щоб визначити шукану сполуку.")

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
                raise HTTPException(404, "compound_id не знайдено у вашій бібліотеці")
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
    user_id = await resolve_account_id(request)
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

    # 2026-08-23 fix: `or 0` turned SQL AVG()'s real NULL (no compound in
    # this library has mw/logp populated yet) into a fabricated "0" --
    # physically impossible for a real molecule (min. organic MW ~2 for
    # H2) but indistinguishable in the UI from an honest measurement.
    # Preserve None through to JSON so the frontend can render "no data"
    # instead of a misleading "0 г/моль".
    avg_mw = stats.get("avg_mw")
    avg_logp = stats.get("avg_logp")
    return {
        "status": "ok",
        "total_compounds": int(stats.get("total") or 0),
        "total_libraries": int(stats.get("libraries") or 0),
        "lipinski_pass_count": int(stats.get("lipinski_ok") or 0),
        "avg_mw": round(float(avg_mw), 2) if avg_mw is not None else None,
        "avg_logp": round(float(avg_logp), 3) if avg_logp is not None else None,
        "libraries": libraries,
    }


# ── Export CSV ────────────────────────────────────────────────────────────────

@router.get("/pharma/library/export")
async def export_library(request: Request, library_id: Optional[str] = Query(None)):
    user_id = await resolve_account_id(request)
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


# ── Structure rendering (2D, 2026-08-03) ─────────────────────────────────────
# Closes the audit finding that RDKit was only ever used for numeric
# descriptors — researchers could see a SMILES string and numbers, never a
# drawn structure. See api/utils/cheminformatics.py::render_structure_2d.

_MEDIA_TYPES = {"png": "image/png", "svg": "image/svg+xml"}


class StructurePreviewRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=2000)
    format: str = Field("png", pattern="^(png|svg)$")
    width: int = Field(400, ge=100, le=1000)
    height: int = Field(400, ge=100, le=1000)


@router.get("/pharma/library/{compound_id}/structure")
async def get_compound_structure(
    compound_id: int,
    request: Request,
    format: str = Query("png", pattern="^(png|svg)$"),
    width: int = Query(400, ge=100, le=1000),
    height: int = Query(400, ge=100, le=1000),
):
    """2D depiction of a stored compound. Owner-only (personal or shared org library)."""
    user_id = await resolve_account_id(request)

    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT smiles FROM compound_library
            WHERE id = :id AND user_id = :user_id
        """), {"id": compound_id, "user_id": user_id})
        rec = row.fetchone()

    if not rec:
        raise HTTPException(404, "Сполуку не знайдено або доступ заборонено")
    if not rec.smiles:
        raise HTTPException(422, "Для цієї сполуки немає запису SMILES")

    try:
        image_bytes = render_structure_2d(rec.smiles, fmt=format, width=width, height=height)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))

    # 2026-08-25 (K-126): owner-scoped, so `private` (not `public`) --
    # rendering is deterministic for a given compound_id+format+size, but
    # a shared/proxy cache must not serve one user's structure image to
    # another. Same underlying fix as the two preview endpoints below
    # (no Cache-Control at all previously -- every page load re-fetched
    # every structure icon, live-reported by the partner).
    return Response(
        content=image_bytes, media_type=_MEDIA_TYPES[format],
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@router.post("/pharma/library/structure/preview")
async def preview_structure(payload: StructurePreviewRequest, request: Request):
    """2D depiction of an arbitrary SMILES — no stored compound required
    (e.g. previewing before upload, or a screening hit's SMILES)."""
    try:
        image_bytes = render_structure_2d(
            payload.smiles, fmt=payload.format, width=payload.width, height=payload.height)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))

    # K-126: public -- unauthenticated by design (docstring above), and
    # rendering is a pure function of (smiles, format, width, height), so
    # the same output is safe to share across users/caches.
    return Response(
        content=image_bytes, media_type=_MEDIA_TYPES[payload.format],
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.get("/pharma/library/structure/preview")
async def preview_structure_get(
    smiles: str = Query(..., min_length=1, max_length=2000),
    format: str = Query("png", pattern="^(png|svg)$"),
    width: int = Query(400, ge=100, le=1000),
    height: int = Query(400, ge=100, le=1000),
    highlight_atoms: Optional[str] = Query(
        None, max_length=1000,
        description="K-263: comma-separated real molecule-atom indices to "
                     "highlight (e.g. a PAINS SMARTS match's "
                     "matched_atom_indices). Non-integer or out-of-range "
                     "entries are silently ignored, never a 400 — this is a "
                     "pure visual aid, never worth failing the image "
                     "request over a stale index.",
    ),
):
    """Same as the POST version above, but a plain GET so it can be used
    directly as an <img src="..."> — no fetch()+blob:-URL indirection needed
    on the frontend. Added 2026-08-22: MoleculeStructure.tsx had to fetch the
    POST body-based version and wrap the response in URL.createObjectURL(),
    which shows up as a bare, unshareable "blob:http://..." address in
    DevTools/right-click. This endpoint is stateless and unauthenticated by
    design (same as the POST version), so a plain image request is safe."""
    parsed_highlights: Optional[List[int]] = None
    if highlight_atoms:
        parsed_highlights = []
        for tok in highlight_atoms.split(",")[:200]:
            tok = tok.strip()
            if tok.isdigit():
                parsed_highlights.append(int(tok))

    try:
        image_bytes = render_structure_2d(
            smiles, fmt=format, width=width, height=height, highlight_atoms=parsed_highlights)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))

    # K-126: this is the endpoint MoleculeStructure.tsx actually renders
    # via <img src="...">, so this Cache-Control is what makes the "same
    # structure icon reloads on every page visit" fix real for users --
    # public (unauthenticated by design) + immutable (rendering is a pure
    # function of smiles/format/width/height, so the same URL never
    # produces a different image, matching every other structure-preview
    # response above).
    return Response(
        content=image_bytes, media_type=_MEDIA_TYPES[format],
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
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
