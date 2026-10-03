"""
Unit tests — POST /pharma/physicochemistry
Gap P-2 (pKa) + P-3 (LogS) from GAP_ANALYSIS_ROADMAP_2026.md

Reference values (verified manually):
  Aspirin  (MW=180, logP=1.19, HBD=1, HBA=4, RotB=3):
    ESOL: 0.16 - 0.63×1.19 - 0.0062×180 + 0.066×3 = -1.508  → SOLUBLE
    pKa acid ≈ 4.46 (carboxylic acid); ionized at pH 7.4 > 99%

  Ibuprofen (MW=206, logP=3.97, HBD=1, HBA=2, RotB=4):
    ESOL: 0.16 - 0.63×3.97 - 0.0062×206 + 0.066×4 = -3.353  → MODERATELY_SOLUBLE

  Lipophilic compound (logP=6.0, MW=500, RotB=5):
    ESOL: 0.16 - 3.78 - 3.1 + 0.33 = -6.39  → INSOLUBLE
"""

import os
import sys
import pytest
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from api.routes.pharma import (
    _pka_estimate,
    _fraction_ionized_hh,
    _ionization_state,
    _esol_logs,
    _solubility_class,
    _lipinski_violations,
    _formulation_recs,
    _log_d,
)


# ────────────────────────────────────────────────────────────────────────────
# Shared client fixture
# ────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def pharma_client():
    from fastapi.testclient import TestClient
    from api.middleware.license_checker import license_validator
    from api.gateway import create_app
    app = create_app()
    original = license_validator.enabled
    license_validator.enabled = False
    try:
        yield TestClient(app, headers={
            "Origin": "http://localhost",
            "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
        })
    finally:
        license_validator.enabled = original


# ────────────────────────────────────────────────────────────────────────────
# 1. Henderson-Hasselbalch — _fraction_ionized_hh
# ────────────────────────────────────────────────────────────────────────────

class TestHendersonHasselbalch:
    def test_acid_fully_ionized_at_physiological_ph(self):
        # Aspirin pKa≈4.5, pH 7.4 → f ≈ 1/(1+10^(4.5-7.4)) ≈ 0.9987
        f = _fraction_ionized_hh(4.5, 7.4, "ACID")
        assert f > 0.99

    def test_acid_half_ionized_at_pka(self):
        f = _fraction_ionized_hh(5.0, 5.0, "ACID")
        assert abs(f - 0.5) < 0.001

    def test_acid_mostly_neutral_in_stomach(self):
        # pKa=4.5, pH=1.2 → mostly neutral (protonated)
        f = _fraction_ionized_hh(4.5, 1.2, "ACID")
        assert f < 0.10

    def test_base_fully_ionized_in_stomach(self):
        # Amine pKa=9.5, pH=1.2 → fully protonated cation
        f = _fraction_ionized_hh(9.5, 1.2, "BASE")
        assert f > 0.99

    def test_base_half_ionized_at_pka(self):
        f = _fraction_ionized_hh(8.0, 8.0, "BASE")
        assert abs(f - 0.5) < 0.001

    def test_base_neutral_above_pka(self):
        # pKa=7.0, pH=10.0 → base mostly neutral (deprotonated)
        f = _fraction_ionized_hh(7.0, 10.0, "BASE")
        assert f < 0.05

    def test_values_always_in_zero_one(self):
        for ph in [0.0, 1.2, 4.5, 7.4, 10.0, 14.0]:
            for pka in [2.0, 4.5, 7.0, 9.5, 12.0]:
                assert 0.0 <= _fraction_ionized_hh(pka, ph, "ACID") <= 1.0
                assert 0.0 <= _fraction_ionized_hh(pka, ph, "BASE") <= 1.0


# ────────────────────────────────────────────────────────────────────────────
# 2. pKa estimation
# ────────────────────────────────────────────────────────────────────────────

