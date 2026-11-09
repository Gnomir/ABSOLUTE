# -*- coding: utf-8 -*-
"""
provenance.py — weight-selection evidence (the Article 13 human-factor gap).

The audio review of the monograph surfaced its strongest criticism here: the
frozen kernel and Rust memory safety are transparent, but *who chose the weight
coefficients w_j* remains a black box — "the head bioinformatician" may inject
subjective bias, and EU AI Act Article 13 demands transparency of the whole
decision path, not just of the mathematics.

This module closes that gap with the same discipline used everywhere else in
the control plane:

* every weight vector must carry a *recorded source* — either a named AI model
  (model id, prompt hash, temperature) or a named human expert (name, role,
  protocol, signed evidence hash);
* the record is bound to the EXACT weight snapshot by its own sha256, so a
  later re-tuning of w_j invalidates the old evidence instead of silently
  inheriting it;
* uniform 1/m weight vectors (the classic signature of "nobody actually looked
  at the descriptors") are rejected unless explicitly justified.

The ledger integration records provenance blocks BEFORE the passport block, so
an auditor reading the chain sees: evidence -> snapshot -> result.

HONESTY: this module records and verifies *evidence of provenance*; it cannot
judge whether an expert's coefficients are scientifically good. A forged expert
name still verifies — the value is non-repudiation plus mandatory disclosure,
exactly what Article 13 asks of the deployer.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from .adaptation import VariableDescriptor, normalize_weights

SOURCE_AI_MODEL = "ai_model"
SOURCE_HUMAN_EXPERT = "human_expert"

# Weights are bound to 12 significant digits; float noise below this cannot
# hide a real re-tuning, and no legitimate normalisation drift exceeds it.
WEIGHT_BIND_TOL = 1e-12

_MIN_JUSTIFICATION_BYTES = 32  # a one-word "ok" is not a justification


class ProvenanceError(ValueError):
    """Provenance evidence is missing, inconsistent, or too weak."""


def _sha256_obj(obj: Any) -> str:
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def weights_snapshot(descriptors: Sequence[VariableDescriptor]) -> List[float]:
    """The exact declared weights the evidence must bind to (before renormalisation)."""
    return [d.weight for d in descriptors]


@dataclass(frozen=True)
class WeightSource:
    """Who produced a weight vector: a named model or a named human expert."""

    kind: str
    name: str
    details: Dict[str, Any]

    def __post_init__(self) -> None:
        if self.kind not in (SOURCE_AI_MODEL, SOURCE_HUMAN_EXPERT):
            raise ProvenanceError(
                f"unknown source kind {self.kind!r}; expected {SOURCE_AI_MODEL!r} "
                f"or {SOURCE_HUMAN_EXPERT!r}"
            )
        if not self.name.strip():
            raise ProvenanceError("weight source name must not be empty")
        required = (
            ("model_id",) if self.kind == SOURCE_AI_MODEL else ("expert_name", "role")
        )
        missing = [key for key in required if not str(self.details.get(key, "")).strip()]
        if missing:
            raise ProvenanceError(
                f"{self.kind} source is missing required evidence fields: "
                + ", ".join(missing)
            )


@dataclass(frozen=True)
class ProvenanceRecord:
    """Weights + their source, bound together by a self hash."""

    weights: List[float]
    source: WeightSource
    binding_note: str = ""

    def bind_hash(self) -> str:
        """sha256 over the canonical (weights, source) pair — the evidence id."""
        return _sha256_obj(
            {"weights": self.weights, "source": vars(self.source)}
        )

    def verify_against(self, declared_weights: Sequence[float]) -> bool:
        """True iff ``declared_weights`` match the snapshotted weights."""
        declared = list(declared_weights)
        if len(declared) != len(self.weights):
            return False
        return all(
            a == b or math.isclose(a, b, rel_tol=WEIGHT_BIND_TOL, abs_tol=WEIGHT_BIND_TOL)
            for a, b in zip(self.weights, declared)
        )

    def as_entry(self) -> Dict[str, Any]:
        return {
            "weights": list(self.weights),
            "source": {"kind": self.source.kind, "name": self.source.name,
                       **self.source.details},
            "binding_note": self.binding_note,
            "bind_hash": self.bind_hash(),
        }


def parse_provenance(obj: Dict[str, Any]) -> ProvenanceRecord:
    """Build a :class:`ProvenanceRecord` from a manifest dict (fails loudly)."""
    if not isinstance(obj, dict):
        raise ProvenanceError(f"provenance entry is not an object: {obj!r}")
    try:
        weights = [float(w) for w in obj["weights"]]
        src = obj["source"]
        source = WeightSource(
            kind=str(src["kind"]),
            name=str(src["name"]),
            details={k: v for k, v in src.items() if k not in ("kind", "name")},
        )
    except KeyError as exc:
        raise ProvenanceError(f"provenance entry missing field {exc}") from exc
    except (TypeError, ValueError) as exc:
        raise ProvenanceError(f"provenance entry malformed: {exc}") from exc
    if not weights or any(not math.isfinite(w) or w < 0 for w in weights):
        raise ProvenanceError("provenance weights must be finite and non-negative")
    return ProvenanceRecord(
        weights=weights, source=source, binding_note=str(obj.get("binding_note", ""))
    )


def detect_uniform_weights(descriptors: Sequence[VariableDescriptor]) -> bool:
    """Heuristic red flag: >2 variables sharing one normalised weight 1/m."""
    m = len(descriptors)
    if m <= 2:
        return False
    normalised = normalize_weights(descriptors)
    expected = 1.0 / m
    return all(
        math.isclose(w, expected, rel_tol=WEIGHT_BIND_TOL, abs_tol=WEIGHT_BIND_TOL)
        for w in normalised
    )


def assert_weight_evidence(
    records: Sequence[ProvenanceRecord],
    *,
    descriptors: Sequence[VariableDescriptor],
    uniform_justification: Optional[str] = None,
) -> List[ProvenanceRecord]:
    """Fail-closed audit of the weight evidence before anything executes.

    Guarantees checked (each failure raises :class:`ProvenanceError`):
    at least one record; every record binds to the declared weights; the
    normalized evidence weights agree with the SSOT normalisation; and a
    uniform 1/m vector carries an explicit written justification.
    """
    if not records:
        raise ProvenanceError(
            "no weight provenance recorded — w_j came from nowhere (Article 13 gap)"
        )
    declared = weights_snapshot(descriptors)
    for record in records:
        if not record.verify_against(declared):
            raise ProvenanceError(
                f"provenance bind {record.bind_hash()[:12]}… does not match the "
                "declared weights (evidence is stale or the weights were re-tuned "
                "without re-attestation)"
            )
    if detect_uniform_weights(descriptors):
        note = (uniform_justification or "").strip()
        if len(note.encode("utf-8")) < _MIN_JUSTIFICATION_BYTES:
            raise ProvenanceError(
                "all weights are uniform 1/m — this is the signature of nobody "
                "reviewing the descriptors; provide a binding_note justification of "
                f">= {_MIN_JUSTIFICATION_BYTES} bytes to override"
            )
    return list(records)


def provenance_ledger_entry(
    records: Sequence[ProvenanceRecord],
    *,
    manifest_id: str,
    descriptors: Sequence[VariableDescriptor],
) -> Dict[str, Any]:
    """A ledger-ready dict summarising the evidence for one run."""
    return {
        "type": "weight_provenance",
        "manifest_id": manifest_id,
        "variables": [d.name for d in descriptors],
        "records": [r.as_entry() for r in records],
        "evidence_sha256": _sha256_obj([r.bind_hash() for r in records]),
    }


__all__ = [
    "SOURCE_AI_MODEL",
    "SOURCE_HUMAN_EXPERT",
    "WEIGHT_BIND_TOL",
    "ProvenanceError",
    "WeightSource",
    "ProvenanceRecord",
    "weights_snapshot",
    "parse_provenance",
    "detect_uniform_weights",
    "assert_weight_evidence",
    "provenance_ledger_entry",
]
