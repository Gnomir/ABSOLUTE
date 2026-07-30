"""
ChemistryEngineAdapter — domain-scoped lifecycle wrapper around VITAEngine
for general/inorganic chemistry (api/routes/chemistry.py).

Lifecycle: process-wide singleton, one shared LRU cache (256 entries).

Why: chemistry.py's operations (VQE on small molecules, bond analysis,
reaction kinetics/enthalpy, electronegativity, ionization potential) run
over a small, well-known, public vocabulary of formulas (H2O, CO2, N2, ...).
Repeated identical requests across different users/sessions are common and
carry no confidentiality concern, so sharing one engine+cache process-wide
is a pure performance win with no isolation risk.

Contrast with engines/pharma_adapter.py::PharmaEngineAdapter, which
deliberately does NOT share instance/cache state across requests — see
that module's docstring for why. Before this split, both chemistry.py and
pharma.py called engines/vita_engine.py::VITAEngine directly with two
different, undocumented lifecycle assumptions baked into each route file;
see docs/CORE_GLOSSARY.md Integration Rule #2 for the bug pattern this
caused and why each domain now owns its lifecycle policy explicitly here.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import threading

from engines.vita_engine import VITAEngine


class ChemistryEngineAdapter:
    """Process-wide singleton VITAEngine access point for chemistry.py."""

    _instance: "ChemistryEngineAdapter | None" = None
    _lock = threading.Lock()

    def __init__(self, cache_size: int = 256):
        self._engine = VITAEngine(enable_simd=True, cache_size=cache_size)

    @classmethod
    def get_instance(cls) -> "ChemistryEngineAdapter":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """Test-only: drop the singleton so the next get_instance() rebuilds it."""
        with cls._lock:
            cls._instance = None

    @property
    def engine(self) -> VITAEngine:
        """The shared VITAEngine instance backing all chemistry.py requests."""
        return self._engine
