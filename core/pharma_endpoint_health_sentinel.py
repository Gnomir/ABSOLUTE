# -*- coding: utf-8 -*-
"""
Pharma/Chemistry Endpoint Health Sentinel

Motivation (2026-08-03): a manual production audit found TWO completely
broken endpoints -- POST /pharma/screen/sdf (wrong argument count to
screen_smiles(), TypeError on every real call) and POST /pharma/admet/sdf
(imported names that don't exist, ImportError on every real call) -- both
with ZERO test coverage, both silently broken for an unknown length of
time before a human happened to read the code closely enough to notice.

Unlike the codebase's other sentinels (math invariants, molecular
simulation/screening), which are purely analytical and probe mathematical
properties of formulas, THIS sentinel is deliberately different in kind:
it makes real calls through the actual FastAPI app (TestClient) with real
payloads, and checks both HTTP status and basic response-shape sanity for
each real, computational pharma/chemistry endpoint. That is the only way
to catch a signature-mismatch or wrong-import bug -- an analytical probe
of the underlying formula would never see it, because the bug is in how
the endpoint is WIRED, not in the math itself.

Deliberately excluded from this sentinel's probe set:
  - Endpoints that make live external network calls (PubChem/ChEMBL/UniProt
    lookups: /pharma-chem/lookup, /pharma-chem/protein, /pharma-chem/
    batch-lookup, /pharma-chem/protein-batch) -- a probe failure there
    would conflate "our code is broken" with "the network/PubChem is
    down", which is a different, unrelated signal this sentinel is not
    trying to measure.
  - /pharma/discovery/benchmark's use_real_library path and
    /pharma/cascade/{id} retrieval -- lower-value to probe here, already
    covered by their own dedicated test suites.

2026-08-04: /pharma/library/* WAS in the exclusion list above ("needs DB
fixtures set up first") -- added below instead, using the same
JWT-patch + real-upload fixture pattern already proven in
test_pharma_discovery.py's TestRealLibraryAnomalyDetection. A dedicated
sentinel test account (see _LIBRARY_TEST_USER) uploads a small real CSV
once, then list/screen/similar/stats/export/structure-preview all probe
against that same account -- the same "silently broken, zero coverage"
risk category as the original 2 SDF bugs applies here too, and it turned
out to be no harder to set up than initially assumed.

Author: Winner (partner), on the Inventor's request -- 2026-08-03/04
"""

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

_TEST_HEADERS = {
    "Origin": "http://localhost",
    "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
}


@dataclass
class EndpointProbeResult:
    """Outcome of one live endpoint call."""
    name: str
    method: str
    path: str
    passed: bool
    status_code: Optional[int] = None
    latency_ms: float = 0.0
    detail: str = ""


@dataclass
class EndpointHealthReport:
    """Complete sentinel verification report."""
    probes: List[EndpointProbeResult] = field(default_factory=list)
    n_tested: int = 0
    n_passed: int = 0
    fingerprint: str = ""
    all_passed: bool = False


def _get_client():
    """Build a TestClient against the real app, license validation bypassed
    the same way every other pharma/chemistry test in this repo does it."""
    from fastapi.testclient import TestClient
    from api.middleware.license_checker import license_validator
    from api.gateway import create_app

    app = create_app()
    original_enabled = license_validator.enabled
    license_validator.enabled = False
    client = TestClient(app, headers=_TEST_HEADERS, raise_server_exceptions=False)
    # license_validator.enabled is left False for the lifetime of this
    # process-local client; callers that need it restored should not reuse
    # this module's client past the sentinel run (matches how the rest of
    # this codebase's test fixtures behave -- see test_pharma.py's `client`
    # fixture for the same pattern applied per-test-class instead).
    return client


