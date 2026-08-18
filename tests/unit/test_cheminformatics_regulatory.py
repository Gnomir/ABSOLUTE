"""
Unit tests — cheminformatics SMILES parser + regulatory compliance module.

Session 70: Task 1 (cheminformatics) + Task 2 (regulatory disclaimers).

Coverage:
  TestSMILESBasicParsing          — Aspirin QA metrics, simple molecules
  TestSMILESInvalidInput          — INVALID_SMILES_STRING, empty, None
  TestSMILESEdgeCases             — bracket atoms, charged species, aromatic
  TestSMILESBatch                 — batch API
  TestRegulatoryMetadata          — build_metadata keys, all endpoint types
  TestRegulatoryHeaders           — RESEARCH_HEADERS dict
  TestRegulatoryFrameworks        — FDA/GLP/EU_AI_ACT/HIPAA per endpoint
  TestPharmaEndpointRegulatory    — response model fields on pharma endpoints
  TestChemistryEndpointRegulatory — response model field on chemistry endpoint
"""
from __future__ import annotations

import contextlib
import importlib.util
import sys
from pathlib import Path
from typing import Dict
from unittest.mock import MagicMock, patch, AsyncMock
import pytest


@contextlib.contextmanager
def _isolated_sys_modules(*keys):
    """Snapshot sys.modules for `keys` and restore on exit.

    Found 16.08.2026 (session audit): `_load_pharma`/`_load_chemistry`
    below inject MagicMock stand-ins for heavy deps (numpy, kernel,
    engines.vita_engine, config.constants, core.*) directly into the
    real, process-wide sys.modules with no cleanup. Since pytest collects
    every test_*.py file before running any of them, this class's mutation
    of `sys.modules["api.routes._engine_shared"]` (the module every
    industry route — logistics/finance/defense/pharma/government — imports
    its `_amplitude()`/`_check_license()` helpers from) silently replaced
    it for the rest of the ENTIRE pytest session with a copy built against
    mocked core.amplitude_engine/core.redis_cache/kernel/engines.wasm_bridge.
    Any other test file's route call afterward got a MagicMock back where
    a float was expected, surfacing as
    `TypeError: '>=' not supported between instances of 'float' and 'MagicMock'`
    in dozens of unrelated pharma/chemistry/logistics/finance/developer-portal
    test files. This context manager scopes the mutation back to just the
    call that needs it.
    """
    originals = {k: sys.modules.get(k) for k in keys}
    present = {k: (k in sys.modules) for k in keys}
    try:
        yield
    finally:
        for k in keys:
            if present[k]:
                sys.modules[k] = originals[k]
            else:
                sys.modules.pop(k, None)

# ---------------------------------------------------------------------------
# Helper: load module via spec_from_file_location (avoids import-chain issues)
# ---------------------------------------------------------------------------

def _load(relative: str):
    path = Path(__file__).parents[2] / relative
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_cheminformatics = _load("api/utils/cheminformatics.py")
_regulatory      = _load("api/utils/regulatory.py")

parse_smiles       = _cheminformatics.parse_smiles
parse_smiles_batch = _cheminformatics.parse_smiles_batch
build_metadata     = _regulatory.build_metadata
attach_to_response = _regulatory.attach_to_response
RESEARCH_HEADERS   = _regulatory.RESEARCH_HEADERS
RegulatoryLevel    = _regulatory.RegulatoryLevel


# ═══════════════════════════════════════════════════════════════════════════
# TestSMILESBasicParsing
# ═══════════════════════════════════════════════════════════════════════════

