# -*- coding: utf-8 -*-
"""φ-equidistributed representative sampling for expensive per-item work
over large real libraries.

Motivation (found live, 2026-08-13): POST /pharma/admet's ML path (hERG/
DILI RandomForest + CNS-penetration RandomForest, both needing an RDKit
parse + descriptor pass per compound — not vectorizable the way pure
NumPy scoring is) measured at ~396ms/compound in the deployed container.
ADMETRequest.compounds' own documented max_length is 100_000 -- running
ML on every compound in one request projects to ~11 HOURS, which is not
a "slow response", it's a request that can never complete. The rest of
this codebase already established the pattern for exactly this situation
(core/target_reference_screening.py, core/budget_hit_selector.py): don't
run the expensive path on all N when N makes that impossible, run it on
a bounded, honestly-disclosed representative subset instead.

Why golden-ratio (φ) equidistribution instead of naive evenly-spaced
stride sampling (e.g. numpy.linspace): real uploaded compound libraries
are frequently NOT randomly ordered -- vendor catalogs are commonly
grouped by synthesis campaign, scaffold family, or microplate position
(e.g. every 96 rows = one plate). A fixed-stride sample can alias against
that periodic structure (a stride that is a multiple of 96 would sample
the same plate position every time). The fractional parts of i*psi
(psi = 1/phi, the golden ratio conjugate) are a textbook low-discrepancy
("golden ratio" / Fibonacci lattice) sequence: irrational step size means
it never resonates with any integer period in the data's original order,
while still covering [0, n) with proven uniform density (Weyl
equidistribution theorem) -- see holomisha/server/core/precognition.py's
docstring for the same property used in a different (code-scanning)
context. This module is a standalone, medicine-domain implementation
(core/ never imports across the holomisha service boundary -- see
docs/ARCHITECTURE.md's INT-05 on why the two stay HTTP-decoupled, not
directly linked Python modules).
"""
import math
from typing import List

_PHI: float = (1.0 + math.sqrt(5.0)) / 2.0   # 1.618033988749895
_PSI: float = _PHI - 1.0                       # 0.618033988749895 = 1/phi


def precognition_sample_size(n_total: int) -> int:
    """sqrt(N) -- the same analytically-justified representative sample
    size already validated in api/routes/pharma_discovery.py's
    _precognition_sample() and benchmark_precognition_timing.py. Single
    source of truth so both call sites agree on the formula."""
    return max(1, int(math.sqrt(max(0, n_total))))


def phi_equidistant_indices(n_total: int, k: int) -> List[int]:
    """k deterministic, Weyl-equidistributed indices in [0, n_total).

    Same input always returns the same output (no RNG, no seed) --
    matches this project's determinism-first discipline. Sorted
    ascending so callers can zip against the original ordered list.
    """
    if n_total <= 0 or k <= 0:
        return []
    k = min(k, n_total)

    seen = set()
    indices: List[int] = []
    i = 1
    # Collisions are rare for k << n_total (golden-ratio sequences are
    # low-discrepancy, not perfectly non-colliding at integer resolution)
    # -- the multiplier bounds the retry loop even in the k ~= n_total
    # edge case, where collisions become unavoidable and this simply
    # degrades toward "most of [0, n_total)", never fewer than k unique
    # positions when k <= n_total.
    max_attempts = n_total * 4 + 16
    attempts = 0
    while len(indices) < k and attempts < max_attempts:
        pos = int(((i * _PSI) % 1.0) * n_total)
        if pos >= n_total:
            pos = n_total - 1
        if pos not in seen:
            seen.add(pos)
            indices.append(pos)
        i += 1
        attempts += 1

    indices.sort()
    return indices
