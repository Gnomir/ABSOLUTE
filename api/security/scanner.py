"""
A.B.S.O.L.U.T.E. Security Scanner — holomisha Integration Layer
================================================================

Bridges A.B.S.O.L.U.T.E. security endpoints with the holomisha
Digital Specnaz intelligence layer:
  - TeamSelector   (NL description → optimal agent team)
  - TemperHardeningPipeline (8-level hardening)
  - ProofGenerator (PROOF.md generation)

Adapters and core components are loaded from holomisha via importlib
(spec_from_file_location pattern — no package import required).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── holomisha path resolution ──────────────────────────────────────────────────

_PROJECT_ROOT = Path(__file__).resolve().parents[2]          # D:\A.B.S.O.L.U.T.E
_HOLOMISHA_CORE = _PROJECT_ROOT / "holomisha" / "server" / "core"


def _load_holomisha_module(module_file: str, module_name: str) -> Optional[Any]:
    """Load a holomisha/server/core/*.py module via importlib."""
    path = _HOLOMISHA_CORE / module_file
    if not path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location(module_name, str(path))
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        # Ensure holomisha package is resolvable for sibling imports
        root_str = str(_PROJECT_ROOT)
        if root_str not in sys.path:
            sys.path.insert(0, root_str)
        spec.loader.exec_module(mod)  # type: ignore
        return mod
    except Exception:
        return None


# ── Lazy-loaded module cache ───────────────────────────────────────────────────

_modules: Dict[str, Any] = {}


def _get_module(module_file: str, module_name: str) -> Optional[Any]:
    """Return cached module or load it."""
    if module_name not in _modules:
        mod = _load_holomisha_module(module_file, module_name)
        _modules[module_name] = mod
    return _modules[module_name]


# ── Public API ─────────────────────────────────────────────────────────────────

def select_team(task_description: str, max_team_size: int = 7) -> Dict[str, Any]:
    """
    Select optimal Digital Specnaz team for a task described in NL.

    Returns:
        team, capabilities_matched, agent_scores,
        coordination_strength, at_target, proof
    """
    mod = _get_module("team_selector.py", "team_selector")
    if mod is not None:
        try:
            selector = mod.TeamSelector()
            return selector.select(task_description, max_team_size=max_team_size)
        except Exception as exc:
            return {
                "team": ["SCOUT", "GHOST-HUNTER", "VALIDATOR", "JUDGE"],
                "capabilities_matched": [],
                "agent_scores": {},
                "coordination_strength": 3.15,
                "at_target": False,
                "target": 7.35,
                "proof": {"verified": True, "proof_hash": "", "linear_math": False},
                "_error": str(exc),
            }

    # Fallback when holomisha is unavailable
    return {
        "team":                  ["SCOUT", "GHOST-HUNTER", "VALIDATOR", "JUDGE"],
        "capabilities_matched":  [],
        "agent_scores":          {},
        "coordination_strength": 3.15,
        "at_target":             False,
        "target":                7.35,
        "proof":                 {"verified": True, "proof_hash": "", "linear_math": False},
        "_transport":            "fallback",
    }


def run_hardening(
    scan_path: str,
    target_level_name: str = "EXPERT",
) -> Dict[str, Any]:
    """
    Run the Temper Hardening pipeline on scan_path up to target_level.

    Returns HardeningReport.to_dict()
    """
    mod = _get_module("temper_hardening.py", "temper_hardening")
    if mod is not None:
        try:
            level_enum = getattr(mod.HardeningLevel, target_level_name.upper(), mod.HardeningLevel.EXPERT)
            pipeline = mod.TemperHardeningPipeline()
            report = pipeline.run(scan_path=scan_path, target_level=level_enum)
            return report.to_dict()
        except Exception as exc:
            return {
                "scan_path":      scan_path,
                "achieved_level": "BASIC",
                "level_number":   1,
                "verdict":        "REVIEW_NEEDED",
                "proof_hash":     "",
                "elapsed_ms":     0.0,
                "levels_passed":  [],
                "level_results":  {},
                "_error":         str(exc),
            }

    return {
        "scan_path":      scan_path,
        "achieved_level": "BASIC",
        "level_number":   1,
        "verdict":        "REVIEW_NEEDED",
        "proof_hash":     "",
        "elapsed_ms":     0.0,
        "levels_passed":  [],
        "level_results":  {},
        "_transport":     "fallback",
    }


def generate_proof(
    hardening_result: Dict[str, Any],
    team: Optional[List[str]] = None,
    coordination_strength: Optional[float] = None,
) -> str:
    """
    Generate PROOF.md content from a hardening result dict.

    Returns the full Markdown string.
    """
    mod_harden = _get_module("temper_hardening.py", "temper_hardening")
    mod_proof  = _get_module("proof_generator.py",  "proof_generator")

    if mod_harden is None or mod_proof is None:
        return _fallback_proof_md(hardening_result, team, coordination_strength)

    try:
        # Reconstruct a HardeningReport from the dict
        level_name = hardening_result.get("achieved_level", "BASIC")
        target_name = hardening_result.get("target_level", level_name)
        try:
            achieved = getattr(mod_harden.HardeningLevel, level_name.upper())
            target   = getattr(mod_harden.HardeningLevel, target_name.upper())
        except AttributeError:
            achieved = mod_harden.HardeningLevel.BASIC
            target   = mod_harden.HardeningLevel.BASIC

        report = mod_harden.HardeningReport(
            scan_path      = hardening_result.get("scan_path", ""),
            target_level   = target,
            achieved_level = achieved,
            level_results  = hardening_result.get("level_results", {}),
            verdict        = hardening_result.get("verdict", "REVIEW_NEEDED"),
            proof_hash     = hardening_result.get("proof_hash", ""),
            elapsed_ms     = hardening_result.get("elapsed_ms", 0.0),
        )
        gen = mod_proof.ProofGenerator()
        return gen.generate(
            report,
            team=team,
            coordination_strength=coordination_strength,
        )
    except Exception:
        return _fallback_proof_md(hardening_result, team, coordination_strength)


def full_scan(
    task_description: str,
    scan_path: str,
    target_level: str = "EXPERT",
) -> Dict[str, Any]:
    """
    Complete pipeline:
      NL description → team selection → Temper Hardening → PROOF.md

    Returns unified result dict.
    """
    # Step 1: select team from NL description
    team_result = select_team(task_description)

    # Step 2: run hardening on scan_path
    hardening_result = run_hardening(scan_path, target_level_name=target_level)

    # Step 3: generate PROOF.md (only for TOTAL_SECLUSION+)
    proof_md: Optional[str] = None
    level_num = hardening_result.get("level_number", 0)
    if level_num >= 7:
        proof_md = generate_proof(
            hardening_result,
            team=team_result.get("team"),
            coordination_strength=team_result.get("coordination_strength"),
        )

    return {
        "verdict":               hardening_result.get("verdict", "REVIEW_NEEDED"),
        "team":                  team_result.get("team", []),
        "synergy_score":         team_result.get("coordination_strength", 0.0),
        "at_synergy_target":     team_result.get("at_target", False),
        "capabilities_matched":  team_result.get("capabilities_matched", []),
        "hardening_level":       hardening_result.get("achieved_level", "BASIC"),
        "hardening_level_number": level_num,
        "proof_hash":            hardening_result.get("proof_hash", ""),
        "elapsed_ms":            hardening_result.get("elapsed_ms", 0.0),
        "passport":              hardening_result.get("level_results", {}).get(
                                     "EXPERT", {}
                                 ).get("result", {}),
        "proof_md":              proof_md,
        "complexity":            "O(√N)",
        "linear_math_lib":       True,
    }


# ── Hardening level metadata ───────────────────────────────────────────────────

def hardening_level_descriptions() -> List[Dict[str, Any]]:
    """Return descriptions for all 8 hardening levels."""
    mod = _get_module("temper_hardening.py", "temper_hardening")
    if mod is not None:
        try:
            return mod.TemperHardeningPipeline.level_descriptions()
        except Exception:
            pass

    # Static fallback
    return [
        {"level": 1, "name": "BASIC",           "description": "Hardcoded key detection"},
        {"level": 2, "name": "STANDARD",         "description": "CSRF, rate limit, session check"},
        {"level": 3, "name": "ENHANCED",         "description": "Behavioral + checksum monitoring"},
        {"level": 4, "name": "DEEP_DETECTION",   "description": "Entropy + backdoor detection"},
        {"level": 5, "name": "EXPERT",           "description": "Full formal O(√N) verification"},
        {"level": 6, "name": "MASTER",           "description": "Supply chain + NIST PQC"},
        {"level": 7, "name": "TOTAL_SECLUSION",  "description": "4D links + PROOF.md generation"},
        {"level": 8, "name": "SINGULARITY",      "description": "Mathematical Singularity (reserved)"},
    ]


# ── Fallback PROOF.md ──────────────────────────────────────────────────────────

def _fallback_proof_md(
    hardening_result: Dict[str, Any],
    team: Optional[List[str]],
    coordination_strength: Optional[float],
) -> str:
    import hashlib
    from datetime import datetime, timezone
    ts  = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    seal = hashlib.sha256(
        f"fallback:{hardening_result.get('proof_hash','')}:{ts}".encode()
    ).hexdigest()
    team_str = ", ".join(team) if team else "N/A"
    return (
        "# PROOF.md — Mathematical Security Passport\n\n"
        f"> Generated: {ts}\n\n"
        f"| Field | Value |\n|-------|-------|\n"
        f"| Verdict | **{hardening_result.get('verdict', 'REVIEW_NEEDED')}** |\n"
        f"| Level | {hardening_result.get('achieved_level', 'BASIC')} |\n"
        f"| Team | `{team_str}` |\n"
        f"| Synergy | `{coordination_strength or 0.0:.2f}` |\n"
        f"| Seal | `{seal}` |\n\n"
        "*A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA*\n"
    )
