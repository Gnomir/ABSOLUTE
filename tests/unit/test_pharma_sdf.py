"""Tests for pharma SDF integration module (api/routes/pharma_sdf.py)."""

import io
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from api.routes.pharma_sdf import (
    parse_sdf_molecules,
    build_sdf_output,
    build_csv_output,
    _score_molecules,
    _SMILES_KEYS,
    _MAX_SDF_BYTES,
    _MAX_MOLECULES,
)


# ── SDF fixtures ──────────────────────────────────────────────────────────────

SDF_WITH_SMILES = """\
Aspirin
  ACD/Labs

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CC(=O)Oc1ccccc1C(=O)O

> <MW>
180.16

$$$$
Caffeine


  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
Cn1cnc2c1c(=O)n(C)c(=O)n2C

> <MW>
194.19

$$$$
"""

SDF_CANONICAL_KEY = """\
Ibuprofen
  Source

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <Canonical_SMILES>
CC(C)Cc1ccc(cc1)C(C)C(=O)O

$$$$
"""

SDF_NO_SMILES = """\
Unknown


  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <MW>
200.0

$$$$
"""

SDF_NO_TERMINATOR = """\
Aspirin


  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CC(=O)Oc1ccccc1C(=O)O
"""

SDF_INVALID_SMILES_PROPERTY = """\
BadMolecule
  Crafted

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CC(C)(C)(C)(C)(C)(C)

$$$$
GoodMolecule
  Crafted

  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CCO

$$$$
"""

SDF_EMPTY_NAMES = """\



  0  0  0  0  0  0  0  0  0  0999 V2000
M  END
> <SMILES>
CCO

$$$$
"""


# ── parse_sdf_molecules ───────────────────────────────────────────────────────

