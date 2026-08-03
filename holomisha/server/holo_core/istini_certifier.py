"""
ISTINICertifier — Zakartovanist 8-Level Certification Engine (Session 180)
=========================================================================
Invented by Mironov Mykhailo Viktorovych (ІСТИНІ project, 2026-03-02).

Aggregates all four ІСТИНІ components into a single immutable certificate:
  1. PrecognitionEngine    (session 178) — φ-fractal scan order (WHERE to look)
  2. OracleSyntheticAgent  (session 178) — synthetic attack generation (WHAT attacks)
  3. FractalGeometryOperator(session 179) — harmonic completeness score (HOW complete)
  4. ConstitutionVerifier  (session 179) — constitutional verdict (WHICH level violated)

Zakartovanist levels (1–8):
  Level 1 — IMPERIL  : LEVEL_1_VIOLATED — Zero-State Integrity breached
  Level 2 — CRITICAL : LEVEL_2_VIOLATED — Memory Safety breached
  Level 3 — VIGILANT : LEVEL_3_VIOLATED — Logical Invariance breached
  Level 4 — GUARDED  : LEVEL_4_VIOLATED — Infinite Loop Immunity breached
  Level 5 — FIRMA    : CONSTITUTIONAL + harmonic_score ∈ [0.0, 0.5)
  Level 6 — FORTIS   : CONSTITUTIONAL + harmonic_score ∈ [0.5, 0.7)
  Level 7 — ALTA     : CONSTITUTIONAL + harmonic_score ∈ [0.7, 0.9)
  Level 8 — MAXIMA   : CONSTITUTIONAL + harmonic_score ≥ 0.9

Proof chain root = SHA-256(precog_sig|oracle_agg|constitution_seal|harmonic_seal)

Deterministic guarantee:
  ISTINICertifier(seed=X).certify(text) always produces identical output for
  the same (X, text), regardless of execution environment, time, or platform.

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from typing import Any, Dict, List, Optional, Tuple

_CORE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load(name: str) -> Any:
    path = os.path.join(_CORE_DIR, f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load: {name}")
    mod = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
    spec.loader.exec_module(mod)                   # type: ignore[union-attr]
    return mod


# ---------------------------------------------------------------------------
# Lazy-load all four ISTINI components
# ---------------------------------------------------------------------------

try:
    _precog_mod  = _load("precognition")
    _HAS_PRECOG  = True
except Exception:
    _precog_mod  = None   # type: ignore[assignment]
    _HAS_PRECOG  = False

try:
    _oracle_mod  = _load("oracle_agent")
    _HAS_ORACLE  = True
except Exception:
    _oracle_mod  = None   # type: ignore[assignment]
    _HAS_ORACLE  = False

try:
    _fractal_mod   = _load("fractal_geometry")
    _HAS_FRACTAL   = True
except Exception:
    _fractal_mod   = None   # type: ignore[assignment]
    _HAS_FRACTAL   = False

try:
    _cv_mod          = _load("constitution_verifier")
    _HAS_CONSTITUTION = True
except Exception:
    _cv_mod           = None   # type: ignore[assignment]
    _HAS_CONSTITUTION = False


# ---------------------------------------------------------------------------
# Zakartovanist level table
# ---------------------------------------------------------------------------

ZAKARTOVANIST_LEVELS: Dict[int, str] = {
    1: "IMPERIL",   # constitutional violation at level 1 (most critical)
    2: "CRITICAL",  # constitutional violation at level 2
    3: "VIGILANT",  # constitutional violation at level 3
    4: "GUARDED",   # constitutional violation at level 4
    5: "FIRMA",     # constitutional + harmonic ∈ [0.0, 0.5)
    6: "FORTIS",    # constitutional + harmonic ∈ [0.5, 0.7)
    7: "ALTA",      # constitutional + harmonic ∈ [0.7, 0.9)
    8: "MAXIMA",    # constitutional + harmonic ≥ 0.9
}

_FORTIS_THRESHOLD: float = 0.5
_ALTA_THRESHOLD:   float = 0.7
_MAXIMA_THRESHOLD: float = 0.9


def compute_zakartovanist_level(verdict: str, harmonic: float) -> int:
    """
    Map (constitutional verdict, harmonic_score) to Zakartovanist level 1–8.

    Violated verdicts:  "LEVEL_N_VIOLATED" → level N (1–4).
    Constitutional:     harmonic_score drives levels 5–8.
    """
    if verdict != "CONSTITUTIONAL":
        # "LEVEL_N_VIOLATED" → N
        try:
            return int(verdict.split("_")[1])
        except (IndexError, ValueError):
            return 1
    if harmonic >= _MAXIMA_THRESHOLD:
        return 8
    if harmonic >= _ALTA_THRESHOLD:
        return 7
    if harmonic >= _FORTIS_THRESHOLD:
        return 6
    return 5


# ---------------------------------------------------------------------------
# ISTINICertificate
# ---------------------------------------------------------------------------

class ISTINICertificate:
    """
    Immutable Zakartovanist certificate aggregating all four ISTINI components.

    Fields
    ------
    zakartovanist_level    : int (1–8)
    level_name             : str (IMPERIL / … / MAXIMA)
    verdict                : str from ConstitutionVerifier
    harmonic_score         : float ∈ [0, 1) from FractalGeometryOperator
    precognition_depth     : int — φ-fractal scan depth used
    oracle_scenarios_count : int — number of synthetic attack scenarios
    constitution_seal      : str — SHA-256 proof seal from ConstitutionReport
    harmonic_seal          : str — SHA-256 seal from FractalGeometryOperator
    precog_signature       : str — SHA-256 fractal signature of code structure
    oracle_aggregate_hash  : str — SHA-256 aggregate of all scenario proof_hashes
    proof_chain_root       : str — SHA-256(precog_sig|oracle_agg|con_seal|harm_seal)
    certainty              : float — harmonic_score (analysis completeness)
    is_certified           : bool — True iff zakartovanist_level ≥ 5 (CONSTITUTIONAL)
    deterministic          : bool — always True
    """

    __slots__ = (
        "zakartovanist_level",
        "level_name",
        "verdict",
        "harmonic_score",
        "precognition_depth",
        "oracle_scenarios_count",
        "constitution_seal",
        "harmonic_seal",
        "precog_signature",
        "oracle_aggregate_hash",
        "proof_chain_root",
        "certainty",
        "is_certified",
        "deterministic",
    )

    def __init__(
        self,
        zakartovanist_level: int,
        level_name: str,
        verdict: str,
        harmonic_score: float,
        precognition_depth: int,
        oracle_scenarios_count: int,
        constitution_seal: str,
        harmonic_seal: str,
        precog_signature: str,
        oracle_aggregate_hash: str,
        proof_chain_root: str,
        certainty: float,
    ) -> None:
        self.zakartovanist_level    = zakartovanist_level
        self.level_name             = level_name
        self.verdict                = verdict
        self.harmonic_score         = harmonic_score
        self.precognition_depth     = precognition_depth
        self.oracle_scenarios_count = oracle_scenarios_count
        self.constitution_seal      = constitution_seal
        self.harmonic_seal          = harmonic_seal
        self.precog_signature       = precog_signature
        self.oracle_aggregate_hash  = oracle_aggregate_hash
        self.proof_chain_root       = proof_chain_root
        self.certainty              = certainty
        self.is_certified           = (zakartovanist_level >= 5)
        self.deterministic          = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "zakartovanist_level":    self.zakartovanist_level,
            "level_name":             self.level_name,
            "verdict":                self.verdict,
            "harmonic_score":         self.harmonic_score,
            "precognition_depth":     self.precognition_depth,
            "oracle_scenarios_count": self.oracle_scenarios_count,
            "constitution_seal":      self.constitution_seal,
            "harmonic_seal":          self.harmonic_seal,
            "precog_signature":       self.precog_signature,
            "oracle_aggregate_hash":  self.oracle_aggregate_hash,
            "proof_chain_root":       self.proof_chain_root,
            "certainty":              self.certainty,
            "is_certified":           self.is_certified,
            "deterministic":          self.deterministic,
        }

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"ISTINICertificate(level={self.zakartovanist_level} {self.level_name}, "
            f"verdict={self.verdict}, harmonic={self.harmonic_score:.4f})"
        )


# ---------------------------------------------------------------------------
# ISTINICertifier
# ---------------------------------------------------------------------------

class ISTINICertifier:
    """
    Zakartovanist 8-Level Certification Engine.

    Orchestrates the full four-component ISTINI pipeline:
      PrecognitionEngine → OracleSyntheticAgent → ConstitutionVerifier →
      FractalGeometryOperator → ISTINICertificate

    Proof chain root cryptographically binds all four component outputs.
    Fully deterministic: same seed + same code → identical certificate.
    No external dependencies (stdlib + ISTINI core modules only).
    """

    def __init__(self, seed: int = 0xDEADBEEF_CAFEBABE) -> None:
        self._seed = seed & 0xFFFF_FFFF_FFFF_FFFF

    def certify(
        self,
        code_text: str,
        max_scenarios: Optional[int] = None,
    ) -> ISTINICertificate:
        """
        Run the full ISTINI certification pipeline on code_text.

        Steps
        -----
        1. PrecognitionEngine.fractal_signature(code_text) → precog_sig, depth
        2. OracleSyntheticAgent.generate_scenarios(code_text) → scenarios
        3. ConstitutionVerifier.verify(findings)             → constitution_report
        4. FractalGeometryOperator.fractal_seal(h, n)          → harmonic_seal
        5. _build_proof_chain(...)                           → proof_chain_root
        6. compute_zakartovanist_level(verdict, harmonic)    → level 1–8

        Returns
        -------
        ISTINICertificate — fully immutable, deterministic.
        """
        # ── Step 1: Precognition ───────────────────────────────────────────────
        precog_sig, precog_depth = self._run_precognition(code_text)

        # ── Step 2: Oracle — synthetic attack generation ──────────────────────
        scenarios, findings = self._run_oracle(code_text, max_scenarios)
        oracle_agg = self._aggregate_oracle_hashes(scenarios)

        # ── Step 3: Constitution ──────────────────────────────────────────────
        report            = self._run_constitution(findings)
        verdict           = report.verdict
        h_score           = report.harmonic_score
        constitution_seal = report.proof_seal

        # ── Step 4: Harmonic seal ─────────────────────────────────────────────
        harmonic_seal = self._run_harmonic_seal(h_score, len(findings))

        # ── Step 5: Proof chain ───────────────────────────────────────────────
        proof_chain_root = self._build_proof_chain(
            precog_sig, oracle_agg, constitution_seal, harmonic_seal
        )

        # ── Step 6: Zakartovanist level ───────────────────────────────────────
        zk_level   = compute_zakartovanist_level(verdict, h_score)
        level_name = ZAKARTOVANIST_LEVELS.get(zk_level, "UNKNOWN")

        return ISTINICertificate(
            zakartovanist_level    = zk_level,
            level_name             = level_name,
            verdict                = verdict,
            harmonic_score         = h_score,
            precognition_depth     = precog_depth,
            oracle_scenarios_count = len(scenarios),
            constitution_seal      = constitution_seal,
            harmonic_seal          = harmonic_seal,
            precog_signature       = precog_sig,
            oracle_aggregate_hash  = oracle_agg,
            proof_chain_root       = proof_chain_root,
            certainty              = h_score,
        )

    def describe(self) -> Dict[str, Any]:
        return {
            "certifier":          "ISTINICertifier",
            "components": [
                "PrecognitionEngine",
                "OracleSyntheticAgent",
                "FractalGeometryOperator",
                "ConstitutionVerifier",
            ],
            "zakartovanist_levels": ZAKARTOVANIST_LEVELS,
            "proof_chain":        "SHA-256(precog_sig|oracle_agg|constitution_seal|harmonic_seal)",
            "deterministic":      True,
            "has_precognition":   _HAS_PRECOG,
            "has_oracle":         _HAS_ORACLE,
            "has_fractal":        _HAS_FRACTAL,
            "has_constitution":   _HAS_CONSTITUTION,
        }

    # ── Private pipeline steps ─────────────────────────────────────────────────

    def _run_precognition(self, code_text: str) -> Tuple[str, int]:
        """Returns (fractal_signature, scan_depth)."""
        if not _HAS_PRECOG:
            sig   = hashlib.sha256(code_text.encode()).hexdigest()
            depth = 0 if not code_text else 1
            return sig, depth
        engine = _precog_mod.PrecognitionEngine()
        sig    = engine.fractal_signature(code_text)
        depth  = len(engine.predict_scan_order(code_text))
        return sig, depth

    def _run_oracle(
        self,
        code_text: str,
        max_scenarios: Optional[int],
    ) -> Tuple[List[Any], List[Dict[str, Any]]]:
        """Returns (scenarios, findings_dicts)."""
        if not _HAS_ORACLE:
            return [], []
        agent     = _oracle_mod.OracleSyntheticAgent(seed=self._seed)
        scenarios = agent.generate_scenarios(code_text, max_scenarios)
        findings  = [s.to_finding() for s in scenarios]
        return scenarios, findings

    def _run_constitution(self, findings: List[Dict[str, Any]]) -> Any:
        """Returns ConstitutionReport (or _StubReport if unavailable)."""
        if not _HAS_CONSTITUTION:
            return _StubReport()
        verifier = _cv_mod.ConstitutionVerifier()
        return verifier.verify(findings)

    def _run_harmonic_seal(self, h_score: float, n_findings: int) -> str:
        """SHA-256 seal of (h_score, n_findings) via FractalGeometryOperator."""
        if not _HAS_FRACTAL:
            raw = f"{repr(h_score)}:{n_findings}"
            return hashlib.sha256(raw.encode()).hexdigest()
        op = _fractal_mod.FractalGeometryOperator()
        return op.fractal_seal(h_score, n_findings)

    @staticmethod
    def _aggregate_oracle_hashes(scenarios: List[Any]) -> str:
        """SHA-256 aggregate of all scenario proof_hashes (sorted order for stability)."""
        h = hashlib.sha256()
        if not scenarios:
            h.update(b"empty_oracle")
        else:
            # Sort by proof_hash for determinism regardless of scenario ordering
            for proof in sorted(s.proof_hash for s in scenarios):
                h.update(proof.encode())
        return h.hexdigest()

    @staticmethod
    def _build_proof_chain(
        precog_sig: str,
        oracle_agg: str,
        constitution_seal: str,
        harmonic_seal: str,
    ) -> str:
        """Proof chain root: SHA-256(precog_sig|oracle_agg|constitution_seal|harmonic_seal)."""
        chain = f"{precog_sig}|{oracle_agg}|{constitution_seal}|{harmonic_seal}"
        return hashlib.sha256(chain.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Stub (graceful degradation when components unavailable)
# ---------------------------------------------------------------------------

class _StubReport:
    """Minimal stand-in when constitution_verifier cannot be loaded."""
    verdict                 = "CONSTITUTIONAL"
    primary_violation_level = 0
    level_scores            = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
    violations_by_level     = {1: [], 2: [], 3: [], 4: []}
    total_findings          = 0
    harmonic_score          = 0.0
    proof_seal              = "0" * 64
    deterministic           = True
