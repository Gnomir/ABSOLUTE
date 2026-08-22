"""
Integration Contract Sentinel — catches client-integration-contract drift.

Root cause this exists to make structurally detectable, not just
one-time-fixable: dozens of parallel client surfaces (aqoe-* SDKs,
Nextflow/Snakemake/Galaxy/KNIME wrappers, the OpenAPI spec, the Postman
collection) each hand-maintain their own idea of what the real API
returns. Nothing previously signalled when that idea drifted from the
truth -- the only detection mechanism was a manual, one-off audit
(K-35..K-57 in audit/findings/K.md; D-01..D-05 in audit/findings/D.md).

Two probe categories, matching the established core/*_sentinel.py
convention (_probe_*() functions -> *Report dataclass -> run_sentinel()) --
see core/pharma_endpoint_health_sentinel.py and
core/pharma_formula_invariant_sentinel.py for the sibling modules this one
follows:

1. OpenAPI spec drift: every path documented in aqoe-openapi/openapi.yaml
   must exist, as an exact string (prefix included), in the live FastAPI
   app's own app.openapi() schema. Live-confirmed while building this
   sentinel: openapi.yaml documents `/synergy/certified-nas` (no prefix);
   the real, live path is `/api/v1/synergy/certified-nas` -- a more
   precise variant of the already-known D-04 finding (7 /synergy/*
   endpoints "missing"; this one is present but wrong, which is worse for
   a codegen client, since it looks valid until called).

2. Client wrapper field-usage drift: known Python-based aqoe-* client
   wrappers that read screening-hit fields via `hit.get("field_name")` /
   `item.get("field_name")` must only reference field names that actually
   exist on ScreenHit (api/routes/pharma.py) -- the exact bug class
   K-55 (aqoe-galaxy) and K-56 (aqoe-nextflow) turned out to be.

3. Hardcoded API path literal drift: known request-building call sites
   in non-Python or unusually-shaped client sources have their target
   path checked against the live OpenAPI schema, the same way probe #1
   checks documented paths. This is deliberately a *different* probe
   from #1: #1 only sees paths that made it into openapi.yaml; this one
   catches a hardcoded path string wrong at the call site regardless of
   whether that endpoint is documented at all -- the exact bug class
   K-60 (aqoe-mathematica/Kernel/AQOE.m: `/api/v1/health` doesn't exist,
   `/developer/credits` never existed) and K-63
   (aqoe-labview/aqoe_labview_bridge.py: same `/api/v1/health` bug, a
   different file, same root cause) turned out to be. Wolfram Language
   has no AST parser available in this environment, so this is lexical
   (regex) scanning of a small, curated set of known request-building
   function-call shapes per source -- narrow by design, same trade-off
   probe #2 already makes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Set

_REPO_ROOT = Path(__file__).parent.parent


@dataclass
class ContractProbeResult:
    """Outcome of one contract-drift probe."""
    name: str
    passed: bool
    detail: str = ""


@dataclass
class IntegrationContractReport:
    """Complete sentinel verification report."""
    probes: List[ContractProbeResult] = field(default_factory=list)
    n_tested: int = 0
    n_passed: int = 0
    all_passed: bool = False


# ── 1. OpenAPI spec drift ───────────────────────────────────────────────

def _load_live_openapi_paths() -> Set[str]:
    from api.gateway import app
    return set(app.openapi()["paths"].keys())


def _load_documented_openapi_paths(yaml_path: Optional[Path] = None) -> Set[str]:
    import yaml
    path = yaml_path or (_REPO_ROOT / "aqoe-openapi" / "openapi.yaml")
    with open(path, encoding="utf-8") as f:
        spec = yaml.safe_load(f)
    return set((spec.get("paths") or {}).keys())


def _probe_openapi_spec_matches_live_routes() -> ContractProbeResult:
    """Every path documented in aqoe-openapi/openapi.yaml must be a real,
    live route (exact string match, prefix included) -- not merely
    "similar". A documented path that no longer resolves (renamed,
    re-prefixed, removed) silently breaks any codegen client that trusts
    the spec (audit/findings/D.md D-04's original concern: "будь-який
    client-generator що читає openapi.yaml не знає про certified
    pipeline")."""
    try:
        live = _load_live_openapi_paths()
        documented = _load_documented_openapi_paths()
    except Exception as exc:
        return ContractProbeResult(
            name="openapi_spec_matches_live_routes", passed=False,
            detail=f"could not load schemas: {exc}")

    stale = sorted(documented - live)
    if stale:
        return ContractProbeResult(
            name="openapi_spec_matches_live_routes", passed=False,
            detail=f"{len(stale)} documented path(s) do not exist on the "
                   f"live app (wrong or stale): {stale}")
    return ContractProbeResult(
        name="openapi_spec_matches_live_routes", passed=True,
        detail=f"all {len(documented)} documented paths resolve on the live app")


# ── 2. Client wrapper field-usage drift ─────────────────────────────────

def _screen_hit_field_names() -> Set[str]:
    """Canonical field names for a /pharma/screen* hit. Single source of
    truth is ScreenHit (api/routes/pharma.py) -- imported lazily so this
    module loads cleanly without a full app boot."""
    from api.routes.pharma import ScreenHit
    return set(ScreenHit.model_fields.keys())


# Known Python-based aqoe-* wrappers that read screening-hit fields via
# dict .get() access. Add an entry here whenever a new wrapper is built
# against /pharma/screen* -- this list IS the coverage this sentinel
# provides; a wrapper missing from it is a wrapper this sentinel cannot
# see, exactly the blind spot that let K-55/K-56 go undetected.
_SCREEN_HIT_CONSUMERS = (
    "aqoe-galaxy/tools/aqoe_wrapper.py",
    "aqoe-nextflow/scripts/aqoe_screen.py",
    "aqoe-knime/knime_extension.py",
    "aqoe-schrodinger/aqoe_prefilter.py",
    "aqoe-jupyter/aqoe_jupyter/aqoe_magic.py",
    "aqoe-pp/AQOE_Screen.py",
    "aqoe-spotfire/aqoe_jmp.py",
    "aqoe-spotfire/aqoe_spotfire.py",
    "aqoe-chemdraw/run_aqoe_cdot.py",
    "aqoe-livedesign/run_aqoe_pipeline.py",
    "aqoe-labview/aqoe_labview_bridge.py",
    # aqoe-livedesign/aqoe_benchling.py deliberately NOT included -- its
    # "hit" there is an already-transformed CSV row from
    # run_aqoe_pipeline.py's own output (columns named aqoe_score/
    # aqoe_rank by that pipeline's own design), not a raw ScreenHit, so
    # comparing it against ScreenHit's field names would be a false
    # positive, not real drift.

    # 2026-08-22 (K-65): 7 more lab integrations, previously entirely
    # uncovered -- each has the exact same two-layer shape as
    # livedesign/benchling above: a run_aqoe_*.py entry point that calls
    # aqoe.screen() and reads the RAW hit (only real ScreenHit fields --
    # verified clean), then builds its own transformed row
    # (hit.setdefault("aqoe_score", ...) computed FROM the real
    # candidate_score) that a second, registration-layer file consumes.
    # Only the raw-hit-reading layer belongs here; the registration layer
    # is excluded per file below, for the same reason as aqoe_benchling.py.
    "aqoe-cdd/run_aqoe_cdd.py",
    "aqoe-dotmatics/run_aqoe_dotmatics.py",
    "aqoe-flare/run_aqoe_flare.py",
    "aqoe-genedata/run_aqoe_genedata.py",
    "aqoe-openbabel/run_aqoe_openbabel.py",
    "aqoe-scilligence/run_aqoe_scilligence.py",
    "aqoe-stardrop/run_aqoe_stardrop.py",
    # aqoe-cdd/aqoe_cdd.py, aqoe-dotmatics/aqoe_dotmatics.py,
    # aqoe-genedata/aqoe_genedata.py, aqoe-scilligence/aqoe_scilligence.py,
    # aqoe-stardrop/aqoe_activitybase.py deliberately NOT included -- each
    # is the registration-layer file that receives the already-transformed
    # row (with "aqoe_score" already set by its own run_aqoe_*.py above),
    # not a raw ScreenHit. aqoe-flare/aqoe_flare.py and
    # aqoe-stardrop/aqoe_stardrop.py only look up "name"/"smiles"/"id" --
    # already covered by _NOT_A_DRIFT_FIELD, no separate exclusion needed.
)

# Only matches `<hit|item|h>.get("field", ...)` -- deliberately narrow to
# avoid false positives on unrelated .get() calls in the same files (CSV
# row dicts, argparse-adjacent config dicts, HTTP body dicts, etc.), at
# the cost of missing lookups through a differently-named variable. A
# generic "preserve any other field" passthrough loop
# (`for k, v in item.items(): row[k] = v`) is the correct, intended
# pattern for forwarding fields this sentinel doesn't enumerate -- not a
# sign of drift, and not what this pattern matches.
_HIT_GET_PATTERN = re.compile(
    r"\b(?:hit|item|h)\.get\(\s*[\"']([a-zA-Z_][a-zA-Z0-9_]*)[\"']"
)

# Fields a wrapper may legitimately look up on a hit dict without them
# being real ScreenHit fields -- e.g. a client-synthesized value with a
# sensible default (rank auto-numbering when the API doesn't provide
# one), not a value silently going wrong the way the K-55/K-56 bugs did.
# Keep this list short and each entry justified; it's an escape hatch,
# not a way to make findings disappear.
_NOT_A_DRIFT_FIELD = {
    "rank",       # client-side auto-numbering fallback, not an API field
    "name",       # same pattern: hit.get("name", f"hit_{rank}") falls
                  # through to a synthesized default in every real caller
                  # (aqoe-spotfire, aqoe-chemdraw, aqoe-livedesign all use
                  # it identically) -- never silently wrong, just dead
    "inchikey",   # aqoe-chemdraw/run_aqoe_cdot.py sets this itself via its
                  # own ChemDraw enrichment step (aqoe_chemdraw.py), on a
                  # hit dict AFTER the AQOE screen -- not assumed to come
                  # from /pharma/screen-smiles at all
    "absorption", # aqoe-livedesign/run_aqoe_pipeline.py's
    "toxicity",   # _aqoe_admet_enrich() sets both itself from a separate
                  # /pharma/admet-smiles call, same pattern as inchikey above
    "stardrop_mpo_score", # aqoe-stardrop/run_aqoe_stardrop.py reads this
                  # back AFTER aqoe_stardrop.py's own enrich_hits_with_mpo()
                  # already set it (out["stardrop_mpo_score"] = mpo) on the
                  # same hit dict -- same pattern as inchikey/absorption/
                  # toxicity above, not assumed to come from
                  # /pharma/screen-smiles itself
}


def _extract_hit_field_lookups(source: str) -> Set[str]:
    return set(_HIT_GET_PATTERN.findall(source))


def _probe_client_wrapper(relpath: str, canonical_fields: Set[str]) -> ContractProbeResult:
    full_path = _REPO_ROOT / relpath
    if not full_path.is_file():
        return ContractProbeResult(
            name=f"wrapper_fields:{relpath}", passed=False,
            detail=f"expected file not found: {relpath}")

    source = full_path.read_text(encoding="utf-8")
    looked_up = _extract_hit_field_lookups(source)
    unknown = sorted(looked_up - canonical_fields - _NOT_A_DRIFT_FIELD)
    if unknown:
        return ContractProbeResult(
            name=f"wrapper_fields:{relpath}", passed=False,
            detail=f"reads field(s) not on ScreenHit: {unknown} -- same "
                   f"bug class as K-55/K-56 (audit/findings/K.md)")
    return ContractProbeResult(
        name=f"wrapper_fields:{relpath}", passed=True,
        detail=f"{len(looked_up)} field lookup(s) all match ScreenHit")


# ── 3. Hardcoded API path literal drift ─────────────────────────────────
#
# Each entry: (relpath, extractor_fn). extractor_fn(source) -> List[(path,
# is_raw)] where is_raw=True means "no /api/v1 prefix" (the endpoint is
# mounted directly on the app, e.g. /health) and is_raw=False means the
# normal, prefixed case. Keeping the extractor per-file (not one universal
# regex) mirrors probe #2's own philosophy: each client shapes its request
# calls differently, and a narrow, source-specific pattern avoids false
# positives on unrelated string literals far more than a generic "any
# quoted string starting with /" scan would.

# Wolfram Language has exactly 3 request-building functions in AQOE.m
# (aqoeGet, aqoeGetRaw, aqoePost) -- aqoeGetRaw is the deliberate /health
# escape hatch (see its own comment in AQOE.m), the other two go through
# aqoeUrl[] which prepends $AqoeEndpoint = "/api/v1".
_MMA_PATH_CALL_PATTERN = re.compile(
    r'\b(aqoeGet|aqoeGetRaw|aqoePost)\s*\[\s*"([^"]+)"'
)


def _extract_mathematica_path_calls(source: str) -> List[tuple]:
    return [
        (path, fn == "aqoeGetRaw")
        for fn, path in _MMA_PATH_CALL_PATTERN.findall(source)
    ]


# aqoe_labview_bridge.py's _request(base_url, api_key, METHOD, "path", ...)
# -- raw_path=True is the same /health escape hatch as aqoeGetRaw above
# (see _request()'s own docstring in that file).
_LABVIEW_REQUEST_CALL_PATTERN = re.compile(
    r'_request\(\s*base_url\s*,\s*api_key\s*,\s*["\'][A-Z]+["\']\s*,'
    r'\s*["\']([^"\']+)["\']([^)]*)\)'
)


def _extract_labview_path_calls(source: str) -> List[tuple]:
    out = []
    for path, rest in _LABVIEW_REQUEST_CALL_PATTERN.findall(source):
        out.append((path, bool(re.search(r"raw_path\s*=\s*True", rest))))
    return out


# relpath -> extractor. Add an entry whenever a new non-Python (or
# unusually-shaped) client is built with its own hardcoded request-path
# call sites -- same coverage-is-a-list principle as _SCREEN_HIT_CONSUMERS.
_PATH_LITERAL_CONSUMERS = {
    "aqoe-mathematica/Kernel/AQOE.m": _extract_mathematica_path_calls,
    "aqoe-labview/aqoe_labview_bridge.py": _extract_labview_path_calls,
}


def _probe_path_literals(relpath: str, extractor, live_paths: Set[str]) -> ContractProbeResult:
    full_path = _REPO_ROOT / relpath
    if not full_path.is_file():
        return ContractProbeResult(
            name=f"path_literals:{relpath}", passed=False,
            detail=f"expected file not found: {relpath}")

    source = full_path.read_text(encoding="utf-8")
    calls = extractor(source)
    bad = []
    for path, is_raw in calls:
        resolved = path if is_raw else "/api/v1" + path
        if resolved not in live_paths:
            bad.append(f'"{path}"{" (raw)" if is_raw else ""} -> {resolved}')
    if bad:
        return ContractProbeResult(
            name=f"path_literals:{relpath}", passed=False,
            detail=f"{len(bad)} call site(s) target a path that does not "
                   f"resolve on the live app: {bad} -- same bug class as "
                   f"K-60/K-63 (audit/findings/K.md)")
    return ContractProbeResult(
        name=f"path_literals:{relpath}", passed=True,
        detail=f"{len(calls)} path literal(s) all resolve on the live app")


# ── Orchestration ────────────────────────────────────────────────────────

def _build_probes() -> List[Callable[[], ContractProbeResult]]:
    probes: List[Callable[[], ContractProbeResult]] = [
        _probe_openapi_spec_matches_live_routes,
    ]
    try:
        canonical = _screen_hit_field_names()
    except Exception as exc:
        error_detail = f"could not load ScreenHit field names: {exc}"
        probes.append(lambda msg=error_detail: ContractProbeResult(
            name="wrapper_fields:setup", passed=False, detail=msg))
        return probes
    for relpath in _SCREEN_HIT_CONSUMERS:
        probes.append(lambda p=relpath: _probe_client_wrapper(p, canonical))

    try:
        live_paths = _load_live_openapi_paths()
    except Exception as exc:
        error_detail = f"could not load live schema: {exc}"
        probes.append(lambda msg=error_detail: ContractProbeResult(
            name="path_literals:setup", passed=False, detail=msg))
        return probes
    for relpath, extractor in _PATH_LITERAL_CONSUMERS.items():
        probes.append(lambda p=relpath, e=extractor: _probe_path_literals(p, e, live_paths))
    return probes


def run_sentinel() -> IntegrationContractReport:
    report = IntegrationContractReport()
    for probe_fn in _build_probes():
        report.probes.append(probe_fn())
    report.n_tested = len(report.probes)
    report.n_passed = sum(1 for p in report.probes if p.passed)
    report.all_passed = report.n_tested > 0 and report.n_tested == report.n_passed
    return report


if __name__ == "__main__":
    _report = run_sentinel()
    for _p in _report.probes:
        print(f"[{'PASS' if _p.passed else 'FAIL'}] {_p.name}: {_p.detail}")
    print(f"\n{_report.n_passed}/{_report.n_tested} passed")
    if not _report.all_passed:
        raise SystemExit(1)
