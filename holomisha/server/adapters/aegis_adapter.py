"""
AegisAdapter — Authentication / CSRF / Security-Header Validator
================================================================

Validates the security posture of the A.B.S.O.L.U.T.E. API:
  - JWT middleware presence in gateway.py
  - CSRF protection registration
  - Required security headers (CSP, HSTS, X-Frame-Options)
  - Rate-limiter registration
  - License-checker registration
  - Known dangerous CSRF exemptions

Produces a LinearVerificationProtocol proof via LinearProofSystem.
No numpy. Pure stdlib + linear_math_lib.
"""
from __future__ import annotations

import hashlib
import re
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

getcontext().prec = 50

try:
    from linear_math_lib.linear_verification import LinearProofSystem  # type: ignore
    from linear_math_lib.linear_algebra import LinearVector  # type: ignore
    _HAS_LML = True
except ImportError:
    try:
        import sys as _sys
        _root = str(Path(__file__).resolve().parents[3])
        if _root not in _sys.path:
            _sys.path.insert(0, _root)
        from linear_math_lib.linear_verification import LinearProofSystem  # type: ignore
        from linear_math_lib.linear_algebra import LinearVector  # type: ignore
        _HAS_LML = True
    except ImportError:
        _HAS_LML = False


# ── Expected middleware patterns ──────────────────────────────────────────────

_REQUIRED_MIDDLEWARE: List[Dict[str, Any]] = [
    {"name": "jwt_auth",         "pattern": r"jwt_auth",          "weight": 1.00},
    {"name": "csrf_protection",  "pattern": r"csrf_protection",   "weight": 0.90},
    {"name": "rate_limiter",     "pattern": r"rate_limiter",      "weight": 0.85},
    {"name": "license_checker",  "pattern": r"license_checker",   "weight": 0.80},
    {"name": "security_headers", "pattern": r"security_headers",  "weight": 0.75},
    {"name": "piracy_detector",  "pattern": r"piracy_detector",   "weight": 0.60},
]

_REQUIRED_HEADERS: List[Dict[str, str]] = [
    {"name": "Content-Security-Policy",      "pattern": r"Content.Security.Policy|content.security.policy|CSP"},
    {"name": "Strict-Transport-Security",    "pattern": r"Strict.Transport.Security|HSTS"},
    {"name": "X-Frame-Options",              "pattern": r"X.Frame.Options|x.frame.options"},
    {"name": "X-Content-Type-Options",       "pattern": r"X.Content.Type.Options"},
    {"name": "X-XSS-Protection",             "pattern": r"X.XSS.Protection"},
]

# Paths that should NOT be fully CSRF-exempt (high-risk admin paths)
_SUSPICIOUS_CSRF_EXEMPTIONS = [
    "/api/v1/admin",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
]