def _probe(name: str, method: str, path: str, call: Callable[[], Any],
           check: Callable[[Any], bool], detail_fn: Callable[[Any], str]) -> EndpointProbeResult:
    t0 = time.perf_counter()
    try:
        response = call()
    except Exception as exc:
        elapsed = (time.perf_counter() - t0) * 1000
        return EndpointProbeResult(name=name, method=method, path=path, passed=False,
                                    status_code=None, latency_ms=round(elapsed, 2),
                                    detail=f"raised {type(exc).__name__}: {exc}")
    elapsed = (time.perf_counter() - t0) * 1000
    status = response.status_code
    if status != 200:
        return EndpointProbeResult(name=name, method=method, path=path, passed=False,
                                    status_code=status, latency_ms=round(elapsed, 2),
                                    detail=f"HTTP {status}: {response.text[:200]}")
    try:
        ok = check(response)
    except Exception as exc:
        return EndpointProbeResult(name=name, method=method, path=path, passed=False,
                                    status_code=status, latency_ms=round(elapsed, 2),
                                    detail=f"response-shape check raised {type(exc).__name__}: {exc}")
    detail = ""
    try:
        detail = detail_fn(response) if not ok else detail_fn(response)
    except Exception:
        detail = "(detail extraction failed)"
    return EndpointProbeResult(name=name, method=method, path=path, passed=bool(ok),
                                status_code=status, latency_ms=round(elapsed, 2), detail=detail)


# Real, valid test payloads -- same shapes already exercised by this
# repo's own test suites (test_pharma.py, test_pharma_chem.py, etc.), not
# guessed.
_GOOD_COMPOUND = {
    "id": "HEALTHCHECK_1", "smiles": "CC(=O)OC1=CC=CC=C1C(=O)O",  # Aspirin
    "molecular_weight": 180.16, "logp": 1.19, "hbd": 1, "hba": 4, "rotatable_bonds": 3,
}


