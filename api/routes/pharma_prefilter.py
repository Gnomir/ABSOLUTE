"""
Batch Grover Pre-Filter — A.B.S.O.L.U.T.E. Medicine Platform.

K-249/K-253 (11.09.2026, audit/findings/K.md): partner spent ~2 months
designing a standalone "batch Grover pre-filter" prototype in a separate
LLM session (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md — never
physically implemented; SQLite+Parquet, config values hardcoded directly
into Rust structs/Python dataclasses). This module is the real
integration, now a genuine 3-stage cascade mirroring the prototype's own
"розум проти сили" design and api/routes/pharma_cascade.py's progressive-
narrowing precedent:

  Stage 0 (Zero-IO)      — core/zero_io_prefilter.py:      structural
                            bitmask gate (valid parse + Lipinski + no
                            PAINS + descriptors present)
  Stage 1 (Hilbert-Tree)  — core/hilbert_tree_prefilter.py: O(log N)
                            cluster-bound pruning + per-record O(1)
                            amplitude score vs. distance from the target
                            pharmacophore dimensionality
  Stage 2 (Entropic Tensor) — core/entropic_tensor_prefilter.py: 3D
                            conformational entropy/rigidity/steric
                            refinement -> final score + real ΔG estimate

Each stage's OWN throughput was independently measured for real (K-250:
~180-502M rec/sec; K-251: ~19-22M rec/sec; K-252: ~21-74M eval/sec, all
far exceeding the prototype's unverified claims) before being wired
together here. None of this reimplements the frozen O(1) formula itself
(core/CORE_FREEZE_CERTIFICATE.md) -- every stage calls the same,
already-routed _amplitude()/_dominant() engine.

Explicitly NOT built (documented, not silently dropped): 64-byte cache
alignment, branchless LUT, episodic memory, adaptive decision engine,
worker autoscaler, Arrow Flight gRPC, PyMOL visualization -- none of
these were ever run either, and the O(log N) pruning + numpy
vectorization already measured are fast enough on consumer hardware
that they were never warranted (see K-250/K-251/K-252's own conclusions).
Endpoints:
  POST /pharma/prefilter/upload       — submit a CSV/CSV.gz batch (async job)
  GET  /pharma/prefilter/jobs         — job history for the caller
  GET  /pharma/prefilter/jobs/{job_id} — status + surviving candidates
  GET  /pharma/prefilter/jobs/{job_id}/docking-export — real RDKit 3D-conformer
                            SDF for the top survivors (K-270, 13.09.2026) --
                            see core/prefilter_docking_bridge.py for the
                            honest scope boundary (3D geometry, not PDBQT)
"""
from __future__ import annotations

import csv
import gzip
import io
import re
import time
from typing import List, Optional, Tuple

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from api.routes._engine_shared import _check_domain_license_or_credit
from api.utils.org_manager import resolve_account_id
from core.prefilter_docking_bridge import build_docking_ready_sdf
from api.utils.prefilter_jobs import (
    create_job,
    get_job,
    list_jobs,
    run_prefilter_job,
)
from core.target_reference_screening import get_manifest, known_targets
from core.target_prefilter_validation import get_validation_status
from api.utils.cheminformatics import FILTER_CATALOGS

router = APIRouter()

# K-264 (12.09.2026, audit/findings/K.md): raised from the original 10MB/
# 100k-row caps now that run_prefilter_job processes candidates in fixed-
# size chunks with a bounded top-k heap (api/utils/prefilter_jobs.py::
# _CHUNK_SIZE) instead of holding the whole cascade's working set in
# memory -- these numbers are now a generous practical ceiling on what a
# researcher would realistically upload in one HTTP request, not a
# memory-safety limit. nginx.conf's client_max_body_size must match.
_MAX_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MB
_MAX_ROWS_PER_UPLOAD = 5_000_000


