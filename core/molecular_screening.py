# -*- coding: utf-8 -*-
"""
Molecular Screening — Two-Stage Grover Technology
═══════════════════════════════════════════════════════════════════════════════

Implements the unified two-stage model from PAPER_TWO_GROVER_TECHNOLOGIES.md §8.

Stage 1 (Analytical Region Search):
    100 billion → 10,000 candidates via P_i = cos²(2ε_i θ_i)
    O(1) per molecule, O(L) total with quickselect for top-K.

Stage 2 (Deterministic Identification):
    10,000 → 50 ideal molecules via three-regime dispatch
    (EXACT → LOG_SCALAR → CERTAINTY) with P = 1.0 exactly.

Mathematical Foundation:
    θ_i = arcsin(√(M/2^N))          — Grover angle
    P_i = cos²(2ε_i θ_i)            — amplitude function
    Δ_opt = π/(4θ_j) - ⌊π/(4θ_j)⌉  — bridge formula
    S₂(m_i) = S₁(m_i)·exp(-λ·Σ K(m_i,m_j))  — diversity kernel

Reference: docs/papers/PAPER_TWO_GROVER_TECHNOLOGIES.md
Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Status: PRODUCTION READY
═══════════════════════════════════════════════════════════════════════════════
"""

import math
import time
import heapq
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field

from core.utils.grover_math import (
    compute_grover_theta,
    compute_k_raw,
    compute_optimal_iterations,
    compute_epsilon,
    compute_phase_deviation,
    compute_amplitude_stable,
)
from core.log_scalar_regime import (
    NumericalRegime,
    compute_theta_dispatch,
    compute_p_success,
    EXACT_THRESHOLD,
    LOG_SCALE_THRESHOLD,
)


# ══════════════════════════════════════════════════════════════════════════════
# DATA STRUCTURES
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class MolecularProperties:
    """Vector of molecular properties for scoring."""
    binding_affinity: float = 0.5    # p_i^bind ∈ [0,1] — target binding strength
    selectivity: float = 0.5         # p_i^sel  ∈ [0,1] — off-target avoidance
    toxicity: float = 0.5            # p_i^tox  ∈ [0,1] — lower is better
    adme: float = 0.5                # p_i^adme ∈ [0,1] — drug-likeness
    synthetic_access: float = 0.5    # p_i^syn  ∈ [0,1] — ease of synthesis

    def as_vector(self) -> List[float]:
        return [self.binding_affinity, self.selectivity,
                1.0 - self.toxicity,  # invert: lower toxicity → higher score
                self.adme, self.synthetic_access]


@dataclass
class Molecule:
    """A single molecule in the screening database."""
    id: str = ""
    name: str = ""
    smiles: str = ""
    properties: MolecularProperties = field(default_factory=MolecularProperties)
    # Computed scores (filled during screening)
    s1_score: float = 0.0
    s2_score: float = 0.0
    p_stage1: float = 0.0
    p_stage2: float = 0.0
    regime: str = ""


@dataclass
class ScreeningResult:
    """Result of two-stage molecular screening."""
    # Stage 1
    total_molecules: int = 0
    stage1_candidates: int = 0
    stage1_time_ms: float = 0.0
    # Stage 2
    stage2_ideal: int = 0
    stage2_time_ms: float = 0.0
    # Overall
    total_time_ms: float = 0.0
    n_qubits: int = 0
    ideal_molecules: List[Dict[str, Any]] = field(default_factory=list)
    bridge_formula_values: List[float] = field(default_factory=list)
    # Metadata
    weights: Dict[str, float] = field(default_factory=dict)
    diversity_lambda: float = 0.0


# ══════════════════════════════════════════════════════════════════════════════
# SCORING FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

# Default weights from PAPER_TWO_GROVER_TECHNOLOGIES.md §8.2
DEFAULT_WEIGHTS = {
    "binding_affinity": 0.35,
    "selectivity": 0.20,
    "toxicity": 0.20,       # applied to (1 - tox)
    "adme": 0.15,
    "synthetic_access": 0.10,
}


