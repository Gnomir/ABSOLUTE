# -*- coding: utf-8 -*-
"""
tensor.py — Hilbert block (tensor-product) decomposition control plane.

Answers the single hardest objection raised against the Golden Zone — both in
the monograph reviews ("you artificially chop rich 3D reality down to a flat
106-scalar") and in this architecture's own manifesto: *what if a domain
genuinely needs more than 106 phase dimensions?*

The naive answer — keep feeding one channel and let Soft-Clipping saturate it
toward ``n_eff -> 106`` — DESTROYS resolution: two extremely active systems both
collapse onto the same saturated channel and become indistinguishable. This
module implements the *correct* answer instead:

    H_total = H_1 (x) H_2 (x) ... (x) H_m ,   each block n_i <= GOLDEN_MAX_N

* partition the input variables into blocks;
* adapt EACH block independently through the SSOT :func:`adaptation.
  effective_dimensionality` (so every block n_i is guaranteed <= 106 — never a
  hand-rolled clamp);
* evaluate each block's amplitude through the frozen :func:`golden.
  evaluate_amplitude` (byte-identical to the kernel, no duplicated math);
* recombine the block probabilities in LOG space. For independent tensor-factor
  sub-systems the joint success probability is the product ``P = prod(P_i)``,
  computed additively in the exponent ``sum(ln P_i)`` — the same log-space
  recombination ``golden.py`` already uses for the angle.

Every factor stays a normal, full-53-bit-mantissa Golden-Zone quantity; the
composition that "exceeds 106" happens ONLY in log space, where it is exact.
The realized total phase dimensionality ``sum(n_i)`` may exceed 106 while no
single block ever crosses the Mantissa Horizon.

HONESTY:
* The product-of-factors combination assumes the blocks are INDEPENDENT tensor
  factors of the joint state. Correlated sub-systems would need the joint
  (non-factorised) amplitude, which this control plane does NOT model — it
  composes independent channels. This is stated, not hidden.
* ``sum(ln P_i)`` can underflow to 0.0 for many strongly-decaying blocks; that
  is reported faithfully (``combined_probability`` floors at 0.0), never masked.
* This module performs NO amplitude math of its own — it only decides how many
  Golden-Zone channels to open and how to combine them in log space.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from .adaptation import (
    DEFAULT_MAPPING,
    MAX_DYNAMIC_VARIABLES,
    MIN_DYNAMIC_VARIABLES,
    VariableDescriptor,
    effective_dimensionality,
)
from .golden import GOLDEN_MAX_N, evaluate_amplitude

# Partitioning policy (NOT a math constant): how many input variables feed one
# Golden-Zone channel before we open a new tensor factor. Small blocks keep each
# channel's normalised spectrum interpretable; the tensor product spans as many
# variables as the domain truly has.
DEFAULT_BLOCK_VARIABLES = 6


class TensorError(ValueError):
    """A decomposition request violates the block/Golden-Zone invariants."""


@dataclass(frozen=True)
class TensorBlock:
    """One independent Golden-Zone channel of the tensor product."""

    index: int
    names: List[str]
    n_eff: float
    engine_qubits: int
    probability: float
    target: float

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "names": list(self.names),
            "n_eff": self.n_eff,
            "engine_qubits": self.engine_qubits,
            "probability": self.probability,
            "target": self.target,
            "golden_zone": self.n_eff <= GOLDEN_MAX_N,
        }


@dataclass(frozen=True)
class TensorResult:
    """A full tensor-product decomposition and its log-space recombination."""

    blocks: List[TensorBlock] = field(default_factory=list)
    mapping: str = DEFAULT_MAPPING

    @property
    def block_count(self) -> int:
        return len(self.blocks)

    @property
    def sum_n_eff(self) -> float:
        """Total realised phase dimensionality (may legitimately exceed 106)."""
        return sum(b.n_eff for b in self.blocks)

    @property
    def guaranteed_golden_zone(self) -> bool:
        return all(b.n_eff <= GOLDEN_MAX_N for b in self.blocks)

    @property
    def log_probability(self) -> Optional[float]:
        """``sum(ln P_i)`` — the additive recombination; None if a factor is 0."""
        terms = []
        for b in self.blocks:
            if b.probability <= 0.0:
                return None
            terms.append(math.log(b.probability))
        return sum(terms) if terms else 0.0

    @property
    def combined_probability(self) -> float:
        """``prod(P_i)`` via the log-space sum; floors to 0.0 on underflow."""
        lp = self.log_probability
        if lp is None:
            return 0.0
        return max(0.0, min(1.0, math.exp(lp)))

    def as_dict(self) -> dict:
        return {
            "block_count": self.block_count,
            "mapping": self.mapping,
            "sum_n_eff": self.sum_n_eff,
            "guaranteed_golden_zone": self.guaranteed_golden_zone,
            "log_probability": self.log_probability,
            "combined_probability": self.combined_probability,
            "blocks": [b.as_dict() for b in self.blocks],
        }


def decompose_variables(
    descriptors: Sequence[VariableDescriptor],
    values: Optional[Sequence[float]] = None,
    *,
    block_variables: int = DEFAULT_BLOCK_VARIABLES,
) -> List[Tuple[List[VariableDescriptor], Optional[List[float]]]]:
    """Chunk ``descriptors`` (and aligned ``values``) into blocks of <= ``block_variables``.

    Raises:
        TensorError: empty input, an out-of-range block size, or a values/descriptors
            length mismatch.
    """
    if not descriptors:
        raise TensorError("tensor decomposition needs at least one variable")
    if not (MIN_DYNAMIC_VARIABLES <= block_variables <= MAX_DYNAMIC_VARIABLES):
        raise TensorError(
            f"block_variables={block_variables} outside "
            f"[{MIN_DYNAMIC_VARIABLES}, {MAX_DYNAMIC_VARIABLES}]"
        )
    if values is not None and len(values) != len(descriptors):
        raise TensorError(
            f"values length {len(values)} != descriptor count {len(descriptors)}"
        )

    out: List[Tuple[List[VariableDescriptor], Optional[List[float]]]] = []
    n = len(descriptors)
    for start in range(0, n, block_variables):
        block = list(descriptors[start:start + block_variables])
        block_values = list(values[start:start + block_variables]) if values is not None else None
        out.append((block, block_values))
    return out


def tensor_amplitude(
    descriptors: Sequence[VariableDescriptor],
    values: Optional[Sequence[float]] = None,
    *,
    block_variables: int = DEFAULT_BLOCK_VARIABLES,
    target: float = 1.0,
    mapping: str = DEFAULT_MAPPING,
) -> TensorResult:
    """Decompose a wide domain into Golden-Zone tensor factors and combine them.

    Each block is adapted (``n_i <= GOLDEN_MAX_N`` by the SSOT) and evaluated
    through the frozen kernel; the joint probability is the log-space product of
    the independent block amplitudes.
    """
    chunks = decompose_variables(
        descriptors, values, block_variables=block_variables
    )
    blocks: List[TensorBlock] = []
    for index, (block_desc, block_vals) in enumerate(chunks):
        adaptation = effective_dimensionality(block_desc, block_vals, mapping=mapping)
        # Defensive circuit breaker: the SSOT already guarantees this, but a
        # block past the horizon would silently poison the whole product.
        if adaptation.n_eff > GOLDEN_MAX_N:
            raise TensorError(
                f"block {index} left the Golden Zone (n_eff={adaptation.n_eff}); "
                "refusing to combine a non-Golden-Zone factor"
            )
        probability = evaluate_amplitude(adaptation.engine_qubits, target)
        blocks.append(
            TensorBlock(
                index=index,
                names=[d.name for d in block_desc],
                n_eff=adaptation.n_eff,
                engine_qubits=adaptation.engine_qubits,
                probability=probability,
                target=target,
            )
        )
    return TensorResult(blocks=blocks, mapping=mapping)


__all__ = [
    "DEFAULT_BLOCK_VARIABLES",
    "TensorError",
    "TensorBlock",
    "TensorResult",
    "decompose_variables",
    "tensor_amplitude",
]