def _read_source(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _check_middleware(source: str) -> Tuple[List[Dict[str, Any]], float]:
    """Check which required middleware is registered. Returns findings + coverage score."""
    findings = []
    found = 0
    for mw in _REQUIRED_MIDDLEWARE:
        present = bool(re.search(mw["pattern"], source))
        if not present:
            findings.append({
                "type":    "missing_middleware",
                "name":    mw["name"],
                "weight":  mw["weight"],
                "message": f"Middleware '{mw['name']}' not found in gateway",
            })
        else:
            found += 1

    coverage = found / max(len(_REQUIRED_MIDDLEWARE), 1)
    return findings, coverage


def _check_security_headers(source: str) -> List[Dict[str, Any]]:
    """Check that required security headers are set in middleware."""
    findings = []
    for hdr in _REQUIRED_HEADERS:
        if not re.search(hdr["pattern"], source, re.IGNORECASE):
            findings.append({
                "type":    "missing_security_header",
                "name":    hdr["name"],
                "weight":  0.50,
                "message": f"Header '{hdr['name']}' not set in security_headers middleware",
            })
    return findings


def _check_csrf_exemptions(csrf_source: str) -> List[Dict[str, Any]]:
    """Flag suspicious CSRF exemptions."""
    findings = []
    for path in _SUSPICIOUS_CSRF_EXEMPTIONS:
        pattern = re.escape(path)
        if re.search(pattern, csrf_source):
            findings.append({
                "type":    "suspicious_csrf_exemption",
                "name":    path,
                "weight":  0.70,
                "message": f"Path '{path}' is CSRF-exempt — review if intentional",
            })
    return findings


def _build_aegis_proof(
    mw_coverage: float,
    findings: List[Dict[str, Any]],
    total_checks: int,
) -> Dict[str, Any]:
    """
    Build LinearProofSystem proof:
    statement = "aegis_security_posture:{checks}:{findings_count}"
    witness = [mw_coverage, findings_count, total_risk]
    """
    total_risk = sum(f.get("weight", 0) for f in findings)
    findings_count = len(findings)

    if _HAS_LML:
        witness = LinearVector([  # type: ignore
            Decimal(str(round(mw_coverage, 12))),
            Decimal(str(findings_count)),
            Decimal(str(round(total_risk, 6))),
        ])
        ps = LinearProofSystem()  # type: ignore
        proof = ps.create_linear_proof(
            statement=f"aegis_security_posture:{total_checks}:{findings_count}",
            witness=witness,
        )
        return {
            "statement":    proof["statement"],
            "proof_hash":   proof["proof_hash"],
            "mw_coverage":  round(mw_coverage, 6),
            "total_risk":   round(total_risk, 6),
            "complexity":   "O(√N)",
            "linear_math":  True,
        }

    chain = f"{mw_coverage:.6f}|{findings_count}|{total_risk:.6f}"
    return {
        "proof_hash":  hashlib.sha256(chain.encode()).hexdigest(),
        "mw_coverage": round(mw_coverage, 6),
        "total_risk":  round(total_risk, 6),
        "linear_math": False,
    }


class AegisAdapter:
    """
    Real security-posture adapter for the AegisAgent.

    Usage:
        adapter = AegisAdapter()
        result = adapter.validate(
            gateway_path="/project/api/gateway.py",
            security_headers_path="/project/api/middleware/security_headers.py",
            csrf_path="/project/api/middleware/csrf_protection.py",
        )
    """

    def validate(
        self,
        gateway_path: Optional[str] = None,
        security_headers_path: Optional[str] = None,
        csrf_path: Optional[str] = None,
        # Accept pre-loaded sources for testing
        gateway_source: Optional[str] = None,
        security_headers_source: Optional[str] = None,
        csrf_source: Optional[str] = None,
    ) -> Dict[str, Any]:
        gw_src    = gateway_source    or (gateway_path    and _read_source(gateway_path))    or ""
        sec_src   = security_headers_source or (security_headers_path and _read_source(security_headers_path)) or ""
        csrf_src  = csrf_source       or (csrf_path       and _read_source(csrf_path))       or ""

        # If only gateway source provided, search all patterns in it
        combined = gw_src + "\n" + sec_src + "\n" + csrf_src

        mw_findings, mw_coverage = _check_middleware(gw_src or combined)
        hdr_findings = _check_security_headers(sec_src or combined)
        csrf_findings = _check_csrf_exemptions(csrf_src or combined)

        all_findings = mw_findings + hdr_findings + csrf_findings
        total_checks = len(_REQUIRED_MIDDLEWARE) + len(_REQUIRED_HEADERS)
        proof = _build_aegis_proof(mw_coverage, all_findings, total_checks)

        total_risk = proof["total_risk"]
        severity = (
            "CRITICAL" if total_risk >= 3.0 else
            "HIGH"     if total_risk >= 1.5 else
            "MEDIUM"   if total_risk >= 0.5 else
            "LOW"
        )

        by_type: Dict[str, int] = {}
        for f in all_findings:
            by_type[f["type"]] = by_type.get(f["type"], 0) + 1

        return {
            "adapter":          "AegisAdapter",
            "mw_coverage":      round(mw_coverage, 6),
            "findings":         all_findings,
            "findings_count":   len(all_findings),
            "by_type":          by_type,
            "severity":         severity,
            "proof":            proof,
            "complexity":       "O(√N)",
            "linear_math_lib":  _HAS_LML,
        }


def validate_security_posture(
    gateway_path: Optional[str] = None,
    security_headers_path: Optional[str] = None,
    csrf_path: Optional[str] = None,
    **kwargs: str,
) -> Dict[str, Any]:
    """Convenience wrapper: AegisAdapter().validate(...)"""
    return AegisAdapter().validate(
        gateway_path=gateway_path,
        security_headers_path=security_headers_path,
        csrf_path=csrf_path,
        **kwargs,
    )
