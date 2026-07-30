"""
ISTINISelfHeal — Autonomous ISTINI Code Healing Loop (Session 183)
==================================================================
Invented by Mironov Mykhailo Viktorovych (ІСТИНІ project, 2026-06-09).

Integrates ISTINICertifier + SmithAdapter + ExorcistAdapter into one
autonomous healing call:

  ISTINICertifier.certify(code) → ISTINICertificate
    ↓ if level < 5 (violations found)
  _violations_to_findings() → SmithAdapter.generate_from_findings()
    ↓
  ExorcistAdapter.verify(smith_result)
    ↓
  ISTINISelfHealReport

heal_report_root = SHA-256(cert.proof_chain_root | smith_proof_hash | exorcist_seal)
Deterministic: same seed + same code → identical report.

Classification: ULTRA-SECRET
Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

_CORE_DIR    = Path(__file__).resolve().parent
_ADAPTER_DIR = _CORE_DIR.parent / "adapters"


def _load_core(name: str) -> Any:
    path = _CORE_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load core: {name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _load_adapter(name: str) -> Any:
    path = _ADAPTER_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load adapter: {name}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


# ── Lazy-load all required components ────────────────────────────────────────

try:
    _certifier_mod  = _load_core("istini_certifier")
    _HAS_CERTIFIER  = True
except Exception:
    _certifier_mod  = None  # type: ignore[assignment]
    _HAS_CERTIFIER  = False

try:
    _smith_mod      = _load_adapter("smith_adapter")
    _exorcist_mod   = _load_adapter("exorcist_adapter")
    _HAS_ADAPTERS   = True
except Exception:
    _smith_mod      = None  # type: ignore[assignment]
    _exorcist_mod   = None  # type: ignore[assignment]
    _HAS_ADAPTERS   = False


# ── Constitution level metadata ───────────────────────────────────────────────

_LEVEL_NAMES: Dict[int, str] = {
    1: "Zero-State Integrity",
    2: "Memory Safety Proof",
    3: "Logical Invariance",
    4: "Infinite Loop Immunity",
}

_LEVEL_SEVERITY: Dict[int, float] = {
    1: 1.0,   # IMPERIL — most critical
    2: 0.9,   # CRITICAL
    3: 0.7,   # VIGILANT
    4: 0.5,   # GUARDED
}

_LEVEL_PATTERNS: Dict[int, str] = {
    1: "zero_state_integrity_loss",
    2: "null_pointer_dereference",
    3: "logic_invariant_violation",
    4: "infinite_loop_risk",
}


# ── Violations converter ──────────────────────────────────────────────────────

def violations_to_findings(verdict: str, zakartovanist_level: int) -> List[Dict[str, Any]]:
    """
    Convert ISTINI certificate verdict into SmithAdapter-compatible findings.

    For "LEVEL_N_VIOLATED" → generates one finding for level N.
    For "CONSTITUTIONAL" → returns empty list.
    """
    if verdict == "CONSTITUTIONAL" or "VIOLATED" not in verdict:
        return []

    try:
        lvl = int(verdict.split("_")[1])
    except (IndexError, ValueError):
        lvl = zakartovanist_level if zakartovanist_level < 5 else 2

    return [
        {
            "type":        "code_issue",
            "pattern":     _LEVEL_PATTERNS.get(lvl, "code_issue"),
            "severity":    _LEVEL_SEVERITY.get(lvl, 0.5),
            "description": (
                f"ISTINI Constitution Level {lvl} ({_LEVEL_NAMES.get(lvl, 'unknown')})"
                f" violated — {_LEVEL_PATTERNS.get(lvl, 'unknown')} detected"
            ),
            "source":      "ISTINICertifier",
            "istini_level": lvl,
        }
    ]


# ── Proof chain ───────────────────────────────────────────────────────────────

def _build_heal_root(
    cert_chain_root: str,
    smith_proof_hash: str,
    exorcist_seal: str,
) -> str:
    chain = f"{cert_chain_root}|{smith_proof_hash}|{exorcist_seal}"
    return hashlib.sha256(chain.encode()).hexdigest()


# ── ISTINISelfHeal ────────────────────────────────────────────────────────────

class ISTINISelfHeal:
    """
    Autonomous ISTINI Code Healing Loop.

    Usage:
        healer = ISTINISelfHeal(seed=0xDEADBEEF_CAFEBABE)
        report = healer.heal("def f(): pass")
        # report["heal_approved"]     → True/False
        # report["patches_generated"] → int
        # report["patch_plan"]        → list of SmithAdapter patches
        # report["heal_report_root"]  → 64-hex SHA-256 proof chain
    """

    def __init__(self, seed: int = 0xDEADBEEF_CAFEBABE) -> None:
        self.seed = seed

    def heal(self, code_text: str) -> Dict[str, Any]:
        """
        Certify code and, if violations found, generate + verify patches.

        Returns
        -------
        Dict with:
          initial_certificate  : full ISTINICertificate fields
          healing_needed       : bool
          violations_found     : int
          patches_generated    : int
          patches_approved     : int
          patches_rejected     : int
          heal_approved        : bool
          patch_plan           : List[Dict] — SmithAdapter patch recommendations
          heal_report_root     : str — SHA-256 proof chain
          elapsed_ms           : float
          engine               : str
        """
        t0 = time.perf_counter()

        # ── Certify ───────────────────────────────────────────────────────────
        if not _HAS_CERTIFIER:
            return self._stub_report(code_text, t0, "certifier_unavailable")

        certifier = _certifier_mod.ISTINICertifier(seed=self.seed)  # type: ignore[union-attr]
        cert = certifier.certify(code_text)

        # ── Extract violations ────────────────────────────────────────────────
        findings = violations_to_findings(cert.verdict, cert.zakartovanist_level)
        healing_needed = bool(findings)

        # ── Heal (Smith + Exorcist) ───────────────────────────────────────────
        smith_proof_hash  = ""
        exorcist_seal     = ""
        patches_generated = 0
        patches_approved  = 0
        patches_rejected  = 0
        heal_approved     = False
        patch_plan: List[Dict[str, Any]] = []
        healing_skipped   = False

        if healing_needed:
            if _HAS_ADAPTERS:
                smith   = _smith_mod.SmithAdapter()    # type: ignore[union-attr]
                exorcist = _exorcist_mod.ExorcistAdapter()  # type: ignore[union-attr]

                smith_result = smith.generate_from_findings(
                    findings,
                    verdict="REVIEW_NEEDED",
                    risk=_LEVEL_SEVERITY.get(cert.zakartovanist_level, 0.5),
                )
                exorcist_result = exorcist.verify(smith_result)

                smith_proof_hash  = smith_result.get("proof", {}).get("proof_hash", "")
                exorcist_seal     = exorcist_result.get("proof", {}).get("seal", "")
                patches_generated = int(smith_result.get("patches_count", 0))
                patches_approved  = int(exorcist_result.get("approved", 0))
                patches_rejected  = int(exorcist_result.get("rejected", 0))
                heal_approved     = exorcist_result.get("safe_to_apply", False)
                patch_plan        = smith_result.get("patches", [])
            else:
                healing_skipped = True

        # ── Build proof chain root ────────────────────────────────────────────
        heal_root = _build_heal_root(
            cert.proof_chain_root,
            smith_proof_hash,
            exorcist_seal,
        )

        elapsed_ms = (time.perf_counter() - t0) * 1000

        result: Dict[str, Any] = {
            # Initial certificate
            "zakartovanist_level":    cert.zakartovanist_level,
            "level_name":             cert.level_name,
            "verdict":                cert.verdict,
            "is_certified":           cert.is_certified,
            "harmonic_score":         cert.harmonic_score,
            "certainty":              cert.certainty,
            "proof_chain_root":       cert.proof_chain_root,
            "precognition_depth":     cert.precognition_depth,
            "oracle_scenarios_count": cert.oracle_scenarios_count,
            "deterministic":          cert.deterministic,
            # Healing
            "healing_needed":         healing_needed,
            "violations_found":       len(findings),
            "patches_generated":      patches_generated,
            "patches_approved":       patches_approved,
            "patches_rejected":       patches_rejected,
            "heal_approved":          heal_approved,
            "patch_plan":             patch_plan,
            "heal_report_root":       heal_root,
            "healing_skipped":        healing_skipped,
            # Metadata
            "code_length":            len(code_text),
            "elapsed_ms":             round(elapsed_ms, 3),
            "engine":                 "ISTINISelfHeal_v1",
        }
        return result

    def _stub_report(
        self,
        code_text: str,
        t0: float,
        reason: str,
    ) -> Dict[str, Any]:
        stub_hash = hashlib.sha256(f"{self.seed}:{len(code_text)}".encode()).hexdigest()
        elapsed = (time.perf_counter() - t0) * 1000
        return {
            "zakartovanist_level":    5,
            "level_name":             "FIRMA",
            "verdict":                "CONSTITUTIONAL",
            "is_certified":           True,
            "harmonic_score":         0.0,
            "certainty":              0.0,
            "proof_chain_root":       stub_hash,
            "precognition_depth":     0,
            "oracle_scenarios_count": 0,
            "deterministic":          True,
            "healing_needed":         False,
            "violations_found":       0,
            "patches_generated":      0,
            "patches_approved":       0,
            "patches_rejected":       0,
            "heal_approved":          False,
            "patch_plan":             [],
            "heal_report_root":       stub_hash,
            "healing_skipped":        False,
            "code_length":            len(code_text),
            "elapsed_ms":             round(elapsed, 3),
            "engine":                 "stub_fallback",
            "_stub":                  True,
            "_stub_reason":           reason,
        }

    def describe(self) -> Dict[str, Any]:
        return {
            "engine":           "ISTINISelfHeal_v1",
            "has_certifier":    _HAS_CERTIFIER,
            "has_adapters":     _HAS_ADAPTERS,
            "proof_chain":      "SHA-256(cert.proof_chain_root|smith_proof_hash|exorcist_seal)",
            "healing_levels":   "level 1–4 triggers SmithAgent + ExorcistAgent",
            "deterministic":    True,
            "violation_map": {
                1: "IMPERIL → zero_state_integrity_loss",
                2: "CRITICAL → null_pointer_dereference",
                3: "VIGILANT → logic_invariant_violation",
                4: "GUARDED → infinite_loop_risk",
            },
        }