class TestPKaEstimation:
    def test_aspirin_is_acid(self):
        # Aspirin: HBD=1, logP=1.19, HBA=4; hba-hbd=3, logP=1.19 ≤ 1.5 → ACID
        result = _pka_estimate(180.0, 1.19, 1, 4)
        assert result["ionization_type"] == "ACID"
        assert result["pka_acid"] is not None
        assert 2.0 <= result["pka_acid"] <= 6.5

    def test_phenol_like_acid_with_high_pka(self):
        # Phenol-like: HBD=2, logP=2.5, HBA=3; hba-hbd=1 < 3 → ACID
        result = _pka_estimate(150.0, 2.5, 2, 3)
        assert result["ionization_type"] == "ACID"
        assert result["pka_acid"] is not None
        assert result["pka_acid"] > 7.0  # phenol pKa 8-10

    def test_amine_base_detected(self):
        # Amine: HBA=4, HBD=1, logP=2.0; hba-hbd=3, logP=2.0 > 1.5 → BASE/AMPHOTERIC
        result = _pka_estimate(200.0, 2.0, 1, 4)
        assert result["ionization_type"] in ("BASE", "AMPHOTERIC")
        assert result["pka_base"] is not None

    def test_neutral_high_logp_low_hbd(self):
        # Neutral lipophilic: logP=4, HBD=0, HBA=1; hba-hbd=1 < 3 → NEUTRAL
        result = _pka_estimate(300.0, 4.0, 0, 1)
        assert result["ionization_type"] == "NEUTRAL"
        assert result["pka_acid"] is None
        assert result["pka_base"] is None

    def test_pka_values_in_chemical_range(self):
        for logp, hbd, hba in [(0.5, 1, 5), (2.0, 1, 4), (1.5, 1, 3)]:
            r = _pka_estimate(200.0, logp, hbd, hba)
            if r["pka_acid"]: assert 2.0 <= r["pka_acid"] <= 11.0
            if r["pka_base"]: assert 4.0 <= r["pka_base"] <= 11.5

    def test_aromatic_base_has_lower_pka(self):
        # Aromatic amine: logP=4.5, HBD=0, HBA=4; hba-hbd=4≥3, logP>1.5 → BASE
        result = _pka_estimate(200.0, 4.5, 0, 4)
        if result["pka_base"]:
            assert result["pka_base"] < 8.0  # aromatic amines are weaker


# ────────────────────────────────────────────────────────────────────────────
# 3. ESOL LogS
# ────────────────────────────────────────────────────────────────────────────

class TestESOLLogS:
    def test_aspirin_soluble(self):
        # Aspirin: MW=180, logP=1.19, RotB=3 → ~-1.5 (SOLUBLE)
        logs = _esol_logs(1.19, 180.0, 3)
        assert -2.5 < logs < 0.0

    def test_ibuprofen_moderately_soluble(self):
        # Ibuprofen: MW=206, logP=3.97, RotB=4 → ~-3.35
        logs = _esol_logs(3.97, 206.0, 4)
        assert -4.5 < logs < -2.0

    def test_very_lipophilic_insoluble(self):
        logs = _esol_logs(6.0, 500.0, 5)
        assert logs < -5.0

    def test_high_polarity_highly_soluble(self):
        logs = _esol_logs(-2.0, 100.0, 1)
        assert logs > 0.0

    def test_formula_exact_verification(self):
        # 0.16 - 0.63×2.0 - 0.0062×300 + 0.066×5 = 0.16-1.26-1.86+0.33 = -2.63
        expected = round(0.16 - 0.63 * 2.0 - 0.0062 * 300.0 + 0.066 * 5.0, 3)
        assert _esol_logs(2.0, 300.0, 5) == expected


# ────────────────────────────────────────────────────────────────────────────
# 4. Solubility classification
# ────────────────────────────────────────────────────────────────────────────

class TestSolubilityClass:
    def test_highly_soluble(self):
        assert _solubility_class(-1.0) == "HIGHLY_SOLUBLE"
        assert _solubility_class(0.5) == "HIGHLY_SOLUBLE"

    def test_soluble(self):
        assert _solubility_class(-2.5) == "SOLUBLE"

    def test_moderately_soluble(self):
        assert _solubility_class(-3.5) == "MODERATELY_SOLUBLE"

    def test_slightly_soluble(self):
        assert _solubility_class(-4.5) == "SLIGHTLY_SOLUBLE"

    def test_poorly_soluble(self):
        assert _solubility_class(-5.5) == "POORLY_SOLUBLE"

    def test_insoluble(self):
        assert _solubility_class(-7.0) == "INSOLUBLE"


# ────────────────────────────────────────────────────────────────────────────
# 5. Lipinski violations
# ────────────────────────────────────────────────────────────────────────────

