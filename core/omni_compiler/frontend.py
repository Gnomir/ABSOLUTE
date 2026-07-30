"""
O.M.N.I. Quantum Frontend — Level 1 of the compiler pipeline.

Responsibilities:
  1. Parse algorithm description / QASM snippet
  2. Classify into AlgorithmFamily (AMPLITUDE vs PHASE vs HYBRID)
  3. Build Q-IR (T.A.I.L. graph of AQPU instructions)

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

from .ir import (
    AlgorithmFamily, InstructionType, QIR, QInstruction, TargetArch
)


# ── Keyword tables for algorithm family classification ────────────────────────

_PHASE_KEYWORDS = {
    "qft", "quantum fourier", "fourier transform",
    "shor", "phase estimation", "qpe", "period finding",
    "factoring", "factorization", "harmonic", "interference",
    "eigenphase", "eigenvalue", "quantum walk",
}

_AMPLITUDE_KEYWORDS = {
    "grover", "search", "optimization", "amplitude amplification",
    "logistics", "routing", "finance", "fraud", "portfolio",
    "risk", "drug", "pharma", "defense", "threat", "government",
    "budget", "oracle", "collision", "satisfiability",
}

# Simple QASM gate → AQPU opcode table
_QASM_GATE_MAP: Dict[str, InstructionType] = {
    "h":      InstructionType.HADAMARD,
    "qft":    InstructionType.QFT,
    "iqft":   InstructionType.IQFT,
    "rz":     InstructionType.PHASE_SHIFT,
    "r1":     InstructionType.PHASE_SHIFT,
    "p":      InstructionType.PHASE_SHIFT,
    "ry":     InstructionType.GIVENS,
    "u":      InstructionType.GIVENS,
    "measure": InstructionType.MEASURE,
}


# ── Main classifier ───────────────────────────────────────────────────────────

def classify_algorithm(description: str, n_qubits: int) -> AlgorithmFamily:
    """
    Classify algorithm family from text description.
    Returns AlgorithmFamily enum value.
    """
    text = description.lower()
    phase_score = sum(1 for kw in _PHASE_KEYWORDS if kw in text)
    amp_score   = sum(1 for kw in _AMPLITUDE_KEYWORDS if kw in text)

    if phase_score > amp_score:
        return AlgorithmFamily.PHASE
    if amp_score > phase_score:
        return AlgorithmFamily.AMPLITUDE
    # Tie-break: small qubits → amplitude (Rust engine), large → hybrid
    return AlgorithmFamily.AMPLITUDE if n_qubits <= 1_023 else AlgorithmFamily.HYBRID


# ── Q-IR builders for known algorithm templates ───────────────────────────────

def build_grover_ir(n_qubits: int, target_index: int = 0) -> QIR:
    """Build Q-IR for Grover search (Amplitude branch)."""
    ir = QIR(name="grover_search", family=AlgorithmFamily.AMPLITUDE, n_qubits=n_qubits)
    ir.add(InstructionType.INIT_UNIFORM)
    ir.add(InstructionType.MASK_SEARCH, target_index=target_index)
    ir.add(InstructionType.COLLAPSE, n_qubits=n_qubits)
    ir.add(InstructionType.MEASURE)
    return ir


def build_qft_ir(n_qubits: int) -> QIR:
    """Build Q-IR for standalone QFT (Phase branch)."""
    ir = QIR(name="qft", family=AlgorithmFamily.PHASE, n_qubits=n_qubits)
    ir.add(InstructionType.INIT_UNIFORM)
    ir.add(InstructionType.BITREV_SWAP, n_qubits=n_qubits)
    ir.add(InstructionType.QFT, n_qubits=n_qubits)
    ir.add(InstructionType.MEASURE_PHASE)
    return ir


def build_qpe_ir(n_qubits: int, eigenphase_hint: float = 0.0) -> QIR:
    """Build Q-IR for Quantum Phase Estimation."""
    ir = QIR(name="qpe", family=AlgorithmFamily.PHASE, n_qubits=n_qubits)
    ir.add(InstructionType.INIT_UNIFORM)
    ir.add(InstructionType.PHASE_SHIFT, phi=eigenphase_hint)
    ir.add(InstructionType.QFT, n_qubits=n_qubits)
    ir.add(InstructionType.MEASURE_PHASE)
    return ir


def build_shors_ir(n_qubits: int, a: int, mod_n: int) -> QIR:
    """Build Q-IR for Shor's period finding."""
    ir = QIR(name="shors_period", family=AlgorithmFamily.PHASE, n_qubits=n_qubits)
    ir.add(InstructionType.INIT_UNIFORM)
    ir.add(InstructionType.QFT, n_qubits=n_qubits)
    ir.add(InstructionType.PERIOD_FIND, a=a, mod_n=mod_n)
    ir.add(InstructionType.IQFT, n_qubits=n_qubits)
    ir.add(InstructionType.MEASURE)
    return ir


def build_givens_ir(n_qubits: int, pairs: list[tuple[int, int, float]]) -> QIR:
    """
    Build Q-IR for arbitrary unitary via Givens decomposition.
    pairs: list of (i, j, theta) rotations.
    """
    ir = QIR(name="givens_unitary", family=AlgorithmFamily.PHASE, n_qubits=n_qubits)
    ir.add(InstructionType.INIT_UNIFORM)
    for i, j, theta in pairs:
        ir.add(InstructionType.GIVENS, qubits=[i, j], theta=theta)
    ir.add(InstructionType.MEASURE)
    return ir


# ── Generic frontend entry point ──────────────────────────────────────────────

def parse(description: str, n_qubits: int,
          params: Optional[Dict[str, Any]] = None) -> QIR:
    """
    Top-level frontend: description → Q-IR.

    Recognises these algorithm names (case-insensitive):
      grover, qft, qpe, shor, givens

    Falls back to Grover Q-IR for unknown descriptions.
    """
    params = params or {}
    family = classify_algorithm(description, n_qubits)
    desc_lower = description.lower()

    if "shor" in desc_lower or "period" in desc_lower or "factoring" in desc_lower:
        a     = int(params.get("a", 2))
        mod_n = int(params.get("mod_n", params.get("N", 15)))
        return build_shors_ir(n_qubits, a, mod_n)

    if "qpe" in desc_lower or "phase estimation" in desc_lower:
        phi = float(params.get("eigenphase_hint", 0.0))
        return build_qpe_ir(n_qubits, phi)

    if "qft" in desc_lower or "fourier" in desc_lower:
        return build_qft_ir(n_qubits)

    if "givens" in desc_lower or "unitary" in desc_lower:
        pairs_raw = params.get("pairs", [(0, 1, 0.785)])
        pairs = [(int(p[0]), int(p[1]), float(p[2])) for p in pairs_raw]
        return build_givens_ir(n_qubits, pairs)

    # Default: Grover amplitude search
    target = int(params.get("target_index", 0))
    ir = build_grover_ir(n_qubits, target)
    ir.family = family  # may override to HYBRID
    return ir
