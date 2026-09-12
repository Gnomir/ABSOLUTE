# -*- coding: utf-8 -*-
"""Docking-ready 3D export for Batch Grover Pre-Filter survivors (K-270,
13.09.2026, audit/findings/K.md).

Origin: partner-supplied prototype material (D:\\A.B.S.O.L.U.T.E\\
13.04-20.04\\filter\\відсів-салоєд.md::prefilter_docking_bridge_v2.py,
про-фільтер=новий.md::prefilter_docking_stage2.py) proposed converting
Stage-2 survivors to 3D structures for hand-off to AutoDock Vina/Gnina/
Schrödinger Glide -- a real, valuable idea (the pipeline had ZERO
connection to docking before this module, confirmed by grep). The
prototype code itself was never executed (partner's own words: "тести
проходили без створення файлів... метрики не достовірні") and contains
real bugs found by direct reading: `smiles = parts` / `mol_id = parts`
(missing [0]/[1] indices -- assigns the whole split list, not an
element) and `center_x = {center:.3f}` (formats a 3-tuple as a single
float, which raises TypeError). It also shells out to an external
`obabel` CLI binary, which is not installed in any Docker image this
project ships -- inconsistent with the platform's one-committed-
cheminformatics-dependency architecture (RDKit only; `aqoe-openbabel`
is a REST client to a LAB-run external service, not a bundled binary).

This module reimplements the same idea using RDKit (already a real,
tested dependency here) and the exact 3D-embedding pattern already
live in engines/universal_vqe_engine.py::compute_molecular_geometry()
(ETKDG embed with a random-coordinate fallback, MMFF94 optimization
with a UFF fallback when MMFF has no parameters for the structure) --
not reinvented, reused.

Honest scope boundary, stated here and in every SDF record's own
AQOE_DOCKING_NOTE property (WORK_DISCIPLINE.md Principle 4 -- the
disclaimer is part of the output, not just the docs): this produces a
real, RDKit-generated 3D conformer (ETKDG geometry + MMFF94/UFF force-
field minimization), NOT a crystallographic pose and NOT AutoDock-
ready PDBQT. Generating correct PDBQT (Gasteiger partial charges,
AutoDock atom typing, a rotatable-bond torsion tree for flexible
docking) is a materially larger, separate piece of chemistry tooling,
deliberately out of scope here -- the researcher's own OpenBabel/
AutoDockTools installation does that conversion from this SDF.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

try:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem
    _RDKIT_AVAILABLE = True
except ImportError:  # pragma: no cover - RDKit is a real deployed dependency
    _RDKIT_AVAILABLE = False

_DOCKING_NOTE = (
    "RDKit ETKDG 3D conformer + MMFF94/UFF-minimized geometry -- NOT "
    "PDBQT-ready, NOT crystallographic. Convert with `obabel in.sdf -O "
    "out.pdbqt -m` (OpenBabel) or AutoDockTools before AutoDock Vina/"
    "Gnina/Schrodinger Glide."
)


@dataclass
class DockingExportManifest:
    attempted: int
    succeeded: int
    failed_compound_ids: List[str] = field(default_factory=list)


def embed_3d_conformer(smiles: str):
    """Real RDKit 3D conformer for one compound, or None on failure.

    Same embedding/optimization pattern already live and tested in
    engines/universal_vqe_engine.py::compute_molecular_geometry() --
    no element allow-list here (that restriction is specific to VQE's
    ab-initio tractability limits, not relevant to classical force-
    field embedding, which RDKit's MMFF94/UFF cover far more broadly).
    Returns the RDKit Mol (with explicit Hs and an embedded conformer)
    on success, None if RDKit could not embed or optimize a geometry
    for this SMILES -- callers must treat None as an honest failure,
    never silently substitute a 2D fallback.
    """
    if not _RDKIT_AVAILABLE or not smiles or not smiles.strip():
        return None

    RDLogger.DisableLog("rdApp.*")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or mol.GetNumAtoms() == 0:
        return None

    mol = Chem.AddHs(mol)
    embed_status = AllChem.EmbedMolecule(mol, randomSeed=42, useRandomCoords=False)
    if embed_status != 0:
        embed_status = AllChem.EmbedMolecule(mol, randomSeed=42, useRandomCoords=True)
    if embed_status != 0:
        return None

    if mol.GetNumAtoms() <= 2:
        ff_result = AllChem.UFFOptimizeMolecule(mol, maxIters=2000)
    else:
        ff_result = AllChem.MMFFOptimizeMolecule(mol, maxIters=2000)
        if ff_result != 0:
            ff_result = AllChem.UFFOptimizeMolecule(mol, maxIters=2000)
    # A nonzero return here means the force field did not converge --
    # the conformer still has real (embedded) 3D coordinates, just not
    # energy-minimized ones. That is a degraded-but-real geometry, not
    # a failure to embed at all, so it is still returned rather than
    # discarded -- honestly distinct from embed_status != 0 above.
    return mol


def build_docking_ready_sdf(
    compounds: List[Dict[str, object]],
) -> Tuple[str, DockingExportManifest]:
    """Build a multi-molecule SDF with REAL 3D coordinates for a list of
    {"compound_id", "smiles", "score_p"} dicts (the same shape
    prefilter_results rows already carry).

    Every successfully embedded compound gets an SDF record carrying
    its original compound_id/SMILES/score_p plus AQOE_DOCKING_NOTE
    (the honest scope disclaimer, embedded in the data itself, not
    only in surrounding documentation). Compounds RDKit could not
    embed are never silently dropped -- they are counted and their
    ids returned in the manifest so the caller can disclose them.
    """
    manifest = DockingExportManifest(attempted=len(compounds), succeeded=0)
    if not _RDKIT_AVAILABLE:
        manifest.failed_compound_ids = [
            str(c.get("compound_id", "")) for c in compounds
        ]
        return "", manifest

    sdf_blocks: List[str] = []
    for c in compounds:
        compound_id = str(c.get("compound_id", ""))
        smiles = str(c.get("smiles", ""))
        mol = embed_3d_conformer(smiles)
        if mol is None:
            manifest.failed_compound_ids.append(compound_id)
            continue

        mol.SetProp("_Name", compound_id)
        mol.SetProp("SMILES", smiles)
        if c.get("score_p") is not None:
            mol.SetProp("AQOE_Score_P", str(c["score_p"]))
        mol.SetProp("AQOE_DOCKING_NOTE", _DOCKING_NOTE)

        sdf_blocks.append(Chem.MolToMolBlock(mol, confId=0))
        # Append the SDF property block manually (MolToMolBlock alone
        # does not include SDF tags) -- same "> <TAG>\nvalue\n\n" format
        # already used by api/routes/pharma_sdf.py::build_sdf_output().
        for prop_name in ("_Name", "SMILES", "AQOE_Score_P", "AQOE_DOCKING_NOTE"):
            if mol.HasProp(prop_name):
                tag = "AQOE_Name" if prop_name == "_Name" else prop_name
                sdf_blocks[-1] += f"> <{tag}>\n{mol.GetProp(prop_name)}\n\n"
        sdf_blocks[-1] += "$$$$\n"
        manifest.succeeded += 1

    return "".join(sdf_blocks), manifest
