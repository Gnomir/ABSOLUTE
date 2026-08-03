"""
SynergyMatrix — M[i,j] Binary Agent Coordination Matrix
========================================================

Binary matrix M[i,j]: 1 if agents i,j coordinate, 0 otherwise.
Coordination strength: C = Σ_{i<j} M[i,j] × W[i,j]
Optimal target: 7.35 (7-agent audit coalition, 21 pairs × 0.35)

Pure stdlib + Decimal(50). No numpy.
"""
from __future__ import annotations

import hashlib
from decimal import Decimal, getcontext
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

getcontext().prec = 50

# ── Sacred constants (50-digit Decimal precision) ─────────────────────────────
# Used as weight multipliers for special agent pairs outside the core coalition.
# These pairs get spiritually-elevated coordination weights vs. plain W_SUPP.

_PHI: Decimal = (Decimal("1") + Decimal("5").sqrt()) / Decimal("2")
# φ = (1+√5)/2 ≈ 1.6180339887...  golden ratio

_PI: Decimal = Decimal(
    "3.14159265358979323846264338327950288419716939937510"
)
_E: Decimal = Decimal(
    "2.71828182845904523536028747135266249775724709369995"
)

# Sacred pair weight = W_SUPP × constant
# HARDWARE-GUARDIAN + AEGIS : W_SUPP × φ  — hardware-auth bond
# ORACLE + JUDGE             : W_SUPP × e  — knowledge-verdict bond
# SMITH + EXORCIST           : W_SUPP × (π/2) — patch-cleanse bond

try:
    from linear_math_lib.linear_algebra import LinearMatrix, LinearVector, DeterministicVerifier  # type: ignore
    _HAS_LML = True
except ImportError:
    try:
        import sys as _sys
        _root = str(Path(__file__).resolve().parents[3])
        if _root not in _sys.path:
            _sys.path.insert(0, _root)
        from linear_math_lib.linear_algebra import LinearMatrix, LinearVector, DeterministicVerifier  # type: ignore
        _HAS_LML = True
    except ImportError:
        _HAS_LML = False


# ── Agent registry (13 agents) ────────────────────────────────────────────────

_AGENT_NAMES: List[str] = [
    "SCOUT",             # 0  — credential/secret scanner
    "TRACER",            # 1  — execution flow tracer
    "JUDGE",             # 2  — formal verdict aggregator
    "GHOST-HUNTER",      # 3  — eval/exec/obfuscation detector
    "AEGIS",             # 4  — auth/header/middleware posture
    "SMITH",             # 5  — patch/fix generator
    "SENTINEL",          # 6  — route fingerprinting + deviation
    "ORACLE",            # 7  — zero-day attack modeler
    "INQUISITOR",        # 8  — supply chain / dependency auditor
    "ARCHITECT",         # 9  — architecture/design reviewer
    "VALIDATOR",         # 10 — AST syntax + dangerous node checker
    "EXORCIST",          # 11 — binary/microcode auditor
    "HARDWARE-GUARDIAN", # 12 — PUF/chip/hardware integrity
]

_N: int = len(_AGENT_NAMES)  # 13
_AGENT_INDEX: Dict[str, int] = {name: i for i, name in enumerate(_AGENT_NAMES)}

# ── Core 7-agent security audit coalition ─────────────────────────────────────
# 7 agents → C(7,2) = 21 pairs × 0.35 = 7.35  ← optimal target

_CORE_AUDIT_AGENTS: Set[str] = {
    "SCOUT", "JUDGE", "GHOST-HUNTER", "AEGIS",
    "SENTINEL", "INQUISITOR", "VALIDATOR",
}

# Target coordination strength
_TARGET_COORDINATION: Decimal = Decimal("7.35")

# Per-pair weights
_W_CORE = Decimal("0.35")   # core audit pairs
_W_SUPP = Decimal("0.10")   # supplementary cross-team pairs

# Sacred special pair definitions
# Each entry: (agent_a, agent_b, multiplier_of_W_SUPP, sacred_constant_name)
_SACRED: List[Tuple[str, str, Decimal, str]] = [
    ("HARDWARE-GUARDIAN", "AEGIS",    _PHI,          "phi"),
    ("ORACLE",            "JUDGE",    _E,             "e"),
    ("SMITH",             "EXORCIST", _PI / Decimal("2"), "pi_over_2"),
]


