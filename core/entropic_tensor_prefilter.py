"""
Analytical 3D Entropic Tensor Engine — real implementation (K-249/K-250/
K-251 follow-up, 11.09.2026, audit/findings/K.md).

Partner's prototype (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\префільтер_фінал.md,
src/entropic_tensor.rs) claimed "146,395 3D-eval/sec" -- same unverified
NotebookLM origin as K-250/K-251's numbers, never measured on real
hardware. Same discipline: real Python+numpy implementation, real
benchmark, real number, whatever it turns out to be.

Faithful to the prototype's analytical model (not a real 3D docking/MD
simulation -- an O(1) closed-form estimate of conformational entropy
loss, scaffold rigidity, and steric clash, without generating any 3D
conformer):

  TΔS_rot  = γ_rot · N_rot · ln(3)                    (rotameric entropy loss)
  rigidity = N_ring_heavy / N_heavy_total, clamped [0,1]
  ΔG_steric = 0.005 · (max(V_mol - V_pocket, 0) / 10)²
  penalty  = clamp(TΔS_rot · (1 - rigidity) + ΔG_steric, 0, 1)
  score_3d = clamp(base_p - penalty, 0, 1)

base_p is the SAME single per-batch score the caller already computed
via the real _amplitude()/_dominant() engine (api/routes/_engine_shared.py,
same convention as api/utils/prefilter_jobs.py/core/hilbert_tree_prefilter.py)
-- this module never touches or reimplements the frozen O(1) formula
itself (core/CORE_FREEZE_CERTIFICATE.md), only the entropy/rigidity/
steric penalty layered on top of it.

Also exposes delta_g_kcal_mol(), converting the [0,1] probability score
into an approximate binding free energy estimate (kcal/mol) via the same
Boltzmann-style ΔG ≈ -RT·ln(P) form already used elsewhere in this
codebase (api/routes/pharma.py's real ΔG/Ki estimation) -- not a new
physical claim, the same established conversion. RT_KCAL here matches
pharma.py's own constant (0.001987 kcal/(mol·K) x 310.15K physiological
temperature = 0.6162 kcal/mol), NOT the prototype's room-temperature
298K value (0.593) -- verified live against api/routes/pharma.py before
writing this, rather than trusting the prototype's own number.
"""
from __future__ import annotations

import math
from typing import Union

import numpy as np

ArrayOrFloat = Union[float, np.ndarray]

GAMMA_ROT = 0.015
STATES_PER_BOND = 3.0
_LN_STATES_PER_BOND = math.log(STATES_PER_BOND)
STERIC_COEFF = 0.005
# Same constant/derivation as api/routes/pharma.py's _RT_KCAL (physiological
# 310.15K/37C, not the prototype's room-temperature 298K/0.593 value).
RT_KCAL = 0.001987 * 310.15
LOG_EPSILON = 1e-12


def rotameric_entropy_loss(rotatable_bonds: ArrayOrFloat) -> ArrayOrFloat:
    """TΔS_rot = γ_rot · N_rot · ln(3) -- entropy cost of freezing each
    rotatable bond into one of ~3 staggered rotamer states on binding."""
    return GAMMA_ROT * np.asarray(rotatable_bonds, dtype=np.float64) * _LN_STATES_PER_BOND


def rigidity_factor(ring_heavy_atoms: ArrayOrFloat, total_heavy_atoms: ArrayOrFloat) -> ArrayOrFloat:
    """Fraction of heavy atoms that are part of a ring system -- a proxy
    for scaffold rigidity (0 = fully flexible, 1 = fully ring-locked).
    total_heavy_atoms=0 -> 0.0 (matches the Rust reference's explicit
    zero-guard, not a division-by-zero NaN)."""
    total = np.asarray(total_heavy_atoms, dtype=np.float64)
    ring = np.asarray(ring_heavy_atoms, dtype=np.float64)
    safe_total = np.where(total == 0, 1.0, total)
    factor = np.clip(ring / safe_total, 0.0, 1.0)
    return np.where(total == 0, 0.0, factor)


def steric_clash_penalty(
    molecular_volume_angstrom3: ArrayOrFloat,
    target_pocket_volume_angstrom3: ArrayOrFloat,
) -> ArrayOrFloat:
    """0 when the molecule fits inside the pocket volume; quadratic
    penalty (per 10 Å³ excess) once it doesn't."""
    mol_vol = np.asarray(molecular_volume_angstrom3, dtype=np.float64)
    pocket_vol = np.asarray(target_pocket_volume_angstrom3, dtype=np.float64)
    excess = np.maximum(mol_vol - pocket_vol, 0.0)
    return STERIC_COEFF * (excess / 10.0) ** 2


def net_3d_entropy_penalty(
    rotatable_bonds: ArrayOrFloat,
    ring_heavy_atoms: ArrayOrFloat,
    total_heavy_atoms: ArrayOrFloat,
    molecular_volume_angstrom3: ArrayOrFloat,
    target_pocket_volume_angstrom3: ArrayOrFloat,
) -> ArrayOrFloat:
    net_rotameric = rotameric_entropy_loss(rotatable_bonds) * (
        1.0 - rigidity_factor(ring_heavy_atoms, total_heavy_atoms)
    )
    steric = steric_clash_penalty(molecular_volume_angstrom3, target_pocket_volume_angstrom3)
    return np.clip(net_rotameric + steric, 0.0, 1.0)


def calculate_3d_score(
    base_p: ArrayOrFloat,
    rotatable_bonds: ArrayOrFloat,
    ring_heavy_atoms: ArrayOrFloat,
    total_heavy_atoms: ArrayOrFloat,
    molecular_volume_angstrom3: ArrayOrFloat,
    target_pocket_volume_angstrom3: ArrayOrFloat,
) -> ArrayOrFloat:
    """base_p: the batch-level O(1) amplitude score (scalar or
    broadcastable array), computed by the CALLER via the real
    _amplitude()/_dominant() engine -- this function never computes it."""
    penalty = net_3d_entropy_penalty(
        rotatable_bonds, ring_heavy_atoms, total_heavy_atoms,
        molecular_volume_angstrom3, target_pocket_volume_angstrom3,
    )
    return np.clip(np.asarray(base_p, dtype=np.float64) - penalty, 0.0, 1.0)


def delta_g_kcal_mol(score_3d: ArrayOrFloat) -> ArrayOrFloat:
    """Approximate Boltzmann-style binding free energy (kcal/mol) from
    the [0,1] 3D-adjusted score -- lower (more negative) = tighter
    predicted binding. Same RT_KCAL constant/ΔG≈-RT·ln(P) form already
    established elsewhere in this codebase (api/routes/pharma.py)."""
    safe_p = np.maximum(np.asarray(score_3d, dtype=np.float64), LOG_EPSILON)
    return -RT_KCAL * np.log(safe_p)
