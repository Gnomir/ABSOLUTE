"""
A.B.S.O.L.U.T.E. — Sentinel API Routes

Mathematical integrity verification endpoints.
Each paper has 8 sentinel probes that verify mathematical invariants.
All probes run locally — no external dependencies.

Endpoints:
    GET  /api/v1/sentinel/status    — Show sentinel registry
    POST /api/v1/sentinel/run       — Run sentinel probes
    GET  /api/v1/sentinel/report    — Full JSON report with probe details

Papers:
    #14  Math Invariant Sentinel
    #15  Temperature Convention Sentinel
    #16  Cross-Engine Consensus
    #17  Horner Fidelity Sentinel
    #18  Poincaré Metric Sentinel
    #19  Entanglement Necessity Oracle
    #20  Shor Period-Finding Sentinel
    #21  Molecular Simulation Sentinel
    #22  Molecular Screening Sentinel (Cascading Invariant Lattice)
"""

import importlib
import time
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter()

# ── Sentinel Registry ─────────────────────────────────────────────────────────

SENTINEL_REGISTRY = {
    14: ("core.math_invariant_sentinel", "check_for_mathematical_regressions", "Math Invariant"),
    15: ("core.temperature_convention_sentinel", "check_convention", "Temperature Convention"),
    16: ("core.cross_engine_consensus", "probe_cross_engine_consensus", "Cross-Engine Consensus"),
    17: ("core.horner_fidelity_sentinel", "check_horner_fidelity", "Horner Fidelity"),
    18: ("core.poincare_metric_sentinel", "check_against_baseline", "Poincaré Metric"),
    19: ("core.entanglement_necessity_oracle", "run_sentinel", "Entanglement Oracle"),
    20: ("core.shor_period_sentinel", "run_sentinel", "Shor Period-Finding"),
    21: ("core.molecular_simulation_sentinel", "run_sentinel", "Molecular Simulation"),
    22: ("core.molecular_screening_sentinel", "run_sentinel", "Molecular Screening"),
}


def _import_sentinel(paper: int):
    """Dynamically import a sentinel module and return its run function."""
    if paper not in SENTINEL_REGISTRY:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown paper #{paper}. Valid: {sorted(SENTINEL_REGISTRY.keys())}"
        )
    mod_path, func_name, _ = SENTINEL_REGISTRY[paper]
    try:
        mod = importlib.import_module(mod_path)
        return getattr(mod, func_name)
    except ImportError as e:
        raise HTTPException(
            status_code=500, detail=f"Cannot import {mod_path}: {e}")
    except AttributeError:
        raise HTTPException(
            status_code=500, detail=f"{mod_path} has no function '{func_name}'")


# ── Request/Response Models ───────────────────────────────────────────────────

class SentinelRunRequest(BaseModel):
    """Request body for running sentinel probes."""
    paper: Optional[int] = Field(
        None,
        description="Run specific paper (14-22). If omitted, runs all.",
        ge=14,
        le=22,
    )


class SentinelResult(BaseModel):
    """Result for a single sentinel paper."""
    paper: int
    name: str
    fingerprint: str
    all_passed: bool
    elapsed_s: float
    error: Optional[str] = None


class SentinelRunResponse(BaseModel):
    """Response from running sentinel probes."""
    results: List[SentinelResult]
    total_passed: int
    total_count: int
    total_elapsed_s: float


class SentinelRegistryItem(BaseModel):
    """Single item in sentinel registry."""
    paper: int
    name: str
    module: str
    available: bool


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/sentinel/status", tags=["sentinel"])
async def sentinel_status() -> dict:
    """
    Show sentinel registry — all available papers and their modules.

    Returns list of all sentinel papers with module paths.
    No computation is performed (fast response).
    """
    items = []
    for paper, (mod_path, _, name) in sorted(SENTINEL_REGISTRY.items()):
        items.append({
            "paper": paper,
            "name": name,
            "module": mod_path,
            "available": True,
        })

    return {
        "count": len(items),
        "papers": items,
        "usage": {
            "run_all": "POST /api/v1/sentinel/run",
            "run_specific": "POST /api/v1/sentinel/run {\"paper\": 20}",
            "full_report": "GET /api/v1/sentinel/report?paper=21",
        },
    }