def _parse_prefilter_csv(
    content: bytes, filename: str, default_dim_n: float,
) -> List[Tuple[str, str, float]]:
    """Returns a list of (compound_id, smiles, pharmacophore_dim_n).
    Auto-generates an id when the 'id' column is absent/blank; an
    optional 'n' column overrides default_dim_n per-row -- both are the
    exact same fallbacks the prototype spec's own load_from_csv()
    supported (id_col/n_col with per-row override), needed here because
    core/hilbert_tree_prefilter.py's cluster bounds/pruning operate on
    each record's OWN dim_n, not one flat batch-wide value. Accepts .gz
    transparently.

    K-438 (30.09.2026, site-wide adversarial-input audit): two fixes,
    same pattern already applied to api/routes/pharma_library.py (K-436):
    (1) a non-gzip file named *.gz used to surface gzip's own raw English
    exception text glued onto a Ukrainian prefix (live-reproduced:
    "Не вдалося розпакувати .gz файл: Not a gzipped file (b'th')") --
    now a clean, fully Ukrainian message; (2) `errors="replace"` used to
    silently turn any non-UTF-8 byte into U+FFFD with no warning -- same
    silent-data-corruption risk as K-436, now rejected up front instead."""
    if filename.lower().endswith(".gz"):
        try:
            content = gzip.decompress(content)
        except OSError:
            raise ValueError(
                "Не вдалося розпакувати .gz файл -- перевірте, що файл "
                "справді стиснутий gzip (не перейменований звичайний CSV)")

    text_content = content.decode("utf-8-sig", errors="replace")
    if "�" in text_content:
        raise ValueError(
            "Файл не є коректним UTF-8 (виявлено нерозпізнані байти) -- "
            "перезбережіть файл у кодуванні UTF-8 (в Excel: "
            "\"Зберегти як\" -> CSV UTF-8) і завантажте знову")
    reader = csv.DictReader(io.StringIO(text_content))
    if not reader.fieldnames:
        raise ValueError("Порожній або некоректний CSV-файл")

    fieldnames_lower = {fn.strip().lower(): fn for fn in reader.fieldnames if fn}
    smiles_key = fieldnames_lower.get("smiles")
    if smiles_key is None:
        raise ValueError("Відсутня обов'язкова колонка: smiles")
    id_key = fieldnames_lower.get("id") or fieldnames_lower.get("compound_id")
    n_key = fieldnames_lower.get("n") or fieldnames_lower.get("pharmacophore_dim_n")

    candidates: List[Tuple[str, str, float]] = []
    for idx, row in enumerate(reader, 1):
        if idx > _MAX_ROWS_PER_UPLOAD:
            break
        smiles = (row.get(smiles_key) or "").strip()
        if not smiles:
            continue
        compound_id = (row.get(id_key) or "").strip() if id_key else ""
        if not compound_id:
            compound_id = f"CMP_{idx:08d}"

        dim_n = default_dim_n
        if n_key and row.get(n_key):
            try:
                dim_n = float(row[n_key].strip())
            except ValueError:
                dim_n = default_dim_n

        candidates.append((compound_id, smiles, dim_n))

    if not candidates:
        raise ValueError("Не знайдено жодного валідного рядка з непорожньою колонкою 'smiles'")
    return candidates


def _parse_reference_smiles(raw: Optional[str]) -> List[str]:
    """Splits the researcher's free-text reference-actives field (newline
    or comma separated, either works) into a clean SMILES list -- K-257's
    optional Target-Aware Tanimoto boost. Empty/whitespace-only entries
    dropped; actual SMILES validity is checked downstream by RDKit, not
    here (an unparseable entry there is skipped, not a 400)."""
    if not raw or not raw.strip():
        return []
    parts = re.split(r"[\n,]+", raw)
    return [p.strip() for p in parts if p.strip()]


class PrefilterUploadResponse(BaseModel):
    status: str
    job_id: str
    job_status: str
    total_input: int