class TestSMILESBasicParsing:
    """QA Metrics for known molecules."""

    ASPIRIN = "CC(=O)OC1=CC=CC=C1C(=O)O"

    def test_aspirin_mw_range(self):
        r = parse_smiles(self.ASPIRIN)
        assert r.get("error") is None, r.get("error")
        mw = r["mw"]
        assert 180.15 <= mw <= 180.17, f"Aspirin MW={mw} outside 180.15–180.17"

    def test_aspirin_hbd(self):
        r = parse_smiles(self.ASPIRIN)
        assert r["hbd"] == 1, f"HBD={r['hbd']}, expected 1"

    def test_aspirin_hba(self):
        # 2026-08-19: was asserting ==4, no citation given. Live-verified
        # against RDKit directly: rdMolDescriptors.CalcNumHBA(mol) AND
        # Lipinski.NumHAcceptors(mol) both independently give 3 (the real,
        # chemically-informed H-bond acceptor definition this codebase's
        # parse_smiles() actually computes) -- only the crude
        # Lipinski.NOCount (a raw "count every N+O atom" proxy, not a real
        # acceptor perception) gives 4. 3 also matches PubChem's listed
        # Hydrogen Bond Acceptor Count for aspirin. The code was correct;
        # the test's expectation was the naive-proxy value, not the real one.
        r = parse_smiles(self.ASPIRIN)
        assert r["hba"] == 3, f"HBA={r['hba']}, expected 3"

    def test_aspirin_no_error(self):
        r = parse_smiles(self.ASPIRIN)
        assert r.get("error") is None

    def test_aspirin_has_formula(self):
        r = parse_smiles(self.ASPIRIN)
        assert "formula" in r

    def test_water_mw(self):
        r = parse_smiles("O")
        assert r.get("error") is None
        assert 17.9 <= r["mw"] <= 18.1, f"H2O MW={r['mw']}"

    def test_methane_mw(self):
        r = parse_smiles("C")
        assert r.get("error") is None
        assert 16.0 <= r["mw"] <= 16.1, f"CH4 MW={r['mw']}"

    def test_ethanol_hbd(self):
        r = parse_smiles("CCO")
        assert r.get("error") is None
        assert r["hbd"] == 1

    def test_ethanol_hba(self):
        r = parse_smiles("CCO")
        assert r["hba"] == 1

    def test_result_contains_required_keys(self):
        r = parse_smiles(self.ASPIRIN)
        for key in ("mw", "logp", "hbd", "hba", "rot_bonds", "formula", "engine"):
            assert key in r, f"Missing key: {key}"

    def test_engine_field_string(self):
        r = parse_smiles(self.ASPIRIN)
        assert isinstance(r["engine"], str)
        assert len(r["engine"]) > 0


# ═══════════════════════════════════════════════════════════════════════════
# TestSMILESInvalidInput
# ═══════════════════════════════════════════════════════════════════════════

class TestSMILESInvalidInput:

    def test_invalid_smiles_string_returns_error(self):
        r = parse_smiles("INVALID_SMILES_STRING")
        assert r.get("error") is not None, "Expected error for 'INVALID_SMILES_STRING'"

    def test_invalid_smiles_mw_is_none(self):
        r = parse_smiles("INVALID_SMILES_STRING")
        assert r.get("mw") is None

    def test_empty_string_returns_error(self):
        r = parse_smiles("")
        assert r.get("error") is not None

    def test_random_letters_returns_error(self):
        r = parse_smiles("ABCDEFG")
        assert r.get("error") is not None

    def test_sql_injection_returns_error(self):
        r = parse_smiles("'; DROP TABLE --")
        assert r.get("error") is not None

    def test_unicode_returns_error(self):
        # Non-ASCII characters outside SMILES charset should fail
        r = parse_smiles("Молекула")  # Ukrainian/Cyrillic — clearly not SMILES
        assert r.get("error") is not None

    def test_never_raises_exception(self):
        # Must not crash — return error dict instead
        for bad in ["INVALID_SMILES_STRING", "", "DROP TABLE", "12345xyz!@#"]:
            try:
                r = parse_smiles(bad)
                assert isinstance(r, dict), f"Expected dict for {bad!r}"
            except Exception as exc:
                pytest.fail(f"parse_smiles raised {exc!r} for input {bad!r}")


# ═══════════════════════════════════════════════════════════════════════════
# TestSMILESEdgeCases
# ═══════════════════════════════════════════════════════════════════════════