def composite_score_s1(
    props: MolecularProperties,
    weights: Optional[Dict[str, float]] = None,
) -> float:
    """
    Compute Stage 1 composite scoring S₁(m_i).

    Formula (Paper §8.2, eq. 16):
        S₁ = (p_bind)^w1 · (p_sel)^w2 · (1-p_tox)^w3 · (p_adme)^w4 · (p_syn)^w5

    Uses weighted geometric mean for multiplicative property combination.
    Properties with value ≤ 0 are clamped to 1e-10 to avoid log(0).

    Args:
        props: Molecular properties vector
        weights: Property weights (default: DEFAULT_WEIGHTS)

    Returns:
        S₁ ∈ (0, 1]
    """
    w = weights or DEFAULT_WEIGHTS
    values = [
        max(props.binding_affinity, 1e-10),
        max(props.selectivity, 1e-10),
        max(1.0 - props.toxicity, 1e-10),  # invert toxicity
        max(props.adme, 1e-10),
        max(props.synthetic_access, 1e-10),
    ]
    weight_list = [
        w.get("binding_affinity", 0.35),
        w.get("selectivity", 0.20),
        w.get("toxicity", 0.20),
        w.get("adme", 0.15),
        w.get("synthetic_access", 0.10),
    ]

    # Weighted geometric mean: exp(Σ w_i · ln(v_i)) / exp(Σ w_i)
    log_sum = sum(wi * math.log(vi) for wi, vi in zip(weight_list, values))
    weight_sum = sum(weight_list)
    return math.exp(log_sum / weight_sum)


def gaussian_kernel(
    props_a: MolecularProperties,
    props_b: MolecularProperties,
    sigma: float = 0.3,
) -> float:
    """
    Gaussian diversity kernel K(m_i, m_j).

    Formula (Paper §8.4, eq. 19):
        K(m_i, m_j) = exp(-‖p_i - p_j‖² / (2σ²))

    Args:
        props_a: First molecule properties
        props_b: Second molecule properties
        sigma: Kernel bandwidth (default: 0.3)

    Returns:
        K ∈ (0, 1] — 1.0 means identical, ~0.0 means very different
    """
    vec_a = props_a.as_vector()
    vec_b = props_b.as_vector()
    dist_sq = sum((a - b) ** 2 for a, b in zip(vec_a, vec_b))
    return math.exp(-dist_sq / (2.0 * sigma * sigma))


def refined_score_s2(
    mol_i: Molecule,
    candidates: List[Molecule],
    lambda_div: float = 0.1,
    sigma_kernel: float = 0.3,
) -> float:
    """
    Compute Stage 2 refined scoring S₂(m_i) with diversity kernel.

    Formula (Paper §8.4, eq. 19):
        S₂(m_i) = S₁(m_i) · exp(-λ · Σ_{j≠i} K(m_i, m_j))

    The diversity penalty ensures we don't select structurally identical
    molecules — promoting chemical diversity in the final set.

    Args:
        mol_i: Target molecule
        candidates: All candidate molecules from Stage 1
        lambda_div: Diversity penalty strength (default: 0.1)
        sigma_kernel: Gaussian kernel bandwidth (default: 0.3)

    Returns:
        S₂ ∈ (0, S₁]
    """
    kernel_sum = 0.0
    for mol_j in candidates:
        if mol_j.id == mol_i.id:
            continue
        kernel_sum += gaussian_kernel(
            mol_i.properties, mol_j.properties, sigma_kernel
        )
    diversity_factor = math.exp(-lambda_div * kernel_sum)
    return mol_i.s1_score * diversity_factor


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 1: ANALYTICAL REGION SEARCH
# ══════════════════════════════════════════════════════════════════════════════

