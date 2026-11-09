# -*- coding: utf-8 -*-
"""
compliance.py — AQOE audit & EU AI Act Article 9 attestation (control plane).

The manifesto closes the pipeline with a "cryptographically signed AQOE
certification" block. This module produces that block *truthfully*:

* Every checksum is a REAL sha256 recomputed from the actual bytes on disk — the
  engine sources and the canonicalised manifest. No placeholder hashes.
* Audit stages (GPG signature, SAST scan, sandbox dry-run) default to
  ``not_run``. They only become ``passed`` when a caller supplies explicit,
  verifiable evidence — the module NEVER self-asserts ``PASSED_ZERO_VULNERABILITIES``
  that no tool actually produced. (AGENTS.md is explicit that fabricated
  "FIX VERIFIED" claims have happened in this codebase and must not be repeated.)
* EU AI Act Article 9 (risk management / human oversight) is represented as the
  controls it legally requires and an *assessment status*, not as an automatic
  green checkmark. A deterministic kernel can support compliance, but compliance
  is a human/legal act, so the default here is ``pending_human_review``.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import os
from typing import Dict, List, Optional

from .blueprint import compute_reproducibility_hash

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))

# Honest audit-stage vocabulary — deliberately excludes any auto-"passed".
NOT_RUN = "not_run"
PASSED = "passed"
FAILED = "failed"

# EU AI Act Article 9 — the controls a deployer must evidence. Listed, not claimed.
EU_AI_ACT_ARTICLE_9_CONTROLS: List[str] = [
    "risk_management_system",
    "data_governance",
    "technical_documentation",
    "record_keeping_transparency",
    "human_oversight",
    "accuracy_robustness_cybersecurity",
]


def file_sha256(path: str) -> str:
    """sha256 (64 hex) of a file's bytes."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def engine_source_checksums() -> Dict[str, str]:
    """Real sha256 of every ``*.py`` module shipped in the ``aqoe_engine`` package."""
    out: Dict[str, str] = {}
    for name in sorted(os.listdir(_PKG_DIR)):
        if name.endswith(".py"):
            out[name] = file_sha256(os.path.join(_PKG_DIR, name))
    return out


class AuditEvidence:
    """Explicit, caller-supplied proof that a stage actually ran.

    Pass an instance only when a real tool produced the result; otherwise the
    stage stays ``not_run``. This makes a false "passed" impossible to emit by
    omission.
    """

    def __init__(self, passed: bool, *, detail: str = "") -> None:
        self.status = PASSED if passed else FAILED
        self.detail = detail


def _stage_status(evidence: Optional[AuditEvidence]) -> str:
    return evidence.status if evidence is not None else NOT_RUN


def build_audit_block(
    manifest: Dict,
    *,
    gpg: Optional[AuditEvidence] = None,
    sast: Optional[AuditEvidence] = None,
    sandbox: Optional[AuditEvidence] = None,
    include_engine_checksums: bool = True,
) -> Dict:
    """Assemble the AQOE audit & compliance block for a validated manifest.

    The reproducibility hash is always the real canonical-manifest sha256. Audit
    stages default to ``not_run`` unless an :class:`AuditEvidence` is provided.
    """
    block: Dict = {
        "audit_pipeline": {
            "gpg_signature_verified": _stage_status(gpg),
            "sast_scan": _stage_status(sast),
            "sandbox_dry_run": _stage_status(sandbox),
            "manifest_reproducibility_hash": compute_reproducibility_hash(manifest),
        },
        "eu_ai_act_article_9": {
            "controls_required": list(EU_AI_ACT_ARTICLE_9_CONTROLS),
            "assessment": "pending_human_review",
            "note": (
                "A deterministic kernel supports Article 9 (controlled, "
                "reproducible execution), but formal compliance is a human/legal "
                "attestation and is NOT auto-granted here."
            ),
        },
        "aqoe_passport": {
            "status": NOT_RUN if not (gpg and sast and sandbox) else "evidence_provided",
        },
    }
    if include_engine_checksums:
        block["engine_source_sha256"] = engine_source_checksums()
    return block


__all__ = [
    "NOT_RUN",
    "PASSED",
    "FAILED",
    "EU_AI_ACT_ARTICLE_9_CONTROLS",
    "file_sha256",
    "engine_source_checksums",
    "AuditEvidence",
    "build_audit_block",
]