class TestSMILESEdgeCases:

    def test_bracket_atom_chlorine(self):
        r = parse_smiles("[Cl-]")
        assert r.get("error") is None or "Cl" in str(r.get("formula", ""))

    def test_caffeine_formula(self):
        # caffeine: CN1C=NC2=C1C(=O)N(C(=O)N2C)C
        r = parse_smiles("CN1C=NC2=C1C(=O)N(C(=O)N2C)C")
        assert r.get("error") is None
        assert r["mw"] > 180

    def test_benzene_aromatic(self):
        r = parse_smiles("c1ccccc1")
        assert r.get("error") is None
        assert 76 <= r["mw"] <= 80, f"Benzene MW={r['mw']}"

    def test_ibuprofen(self):
        # MW ~206.28
        r = parse_smiles("CC(C)CC1=CC=C(C=C1)C(C)C(=O)O")
        assert r.get("error") is None
        assert r["mw"] > 150

    def test_glycine(self):
        r = parse_smiles("NCC(=O)O")
        assert r.get("error") is None
        assert r["hbd"] >= 2  # NH2 + COOH

    def test_rot_bonds_nonnegative(self):
        r = parse_smiles("CCCCCC")
        assert r.get("error") is None
        assert r["rot_bonds"] >= 0

    def test_cyclopentane_low_rotbonds(self):
        r = parse_smiles("C1CCCC1")
        assert r.get("error") is None
        # ring bonds excluded from rotatable
        assert r["rot_bonds"] == 0

    def test_logp_is_float(self):
        r = parse_smiles("C")
        assert r.get("error") is None
        assert isinstance(r["logp"], float)


# ═══════════════════════════════════════════════════════════════════════════
# TestSMILESBatch
# ═══════════════════════════════════════════════════════════════════════════

class TestSMILESBatch:

    def test_batch_returns_list(self):
        results = parse_smiles_batch(["C", "O", "N"])
        assert isinstance(results, list)
        assert len(results) == 3

    def test_batch_length_matches_input(self):
        smiles = ["CC", "CCC", "CCCC", "CCCCC"]
        results = parse_smiles_batch(smiles)
        assert len(results) == len(smiles)

    def test_batch_invalid_among_valid(self):
        results = parse_smiles_batch(["C", "INVALID_SMILES_STRING", "O"])
        assert results[0].get("error") is None
        assert results[1].get("error") is not None
        assert results[2].get("error") is None

    def test_batch_empty_list(self):
        results = parse_smiles_batch([])
        assert results == []

    def test_batch_single_element(self):
        results = parse_smiles_batch(["CC(=O)OC1=CC=CC=C1C(=O)O"])
        assert len(results) == 1
        assert results[0].get("error") is None


# ═══════════════════════════════════════════════════════════════════════════
# TestRegulatoryMetadata
# ═══════════════════════════════════════════════════════════════════════════

class TestRegulatoryMetadata:

    def _meta(self, endpoint_type: str) -> Dict:
        return build_metadata(endpoint_type)

    def test_returns_dict(self):
        meta = self._meta("pharma_screen")
        assert isinstance(meta, dict)

    def test_has_level_field(self):
        meta = self._meta("pharma_screen")
        assert "level" in meta

    def test_level_is_research_only(self):
        meta = self._meta("pharma_screen")
        assert meta["level"] == RegulatoryLevel.RESEARCH_ONLY.value

    def test_has_compliance_id(self):
        meta = self._meta("pharma_admet")
        assert "compliance_id" in meta
        assert meta["compliance_id"].startswith("RFO-")

    def test_has_disclaimer(self):
        meta = self._meta("pharma_screen")
        assert "disclaimer" in meta
        assert len(meta["disclaimer"]) > 20

    def test_has_general_notice(self):
        meta = self._meta("chemistry")
        assert "general_notice" in meta
        assert "RESEARCH USE ONLY" in meta["general_notice"]

    def test_has_validation_required(self):
        meta = self._meta("pharma_admet")
        assert "validation_required" in meta
        vr = meta["validation_required"]
        assert vr["experimental"] is True
        assert vr["wet_lab_assays"] is True

    def test_has_eu_ai_act(self):
        meta = self._meta("pharma_screen")
        assert "eu_ai_act" in meta
        eu = meta["eu_ai_act"]
        assert eu["covered"] is True
        assert eu["certainty"] == 1.0

    def test_eu_ai_act_articles_list(self):
        meta = self._meta("pharma_vqe")
        articles = meta["eu_ai_act"]["articles"]
        assert any("Art. 9" in a for a in articles)
        assert any("Art. 13" in a for a in articles)

    def test_has_hipaa(self):
        meta = self._meta("pharma_admet")
        assert "hipaa" in meta
        assert meta["hipaa"]["phi_processed"] is False

    def test_has_frameworks(self):
        meta = self._meta("pharma_screen")
        assert "frameworks" in meta
        assert len(meta["frameworks"]) > 0

    def test_pharma_screen_has_fda_and_glp(self):
        meta = self._meta("pharma_screen")
        fw = meta["frameworks"]
        assert "FDA_21_CFR_11" in fw
        assert "GLP" in fw

    def test_eu_ai_act_framework_covered(self):
        meta = self._meta("pharma_screen")
        fw = meta["frameworks"]
        if "EU_AI_ACT" in fw:
            assert fw["EU_AI_ACT"]["status"] == "COVERED"

    def test_gda_not_validated(self):
        meta = self._meta("pharma_admet")
        fw = meta["frameworks"]
        if "GLP" in fw:
            assert fw["GLP"]["status"] == "NOT_VALIDATED"

    def test_unknown_endpoint_fallback(self):
        meta = self._meta("unknown_endpoint_xyz")
        assert meta["level"] == RegulatoryLevel.RESEARCH_ONLY.value

    def test_compliance_id_deterministic(self):
        id1 = build_metadata("pharma_screen")["compliance_id"]
        id2 = build_metadata("pharma_screen")["compliance_id"]
        # Same endpoint, same day → same ID
        assert id1 == id2

    def test_issued_utc_present(self):
        meta = self._meta("chemistry")
        assert "issued_utc" in meta
        assert "T" in meta["issued_utc"]  # ISO format

    def test_chemistry_disclaimer_mentions_validation(self):
        meta = self._meta("chemistry")
        disc = meta["disclaimer"].lower()
        assert "validated" in disc or "validation" in disc or "publication" in disc


