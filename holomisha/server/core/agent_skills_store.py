"""
AgentSkillsStore — Skills Vector Database for Digital Specnaz Agents
=====================================================================

Each of the 13 Digital Specnaz agents has a skills vector.
Cosine similarity search finds the most relevant agents for a task.

Pure stdlib. No numpy, no external vector DB.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple


# ── Agent skill definitions (skills vocabulary) ────────────────────────────────

_AGENT_SKILLS: Dict[str, List[str]] = {
    "SCOUT": [
        "credential_scan", "secret_detection", "regex_pattern",
        "api_key_scan", "password_scan", "token_detection",
        "environment_variable_audit", "hardcode_detection",
    ],
    "TRACER": [
        "execution_tracing", "flow_analysis", "call_graph",
        "stack_trace", "runtime_monitoring", "path_tracing",
    ],
    "JUDGE": [
        "verdict_aggregation", "risk_scoring", "certification",
        "passport_generation", "formal_logic", "predicate_verification",
        "compliance_check", "final_verdict",
    ],
    "GHOST-HUNTER": [
        "code_analysis", "anomaly_detection", "obfuscation_detection",
        "timebomb_detection", "entropy_analysis", "eval_detection",
        "exec_detection", "base64_detection",
    ],
    "AEGIS": [
        "security_posture", "header_validation", "middleware_check",
        "csrf_audit", "authentication_check", "rate_limit_check",
        "session_control",
    ],
    "SMITH": [
        "patch_generation", "vulnerability_fix", "code_repair",
        "auto_remediation", "hotfix",
    ],
    "SENTINEL": [
        "route_integrity", "fingerprinting", "deviation_detection",
        "api_monitoring", "shadow_comparison", "reality_breach_detection",
        "behavioral_monitoring", "checksum_integrity",
    ],
    "ORACLE": [
        "zero_day_modeling", "attack_simulation", "bayesian_update",
        "knowledge_transfer", "synthetic_attack_generation",
        "threat_modeling", "adversarial_testing",
    ],
    "INQUISITOR": [
        "supply_chain", "dependency_audit", "package_analysis",
        "version_check", "typosquatting_detection",
        "requirements_audit", "transitive_dependency",
    ],
    "ARCHITECT": [
        "architecture_review", "design_validation", "component_analysis",
        "pattern_check", "structural_integrity",
    ],
    "VALIDATOR": [
        "syntax_validation", "ast_analysis", "code_validation",
        "dangerous_call_detection", "import_audit",
        "static_analysis", "linting",
    ],
    "EXORCIST": [
        "binary_analysis", "microcode_audit", "firmware_check",
        "driver_analysis", "low_level_audit",
    ],
    "HARDWARE-GUARDIAN": [
        "hardware_integrity", "puf_verification", "chip_analysis",
        "jtag_audit", "side_channel_detection",
    ],
}

# Build vocabulary (all unique skills across all agents)
_VOCABULARY: List[str] = sorted({
    skill
    for skills in _AGENT_SKILLS.values()
    for skill in skills
})
_VOCAB_INDEX: Dict[str, int] = {s: i for i, s in enumerate(_VOCABULARY)}
_DIM: int = len(_VOCABULARY)


# ── Vector math helpers ────────────────────────────────────────────────────────

def _build_skill_vector(skills: List[str]) -> List[float]:
    """One-hot vector of skills in the vocabulary space."""
    vec = [0.0] * _DIM
    for skill in skills:
        if skill in _VOCAB_INDEX:
            vec[_VOCAB_INDEX[skill]] = 1.0
    return vec


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    """Cosine similarity ∈ [0, 1]. Returns 0 if either vector is zero."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a < 1e-12 or norm_b < 1e-12:
        return 0.0
    return dot / (norm_a * norm_b)


# ── AgentSkillsStore ───────────────────────────────────────────────────────────

class AgentSkillsStore:
    """
    Vector store for Digital Specnaz agent skills.

    Usage:
        store = AgentSkillsStore()
        results = store.find_agents_for_task(["credential", "backdoor"])
        # → [("SCOUT", 0.853), ("GHOST-HUNTER", 0.707), ...]
    """

    def __init__(self) -> None:
        # Pre-build skill vectors for each agent
        self._vectors: Dict[str, List[float]] = {
            agent: _build_skill_vector(skills)
            for agent, skills in _AGENT_SKILLS.items()
        }

    def find_agents_for_task(
        self,
        task_keywords: List[str],
        top_k: int = 7,
        min_score: float = 0.01,
    ) -> List[Tuple[str, float]]:
        """
        Find most relevant agents for a task described by skill keywords.
        Returns a sorted list of (agent_name, similarity_score).
        """
        query_vec = _build_skill_vector(task_keywords)

        scores: List[Tuple[str, float]] = []
        for agent, agent_vec in self._vectors.items():
            sim = _cosine_similarity(query_vec, agent_vec)
            if sim >= min_score:
                scores.append((agent, round(sim, 6)))

        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_k]

    def get_agent_skills(self, agent_name: str) -> List[str]:
        """Return skills list for a given agent."""
        return list(_AGENT_SKILLS.get(agent_name.upper(), []))

    def get_all_capabilities(self) -> List[str]:
        """Return full vocabulary of all agent capabilities."""
        return list(_VOCABULARY)

    def agent_names(self) -> List[str]:
        """Return list of all agent names."""
        return list(_AGENT_SKILLS.keys())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "n_agents":    len(_AGENT_SKILLS),
            "vocabulary":  _DIM,
            "agents":      {
                agent: {"skills": skills, "n_skills": len(skills)}
                for agent, skills in _AGENT_SKILLS.items()
            },
        }
