"""
Zero-IO Binary Pre-Filter Engine — real implementation (K-249 follow-up,
11.09.2026, audit/findings/K.md).

Partner's original prototype design (D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\
префільтер_фінал.md, src/zero_io.rs) proposed a Rust repr(C, packed)
16-byte PackedBinaryRecord {compound_id: u64, pharmacophore_dim_n: f32,
topo_flags: u32} + a bitmask validity check, with claimed throughput
numbers (419,000+ rec/sec, later "1.333M/sec") that were never measured
in this repository -- confirmed by the partner directly ("файлів не
має, я їх не реалізовував фізично"; later "я працював в НоутбукЛМ, там
агент перевіряв та тестував, але не створював файлів" -- NotebookLM has
no Rust toolchain and cannot produce a real CPU throughput number).

This module is a genuine, runnable Python+numpy implementation of the
SAME binary-record design (same 16-byte layout, same bitmask semantics)
-- not a Rust reimplementation yet (deliberately: measure a cheap,
real baseline first; only invest in a new Rust crate if this proves to
be an actual bottleneck, not the reverse). Does NOT touch or reimplement
core/amplitude_engine.py or any hash-verified file in
core/CORE_FREEZE_CERTIFICATE.md -- scoring is computed ONCE per batch
via the real, already-routed api.routes._engine_shared._amplitude()
engine, matching the same per-batch-not-per-record convention already
established in api/utils/prefilter_jobs.py.

See experiments/prefilter_zero_io/benchmark_zero_io.py for the live,
reproducible throughput measurement -- whatever number that produces on
real hardware is what goes into documentation, not the prototype's
unverified claim.
"""
from __future__ import annotations

import numpy as np

# repr(C, packed) equivalent: u64 + f32 + u32 = 8 + 4 + 4 = 16 bytes,
# no alignment padding (numpy structured dtypes default to align=False).
RECORD_DTYPE = np.dtype([
    ("compound_id", "<u8"),
    ("pharmacophore_dim_n", "<f4"),
    ("topo_flags", "<u4"),
])
assert RECORD_DTYPE.itemsize == 16, (
    f"PackedBinaryRecord layout drifted from the documented 16 bytes: "
    f"{RECORD_DTYPE.itemsize}"
)

# Same 4-bit requirement mask as the prototype's is_valid_candidate().
# K-275 (14.09.2026, audit/findings/K.md, Dissertation §6.3): fixed a
# real docstring/code discrepancy found by direct reading of the actual
# bit-setting logic (api/utils/prefilter_jobs.py) -- this comment
# previously claimed "no Brenk alert (bit2)", but no Brenk-specific
# check exists anywhere in Stage 0; bit2 is set from the SAME property-
# based _pains_alert() result as bit1's neighbor, and the real ordering
# is: valid parse (bit0) + Lipinski pass (bit1) + no property-based
# PAINS alert (bit2) + ring descriptors available (bit3, K-249/K-252's
# rigidity_factor precondition, not "charset-valid SMILES" -- charset
# validation happens even earlier, before a compound reaches this mask
# at all).
REQUIRED_MASK = 0b01111


def pack_records(
    compound_ids: np.ndarray,
    pharmacophore_dim_n: np.ndarray,
    topo_flags: np.ndarray,
) -> bytes:
    """Encode parallel arrays into one contiguous 16-byte-per-record
    binary buffer -- the "no text SMILES parsing in the hot loop" design
    the prototype's Zero-IO stage described."""
    n = len(compound_ids)
    if not (len(pharmacophore_dim_n) == n and len(topo_flags) == n):
        raise ValueError("compound_ids/pharmacophore_dim_n/topo_flags must be the same length")
    records = np.zeros(n, dtype=RECORD_DTYPE)
    records["compound_id"] = compound_ids
    records["pharmacophore_dim_n"] = pharmacophore_dim_n
    records["topo_flags"] = topo_flags
    return records.tobytes()


def unpack_records(buffer: bytes) -> np.ndarray:
    """Zero-copy view over a packed binary buffer (np.frombuffer does not
    copy the underlying bytes) -- the actual "Zero-IO" property: no
    per-record Python object allocation, no text parsing."""
    if len(buffer) % RECORD_DTYPE.itemsize != 0:
        raise ValueError(
            f"Buffer length {len(buffer)} is not a multiple of the "
            f"{RECORD_DTYPE.itemsize}-byte record size"
        )
    return np.frombuffer(buffer, dtype=RECORD_DTYPE)