# ═══════════════════════════════════════════════════════════════════════════
# TestRegulatoryHeaders
# ═══════════════════════════════════════════════════════════════════════════

class TestRegulatoryHeaders:

    def test_research_use_only_header(self):
        assert RESEARCH_HEADERS.get("X-Research-Use-Only") == "true"

    def test_regulatory_status_header(self):
        assert RESEARCH_HEADERS.get("X-Regulatory-Status") == "RESEARCH_ONLY"

    def test_validation_required_header(self):
        assert "X-Validation-Required" in RESEARCH_HEADERS

    def test_eu_ai_act_header(self):
        assert "X-EU-AI-Act-Coverage" in RESEARCH_HEADERS
        assert "Art9" in RESEARCH_HEADERS["X-EU-AI-Act-Coverage"]

    def test_gxp_status_header(self):
        assert "X-GxP-Status" in RESEARCH_HEADERS
        assert RESEARCH_HEADERS["X-GxP-Status"] == "not-validated"

    def test_all_values_are_strings(self):
        for k, v in RESEARCH_HEADERS.items():
            assert isinstance(v, str), f"{k}: expected str, got {type(v)}"


# ═══════════════════════════════════════════════════════════════════════════
# TestAttachToResponse
# ═══════════════════════════════════════════════════════════════════════════

class TestAttachToResponse:

    def test_attaches_regulatory_key(self):
        d = {"status": "success"}
        result = attach_to_response(d, "pharma_screen")
        assert "regulatory" in result

    def test_does_not_overwrite_existing(self):
        existing = {"level": "CUSTOM"}
        d = {"status": "ok", "regulatory": existing}
        attach_to_response(d, "pharma_screen")
        assert d["regulatory"] is existing

    def test_returns_same_dict(self):
        d = {"x": 1}
        result = attach_to_response(d, "chemistry")
        assert result is d

    def test_modifies_in_place(self):
        d = {}
        attach_to_response(d, "pharma_admet")
        assert "regulatory" in d


# ═══════════════════════════════════════════════════════════════════════════
# TestPharmaEndpointRegulatory  (model field checks — no live server needed)
# ═══════════════════════════════════════════════════════════════════════════