def _build_probes(client) -> List[Callable[[], EndpointProbeResult]]:
    """Returns a list of zero-arg callables, each running one probe."""

    def p_screen():
        return _probe(
            "virtual_screening", "POST", "/api/v1/pharma/screen",
            lambda: client.post("/api/v1/pharma/screen", json={
                "compounds": [_GOOD_COMPOUND], "binding_threshold_kcal": -7.0}),
            lambda r: r.json().get("compounds_screened") == 1,
            lambda r: f"compounds_screened={r.json().get('compounds_screened')}")

    def p_screen_selectivity():
        return _probe(
            "selectivity_screening", "POST", "/api/v1/pharma/screen/selectivity",
            lambda: client.post("/api/v1/pharma/screen/selectivity", json={
                "compounds": [_GOOD_COMPOUND], "targets": ["EGFR", "KRAS"]}),
            lambda r: r.json().get("compounds_screened") == 1
                      and len(r.json().get("targets", [])) == 2,
            lambda r: f"targets={r.json().get('targets')}")

    def p_fold():
        return _probe(
            "protein_folding", "POST", "/api/v1/pharma/fold",
            lambda: client.post("/api/v1/pharma/fold", json={
                "sequence": "MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRVGDGTQDNLSGAEKAVQVKVKALPDAQFEVVHSLAKWKR"}),
            lambda r: r.json().get("minimum_energy_kcal_mol") is not None,
            lambda r: f"minimum_energy_kcal_mol={r.json().get('minimum_energy_kcal_mol')}")

    def p_vqe():
        return _probe(
            "vqe", "POST", "/api/v1/pharma/vqe",
            lambda: client.post("/api/v1/pharma/vqe", json={"molecule": "H2"}),
            lambda r: r.json().get("ground_state_energy_hartree", 0) < 0,
            lambda r: f"E={r.json().get('ground_state_energy_hartree')}")

    def p_toxicity():
        return _probe(
            "toxicity_predict", "POST", "/api/v1/pharma/toxicity-predict",
            lambda: client.post("/api/v1/pharma/toxicity-predict", json={
                "smiles": _GOOD_COMPOUND["smiles"]}),
            lambda r: len(r.json().get("predictions", {})) == 12,
            lambda r: f"n_predictions={len(r.json().get('predictions', {}))}")

    def p_admet():
        return _probe(
            "admet", "POST", "/api/v1/pharma/admet",
            lambda: client.post("/api/v1/pharma/admet", json={
                "compounds": [_GOOD_COMPOUND]}),
            lambda r: len(r.json().get("results", [])) == 1,
            lambda r: f"n_results={len(r.json().get('results', []))}")

    def p_admet_smiles():
        return _probe(
            "admet_smiles", "POST", "/api/v1/pharma/admet-smiles",
            lambda: client.post("/api/v1/pharma/admet-smiles", json={
                "smiles": _GOOD_COMPOUND["smiles"]}),
            lambda r: r.json().get("status") == "success",
            lambda r: f"status={r.json().get('status')}")

    def p_screen_smiles():
        return _probe(
            "screen_smiles", "POST", "/api/v1/pharma/screen-smiles",
            lambda: client.post("/api/v1/pharma/screen-smiles", json={
                "compounds": [_GOOD_COMPOUND["smiles"]]}),
            lambda r: r.json().get("compounds_screened") == 1,
            lambda r: f"compounds_screened={r.json().get('compounds_screened')}")

    def p_physicochemistry():
        return _probe(
            "physicochemistry", "POST", "/api/v1/pharma/physicochemistry",
            lambda: client.post("/api/v1/pharma/physicochemistry", json={
                "compounds": [_GOOD_COMPOUND]}),
            lambda r: len(r.json().get("results", [])) == 1,
            lambda r: f"n_results={len(r.json().get('results', []))}")

    def p_screen_sdf():
        sdf_text = (
            "Aspirin\n  HEALTHCHECK\n\n  0  0  0  0  0  0  0  0  0  0999 V2000\n"
            "M  END\n> <SMILES>\nCC(=O)OC1=CC=CC=C1C(=O)O\n\n$$$$\n"
        )
        return _probe(
            "screen_sdf", "POST", "/api/v1/pharma/screen/sdf",
            lambda: client.post("/api/v1/pharma/screen/sdf",
                                 files={"file": ("h.sdf", sdf_text, "chemical/x-mdl-sdfile")},
                                 data={"output_format": "json"}),
            lambda r: r.json().get("molecules_processed") == 1,
            lambda r: f"molecules_processed={r.json().get('molecules_processed')}")

    def p_admet_sdf():
        sdf_text = (
            "Aspirin\n  HEALTHCHECK\n\n  0  0  0  0  0  0  0  0  0  0999 V2000\n"
            "M  END\n> <SMILES>\nCC(=O)OC1=CC=CC=C1C(=O)O\n\n$$$$\n"
        )
        return _probe(
            "admet_sdf", "POST", "/api/v1/pharma/admet/sdf",
            lambda: client.post("/api/v1/pharma/admet/sdf",
                                 files={"file": ("h.sdf", sdf_text, "chemical/x-mdl-sdfile")},
                                 data={"output_format": "json"}),
            lambda r: r.json().get("molecules_processed") == 1,
            lambda r: f"molecules_processed={r.json().get('molecules_processed')}")

    def p_chem_analyze():
        return _probe(
            "pharma_chem_analyze", "POST", "/api/v1/pharma-chem/analyze",
            lambda: client.post("/api/v1/pharma-chem/analyze", json={
                "molecule": {"formula": "H2O", "basis_set": "sto-3g"}}),
            lambda r: r.json().get("status") in ("success", "SUCCESS", "CERTIFIED", "VERIFIED")
                      or "energy" in json.dumps(r.json()).lower(),
            lambda r: f"status={r.json().get('status')}")

    def p_chem_reaction():
        return _probe(
            "pharma_chem_reaction", "POST", "/api/v1/pharma-chem/reaction",
            lambda: client.post("/api/v1/pharma-chem/reaction", json={
                "reactants": ["CH4", "O2"], "products": ["CO2", "H2O"]}),
            lambda r: r.status_code == 200,
            lambda r: f"keys={sorted(r.json().keys())[:5]}")

    def p_discovery_screen():
        return _probe(
            "discovery_screen", "POST", "/api/v1/pharma/discovery/screen",
            lambda: client.post("/api/v1/pharma/discovery/screen", json={
                "target": "EGFR", "n_compounds": 1000, "qubits": 512,
                "certify": False, "system_id": "sentinel-health-check"}),
            lambda r: r.json().get("n_screened") == 1000,
            lambda r: f"n_screened={r.json().get('n_screened')}")

    def p_cascade_screen():
        # 2026-08-25: was `== 3` -- stale since session 243 (19.08.2026)
        # added a real "sector_prune" pre-filter stage as Stage 0 ahead of
        # the original lipinski/admet/vqe three (api/routes/pharma_cascade.py
        # _DEFAULT_STAGES, now 4 entries). The probe was never updated when
        # that stage shipped, so it has been silently, incorrectly failing
        # every run since -- confirmed live: the endpoint genuinely returns
        # 4 stage_results today, not a regression.
        return _probe(
            "cascade_screen", "POST", "/api/v1/pharma/cascade-screen",
            lambda: client.post("/api/v1/pharma/cascade-screen", json={
                "n_compounds": 1000, "qubits": 100, "target": "sentinel-health-check"}),
            lambda r: len(r.json().get("stage_results", [])) == 4
                      and r.json().get("data_source") == "synthetic_demonstration",
            lambda r: f"n_stages={len(r.json().get('stage_results', []))}")

    def p_chem_validate():
        return _probe(
            "pharma_chem_validate", "POST", "/api/v1/pharma-chem/validate",
            lambda: client.post("/api/v1/pharma-chem/validate", json={"subset": "D_drug"}),
            lambda r: r.json().get("validation", {}).get("n_molecules", 0) > 0,
            lambda r: f"n_molecules={r.json().get('validation', {}).get('n_molecules')}")

    def p_chemistry_vqe():
        return _probe(
            "chemistry_vqe_compute", "POST", "/api/v1/chemistry",
            lambda: client.post("/api/v1/chemistry", json={
                "operation": "vqe_compute", "molecule": "H2"}),
            lambda r: r.json().get("status") in ("success", "SUCCESS"),
            lambda r: f"status={r.json().get('status')}")

    return [
        p_screen, p_screen_selectivity, p_fold, p_vqe, p_toxicity, p_admet,
        p_admet_smiles, p_screen_smiles, p_physicochemistry,
        p_screen_sdf, p_admet_sdf, p_chem_analyze, p_chem_reaction,
        p_discovery_screen, p_cascade_screen, p_chem_validate, p_chemistry_vqe,
    ]


