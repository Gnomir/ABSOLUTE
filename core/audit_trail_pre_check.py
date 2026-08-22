"""
ALCOA+ Audit Trail Pre-Check -- Etap 6.6, Tier 2's third item
(docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md).

Real regulation text confirmed via law.cornell.edu (21 CFR 11.10) before
writing any code -- the same discipline already used for the Article
10/14 checklists (Etap 6.2/6.3) and the Annex IV/VII distinction earlier
in this initiative. The operative clause is 11.10(e):

    "Use of secure, computer-generated, time-stamped audit trails to
    independently record the date and time of operator entries and
    actions that create, modify, or delete electronic records. Record
    changes shall not obscure previously recorded information. Such
    audit trail documentation shall be retained for a period at least
    as long as that required for the subject electronic records and
    shall be available for agency review and copying."

This module checks ONLY what a sample of a client's own log-record
FORMAT can honestly reveal via structural key-pattern matching -- never
semantic analysis, never real production logs (the client submits a
representative SAMPLE, not their actual audit trail). It maps to 4 of
11.10(e)'s markers:

1. Attributable  -- is there a field identifying WHO acted?
2. Contemporaneous -- is there a timestamp field?
3. What happened -- is there a field describing the action/event?
4. Append-only / non-destructive change signal -- are there structural
   hints (old/new value pairs, a monotonic sequence id, a checksum/
   immutability marker) that changes are recorded rather than
   overwritten?

Same static-scan architecture as core/pipeline_drift_scanner.py (K-69):
no code execution, no file parsing beyond the JSON the client already
sent, pattern-matching only. This does NOT and CANNOT check 11.10(e)'s
"secure" and "independently record" requirements (those are properties
of the real system, not of a sample), nor 11.10's other subsections
((a) validation, (d) access limiting, (g) authority checks, etc.) --
those require procedural/system-level review, not log-format
inspection.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

_MAX_RECORDS = 1_000

# Patterns are matched as whole tokens (see _tokenize), not raw substrings.
# Deliberately excludes single generic words that collide with common,
# unrelated fields on real-world logs -- e.g. bare "user" would match
# "user_agent" (an HTTP header, not an attribution field), bare "hash"
# would match "password_hash" (a credential, not a change-tracking
# signal), bare "event" would match "event_id" (an opaque identifier,
# not a description of what happened). Confirmed empirically: a
# realistic {"password_hash", "user_agent", "event_id"} record
# previously scored 3/4 markers "found" despite having nothing to do
# with audit-trail attribution or change tracking. Same "narrow to
# avoid false positives, accept some false negatives" principle as
# core/pipeline_drift_scanner.py (K-69).
_MARKER_KEY_PATTERNS: Dict[str, List[str]] = {
    "attributable": [
        "user_id", "username", "operator", "performed_by",
        "actor", "employee_id", "actor_id", "created_by", "modified_by",
    ],
    "contemporaneous_timestamp": [
        "timestamp", "created_at", "logged_at", "event_time",
        "occurred_at", "date_time", "datetime", "recorded_at",
    ],
    "action_recorded": [
        "action", "event_type", "operation", "activity",
    ],
    "append_only_signal": [
        "old_value", "previous_value", "new_value", "sequence_id",
        "log_id", "entry_id", "revision", "checksum", "immutable",
    ],
}

_MARKER_ARTICLE_NOTE = {
    "attributable": "11.10(e): audit trail must record WHO performed the action.",
    "contemporaneous_timestamp": "11.10(e): audit trail must be time-stamped.",
    "action_recorded": "11.10(e): audit trail must record WHAT action was taken (create/modify/delete).",
    "append_only_signal": (
        "11.10(e): 'Record changes shall not obscure previously recorded "
        "information' -- these are structural HINTS of non-destructive "
        "change tracking (e.g. an old/new value pair, a monotonic "
        "sequence id, a checksum), not proof of append-only storage."
    ),
}


class NoRecordsSubmitted(ValueError):
    pass


class TooManyRecords(ValueError):
    pass


@dataclass
class MarkerResult:
    found: bool
    matched_keys: List[str]
    note: str


@dataclass
class AuditTrailPreCheckResult:
    n_records_analyzed: int
    markers: Dict[str, MarkerResult]
    schema_consistent: bool
    inconsistent_record_indices: List[int]
    all_keys_observed: List[str]


def _tokenize(key: str) -> List[str]:
    """Split snake_case/kebab-case/camelCase/whitespace-separated key
    names into lowercase word tokens, so pattern matching operates on
    whole words -- not raw substrings. Prevents e.g. the pattern
    "action" from matching inside "transaction_id" (a field about a
    financial/pharma transaction, unrelated to logging what action was
    taken)."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key)
    return [t.lower() for t in re.split(r"[^A-Za-z0-9]+", spaced) if t]


def _pattern_tokens(pattern: str) -> List[str]:
    return [t.lower() for t in re.split(r"[^A-Za-z0-9]+", pattern) if t]


def _matches_any_pattern(key: str, patterns: List[str]) -> bool:
    key_tokens = _tokenize(key)
    for pattern in patterns:
        p_tokens = _pattern_tokens(pattern)
        n = len(p_tokens)
        if any(key_tokens[i:i + n] == p_tokens for i in range(len(key_tokens) - n + 1)):
            return True
    return False


def check_audit_trail_markers(sample_records: List[Dict[str, Any]]) -> AuditTrailPreCheckResult:
    if not sample_records:
        raise NoRecordsSubmitted("At least 1 sample log record is required")
    if len(sample_records) > _MAX_RECORDS:
        raise TooManyRecords(
            f"{len(sample_records)} records submitted, max {_MAX_RECORDS} per check")

    per_record_keys: List[List[str]] = [list(r.keys()) for r in sample_records]
    all_keys = sorted({k for keys in per_record_keys for k in keys})

    markers: Dict[str, MarkerResult] = {}
    for marker_name, patterns in _MARKER_KEY_PATTERNS.items():
        matched = [
            k for k in all_keys
            if _matches_any_pattern(k, patterns)
        ]
        markers[marker_name] = MarkerResult(
            found=bool(matched),
            matched_keys=matched,
            note=_MARKER_ARTICLE_NOTE[marker_name],
        )

    first_key_set = set(per_record_keys[0])
    inconsistent_indices = [
        i for i, keys in enumerate(per_record_keys)
        if set(keys) != first_key_set
    ]

    return AuditTrailPreCheckResult(
        n_records_analyzed=len(sample_records),
        markers=markers,
        schema_consistent=not inconsistent_indices,
        inconsistent_record_indices=inconsistent_indices,
        all_keys_observed=all_keys,
    )