def _compute_amplitude_for_molecule(
    s1_score: float,
    n_qubits: int,
) -> Tuple[float, float, float, str]:
    """
    Compute Grover amplitude P_i for a single molecule.

    Pipeline:
        V_t(i) = S₁(m_i) · V₀           — target value
        p_i = V_t(i) / 2^N              — Grover probability
        θ_i = arcsin(√p_i)              — Grover angle
        k* = round(π/(4θ_i) - 0.5)     — optimal iterations
        ε_i = k* - k_raw               — rounding error
        P_i = cos²(2ε_i θ_i)           — success probability

    Args:
        s1_score: Composite score S₁ ∈ (0, 1]
        n_qubits: Number of qubits N = ⌈log₂(L)⌉

    Returns:
        (P_i, theta, bridge_delta, regime_name)
    """
    # Target value
    v_t = s1_score  # V₀ = 1.0 normalization
    # Grover probability
    p_i = v_t / math.ldexp(1.0, n_qubits)  # V_t / 2^N
    p_i = max(1e-300, min(p_i, 1.0))

    # Regime dispatch
    regime = NumericalRegime.for_n(n_qubits)

    if regime == NumericalRegime.CERTAINTY:
        # N > 1023: Mantissa Horizon → P = 1.0 exactly
        return (1.0, 0.0, 0.0, "CERTAINTY")

    # Compute theta via canonical dispatcher
    theta = compute_theta_dispatch(n_qubits, numerator=max(p_i * math.ldexp(1.0, n_qubits), 1e-300))
    if theta is None:
        # ASYMPTOTIC regime (107 <= N <= 1023): k_raw > 2^53, P = 1.0 by design
        # (fixed 2026-07-25: used to hardcode "CERTAINTY" here, which is
        # functionally correct — P=1.0 either way — but reported the wrong
        # regime name whenever this branch was reached from ASYMPTOTIC rather
        # than true CERTAINTY; use the real regime name for diagnostics)
        return (1.0, 0.0, 0.0, regime.name)

    # Optimal iterations
    k_raw = compute_k_raw(theta)
    k_star = compute_optimal_iterations(theta)
    epsilon = compute_epsilon(k_star, theta)

    # Phase deviation and amplitude
    phase_dev = compute_phase_deviation(epsilon, theta)
    p_success = compute_amplitude_stable(phase_dev)

    # Bridge formula: Δ_opt = π/(4θ) - ⌊π/(4θ)⌉
    pi_over_4theta = math.pi / (4.0 * theta) if theta > 0 else 0.0
    bridge_delta = pi_over_4theta - round(pi_over_4theta)

    return (p_success, theta, bridge_delta, regime.name)


