# -*- coding: utf-8 -*-
"""Tests for core/prefilter_docking_bridge.py (K-270, real RDKit calls,
no mocks -- the whole point of this module is real 3D geometry)."""
from rdkit import Chem

from core.prefilter_docking_bridge import (
    embed_3d_conformer,
    build_docking_ready_sdf,
    DockingExportManifest,
)

_ASPIRIN = "CC(=O)Oc1ccccc1C(O)=O"
_CAFFEINE = "Cn1cnc2c1c(=O)n(c(=O)n2C)C"
_GEFITINIB = "COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1"


class TestEmbed3DConformer:

    def test_aspirin_embeds_with_real_3d_coordinates(self):
        mol = embed_3d_conformer(_ASPIRIN)
        assert mol is not None
        conf = mol.GetConformer()
        zs = [conf.GetAtomPosition(i).z for i in range(mol.GetNumAtoms())]
        # A real 3D embedding of a non-planar-forced molecule should not
        # have every atom sitting at z=0 (that would indicate a 2D-only
        # "conformer", not real 3D geometry).
        assert any(abs(z) > 1e-6 for z in zs)

    def test_caffeine_embeds(self):
        mol = embed_3d_conformer(_CAFFEINE)
        assert mol is not None
        assert mol.GetNumConformers() == 1

    def test_larger_drug_like_molecule_embeds(self):
        mol = embed_3d_conformer(_GEFITINIB)
        assert mol is not None
        assert mol.GetNumAtoms() > 20  # explicit Hs added

    def test_invalid_smiles_returns_none_not_exception(self):
        assert embed_3d_conformer("not_a_valid_smiles(((") is None

    def test_empty_smiles_returns_none(self):
        assert embed_3d_conformer("") is None
        assert embed_3d_conformer(None) is None  # type: ignore[arg-type]


class TestBuildDockingReadySdf:

    def test_all_valid_compounds_succeed(self):
        compounds = [
            {"compound_id": "aspirin", "smiles": _ASPIRIN, "score_p": 0.91},
            {"compound_id": "caffeine", "smiles": _CAFFEINE, "score_p": 0.87},
        ]
        sdf_text, manifest = build_docking_ready_sdf(compounds)
        assert isinstance(manifest, DockingExportManifest)
        assert manifest.attempted == 2
        assert manifest.succeeded == 2
        assert manifest.failed_compound_ids == []
        assert sdf_text.count("$$$$") == 2

    def test_sdf_is_real_and_reparsable_by_rdkit(self):
        """The output must be valid enough that RDKit itself can read the
        3D structures back -- not just syntactically SDF-shaped text."""
        compounds = [{"compound_id": "aspirin", "smiles": _ASPIRIN, "score_p": 0.9}]
        sdf_text, manifest = build_docking_ready_sdf(compounds)
        assert manifest.succeeded == 1
        supplier = Chem.SDMolSupplier()
        supplier.SetData(sdf_text)
        mols = [m for m in supplier if m is not None]
        assert len(mols) == 1
        assert mols[0].GetConformer().Is3D()

    def test_docking_note_disclaimer_present_in_every_record(self):
        compounds = [{"compound_id": "aspirin", "smiles": _ASPIRIN, "score_p": 0.9}]
        sdf_text, _ = build_docking_ready_sdf(compounds)
        assert "AQOE_DOCKING_NOTE" in sdf_text
        assert "NOT PDBQT-ready" in sdf_text
        assert "NOT crystallographic" in sdf_text

    def test_failed_embedding_disclosed_not_silently_dropped(self):
        compounds = [
            {"compound_id": "aspirin", "smiles": _ASPIRIN, "score_p": 0.9},
            {"compound_id": "garbage", "smiles": "not_a_valid_smiles(((", "score_p": 0.5},
        ]
        sdf_text, manifest = build_docking_ready_sdf(compounds)
        assert manifest.attempted == 2
        assert manifest.succeeded == 1
        assert manifest.failed_compound_ids == ["garbage"]
        assert sdf_text.count("$$$$") == 1

    def test_empty_compound_list(self):
        sdf_text, manifest = build_docking_ready_sdf([])
        assert sdf_text == ""
        assert manifest.attempted == 0
        assert manifest.succeeded == 0

    def test_original_compound_id_and_smiles_preserved(self):
        compounds = [{"compound_id": "MY_CMPD_001", "smiles": _ASPIRIN, "score_p": 0.77}]
        sdf_text, _ = build_docking_ready_sdf(compounds)
        assert "MY_CMPD_001" in sdf_text
        assert "AQOE_Score_P" in sdf_text
        assert "0.77" in sdf_text