@router.get("/pharma/prefilter/curated-targets")
async def list_curated_targets():
    """K-260 (12.09.2026, audit/findings/K.md): lets a researcher pick a
    real, already-curated reference-active target for Stage 3 (Target-
    Aware Tanimoto) instead of having to source their own reference SMILES.
    Pure composition of already-real, already-live data -- no new science:
    core/target_reference_screening.py's 137 curated targets (real ChEMBL
    IC50/Ki<=100nM potent actives, the same database /pharma/screen uses)
    + core/target_prefilter_validation.py's honest DUD-E/LIT-PCBA external-
    validation status (only 32/137 have been externally validated -- the
    other 105 are disclosed as "untested", never silently treated the same
    as a validated target)."""
    manifest = get_manifest() or {}
    targets_meta = manifest.get("targets", {})
    targets = []
    for key in known_targets():
        meta = targets_meta.get(key, {})
        validation = get_validation_status(key) or {"externally_validated": False, "benchmarks_tested": []}
        targets.append({
            "key": key,
            "target_name": meta.get("target_name", key),
            "chembl_target_id": meta.get("chembl_target_id"),
            "n_compounds": meta.get("n_compounds"),
            "externally_validated": validation.get("externally_validated", False),
            "benchmarks_tested": validation.get("benchmarks_tested", []),
            "auc_after_fix": (validation.get("litpcba") or validation.get("dude") or {}).get("auc_after_fix"),
        })
    return {"status": "ok", "targets": targets, "count": len(targets)}


@router.get("/pharma/prefilter/filter-catalogs")
async def list_filter_catalogs():
    """K-265 (12.09.2026, audit/findings/K.md): the real, named RDKit
    FilterCatalogs a researcher can choose as structural_filter (and
    optionally gate_on_structural_filter on) -- not our own taxonomy, this
    is exactly what api.utils.cheminformatics.FILTER_CATALOGS already
    ships (live-verified real entry counts: PAINS 480, BRENK 105, NIH 180,
    ZINC 50, ChEMBL-derived 55-180)."""
    return {"status": "ok", "catalogs": [
        {"key": key, "description": desc} for key, desc in FILTER_CATALOGS.items()
    ]}


