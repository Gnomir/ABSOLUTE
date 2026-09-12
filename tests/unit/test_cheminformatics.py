# -*- coding: utf-8 -*-
"""
Tests for api/utils/cheminformatics.py::render_structure_2d (2026-08-03).

Run against REAL RDKit, not mocks — RDKit was added to requirements.txt /
requirements.docker.txt specifically for this feature (previously absent
from the environment entirely, confirmed empirically before this feature:
`import rdkit` raised ModuleNotFoundError both locally and in the
absolute-api container). Mocking it here would test nothing real.
"""
import os
import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

_ASPIRIN = "CC(=O)Oc1ccccc1C(O)=O"


class TestRenderStructure2D:
    def test_png_has_valid_signature(self):
        from api.utils.cheminformatics import render_structure_2d
        png = render_structure_2d(_ASPIRIN, fmt="png")
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(png) > 100

    def test_svg_is_well_formed(self):
        from api.utils.cheminformatics import render_structure_2d
        svg = render_structure_2d(_ASPIRIN, fmt="svg")
        assert b"<svg" in svg[:200]
        assert svg.strip().endswith(b"</svg>")

    def test_custom_dimensions_respected(self):
        from api.utils.cheminformatics import render_structure_2d
        small = render_structure_2d(_ASPIRIN, fmt="png", width=150, height=150)
        large = render_structure_2d(_ASPIRIN, fmt="png", width=800, height=800)
        assert len(large) > len(small)

    def test_invalid_smiles_raises_value_error(self):
        from api.utils.cheminformatics import render_structure_2d
        with pytest.raises(ValueError):
            render_structure_2d("not a valid smiles !!!", fmt="png")

    def test_empty_smiles_raises_value_error(self):
        from api.utils.cheminformatics import render_structure_2d
        with pytest.raises(ValueError):
            render_structure_2d("", fmt="png")

    def test_rdkit_missing_raises_runtime_error(self, monkeypatch):
        import builtins
        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "rdkit":
                raise ImportError("simulated: rdkit not installed")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", fake_import)

        from api.utils.cheminformatics import render_structure_2d
        with pytest.raises(RuntimeError):
            render_structure_2d(_ASPIRIN, fmt="png")


class TestComputeRingDescriptors:
    """K-249/K-252 follow-up (11.09.2026, audit/findings/K.md) --
    core/entropic_tensor_prefilter.py's rigidity_factor needs
    ring_heavy_atoms/total_heavy_atoms, not returned by parse_smiles().
    Values hand-verified against real known molecular structure (aspirin's
    benzene ring = 6 ring atoms, 13 heavy atoms total for C9H8O4)."""

    def test_aspirin_rdkit(self):
        from api.utils.cheminformatics import compute_ring_descriptors
        result = compute_ring_descriptors(_ASPIRIN)
        assert result["engine"] == "rdkit"
        assert result["ring_heavy_atoms"] == 6  # the benzene ring
        assert result["total_heavy_atoms"] == 13  # C9H8O4 minus 8 H
        assert result["error"] is None

    def test_ethanol_has_no_ring(self):
        from api.utils.cheminformatics import compute_ring_descriptors
        result = compute_ring_descriptors("CCO")
        assert result["ring_heavy_atoms"] == 0
        assert result["total_heavy_atoms"] == 3

    def test_volume_is_disclosed_approximation_from_mw(self):
        from api.utils.cheminformatics import compute_ring_descriptors, parse_smiles
        result = compute_ring_descriptors(_ASPIRIN)
        mw = parse_smiles(_ASPIRIN)["mw"]
        assert result["molecular_volume_angstrom3"] == pytest.approx(mw * 1.5, rel=1e-3)

    def test_invalid_smiles_returns_error_not_raise(self):
        from api.utils.cheminformatics import compute_ring_descriptors
        result = compute_ring_descriptors("NOT_A_REAL_SMILES_!!!")
        assert result["error"] is not None
        assert result["ring_heavy_atoms"] is None

    def test_pure_python_fallback_matches_rdkit_ring_count(self, monkeypatch):
        """The pure-Python path derives ring atoms from the same
        _ring_bond_indices() graph logic parse_smiles() already uses for
        rotatable-bond counting -- must agree with RDKit's real ring
        perception on a simple aromatic case."""
        import builtins
        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "rdkit":
                raise ImportError("simulated: rdkit not installed")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", fake_import)

        from api.utils.cheminformatics import compute_ring_descriptors
        result = compute_ring_descriptors(_ASPIRIN)
        assert result["engine"] == "pure_python"
        assert result["ring_heavy_atoms"] == 6
        assert result["total_heavy_atoms"] == 13