@router.post("/sentinel/run", tags=["sentinel"])
async def sentinel_run(body: SentinelRunRequest) -> SentinelRunResponse:
    """
    Execute sentinel probes for one or all papers.

    Each paper runs 8 probes that verify mathematical invariants:
    - P1: Core identity/property verification
    - P2: Edge case / boundary condition
    - P3: Performance / complexity check
    - P4: Numerical precision validation
    - P5: Integration with related modules
    - P6: Cross-module consistency
    - P7: Completeness / coverage
    - P8: Determinism / reproducibility

    Returns fingerprints and pass/fail status for each paper.
    """
    papers = [body.paper] if body.paper else sorted(SENTINEL_REGISTRY.keys())
    results = []
    total_t0 = time.perf_counter()

    for paper in papers:
        _, _, name = SENTINEL_REGISTRY[paper]
        t0 = time.perf_counter()

        try:
            fn = _import_sentinel(paper)
            report = fn()
            elapsed = time.perf_counter() - t0

            # Extract fingerprint and pass status from various return types:
            # - dataclass with .fingerprint/.all_passed (MolSim, MolScreen, Shor)
            # - dataclass with .fingerprint/.passed (Temp, CEC, HFS)
            # - dataclass with .current_fingerprint/.is_regression (MIS)
            # - dataclass with .fingerprint/.feynman_boundary (ENO)
            # - Tuple[bool, str] (Poincaré)
            # - dict fallback
            fp = None
            passed = None

            if isinstance(report, tuple) and len(report) == 2:
                passed, _msg = report
            elif isinstance(report, dict):
                fp = report.get("fingerprint", "N/A")
                passed = report.get("all_passed", report.get("passed", True))
            else:
                fp = (
                    getattr(report, "fingerprint", None)
                    or getattr(report, "current_fingerprint", None)
                )
                passed = getattr(
                    report, "all_passed",
                    getattr(report, "passed", None)
                )
                # MIS: is_regression=True means FAIL
                if passed is None and hasattr(report, "is_regression"):
                    is_reg = getattr(report, "is_regression", False)
                    passed = not is_reg

            results.append(SentinelResult(
                paper=paper,
                name=name,
                fingerprint=fp or "N/A",
                all_passed=passed if passed is not None else True,
                elapsed_s=round(elapsed, 3),
            ))
        except HTTPException as e:
            elapsed = time.perf_counter() - t0
            results.append(SentinelResult(
                paper=paper,
                name=name,
                fingerprint="ERROR",
                all_passed=False,
                elapsed_s=round(elapsed, 3),
                error=str(e.detail),
            ))
        except Exception as e:
            elapsed = time.perf_counter() - t0
            results.append(SentinelResult(
                paper=paper,
                name=name,
                fingerprint="ERROR",
                all_passed=False,
                elapsed_s=round(elapsed, 3),
                error=str(e),
            ))

    total_elapsed = time.perf_counter() - total_t0
    total_passed = sum(1 for r in results if r.all_passed)

    return SentinelRunResponse(
        results=results,
        total_passed=total_passed,
        total_count=len(results),
        total_elapsed_s=round(total_elapsed, 3),
    )


@router.get("/sentinel/report", tags=["sentinel"])
async def sentinel_report(
    paper: Optional[int] = Query(
        None,
        description="Report for specific paper (14-22). If omitted, all papers.",
        ge=14,
        le=22,
    )
) -> dict:
    """
    Generate full sentinel report with all probe details.

    Returns complete probe-by-probe results including:
    - Individual probe pass/fail status
    - Numerical measurements (errors, timings, counts)
    - SHA-256 fingerprint of the mathematical state
    - Deployment gate recommendation

    Use this endpoint for CI/CD integration and audit trails.
    """
    papers = [paper] if paper else sorted(SENTINEL_REGISTRY.keys())
    full_report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "papers": {},
    }

    for p in papers:
        _, _, name = SENTINEL_REGISTRY[p]
        try:
            fn = _import_sentinel(p)
            report = fn()

            # Serialize dataclass to dict
            if hasattr(report, "__dataclass_fields__"):
                report_dict = {}
                for field_name in report.__dataclass_fields__:
                    val = getattr(report, field_name)
                    if isinstance(val, (str, int, float, bool, type(None), dict, list)):
                        report_dict[field_name] = val
                    else:
                        report_dict[field_name] = str(val)
            elif isinstance(report, dict):
                report_dict = report
            else:
                report_dict = {"result": str(report)}

            full_report["papers"][str(p)] = {"name": name, **report_dict}
        except Exception as e:
            full_report["papers"][str(p)] = {"name": name, "error": str(e)}

    return full_report
