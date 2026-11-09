# -*- coding: utf-8 -*-
"""
challenge.py — Formalized decision dispute protocol (Art.14 mechanism).

The system's answer to the "rubber stamp" critique: every reviewer gets a
structured, computationally-grounded channel to DISPUTE a decision. The
counterfactual P is computed via the frozen kernel (SSOT), the dispute is
bound to the provenance source, and the Friction Gate blocks new decisions
until the dispute is resolved.

Zero-Trust position: the challenge itself is a first-class auditable record.
It enters the same hash-chain (ledger) as the decision it disputes.

Invariants preserved:
    - P2 (frozen kernel): this module READS from golden.evaluate_amplitude
      via explain(); it NEVER writes to or mutates the kernel.
    - Determinism: the same (decision_id, feature, proposed_value) always
      yields the same counterfactual P — no randomness, no side-effects.
    - Append-only: challenges go into SQLite; answers and closes update the
      status column (lifecycle), never delete history.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence

from .adaptation import VariableDescriptor, descriptors_from_manifest
from .decision_store import DecisionStore
from .explain import explain as explain_score
from .golden import GOLDEN_MAX_N

# ── Constants ───────────────────────────────────────────────────────────────
CHALLENGE_SLA_DAYS = 14
MIN_RATIONALE_BYTES = 32   # same discipline as provenance.justification
CHALLENGE_ID_PREFIX = "ch_"

# Threshold below which a counterfactual ΔP is considered noise (saturation).
# Reuses the same epsilon from the kernel regime system.
_SATURATION_EPS = 1e-15


# ── Data structures ─────────────────────────────────────────────────────────
@dataclass(frozen=True)
class CounterfactualResult:
    """Outcome of re-scoring a decision with one feature's value replaced."""

    p_original: float
    p_proposed: float
    delta_p: float
    valid: bool
    feature_name: str
    original_value: Optional[float]
    proposed_value: float

    def as_dict(self) -> Dict[str, Any]:
        note = (
            "non-monotone: increasing this feature may LOWER the score"
            if self.delta_p < 0 and self.proposed_value > (self.original_value or 0)
            else "within kernel resolution"
            if abs(self.delta_p) < _SATURATION_EPS
            else "standard directional challenge"
        )
        return {
            "p_original": round(self.p_original, 12),
            "p_proposed": round(self.p_proposed, 12),
            "delta_p": round(self.delta_p, 12),
            "valid": self.valid,
            "feature_name": self.feature_name,
            "original_value": self.original_value,
            "proposed_value": self.proposed_value,
            "note": note,
        }


class ChallengeError(ValueError):
    """Raised on invalid challenge operation (missing field, bad ID, etc.)."""


# ── Core protocol ───────────────────────────────────────────────────────────
def compute_counterfactual(
    store: DecisionStore,
    decision_id: str,
    feature_name: str,
    proposed_value: float,
) -> CounterfactualResult:
    """Re-score the decision with one feature value replaced.

    Reads the stored ``input_payload``, patches the named descriptor's value,
    re-invokes ``explain_score()`` (which calls the frozen kernel), and
    returns both the original and the counterfactual probability.

    Raises ChallengeError if the decision is not found or the feature does
    not exist in the descriptors.
    """
    rec = store.get(decision_id)
    if rec is None:
        raise ChallengeError(f"decision '{decision_id}' not found")

    input_payload = rec["input_payload"]
    vd = input_payload.get("variable_descriptors", [])
    values = input_payload.get("values")

    try:
        descriptors, parsed_values = descriptors_from_manifest(vd)
    except Exception as exc:
        raise ChallengeError(f"cannot re-parse descriptors: {exc}") from exc

    # Resolve which values to use
    final_values = list(values) if values else (list(parsed_values) if parsed_values else None)

    # Locate feature
    idx: Optional[int] = None
    for i, d in enumerate(descriptors):
        if d.name == feature_name:
            idx = i
            break
    if idx is None:
        available = [d.name for d in descriptors]
        raise ChallengeError(
            f"feature '{feature_name}' not in descriptors; available: {available}"
        )

    original_value = final_values[idx] if final_values else None

    # Compute P_original (from stored score)
    p_original = rec["score"]

    # Compute P_proposed by patching one value
    if final_values is None:
        # All fully-active — synthesize a values list from bounds midpoints
        final_values = [
            (d.bounds[0] + d.bounds[1]) / 2.0 for d in descriptors
        ]
    modified_values = list(final_values)
    modified_values[idx] = float(proposed_value)

    expl = explain_score(
        descriptors,
        modified_values,
        domain=rec["domain"],
        target=1.0,
    )
    p_proposed = expl.score

    delta_p = p_proposed - p_original
    valid = abs(delta_p) > _SATURATION_EPS

    return CounterfactualResult(
        p_original=p_original,
        p_proposed=p_proposed,
        delta_p=delta_p,
        valid=valid,
        feature_name=feature_name,
        original_value=original_value,
        proposed_value=float(proposed_value),
    )


