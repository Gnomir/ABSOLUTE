"""
ExorcistAdapter — Patch Verification Engine
============================================

Verifies patches proposed by SmithAdapter before they are applied:
  1. Re-checks proposed package names against DANGEROUS_PACKAGES list
  2. Verifies proposed code snippets don't re-introduce eval/exec/compile
  3. Validates version strings (PEP 440 compatible)
  4. Checks middleware import paths are syntactically valid
  5. Confirms secret rotation instructions don't leak secrets

Produces per-patch APPROVED / REJECTED / CONDITIONAL verdicts +
an overall SHA-256 seal over the verification chain.

No numpy. Pure stdlib + Decimal(50).
"""
from __future__ import annotations

import ast
import hashlib
import re
import time
import uuid
from decimal import Decimal, getcontext
from typing import Any, Dict, List, Optional

getcontext().prec = 50

# ── Re-use InquisitorAdapter dangerous package list ───────────────────────────
# (inline to avoid relative import issues with spec_from_file_location loading)

_DANGEROUS_PACKAGES: frozenset = frozenset({
    "colourama", "diango", "djnago", "reqeusts", "requets",
    "urllib",    "pycryptodome_", "crypto", "pillow_",
    "openssl",   "nmap", "bs4_", "python_dateutil_",
    "setup-tools", "setuptool", "pythoon", "pyhton",
    "pip_",      "pipx_",
})

# Dangerous AST node types / builtins that must not appear in patches
_BANNED_BUILTINS = frozenset({
    "eval", "exec", "compile", "__import__", "open",
    "execfile", "input",
})

# Valid PEP 440 version specifier pattern
_VERSION_RE = re.compile(
    r"^(\d+)(\.\d+)*((a|b|rc)\d+)?(\.post\d+)?(\.dev\d+)?$"
)

# Valid Python import path pattern
_IMPORT_PATH_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_.]*$")

# threshold_tuning patches may only ever touch keys under this prefix —
# these are the only ConfigManager values PatchApplicator is allowed to
# write automatically (api/utils/specnaz_patch_applicator.py).
_THRESHOLD_TUNING_KEY_PREFIX = "specnaz."


# ── Patch content checkers ────────────────────────────────────────────────────

def _check_no_dangerous_builtins(code: str) -> List[str]:
    """
    Parse code snippet with ast and look for Call nodes invoking banned builtins.
    Returns list of violation descriptions.
    """
    violations: List[str] = []
    # Strip comment lines before parsing (they start with #)
    executable_lines = [
        line for line in code.splitlines()
        if not line.strip().startswith("#")
    ]
    executable = "\n".join(executable_lines)
    if not executable.strip():
        return violations
    try:
        tree = ast.parse(executable, mode="exec")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = None
                if isinstance(func, ast.Name):
                    name = func.id
                elif isinstance(func, ast.Attribute):
                    name = func.attr
                if name and name in _BANNED_BUILTINS:
                    violations.append(f"banned builtin '{name}' found in patch code")
    except SyntaxError:
        # Not valid Python — may be a shell snippet or pseudo-code; skip AST check
        pass
    return violations


def _check_package_name(name: str) -> List[str]:
    """Verify proposed package replacement is not itself dangerous."""
    violations: List[str] = []
    norm = name.lower().replace("-", "_").replace(".", "_")
    for dangerous in _DANGEROUS_PACKAGES:
        if dangerous in norm:
            violations.append(f"proposed package '{name}' matches dangerous pattern '{dangerous}'")
    return violations


def _check_version_string(version: str) -> List[str]:
    """Validate PEP 440 version string (skip 'latest' sentinel)."""
    if version in ("latest", "", _DEFAULT_SAFE_VERSION):
        return []
    if not _VERSION_RE.match(version):
        return [f"version '{version}' is not PEP 440 compatible"]
    return []


_DEFAULT_SAFE_VERSION = "latest"