class TestLipinskiViolations:
    def test_no_violations_drug_like(self):
        assert _lipinski_violations(350.0, 2.5, 2, 5) == []

    def test_mw_violation(self):
        v = _lipinski_violations(550.0, 2.0, 1, 4)
        assert any("MW" in x for x in v)

    def test_logp_violation(self):
        v = _lipinski_violations(300.0, 6.0, 1, 4)
        assert any("logP" in x for x in v)

    def test_hbd_violation(self):
        v = _lipinski_violations(300.0, 2.0, 7, 4)
        assert any("HBD" in x for x in v)

    def test_hba_violation(self):
        v = _lipinski_violations(300.0, 2.0, 1, 12)
        assert any("HBA" in x for x in v)

    def test_all_four_violations(self):
        assert len(_lipinski_violations(600.0, 6.5, 7, 12)) == 4

    def test_violation_shows_measured_value(self):
        v = _lipinski_violations(600.0, 2.0, 1, 4)
        assert "600" in v[0]


# ────────────────────────────────────────────────────────────────────────────
# 6. Ionization state
# ────────────────────────────────────────────────────────────────────────────

class TestIonizationState:
    def test_acid_anion_at_physiological_ph(self):
        f, state = _ionization_state("ACID", 4.5, None, 7.4)
        assert state == "ANION"
        assert f > 0.99

    def test_base_cation_in_stomach(self):
        f, state = _ionization_state("BASE", None, 9.5, 1.2)
        assert state == "CATION"
        assert f > 0.99

    def test_neutral_compound(self):
        f, state = _ionization_state("NEUTRAL", None, None, 7.4)
        assert state == "NEUTRAL"
        assert f == 0.0

    def test_zwitterion_at_isoelectric_point(self):
        # Amino acid: pKa_acid=2.0 (COOH), pKa_base=9.0 (NH3+), pH=7.4
        f, state = _ionization_state("AMPHOTERIC", 2.0, 9.0, 7.4)
        assert state == "ZWITTERION"


# ────────────────────────────────────────────────────────────────────────────
# K-456 (03.10.2026, lab-standards research pass, audit/findings/K.md):
# logD -- was entirely absent despite pKa/fraction_ionized already being
# computed right here. Cross-checked against the textbook monoprotic
# logD formulas directly (ACD/Labs "Understanding When to Use LogP &
# LogD"), not just re-asserting whatever the code happens to compute.
# ────────────────────────────────────────────────────────────────────────────

class TestLogD:
    def test_neutral_compound_logd_equals_logp(self):
        # No ionizable group -> D degenerates to P exactly.
        assert _log_d(2.5, None, None, "NEUTRAL", 7.4) == pytest.approx(2.5, abs=1e-6)

    def test_acid_matches_textbook_formula(self):
        # Aspirin: pKa=4.5, pH=7.4, logP=1.19 (real literature value).
        # Textbook: logD = logP - log10(1 + 10^(pH-pKa)).
        pka, ph, logp = 4.5, 7.4, 1.19
        got = _log_d(logp, pka, None, "ACID", ph)
        expected = logp - math.log10(1 + 10 ** (ph - pka))
        assert got == pytest.approx(expected, abs=0.02)
        # Sanity: a mostly-ionized carboxylic acid at pH 7.4 partitions
        # far worse into octanol than its own logP would suggest.
        assert got < logp - 2.0

    def test_base_matches_textbook_formula(self):
        # A generic base: pKa=9.5, pH=1.2 (stomach) -- mostly protonated/
        # ionized there. Textbook: logD = logP - log10(1 + 10^(pKa-pH)).
        # K-456 live-catch: this exact case (3+ pH units from pKa) is
        # what exposed the rounding-precision bug in the first draft of
        # _log_d(), which went through the already-4dp-rounded
        # fraction_ionized_pct (collapses to f_ion==1.0 here) instead of
        # the stable log10(1+10^delta) form -- gave -3.0 (an artificial
        # epsilon floor) instead of the textbook-correct -5.3.
        pka, ph, logp = 9.5, 1.2, 3.0
        got = _log_d(logp, None, pka, "BASE", ph)
        expected = logp - math.log10(1 + 10 ** (pka - ph))
        assert got == pytest.approx(expected, abs=0.02)

    def test_never_overflows_for_extreme_ph_pka_gap(self):
        """Mirrors _fraction_ionized_hh()'s own >300/<-300 overflow
        guard -- 10**delta would OverflowError in plain Python for
        delta > ~308; the stable exp()-based path must not."""
        got = _log_d(2.0, None, 9.5, "BASE", 400.0)  # delta = 9.5-400 way past -300
        assert got == pytest.approx(2.0, abs=1e-6)  # correction clamps to 0
        got2 = _log_d(2.0, None, 9.5, "BASE", -400.0)  # delta way past +300
        assert got2 < -300  # correction clamps to delta, logD collapses hard


