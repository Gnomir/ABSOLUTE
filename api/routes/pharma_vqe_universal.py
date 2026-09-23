"""
Universal VQE — real ab initio ground-state energy for arbitrary SMILES.

Canonical endpoints (K-188, 01.09.2026 -- see audit/findings/K.md and
docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md):
  POST /api/v1/pharma/ab-initio-vqe/jobs        — start an async VQE job
  GET  /api/v1/pharma/ab-initio-vqe/jobs/{id}    — poll job status/result
  GET  /api/v1/pharma/ab-initio-vqe/jobs         — job history for the account
  GET  /api/v1/pharma/ab-initio-vqe/capabilities — what this is and isn't

Legacy aliases, kept working, marked deprecated in the OpenAPI schema
(non-breaking -- same handlers, same behavior, just also reachable under
the old path for existing callers):
  POST /api/v1/pharma/vqe/universal/jobs
  GET  /api/v1/pharma/vqe/universal/jobs/{id}
  GET  /api/v1/pharma/vqe/universal/jobs
  GET  /api/v1/pharma/vqe/universal/capabilities

Why the move: the old path shares the literal "/pharma/vqe" URL prefix
with the honestly-disclosed HEURISTIC endpoint below (api/routes/pharma.py's
POST /pharma/vqe) -- a real ab initio pipeline and an 8-row tabulated
lookup sitting under the same URL root reads as more related than they
are, and was flagged as a live confusion source in K-187's terminology
audit. The new prefix ("ab-initio-vqe") removes that visual/URL-level
collision entirely while keeping "VQE" itself -- accurate here, this
endpoint genuinely runs one.

Distinct, parallel path to the existing POST /pharma/vqe
(api/routes/pharma.py) and engines/vita_engine.py::compute_vqe() — both of
those are an honestly-disclosed HEURISTIC (a small tabulated
reference-energy lookup by molecular formula, modulated by the O(1)
amplitude formula; no two-electron integrals, no Hamiltonian, no real
optimization — see their own docstrings). This module runs a real
Hartree-Fock + UCCSD-VQE pipeline (engines/universal_vqe_engine.py) against
an arbitrary SMILES string. Kept separate rather than folded into
/pharma/vqe because the performance profile is fundamentally different
(seconds to minutes here vs. sub-millisecond there) and the existing
endpoint's contract is stable and already consumed elsewhere
(chemistry.py, pharma_chem.py, lab_agent.py).

Async-only by design (no synchronous fast path) — see api/utils/vqe_jobs.py.

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from api.routes._engine_shared import _check_domain_license_or_credit
from api.utils.org_manager import resolve_account_id
from api.utils.vqe_jobs import create_job, get_job, list_jobs, run_vqe_job

logger = logging.getLogger(__name__)

router = APIRouter()

_SUPPORTED_BASIS_SETS = ("sto-3g", "6-31g", "cc-pvdz")
# 2026-08-22: lowered from an originally-planned 16/24 after a live OOM
# crash (container killed, exit 137) building the full molecular
# Hamiltonian's sparse matrix at 16 qubits for a real molecule (ethanol) --
# statevector size wasn't the limiting factor, the O(orbitals^4)
# two-electron-integral term count feeding get_sparse_operator() was. 12
# qubits is the highest value confirmed safe end-to-end (Hamiltonian build +
# full UCCSD basis + optimization loop) in this container's memory budget;
# see engines/universal_vqe_engine.py for the measured numbers.
_DEFAULT_QUBIT_CEILING = 10
_HARD_QUBIT_CEILING = 12


class UniversalVQERequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=500)
    basis_set: str = Field("sto-3g", description="sto-3g | 6-31g | cc-pvdz")
    qubit_ceiling: int = Field(
        _DEFAULT_QUBIT_CEILING, ge=2, le=_HARD_QUBIT_CEILING,
        description="Max qubits (= 2x active orbitals under Jordan-Wigner). "
                     "Molecules whose full orbital space exceeds this are "
                     "automatically reduced to an active space (disclosed "
                     "in the result's methodology_notes), not rejected. "
                     "Capped at 12 -- see the module-level comment for why.",
    )
    max_iterations: int = Field(
        300, ge=1, le=5000,
        description="COBYLA function-evaluation budget. Live-measured "
                     "(water/STO-3G, 65 UCCSD parameters): 200 iterations "
                     "reached vqe_error=0.040 Hartree (23% of correlation "
                     "energy), 1000 reached 0.0010 Hartree (below chemical "
                     "accuracy, ~0.0016 Hartree) -- roughly 15 iterations "
                     "per UCCSD parameter for chemical accuracy. "
                     "Under-converged results are still returned "
                     "(converged=False) with vqe_error_hartree and a "
                     "concrete iteration-count suggestion in "
                     "methodology_notes, never silently reported as exact.",
    )
    callback_url: Optional[str] = Field(
        None, description="Optional HTTPS URL to notify (via the existing "
                           "developer webhook queue) once the job completes "
                           "or fails -- useful since a real VQE computation "
                           "can take from seconds to minutes.")

    @field_validator("basis_set")
    @classmethod
    def validate_basis(cls, v):
        if v not in _SUPPORTED_BASIS_SETS:
            raise ValueError(f"basis_set має бути одним з {_SUPPORTED_BASIS_SETS}")
        return v


@router.post("/pharma/ab-initio-vqe/jobs", status_code=202)
@router.post("/pharma/vqe/universal/jobs", status_code=202, deprecated=True,
             include_in_schema=False)
async def start_universal_vqe_job(
    payload: UniversalVQERequest, request: Request, response: Response,
    background_tasks: BackgroundTasks,
):
    """Start a real ab initio VQE run. Returns immediately with a job_id —
    poll GET .../jobs/{job_id} for status/result. Runtime ranges from under
    a second (H2) to several minutes (molecules needing the full
    qubit_ceiling active space)."""
    account_id = await resolve_account_id(request)
    await _check_domain_license_or_credit(
        request, payload.qubit_ceiling, endpoint="/pharma/ab-initio-vqe/jobs", tool="chemistry"
    )

    job_id = await create_job(account_id, payload)
    background_tasks.add_task(run_vqe_job, job_id, account_id, payload)

    logger.info(f"VQE job {job_id} queued: smiles={payload.smiles} basis={payload.basis_set}")
    return {"status": "queued", "job_id": job_id}


@router.get("/pharma/ab-initio-vqe/jobs/{job_id}")
@router.get("/pharma/vqe/universal/jobs/{job_id}", deprecated=True, include_in_schema=False)
async def get_universal_vqe_job(job_id: str, request: Request):
    account_id = await resolve_account_id(request)

    job = await get_job(job_id)
    if job is None:
        raise HTTPException(404, "Завдання не знайдено")
    if job["account_id"] != account_id:
        raise HTTPException(403, "У вас немає доступу до цього завдання")

    return {"status": "ok", **job}


@router.get("/pharma/ab-initio-vqe/jobs")
@router.get("/pharma/vqe/universal/jobs", deprecated=True, include_in_schema=False)
async def list_universal_vqe_jobs(
    request: Request, limit: int = 20, offset: int = 0,
):
    account_id = await resolve_account_id(request)
    jobs = await list_jobs(account_id, limit=min(limit, 100), offset=offset)
    return {"status": "ok", "jobs": jobs, "count": len(jobs)}


@router.get("/pharma/ab-initio-vqe/capabilities")
@router.get("/pharma/vqe/universal/capabilities", deprecated=True, include_in_schema=False)
async def universal_vqe_capabilities():
    """Honest disclosure of what this endpoint is and is not — distinct
    from the heuristic /pharma/vqe, which POST /pharma/ab-initio-vqe/jobs
    should never be confused with (K-188: moved off the old
    /pharma/vqe/universal/* path specifically to remove that URL-level
    collision; old path kept alive, hidden from the schema)."""
    return {
        "status": "ok",
        "canonical_endpoint_prefix": "/pharma/ab-initio-vqe",
        "legacy_endpoint_prefix_deprecated": "/pharma/vqe/universal",
        "description": (
            "Реальна ab initio енергія основного стану: SMILES -> 3D-геометрія RDKit "
            "-> Хартрі-Фок PySCF -> відображення Джордана-Вігнера OpenFermion -> "
            "UCCSD-singlet VQE (класично симулюється через scipy.sparse, без "
            "квантового апаратного забезпечення) + точна діагоналізація як незалежний "
            "еталон достовірності."
        ),
        "differs_from": {
            "endpoint": "POST /pharma/vqe",
            "how": (
                "Той ендпоінт приймає молекулярну ФОРМУЛУ (напр. 'H2O') і "
                "шукає одну з 8 табульованих еталонних енергій, модульовану "
                "формулою O(1)-амплітуди — без електронних інтегралів, "
                "без гамільтоніана, без реальної оптимізації (за власним "
                "докстрінгом). Цей ендпоінт приймає рядок SMILES і "
                "справді обчислює електронну структуру."
            ),
        },
        "ansatz": "UCCSD_singlet",
        "supported_basis_sets": list(_SUPPORTED_BASIS_SETS),
        "supported_elements": [
            "H", "C", "N", "O", "F", "P", "S", "Cl", "Br", "I", "Si", "B", "Se",
        ],
        "default_qubit_ceiling": _DEFAULT_QUBIT_CEILING,
        "hard_qubit_ceiling": _HARD_QUBIT_CEILING,
        "active_space_note": (
            "Molecules whose full active space would exceed qubit_ceiling "
            "are automatically reduced (core orbitals frozen, orbitals kept "
            "nearest HOMO/LUMO) — always disclosed in the result's "
            "methodology_notes, never silent."
        ),
        "runtime": "async job only (no synchronous endpoint) — seconds to "
                   "several minutes depending on active space size",
        "environment": (
            "pyscf has no Windows wheel on PyPI — this pipeline only runs "
            "inside the Linux Docker deployment."
        ),
    }