@router.post("/pharma/prefilter/upload", status_code=202, response_model=PrefilterUploadResponse)
async def upload_prefilter_batch(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="CSV or CSV.gz with 'smiles' column (optional 'id')"),
    min_score: float = Form(0.85, ge=0.0, le=1.0, description="Minimum P score to retain a candidate"),
    top_k: Optional[int] = Form(100, ge=1, le=10_000, description="Max survivors to keep; null = unlimited"),
    pharmacophore_dim_n: float = Form(
        78.0, ge=1.0, le=1023.0,
        description="Default search-space dimensionality n (mathematical "
                     "parameter, not physical qubits — same semantics as "
                     "every other A.B.S.O.L.U.T.E. endpoint's qubits "
                     "field). Overridden per-row by an optional CSV 'n' "
                     "column (Stage 1 Hilbert-Tree scores each candidate "
                     "against its own dimensionality).",
    ),
    target_pocket_volume_angstrom3: float = Form(
        250.0, ge=1.0,
        description="Target binding-pocket volume for Stage 2's steric "
                     "clash penalty (Å³, PDB-derived pocket volume if known)",
    ),
    reference_active_smiles: Optional[str] = Form(
        None,
        description="OPTIONAL (K-257): known real active-compound SMILES for "
                     "YOUR target, one per line or comma-separated. When "
                     "supplied, Stage-2 survivors are re-ranked by real 2D "
                     "Tanimoto similarity (RDKit Morgan fingerprints) to the "
                     "closest reference and blended into the final score. "
                     "Off unless you provide this — the platform never "
                     "infers or guesses reference actives, and does not "
                     "verify that your SMILES are genuinely active against "
                     "your target.",
    ),
    target_similarity_weight: float = Form(
        0.5, ge=0.0, le=1.0,
        description="Weight of Target-Aware Tanimoto similarity in the "
                     "final blended score (1-weight applies to the Stage-2 "
                     "score). Only used when reference_active_smiles is set. "
                     "Higher values can substantially reorder results toward "
                     "your references — verify your reference set's own "
                     "quality before trusting a high weight.",
    ),
    curated_target: Optional[str] = Form(
        None,
        description="OPTIONAL (K-260): alternative to reference_active_smiles "
                     "— pick one of the already-curated targets from GET "
                     ".../curated-targets (real ChEMBL potent actives) "
                     "instead of supplying your own reference SMILES. "
                     "Mutually exclusive with reference_active_smiles.",
    ),
    detailed_rejection_log: bool = Form(
        False,
        description="OPTIONAL (K-262): when true, records WHY each excluded "
                     "candidate was dropped (which stage, which check), "
                     "capped at 500 entries, instead of only the aggregate "
                     "funnel counts. Off by default — adds bookkeeping "
                     "overhead per candidate.",
    ),
    structural_filter: str = Form(
        "PAINS",
        description="OPTIONAL (K-265): which real, named RDKit FilterCatalog "
                     "to report on each Stage-2 survivor — see GET "
                     ".../filter-catalogs for the full list "
                     "(PAINS/BRENK/NIH/ZINC/CHEMBL_*). Informational by "
                     "default (see gate_on_structural_filter).",
    ),
    gate_on_structural_filter: bool = Form(
        False,
        description="OPTIONAL (K-265): when true, Stage 0's structural gate "
                     "ALSO requires a clean verdict from structural_filter "
                     "(not just informational) — a candidate with a real "
                     "match in that catalog is excluded at Stage 0, same as "
                     "a Lipinski or property-based PAINS failure today.",
    ),
    cascade_depth: str = Form(
        "full",
        pattern="^(stage0_only|stage0_1|full)$",
        description="OPTIONAL (K-265): 'stage0_only' stops after the "
                     "structural gate (score_p=1.0 sentinel — no numeric "
                     "ranking, fastest, for very large libraries); "
                     "'stage0_1' stops after Hilbert-Tree amplitude scoring "
                     "(real score, no 3D/ΔG refinement); 'full' (default) "
                     "runs the complete cascade.",
    ),
    certify: bool = Form(
        False,
        description="OPTIONAL (K-276): run a real EU AI Act Article 9 risk-"
                     "management assessment for this job and, if compliant, "
                     "issue a real immutable-hash compliance certificate — "
                     "the same infrastructure and pattern already used by "
                     "/pharma/screen, /pharma/cascade-screen, /pharma-chem/"
                     "analyze, /pharma/discovery/screen. Never blocks or "
                     "changes the cascade's own accept/reject behavior; "
                     "purely additive, off by default.",
    ),
    precognition_presample: bool = Form(
        False,
        description="OPTIONAL (K-281): reduce the raw upload to a "
                     "deterministic, phi-equidistant representative sample "
                     "of size sqrt(N) BEFORE Stage -1, using the same real "
                     "Precognition sampling technique already used by "
                     "/pharma/discovery/screen's ADMET path (core/"
                     "precognition_sampling.py). For researchers who "
                     "explicitly trade exhaustive screening for speed on "
                     "very large libraries — off by default, never applied "
                     "silently. total_input/stage funnel counts reflect the "
                     "SAMPLED size when enabled; the honest original count "
                     "is returned separately as precognition_original_total. "
                     "Coverage sampling, NOT search (ISS-040): compounds "
                     "outside the sample are never scored, so only ~1/sqrt(N) "
                     "of the library's true hits (0.1% at N=1,000,000) can be "
                     "found; precognition_disclosure states the exact share.",
    ),
    soft_margin_gating: bool = Form(
        True,
        description="K-298/K-384: replaces Stage 0's hard Lipinski "
                     "MW/LogP/HBD/HBA cutoff with a continuous penalty "
                     "multiplier (core/zero_io_prefilter.py::"
                     "soft_margin_multiplier) — a compound a few units past "
                     "the boundary survives with a real, disclosed score "
                     "penalty (soft_margin_multiplier on each result) instead "
                     "of being dropped outright. K-290/291 measured the old "
                     "hard cutoff costing ~27% of true actives on a real "
                     "blind test; K-298 live-verified +358 real compounds "
                     "(+6.2%) rescued on the real 7831-compound Tox21 "
                     "library with no measured downside. Default TRUE since "
                     "K-384 (22.09.2026) -- pass False to reproduce the old "
                     "hard-cutoff behavior.",
    ),
    soft_margin_threshold: float = Form(
        0.15, ge=0.0, le=1.0,
        description="OPTIONAL (K-298): minimum soft_margin_multiplier "
                     "required to survive Stage 0 when soft_margin_gating=True "
                     "(compounds below this are still dropped, same as a hard "
                     "gate would). Only used when soft_margin_gating=True.",
    ),
    integrity_receipt: bool = Form(
        True,
        description="OPTIONAL (K-467): attach a Computation Integrity "
                     "Receipt to this job -- a SHA-256 reproducibility hash "
                     "(core/reproducibility_receipt.py) of this run's own "
                     "inputs/outputs, plus a delta of the amplitude "
                     "unitarity canary (core/amplitude_unitarity_canary.py, "
                     "K-465) captured during exactly this job's run. On by "
                     "default: unlike certify/anchor_integrity_receipt, this "
                     "costs no extra compute and no real money. Pass False "
                     "to skip it.",
    ),
    anchor_integrity_receipt: bool = Form(
        False,
        description="OPTIONAL (K-467): additionally anchor this job's "
                     "integrity_receipt on Polygon (same opt-in pattern as "
                     "pharma_discovery.py's anchor_on_chain -- real gas from "
                     "the platform's own wallet, never fails the job). Only "
                     "used when integrity_receipt=True.",
    ),
):
    """Submit a batch of compounds for the 3-stage cascade pre-filter
    (Zero-IO structural gate -> Hilbert-Tree O(log N) pruning -> 3D
    Entropic Tensor refinement), with an optional 4th Target-Aware Tanimoto
    boost stage. Async — poll GET .../jobs/{job_id}."""
    t0 = time.perf_counter()
    account_id = await resolve_account_id(request)

    if not file.filename or not file.filename.lower().endswith((".csv", ".csv.gz", ".gz", ".txt")):
        raise HTTPException(400, "Підтримуються лише файли .csv, .csv.gz або .txt")

    content = await file.read()
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(400, f"Файл перевищує ліміт {_MAX_UPLOAD_BYTES // 1_048_576} МБ")

    try:
        candidates = _parse_prefilter_csv(content, file.filename, pharmacophore_dim_n)
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    # Gated after parsing (real row count, not a flat nominal value) --
    # same pattern as pharma_sdf.py's screen_sdf/admet_sdf (K-245 follow-up).
    qubits = min(len(candidates) * 5, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/pharma/prefilter/upload", tool="screening",
    )

    ref_actives = _parse_reference_smiles(reference_active_smiles)
    curated_target = curated_target.strip().lower() if curated_target and curated_target.strip() else None

    if curated_target and ref_actives:
        raise HTTPException(
            400, "Оберіть один режим Target-Aware Tanimoto: 'curated_target' АБО "
                 "'reference_active_smiles', не обидва одночасно.",
        )
    if curated_target and curated_target not in known_targets():
        raise HTTPException(400, f"Невідома курована мішень: '{curated_target}'. "
                                  f"Див. GET /pharma/prefilter/curated-targets.")
    if structural_filter not in FILTER_CATALOGS:
        raise HTTPException(400, f"Невідомий структурний фільтр: '{structural_filter}'. "
                                  f"Див. GET /pharma/prefilter/filter-catalogs.")

    job_id = await create_job(
        account_id=account_id,
        source_filename=file.filename,
        min_score=min_score,
        top_k=top_k,
        pharmacophore_dim_n=pharmacophore_dim_n,
        request_params={
            "min_score": min_score, "top_k": top_k,
            "pharmacophore_dim_n": pharmacophore_dim_n,
            "target_pocket_volume_angstrom3": target_pocket_volume_angstrom3,
            "reference_active_count": len(ref_actives),
            "target_similarity_weight": target_similarity_weight if (ref_actives or curated_target) else None,
            "curated_target": curated_target,
            "detailed_rejection_log": detailed_rejection_log,
            "structural_filter": structural_filter,
            "gate_on_structural_filter": gate_on_structural_filter,
            "cascade_depth": cascade_depth,
            "certify": certify,
            "precognition_presample": precognition_presample,
            "soft_margin_gating": soft_margin_gating,
            "soft_margin_threshold": soft_margin_threshold if soft_margin_gating else None,
            "integrity_receipt": integrity_receipt,
            "anchor_integrity_receipt": anchor_integrity_receipt if integrity_receipt else False,
            "filename": file.filename, "total_input": len(candidates),
        },
    )

    background_tasks.add_task(
        run_prefilter_job, job_id, candidates, min_score, top_k,
        pharmacophore_dim_n, target_pocket_volume_angstrom3,
        ref_actives, target_similarity_weight,
        curated_target, detailed_rejection_log,
        structural_filter, gate_on_structural_filter, cascade_depth,
        certify, precognition_presample,
        soft_margin_gating, soft_margin_threshold,
        integrity_receipt, anchor_integrity_receipt,
    )

    return PrefilterUploadResponse(
        status="ok", job_id=job_id, job_status="queued", total_input=len(candidates),
    )


