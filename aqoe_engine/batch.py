# -*- coding: utf-8 -*-
"""
batch.py — ``.lse`` fixed-columnar binary batch codec (Data Ingestion plane).

The LogScalar DDLA manifesto's *Supporting Subdomain: Data Ingestion & Pipeline*
promises that, during the compute loop, the system abandons SMILES/CSV/JSON text
for a compact binary columnar layout (``FixedMolecularBatch<131072>``, ``.lse``)
that a native consumer can hand straight to the kernel at an L3 cache-line
boundary. This module implements that *format* faithfully and deterministically:

    [ 64-byte header ][ weights | lo | hi ][ row-major f64 matrix ][ meta JSON ]

* Little-endian IEEE-754 double columns via ``struct`` (stdlib only) — byte-for-byte
  reproducible: encoding the same logical batch twice yields identical bytes.
* A 64-byte header frames the numeric payload so a downstream native reader can
  ``mmap`` the columns starting on a cache-line boundary.

HONESTY NOTE (what this is NOT). This module provides the *serialisation format*
only. The manifesto's surrounding claims are deliberately not faked here:

* io_uring / zero-copy async I/O — not implemented in this frozen pure-Python
  package (see :mod:`aqoe_engine.hardware`, which reports it ``not_wired_in_core``).
* Actual physical memory alignment — CPython ``bytes`` objects are not
  cache-line-aligned; only the *layout* is, so a native consumer can align it.
* ``row_capacity`` is a fixed allocation ceiling (default 131_072, the manifesto's
  batch size), validated on ingest, not a promise of GPU/PCIe-free transport.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from typing import List, Optional, Sequence

from .adaptation import (
    AdaptationResult,
    DEFAULT_MAPPING,
    MAX_DYNAMIC_VARIABLES,
    MIN_DYNAMIC_VARIABLES,
    VariableDescriptor,
    effective_dimensionality,
)

MAGIC = b"LSE1"
VERSION = 1
HEADER_BYTES = 64
DEFAULT_ROW_CAPACITY = 131_072   # the manifesto's FixedMolecularBatch<131072>

# header: magic(4s) version(H) flags(H) n_vars(I) n_rows(I) row_capacity(I)
_HEADER_FMT = "<4sHHIII"
_HEADER_SIZE = struct.calcsize(_HEADER_FMT)
assert _HEADER_SIZE <= HEADER_BYTES

_F64 = "<d"


class BatchError(ValueError):
    """A batch is malformed, truncated, or violates the format invariants."""


def _pack_f64(values: Sequence[float]) -> bytes:
    return struct.pack("<%dd" % len(values), *values) if values else b""


def _unpack_f64(buf: bytes, count: int, offset: int, what: str) -> List[float]:
    need = count * 8
    if offset + need > len(buf):
        raise BatchError(f"truncated .lse: missing {what} column ({need} bytes)")
    return list(struct.unpack("<%dd" % count, buf[offset:offset + need]))


@dataclass(frozen=True)
class LSEBatch:
    """A logical fixed-capacity, columnar batch of ``m``-dimensional records."""

    names: List[str]
    ids: List[int]
    weights: List[float]
    lo: List[float]
    hi: List[float]
    rows: List[List[float]]
    row_capacity: int = DEFAULT_ROW_CAPACITY

    def __post_init__(self) -> None:
        m = len(self.names)
        if not (MIN_DYNAMIC_VARIABLES <= m <= MAX_DYNAMIC_VARIABLES):
            raise BatchError(
                f"variable count {m} outside [{MIN_DYNAMIC_VARIABLES}, "
                f"{MAX_DYNAMIC_VARIABLES}]"
            )
        for label, vec in (("ids", self.ids), ("weights", self.weights),
                           ("lo", self.lo), ("hi", self.hi)):
            if len(vec) != m:
                raise BatchError(f"{label} length {len(vec)} != variable count {m}")
        for i, row in enumerate(self.rows):
            if len(row) != m:
                raise BatchError(f"row {i} width {len(row)} != variable count {m}")
        if len(self.rows) > self.row_capacity:
            raise BatchError(
                f"row count {len(self.rows)} exceeds fixed capacity "
                f"{self.row_capacity}"
            )

    @property
    def n_vars(self) -> int:
        return len(self.names)

    @property
    def n_rows(self) -> int:
        return len(self.rows)

    # ── construction ──────────────────────────────────────────────────────
    @classmethod
    def from_descriptors(
        cls,
        descriptors: Sequence[VariableDescriptor],
        rows: Sequence[Sequence[float]],
        *,
        row_capacity: int = DEFAULT_ROW_CAPACITY,
    ) -> "LSEBatch":
        return cls(
            names=[d.name for d in descriptors],
            ids=[d.id for d in descriptors],
            weights=[d.weight for d in descriptors],
            lo=[d.bounds[0] for d in descriptors],
            hi=[d.bounds[1] for d in descriptors],
            rows=[list(r) for r in rows],
            row_capacity=row_capacity,
        )

    def descriptors(self) -> List[VariableDescriptor]:
        return [
            VariableDescriptor(id=self.ids[j], name=self.names[j],
                               bounds=(self.lo[j], self.hi[j]), weight=self.weights[j])
            for j in range(self.n_vars)
        ]

    # ── binary codec ──────────────────────────────────────────────────────
    def encode(self) -> bytes:
        """Serialise to a deterministic ``.lse`` byte buffer."""
        m, r = self.n_vars, self.n_rows
        meta = json.dumps(
            {"names": self.names, "ids": self.ids},
            sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        ).encode("utf-8")

        header = struct.pack(
            _HEADER_FMT, MAGIC, VERSION, 0, m, r, self.row_capacity
        )
        header += b"\x00" * (HEADER_BYTES - len(header))

        body = bytearray()
        body += _pack_f64(self.weights)
        body += _pack_f64(self.lo)
        body += _pack_f64(self.hi)
        flat = [float(v) for row in self.rows for v in row]
        body += _pack_f64(flat)
        body += struct.pack("<I", len(meta))
        body += meta
        return header + bytes(body)

    @classmethod
    def decode(cls, buf: bytes) -> "LSEBatch":
        """Parse a ``.lse`` buffer back into an :class:`LSEBatch`.

        Raises:
            BatchError: on bad magic, unsupported version, truncation, or a row
                count exceeding the declared fixed capacity.
        """
        if len(buf) < HEADER_BYTES:
            raise BatchError("buffer shorter than the fixed 64-byte header")
        magic, version, _flags, m, r, capacity = struct.unpack(
            _HEADER_FMT, buf[:_HEADER_SIZE]
        )
        if magic != MAGIC:
            raise BatchError(f"bad .lse magic {magic!r} (expected {MAGIC!r})")
        if version != VERSION:
            raise BatchError(f"unsupported .lse version {version}")

        off = HEADER_BYTES
        weights = _unpack_f64(buf, m, off, "weights"); off += m * 8
        lo = _unpack_f64(buf, m, off, "lo"); off += m * 8
        hi = _unpack_f64(buf, m, off, "hi"); off += m * 8
        flat = _unpack_f64(buf, r * m, off, "data"); off += r * m * 8
        rows = [flat[i * m:(i + 1) * m] for i in range(r)]

        if off + 4 > len(buf):
            raise BatchError("truncated .lse: missing meta length prefix")
        (meta_len,) = struct.unpack("<I", buf[off:off + 4]); off += 4
        if off + meta_len > len(buf):
            raise BatchError("truncated .lse: incomplete meta block")
        meta = json.loads(buf[off:off + meta_len].decode("utf-8"))
        names = list(meta["names"])
        ids = [int(i) for i in meta["ids"]]

        return cls(names=names, ids=ids, weights=weights, lo=lo, hi=hi,
                   rows=rows, row_capacity=capacity)

    # ── adaptation bridge (feeds the SSOT, never reimplements it) ───────────
    def dimensionality_row(
        self, index: int, *, mapping: str = DEFAULT_MAPPING
    ) -> AdaptationResult:
        """Adapt one record into a Golden-Zone ``n_eff`` via :mod:`adaptation`."""
        if not (0 <= index < self.n_rows):
            raise BatchError(f"row index {index} out of range [0, {self.n_rows})")
        return effective_dimensionality(self.descriptors(), self.rows[index], mapping=mapping)

    def engine_qubits(self, *, mapping: str = DEFAULT_MAPPING) -> List[int]:
        """Engine dimensionality (``round(n_eff)``) for every row."""
        return [self.dimensionality_row(i, mapping=mapping).engine_qubits
                for i in range(self.n_rows)]


__all__ = [
    "MAGIC",
    "VERSION",
    "HEADER_BYTES",
    "DEFAULT_ROW_CAPACITY",
    "BatchError",
    "LSEBatch",
]