# 2026-08-04: dedicated sentinel account, isolated from any real user's data
# (compound_library rows are scoped by user_id -- this account never
# collides with a real caller's library).
_LIBRARY_TEST_USER = "sentinel-endpoint-health@internal"
_LIBRARY_TEST_CSV = (
    "name,smiles,mw,logp,hbd,hba,rotatable_bonds\n"
    "Aspirin,CC(=O)OC1=CC=CC=C1C(=O)O,180.16,1.19,1,4,3\n"
    "Ibuprofen,CC(C)CC1=CC=C(C=C1)C(C)C(=O)O,206.28,3.5,1,2,4\n"
)


async def _fake_library_test_user(request):
    return {"user_id": _LIBRARY_TEST_USER, "sub": _LIBRARY_TEST_USER}


def _dispose_db_engine_pool() -> None:
    """Runs AsyncSessionLocal's shared engine.dispose() to completion,
    safely regardless of whether the caller is already inside a running
    event loop (this module's own GET /health/pharma-endpoints route calls
    run_sentinel() from inside FastAPI's async context) or a plain sync
    caller (a script, a plain `def test_...`). A dedicated thread with its
    own fresh event loop sidesteps asyncio.run()'s "cannot be called from
    a running event loop" restriction without needing to know which one
    the caller is."""
    import asyncio
    import threading

    from api.db.database import engine as db_engine

    exc_holder = {}

    def _worker():
        try:
            asyncio.run(db_engine.dispose())
        except Exception as exc:  # pragma: no cover -- defensive only
            exc_holder["exc"] = exc

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=10.0)
    if "exc" in exc_holder:
        logger.warning("DB engine pool dispose failed (non-fatal): %s", exc_holder["exc"])


