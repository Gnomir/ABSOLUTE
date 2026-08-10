"""
SpecnazPatchApplicator — Safe, Bounded Auto-Apply for Exorcist-Approved Patches
================================================================================

Closes the last step of the Digital Specnaz self-healing loop: once
ExorcistAdapter (holomisha/server/adapters/exorcist_adapter.py) approves a
patch, something has to actually apply it — otherwise "self-healing" is
just a report nobody reads. Every other patch type Smith/Exorcist can
produce (code_removal, dependency_upgrade, middleware_add, config_hardening,
secret_rotation) stays a human-reviewed recommendation, unchanged.

Deliberately narrow scope (decision 2026-08-10): letting an agent rewrite
arbitrary source files from heuristic pattern-matched "findings" is a real
supply-chain risk — a false positive, or a finding an attacker can
influence, becomes a code-injection primitive into the live codebase. Only
`threshold_tuning` patches are auto-applied, and only because they can
never be more than a single bounded [0,1] ConfigManager float, moved
strictly downward (tightening, never loosening), already re-validated by
ExorcistAdapter._check_threshold_tuning before this module ever sees them.

Every application (success or failure) is appended to a bounded local
audit log (data/specnaz_autopatches_log.json) — that's what
GET /admin/security/auto-patches (api/routes/admin.py) reads, and it's
also visible per-key via GET /admin/config/{key} since it's the same
ConfigManager entry an admin can edit or revert by hand at any time.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

# Only patch types listed here are ever auto-applied. Extending this set is
# a deliberate architectural decision, not a one-line change — see the
# module docstring above for why it's this narrow today.
SAFE_AUTO_APPLY_TYPES = frozenset({"threshold_tuning"})

_AUDIT_LOG_PATH = Path("data/specnaz_autopatches_log.json")
_AUDIT_LOG_MAX_ENTRIES = 500


def _append_audit_log(entry: Dict[str, Any]) -> None:
    """Best-effort append to the bounded local audit log. Never raises —
    a logging failure must not affect whether the patch itself succeeded."""
    try:
        _AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        if _AUDIT_LOG_PATH.exists():
            try:
                entries = json.loads(_AUDIT_LOG_PATH.read_text(encoding="utf-8"))
                if not isinstance(entries, list):
                    entries = []
            except (json.JSONDecodeError, OSError):
                entries = []
        else:
            entries = []

        entries.append(entry)
        if len(entries) > _AUDIT_LOG_MAX_ENTRIES:
            entries = entries[-_AUDIT_LOG_MAX_ENTRIES:]

        _AUDIT_LOG_PATH.write_text(
            json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except Exception as exc:
        logger.debug("specnaz_patch_applicator: audit log write skipped: %s", exc)


async def apply_approved_patches(
    smith_result: Dict[str, Any],
    exorcist_result: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Apply every Exorcist-approved patch whose type is in
    SAFE_AUTO_APPLY_TYPES. Everything else (rejected, conditional-but-not-
    whitelisted, or a patch_type outside the whitelist) is left untouched —
    it stays a recommendation in smith_result/exorcist_result for a human
    to review, exactly as before this module existed.

    Returns the list of applied-action records (one per patch actually
    written), each with status APPLIED or FAILED. Never raises.
    """
    from api.db.config_manager import config_manager

    patches = smith_result.get("patches", [])
    patch_results = exorcist_result.get("patch_results", [])
    applied: List[Dict[str, Any]] = []

    for patch, verdict_info in zip(patches, patch_results):
        patch_type = patch.get("patch_type", "")
        verdict = verdict_info.get("verdict", "REJECTED")

        if patch_type not in SAFE_AUTO_APPLY_TYPES:
            continue
        if verdict not in ("APPROVED", "CONDITIONAL"):
            continue

        record: Dict[str, Any] = {
            "applied_at":       time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "patch_type":       patch_type,
            "target":           patch.get("target", ""),
            "config_key":       patch.get("config_key", ""),
            "old_value":        patch.get("old_value"),
            "new_value":        patch.get("new_value"),
            "action":           patch.get("action", ""),
            "exorcist_verdict": verdict,
            "patch_proof_hash": verdict_info.get("patch_proof_hash", ""),
            "verification_id":  exorcist_result.get("verification_id", ""),
            "patch_plan_id":    smith_result.get("patch_plan_id", ""),
        }

        try:
            if patch_type == "threshold_tuning":
                key = patch["config_key"]
                new_value = patch["new_value"]
                await config_manager.set(key, new_value)
                record["status"] = "APPLIED"
                logger.warning(
                    "specnaz_patch_applicator: APPLIED %s %s -> %s (%s)",
                    key, patch.get("old_value"), new_value, record["action"],
                )
            else:
                # Unreachable given SAFE_AUTO_APPLY_TYPES today, but kept
                # explicit so adding a type to the whitelist without adding
                # an apply branch fails loudly here instead of silently
                # no-op'ing in production.
                raise NotImplementedError(
                    f"patch_type '{patch_type}' is whitelisted but has no apply handler"
                )
        except Exception as exc:
            record["status"] = "FAILED"
            record["error"] = str(exc)
            logger.error(
                "specnaz_patch_applicator: FAILED to apply %s: %s",
                patch.get("target", ""), exc,
            )

        _append_audit_log(record)
        applied.append(record)

    return applied