# K-265 (12.09.2026, audit/findings/K.md): optional 5th bit for a
# researcher-chosen structural filter catalog (BRENK/NIH/ZINC/ChEMBL-*,
# api/utils/cheminformatics.py::FILTER_CATALOGS) to ACTUALLY gate Stage 0,
# not just inform. Off by default -- REQUIRED_MASK's existing 4 bits
# (valid parse/Lipinski/property-PAINS/ring descriptors) are untouched;
# a caller opts in by passing GATE_STRUCTURAL_FILTER_BIT | REQUIRED_MASK
# as required_mask.
GATE_STRUCTURAL_FILTER_BIT = 0b10000


def is_valid_mask(topo_flags: np.ndarray, required_mask: int = REQUIRED_MASK) -> np.ndarray:
    """Vectorized bitmask validity check -- one array-wide AND+compare,
    not a per-record Python branch."""
    return (topo_flags & required_mask) == required_mask


# K-298 (18.09.2026, audit/findings/K.md): Soft-Margin Gating -- an opt-in
# continuous alternative to bit1's hard Lipinski cutoff above. K-290/291
# measured the real cost of that hard cutoff: Stage 0-2 drops ~27% of true
# actives (137/509 on a real blind DUD-E DPP4 test) before they ever reach
# target-aware scoring, purely because a borderline compound (e.g.
# MW=503.6, 3.6 Da over the 500 Da cutoff, otherwise fully compliant) is
# indistinguishable from a wildly non-drug-like one under a binary check.
#
# Standard medicinal-chemistry technique (the same "smooth desirability"
# idea QED itself already uses, just applied here to Stage 0's bit1
# instead of a separate downstream score): a continuous penalty per
# property, only above its upper bound, squared and scaled by how far
# past a tolerance width (sigma) the value sits, then combined into a
# multiplier via exp(-gamma * total_penalty) in (0, 1]. A compound right
# at the boundary keeps a multiplier near 1.0; one far past it decays
# toward 0 -- never a fabricated free pass, always a real, disclosed
# penalty carried into the final score (api/utils/prefilter_jobs.py
# multiplies it into score_3d instead of silently dropping the compound).
#
# Off by default (soft_margin_gating=False in run_cascade_stages) --
# reproduces today's exact hard-cutoff behavior unless a caller opts in,
# same discipline as every other cascade parameter added this project.
_SOFT_MARGIN_PROFILE = {
    # property: (upper_bound U, tolerance width sigma, weight w)
    "mw":   (500.0, 50.0, 1.0),
    "logp": (5.0, 0.5, 1.0),
    "hbd":  (5.0, 1.0, 0.5),
    "hba":  (10.0, 2.0, 0.5),
}
_SOFT_MARGIN_GAMMA = 0.5


def soft_margin_multiplier(mw, logp, hbd, hba, gamma: float = _SOFT_MARGIN_GAMMA) -> float:
    """Real-valued M_soft in (0, 1] -- 1.0 means fully within the standard
    Lipinski profile on every property; values below 1.0 quantify how far
    past the boundary the compound sits, one property at a time, summed.
    None for any input is treated the same as the hard-cutoff's own
    "unknown treated permissively" convention (see _lipinski's docstring)
    -- returns 1.0 (no penalty applied) rather than guessing."""
    if mw is None or logp is None or hbd is None or hba is None:
        return 1.0
    total_penalty = 0.0
    for value, (upper, sigma, weight) in zip(
        (mw, logp, hbd, hba), _SOFT_MARGIN_PROFILE.values()
    ):
        diff = max(0.0, float(value) - upper)
        total_penalty += weight * (diff / sigma) ** 2
    import math
    return math.exp(-gamma * total_penalty)


def scan_binary_slice(buffer: bytes, min_score: float, score_p: float) -> np.ndarray:
    """Vectorized scan: returns the compound_id array of every record
    that passes BOTH the topo_flags bitmask validity check and the
    batch-level score_p >= min_score gate.

    score_p is a single float computed ONCE by the caller via the real
    _amplitude() engine (api/routes/_engine_shared.py) before calling
    this function -- this module never recomputes or approximates the
    O(1) amplitude formula itself, matching core/CORE_FREEZE_CERTIFICATE.md's
    boundary (the frozen formula is consumed, never reimplemented)."""
    if score_p < min_score:
        return np.array([], dtype=np.uint64)
    records = unpack_records(buffer)
    valid = is_valid_mask(records["topo_flags"])
    return records["compound_id"][valid]
