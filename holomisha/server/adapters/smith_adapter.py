"""
SmithAdapter — Automated Patch Generator
=========================================

Takes security findings from Judge/Scout/Inquisitor/GhostHunter and
produces concrete, actionable patch recommendations.

Patch types generated:
  - dependency_upgrade  : pin / replace a dangerous package
  - code_removal        : remove eval/exec/compile call
  - config_hardening    : add missing security header / middleware
  - middleware_add      : add missing middleware to gateway
  - secret_rotation     : rotate exposed credential

Proof chain: SHA-256 over (patch_id | finding_hash | patch_content).
No numpy. Pure stdlib + Decimal(50).
"""
from __future__ import annotations

import hashlib
import re
import time
import uuid
from decimal import Decimal, getcontext
from typing import Any, Dict, List, Optional, Tuple

getcontext().prec = 50

# ── Patch templates ───────────────────────────────────────────────────────────

# Maps dangerous package name → safe replacement (name, min_version)
_SAFE_REPLACEMENTS: Dict[str, Tuple[str, str]] = {
    "colourama":     ("colorama", "0.4.6"),
    "diango":        ("django",   "4.2.0"),
    "djnago":        ("django",   "4.2.0"),
    "reqeusts":      ("requests", "2.31.0"),
    "requets":       ("requests", "2.31.0"),
    "urllib":        ("urllib3",  "2.0.0"),
    "pycryptodome_": ("pycryptodome", "3.18.0"),
    "crypto":        ("pycryptodome", "3.18.0"),
    "pillow_":       ("Pillow",   "10.0.0"),
    "openssl":       ("pyOpenSSL","23.2.0"),
    "nmap":          ("python-nmap", "0.7.1"),
    "bs4_":          ("beautifulsoup4", "4.12.0"),
    "python_dateutil_": ("python-dateutil", "2.8.2"),
}

# Default pinned version when no safe replacement known
_DEFAULT_SAFE_VERSION = "latest"

# Dangerous code patterns → replacement suggestions
_CODE_PATCHES: Dict[str, str] = {
    "eval":         "# PATCHED: Replace eval() with ast.literal_eval() for safe evaluation\n# import ast; ast.literal_eval(expr)",
    "exec":         "# PATCHED: Replace exec() with a controlled function call\n# subprocess.run([sys.executable, '-c', code], capture_output=True)",
    "compile":      "# PATCHED: Avoid dynamic compile(); use static function definitions",
    "__import__":   "# PATCHED: Use importlib.import_module() with allowlist validation",
    "base64_exec":  "# PATCHED: Remove base64-encoded execution pattern; use explicit imports",
    "timebomb":     "# PATCHED: Remove date-based conditional logic; use feature flags",
}

# Missing middleware → import path + registration snippet
_MIDDLEWARE_PATCHES: Dict[str, Dict[str, str]] = {
    "jwt_auth": {
        "import":   "from api.middleware.jwt_auth import jwt_auth_middleware",
        "register": "app.add_middleware(BaseHTTPMiddleware, dispatch=jwt_auth_middleware)",
    },
    "csrf": {
        "import":   "from api.middleware.csrf_protection import csrf_protection",
        "register": "app.middleware('http')(csrf_protection)",
    },
    "rate_limiter": {
        "import":   "from api.middleware.rate_limiter import rate_limiter",
        "register": "app.add_middleware(BaseHTTPMiddleware, dispatch=rate_limiter)",
    },
    "license_checker": {
        "import":   "from api.middleware.license_checker import license_validator",
        "register": "app.middleware('http')(license_validator)",
    },
    "security_headers": {
        "import":   "from api.middleware.security_headers import SecurityHeadersMiddleware",
        "register": "app.add_middleware(SecurityHeadersMiddleware)",
    },
    "piracy_detector": {
        "import":   "from api.middleware.piracy_detector import piracy_detector",
        "register": "app.middleware('http')(piracy_detector)",
    },
}