# ────────────────────────────────────────────────────────────────────────────
# 7. Formulation recommendations
# ────────────────────────────────────────────────────────────────────────────

class TestFormulationRecs:
    def test_poorly_soluble_gets_asd_recommendation(self):
        recs = _formulation_recs(-5.0, "II", None, None, 300.0)
        assert any("amorphous" in r or "ASD" in r or "nanosuspension" in r for r in recs)

    def test_weakly_acidic_gets_salt_suggestion(self):
        recs = _formulation_recs(-2.0, "I", 5.0, None, 200.0)
        assert any("salt" in r.lower() or "sodium" in r.lower() for r in recs)

    def test_weakly_basic_gets_hcl_suggestion(self):
        recs = _formulation_recs(-2.0, "I", None, 8.0, 200.0)
        assert any("HCl" in r or "mesylate" in r for r in recs)

    def test_good_profile_standard_dosage_form(self):
        recs = _formulation_recs(-1.5, "I", None, None, 250.0)
        assert any("standard" in r.lower() or "acceptable" in r.lower() for r in recs)


# ────────────────────────────────────────────────────────────────────────────
# 8. API endpoint — POST /pharma/physicochemistry
# ────────────────────────────────────────────────────────────────────────────

class TestPhysChemEndpoint:
    def test_basic_request_returns_200(self, pharma_client):
        payload = {
            "compounds": [
                {"id": "aspirin", "molecular_weight": 180.0, "logp": 1.19,
                 "hbd": 1, "hba": 4, "rotatable_bonds": 3}
            ],
            "ph_target": 7.4
        }
        resp = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload)
        assert resp.status_code == 200

    def test_response_has_all_fields(self, pharma_client):
        payload = {
            "compounds": [
                {"id": "test1", "molecular_weight": 250.0, "logp": 2.0,
                 "hbd": 2, "hba": 4, "rotatable_bonds": 4}
            ]
        }
        resp = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload)
        data = resp.json()
        assert data["status"] == "success"
        assert data["compounds_analyzed"] == 1
        result = data["results"][0]
        required = [
            "pka_acid", "pka_base", "ionization_type", "fraction_ionized_pct",
            "ionization_state", "logs_mol_l", "solubility_mg_ml",
            "solubility_class", "bcs_class", "lipinski_violations",
            "formulation_recommendation",
        ]
        for field in required:
            assert field in result, f"Missing field: {field}"

    def test_multiple_compounds(self, pharma_client):
        payload = {
            "compounds": [
                {"id": f"cpd{i}", "molecular_weight": 200.0 + i * 50,
                 "logp": 1.0 + i * 0.5, "hbd": 1, "hba": 3,
                 "rotatable_bonds": 3}
                for i in range(5)
            ]
        }
        resp = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload)
        assert resp.status_code == 200
        assert resp.json()["compounds_analyzed"] == 5

    def test_custom_ph_gastric(self, pharma_client):
        payload = {
            "compounds": [
                {"id": "c1", "molecular_weight": 200.0, "logp": 2.0,
                 "hbd": 1, "hba": 3, "rotatable_bonds": 3}
            ],
            "ph_target": 1.2
        }
        resp = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload)
        assert resp.json()["ph_target"] == 1.2

    def test_solubility_mg_ml_positive(self, pharma_client):
        payload = {
            "compounds": [
                {"id": "c1", "molecular_weight": 300.0, "logp": 2.5,
                 "hbd": 1, "hba": 4, "rotatable_bonds": 5}
            ]
        }
        result = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload).json()["results"][0]
        assert result["solubility_mg_ml"] >= 0.0

    def test_bcs_class_valid_values(self, pharma_client):
        payload = {
            "compounds": [
                {"id": "c1", "molecular_weight": 300.0, "logp": 2.0,
                 "hbd": 1, "hba": 4, "rotatable_bonds": 4}
            ]
        }
        result = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload).json()["results"][0]
        assert result["bcs_class"] in ("I", "II", "III", "IV")

    def test_lipinski_pass_for_drug_like(self, pharma_client):
        payload = {
            "compounds": [
                {"id": "drug", "molecular_weight": 300.0, "logp": 2.5,
                 "hbd": 2, "hba": 5, "rotatable_bonds": 4}
            ]
        }
        result = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload).json()["results"][0]
        assert result["lipinski_pass"] is True
        assert result["lipinski_violations"] == []

    def test_lipinski_fail_for_large_compound(self, pharma_client):
        payload = {
            "compounds": [
                {"id": "big", "molecular_weight": 700.0, "logp": 6.5,
                 "hbd": 8, "hba": 15, "rotatable_bonds": 12}
            ]
        }
        result = pharma_client.post("/api/v1/pharma/physicochemistry", json=payload).json()["results"][0]
        assert result["lipinski_pass"] is False
        assert len(result["lipinski_violations"]) > 0

    def test_capabilities_includes_physicochemistry(self, pharma_client):
        resp = pharma_client.get("/api/v1/pharma/capabilities")
        assert resp.status_code == 200
        endpoints = [c["endpoint"] for c in resp.json()["capabilities"]]
        assert "POST /api/v1/pharma/physicochemistry" in endpoints

    def test_capabilities_version_updated(self, pharma_client):
        resp = pharma_client.get("/api/v1/pharma/capabilities")
        assert resp.json()["version"] >= "2.1"


