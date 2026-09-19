"""
Tests for AQOE → ChemDraw Direct → Dotmatics pipeline.

All tests use injectable http_fn — no live servers required.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from typing import Dict, Tuple
from unittest.mock import patch

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

FIXTURE_CSV = os.path.join(ROOT, "tests", "fixtures", "test_compounds.csv")


# ── helpers ────────────────────────────────────────────────────────────────────

def _http_ok(payload: dict):
    body = json.dumps(payload)
    def _fn(method, url, headers, body_in) -> Tuple[int, str]:
        return 200, body
    return _fn


def _http_status(status: int, payload: dict = None):
    body = json.dumps(payload or {})
    def _fn(method, url, headers, body_in) -> Tuple[int, str]:
        return status, body
    return _fn


def _chemdraw_http(smiles="CC"):
    """Simulate ChemDraw Direct responses per endpoint."""
    def _fn(method, url, headers, body_in) -> Tuple[int, str]:
        if "/convert" in url:
            return 200, json.dumps({"output": smiles})
        if "/inchi" in url:
            return 200, json.dumps({
                "inchi": "InChI=1S/C2H6/c1-2/h1-2H3",
                "inchikey": "OTMSDBZUPAUEDD-UHFFFAOYSA-N",
            })
        if "/properties" in url:
            return 200, json.dumps({
                "mw": 30.07, "exact_mass": 30.047, "mf": "C2H6",
                "hbd": 0, "hba": 0, "tpsa": 0.0, "rotbonds": 0,
            })
        if "/image" in url:
            return 200, json.dumps({"image": "base64encodedpng=="})
        return 404, json.dumps({"error": "unknown endpoint"})
    return _fn


def _dotmatics_http(token="dt-tok-abc"):
    """Simulate Dotmatics Browser/Register responses per endpoint."""
    reg_counter = {"n": 0}

    def _fn(method, url, headers, body_in) -> Tuple[int, str]:
        if "/browser/auth/login" in url:
            return 200, json.dumps({"token": token})
        if "/browser/api/v1/search" in url:
            return 200, json.dumps([
                {"id": "CPD-001", "smiles": "CC", "registration_number": "REG-001"}
            ])
        if "/browser/api/v1/compounds/" in url and method == "GET":
            cid = url.split("/")[-1]
            return 200, json.dumps({"id": cid, "smiles": "CC", "name": "test"})
        if "/register/api/v1/compounds" in url and method == "POST":
            reg_counter["n"] += 1
            n = reg_counter["n"]
            return 201, json.dumps({
                "id": f"CPD-{n:03d}",
                "registration_number": f"REG-{n:03d}",
            })
        return 404, json.dumps({"error": "not found"})
    return _fn


# ── 1. File existence ──────────────────────────────────────────────────────────

class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert os.path.exists(os.path.join(ROOT, "aqoe_http.py"))

    def test_aqoe_chemdraw_exists(self):
        assert os.path.exists(os.path.join(ROOT, "aqoe_chemdraw.py"))

    def test_aqoe_dotmatics_exists(self):
        assert os.path.exists(os.path.join(ROOT, "aqoe_dotmatics.py"))

    def test_run_cdot_pipeline_exists(self):
        assert os.path.exists(os.path.join(ROOT, "run_aqoe_cdot.py"))

    def test_readme_exists(self):
        assert os.path.exists(os.path.join(ROOT, "README.md"))

    def test_fixture_csv_exists(self):
        assert os.path.exists(FIXTURE_CSV)


# ── 2. AQOE HTTP client ────────────────────────────────────────────────────────

class TestAqoeHttp:
    def setup_method(self):
        from aqoe_http import AqoeHttpClient
        self.AqoeHttpClient = AqoeHttpClient

    def test_health_true(self):
        client = self.AqoeHttpClient(http_fn=_http_status(200))
        assert client.health() is True

    def test_health_false(self):
        client = self.AqoeHttpClient(http_fn=_http_status(0))
        assert client.health() is False

    def test_screen_returns_list(self):
        hits = [{"smiles": "CC", "score": 0.91}]
        client = self.AqoeHttpClient(
            http_fn=_http_ok({"hits": hits})
        )
        result = client.screen(["CC"], target="EGFR")
        assert isinstance(result, list)
        assert result[0]["score"] == 0.91

    def test_bearer_auth_for_aqoe_key(self):
        sent = {}
        def _cap(method, url, headers, body):
            sent.update(headers)
            return 200, json.dumps({"hits": []})
        client = self.AqoeHttpClient(api_key="aqoe_live_testkey", http_fn=_cap)
        client.screen(["CC"])
        assert "Bearer" in sent.get("Authorization", "")

    def test_license_key_header(self):
        sent = {}
        def _cap(method, url, headers, body):
            sent.update(headers)
            return 200, json.dumps({"hits": []})
        client = self.AqoeHttpClient(api_key="other_key_123", http_fn=_cap)
        client.screen(["CC"])
        assert sent.get("X-License-Key") == "other_key_123"

    def test_engine_header_set_when_provided(self):
        """K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode header
        K-319 wired into aqoe-cli/mcp_server."""
        sent = {}
        def _cap(method, url, headers, body):
            sent.update(headers)
            return 200, json.dumps({"hits": []})
        client = self.AqoeHttpClient(api_key="k", http_fn=_cap, engine="wasm_unlimited")
        client.screen(["CC"])
        assert sent.get("X-AQOE-Engine-Mode") == "wasm_unlimited"

    def test_engine_header_absent_by_default(self):
        sent = {}
        def _cap(method, url, headers, body):
            sent.update(headers)
            return 200, json.dumps({"hits": []})
        client = self.AqoeHttpClient(api_key="k", http_fn=_cap)
        client.screen(["CC"])
        assert "X-AQOE-Engine-Mode" not in sent

    def test_screen_error_raises(self):
        client = self.AqoeHttpClient(http_fn=_http_status(500, {"error": "server error"}))
        with pytest.raises(RuntimeError):
            client.screen(["CC"])


# ── 3. ChemDrawClient ──────────────────────────────────────────────────────────

class TestChemDrawClient:
    def setup_method(self):
        from aqoe_chemdraw import ChemDrawClient
        self.ChemDrawClient = ChemDrawClient

    def test_canonicalize_smiles_returns_string(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http("C(C)"))
        result = client.canonicalize_smiles("CC")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_canonicalize_calls_convert_endpoint(self):
        urls = []
        def _cap(method, url, headers, body):
            urls.append(url)
            return 200, json.dumps({"output": "CC"})
        client = self.ChemDrawClient(http_fn=_cap)
        client.canonicalize_smiles("CC")
        assert any("/convert" in u for u in urls)

    def test_smiles_to_inchi_returns_dict(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http())
        result = client.smiles_to_inchi("CC")
        assert "inchi" in result
        assert "inchikey" in result

    def test_inchikey_format(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http())
        result = client.smiles_to_inchi("CC")
        key = result["inchikey"]
        parts = key.split("-")
        assert len(parts) == 3

    def test_calculate_properties_returns_mw(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http())
        props = client.calculate_properties("CC")
        assert "mw" in props
        assert float(props["mw"]) > 0

    def test_calculate_properties_has_mf(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http())
        props = client.calculate_properties("CC")
        assert "mf" in props

    def test_calculate_properties_has_exact_mass(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http())
        props = client.calculate_properties("CC")
        assert "exact_mass" in props

    def test_convert_returns_string(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http())
        result = client.convert("CC", "smiles", "smiles")
        assert isinstance(result, str)

    def test_generate_image_returns_string(self):
        client = self.ChemDrawClient(http_fn=_chemdraw_http())
        result = client.generate_image("CC", fmt="png")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_api_key_sets_cdd_token_header(self):
        sent = {}
        def _cap(method, url, headers, body):
            sent.update(headers)
            return 200, json.dumps({"output": "CC"})
        client = self.ChemDrawClient(api_key="my-cloud-key", http_fn=_cap)
        client.canonicalize_smiles("CC")
        assert sent.get("X-CDD-Token") == "my-cloud-key"

    def test_no_api_key_no_cdd_token(self):
        sent = {}
        def _cap(method, url, headers, body):
            sent.update(headers)
            return 200, json.dumps({"output": "CC"})
        client = self.ChemDrawClient(api_key="", http_fn=_cap)
        client.canonicalize_smiles("CC")
        assert "X-CDD-Token" not in sent

    def test_error_raises_value_error(self):
        client = self.ChemDrawClient(http_fn=_http_status(400, {"error": "bad smiles"}))
        with pytest.raises(ValueError):
            client.canonicalize_smiles("invalid%%%")


# ── 4. enrich_with_chemdraw ────────────────────────────────────────────────────

class TestEnrichWithChemDraw:
    def setup_method(self):
        from aqoe_chemdraw import enrich_with_chemdraw
        self.enrich = enrich_with_chemdraw

    def test_returns_list(self):
        cpds = [{"smiles": "CC", "name": "ethane"}]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert isinstance(result, list)
        assert len(result) == 1

    def test_adds_inchikey_column(self):
        cpds = [{"smiles": "CC", "name": "ethane"}]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert "inchikey" in result[0]
        assert result[0]["inchikey"] != ""

    def test_adds_inchi_column(self):
        cpds = [{"smiles": "CC", "name": "ethane"}]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert "inchi" in result[0]
        assert result[0]["inchi"].startswith("InChI=")

    def test_adds_cd_mw_column(self):
        cpds = [{"smiles": "CC", "name": "ethane"}]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert "cd_mw" in result[0]
        assert result[0]["cd_mw"] != ""

    def test_adds_canonical_smiles(self):
        cpds = [{"smiles": "CC", "name": "ethane"}]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert "canonical_smiles" in result[0]

    def test_preserves_original_fields(self):
        cpds = [{"smiles": "CC", "name": "ethane", "ic50_um": 0.5}]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert result[0]["ic50_um"] == 0.5
        assert result[0]["name"] == "ethane"

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            self.enrich([], base_url="http://cd", http_fn=_chemdraw_http())

    def test_no_smiles_skipped(self):
        cpds = [{"name": "empty", "smiles": ""}]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert result[0]["inchikey"] == ""

    def test_error_isolation_continues(self):
        fail_count = {"n": 0}
        def _partial(method, url, headers, body):
            if fail_count["n"] == 0 and "/inchi" in url:
                fail_count["n"] += 1
                return 500, json.dumps({"error": "bad"})
            return _chemdraw_http()(method, url, headers, body)

        cpds = [
            {"smiles": "INVALIDXXX", "name": "bad"},
            {"smiles": "CC", "name": "good"},
        ]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_partial)
        assert len(result) == 2

    def test_logs_progress(self):
        logs = []
        cpds = [{"smiles": "CC", "name": "e"}]
        self.enrich(cpds, base_url="http://cd",
                    http_fn=_chemdraw_http(), log_fn=logs.append)
        assert any("chemdraw" in m.lower() or "enriched" in m.lower() for m in logs)

    def test_multiple_compounds(self):
        cpds = [
            {"smiles": "CC", "name": "ethane"},
            {"smiles": "CCC", "name": "propane"},
        ]
        result = self.enrich(cpds, base_url="http://cd", http_fn=_chemdraw_http())
        assert len(result) == 2
        for r in result:
            assert "inchikey" in r


# ── 5. DotmaticsClient ────────────────────────────────────────────────────────

class TestDotmaticsClient:
    def setup_method(self):
        from aqoe_dotmatics import DotmaticsClient
        self.DotmaticsClient = DotmaticsClient

    def test_authenticate_returns_token(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_dotmatics_http("mytoken"))
        tok = client.authenticate()
        assert tok == "mytoken"

    def test_authenticate_stores_token(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_dotmatics_http("stored-tok"))
        client.authenticate()
        assert client._token == "stored-tok"

    def test_authenticate_401_raises(self):
        client = self.DotmaticsClient("http://dt", "user", "wrong",
                                      http_fn=_http_status(401))
        with pytest.raises(ValueError):
            client.authenticate()

    def test_auth_headers_include_xdt_token(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_dotmatics_http("tok123"))
        hdrs = client._auth_headers()
        assert hdrs.get("X-DT-Token") == "tok123"

    def test_search_by_smiles_returns_list(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_dotmatics_http())
        client._token = "preset"
        result = client.search_by_smiles("CC")
        assert isinstance(result, list)

    def test_get_compound_returns_dict(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_dotmatics_http())
        client._token = "preset"
        result = client.get_compound("CPD-001")
        assert isinstance(result, dict)
        assert "id" in result

    def test_get_compound_404_raises(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_http_status(404))
        client._token = "preset"
        with pytest.raises(ValueError):
            client.get_compound("NOTEXIST")

    def test_register_compound_returns_reg_number(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_dotmatics_http())
        client._token = "preset"
        result = client.register_compound("CC", "ethane")
        assert "registration_number" in result or "id" in result

    def test_batch_register_returns_list(self):
        client = self.DotmaticsClient("http://dt", "user", "pass",
                                      http_fn=_dotmatics_http())
        client._token = "preset"
        cpds = [{"smiles": "CC", "name": "e"}, {"smiles": "CCC", "name": "p"}]
        results = client.batch_register(cpds)
        assert len(results) == 2

    def test_batch_register_error_isolation(self):
        fail_once = {"done": False}
        def _partial(method, url, headers, body):
            if not fail_once["done"] and "/register/" in url:
                fail_once["done"] = True
                return 400, json.dumps({"error": "bad smiles"})
            return _dotmatics_http()(method, url, headers, body)

        client = self.DotmaticsClient("http://dt", "user", "pass", http_fn=_partial)
        client._token = "preset"
        cpds = [{"smiles": "INVALID", "name": "bad"}, {"smiles": "CC", "name": "ok"}]
        results = client.batch_register(cpds)
        assert len(results) == 2
        errors = [r for r in results if "error" in r]
        ok = [r for r in results if "error" not in r]
        assert len(errors) == 1
        assert len(ok) == 1

    def test_register_compound_properties_sent(self):
        bodies = []
        def _cap(method, url, headers, body):
            bodies.append(body)
            return _dotmatics_http()(method, url, headers, body)
        client = self.DotmaticsClient("http://dt", "user", "pass", http_fn=_cap)
        client._token = "preset"
        client.register_compound("CC", "ethane", {"aqoe_score": 0.95})
        reg_bodies = [b for b in bodies if "register" in b or "aqoe_score" in b]
        assert any("aqoe_score" in b for b in bodies)


# ── 6. run_dotmatics ──────────────────────────────────────────────────────────

class TestRunDotmatics:
    def setup_method(self):
        from aqoe_dotmatics import run_dotmatics
        self.run_dotmatics = run_dotmatics

    def test_returns_tuple(self):
        cpds = [{"smiles": "CC", "name": "e", "aqoe_score": 0.9}]
        count, regs = self.run_dotmatics(cpds, base_url="http://dt",
                                          username="u", password="p",
                                          http_fn=_dotmatics_http())
        assert isinstance(count, int)
        assert isinstance(regs, list)

    def test_registered_count(self):
        cpds = [
            {"smiles": "CC", "name": "e", "aqoe_score": 0.9},
            {"smiles": "CCC", "name": "p", "aqoe_score": 0.8},
        ]
        count, _ = self.run_dotmatics(cpds, base_url="http://dt",
                                       username="u", password="p",
                                       http_fn=_dotmatics_http())
        assert count == 2

    def test_no_smiles_raises(self):
        cpds = [{"name": "empty", "smiles": ""}]
        with pytest.raises(ValueError):
            self.run_dotmatics(cpds, base_url="http://dt",
                               username="u", password="p",
                               http_fn=_dotmatics_http())

    def test_registration_numbers_returned(self):
        cpds = [{"smiles": "CC", "name": "e", "aqoe_score": 0.9}]
        _, regs = self.run_dotmatics(cpds, base_url="http://dt",
                                      username="u", password="p",
                                      http_fn=_dotmatics_http())
        assert len(regs) >= 1

    def test_logs_progress(self):
        logs = []
        cpds = [{"smiles": "CC", "name": "e"}]
        self.run_dotmatics(cpds, base_url="http://dt", username="u", password="p",
                           http_fn=_dotmatics_http(), log_fn=logs.append)
        assert any("dotmatics" in m.lower() or "register" in m.lower() for m in logs)

    def test_skips_empty_smiles(self):
        cpds = [
            {"smiles": "", "name": "empty"},
            {"smiles": "CC", "name": "good"},
        ]
        count, _ = self.run_dotmatics(cpds, base_url="http://dt",
                                       username="u", password="p",
                                       http_fn=_dotmatics_http())
        assert count == 1


# ── 7. Combined pipeline & structure ─────────────────────────────────────────

class TestCombinedPipeline:
    def test_run_aqoe_cdot_importable(self):
        import run_aqoe_cdot
        assert hasattr(run_aqoe_cdot, "run_cdot_pipeline")

    def test_run_cdot_pipeline_returns_dict(self, tmp_path):
        from run_aqoe_cdot import run_cdot_pipeline

        csv_path = tmp_path / "hits.csv"
        csv_path.write_text(
            "smiles,name\nCC,ethane\nCCC,propane\n",
            encoding="utf-8",
        )

        aqoe_hits = [
            {"smiles": "CC", "candidate_score": 0.95},
            {"smiles": "CCC", "candidate_score": 0.88},
        ]

        def _aqoe_http(method, url, headers, body):
            if "/health" in url:
                return 200, ""
            if "/screen" in url:
                return 200, json.dumps({"hits": aqoe_hits})
            return 404, ""

        summary = run_cdot_pipeline(
            input_csv=str(csv_path),
            target="EGFR",
            top_hits=10,
            aqoe_url="http://aqoe",
            aqoe_key="aqoe_test_xxx",
            cd_url="http://cd",
            cd_key="",
            dt_url="http://dt",
            dt_username="u",
            dt_password="p",
            _aqoe_http_fn=_aqoe_http,
            _cd_http_fn=_chemdraw_http(),
            _dt_http_fn=_dotmatics_http(),
        )
        assert isinstance(summary, dict)

    def test_run_cdot_pipeline_aqoe_score_uses_candidate_score_value(self, tmp_path):
        # regression for 2026-08-21 fix: hit_entry has no "score" field,
        # only "candidate_score" -- aqoe_score must not silently be 0.0.
        from run_aqoe_cdot import _aqoe_screen

        compounds = [{"smiles": "CC", "name": "ethane"}, {"smiles": "CCC", "name": "propane"}]
        aqoe_hits = [
            {"smiles": "CC", "candidate_score": 0.95},
            {"smiles": "CCC", "candidate_score": 0.30},
        ]

        def _aqoe_http(method, url, headers, body):
            if "/health" in url:
                return 200, ""
            return 200, json.dumps({"hits": aqoe_hits})

        result = _aqoe_screen(compounds, "EGFR", 10, "http://aqoe", "aqoe_test_xxx",
                              http_fn=_aqoe_http)
        assert result[0]["smiles"] == "CC"
        assert result[0]["aqoe_score"] == 0.95
        assert result[0]["aqoe_rank"] == 1

    def test_run_cdot_pipeline_has_input_compounds_key(self, tmp_path):
        from run_aqoe_cdot import run_cdot_pipeline

        csv_path = tmp_path / "hits.csv"
        csv_path.write_text("smiles,name\nCC,ethane\n", encoding="utf-8")

        def _aqoe_http(method, url, headers, body):
            if "/health" in url:
                return 200, ""
            return 200, json.dumps({"hits": [{"smiles": "CC", "candidate_score": 0.91}]})

        summary = run_cdot_pipeline(
            input_csv=str(csv_path),
            target="EGFR",
            top_hits=5,
            aqoe_url="http://aqoe",
            aqoe_key="aqoe_test_xxx",
            cd_url="http://cd",
            cd_key="",
            dt_url="http://dt",
            dt_username="u",
            dt_password="p",
            _aqoe_http_fn=_aqoe_http,
            _cd_http_fn=_chemdraw_http(),
            _dt_http_fn=_dotmatics_http(),
        )
        assert "input_compounds" in summary

    def test_run_cdot_pipeline_has_aqoe_hits_key(self, tmp_path):
        from run_aqoe_cdot import run_cdot_pipeline

        csv_path = tmp_path / "hits.csv"
        csv_path.write_text("smiles,name\nCC,ethane\n", encoding="utf-8")

        def _aqoe_http(method, url, headers, body):
            if "/health" in url:
                return 200, ""
            return 200, json.dumps({"hits": [{"smiles": "CC", "candidate_score": 0.91}]})

        summary = run_cdot_pipeline(
            input_csv=str(csv_path),
            target="EGFR",
            top_hits=5,
            aqoe_url="http://aqoe",
            aqoe_key="aqoe_test_xxx",
            cd_url="http://cd",
            cd_key="",
            dt_url="http://dt",
            dt_username="u",
            dt_password="p",
            _aqoe_http_fn=_aqoe_http,
            _cd_http_fn=_chemdraw_http(),
            _dt_http_fn=_dotmatics_http(),
        )
        assert "aqoe_hits" in summary

    def test_chemdraw_enriched_count_in_summary(self, tmp_path):
        from run_aqoe_cdot import run_cdot_pipeline

        csv_path = tmp_path / "hits.csv"
        csv_path.write_text("smiles,name\nCC,ethane\n", encoding="utf-8")

        def _aqoe_http(method, url, headers, body):
            if "/health" in url:
                return 200, ""
            return 200, json.dumps({"hits": [{"smiles": "CC", "candidate_score": 0.91}]})

        summary = run_cdot_pipeline(
            input_csv=str(csv_path),
            target="EGFR",
            top_hits=5,
            aqoe_url="http://aqoe",
            aqoe_key="aqoe_test_xxx",
            cd_url="http://cd",
            cd_key="",
            dt_url="http://dt",
            dt_username="u",
            dt_password="p",
            _aqoe_http_fn=_aqoe_http,
            _cd_http_fn=_chemdraw_http(),
            _dt_http_fn=_dotmatics_http(),
        )
        assert "chemdraw_enriched" in summary

    def test_dotmatics_registered_in_summary(self, tmp_path):
        from run_aqoe_cdot import run_cdot_pipeline

        csv_path = tmp_path / "hits.csv"
        csv_path.write_text("smiles,name\nCC,ethane\n", encoding="utf-8")

        def _aqoe_http(method, url, headers, body):
            if "/health" in url:
                return 200, ""
            return 200, json.dumps({"hits": [{"smiles": "CC", "candidate_score": 0.91}]})

        summary = run_cdot_pipeline(
            input_csv=str(csv_path),
            target="EGFR",
            top_hits=5,
            aqoe_url="http://aqoe",
            aqoe_key="aqoe_test_xxx",
            cd_url="http://cd",
            cd_key="",
            dt_url="http://dt",
            dt_username="u",
            dt_password="p",
            _aqoe_http_fn=_aqoe_http,
            _cd_http_fn=_chemdraw_http(),
            _dt_http_fn=_dotmatics_http(),
        )
        assert "dotmatics_registered" in summary

    def test_aqoe_chemdraw_imports(self):
        import aqoe_chemdraw
        assert hasattr(aqoe_chemdraw, "ChemDrawClient")
        assert hasattr(aqoe_chemdraw, "enrich_with_chemdraw")

    def test_aqoe_dotmatics_imports(self):
        import aqoe_dotmatics
        assert hasattr(aqoe_dotmatics, "DotmaticsClient")
        assert hasattr(aqoe_dotmatics, "run_dotmatics")

    def test_batch_register_in_dotmatics(self):
        import aqoe_dotmatics
        client = aqoe_dotmatics.DotmaticsClient("http://dt", "u", "p",
                                                 http_fn=_dotmatics_http())
        assert hasattr(client, "batch_register")

    def test_enrich_fn_injectable_http(self):
        from aqoe_chemdraw import enrich_with_chemdraw
        import inspect
        sig = inspect.signature(enrich_with_chemdraw)
        assert "http_fn" in sig.parameters

    def test_run_dotmatics_injectable_http(self):
        from aqoe_dotmatics import run_dotmatics
        import inspect
        sig = inspect.signature(run_dotmatics)
        assert "http_fn" in sig.parameters

    def test_readme_has_quickstart(self):
        readme_path = os.path.join(ROOT, "README.md")
        content = open(readme_path, encoding="utf-8").read()
        assert "Quick" in content or "quick" in content or "python" in content.lower()

    def test_readme_has_chemdraw_section(self):
        readme_path = os.path.join(ROOT, "README.md")
        content = open(readme_path, encoding="utf-8").read()
        assert "ChemDraw" in content or "chemdraw" in content.lower()

    def test_readme_has_dotmatics_section(self):
        readme_path = os.path.join(ROOT, "README.md")
        content = open(readme_path, encoding="utf-8").read()
        assert "Dotmatics" in content or "dotmatics" in content.lower()
def test_screen_hits_the_real_pharma_endpoint():
    """Regression test (2026-08-04): this client previously posted to
    /api/v1/screen with field "target", neither of which exists on the real
    server (the real route is POST /api/v1/pharma/screen-smiles, expecting
    "target_protein") -- every real call 404d, masked because no test ever
    inspected which URL/payload was actually sent, only the mocked response.
    """
    import json as _json
    from aqoe_http import AqoeHttpClient

    captured = {}

    def _spy(method, url, headers, body):
        captured["url"] = url
        captured["body"] = _json.loads(body) if body else {}
        return 200, _json.dumps({"hits": []})

    client = AqoeHttpClient("http://localhost:8000", "test-key", http_fn=_spy)
    client.screen(["CCO"], target="EGFR", top_hits=5)

    assert captured["url"].endswith("/pharma/screen-smiles"), captured["url"]
    assert captured["body"]["target_protein"] == "EGFR"