# Missing security headers → CSP / HSTS defaults
_HEADER_PATCHES: Dict[str, str] = {
    "content-security-policy":          "Content-Security-Policy: default-src 'self'; script-src 'self'",
    "strict-transport-security":        "Strict-Transport-Security: max-age=31536000; includeSubDomains",
    "x-frame-options":                  "X-Frame-Options: DENY",
    "x-content-type-options":           "X-Content-Type-Options: nosniff",
    "x-xss-protection":                 "X-XSS-Protection: 1; mode=block",
}


# ── Patch generators ──────────────────────────────────────────────────────────

def _patch_dangerous_package(finding: Dict[str, Any]) -> Dict[str, Any]:
    pkg = finding.get("package", "unknown")
    pkg_lower = pkg.lower()
    replacement, version = None, _DEFAULT_SAFE_VERSION
    for dangerous, (safe_pkg, safe_ver) in _SAFE_REPLACEMENTS.items():
        if dangerous in pkg_lower:
            replacement, version = safe_pkg, safe_ver
            break
    patch_content = (
        f"# Remove: {pkg}\n"
        f"{'# Replace with: ' + replacement + '>=' + version if replacement else '# Review and remove this package'}"
    )
    return {
        "patch_type":    "dependency_upgrade",
        "target":        pkg,
        "action":        f"replace '{pkg}' with '{replacement}>={version}'" if replacement else f"remove '{pkg}'",
        "patch_content": patch_content,
        "safe_replacement": replacement,
        "safe_version":  version,
        "confidence":    0.92 if replacement else 0.75,
    }


def _patch_unpinned_dependency(finding: Dict[str, Any]) -> Dict[str, Any]:
    pkg = finding.get("package", "unknown")
    # Extract raw version spec if present
    raw_spec = finding.get("raw_spec", "")
    patch_content = f"# Pin: {pkg}>={_DEFAULT_SAFE_VERSION}\n# Check PyPI for latest stable version"
    return {
        "patch_type":    "dependency_upgrade",
        "target":        pkg,
        "action":        f"pin '{pkg}' to a specific version",
        "patch_content": patch_content,
        "raw_spec":      raw_spec,
        "confidence":    0.80,
    }


def _patch_code_issue(finding: Dict[str, Any]) -> Dict[str, Any]:
    pattern = finding.get("pattern", finding.get("type", "eval"))
    # Find best matching patch
    suggestion = None
    for key, patch in _CODE_PATCHES.items():
        if key in pattern.lower():
            suggestion = patch
            break
    if suggestion is None:
        suggestion = f"# PATCHED: Review and remove dangerous pattern: {pattern}"
    file_path = finding.get("file", "unknown")
    line_no   = finding.get("line", 0)
    return {
        "patch_type":    "code_removal",
        "target":        f"{file_path}:{line_no}",
        "action":        f"remove or replace dangerous pattern '{pattern}'",
        "patch_content": suggestion,
        "file":          file_path,
        "line":          line_no,
        "confidence":    0.88,
    }


def _patch_missing_middleware(finding: Dict[str, Any]) -> Dict[str, Any]:
    mw = finding.get("middleware", finding.get("package", "unknown")).lower()
    info = _MIDDLEWARE_PATCHES.get(mw, {
        "import":   f"# Add: {mw} middleware",
        "register": f"# Register {mw} in gateway.py",
    })
    patch_content = f"{info['import']}\n{info['register']}"
    return {
        "patch_type":    "middleware_add",
        "target":        mw,
        "action":        f"add missing middleware '{mw}' to gateway.py",
        "patch_content": patch_content,
        "confidence":    0.95,
    }


def _patch_missing_header(finding: Dict[str, Any]) -> Dict[str, Any]:
    header = finding.get("header", finding.get("package", "")).lower()
    suggestion = _HEADER_PATCHES.get(header, f"# Add security header: {header}")
    return {
        "patch_type":    "config_hardening",
        "target":        header,
        "action":        f"add missing security header '{header}'",
        "patch_content": suggestion,
        "confidence":    0.90,
    }