@router.get("/pharma/prefilter/jobs")
async def list_prefilter_jobs(request: Request, limit: int = 20, offset: int = 0):
    """Job history for the caller's account, newest first."""
    account_id = await resolve_account_id(request)
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    jobs = await list_jobs(account_id, limit=limit, offset=offset)
    return {"status": "ok", "jobs": jobs, "count": len(jobs)}


@router.get("/pharma/prefilter/jobs/{job_id}")
async def get_prefilter_job(
    job_id: str, request: Request, results_limit: int = 200, results_offset: int = 0,
):
    account_id = await resolve_account_id(request)

    job = await get_job(job_id, results_limit=max(1, min(results_limit, 1000)),
                         results_offset=max(0, results_offset))
    if job is None:
        raise HTTPException(404, "Завдання не знайдено")
    if job["account_id"] != account_id:
        raise HTTPException(403, "У вас немає доступу до цього завдання")

    return {"status": "ok", **job}


@router.get("/pharma/prefilter/jobs/{job_id}/docking-export")
async def export_prefilter_job_for_docking(
    job_id: str, request: Request,
    top_n: int = 50,
):
    """K-270 (13.09.2026, audit/findings/K.md): real RDKit 3D-conformer
    export of a completed job's top survivors -- see core/
    prefilter_docking_bridge.py's module docstring for the honest scope
    boundary (real 3D geometry, NOT AutoDock-ready PDBQT; the researcher's
    own OpenBabel/AutoDockTools installation does that last conversion
    step). 3D embedding + force-field optimization is materially more
    expensive per compound than Stage 0-2's vectorized numpy work, so
    top_n is capped (1-200) rather than exporting an entire job's
    survivors."""
    account_id = await resolve_account_id(request)
    top_n = max(1, min(top_n, 200))

    job = await get_job(job_id, results_limit=top_n, results_offset=0)
    if job is None:
        raise HTTPException(404, "Завдання не знайдено")
    if job["account_id"] != account_id:
        raise HTTPException(403, "У вас немає доступу до цього завдання")
    if job["status"] != "completed":
        raise HTTPException(
            400, f"Статус завдання — '{job['status']}', а не 'completed' -- "
                 f"експорт для докінгу потребує завершеного прогону каскаду.")
    if not job["results"]:
        raise HTTPException(400, "У цього завдання немає сполук, що вижили, для експорту.")

    # Gated on the real number of compounds actually being 3D-embedded
    # (top_n after the DB's own LIMIT), same _check_domain_license_or_credit
    # convention as /pharma/prefilter/upload above.
    qubits = min(len(job["results"]) * 20, 1_000_000_000_000_000_000)
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/pharma/prefilter/jobs/docking-export", tool="screening",
    )

    sdf_text, manifest = build_docking_ready_sdf(job["results"])

    return StreamingResponse(
        io.BytesIO(sdf_text.encode("utf-8")),
        media_type="chemical/x-mdl-sdfile",
        headers={
            "Content-Disposition": f"attachment; filename=prefilter_{job_id[:8]}_docking.sdf",
            "X-Docking-Attempted": str(manifest.attempted),
            "X-Docking-Succeeded": str(manifest.succeeded),
            "X-Docking-Failed": str(len(manifest.failed_compound_ids)),
            "X-Docking-Failed-Ids": ",".join(manifest.failed_compound_ids[:50]),
        },
    )
