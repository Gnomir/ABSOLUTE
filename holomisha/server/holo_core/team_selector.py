"""
TeamSelector — NL Description → Optimal Agent Team
=====================================================

Converts a natural language task description into the optimal
Digital Agent coalition using:
  1. Keyword extraction (regex, no LLM required)
  2. AgentSkillsStore cosine similarity search
  3. SynergyMatrix coordination strength validation

Pure stdlib. No external dependencies.
"""
from __future__ import annotations

import re
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List, Tuple

getcontext().prec = 50

try:
    from .agent_skills_store import AgentSkillsStore  # type: ignore
    from .synergy_matrix import SynergyMatrix, _TARGET_COORDINATION  # type: ignore
except ImportError:
    import sys as _sys
    _root = str(Path(__file__).resolve().parents[3])
    if _root not in _sys.path:
        _sys.path.insert(0, _root)
    from holomisha.server.holo_core.agent_skills_store import AgentSkillsStore  # type: ignore
    from holomisha.server.holo_core.synergy_matrix import SynergyMatrix, _TARGET_COORDINATION  # type: ignore


# ── Keyword → capability mapping ──────────────────────────────────────────────

_KW_MAP: Dict[str, List[str]] = {
    # Credential / secret domain
    "credential":    ["credential_scan", "secret_detection", "api_key_scan"],
    "secret":        ["secret_detection", "hardcode_detection", "token_detection"],
    "password":      ["password_scan", "credential_scan"],
    "token":         ["token_detection", "credential_scan"],
    "api.key":       ["api_key_scan", "credential_scan"],
    "leak":          ["credential_scan", "secret_detection"],
    "hardcode":      ["hardcode_detection", "credential_scan"],

    # Code analysis domain
    "backdoor":      ["eval_detection", "exec_detection", "anomaly_detection", "obfuscation_detection"],
    "malware":       ["anomaly_detection", "obfuscation_detection", "binary_analysis"],
    "obfuscat":      ["obfuscation_detection", "entropy_analysis"],
    "entropy":       ["entropy_analysis", "anomaly_detection"],
    "eval":          ["eval_detection", "dangerous_call_detection"],
    "exec":          ["exec_detection", "dangerous_call_detection"],
    "code":          ["code_analysis", "ast_analysis", "code_validation"],
    "syntax":        ["syntax_validation", "ast_analysis"],
    "import":        ["import_audit", "supply_chain"],
    "timebomb":      ["timebomb_detection", "anomaly_detection"],
    "base64":        ["base64_detection", "obfuscation_detection"],

    # Supply chain domain
    "supply":        ["supply_chain", "dependency_audit"],
    "dependency":    ["dependency_audit", "package_analysis"],
    "package":       ["package_analysis", "typosquatting_detection"],
    "requirement":   ["requirements_audit", "version_check"],
    "typosquat":     ["typosquatting_detection", "package_analysis"],
    "pip":           ["requirements_audit", "package_analysis"],

    # Infrastructure / posture domain
    "route":         ["route_integrity", "api_monitoring", "fingerprinting"],
    "endpoint":      ["route_integrity", "api_monitoring"],
    "middleware":    ["middleware_check", "security_posture"],
    "csrf":          ["csrf_audit", "session_control"],
    "header":        ["header_validation", "security_posture"],
    "session":       ["session_control", "csrf_audit"],
    "rate":          ["rate_limit_check", "behavioral_monitoring"],
    "auth":          ["authentication_check", "security_posture"],
    "jwt":           ["authentication_check", "session_control"],

    # Integrity / verification
    "integrity":     ["route_integrity", "reality_breach_detection", "deviation_detection"],
    "verify":        ["predicate_verification", "formal_logic", "compliance_check"],
    "audit":         ["certification", "compliance_check", "verdict_aggregation"],
    "breach":        ["reality_breach_detection", "deviation_detection"],
    "anomal":        ["anomaly_detection", "behavioral_monitoring"],
    "checksum":      ["checksum_integrity", "deviation_detection"],
    "fingerprint":   ["fingerprinting", "route_integrity"],

    # Deep analysis
    "binary":        ["binary_analysis", "microcode_audit"],
    "firmware":      ["firmware_check", "microcode_audit"],
    "hardware":      ["hardware_integrity", "puf_verification"],
    "chip":          ["chip_analysis", "puf_verification"],
    "driver":        ["driver_analysis", "low_level_audit"],

    # Architecture
    "architect":     ["architecture_review", "design_validation"],
    "design":        ["design_validation", "structural_integrity"],
    "pattern":       ["pattern_check", "architecture_review"],

    # Patch / remediation
    "patch":         ["patch_generation", "auto_remediation"],
    "fix":           ["vulnerability_fix", "code_repair"],
    "remediat":      ["auto_remediation", "vulnerability_fix"],

    # Zero-day / threat modeling
    "zero.day":      ["zero_day_modeling", "synthetic_attack_generation"],
    "attack":        ["attack_simulation", "threat_modeling"],
    "threat":        ["threat_modeling", "adversarial_testing"],

    # Full / broad scans
    "scan":          ["credential_scan", "code_analysis", "static_analysis"],
    "full":          ["credential_scan", "code_analysis", "supply_chain", "route_integrity"],
    "complete":      ["credential_scan", "code_analysis", "supply_chain", "route_integrity"],
    "all":           ["credential_scan", "code_analysis", "supply_chain", "route_integrity"],
    "security":      ["security_posture", "formal_logic", "compliance_check"],
    "витік":         ["credential_scan", "secret_detection"],           # Ukrainian: "leak"
    "перевір":       ["credential_scan", "code_analysis", "compliance_check"],  # "check"
    "бекдор":        ["eval_detection", "exec_detection", "anomaly_detection"], # "backdoor"
}