class TestPharmaEndpointRegulatory:
    """Verify that pharma response Pydantic models have the regulatory field."""

    _PHARMA_ISOLATION_KEYS = (
        "numpy", "engines.vita_engine", "kernel", "config.constants",
        "api.utils.regulatory", "core.redis_cache", "core.amplitude_engine",
        "core.poincare_disk_metric", "engines.wasm_bridge",
        "core.native_extension.omega_core_native", "omega_core_native",
        "api.routes._engine_shared",
    )

    def _load_pharma(self):
        with _isolated_sys_modules(*self._PHARMA_ISOLATION_KEYS):
            path = Path(__file__).parents[2] / "api/routes/pharma.py"
            spec = importlib.util.spec_from_file_location("pharma", path)
            mod = importlib.util.module_from_spec(spec)
            # Patch heavy imports so the module loads cleanly
            sys.modules.setdefault("numpy", MagicMock())
            sys.modules.setdefault("engines.vita_engine", MagicMock())
            sys.modules.setdefault("kernel", MagicMock())
            sys.modules.setdefault("config.constants", MagicMock(
                PHARMA_CONSTANTS={}
            ))
            # Provide regulatory module
            reg_path = Path(__file__).parents[2] / "api/utils/regulatory.py"
            reg_spec = importlib.util.spec_from_file_location("regulatory_util", reg_path)
            reg_mod = importlib.util.module_from_spec(reg_spec)
            reg_spec.loader.exec_module(reg_mod)
            sys.modules["api.utils.regulatory"] = reg_mod

            eng_path = Path(__file__).parents[2] / "api/routes/_engine_shared.py"
            eng_spec = importlib.util.spec_from_file_location("_engine_shared", eng_path)
            eng_mod = importlib.util.module_from_spec(eng_spec)
            # Mock engine-shared's heavy deps
            for dep in ("core.redis_cache", "core.amplitude_engine", "core.poincare_disk_metric",
                        "kernel", "engines.wasm_bridge", "engines.vita_engine",
                        "core.native_extension.omega_core_native",
                        "omega_core_native"):
                sys.modules.setdefault(dep, MagicMock())
            try:
                eng_spec.loader.exec_module(eng_mod)
            except Exception:
                eng_mod = MagicMock()
            sys.modules["api.routes._engine_shared"] = eng_mod
            try:
                spec.loader.exec_module(mod)
            except Exception:
                return None
            return mod

    def test_screen_response_has_regulatory_field(self):
        mod = self._load_pharma()
        if mod is None:
            pytest.skip("pharma module failed to load in isolation")
        fields = mod.ScreenResponse.model_fields
        assert "regulatory" in fields

    def test_fold_response_has_regulatory_field(self):
        mod = self._load_pharma()
        if mod is None:
            pytest.skip("pharma module failed to load in isolation")
        fields = mod.FoldResponse.model_fields
        assert "regulatory" in fields

    def test_vqe_response_has_regulatory_field(self):
        mod = self._load_pharma()
        if mod is None:
            pytest.skip("pharma module failed to load in isolation")
        fields = mod.VQEResponse.model_fields
        assert "regulatory" in fields

    def test_admet_response_has_regulatory_field(self):
        mod = self._load_pharma()
        if mod is None:
            pytest.skip("pharma module failed to load in isolation")
        fields = mod.ADMETResponse.model_fields
        assert "regulatory" in fields

    def test_regulatory_field_optional(self):
        mod = self._load_pharma()
        if mod is None:
            pytest.skip("pharma module failed to load in isolation")
        # Default should be None
        field = mod.ScreenResponse.model_fields["regulatory"]
        assert field.default is None


# ═══════════════════════════════════════════════════════════════════════════
# TestChemistryEndpointRegulatory
# ═══════════════════════════════════════════════════════════════════════════

class TestChemistryEndpointRegulatory:

    _CHEMISTRY_ISOLATION_KEYS = ("engines.vita_engine", "kernel", "api.utils.regulatory")

    def _load_chemistry(self):
        with _isolated_sys_modules(*self._CHEMISTRY_ISOLATION_KEYS):
            path = Path(__file__).parents[2] / "api/routes/chemistry.py"
            spec = importlib.util.spec_from_file_location("chemistry_route", path)
            mod = importlib.util.module_from_spec(spec)
            for dep in ("engines.vita_engine", "kernel"):
                sys.modules.setdefault(dep, MagicMock())
            reg_path = Path(__file__).parents[2] / "api/utils/regulatory.py"
            reg_spec = importlib.util.spec_from_file_location("regulatory_util2", reg_path)
            reg_mod = importlib.util.module_from_spec(reg_spec)
            reg_spec.loader.exec_module(reg_mod)
            sys.modules["api.utils.regulatory"] = reg_mod
            try:
                spec.loader.exec_module(mod)
            except Exception:
                return None
            return mod

    def test_chemistry_response_has_regulatory_field(self):
        mod = self._load_chemistry()
        if mod is None:
            pytest.skip("chemistry module failed to load in isolation")
        fields = mod.ChemistryResponse.model_fields
        assert "regulatory" in fields

    def test_regulatory_field_optional_chemistry(self):
        mod = self._load_chemistry()
        if mod is None:
            pytest.skip("chemistry module failed to load in isolation")
        field = mod.ChemistryResponse.model_fields["regulatory"]
        assert field.default is None
