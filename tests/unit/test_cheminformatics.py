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
_CAFFEINE = "Cn1cnc2c1c(=O)n(c(=O)n2C)C"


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


class TestComputeSmartsPainsAlert:
    """K-259 (12.09.2026, audit/findings/K.md): real RDKit FilterCatalog
    PAINS check (480 real Baell & Holloway 2010 SMARTS patterns), as a
    separate signal alongside api/routes/pharma.py::_pains_alert()'s
    cheaper property-based approximation. Fixture values are real,
    live-verified RDKit FilterCatalog results, not assumed."""

    # Epigallocatechin gallate (EGCG) -- real, well-known compound, a
    # textbook example of a genuine catechol-class PAINS/frequent-hitter.
    _EGCG = "Oc1cc(O)c2c(c1)OC(c1cc(O)c(O)c(O)c1)C(OC(=O)c1cc(O)c(O)c(O)c1)C2"

    def test_aspirin_clean(self):
        from api.utils.cheminformatics import compute_smarts_pains_alert
        result = compute_smarts_pains_alert(_ASPIRIN)
        assert result["available"] is True
        assert result["type"] == "NONE"
        assert result["error"] is None

    def test_real_pains_positive_compound_detected(self):
        """EGCG must be flagged by the REAL SMARTS catalog -- proves this
        function does genuine substructure matching, not a no-op."""
        from api.utils.cheminformatics import compute_smarts_pains_alert
        result = compute_smarts_pains_alert(self._EGCG)
        assert result["available"] is True
        assert result["type"] == "PAINS_SMARTS_MATCH"
        assert result["description"] is not None

    def test_gefitinib_is_smarts_clean_unlike_property_based_flag(self):
        """The concrete, named false-positive case from K-254/K-256: real
        RDKit SMARTS says gefitinib is PAINS-clean, even though the
        cheaper property-based _pains_alert() flags it as
        REACTIVE_ELECTROPHILE. This is the exact disagreement this
        function exists to surface to the researcher."""
        from api.routes.pharma import _pains_alert
        from api.utils.cheminformatics import compute_smarts_pains_alert, parse_smiles

        gefitinib = "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1"
        smarts_result = compute_smarts_pains_alert(gefitinib)
        assert smarts_result["type"] == "NONE"

        d = parse_smiles(gefitinib)
        property_result = _pains_alert(d["mw"], d["logp"], d["hbd"], d["hba"], d["rot_bonds"])
        assert property_result["type"] == "REACTIVE_ELECTROPHILE"

    def test_invalid_smiles_returns_error_not_raise(self):
        from api.utils.cheminformatics import compute_smarts_pains_alert
        result = compute_smarts_pains_alert("NOT_A_REAL_SMILES_!!!")
        assert result["available"] is True
        assert result["error"] is not None
        assert result["type"] is None

    def test_rdkit_unavailable_returns_honest_unavailable_status(self, monkeypatch):
        import builtins
        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "rdkit":
                raise ImportError("simulated: rdkit not installed")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", fake_import)

        from api.utils.cheminformatics import compute_smarts_pains_alert
        result = compute_smarts_pains_alert(_ASPIRIN)
        assert result["available"] is False
        assert result["error"] is not None

    def test_match_returns_real_matched_atom_indices(self):
        """K-263: matched_atom_indices must be real molecule-atom indices
        (RDKit's own FilterCatalogEntry.GetFilterMatches()), usable to
        highlight the exact PAINS motif on the 2D depiction -- live-
        verified once against EGCG before writing this test."""
        from api.utils.cheminformatics import compute_smarts_pains_alert
        result = compute_smarts_pains_alert(self._EGCG)
        indices = result["matched_atom_indices"]
        assert indices == sorted(indices)
        assert len(indices) > 0
        assert all(isinstance(i, int) and i >= 0 for i in indices)

    def test_clean_compound_has_empty_matched_atom_indices(self):
        from api.utils.cheminformatics import compute_smarts_pains_alert
        result = compute_smarts_pains_alert(_ASPIRIN)
        assert result["matched_atom_indices"] == []

    def test_invalid_smiles_has_empty_matched_atom_indices(self):
        from api.utils.cheminformatics import compute_smarts_pains_alert
        result = compute_smarts_pains_alert("NOT_A_REAL_SMILES_!!!")
        assert result["matched_atom_indices"] == []