class TestParseSdfMolecules:
    def test_empty_string_returns_empty(self):
        assert parse_sdf_molecules("") == []

    def test_whitespace_returns_empty(self):
        assert parse_sdf_molecules("   \n\n  ") == []

    def test_two_molecules_with_smiles(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert len(mols) == 2

    def test_first_molecule_name(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[0]["name"] == "Aspirin"

    def test_first_molecule_smiles(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[0]["smiles"] == "CC(=O)Oc1ccccc1C(=O)O"

    def test_second_molecule_name_and_smiles(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[1]["name"] == "Caffeine"
        assert "Cn1cnc2c1" in mols[1]["smiles"]

    def test_extra_properties_preserved(self):
        mols = parse_sdf_molecules(SDF_WITH_SMILES)
        assert mols[0]["properties"]["MW"] == "180.16"

    def test_canonical_smiles_key_accepted(self):
        mols = parse_sdf_molecules(SDF_CANONICAL_KEY)
        assert len(mols) == 1
        assert "CC(C)" in mols[0]["smiles"]

    def test_molecule_without_smiles_skipped(self):
        mols = parse_sdf_molecules(SDF_NO_SMILES)
        assert mols == []

    def test_molecule_with_invalid_smiles_property_skipped(self):
        """K-432 (30.09.2026): a "> <SMILES>" property that RDKit cannot
        parse (a carbon with 7 substituents) must be skipped exactly like a
        missing SMILES, not passed through verbatim and scored as if real.
        The sibling valid molecule in the same file must still parse."""
        mols = parse_sdf_molecules(SDF_INVALID_SMILES_PROPERTY)
        assert len(mols) == 1
        assert mols[0]["name"] == "GoodMolecule"
        assert mols[0]["smiles"] == "CCO"

    def test_no_terminator_still_parses(self):
        mols = parse_sdf_molecules(SDF_NO_TERMINATOR)
        assert len(mols) == 1
        assert mols[0]["smiles"] == "CC(=O)Oc1ccccc1C(=O)O"

    def test_empty_name_gets_auto_name(self):
        mols = parse_sdf_molecules(SDF_EMPTY_NAMES)
        assert len(mols) == 1
        assert mols[0]["name"]  # not empty

    def test_smiles_keys_coverage(self):
        for key in ("SMILES", "Canonical_SMILES", "IsomericSMILES"):
            assert key in _SMILES_KEYS


# ── build_sdf_output ──────────────────────────────────────────────────────────

class TestBuildSdfOutput:
    def _make(self, name="Aspirin", smiles="CC(=O)O", props=None):
        return {"name": name, "smiles": smiles, "properties": props or {}}

    def _score(self, prob=0.9, ic50=100.0, qed=0.8, engine="rust_native", admet="low"):
        return {"probability": prob, "ic50_nm": ic50, "qed": qed,
                "engine": engine, "admet_risk": admet}

    def test_terminates_with_dollar_signs(self):
        out = build_sdf_output([self._make()], [self._score()])
        assert "$$$$" in out

    def test_contains_molecule_name(self):
        out = build_sdf_output([self._make(name="Aspirin")], [self._score()])
        assert "Aspirin" in out

    def test_contains_smiles_property(self):
        out = build_sdf_output([self._make(smiles="CCO")], [self._score()])
        assert "CCO" in out

    def test_contains_aqoe_probability(self):
        out = build_sdf_output([self._make()], [self._score(prob=0.9375)])
        assert "AQOE_Probability" in out
        assert "0.937500" in out

    def test_contains_aqoe_ic50(self):
        out = build_sdf_output([self._make()], [self._score(ic50=250.5)])
        assert "AQOE_IC50_nM" in out
        assert "250.5000" in out

    def test_contains_aqoe_qed(self):
        out = build_sdf_output([self._make()], [self._score(qed=0.75)])
        assert "AQOE_QED" in out

    def test_original_props_passed_through(self):
        out = build_sdf_output([self._make(props={"MW": "180.16"})], [self._score()])
        assert "MW" in out
        assert "180.16" in out

    def test_multiple_molecules(self):
        mols   = [self._make("A", "CC"), self._make("B", "CCO")]
        scores = [self._score(), self._score()]
        out = build_sdf_output(mols, scores)
        assert out.count("$$$$") == 2

    def test_empty_molecules_returns_empty(self):
        assert build_sdf_output([], []) == ""


# ── build_csv_output ─────────────────────────────────────────────────────────

class TestBuildCsvOutput:
    def _mol(self, name="A", smiles="CC"):
        return {"name": name, "smiles": smiles, "properties": {"MW": "30.0"}}

    def _score(self):
        return {"probability": 0.9, "ic50_nm": 100.0, "qed": 0.8,
                "engine": "rust_native", "admet_risk": "low"}

    def test_empty_returns_empty(self):
        assert build_csv_output([], []) == ""

    def test_has_header_row(self):
        out = build_csv_output([self._mol()], [self._score()])
        lines = out.strip().splitlines()
        assert len(lines) >= 2  # header + at least 1 row
        assert "smiles" in lines[0].lower()

    def test_contains_aqoe_columns(self):
        out = build_csv_output([self._mol()], [self._score()])
        assert "aqoe_probability" in out
        assert "aqoe_ic50_nm" in out

    def test_contains_molecule_smiles(self):
        out = build_csv_output([self._mol(smiles="CCO")], [self._score()])
        assert "CCO" in out


# ── constants ────────────────────────────────────────────────────────────────

def test_max_sdf_bytes_is_50mb():
    assert _MAX_SDF_BYTES == 50 * 1024 * 1024

def test_max_molecules_is_100k():
    assert _MAX_MOLECULES == 100_000


# ── Live endpoint tests (2026-08-03) ───────────────────────────────────────────
# Regression coverage for two bugs found by audit: /pharma/screen/sdf called
# screen_smiles() with the wrong number of positional args (TypeError on every
# real request), and /pharma/admet/sdf imported names that don't exist
# (admet_prediction/AdmetRequest -- ImportError on every real request). Neither
# was previously covered end-to-end -- only the pure parsing/formatting helpers
# were tested, which is exactly why both bugs shipped unnoticed. These tests go
# through the real FastAPI app (not direct function calls, not mocks of
# screen_smiles/predict_admet_smiles) so a regression to either signature would
# fail here again.

@pytest.fixture(scope="module")
def sdf_client():
    from fastapi.testclient import TestClient
    from api.middleware.license_checker import license_validator
    from api.gateway import create_app
    app = create_app()
    original_enabled = license_validator.enabled
    license_validator.enabled = False
    try:
        yield TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
    finally:
        license_validator.enabled = original_enabled


class TestScoreMolecules:
    """_score_molecules() maps a real ScreenHit dict onto the SDF/CSV/JSON
    score schema — regression coverage for a real bug (2026-08-08): it read
    hit["qed"], a key that never exists on a ScreenHit (the real field is
    qed_score), so QED silently reported 0.0 for every molecule, hit or not."""

    @staticmethod
    def _real_screen_hit(**overrides):
        # K-211 (02.09.2026, audit/findings/K.md): a real ScreenHit Pydantic
        # instance, NOT a plain dict -- the previous version of this test
        # used a plain dict for fake_hit, which never exercises hit.get()
        # on a real model and so never caught the actual production bug
        # (screen_smiles()'s "hits" holds real ScreenHit instances; calling
        # .get() on one raises AttributeError, live-verified as a 500 on
        # /pharma/screen/sdf's first real hit). A mock that encodes the
        # same wrong assumption as the bug proves nothing -- use the real
        # type.
        from api.routes.pharma import ScreenHit
        fields = dict(
            id="c0", smiles="CC(=O)Oc1ccccc1C(=O)O",
            binding_energy_kcal_mol=-7.5, ic50_nm=42.0, pic50=7.38,
            drug_potency_class="ACTIVE", qed_score=0.83,
            lipinski_compliant=True, drug_size_class="LEAD_LIKE",
            oral_bioavailability_class="CLASS_I_HIGH", selectivity_index=1.0,
            herg_risk="LOW", cyp3a4_risk="LOW", tpsa_estimate_A2=60.0,
            pains_alert={"type": "NONE", "count": 0, "details": []},
            candidate_score=0.7,
            # K-456 (03.10.2026, lab-standards research pass): added to
            # ScreenHit alongside heavy_atom_count/fsp3_estimate/
            # ligand_efficiency/lelp (those 4 stay Optional, default None).
            percent_human_oral_absorption=85.0,
            lipophilic_efficiency=6.19,
        )
        fields.update(overrides)
        return ScreenHit(**fields)

    @pytest.mark.asyncio
    async def test_hit_maps_qed_score_correctly(self):
        molecules = [{"name": "Aspirin", "smiles": "CC(=O)Oc1ccccc1C(=O)O",
                      "properties": {}}]
        fake_result = {"hits": [self._real_screen_hit()], "quantum_engine": "rust_native"}
        with patch("api.routes.pharma.screen_smiles", AsyncMock(return_value=fake_result)):
            scores = await _score_molecules(MagicMock(), molecules, "EGFR", 10)
        assert scores[0]["qed"] == 0.83
        assert scores[0]["ic50_nm"] == 42.0
        assert scores[0]["is_hit"] is True
        assert scores[0]["admet_risk"] == "LOW"

    @pytest.mark.asyncio
    async def test_miss_reports_is_hit_false_not_silent_zero(self):
        """A molecule that never cleared binding_threshold_kcal isn't in
        result["hits"] at all -- is_hit=False is the only way to tell that
        apart from a real (if weak) hit once every other field defaults to 0."""
        molecules = [{"name": "Caffeine", "smiles": "Cn1cnc2c1c(=O)n(C)c(=O)n2C",
                      "properties": {}}]
        fake_result = {"hits": [], "quantum_engine": "rust_native"}
        with patch("api.routes.pharma.screen_smiles", AsyncMock(return_value=fake_result)):
            scores = await _score_molecules(MagicMock(), molecules, "EGFR", 10)
        assert scores[0]["is_hit"] is False
        assert scores[0]["qed"] == 0.0
        assert scores[0]["engine"] == "rust_native"  # falls back to result-level engine


class TestWorstAdmetRisk:
    """2026-08-14: same bug class as qed above — ScreenHit never had an
    "admet_risk" key either, so it was unconditionally "". _worst_admet_risk
    derives a real signal from herg_risk/cyp3a4_risk, which DO exist on
    every real hit, instead of leaving the field permanently empty."""

    def test_worst_of_two_wins_not_average(self):
        from api.routes.pharma_sdf import _worst_admet_risk
        assert _worst_admet_risk({"herg_risk": "LOW", "cyp3a4_risk": "HIGH"}) == "HIGH"
        assert _worst_admet_risk({"herg_risk": "HIGH", "cyp3a4_risk": "LOW"}) == "HIGH"

    def test_both_low_is_low(self):
        from api.routes.pharma_sdf import _worst_admet_risk
        assert _worst_admet_risk({"herg_risk": "LOW", "cyp3a4_risk": "LOW"}) == "LOW"

    def test_missing_fields_returns_empty_not_low(self):
        """A molecule with neither field scored must not look identical to
        one confirmed LOW-risk -- "" (unscored) stays distinct from "LOW"."""
        from api.routes.pharma_sdf import _worst_admet_risk
        assert _worst_admet_risk({}) == ""

    @pytest.mark.asyncio
    async def test_score_molecules_wires_real_admet_risk(self):
        molecules = [{"name": "Aspirin", "smiles": "CC(=O)Oc1ccccc1C(=O)O",
                      "properties": {}}]
        fake_hit = {
            "smiles": "CC(=O)Oc1ccccc1C(=O)O",
            "herg_risk": "HIGH", "cyp3a4_risk": "MEDIUM",
        }
        fake_result = {"hits": [fake_hit], "quantum_engine": "rust_native"}
        with patch("api.routes.pharma.screen_smiles", AsyncMock(return_value=fake_result)):
            scores = await _score_molecules(MagicMock(), molecules, "EGFR", 10)
        assert scores[0]["admet_risk"] == "HIGH"

    @pytest.mark.asyncio
    async def test_score_molecules_miss_has_no_admet_risk(self):
        molecules = [{"name": "Caffeine", "smiles": "Cn1cnc2c1c(=O)n(C)c(=O)n2C",
                      "properties": {}}]
        fake_result = {"hits": [], "quantum_engine": "rust_native"}
        with patch("api.routes.pharma.screen_smiles", AsyncMock(return_value=fake_result)):
            scores = await _score_molecules(MagicMock(), molecules, "EGFR", 10)
        assert scores[0]["admet_risk"] == ""


class TestScreenSdfEndpoint:
    def test_screen_sdf_json_returns_200_not_typeerror(self, sdf_client):
        r = sdf_client.post(
            "/api/v1/pharma/screen/sdf",
            files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
            data={"target_protein": "EGFR", "top_hits": "10", "output_format": "json"},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["molecules_processed"] == 2
        assert len(body["results"]) == 2
        assert body["results"][0]["smiles"] == "CC(=O)Oc1ccccc1C(=O)O"

    def test_screen_sdf_csv_output(self, sdf_client):
        r = sdf_client.post(
            "/api/v1/pharma/screen/sdf",
            files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
            data={"output_format": "csv"},
        )
        assert r.status_code == 200, r.text
        assert "smiles" in r.text.lower()

    def test_screen_sdf_default_sdf_output(self, sdf_client):
        r = sdf_client.post(
            "/api/v1/pharma/screen/sdf",
            files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
        )
        assert r.status_code == 200, r.text
        assert "$$$$" in r.text

    def test_screen_sdf_no_valid_molecules_returns_422(self, sdf_client):
        r = sdf_client.post(
            "/api/v1/pharma/screen/sdf",
            files={"file": ("empty.sdf", SDF_NO_SMILES, "chemical/x-mdl-sdfile")},
        )
        assert r.status_code == 422


class TestAdmetSdfEndpoint:
    def test_admet_sdf_json_returns_200_not_importerror(self, sdf_client):
        r = sdf_client.post(
            "/api/v1/pharma/admet/sdf",
            files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
            data={"output_format": "json"},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["molecules_processed"] == 2
        # Real ADMET fields must reach the SDF layer, not the fallback error path
        assert body["results"][0]["admet_risk"] in ("PROMISING", "BORDERLINE", "POOR")

    def test_admet_sdf_default_sdf_output(self, sdf_client):
        r = sdf_client.post(
            "/api/v1/pharma/admet/sdf",
            files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
        )
        assert r.status_code == 200, r.text
        assert "$$$$" in r.text
        assert "AQOE_ADMET_Risk" in r.text

    def test_admet_sdf_csv_output(self, sdf_client):
        r = sdf_client.post(
            "/api/v1/pharma/admet/sdf",
            files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
            data={"output_format": "csv"},
        )
        assert r.status_code == 200, r.text
        assert "aqoe_admet_risk" in r.text


class TestLicenseGateWired:
    """K-245 follow-up (07.09.2026, audit/findings/K.md): _gate_free_tier's
    licensed branch used to be a bare `return` -- the exact gap already
    found and fixed in pharma_chem.py/pharma_discovery.py this session,
    missed here at the time because this file wasn't touched in that pass.
    `sdf_client` above runs with license_validator.enabled = False, so it
    never exercises this branch at all -- these tests call _gate_free_tier
    directly with a licensed request.state to prove the delegation and the
    real (not flat-nominal) qubit estimate actually happen."""

    def _licensed_request(self):
        req = MagicMock()
        req.state.license = {"tier": "professional", "valid": True, "source": "test"}
        return req

    @pytest.mark.asyncio
    async def test_licensed_caller_delegates_to_shared_gate(self):
        from api.routes.pharma_sdf import _gate_free_tier

        spy = AsyncMock()
        with patch("api.routes.pharma_sdf._check_domain_license_or_credit", spy):
            await _gate_free_tier(
                self._licensed_request(), "/pharma/screen/sdf",
                qubits=500, tool="screening",
            )
        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 500
        assert kwargs["endpoint"] == "/pharma/screen/sdf"
        assert kwargs["tool"] == "screening"

    @pytest.mark.asyncio
    async def test_screen_sdf_endpoint_passes_real_molecule_count_as_qubits(self):
        """5 qubits/molecule (matches /pharma/screen's n_compounds x 5),
        not the flat qubits=10 pharma_chem.py uses for single lookups --
        this is a batch endpoint (up to 100k molecules/call)."""
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app

        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        spy = AsyncMock()
        try:
            with patch("api.routes.pharma_sdf._check_domain_license_or_credit", spy):
                client = TestClient(app, headers={
                    "Origin": "http://localhost",
                    "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
                })

                async def _set_license(request, call_next):
                    request.state.license = {"tier": "professional", "valid": True, "source": "test"}
                    return await call_next(request)
                app.middleware("http")(_set_license)

                r = client.post(
                    "/api/v1/pharma/screen/sdf",
                    files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
                    data={"output_format": "json"},
                )
            assert r.status_code == 200, r.text
        finally:
            license_validator.enabled = original_enabled

        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 2 * 5  # SDF_WITH_SMILES has 2 molecules
        assert kwargs["tool"] == "screening"

    @pytest.mark.asyncio
    async def test_admet_sdf_endpoint_passes_real_molecule_count_as_qubits(self):
        """4 qubits/molecule, matching /pharma/admet's n_compounds x 4."""
        from fastapi.testclient import TestClient
        from api.middleware.license_checker import license_validator
        from api.gateway import create_app

        app = create_app()
        original_enabled = license_validator.enabled
        license_validator.enabled = False
        spy = AsyncMock()
        try:
            with patch("api.routes.pharma_sdf._check_domain_license_or_credit", spy):
                client = TestClient(app, headers={
                    "Origin": "http://localhost",
                    "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
                })

                async def _set_license(request, call_next):
                    request.state.license = {"tier": "professional", "valid": True, "source": "test"}
                    return await call_next(request)
                app.middleware("http")(_set_license)

                r = client.post(
                    "/api/v1/pharma/admet/sdf",
                    files={"file": ("test.sdf", SDF_WITH_SMILES, "chemical/x-mdl-sdfile")},
                    data={"output_format": "json"},
                )
            assert r.status_code == 200, r.text
        finally:
            license_validator.enabled = original_enabled

        spy.assert_awaited_once()
        args, kwargs = spy.await_args
        assert args[1] == 2 * 4  # SDF_WITH_SMILES has 2 molecules
        assert kwargs["tool"] == "admet"