def open_challenge(
    store: DecisionStore,
    *,
    decision_id: str,
    opened_by: str,
    feature_name: str,
    proposed_value: float,
    rationale: str,
    sla_days: int = CHALLENGE_SLA_DAYS,
) -> str:
    """Formally open a challenge against a stored decision.

    Returns the challenge_id. Raises ChallengeError on validation failure.
    """
    # Validate rationale
    encoded = rationale.encode("utf-8") if isinstance(rationale, str) else b""
    if len(encoded) < MIN_RATIONALE_BYTES:
        raise ChallengeError(
            f"rationale too short: {len(encoded)} bytes < {MIN_RATIONALE_BYTES} required"
        )
    if not opened_by or not opened_by.strip():
        raise ChallengeError("opened_by must be a non-empty identity string")

    # Compute counterfactual (this also validates feature exists, decision exists)
    cf = compute_counterfactual(store, decision_id, feature_name, proposed_value)

    # Generate deterministic challenge_id from inputs
    raw = f"{decision_id}|{feature_name}|{proposed_value}|{opened_by}|{rationale[:64]}"
    challenge_id = CHALLENGE_ID_PREFIX + hashlib.sha256(raw.encode()).hexdigest()[:16]

    rec = store.get(decision_id)
    assert rec is not None  # already validated in compute_counterfactual
    domain = rec["domain"]
    now_utc = datetime.now(timezone.utc).isoformat()

    store.open_challenge(
        challenge_id=challenge_id,
        decision_id=decision_id,
        domain=domain,
        opened_at_utc=now_utc,
        opened_by=opened_by.strip(),
        feature_name=feature_name,
        proposed_value=proposed_value,
        rationale=rationale,
        p_original=cf.p_original,
        p_proposed=cf.p_proposed,
        delta_p=cf.delta_p,
        valid=cf.valid,
        sla_days=sla_days,
    )
    return challenge_id


def answer_challenge(
    store: DecisionStore,
    *,
    challenge_id: str,
    answer_from: str,
    answer_text: str,
) -> None:
    """Record the provenance author's answer to a challenge."""
    ch = store.get_challenge(challenge_id)
    if ch is None:
        raise ChallengeError(f"challenge '{challenge_id}' not found")
    if ch["status"] != "open":
        raise ChallengeError(
            f"challenge '{challenge_id}' is in status '{ch['status']}', not 'open'"
        )
    if not answer_from or not answer_from.strip():
        raise ChallengeError("answer_from required")
    if not answer_text or len(answer_text.encode()) < MIN_RATIONALE_BYTES:
        raise ChallengeError(
            f"answer_text too short (minimum {MIN_RATIONALE_BYTES} bytes)"
        )

    store.answer_challenge(
        challenge_id, answer_from=answer_from.strip(), answer_text=answer_text
    )


def close_challenge(store: DecisionStore, *, challenge_id: str) -> None:
    """Close (resolve) a challenge."""
    ch = store.get_challenge(challenge_id)
    if ch is None:
        raise ChallengeError(f"challenge '{challenge_id}' not found")
    if ch["status"] not in ("open", "answered"):
        raise ChallengeError(
            f"cannot close challenge in status '{ch['status']}'"
        )
    store.close_challenge(challenge_id)


def escalate_if_overdue(store: DecisionStore, *, now_utc: Optional[str] = None) -> List[str]:
    """Sweep open challenges past their SLA; mark escalated. Returns IDs escalated."""
    now = (
        datetime.fromisoformat(now_utc)
        if now_utc
        else datetime.now(timezone.utc)
    )
    open_chs = store.list_challenges(status="open")
    escalated: List[str] = []
    for ch in open_chs:
        if ch.get("escalated"):
            continue
        opened = datetime.fromisoformat(ch["opened_at_utc"])
        sla = timedelta(days=ch.get("sla_days", CHALLENGE_SLA_DAYS))
        if now - opened > sla:
            store.escalate_challenge(ch["challenge_id"])
            escalated.append(ch["challenge_id"])
    return escalated


# ── Friction Gate (Art.14 N4) ──────────────────────────────────────────────
def check_friction(store: DecisionStore, domain: str) -> Optional[Dict[str, Any]]:
    """Return a friction block dict if unresolved challenges exist for domain.

    None means the path is clear. This function is the single point where
    the 'invariance of discomfort' principle is enforced: the system
    architecturally CANNOT produce a new decision while a dispute is live.
    """
    open_chs = store.list_challenges(status="open", domain=domain)
    if not open_chs:
        return None
    return {
        "blocked": True,
        "reason": "unresolved_challenges",
        "open_count": len(open_chs),
        "oldest_open": min(c["opened_at_utc"] for c in open_chs),
        "escalated_count": sum(1 for c in open_chs if c.get("escalated")),
        "challenge_ids": [c["challenge_id"] for c in open_chs],
        "resolution_required": (
            "close or answer all open challenges before new decisions"
        ),
        "eu_ai_act_article_14": (
            "system enforces substantive oversight by construction"
        ),
    }


# ── Ledger entry builder ───────────────────────────────────────────────────
def challenge_ledger_entry(
    challenge: Dict[str, Any],
    *,
    kind: str = "challenge_opened",
) -> Dict[str, Any]:
    """Format a challenge event as a DDLA ledger entry (hash-chained).

    ``kind`` is one of: challenge_opened, challenge_answered, challenge_closed.
    """
    return {
        "type": f"ddla.challenge.{kind}",
        "challenge_id": challenge["challenge_id"],
        "decision_id": challenge["decision_id"],
        "domain": challenge["domain"],
        "feature_name": challenge["feature_name"],
        "p_original": challenge["p_original"],
        "p_proposed": challenge["p_proposed"],
        "delta_p": challenge["delta_p"],
        "valid": bool(challenge["valid"]),
        "status": challenge["status"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "kernel_invariant": True,
        "oversight_type": "deterministic_by_construction",
    }


__all__ = [
    "CounterfactualResult",
    "ChallengeError",
    "compute_counterfactual",
    "open_challenge",
    "answer_challenge",
    "close_challenge",
    "escalate_if_overdue",
    "check_friction",
    "challenge_ledger_entry",
    "CHALLENGE_SLA_DAYS",
    "MIN_RATIONALE_BYTES",
]