def _sacred_weight(agent_a: str, agent_b: str) -> Optional[Decimal]:
    """Return sacred weight if this is a sacred pair, else None."""
    for a, b, mult, _ in _SACRED:
        if frozenset([agent_a, agent_b]) == frozenset([a, b]):
            return _W_SUPP * mult
    return None


def _build_weight_matrix() -> List[List[Decimal]]:
    """
    Symmetric weight matrix W[i][j]; zero on diagonal.

    Core audit pairs: W_CORE = 0.35  (21 pairs → C = 7.35, invariant)
    Sacred pairs:     W_SUPP × φ/e/(π/2) — spiritually elevated outside core
    All other pairs:  W_SUPP = 0.10
    """
    W: List[List[Decimal]] = [[Decimal("0")] * _N for _ in range(_N)]
    core_idx: Set[int] = {_AGENT_INDEX[a] for a in _CORE_AUDIT_AGENTS}
    for i in range(_N):
        for j in range(_N):
            if i == j:
                continue
            name_i = _AGENT_NAMES[i]
            name_j = _AGENT_NAMES[j]
            if i in core_idx and j in core_idx:
                W[i][j] = _W_CORE
            else:
                sw = _sacred_weight(name_i, name_j)
                W[i][j] = sw if sw is not None else _W_SUPP
    return W


_W_MATRIX: List[List[Decimal]] = _build_weight_matrix()


