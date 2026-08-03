"""
ConstitutionVerifier — ІСТИНІ 4-Level Constitution Enforcement
==============================================================
Invented by Mironov Mykhailo Viktorovych (ІСТИНИ project, 2026-03-02).

NOTE — distinct from `constitutional_verifier.py` (note spelling):
  - constitution_verifier.py  (this file)  → ІСТИНІ Level 1-4 (production)
  - constitutional_verifier.py (older)     → Tier 1-4 Compliance Audit
                                            (standalone, not imported)
See header of `constitutional_verifier.py` for full disambiguation table.

Core insight from ІСТИНИ/CERTIFICATE_OF_TRUTH.md:
  The ІСТИНІ Constitution defines four inviolable safety levels, ordered
  by foundational criticality (Level 1 is the most fundamental):

    Level 1 — Zero-State Integrity
        zero_state_integrity_loss: state machine reaches undefined zero-state

    Level 2 — Memory Safety Proof
        null_pointer_dereference:  NULL dereference without guard
        memory_boundary_breach:    array/buffer out-of-bounds access

    Level 3 — Logical Invariance
        logic_invariant_violation: core invariant broken
        predicate_inconsistency:   predicate logic contradicts state
        integer_overflow_risk:     unchecked integer arithmetic overflow

    Level 4 — Infinite Loop Immunity
        infinite_loop_risk:        unbounded loop with no guaranteed exit
        race_condition_pattern:    concurrent access without synchronization

  Verdict: "CONSTITUTIONAL" if no violations at any level.
           "LEVEL_N_VIOLATED" where N = lowest violated level index
           (most fundamental breach takes precedence).

  Level scores:
    Each level score = max severity among violations at that level (0.0 if none).

  proof_seal:
    SHA-256(f"{verdict}:{json.dumps(level_scores, sort_keys=True)}:{n_findings}")

Mathematical connection to FractalGeometryOperator (session 179):
  harmonic_score is computed from len(all findings) and embedded in the
  ConstitutionReport — provides a single [0,1) quality measure that
  combines structural size with harmonic completeness.

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# 4-Level Constitution mapping
# ---------------------------------------------------------------------------

CONSTITUTION: Dict[str, int] = {
    # Level 1 — Zero-State Integrity
    "zero_state_integrity_loss":   1,
    # Level 2 — Memory Safety Proof
    "null_pointer_dereference":    2,
    "memory_boundary_breach":      2,
    # Level 3 — Logical Invariance
    "logic_invariant_violation":   3,
    "predicate_inconsistency":     3,
    "integer_overflow_risk":       3,
    # Level 4 — Infinite Loop Immunity
    "infinite_loop_risk":          4,
    "race_condition_pattern":      4,
}

LEVEL_NAMES: Dict[int, str] = {
    1: "Zero-State Integrity",
    2: "Memory Safety Proof",
    3: "Logical Invariance",
    4: "Infinite Loop Immunity",
}

# ---------------------------------------------------------------------------
# Lazy-load FractalGeometryOperator
# ---------------------------------------------------------------------------

_CORE_DIR = Path(__file__).resolve().parent

try:
    _sg_spec = importlib.util.spec_from_file_location(
        "fractal_geometry", _CORE_DIR / "fractal_geometry.py"
    )
    _sg_mod = importlib.util.module_from_spec(_sg_spec)    # type: ignore[arg-type]
    _sg_spec.loader.exec_module(_sg_mod)                   # type: ignore[union-attr]
    _HAS_FRACTAL = True
except Exception:
    _sg_mod    = None  # type: ignore[assignment]
    _HAS_FRACTAL = False


def _harmonic_score(n: int) -> float:
    """Delegate to FractalGeometryOperator.harmonic_score; fallback to 0.0."""
    if _HAS_FRACTAL:
        return _sg_mod.harmonic_score(n)  # type: ignore[union-attr]
    return 0.0


# ---------------------------------------------------------------------------
# ConstitutionReport
# ---------------------------------------------------------------------------

class ConstitutionReport:
    """
    Immutable result from ConstitutionVerifier.verify().

    Fields
    ------
    verdict                  : "CONSTITUTIONAL" | "LEVEL_N_VIOLATED"
    primary_violation_level  : 0 = none, 1–4 = lowest violated level
    level_scores             : {1: float, 2: float, 3: float, 4: float}
                               max severity per level (0.0 if no violations)
    violations_by_level      : {1: [...], 2: [...], 3: [...], 4: [...]}
    total_findings           : total number of findings processed
    harmonic_score           : FractalGeometryOperator score for total_findings
    proof_seal               : SHA-256(verdict:level_scores_json:n_findings)
    deterministic            : always True
    """

    __slots__ = (
        "verdict",
        "primary_violation_level",
        "level_scores",
        "violations_by_level",
        "total_findings",
        "harmonic_score",
        "proof_seal",
        "deterministic",
    )

    def __init__(
        self,
        verdict: str,
        primary_violation_level: int,
        level_scores: Dict[int, float],
        violations_by_level: Dict[int, List[Dict]],
        total_findings: int,
        harmonic_score: float,
        proof_seal: str,
    ) -> None:
        self.verdict                 = verdict
        self.primary_violation_level = primary_violation_level
        self.level_scores            = level_scores
        self.violations_by_level     = violations_by_level
        self.total_findings          = total_findings
        self.harmonic_score          = harmonic_score
        self.proof_seal              = proof_seal
        self.deterministic           = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict":                  self.verdict,
            "primary_violation_level":  self.primary_violation_level,
            "level_scores":             self.level_scores,
            "violations_by_level":      self.violations_by_level,
            "total_findings":           self.total_findings,
            "harmonic_score":           self.harmonic_score,
            "proof_seal":               self.proof_seal,
            "deterministic":            self.deterministic,
        }


# ---------------------------------------------------------------------------
# ConstitutionVerifier
# ---------------------------------------------------------------------------

class ConstitutionVerifier:
    """
    Verifies a set of findings against the ІСТИНІ 4-Level Constitution.

    Usage:
        verifier = ConstitutionVerifier()
        findings = oracle.generate_findings(code_text)
        report   = verifier.verify(findings)
        print(report.verdict)   # "CONSTITUTIONAL" or "LEVEL_N_VIOLATED"
        print(report.proof_seal)
    """

    def level_of(self, attack_type: str) -> int:
        """
        Return the Constitution level (1–4) for a known attack type.
        Returns 0 for unknown/unclassified types.
        """
        return CONSTITUTION.get(attack_type, 0)

    def verify(self, findings: List[Dict[str, Any]]) -> ConstitutionReport:
        """
        Classify findings by Constitution level and produce a ConstitutionReport.

        Parameters
        ----------
        findings : list of dicts, each with at least:
            - "finding_type" (str) — maps to CONSTITUTION
            - "severity"     (float, optional) — in [0, 1]

        Returns
        -------
        ConstitutionReport with verdict, level_scores, violations, proof_seal.
        """
        # Initialise per-level accumulators
        level_scores: Dict[int, float] = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
        violations_by_level: Dict[int, List[Dict]] = {1: [], 2: [], 3: [], 4: []}

        for finding in findings:
            ftype    = str(finding.get("finding_type", ""))
            severity = float(finding.get("severity", 0.0))
            level    = CONSTITUTION.get(ftype, 0)
            if level == 0:
                continue
            violations_by_level[level].append(finding)
            if severity > level_scores[level]:
                level_scores[level] = severity

        # Determine primary (most fundamental) violated level
        violated_levels = [lvl for lvl, score in level_scores.items() if score > 0.0]
        if violated_levels:
            primary = min(violated_levels)  # lowest index = most critical
            verdict = f"LEVEL_{primary}_VIOLATED"
        else:
            primary = 0
            verdict = "CONSTITUTIONAL"

        n_findings   = len(findings)
        h_score      = _harmonic_score(n_findings)
        proof_seal   = self._build_seal(verdict, level_scores, n_findings)

        return ConstitutionReport(
            verdict=verdict,
            primary_violation_level=primary,
            level_scores=level_scores,
            violations_by_level=violations_by_level,
            total_findings=n_findings,
            harmonic_score=h_score,
            proof_seal=proof_seal,
        )

    def describe(self) -> Dict[str, Any]:
        """Return diagnostic description of this verifier."""
        return {
            "verifier":    "ConstitutionVerifier",
            "levels":      LEVEL_NAMES,
            "constitution": CONSTITUTION,
            "verdict_logic": "CONSTITUTIONAL | LEVEL_N_VIOLATED (N = min violated level)",
            "proof_seal":  "SHA-256(verdict:level_scores_json:n_findings)",
            "deterministic": True,
            "has_fractal_geometry": _HAS_FRACTAL,
        }

    # -------------------------------------------------------------------------

    @staticmethod
    def _build_seal(
        verdict: str,
        level_scores: Dict[int, float],
        n_findings: int,
    ) -> str:
        scores_json = json.dumps(
            {str(k): repr(v) for k, v in sorted(level_scores.items())},
            sort_keys=True,
        )
        raw = f"{verdict}:{scores_json}:{n_findings}"
        return hashlib.sha256(raw.encode()).hexdigest()