def _patch_threshold_tuning(finding: Dict[str, Any]) -> Dict[str, Any]:
    """
    Adaptive defense patch: tighten a live SpecnazGuard coefficient after a
    repeated attack pattern from the same IP/threat_type. This is the ONE
    patch type PatchApplicator is allowed to auto-apply without a human in
    the loop (api/utils/specnaz_patch_applicator.py) — it only ever moves a
    single bounded [0,1] ConfigManager float, strictly downward, never
    below tighten_min. Never touches source code.
    """
    key      = finding.get("current_threshold_key", "specnaz.threshold_guardian")
    current  = float(finding.get("current_threshold_value", 0.5))
    step     = float(finding.get("tighten_step", 0.05))
    floor    = float(finding.get("tighten_min", 0.2))
    new_value = round(max(floor, current - step), 4)
    occurrences = finding.get("occurrences", "?")
    window_secs = finding.get("window_secs", "?")
    threat_type = finding.get("threat_type", "attacks")
    return {
        "patch_type":    "threshold_tuning",
        "target":        key,
        "action": (
            f"lower '{key}' from {current} to {new_value} after "
            f"{occurrences} repeated {threat_type} events in {window_secs}s"
        ),
        "patch_content": f"config_manager.set({key!r}, {new_value})  # was {current}",
        "config_key":    key,
        "old_value":     current,
        "new_value":     new_value,
        "confidence":    0.85,
    }


def _patch_exposed_secret(finding: Dict[str, Any]) -> Dict[str, Any]:
    pattern = finding.get("pattern", "secret")
    file_path = finding.get("file", "unknown")
    return {
        "patch_type":    "secret_rotation",
        "target":        f"{file_path} ({pattern})",
        "action":        "rotate exposed credential; move to environment variable",
        "patch_content": (
            f"# URGENT: Rotate credential matching pattern '{pattern}'\n"
            "# 1. Generate new secret: python -c \"import secrets; print(secrets.token_hex(32))\"\n"
            "# 2. Set in .env: SECRET_KEY=<new_value>\n"
            "# 3. Revoke old credential in service dashboard"
        ),
        "confidence":    0.98,
    }


# ── Finding classifier ────────────────────────────────────────────────────────

def _classify_finding(finding: Dict[str, Any]) -> str:
    """Map a finding dict to a patch strategy key."""
    ftype = finding.get("type", "").lower()
    if "dangerous_package" in ftype or "typosquat" in ftype or "malicious" in ftype:
        return "dangerous_package"
    if "unpinned" in ftype or "loose" in ftype or "wildcard" in ftype:
        return "unpinned_dependency"
    if (ftype == "code_issue" or "eval" in ftype or "exec" in ftype
            or "compile" in ftype or "obfuscat" in ftype or "backdoor" in ftype):
        return "code_issue"
    if "middleware" in ftype or "missing_middleware" in ftype:
        return "missing_middleware"
    if "header" in ftype or "missing_header" in ftype:
        return "missing_header"
    if "secret" in ftype or "credential" in ftype or "key_leak" in ftype or "token" in ftype:
        return "exposed_secret"
    if "repeated_attack" in ftype or "threshold" in ftype:
        return "threshold_tuning"
    # Fallback: try severity
    sev = finding.get("severity", "").upper()
    if sev == "CRITICAL":
        return "dangerous_package"
    return "code_issue"


_CLASSIFIERS: Dict[str, Any] = {
    "dangerous_package":  _patch_dangerous_package,
    "unpinned_dependency": _patch_unpinned_dependency,
    "code_issue":         _patch_code_issue,
    "missing_middleware": _patch_missing_middleware,
    "missing_header":     _patch_missing_header,
    "exposed_secret":     _patch_exposed_secret,
    "threshold_tuning":   _patch_threshold_tuning,
}


# ── Proof chain ───────────────────────────────────────────────────────────────

