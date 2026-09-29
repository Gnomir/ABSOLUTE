"""Shared SMILES chemical-validity check.

K-432 (30.09.2026, site-wide adversarial-input audit): the same gap --
accepting a SMILES-shaped string that RDKit cannot actually parse into a
molecule (e.g. "CC(C)(C)(C)(C)(C)(C)", a carbon with 7 substituents,
exceeding valence) -- was found independently in three call sites:

  1. api/utils/molecule_resolver.py (K-427, fixed first, own private
     _is_valid_smiles() copy)
  2. api/routes/pharma_sdf.py::parse_sdf_molecules() -- an SDF file's
     "> <SMILES>" property field was used verbatim with no validation
  3. core/synthesis_executor.py::generate_worklist() -- the highest-
     stakes case, since this worklist is meant for a real physical
     synthesis lab (Strateos/Emerald), not just an on-screen result

Factored out here (core/, not api/utils/) so core/synthesis_executor.py
can use it without violating this project's core-independence contract
(core/ must never import from api/ -- docs/ARCHITECTURE.md). api/utils/
molecule_resolver.py and api/routes/pharma_sdf.py both import this
instead of re-implementing or duplicating the check.
"""
from __future__ import annotations


def is_valid_smiles(smiles: str) -> bool:
    """True iff RDKit can parse `smiles` into a real molecule.

    Fails closed (returns False) if RDKit itself is unavailable or raises
    -- never silently treats an unverifiable input as valid.
    """
    if not smiles or not smiles.strip():
        return False
    try:
        from rdkit import Chem
        return Chem.MolFromSmiles(smiles.strip()) is not None
    except Exception:
        return False
