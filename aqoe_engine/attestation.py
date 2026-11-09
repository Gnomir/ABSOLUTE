# -*- coding: utf-8 -*-
"""
attestation.py — independent re-verification of the audit trail against the
frozen kernel (the second half of the tamper-evident guarantee).

``Ledger.verify()`` proves the hash *chain* was not edited: every block's stored
hash still matches ``hash(index, prev_hash, entry)``. That is necessary but NOT
sufficient. An attacker who controls the producer can write a perfectly
self-consistent chain full of LIES — passport records whose ``probability`` does
not actually equal what the frozen kernel computes for the recorded ``n`` and
target. ``chain.verify()`` cannot see that, because it never recomputes the
math.

This module closes that gap: it walks every block, rebuilds each embedded
:class:`~aqoe_engine.proof.AccuracyPassport`, and independently checks — via the
frozen :func:`~aqoe_engine.golden.evaluate_amplitude` SSOT — that the recorded
probability is byte-identical to a fresh evaluation, and that the bound passport
sha256 still reproduces. It ties this back to the chain-integrity result so a
caller gets one verdict for the whole trail.

Design / SSOT discipline:
* NO amplitude math is duplicated here — verification delegates entirely to the
  frozen ``golden`` kernel through :class:`AccuracyPassport.verify`.
* Works for both closed-loop record shapes: the single-channel passport entry
  (appended via ``Ledger.append_passport``) and tensor-composition entries
  carrying ``block_passports``.
* Honest scope: this proves *content* matches the kernel and the chain is
  intact. It does NOT attest to real-world correctness of the chosen weights or
  inputs (that is :mod:`aqoe_engine.provenance`), nor to any external legal
  registry status (that label stays a human assertion).

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any, Dict, List

from .ledger import Ledger
from .proof import IDENTITY, AccuracyPassport

# Field names that legitimately belong to an AccuracyPassport; anything else in
# a stored entry (passport_sha256, block_index, ...) is bookkeeping, stripped on
# rebuild.
_PASSPORT_FIELDS = {f.name for f in fields(AccuracyPassport)}


def _stored_hash(entry: Dict[str, Any]) -> str:
    return entry.get("passport_sha256") or entry.get("sha256") or ""


def _is_passport_entry(entry: Dict[str, Any]) -> bool:
    return entry.get("identity") == IDENTITY and "n" in entry


def _rebuild(entry: Dict[str, Any]) -> AccuracyPassport:
    kwargs = {k: v for k, v in entry.items() if k in _PASSPORT_FIELDS}
    return AccuracyPassport(**kwargs)


def _collect_passports(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return every passport-shaped dict embedded in a ledger block entry."""
    found: List[Dict[str, Any]] = []
    if _is_passport_entry(entry):
        found.append(entry)
    blocks = entry.get("block_passports")
    if isinstance(blocks, list):
        found.extend(p for p in blocks if _is_passport_entry(p))
    return found


@dataclass(frozen=True)
class AttestationReport:
    """One aggregate verdict over a whole ledger."""

    chain_intact: bool
    passport_count: int
    verified_count: int
    failures: List[str]

    @property
    def ok(self) -> bool:
        return self.chain_intact and not self.failures and self.verified_count == self.passport_count

    def as_dict(self) -> dict:
        return {
            "chain_intact": self.chain_intact,
            "passport_count": self.passport_count,
            "verified_count": self.verified_count,
            "failures": list(self.failures),
            "ok": self.ok,
        }


def verify_ledger_against_kernel(ledger: Ledger) -> AttestationReport:
    """Recompute every recorded passport against the frozen kernel and attest.

    A passport is VERIFIED iff ``AccuracyPassport.verify()`` re-derives the exact
    same probability from ``golden.evaluate_amplitude`` AND the stored bind hash
    reproduces. Any mismatch is reported per block; the chain-integrity result of
    :meth:`Ledger.verify` is folded into the single ``ok`` verdict.
    """
    failures: List[str] = []
    count = 0
    verified = 0

    for idx, block in enumerate(ledger.blocks()):
        for passport_entry in _collect_passports(block.entry):
            count += 1
            label = f"block[{idx}]"
            try:
                passport = _rebuild(passport_entry)
            except (TypeError, ValueError) as exc:  # entry not a valid passport
                failures.append(f"{label}: cannot rebuild passport ({exc})")
                continue
            if not passport.verify():
                failures.append(
                    f"{label}: recorded probability {passport.probability!r} does "
                    f"not match the frozen kernel for n={passport.n}, "
                    f"target={passport.target!r}"
                )
                continue
            stored = _stored_hash(passport_entry)
            if stored and passport.sha256() != stored:
                failures.append(f"{label}: passport bind sha256 mismatch")
                continue
            verified += 1

    return AttestationReport(
        chain_intact=ledger.verify(),
        passport_count=count,
        verified_count=verified,
        failures=failures,
    )


__all__ = [
    "AttestationReport",
    "verify_ledger_against_kernel",
]