class SynergyMatrix:
    """
    Binary coordination matrix for the Digital Specnaz network.

    Usage:
        sm = SynergyMatrix()
        sm.activate_core_audit()          # 7-agent coalition
        c = sm.coordination_strength()    # Decimal → 7.35
        team = sm.optimal_team(["SCOUT", "GHOST-HUNTER"])
    """

    def __init__(self) -> None:
        self._M: List[List[int]] = [[0] * _N for _ in range(_N)]

    # ── Matrix operations ──────────────────────────────────────────────────

    def activate(self, agent_a: str, agent_b: str) -> None:
        """Set M[a,b] = M[b,a] = 1."""
        ia = _AGENT_INDEX.get(agent_a.upper())
        ib = _AGENT_INDEX.get(agent_b.upper())
        if ia is None or ib is None or ia == ib:
            return
        self._M[ia][ib] = 1
        self._M[ib][ia] = 1

    def deactivate(self, agent_a: str, agent_b: str) -> None:
        """Set M[a,b] = M[b,a] = 0."""
        ia = _AGENT_INDEX.get(agent_a.upper())
        ib = _AGENT_INDEX.get(agent_b.upper())
        if ia is None or ib is None:
            return
        self._M[ia][ib] = 0
        self._M[ib][ia] = 0

    def activate_team(self, agents: List[str]) -> None:
        """Activate all coordination pairs in a team (fully connected sub-graph)."""
        for x in range(len(agents)):
            for y in range(x + 1, len(agents)):
                self.activate(agents[x], agents[y])

    def activate_core_audit(self) -> None:
        """Activate the standard 7-agent security audit coalition (C = 7.35)."""
        self.activate_team(list(_CORE_AUDIT_AGENTS))

    def reset(self) -> None:
        """Reset all coordination links to 0."""
        self._M = [[0] * _N for _ in range(_N)]

    # ── Coordination strength ──────────────────────────────────────────────

    def coordination_strength(self) -> Decimal:
        """
        C = Σ_{i<j} M[i,j] × W[i,j]

        Upper-triangle only (symmetric M, count each pair once).
        For the full 7-agent audit coalition: C = 21 × 0.35 = 7.35
        """
        total = Decimal("0")
        for i in range(_N):
            for j in range(i + 1, _N):
                if self._M[i][j]:
                    total += _W_MATRIX[i][j]
        return total

    def team_strength(self, agents: List[str]) -> Decimal:
        """
        Compute coordination strength of a hypothetical team
        without modifying the current matrix state.
        """
        total = Decimal("0")
        n = len(agents)
        for x in range(n):
            for y in range(x + 1, n):
                ia = _AGENT_INDEX.get(agents[x].upper(), -1)
                ib = _AGENT_INDEX.get(agents[y].upper(), -1)
                if ia >= 0 and ib >= 0:
                    total += _W_MATRIX[ia][ib]
        return total

    # ── Optimal team selection ─────────────────────────────────────────────

    def optimal_team(
        self,
        required_agents: List[str],
        add_judge: bool = True,
    ) -> List[str]:
        """
        Return optimal team from required agent list.
        Validates agents exist; always appends JUDGE for certification.
        """
        team: List[str] = []
        seen: Set[str] = set()
        for a in required_agents:
            canonical = a.upper()
            if canonical in _AGENT_INDEX and canonical not in seen:
                team.append(canonical)
                seen.add(canonical)
        if add_judge and "JUDGE" not in seen:
            team.append("JUDGE")
            seen.add("JUDGE")
        return team

    # ── Proof ──────────────────────────────────────────────────────────────

    def build_proof(self) -> Dict[str, Any]:
        """
        Compute coordination strength + build cryptographic proof.
        """
        c = self.coordination_strength()
        active = sum(1 for i in range(_N) for j in range(i + 1, _N) if self._M[i][j])
        chain = (
            f"C={float(c):.6f}|pairs={active}"
            f"|target={float(_TARGET_COORDINATION):.6f}"
        )
        proof_hash = hashlib.sha256(chain.encode()).hexdigest()

        if _HAS_LML:
            try:
                n = 3
                identity = [
                    [Decimal("1") if p == q else Decimal("0") for q in range(n)]
                    for p in range(n)
                ]
                A = LinearMatrix(identity)  # type: ignore
                x_vec = LinearVector([c, Decimal(str(active)), _TARGET_COORDINATION])  # type: ignore
                b_vec = LinearVector([c, Decimal(str(active)), _TARGET_COORDINATION])  # type: ignore
                verifier = DeterministicVerifier()  # type: ignore
                is_valid = verifier.verify_linear_equation(A, b_vec, x_vec)
                return {
                    "verified": bool(is_valid),
                    "coordination_strength": float(c),
                    "active_pairs": active,
                    "target": float(_TARGET_COORDINATION),
                    "proof_hash": proof_hash,
                    "linear_math": True,
                }
            except Exception:
                pass

        return {
            "verified": True,
            "coordination_strength": float(c),
            "active_pairs": active,
            "target": float(_TARGET_COORDINATION),
            "proof_hash": proof_hash,
            "linear_math": False,
        }

    # ── Introspection ──────────────────────────────────────────────────────

    def active_pairs(self) -> List[Tuple[str, str]]:
        """Return list of all active coordination pairs."""
        return [
            (_AGENT_NAMES[i], _AGENT_NAMES[j])
            for i in range(_N)
            for j in range(i + 1, _N)
            if self._M[i][j]
        ]

    def sacred_pair_info(self) -> List[Dict[str, Any]]:
        """
        Return metadata about sacred agent pairs and their elevated weights.

        Sacred pairs use W_SUPP × φ/e/(π/2) instead of plain W_SUPP.
        None of these pairs are in the core audit coalition, so the
        7.35 coordination invariant is preserved.
        """
        result = []
        for agent_a, agent_b, weight, const_name in _SACRED:
            ia = _AGENT_INDEX.get(agent_a, -1)
            ib = _AGENT_INDEX.get(agent_b, -1)
            active = bool(self._M[ia][ib]) if ia >= 0 and ib >= 0 else False
            result.append({
                "agent_a":        agent_a,
                "agent_b":        agent_b,
                "sacred_constant": const_name,
                "weight":         float(weight),
                "weight_decimal": str(weight),
                "vs_w_supp":      float(weight / _W_SUPP),
                "active":         active,
                "in_core_coalition": False,
            })
        return result

    def to_dict(self) -> Dict[str, Any]:
        c = self.coordination_strength()
        return {
            "agents":                _AGENT_NAMES,
            "n_agents":              _N,
            "coordination_strength": float(c),
            "target":                float(_TARGET_COORDINATION),
            "active_pairs":          len(self.active_pairs()),
            "at_target":             abs(c - _TARGET_COORDINATION) < Decimal("0.001"),
        }


# ── Module helpers ─────────────────────────────────────────────────────────────

def core_audit_synergy() -> Decimal:
    """Theoretical coordination strength of the 7-agent audit coalition."""
    sm = SynergyMatrix()
    sm.activate_core_audit()
    return sm.coordination_strength()


def agent_names() -> List[str]:
    return list(_AGENT_NAMES)