def _check_threshold_tuning(patch: Dict[str, Any]) -> List[str]:
    """
    Bounds-check a threshold_tuning patch before it's allowed to be
    auto-applied. This is the ONLY patch type ever auto-applied without a
    human in the loop, so the checks here are the actual safety boundary —
    not advisory text like the other patch types.
    """
    violations: List[str] = []
    key       = patch.get("config_key", "")
    old_value = patch.get("old_value")
    new_value = patch.get("new_value")

    if not isinstance(key, str) or not key.startswith(_THRESHOLD_TUNING_KEY_PREFIX):
        violations.append(
            f"threshold_tuning target '{key}' is not under the allowed "
            f"'{_THRESHOLD_TUNING_KEY_PREFIX}' prefix"
        )
    if not isinstance(new_value, (int, float)) or isinstance(new_value, bool):
        violations.append(f"threshold_tuning new_value {new_value!r} is not numeric")
    elif not (0.0 <= float(new_value) <= 1.0):
        violations.append(f"threshold_tuning new_value {new_value} out of [0,1] bounds")

    if isinstance(old_value, (int, float)) and isinstance(new_value, (int, float)):
        if float(new_value) >= float(old_value):
            violations.append(
                "threshold_tuning must strictly decrease the coefficient "
                f"(tightening only): old={old_value} new={new_value}"
            )
        elif float(old_value) - float(new_value) > 0.5:
            violations.append(
                f"threshold_tuning step too large ({old_value} -> {new_value}); "
                "a single auto-tighten event must not move a coefficient by more than 0.5"
            )

    return violations


def _check_import_path(import_line: str) -> List[str]:
    """Check that 'from X import Y' import line is syntactically valid."""
    violations: List[str] = []
    try:
        ast.parse(import_line, mode="exec")
    except SyntaxError as exc:
        violations.append(f"import path has syntax error: {exc.msg}")
    return violations


def _check_no_secret_leak(content: str) -> List[str]:
    """Ensure patch content doesn't embed actual secrets (patterns)."""
    violations: List[str] = []
    # Basic heuristic: long hex/base64-like strings not in comments
    executable = "\n".join(
        line for line in content.splitlines()
        if not line.strip().startswith("#")
    )
    # 40+ hex chars (looks like an actual secret)
    if re.search(r"[0-9a-fA-F]{40,}", executable):
        violations.append("patch content may embed an actual secret (long hex string)")
    # Base64-like blobs
    if re.search(r"[A-Za-z0-9+/]{60,}={0,2}", executable):
        violations.append("patch content may embed base64-encoded secret")
    return violations


# ── Per-patch verifier ────────────────────────────────────────────────────────