class TestComputeFilterCatalogAlert:
    """K-265 (12.09.2026, audit/findings/K.md): compute_filter_catalog_alert()
    generalizes K-259's PAINS-only check to any of RDKit's 11 real, named
    FilterCatalogs (FILTER_CATALOGS). Direct unit coverage -- the cascade-
    level behavior (gating/informational display) is covered separately in
    tests/unit/test_pharma_prefilter.py::TestStructuralFilterChoice."""

    # Decanal -- real aliphatic aldehyde, live-verified real BRENK match
    # ("aldehyde") and PAINS-clean.
    _DECANAL = "CCCCCCCCCC=O"

    def test_all_11_real_catalogs_are_registered(self):
        from api.utils.cheminformatics import FILTER_CATALOGS
        assert set(FILTER_CATALOGS.keys()) == {
            "PAINS", "BRENK", "NIH", "ZINC", "CHEMBL_Glaxo", "CHEMBL_Dundee",
            "CHEMBL_BMS", "CHEMBL_Inpharmatica", "CHEMBL_LINT", "CHEMBL_MLSMR",
            "CHEMBL_SureChEMBL",
        }

    def test_default_catalog_is_pains(self):
        from api.utils.cheminformatics import compute_filter_catalog_alert
        result = compute_filter_catalog_alert(_ASPIRIN)
        assert result["available"] is True  # no catalog_name passed -> PAINS

    def test_brenk_flags_real_aldehyde(self):
        from api.utils.cheminformatics import compute_filter_catalog_alert
        result = compute_filter_catalog_alert(self._DECANAL, "BRENK")
        assert result["available"] is True
        assert result["type"] == "BRENK_MATCH"
        assert result["description"] == "aldehyde"
        assert result["matched_atom_indices"]

    def test_brenk_clean_on_caffeine(self):
        from api.utils.cheminformatics import compute_filter_catalog_alert
        result = compute_filter_catalog_alert(_CAFFEINE, "BRENK")
        assert result["type"] == "NONE"
        assert result["matched_atom_indices"] == []

    def test_pains_still_flags_egcg_via_generic_function(self):
        from api.utils.cheminformatics import compute_filter_catalog_alert
        egcg = "Oc1cc(O)c2c(c1)OC(c1cc(O)c(O)c(O)c1)C(OC(=O)c1cc(O)c(O)c(O)c1)C2"
        result = compute_filter_catalog_alert(egcg, "PAINS")
        assert result["type"] == "PAINS_MATCH"  # generic naming, not the back-compat "_SMARTS_MATCH"

    def test_unknown_catalog_returns_honest_error_not_raise(self):
        from api.utils.cheminformatics import compute_filter_catalog_alert
        result = compute_filter_catalog_alert(_ASPIRIN, "NOT_A_REAL_CATALOG")
        assert result["available"] is True
        assert result["error"] is not None
        assert result["type"] is None

    def test_invalid_smiles_returns_error_not_raise(self):
        from api.utils.cheminformatics import compute_filter_catalog_alert
        result = compute_filter_catalog_alert("NOT_A_REAL_SMILES_!!!", "BRENK")
        assert result["available"] is True
        assert result["error"] is not None
        assert result["matched_atom_indices"] == []

    def test_rdkit_unavailable_returns_honest_unavailable_status(self, monkeypatch):
        import builtins
        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "rdkit":
                raise ImportError("simulated: rdkit not installed")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", fake_import)

        from api.utils.cheminformatics import compute_filter_catalog_alert
        result = compute_filter_catalog_alert(_ASPIRIN, "BRENK")
        assert result["available"] is False
        assert result["error"] is not None

    def test_smarts_pains_alert_wrapper_still_returns_backcompat_type_name(self):
        """compute_smarts_pains_alert() must keep returning the original
        'PAINS_SMARTS_MATCH' type string (not the generic 'PAINS_MATCH'
        compute_filter_catalog_alert() would produce), for existing
        callers/tests written before K-265's generalization."""
        from api.utils.cheminformatics import compute_smarts_pains_alert
        egcg = "Oc1cc(O)c2c(c1)OC(c1cc(O)c(O)c(O)c1)C(OC(=O)c1cc(O)c(O)c(O)c1)C2"
        result = compute_smarts_pains_alert(egcg)
        assert result["type"] == "PAINS_SMARTS_MATCH"


