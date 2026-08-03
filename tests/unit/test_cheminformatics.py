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
