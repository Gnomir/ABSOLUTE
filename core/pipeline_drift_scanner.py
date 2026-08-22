"""
Client-facing pipeline drift scanner -- the "Pipeline Drift & Contract
Audit" service (2026-08-22 roadmap: A.B.S.O.L.U.T.E. as a pre-compliance
dry-run assistant for pharma/biotech/MedTech clients).

Generalizes core/integration_contract_sentinel.py's proven field-usage
drift probe (already caught 6 real bugs across our own aqoe-* internal
integrations this session -- K-55, K-56, K-59, K-65) into a reusable
scanner that runs against an EXTERNAL CLIENT'S pipeline source code, not
just our own known aqoe-* wrappers.

Deliberately narrow, same philosophy as the internal sentinel (see that
module's own docstring): only `<variable_name>.get("field")` calls are
matched, for a caller-specified set of variable names -- a client whose
code names the AQOE response object something other than hit/item/h
(the defaults) will not be caught unless they say so. This is a
static-text scan; no client code is ever executed, imported, or
evaluated.

This is an assistive, draft-quality check, not a certification and not
a replacement for a real code review or an official regulatory audit --
see api/routes/compliance.py's endpoint docstring for the exact
disclaimer surfaced to callers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from core.integration_contract_sentinel import _NOT_A_DRIFT_FIELD, _screen_hit_field_names

_MAX_VARIABLE_NAMES = 10
_VARIABLE_NAME_PATTERN = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


@dataclass
class PipelineDriftFinding:
    field_name: str
    detail: str


@dataclass
class PipelineDriftScanResult:
    field_lookups_found: List[str] = field(default_factory=list)
    unknown_fields: List[PipelineDriftFinding] = field(default_factory=list)
    matched_fields: List[str] = field(default_factory=list)
    canonical_field_count: int = 0


class InvalidVariableName(ValueError):
    pass


def _build_pattern(variable_names: List[str]) -> re.Pattern:
    for name in variable_names:
        if not _VARIABLE_NAME_PATTERN.match(name):
            raise InvalidVariableName(
                f"'{name}' is not a valid identifier -- variable names must "
                f"match [a-zA-Z_][a-zA-Z0-9_]*"
            )
    names = "|".join(re.escape(v) for v in variable_names)
    return re.compile(
        r"\b(?:" + names + r")\.get\(\s*[\"']([a-zA-Z_][a-zA-Z0-9_]*)[\"']"
    )


def scan_pipeline_source(
    source: str, variable_names: List[str]
) -> PipelineDriftScanResult:
    """Static-text scan of `source` for `<var>.get("field")` calls whose
    field name does not exist on the real ScreenHit response schema
    (api/routes/pharma.py) -- the same bug class already found live in
    K-55/K-56/K-59/K-65 (a silently-wrong or always-empty field read)."""
    if not variable_names:
        raise InvalidVariableName("variable_names must not be empty")
    if len(variable_names) > _MAX_VARIABLE_NAMES:
        raise InvalidVariableName(
            f"at most {_MAX_VARIABLE_NAMES} variable names are supported")

    canonical = _screen_hit_field_names()
    pattern = _build_pattern(variable_names)
    found = sorted(set(pattern.findall(source)))

    unknown: List[PipelineDriftFinding] = []
    matched: List[str] = []
    for f in found:
        if f in canonical or f in _NOT_A_DRIFT_FIELD:
            matched.append(f)
        else:
            unknown.append(PipelineDriftFinding(
                field_name=f,
                detail=(
                    f"'{f}' is not a real field on the AQOE screening-hit "
                    f"response (ScreenHit, api/routes/pharma.py). A read "
                    f"of this field will silently return None/empty for "
                    f"every real API call -- check for a typo or a "
                    f"renamed field."
                ),
            ))

    return PipelineDriftScanResult(
        field_lookups_found=found,
        unknown_fields=unknown,
        matched_fields=matched,
        canonical_field_count=len(canonical),
    )
