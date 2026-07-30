"""
PharmaEngineAdapter — domain-scoped lifecycle wrapper around VITAEngine
for pharmaceutical / drug-discovery routes (api/routes/pharma.py).

Lifecycle: fresh VITAEngine instance per call, no cross-request cache.

Why: pharma inputs (protein sequences, candidate compounds) can be
proprietary to the calling customer. A shared process-wide cache would
mean one customer's request could hit a cache entry seeded by another
customer's confidential sequence — an unacceptable cross-tenant
information leak (result reuse, and a timing side-channel that reveals
someone else already queried the same input). Each call gets its own
isolated VITAEngine with its own private cache that is discarded the
moment the call completes — no state survives across requests.

Contrast with engines/chemistry_adapter.py::ChemistryEngineAdapter, which
deliberately DOES share a process-wide singleton+cache, because chemistry
requests operate over small, public, non-confidential formulas. See that
module's docstring, and docs/CORE_GLOSSARY.md Integration Rule #2, for the
bug pattern this split guards against.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

from engines.vita_engine import VITAEngine


class PharmaEngineAdapter:
    """Per-request, isolated VITAEngine access point for pharma.py."""

    @staticmethod
    def new_engine(enable_simd: bool = True) -> VITAEngine:
        """Return a fresh VITAEngine with no state shared with any other call."""
        return VITAEngine(enable_simd=enable_simd)
