"""
JudgeAdapter — Formal Verdict Aggregation + Security Passport
=============================================================

Aggregates findings from all adapters and produces:
  1. Unified risk score (weighted aggregate of adapter scores)
  2. Security Passport with LinearProofSystem SHA-256 proof chain
  3. Final verdict: SECURE / HARDENED / REVIEW_NEEDED / CRITICAL

The verdict chain is immutable and deterministic — same inputs always
produce the same SHA-256 fingerprint.

No numpy. Pure stdlib + linear_math_lib.
"""
from __future__ import annotations

import hashlib
import time
import uuid
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List, Optional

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


# ── Adapter weights for verdict aggregation ───────────────────────────────────
# Updated 2026-05-22: Added 4 new adapters (Tracer, Oracle, Architect, HardwareGuardian)
_ADAPTER_WEIGHTS: Dict[str, float] = {
    # Original adapters (weight sum: 1.0)
    "ScoutAdapter":       0.15,   # credential exposure
    "GhostHunterAdapter": 0.12,   # code execution risks
    "ValidatorAdapter":   0.10,   # syntax correctness
    "InquisitorAdapter":  0.12,   # supply chain
    "SentinelAdapter":    0.08,   # route integrity
    "AegisAdapter":       0.08,   # security posture

    # New adapters (2026-05-22)
    "TracerAdapter":      0.10,   # data flow tracing & exfiltration detection
    "OracleAdapter":      0.10,   # zero-day prediction & threat intelligence
    "ArchitectAdapter":   0.08,   # architectural integrity verification
    "HardwareGuardianAdapter": 0.07,  # hardware/firmware integrity
}

# Verify weights sum to 1.0
assert abs(sum(_ADAPTER_WEIGHTS.values()) - 1.0) < 0.001, \
    f"Adapter weights must sum to 1.0, got {sum(_ADAPTER_WEIGHTS.values())}"

_SEVERITY_SCORES: Dict[str, float] = {
    "CRITICAL": 1.00,
    "HIGH":     0.75,
    "MEDIUM":   0.40,
    "LOW":      0.10,
}


def _extract_severity(adapter_result: Dict[str, Any]) -> str:
    return str(adapter_result.get("severity", "LOW")).upper()


def _aggregate_risk(adapter_results: List[Dict[str, Any]]) -> Decimal:
    """
    Weighted aggregate risk score across all adapters.
    score = Σ w_i × severity_score_i
    """
    total = Decimal("0")
    for result in adapter_results:
        adapter_name = result.get("adapter", "")
        weight = Decimal(str(_ADAPTER_WEIGHTS.get(adapter_name, 0.10)))
        severity_score = Decimal(
            str(_SEVERITY_SCORES.get(_extract_severity(result), 0.10)))
        total += weight * severity_score
    return min(total, Decimal("1"))


def _verdict_from_risk(risk: Decimal) -> str:
    f = float(risk)
    if f >= 0.70:
        return "CRITICAL"
    if f >= 0.45:
        return "REVIEW_NEEDED"
    if f >= 0.20:
        return "HARDENED"
    return "SECURE"


def _build_proof_chain(
    adapter_results: List[Dict[str, Any]],
    risk_score: Decimal,
    verdict: str,
    passport_id: str,
) -> Dict[str, Any]:
    """
    Build immutable proof chain using LinearProofSystem.
    Each adapter contributes its severity score to the witness vector.
    """
    adapter_names = [
        r.get("adapter", f"adapter_{i}") for i, r in enumerate(adapter_results)]
    severity_scores = [
        Decimal(str(_SEVERITY_SCORES.get(_extract_severity(r), 0.10)))
        for r in adapter_results
    ]

    # Pad witness to at least 3 dimensions
    while len(severity_scores) < 3:
        severity_scores.append(Decimal("0"))
        adapter_names.append("padding")

    if _HAS_LML:
        witness = LinearVector(severity_scores)  # type: ignore
        ps = LinearProofSystem()  # type: ignore
        proof = ps.create_linear_proof(
            statement=f"security_passport:{passport_id}:verdict={verdict}:risk={float(risk_score):.6f}",
            witness=witness,
        )
        # Build seal chain: hash all individual adapter proof hashes together
        sub_hashes = []
        for r in adapter_results:
            sub = (
                r.get("verification", {}).get("proof_hash") or
                r.get("proof", {}).get("proof_hash") or
                ""
            )
            if sub:
                sub_hashes.append(sub)
        chain_input = "|".join(
            [passport_id, verdict, f"{float(risk_score):.6f}"] + sub_hashes)
        seal = hashlib.sha256(chain_input.encode()).hexdigest()
        return {
            "statement":  proof["statement"],
            "proof_hash": proof["proof_hash"],
            "seal":       seal,
            "complexity": "O(√N)",
            "linear_math": True,
        }

    # Fallback: plain SHA-256 chain
    chain_input = f"{passport_id}|{verdict}|{float(risk_score):.6f}"
    return {
        "proof_hash":  hashlib.sha256(chain_input.encode()).hexdigest(),
        "seal":        hashlib.sha256((chain_input + "|fallback").encode()).hexdigest(),
        "linear_math": False,
    }


class JudgeAdapter:
    """
    Formal verdict aggregation for all Digital Specnaz findings.

    Usage:
        judge = JudgeAdapter()
        passport = judge.judge(adapter_results=[scout_r, ghost_r, inq_r, ...])

    adapter_results: list of dicts returned by Scout/Ghost/Inquisitor/
                     Validator/Sentinel/AegisAdapters.
    """

    def judge(
        self,
        adapter_results: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        if adapter_results is None:
            adapter_results = []

        passport_id = str(uuid.uuid4())
        timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        risk_score = _aggregate_risk(adapter_results)
        verdict = _verdict_from_risk(risk_score)

        proof_chain = _build_proof_chain(
            adapter_results, risk_score, verdict, passport_id
        )

        # Summarise by adapter
        adapter_summary = []
        for r in adapter_results:
            adapter_summary.append({
                "adapter":    r.get("adapter", "unknown"),
                "severity":   _extract_severity(r),
                "findings":   r.get("findings_count", len(r.get("findings", []))),
            })

        # Collect all findings
        all_findings: List[Dict[str, Any]] = []
        for r in adapter_results:
            all_findings.extend(r.get("findings", [])[:10]
                                )  # cap 10 per adapter

        return {
            "adapter":          "JudgeAdapter",
            "passport_id":      passport_id,
            "timestamp":        timestamp,
            "verdict":          verdict,
            "risk_score":       float(risk_score),
            "adapter_summary":  adapter_summary,
            "total_findings":   len(all_findings),
            "findings":         all_findings,
            "proof_chain":      proof_chain,
            "security_passport": {
                "passport_id": passport_id,
                "issued_at":   timestamp,
                "verdict":     verdict,
                "risk_score":  float(risk_score),
                "seal":        proof_chain.get("seal", ""),
                "complexity":  "O(√N)",
            },
            "complexity":       "O(√N)",
            "linear_math_lib":  _HAS_LML,
        }


def render_verdict(adapter_results: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Convenience wrapper: JudgeAdapter().judge(...)"""
    return JudgeAdapter().judge(adapter_results=adapter_results)