_DEFAULT_CAPABILITIES = [
    "credential_scan", "code_analysis", "route_integrity", "compliance_check",
]


def _extract_keywords(text: str) -> List[str]:
    """Extract capability keywords from NL task description (case-insensitive)."""
    text_lower = text.lower()
    capabilities: List[str] = []
    seen: set = set()
    for kw, caps in _KW_MAP.items():
        pattern = re.sub(r"\.", r"\\.", kw)
        if re.search(pattern, text_lower):
            for cap in caps:
                if cap not in seen:
                    capabilities.append(cap)
                    seen.add(cap)
    return capabilities


class TeamSelector:
    """
    Selects optimal Digital Agent team from a NL task description.

    Usage:
        ts = TeamSelector()
        result = ts.select("Перевір витік credentials та backdoor код")
        # result["team"]                 → ["SCOUT", "GHOST-HUNTER", ..., "JUDGE"]
        # result["coordination_strength"] → 7.35
        # result["at_target"]             → True
    """

    def __init__(self) -> None:
        self._skills_store = AgentSkillsStore()
        self._synergy = SynergyMatrix()

    def select(
        self,
        task_description: str,
        max_team_size: int = 7,
        add_judge: bool = True,
    ) -> Dict[str, Any]:
        """
        Convert NL task description to optimal agent team.

        Returns dict with:
          team, capabilities_matched, agent_scores,
          coordination_strength, at_target, target, proof
        """
        # Step 1 — extract capability keywords from NL text
        capabilities = _extract_keywords(task_description)
        if not capabilities:
            capabilities = list(_DEFAULT_CAPABILITIES)

        # Step 2 — find relevant agents via cosine similarity
        agent_scores: List[Tuple[str, float]] = self._skills_store.find_agents_for_task(
            capabilities, top_k=max_team_size,
        )
        team_candidates = [a for a, _ in agent_scores]

        # Step 3 — build canonical team (validate, add JUDGE)
        self._synergy.reset()
        team = self._synergy.optimal_team(team_candidates, add_judge=add_judge)

        # Step 4 — activate all pairs + measure synergy strength
        self._synergy.activate_team(team)
        strength = self._synergy.coordination_strength()

        # Step 5 — build proof
        proof = self._synergy.build_proof()

        return {
            "team":                  team,
            "capabilities_matched":  capabilities,
            "agent_scores":          {a: float(s) for a, s in agent_scores},
            "coordination_strength": float(strength),
            "at_target":             strength >= _TARGET_COORDINATION,
            "target":                float(_TARGET_COORDINATION),
            "proof":                 proof,
        }

    def capabilities_for_task(self, task_description: str) -> List[str]:
        """Return extracted capabilities without running full selection."""
        return _extract_keywords(task_description)