# ────────────────────────────────────────────────────────────────────────────
# 9. K-210 (02.09.2026) — _descriptors_from_smiles() HBD detection for
# PLAIN (unbracketed) terminal -OH -- the standard way PubChem/most tools
# write carboxylic acids and alcohols. Live-verified this was previously
# missed entirely: ibuprofen/aspirin/naproxen (real SMILES, no brackets)
# classified as NEUTRAL/no-pKa via POST /pharma/physicochemistry-smiles,
# despite being textbook weak acids (pKa 4-5). No prior test exercised
# _descriptors_from_smiles() at all -- this is new coverage, not a
# rewritten assertion.
# ────────────────────────────────────────────────────────────────────────────

class TestDescriptorsFromSmilesHBD:
    def test_ibuprofen_carboxylic_acid_hbd(self):
        from api.routes.pharma import _descriptors_from_smiles
        desc = _descriptors_from_smiles("CC(C)CC1=CC=C(C=C1)C(C)C(=O)O")
        assert desc["hbd"] >= 1

    def test_aspirin_carboxylic_acid_hbd(self):
        from api.routes.pharma import _descriptors_from_smiles
        desc = _descriptors_from_smiles("CC(=O)OC1=CC=CC=C1C(=O)O")
        assert desc["hbd"] >= 1

    def test_naproxen_carboxylic_acid_hbd(self):
        from api.routes.pharma import _descriptors_from_smiles
        desc = _descriptors_from_smiles("COC1=CC2=CC(=CC=C2C=C1)C(C)C(=O)O")
        assert desc["hbd"] >= 1

    def test_methanol_hbd(self):
        from api.routes.pharma import _descriptors_from_smiles
        desc = _descriptors_from_smiles("CO")
        assert desc["hbd"] >= 1

    def test_ester_no_false_positive_hbd(self):
        # Methyl acetate: ester oxygen is bonded to a carbon (-O-CH3), no H.
        from api.routes.pharma import _descriptors_from_smiles
        desc = _descriptors_from_smiles("CC(=O)OC")
        assert desc["hbd"] == 0

    def test_ibuprofen_smiles_endpoint_classified_as_acid(self, pharma_client):
        # End-to-end: the real bug was silent misclassification through the
        # full /physicochemistry-smiles pipeline, not just the parser unit.
        payload = {"compounds": ["CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"], "ph_target": 7.4}
        resp = pharma_client.post("/api/v1/pharma/physicochemistry-smiles", json=payload)
        assert resp.status_code == 200
        result = resp.json()["results"][0]
        assert result["ionization_type"] == "ACID"
        assert result["pka_acid"] is not None
        assert 2.0 <= result["pka_acid"] <= 6.5