def _build_patch_proof(patches: List[Dict[str, Any]], patch_plan_id: str) -> Dict[str, Any]:
    """SHA-256 over patch_plan_id + all patch contents."""
    contents = [p.get("patch_content", "") for p in patches]
    chain = patch_plan_id + "|" + "|".join(contents)
    proof_hash = hashlib.sha256(chain.encode()).hexdigest()
    return {
        "patch_plan_id": patch_plan_id,
        "proof_hash":    proof_hash,
        "patches_count": len(patches),
        "complexity":    "O(N)",
    }


# ── SmithAdapter ──────────────────────────────────────────────────────────────

class SmithAdapter:
    """
    Automated patch generator for Digital Specnaz findings.

    Usage:
        smith = SmithAdapter()
        result = smith.generate(judge_verdict)   # from JudgeAdapter.judge()
        # or
        result = smith.generate_from_findings(findings)
    """

    def generate(self, judge_verdict: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate patches from a JudgeAdapter verdict.

        Parameters
        ----------
        judge_verdict : Dict returned by JudgeAdapter.judge()

        Returns
        -------
        Dict with patch_plan_id, patches, proof, summary
        """
        findings = judge_verdict.get("findings", [])
        verdict  = judge_verdict.get("verdict", "SECURE")
        risk     = float(judge_verdict.get("risk_score", 0.0))
        return self._build_plan(findings, verdict, risk)

    def generate_from_findings(
        self,
        findings: List[Dict[str, Any]],
        verdict:  str = "REVIEW_NEEDED",
        risk:     float = 0.5,
    ) -> Dict[str, Any]:
        """Generate patches directly from a list of finding dicts."""
        return self._build_plan(findings, verdict, risk)

    def _build_plan(
        self,
        findings: List[Dict[str, Any]],
        verdict:  str,
        risk:     float,
    ) -> Dict[str, Any]:
        patch_plan_id = str(uuid.uuid4())
        timestamp     = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        patches: List[Dict[str, Any]] = []
        for finding in findings:
            strategy = _classify_finding(finding)
            patcher  = _CLASSIFIERS.get(strategy, _patch_code_issue)
            try:
                patch = patcher(finding)
            except Exception:
                patch = {
                    "patch_type":    "code_removal",
                    "target":        finding.get("package", "unknown"),
                    "action":        "manual review required",
                    "patch_content": "# Manual review required",
                    "confidence":    0.50,
                }
            patch["finding_type"] = strategy
            patch["finding_severity"] = finding.get("severity", "LOW")
            patches.append(patch)

        # Sort: highest confidence first, then by type priority
        _TYPE_ORDER = {"secret_rotation": 0, "threshold_tuning": 1, "dangerous_package": 2,
                       "middleware_add": 3, "config_hardening": 4,
                       "code_removal": 5, "dependency_upgrade": 6}
        patches.sort(
            key=lambda p: (_TYPE_ORDER.get(p["patch_type"], 9), -p.get("confidence", 0))
        )

        proof = _build_patch_proof(patches, patch_plan_id)

        # Summary stats
        type_counts: Dict[str, int] = {}
        for p in patches:
            t = p["patch_type"]
            type_counts[t] = type_counts.get(t, 0) + 1

        avg_confidence = (
            sum(p.get("confidence", 0) for p in patches) / len(patches)
            if patches else 0.0
        )

        return {
            "adapter":         "SmithAdapter",
            "patch_plan_id":   patch_plan_id,
            "timestamp":       timestamp,
            "source_verdict":  verdict,
            "source_risk":     risk,
            "patches":         patches,
            "patches_count":   len(patches),
            "type_breakdown":  type_counts,
            "avg_confidence":  round(avg_confidence, 4),
            "proof":           proof,
            "estimated_effort": _estimate_effort(patches),
            "complexity":      "O(N)",
        }


def _estimate_effort(patches: List[Dict[str, Any]]) -> str:
    """Rough time estimate for applying all patches."""
    if not patches:
        return "none"
    n = len(patches)
    if n <= 2:
        return "< 1 hour"
    if n <= 5:
        return "1-4 hours"
    if n <= 10:
        return "half-day"
    return "1-2 days"
