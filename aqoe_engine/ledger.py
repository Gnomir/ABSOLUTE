# -*- coding: utf-8 -*-
"""
ledger.py — Tamper-evident audit chain for the Zero-Trust Closed-Loop plane.

The ledger is the third pillar of the DDLA architecture (preflight -> governor
-> frozen compute -> accuracy passport -> **ledger** -> attestation). Every
verified artifact produced by the closed loop (weight provenance, accuracy
passport, tensor composition) is appended as a *block* whose hash chains to the
previous block. Editing any stored entry after the fact breaks the chain and is
caught by ``verify()`` and, more thoroughly, by :mod:`aqoe_engine.attestation`,
which independently re-derives every recorded probability against the frozen
kernel.

Design
------
* Chain hash: SHA-256 over JSON-canonicalised ``{index, prev_hash, entry}``.
* ``GENESIS_HASH``: 64 hex zeros — the "zero block" every chain starts from.
* Storage format: JSON lines (``.jsonl``). Human-diffable, append-friendly.
* Blocks are frozen dataclasses; entry is stored as-is on append (shallow
  dict copy; entries are expected to be JSON-native).
* The API is intentionally minimal: append, iterate, verify, load, save. No
  delete. No update. That is the whole point.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional


GENESIS_HASH = "0" * 64


def _canonical_hash(index: int, prev_hash: str, entry: Dict[str, Any]) -> str:
    """Deterministic SHA-256 over (index, prev_hash, entry)."""
    payload = json.dumps(
        {"index": index, "prev_hash": prev_hash, "entry": entry},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class Block:
    """One immutable node of the audit chain."""

    index: int
    prev_hash: str
    entry: Dict[str, Any]
    block_hash: str

    def as_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "prev_hash": self.prev_hash,
            "entry": self.entry,
            "block_hash": self.block_hash,
        }


class Ledger:
    """In-memory hash-chained audit trail with save/load to JSON lines."""

    def __init__(self) -> None:
        self._chain: List[Block] = []

    # ── Write ─────────────────────────────────────────────────────────────
    def append(self, entry: Dict[str, Any]) -> Block:
        """Append a new block. Never mutates existing entries."""
        idx = len(self._chain)
        prev = self._chain[-1].block_hash if self._chain else GENESIS_HASH
        block_hash = _canonical_hash(idx, prev, entry)
        block = Block(
            index=idx,
            prev_hash=prev,
            entry=dict(entry),
            block_hash=block_hash,
        )
        self._chain.append(block)
        return block

    def append_passport(self, passport: Any) -> Block:
        """Convenience: store an AccuracyPassport plus its bind hash.

        The passport's own ``sha256()`` is written into the entry under
        ``passport_sha256`` so a downstream attestation can verify the bind
        independent of the chain hash.
        """
        entry = passport.as_dict()
        entry["passport_sha256"] = passport.sha256()
        return self.append(entry)

    # ── Read ──────────────────────────────────────────────────────────────
    def blocks(self) -> List[Block]:
        return list(self._chain)

    @property
    def tip_hash(self) -> str:
        return self._chain[-1].block_hash if self._chain else GENESIS_HASH

    def __len__(self) -> int:
        return len(self._chain)

    # ── Verify ────────────────────────────────────────────────────────────
    def verify(self) -> bool:
        """Walk the chain and re-derive every hash. Any tampering returns False.

        Note: this proves structural integrity (the chain was not edited).
        It does NOT prove content correctness — for that see
        :func:`aqoe_engine.attestation.verify_ledger_against_kernel`.
        """
        prev = GENESIS_HASH
        for idx, block in enumerate(self._chain):
            if block.index != idx:
                return False
            if block.prev_hash != prev:
                return False
            expected = _canonical_hash(idx, prev, block.entry)
            if expected != block.block_hash:
                return False
            prev = block.block_hash
        return True

    # ── Persistence (JSON lines) ──────────────────────────────────────────
    def save(self, path: str) -> None:
        """Write the chain to ``path`` as JSON lines (append-friendly)."""
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for block in self._chain:
                f.write(json.dumps(block.as_dict(), sort_keys=True) + "\n")

    @classmethod
    def load(cls, path: str) -> "Ledger":
        """Read a JSON-lines chain, verifying integrity on the way in.

        Raises ``ValueError`` on any hash mismatch or index discontinuity.
        """
        led = cls()
        prev = GENESIS_HASH
        with open(path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                idx = rec["index"]
                if idx != len(led._chain):
                    raise ValueError(f"ledger index discontinuity at {idx}")
                if rec["prev_hash"] != prev:
                    raise ValueError(
                        f"ledger prev_hash mismatch at index {idx} (tampering)"
                    )
                expected = _canonical_hash(idx, prev, rec["entry"])
                if expected != rec["block_hash"]:
                    raise ValueError(
                        f"ledger block_hash mismatch at index {idx} (content edited)"
                    )
                led._chain.append(
                    Block(
                        index=idx,
                        prev_hash=rec["prev_hash"],
                        entry=rec["entry"],
                        block_hash=rec["block_hash"],
                    )
                )
                prev = rec["block_hash"]
        return led


__all__ = ["Block", "Ledger", "GENESIS_HASH"]