class TestRenderStructure2DHighlight:
    """K-263 (12.09.2026, audit/findings/K.md): highlight_atoms lets a
    caller mark specific real atom indices on the depiction (e.g. a PAINS
    SMARTS match's matched_atom_indices)."""

    def test_valid_highlight_atoms_renders_successfully(self):
        from api.utils.cheminformatics import render_structure_2d
        png = render_structure_2d(_ASPIRIN, fmt="png", highlight_atoms=[0, 1, 2])
        assert png[:8] == b"\x89PNG\r\n\x1a\n"

    def test_out_of_range_highlight_atoms_silently_dropped_not_raised(self):
        from api.utils.cheminformatics import render_structure_2d
        # aspirin has 13 heavy atoms -- indices 9999/-5 are out of range
        png = render_structure_2d(_ASPIRIN, fmt="png", highlight_atoms=[9999, -5, 1])
        assert png[:8] == b"\x89PNG\r\n\x1a\n"

    def test_svg_with_highlight_atoms(self):
        from api.utils.cheminformatics import render_structure_2d
        svg = render_structure_2d(_ASPIRIN, fmt="svg", highlight_atoms=[0, 1])
        assert b"<svg" in svg[:200]

    def test_no_highlight_atoms_unchanged_behavior(self):
        from api.utils.cheminformatics import render_structure_2d
        png = render_structure_2d(_ASPIRIN, fmt="png")
        assert png[:8] == b"\x89PNG\r\n\x1a\n"