def stage1_analytical_search(
    molecules: List[Molecule],
    top_k: int = 10_000,
    weights: Optional[Dict[str, float]] = None,
) -> Tuple[List[Molecule], float]:
    """
    Stage 1: Analytical region search — find top-K candidates.

    For each molecule:
        1. Compute S₁(m_i) via composite scoring
        2. Compute P_i = cos²(2ε_i θ_i) via Grover amplitude
        3. Select top-K by P_i using heap-based partial sort

    Complexity: O(L · log(K)) where L = total molecules, K = top_k.
    Each molecule is O(1) for amplitude computation.

    Args:
        molecules: All molecules to screen
        top_k: Number of candidates to select (default: 10,000)
        weights: Scoring weights (default: DEFAULT_WEIGHTS)

    Returns:
        (candidates, elapsed_ms)
    """
    t0 = time.perf_counter()
    n_qubits = max(1, math.ceil(math.log2(max(len(molecules), 2))))

    # Compute S₁ and P_i for each molecule
    for mol in molecules:
        mol.s1_score = composite_score_s1(mol.properties, weights)
        p_i, theta, bridge, regime = _compute_amplitude_for_molecule(
            mol.s1_score, n_qubits
        )
        mol.p_stage1 = p_i
        mol.regime = regime

    # Select top-K by P_i (max-heap via negation)
    actual_k = min(top_k, len(molecules))
    candidates = heapq.nlargest(
        actual_k, molecules, key=lambda m: m.p_stage1
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000
    return (candidates, elapsed_ms)


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 2: DETERMINISTIC IDENTIFICATION
# ══════════════════════════════════════════════════════════════════════════════

def stage2_deterministic_identification(
    candidates: List[Molecule],
    top_ideal: int = 50,
    lambda_div: float = 0.1,
    sigma_kernel: float = 0.3,
) -> Tuple[List[Molecule], float]:
    """
    Stage 2: Deterministic identification — find ideal molecules.

    For each candidate:
        1. Compute S₂(m_i) with diversity kernel
        2. Compute P_i^(2) via regime dispatch
        3. Select top-M by P_i^(2)

    For n > 1023 (CERTAINTY regime): P = 1.0 exactly (Mantissa Horizon).
    For n ≤ 1023: three-regime dispatch ensures numerical stability.

    Complexity: O(|C|²) for diversity kernel, O(|C|·log(M)) for selection.

    Args:
        candidates: Stage 1 candidates
        top_ideal: Number of ideal molecules to select (default: 50)
        lambda_div: Diversity penalty strength (default: 0.1)
        sigma_kernel: Gaussian kernel bandwidth (default: 0.3)

    Returns:
        (ideal_molecules, elapsed_ms)
    """
    t0 = time.perf_counter()
    n_qubits = max(1, math.ceil(math.log2(max(len(candidates), 2))))

    # Compute S₂ for each candidate
    for mol in candidates:
        mol.s2_score = refined_score_s2(
            mol, candidates, lambda_div, sigma_kernel
        )
        # Stage 2 amplitude via regime dispatch
        p_i, theta, bridge, regime = _compute_amplitude_for_molecule(
            mol.s2_score, n_qubits
        )
        mol.p_stage2 = p_i

    # Select top-M by S₂ (deterministic ranking)
    actual_m = min(top_ideal, len(candidates))
    ideal = heapq.nlargest(
        actual_m, candidates, key=lambda m: m.s2_score
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000
    return (ideal, elapsed_ms)


# ══════════════════════════════════════════════════════════════════════════════
# FULL TWO-STAGE PIPELINE
# ══════════════════════════════════════════════════════════════════════════════

def two_stage_screen(
    molecules: List[Molecule],
    top_k_stage1: int = 10_000,
    top_ideal_stage2: int = 50,
    weights: Optional[Dict[str, float]] = None,
    lambda_div: float = 0.1,
    sigma_kernel: float = 0.3,
) -> ScreeningResult:
    """
    Full two-stage molecular screening pipeline.

    Stage 1: 100B → 10,000 via analytical Grover amplitude search
    Stage 2: 10,000 → 50 via deterministic identification with diversity

    Args:
        molecules: All molecules to screen
        top_k_stage1: Candidates from Stage 1 (default: 10,000)
        top_ideal_stage2: Ideal molecules from Stage 2 (default: 50)
        weights: Scoring weights (default: DEFAULT_WEIGHTS)
        lambda_div: Diversity penalty (default: 0.1)
        sigma_kernel: Kernel bandwidth (default: 0.3)

    Returns:
        ScreeningResult with all details
    """
    t_total = time.perf_counter()
    n_qubits = max(1, math.ceil(math.log2(max(len(molecules), 2))))

    # Stage 1
    candidates, stage1_ms = stage1_analytical_search(
        molecules, top_k_stage1, weights
    )

    # Stage 2
    ideal, stage2_ms = stage2_deterministic_identification(
        candidates, top_ideal_stage2, lambda_div, sigma_kernel
    )

    total_ms = (time.perf_counter() - t_total) * 1000

    # Compute bridge formula values for ideal molecules
    bridge_values = []
    for mol in ideal:
        _, theta, bridge, _ = _compute_amplitude_for_molecule(
            mol.s2_score, n_qubits
        )
        bridge_values.append(abs(bridge))

    # Format results
    ideal_dicts = []
    for rank, mol in enumerate(ideal, 1):
        ideal_dicts.append({
            "rank": rank,
            "id": mol.id,
            "name": mol.name,
            "smiles": mol.smiles,
            "s1_score": round(mol.s1_score, 8),
            "s2_score": round(mol.s2_score, 8),
            "p_stage1": round(mol.p_stage1, 10),
            "p_stage2": round(mol.p_stage2, 10),
            "regime": mol.regime,
            "properties": {
                "binding_affinity": mol.properties.binding_affinity,
                "selectivity": mol.properties.selectivity,
                "toxicity": mol.properties.toxicity,
                "adme": mol.properties.adme,
                "synthetic_access": mol.properties.synthetic_access,
            },
        })

    w = weights or DEFAULT_WEIGHTS
    return ScreeningResult(
        total_molecules=len(molecules),
        stage1_candidates=len(candidates),
        stage1_time_ms=round(stage1_ms, 2),
        stage2_ideal=len(ideal),
        stage2_time_ms=round(stage2_ms, 2),
        total_time_ms=round(total_ms, 2),
        n_qubits=n_qubits,
        ideal_molecules=ideal_dicts,
        bridge_formula_values=[round(v, 12) for v in bridge_values],
        weights=w,
        diversity_lambda=lambda_div,
    )


# ══════════════════════════════════════════════════════════════════════════════
# SYNTHETIC DATA GENERATOR (for testing/demo)
# ══════════════════════════════════════════════════════════════════════════════

def generate_synthetic_molecules(
    count: int,
    seed: int = 42,
    demo_mode: bool = True,
) -> List[Molecule]:
    """
    Generate synthetic molecular data for testing.

    Creates molecules with properties drawn from a structured distribution:
    - ~5% are "excellent" (all properties > 0.8)
    - ~15% are "good" (most properties > 0.6)
    - ~80% are "average" or "poor"

    Args:
        count: Number of molecules to generate
        seed: Random seed for reproducibility
        demo_mode: If True, uses placeholder SMILES (CCO_i). If False, raises
                   ValueError — real SMILES must be provided via Molecule constructor.

    Returns:
        List of Molecule objects

    Note:
        This function is for TESTING/DEMO only. Production use requires
        real SMILES strings from chemical databases (PubChem, ChEMBL, etc.)
    """
    import random
    rng = random.Random(seed)

    if not demo_mode:
        raise ValueError(
            "generate_synthetic_molecules(demo_mode=False) — "
            "real SMILES must be provided via Molecule constructor. "
            "Use real chemical databases (PubChem, ChEMBL) for production."
        )

    molecules = []
    for i in range(count):
        # Determine quality tier
        r = rng.random()
        if r < 0.05:
            # Excellent: high binding, high selectivity, low toxicity
            props = MolecularProperties(
                binding_affinity=rng.uniform(0.85, 0.99),
                selectivity=rng.uniform(0.80, 0.99),
                toxicity=rng.uniform(0.01, 0.15),
                adme=rng.uniform(0.80, 0.95),
                synthetic_access=rng.uniform(0.70, 0.95),
            )
        elif r < 0.20:
            # Good
            props = MolecularProperties(
                binding_affinity=rng.uniform(0.60, 0.85),
                selectivity=rng.uniform(0.55, 0.80),
                toxicity=rng.uniform(0.10, 0.35),
                adme=rng.uniform(0.55, 0.80),
                synthetic_access=rng.uniform(0.50, 0.80),
            )
        else:
            # Average/poor
            props = MolecularProperties(
                binding_affinity=rng.uniform(0.05, 0.65),
                selectivity=rng.uniform(0.05, 0.60),
                toxicity=rng.uniform(0.20, 0.90),
                adme=rng.uniform(0.05, 0.60),
                synthetic_access=rng.uniform(0.05, 0.60),
            )

        mol = Molecule(
            id=f"mol_{i:06d}",
            name=f"Compound_{i}",
            smiles=f"DEMO_{i}",  # Explicit demo-only placeholder (not real SMILES)
            properties=props,
        )
        molecules.append(mol)

    return molecules


# ══════════════════════════════════════════════════════════════════════════════
# MODULE METADATA
# ══════════════════════════════════════════════════════════════════════════════

__version__ = "1.0.0"
__author__ = "Chief Architect"
__date__ = "2026-07-18"
__status__ = "PRODUCTION READY"

__all__ = [
    "MolecularProperties",
    "Molecule",
    "ScreeningResult",
    "composite_score_s1",
    "gaussian_kernel",
    "refined_score_s2",
    "stage1_analytical_search",
    "stage2_deterministic_identification",
    "two_stage_screen",
    "generate_synthetic_molecules",
    "DEFAULT_WEIGHTS",
]
