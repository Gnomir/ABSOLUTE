# -*- coding: utf-8 -*-
"""
Tests for Pharma Reality Upgrade v3.0
  - _tpsa_estimate()
  - _pains_alert()
  - _reference_comparison()
  - POST /pharma/screen  — PAINS + TPSA + reference_comparison fields
  - POST /pharma/export  — CSV/TSV StreamingResponse
  - GET  /pharma/capabilities  — version 3.0.0

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import pytest
from unittest.mock import patch


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    os.environ["TEST_MODE"] = "true"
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


def _compound(cid="C1", mw=350.0, logp=2.5, hbd=2, hba=4, rotb=5):
    return {
        "id": cid,
        "molecular_weight": mw,
        "logp": logp,
        "hbd": hbd,
        "hba": hba,
        "rotatable_bonds": rotb,
    }


def _screen_body(n=3, threshold=-7.0, include_pains=True, ref=None):
    body = {
        "compounds": [_compound(cid=f"C{i}", mw=300 + i * 10) for i in range(n)],
        "target_protein": "ACE2",
        "binding_threshold_kcal": threshold,
        "include_pains": include_pains,
    }
    if ref is not None:
        body["reference_compound"] = ref
    return body


# ── TestTPSAEstimate ──────────────────────────────────────────────────────────

class TestTPSAEstimate:
    def test_zero_polar_groups(self):
        from api.routes.pharma import _tpsa_estimate
        assert _tpsa_estimate(0, 0) == 0.0

    def test_hbd_only(self):
        from api.routes.pharma import _tpsa_estimate
        # 2 HBD × 20.5 = 41.0
        assert _tpsa_estimate(2, 0) == pytest.approx(41.0, abs=0.1)

    def test_hba_only(self):
        from api.routes.pharma import _tpsa_estimate
        # 4 HBA × 10.2 = 40.8
        assert _tpsa_estimate(0, 4) == pytest.approx(40.8, abs=0.1)

    def test_combined(self):
        from api.routes.pharma import _tpsa_estimate
        # 3×20.5 + 4×10.2 = 61.5 + 40.8 = 102.3
        assert _tpsa_estimate(3, 4) == pytest.approx(102.3, abs=0.1)

    def test_capped_at_300(self):
        from api.routes.pharma import _tpsa_estimate
        # Extreme: 10 HBD + 10 HBA = 205 + 102 = 307 → capped at 300
        result = _tpsa_estimate(10, 10)
        assert result == 300.0

    def test_aspirin_like(self):
        """Aspirin: HBD=1, HBA=4 → TPSA estimate in plausible range."""
        from api.routes.pharma import _tpsa_estimate
        tpsa = _tpsa_estimate(1, 4)
        assert 40 < tpsa < 120   # realistic range

    def test_returns_float(self):
        from api.routes.pharma import _tpsa_estimate
        assert isinstance(_tpsa_estimate(1, 2), float)

    def test_bbb_penetrating_below_90(self):
        """BBB penetration typically requires TPSA < 90 Å²."""
        from api.routes.pharma import _tpsa_estimate
        bbb_ok = _tpsa_estimate(1, 3)   # 20.5 + 30.6 = 51.1
        assert bbb_ok < 90

    def test_non_bbb_above_90(self):
        from api.routes.pharma import _tpsa_estimate
        bbb_fail = _tpsa_estimate(4, 8)  # 82 + 81.6 = 163.6
        assert bbb_fail > 90


# ── TestPAINSAlert ────────────────────────────────────────────────────────────

class TestPAINSAlert:
    def test_none_for_clean_drug_like(self):
        from api.routes.pharma import _pains_alert
        # Clean drug-like: MW=300, logP=2, HBD=2, HBA=4, rotb=5
        result = _pains_alert(300, 2.0, 2, 4, 5)
        assert result["type"] == "NONE"
        assert result["count"] == 0

    def test_colloidal_aggregator(self):
        from api.routes.pharma import _pains_alert
        # MW=500, logP=5.5 → COLLOIDAL_AGGREGATOR
        result = _pains_alert(500, 5.5, 0, 3, 5)
        assert "COLLOIDAL_AGGREGATOR" in result["details"]

    def test_reactive_electrophile(self):
        from api.routes.pharma import _pains_alert
        # MW=300, logP=3.0, HBD=0, HBA=6 → REACTIVE_ELECTROPHILE
        result = _pains_alert(300, 3.0, 0, 6, 5)
        assert "REACTIVE_ELECTROPHILE" in result["details"]

    def test_redox_cycler(self):
        from api.routes.pharma import _pains_alert
        # MW=250, logP=0.5, HBD=4, HBA=5 → REDOX_CYCLER
        result = _pains_alert(250, 0.5, 4, 5, 4)
        assert "REDOX_CYCLER" in result["details"]

    def test_chelator(self):
        from api.routes.pharma import _pains_alert
        # HBD=3, HBA=7, MW=300 → CHELATOR
        result = _pains_alert(300, 1.5, 3, 7, 5)
        assert "CHELATOR" in result["details"]

    def test_promiscuous_binder(self):
        from api.routes.pharma import _pains_alert
        # MW=600, rotb=12, logP=3.5 → PROMISCUOUS_BINDER
        result = _pains_alert(600, 3.5, 1, 4, 12)
        assert "PROMISCUOUS_BINDER" in result["details"]

    def test_type_is_first_alert(self):
        from api.routes.pharma import _pains_alert
        result = _pains_alert(500, 5.5, 0, 3, 5)
        assert result["type"] == result["details"][0]

    def test_multiple_alerts_count(self):
        """MW=430, logP=4.8, HBD=3, HBA=8 → COLLOIDAL_AGGREGATOR + CHELATOR."""
        from api.routes.pharma import _pains_alert
        result = _pains_alert(430, 4.8, 3, 8, 5)
        assert result["count"] >= 2

    def test_note_present_when_flagged(self):
        from api.routes.pharma import _pains_alert
        result = _pains_alert(500, 5.5, 0, 3, 5)
        assert "note" in result

    def test_none_has_no_note(self):
        from api.routes.pharma import _pains_alert
        result = _pains_alert(300, 2.0, 2, 4, 5)
        assert "note" not in result


# ── TestReferenceComparison ───────────────────────────────────────────────────

class TestReferenceComparison:
    def _cmp(self, hit_dg=-10.0, ref_dg=-8.0, ref_name="Imatinib", ref_ic50=500.0):
        from api.routes.pharma import _reference_comparison
        return _reference_comparison(hit_dg, ref_dg, ref_name, ref_ic50)

    def test_superior(self):
        # hit -12 vs ref -8 → much more potent
        r = self._cmp(hit_dg=-12.0, ref_dg=-8.0, ref_ic50=5000.0)
        assert r["comparison"] == "SUPERIOR"
        assert r["relative_potency"] >= 10.0

    def test_better(self):
        # hit -9.5 vs ref -8.0 → hit_ic50 ≈ 127 nM, ref_ic50=500 → rp=3.9
        r = self._cmp(hit_dg=-9.5, ref_dg=-8.0, ref_ic50=500.0)
        assert r["comparison"] in ("BETTER", "SUPERIOR")

    def test_similar(self):
        # hit_dg=-8.1 → IC50 ≈ 1958 nM; ref_ic50=1800 → rp≈0.92 → SIMILAR
        r = self._cmp(hit_dg=-8.1, ref_dg=-8.0, ref_ic50=1800.0)
        assert r["comparison"] == "SIMILAR"

    def test_weaker(self):
        r = self._cmp(hit_dg=-6.5, ref_dg=-8.0, ref_ic50=100.0)
        assert r["comparison"] in ("WEAKER", "MUCH_WEAKER")

    def test_delta_dg_negative_when_hit_better(self):
        # hit -9 better than ref -8 → delta < 0
        r = self._cmp(hit_dg=-9.0, ref_dg=-8.0)
        assert r["delta_binding_kcal"] < 0

    def test_delta_pic50_positive_when_hit_better(self):
        r = self._cmp(hit_dg=-10.0, ref_dg=-8.0)
        assert r["delta_pic50"] > 0

    def test_reference_name_preserved(self):
        r = self._cmp(ref_name="Remdesivir")
        assert r["reference_name"] == "Remdesivir"

    def test_reference_ic50_preserved(self):
        r = self._cmp(ref_ic50=42.7)
        assert r["reference_ic50_nm"] == pytest.approx(42.7, abs=0.01)

    def test_output_keys_present(self):
        r = self._cmp()
        for key in ("reference_name", "reference_ic50_nm", "delta_binding_kcal",
                    "delta_pic50", "relative_potency", "comparison"):
            assert key in r


# ── TestScreenEndpointV3 ──────────────────────────────────────────────────────

class TestScreenEndpointV3:
    @pytest.fixture(autouse=True)
    def _amp(self):
        with patch("api.routes.pharma._amplitude",
                   return_value=(0.95, 0.97, 0.22, "rust_native")):
            yield

    def test_hits_have_tpsa(self, client):
        body = _screen_body(n=5, threshold=-5.0)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        hits = resp.json()["hits"]
        if hits:
            assert "tpsa_estimate_A2" in hits[0]
            assert isinstance(hits[0]["tpsa_estimate_A2"], (int, float))

    def test_hits_have_pains_alert(self, client):
        body = _screen_body(n=5, threshold=-5.0, include_pains=True)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        hits = resp.json()["hits"]
        if hits:
            assert "pains_alert" in hits[0]
            assert "type" in hits[0]["pains_alert"]

    def test_pains_disabled_returns_none(self, client):
        body = _screen_body(n=3, threshold=-5.0, include_pains=False)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        hits = resp.json()["hits"]
        if hits:
            assert hits[0]["pains_alert"]["type"] == "NONE"

    def test_pains_flagged_count_in_response(self, client):
        body = _screen_body(n=5, threshold=-5.0)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        data = resp.json()
        assert "pains_flagged_count" in data
        assert isinstance(data["pains_flagged_count"], int)
        assert data["pains_flagged_count"] >= 0

    def test_reference_comparison_present_when_ref_given(self, client):
        ref = {"name": "Imatinib", "ic50_nm": 500.0, "binding_energy_kcal": -8.5}
        body = _screen_body(n=5, threshold=-5.0, ref=ref)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        hits = resp.json()["hits"]
        if hits:
            assert "reference_comparison" in hits[0]
            rc = hits[0]["reference_comparison"]
            assert rc["reference_name"] == "Imatinib"
            assert rc["comparison"] in (
                "SUPERIOR", "BETTER", "SIMILAR", "WEAKER", "MUCH_WEAKER"
            )

    def test_reference_compound_name_in_response(self, client):
        ref = {"name": "Remdesivir", "ic50_nm": 770.0, "binding_energy_kcal": -9.0}
        body = _screen_body(n=3, threshold=-5.0, ref=ref)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        assert resp.json()["reference_compound_name"] == "Remdesivir"

    def test_no_reference_comparison_without_ref(self, client):
        # 2026-08-25: was `assert "reference_comparison" not in hits[0]` --
        # stale since K-58 (2026-08-22) made ScreenHit a typed Pydantic
        # response_model. hit_entry itself still only sets the key
        # conditionally (api/routes/pharma.py's virtual_screening(), ~line
        # 1122), but FastAPI's response_model validation coerces every
        # hit dict into a ScreenHit instance at the HTTP boundary, and a
        # declared Optional[...] = None field always serializes as
        # `null` in JSON -- it can never be genuinely absent from a typed
        # model's output. This is the correct, intentional contract for a
        # project shipping 30+ typed-language SDKs (a stable schema beats
        # a variably-shaped one for static deserialization) -- matches the
        # sibling test right below, which already asserts `is None`, not
        # absence, for the equivalent top-level field.
        body = _screen_body(n=3, threshold=-5.0)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        hits = resp.json()["hits"]
        if hits:
            assert hits[0]["reference_comparison"] is None

    def test_reference_compound_name_none_without_ref(self, client):
        body = _screen_body(n=3, threshold=-5.0)
        resp = client.post("/api/v1/pharma/screen", json=body)
        assert resp.status_code == 200
        assert resp.json()["reference_compound_name"] is None


# ── TestExportEndpoint ────────────────────────────────────────────────────────

class TestExportEndpoint:
    def _hits(self, n=3):
        return [
            {
                "id": f"C{i}",
                "binding_energy_kcal_mol": round(-8.0 - i * 0.5, 4),
                "ic50_nm": round(100.0 + i * 50, 3),
                "pic50": round(7.0 - i * 0.2, 3),
                "drug_potency_class": "POTENT",
                "qed_score": 0.75,
                "lipinski_compliant": True,
                "drug_size_class": "DRUG_LIKE",
                "oral_bioavailability_class": "CLASS_I_HIGH",
                "selectivity_index": 12.5,
                "herg_risk": "LOW",
                "cyp3a4_risk": "LOW",
                "tpsa_estimate_A2": 75.5,
                "pains_alert": {"type": "NONE", "count": 0, "details": []},
            }
            for i in range(n)
        ]

    def test_csv_status_200(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": self._hits(), "format": "csv"})
        assert resp.status_code == 200

    def test_csv_content_type(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": self._hits(), "format": "csv"})
        assert "text/csv" in resp.headers["content-type"]

    def test_csv_has_header_row(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": self._hits(2), "format": "csv"})
        lines = resp.text.strip().split("\n")
        assert "id" in lines[0]
        assert "ic50_nm" in lines[0]

    def test_csv_row_count(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": self._hits(4), "format": "csv"})
        lines = [ln for ln in resp.text.strip().split("\n") if ln]
        assert len(lines) == 5  # header + 4 data rows

    def test_tsv_format(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": self._hits(2), "format": "tsv"})
        assert resp.status_code == 200
        # TSV uses tab delimiter
        header = resp.text.split("\n")[0]
        assert "\t" in header

    def test_pains_alert_flattened_to_type(self, client):
        hits = self._hits(1)
        hits[0]["pains_alert"] = {
            "type": "COLLOIDAL_AGGREGATOR", "count": 1,
            "details": ["COLLOIDAL_AGGREGATOR"]
        }
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": hits, "format": "csv"})
        assert resp.status_code == 200
        assert "COLLOIDAL_AGGREGATOR" in resp.text

    def test_invalid_format_rejected(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": self._hits(1), "format": "xlsx"})
        assert resp.status_code == 422

    def test_empty_hits_rejected(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": [], "format": "csv"})
        assert resp.status_code == 422

    def test_content_disposition_header(self, client):
        resp = client.post("/api/v1/pharma/export",
                           json={"hits": self._hits(1), "format": "csv",
                                 "filename": "my_screen"})
        cd = resp.headers.get("content-disposition", "")
        assert "my_screen.csv" in cd


# ── TestPharmaCapsV3 ──────────────────────────────────────────────────────────

class TestPharmaCapsV3:
    def test_version_300(self, client):
        resp = client.get("/api/v1/pharma/capabilities")
        assert resp.status_code == 200
        assert resp.json()["version"] == "3.0.0"

    def test_export_endpoint_listed(self, client):
        resp = client.get("/api/v1/pharma/capabilities")
        caps = resp.json()["capabilities"]
        endpoints = [c["endpoint"] for c in caps]
        assert any("export" in e for e in endpoints)

    def test_pains_in_screen_output_metrics(self, client):
        resp = client.get("/api/v1/pharma/capabilities")
        caps = resp.json()["capabilities"]
        screen_cap = next(c for c in caps if "screen" in c["endpoint"])
        metrics_str = " ".join(screen_cap["output_metrics"])
        assert "pains" in metrics_str.lower()
        assert "tpsa" in metrics_str.lower()