class TestNativeEngineRegression:
    """K-272/K-273 (13.09.2026, audit/findings/K.md): regression coverage
    for the Rust native cheminformatics engine (core/native_extension/src/
    cheminformatics.rs), specifically the 3 real bugs found and fixed live
    against RDKit this session. Before this class, NOTHING in the automated
    suite exercised the native engine's correctness at all -- the only
    verification was a one-off dev script (core/native_extension/
    validate_cheminformatics.py) never run in CI, plus manual live E2E
    checks. Every test here `pytest.skip`s (not fails) when the native
    extension isn't built in this environment, matching parse_smiles_
    batch()'s own honest fallback-to-RDKit/pure-Python behavior."""

    @staticmethod
    def _require_native():
        try:
            import omega_core_native  # noqa: F401
        except ImportError:
            pytest.skip("omega_core_native not built in this environment")

    def test_native_engine_is_actually_used_for_batch(self):
        from api.utils.cheminformatics import parse_smiles_batch
        self._require_native()
        r = parse_smiles_batch(["CC(=O)Oc1ccccc1C(O)=O"])
        assert r[0]["engine"] == "rust_native"

    def test_chirality_marker_does_not_eat_explicit_hydrogen(self):
        """Nicotine (CN1CCC[C@H]1c1cccnc1): a pre-existing bug (present in
        both the new Rust port and the original Python fallback it was
        ported from) let '@'/'@@' occupy the position checked for 'H' in a
        bracket atom, silently losing the real explicit H. Real RDKit
        MW=162.236; the buggy value was 161.227 (off by exactly one H
        atom's mass, 1.008 Da)."""
        from api.utils.cheminformatics import parse_smiles_batch
        self._require_native()
        r = parse_smiles_batch(["CN1CCC[C@H]1c1cccnc1"])[0]
        assert r["engine"] == "rust_native"
        assert abs(r["mw"] - 162.236) < 0.01, (
            f"nicotine MW={r['mw']}, expected ~162.236 -- chirality-marker "
            f"bug may have regressed (parse_bracket skipping '@'/'@@')"
        )

    def test_strict_rotatable_bonds_excludes_amide_and_guanidine(self):
        """Real RDKit's default (Strict) rotatable-bond definition excludes
        amide/ester/guanidine-type bonds via an asymmetric SMARTS condition
        (live-verified against RDKit's own GetSubstructMatches this
        session, not guessed from the SMARTS text). A naive 'both endpoints
        degree>1' count over-counts these. Expected values are real RDKit
        CalcNumRotatableBonds() output, not invented."""
        from api.utils.cheminformatics import parse_smiles_batch
        self._require_native()
        cases = {
            "CC(=O)Oc1ccccc1C(O)=O": 2,   # aspirin
            "CN(C)C(=N)N=C(N)N": 0,       # metformin (guanidine -- amide-flagged both ends)
            "CC(=O)Nc1ccc(O)cc1": 1,      # paracetamol
        }
        results = parse_smiles_batch(list(cases.keys()))
        for smi, r in zip(cases.keys(), results):
            assert r["engine"] == "rust_native"
            expected = cases[smi]
            assert r["rot_bonds"] == expected, (
                f"{smi}: rot_bonds={r['rot_bonds']}, expected {expected} "
                f"-- strict amide/guanidine exclusion may have regressed"
            )

    def test_logp_includes_hydrogen_contributions(self):
        """Real Wildman-Crippen LogP is dominated by H1-H4/HS hydrogen
        contributions (aspirin: ~88% of the real total, 1.159 of 1.310) --
        found missing entirely this session (the parser doesn't
        materialize H as graph atoms, so the old code only ever summed
        heavy atoms). A regression here would silently push LogP toward
        zero/negative for most real molecules. Loose bound, not exact --
        this guards against the CLASS of regression (H contributions
        vanishing), not tiny numeric drift (LogP has a real, documented
        ~0.28 mean abs error vs RDKit even when working correctly)."""
        from api.utils.cheminformatics import parse_smiles_batch
        self._require_native()
        r = parse_smiles_batch(["CC(=O)Oc1ccccc1C(O)=O"])[0]  # real RDKit LogP = 1.310
        assert r["engine"] == "rust_native"
        assert r["logp"] > 0.5, (
            f"aspirin logp={r['logp']} -- hydrogen Crippen contributions "
            f"may be missing again"
        )

    def test_hba_uses_real_smarts_not_old_approximation(self):
        """The old pure_python approximation gave caffeine HBA=6 against
        real RDKit's 3 -- the real SMARTS-based HBA ported to Rust this
        session must match RDKit, not the old approximation."""
        from api.utils.cheminformatics import parse_smiles_batch
        self._require_native()
        r = parse_smiles_batch(["Cn1cnc2c1c(=O)n(c(=O)n2C)C"])[0]  # caffeine
        assert r["engine"] == "rust_native"
        assert r["hba"] == 3, f"caffeine hba={r['hba']}, expected 3 (real RDKit value)"

    def test_pure_python_fallback_chirality_fix(self):
        """The SAME chirality-marker fix applied to _SMILESParser._parse_
        bracket() (the pure-Python Core B fallback, api/utils/
        cheminformatics.py) -- independent regression guard so this one
        can be caught even in an environment without the native extension
        built (unlike the tests above, this one never skips)."""
        from api.utils.cheminformatics import _pure_python_descriptors
        r = _pure_python_descriptors("CN1CCC[C@H]1c1cccnc1")  # nicotine
        assert r.get("error") is None, r.get("error")
        assert abs(r["mw"] - 162.236) < 0.01, (
            f"nicotine MW={r['mw']} via pure_python, expected ~162.236 -- "
            f"chirality-marker bug may have regressed in _parse_bracket()"
        )