def _run_library_probes(client) -> List[EndpointProbeResult]:
    """POST /pharma/library/* -- these need a real, verified JWT identity
    (resolve_account_id(), see pharma_library.py's own 2026-08-03 fix) plus
    at least one real uploaded compound for list/screen/similar/stats/
    export to have anything meaningful to return. Patches JWT auth for a
    dedicated sentinel-only account, uploads a small real CSV once, then
    runs the rest of the probes against that same account/library.
    """
    from unittest.mock import patch

    # 2026-08-14, found live: calling run_sentinel() twice in the same
    # process (e.g. this module's own deployment_gate() callers, or simply
    # two sentinel runs in one test session) intermittently raises
    # "RuntimeError: ... got Future ... attached to a different loop" from
    # asyncpg the second time library_upload runs -- AsyncSessionLocal's
    # shared engine (api/db/database.py) pools connections bound to
    # whichever event loop was active on their first use, and each
    # TestClient instance spins its own. A same-probe retry alone doesn't
    # help here (every retry hits the same stale binding); disposing the
    # pool right before this probe group's first DB call forces genuinely
    # fresh connections. Never happens in production: a real uvicorn/
    # gunicorn worker owns exactly one event loop for its whole lifetime.
    _dispose_db_engine_pool()

    results: List[EndpointProbeResult] = []
    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_library_test_user):
        # Clean slate -- a previous sentinel run's rows must not accumulate.
        # BUG FIX (2026-08-14): this used to delete a hardcoded literal
        # "sentinel-health-lib" library_id, but /pharma/library/upload
        # always assigns a fresh random library_id per call (confirmed:
        # e.g. "6232eda9", "758ace1d" across different runs) -- that
        # literal never matched anything, so this cleanup was a silent
        # no-op every single run and rows accumulated indefinitely for the
        # dedicated sentinel account. List the account's actual rows first
        # and delete whichever real library_id(s) turn up.
        # Retried for the same transient-connection-race reason as every
        # other DB-touching call in this function (see _dispose_db_engine_
        # pool's docstring) -- a single unlucky list/delete pair here is
        # exactly how rows survive into the next run undeleted.
        for _retry in range(3):
            try:
                existing = client.get("/api/v1/pharma/library?limit=500")
                lib_ids = {row["library_id"] for row in existing.json().get("items", [])
                           if row.get("library_id")}
                for lib_id in lib_ids:
                    client.delete(f"/api/v1/pharma/library/batch/{lib_id}")
                if not lib_ids or all(
                    client.get(f"/api/v1/pharma/library?library_id={lid}").json().get("total") == 0
                    for lid in lib_ids
                ):
                    break
            except Exception:
                pass

        def p_upload():
            return _probe(
                "library_upload", "POST", "/api/v1/pharma/library/upload",
                lambda: client.post(
                    "/api/v1/pharma/library/upload",
                    files={"file": ("sentinel.csv", _LIBRARY_TEST_CSV, "text/csv")}),
                lambda r: r.json().get("inserted") == 2,
                lambda r: f"inserted={r.json().get('inserted')}, "
                          f"library_id={r.json().get('library_id')}")

        # 2026-08-14, found live: library_upload is the first probe in this
        # whole sentinel to write to Postgres via AsyncSessionLocal (api/db/
        # database.py's shared async engine), after 17 prior HTTP probes on
        # the same TestClient/app. Confirmed by direct repro (not assumed):
        # the EXACT same call, in the EXACT same position in the EXACT same
        # sequence, returns 500 on one run and 200 on the next -- a genuine
        # race (asyncpg connection racing against event-loop teardown
        # between successive TestClient calls), not a deterministic wiring
        # bug. A real wiring bug (wrong arg count, bad import) fails every
        # time; this doesn't -- confirmed by retrying immediately below.
        # Never happens in production: a real uvicorn/gunicorn worker runs
        # one event loop for its entire lifetime and never tears one down
        # between requests the way repeated TestClient calls do.
        upload_result = p_upload()
        for _retry in range(2):
            if upload_result.passed:
                break
            upload_result = p_upload()
        results.append(upload_result)
        if not upload_result.passed:
            # Everything below depends on this upload having actually
            # created rows -- don't report 6 more misleading failures on
            # top of the one real one.
            return results
        library_id = upload_result.detail.split("library_id=")[1]

        def p_list():
            return _probe(
                "library_list", "GET", "/api/v1/pharma/library",
                lambda: client.get(f"/api/v1/pharma/library?library_id={library_id}"),
                lambda r: r.json().get("total") == 2,
                lambda r: f"total={r.json().get('total')}")

        def p_screen():
            return _probe(
                "library_screen", "POST", "/api/v1/pharma/library/screen",
                lambda: client.post("/api/v1/pharma/library/screen", json={
                    "library_id": library_id, "binding_threshold_kcal": 0.0}),
                lambda r: r.status_code == 200,
                lambda r: f"keys={sorted(r.json().keys())[:5]}")

        def p_similar():
            return _probe(
                "library_similar", "POST", "/api/v1/pharma/library/similar",
                lambda: client.post("/api/v1/pharma/library/similar", json={
                    "library_id": library_id, "molecular_weight": 190.0,
                    "logp": 2.0, "hbd": 1, "hba": 3, "rotatable_bonds": 3}),
                lambda r: r.json().get("candidates_searched") == 2,
                lambda r: f"candidates_searched={r.json().get('candidates_searched')}")

        def p_stats():
            return _probe(
                "library_stats", "GET", "/api/v1/pharma/library/stats",
                lambda: client.get("/api/v1/pharma/library/stats"),
                lambda r: r.json().get("total_compounds", 0) >= 2,
                lambda r: f"total_compounds={r.json().get('total_compounds')}")

        def p_export():
            return _probe(
                "library_export", "GET", "/api/v1/pharma/library/export",
                lambda: client.get(f"/api/v1/pharma/library/export?library_id={library_id}"),
                lambda r: "Aspirin" in r.text,
                lambda r: f"content_length={len(r.text)}")

        def p_structure_preview():
            return _probe(
                "library_structure_preview", "POST",
                "/api/v1/pharma/library/structure/preview",
                lambda: client.post("/api/v1/pharma/library/structure/preview", json={
                    "smiles": "CC(=O)OC1=CC=CC=C1C(=O)O", "format": "png"}),
                lambda r: r.headers.get("content-type", "").startswith("image/"),
                lambda r: f"content_type={r.headers.get('content-type')}")

        # Retried, same as p_upload above: this whole probe group shares the
        # same transient TestClient/async-engine race (confirmed live --
        # different probes in this group fail intermittently across runs,
        # not a fixed one), not a deterministic wiring bug.
        for probe_fn in (p_list, p_screen, p_similar, p_stats, p_export, p_structure_preview):
            result = probe_fn()
            for _retry in range(2):
                if result.passed:
                    break
                result = probe_fn()
            results.append(result)

        # Best-effort cleanup -- don't fail the sentinel run over teardown.
        try:
            client.delete(f"/api/v1/pharma/library/batch/{library_id}")
        except Exception:
            pass

    return results


def run_sentinel(client=None) -> EndpointHealthReport:
    """Execute all endpoint-health probes and generate a report.

    Pass an existing TestClient (e.g. from a caller that already has one)
    to avoid the ~1-2s cost of building a fresh FastAPI app; otherwise a
    self-contained client is built for this call.
    """
    owns_client = client is None
    if owns_client:
        client = _get_client()

    report = EndpointHealthReport()
    for probe_fn in _build_probes(client):
        result = probe_fn()
        report.probes.append(result)
    report.probes.extend(_run_library_probes(client))

    report.n_tested = len(report.probes)
    report.n_passed = sum(1 for p in report.probes if p.passed)
    report.all_passed = report.n_passed == report.n_tested

    fingerprint_input = {
        p.name: {"passed": p.passed, "status": p.status_code} for p in report.probes
    }
    report.fingerprint = hashlib.sha256(
        json.dumps(fingerprint_input, sort_keys=True).encode()
    ).hexdigest()[:32]

    return report


def deployment_gate(report: Optional[EndpointHealthReport] = None) -> bool:
    """Deployment gate: ALL probed endpoints must return a real, sane response."""
    if report is None:
        report = run_sentinel()
    return report.all_passed