def _verify_patch(patch: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run all checks against a single patch dict (from SmithAdapter).
    Returns verification result with verdict and violations list.
    """
    violations: List[str] = []
    patch_type = patch.get("patch_type", "")
    content    = patch.get("patch_content", "")

    # 1. No dangerous builtins in any patch content
    violations += _check_no_dangerous_builtins(content)

    # 2. No secret leakage in content
    violations += _check_no_secret_leak(content)

    # 3. Package-specific checks
    if patch_type in ("dependency_upgrade",):
        safe_pkg = patch.get("safe_replacement", "")
        safe_ver = patch.get("safe_version", _DEFAULT_SAFE_VERSION)
        if safe_pkg:
            violations += _check_package_name(safe_pkg)
        if safe_ver:
            violations += _check_version_string(safe_ver)

    # 4. Middleware import path check
    if patch_type == "middleware_add":
        import_line = patch.get("patch_content", "").splitlines()[0] if content else ""
        if import_line.startswith("from ") or import_line.startswith("import "):
            violations += _check_import_path(import_line)

    # 5. threshold_tuning bounds check (the only auto-applied patch type)
    if patch_type == "threshold_tuning":
        violations += _check_threshold_tuning(patch)

    # ── Verdict ──────────────────────────────────────────────────────────────
    if not violations:
        verdict = "APPROVED"
        confidence_adjustment = 0.0
    elif len(violations) == 1 and "latest" in str(violations):
        verdict = "CONDITIONAL"   # version pinning advisory only
        confidence_adjustment = -0.05
    else:
        verdict = "REJECTED"
        confidence_adjustment = -0.30

    original_confidence = float(patch.get("confidence", 0.80))
    final_confidence = max(0.0, min(1.0, original_confidence + confidence_adjustment))

    # Per-patch proof hash
    chain = f"{patch.get('patch_type','')}|{patch.get('target','')}|{verdict}"
    patch_proof = hashlib.sha256(chain.encode()).hexdigest()

    return {
        "patch_type":         patch_type,
        "target":             patch.get("target", ""),
        "verdict":            verdict,
        "violations":         violations,
        "violations_count":   len(violations),
        "original_confidence": original_confidence,
        "verified_confidence": final_confidence,
        "patch_proof_hash":   patch_proof,
    }


# ── ExorcistAdapter ───────────────────────────────────────────────────────────

class ExorcistAdapter:
    """
    Patch verification engine for Digital Specnaz self-healing pipeline.

    Usage:
        exorcist = ExorcistAdapter()
        result = exorcist.verify(smith_result)   # from SmithAdapter.generate()
        # or
        result = exorcist.verify_patches(patches)
    """

    def verify(self, smith_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify all patches from a SmithAdapter result.

        Parameters
        ----------
        smith_result : Dict returned by SmithAdapter.generate()
        """
        patches = smith_result.get("patches", [])
        source_plan_id = smith_result.get("patch_plan_id", "")
        return self._run_verification(patches, source_plan_id)

    def verify_patches(
        self,
        patches: List[Dict[str, Any]],
        source_plan_id: str = "",
    ) -> Dict[str, Any]:
        """Verify a raw list of patch dicts."""
        return self._run_verification(patches, source_plan_id)

    def _run_verification(
        self,
        patches: List[Dict[str, Any]],
        source_plan_id: str,
    ) -> Dict[str, Any]:
        verification_id = str(uuid.uuid4())
        timestamp       = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        patch_results: List[Dict[str, Any]] = []
        for patch in patches:
            pv = _verify_patch(patch)
            patch_results.append(pv)

        # Aggregate
        approved    = sum(1 for r in patch_results if r["verdict"] == "APPROVED")
        conditional = sum(1 for r in patch_results if r["verdict"] == "CONDITIONAL")
        rejected    = sum(1 for r in patch_results if r["verdict"] == "REJECTED")
        total       = len(patch_results)

        # Overall verdict
        if rejected > 0:
            overall = "PATCHES_REJECTED"
        elif conditional > 0:
            overall = "PATCHES_CONDITIONAL"
        elif approved == total and total > 0:
            overall = "PATCHES_APPROVED"
        else:
            overall = "NOTHING_TO_VERIFY"

        # Seal chain: hash all per-patch proof hashes + overall
        sub_hashes = [r["patch_proof_hash"] for r in patch_results]
        chain_input = "|".join(
            [verification_id, source_plan_id, overall] + sub_hashes
        )
        seal = hashlib.sha256(chain_input.encode()).hexdigest()

        avg_confidence = (
            sum(r["verified_confidence"] for r in patch_results) / total
            if total else 0.0
        )

        return {
            "adapter":          "ExorcistAdapter",
            "verification_id":  verification_id,
            "timestamp":        timestamp,
            "source_plan_id":   source_plan_id,
            "overall_verdict":  overall,
            "approved":         approved,
            "conditional":      conditional,
            "rejected":         rejected,
            "total_checked":    total,
            "patch_results":    patch_results,
            "avg_confidence":   round(avg_confidence, 4),
            "proof": {
                "verification_id": verification_id,
                "seal":            seal,
                "complexity":      "O(N)",
            },
            "safe_to_apply":    overall in ("PATCHES_APPROVED", "PATCHES_CONDITIONAL"),
            "complexity":       "O(N)",
        }
