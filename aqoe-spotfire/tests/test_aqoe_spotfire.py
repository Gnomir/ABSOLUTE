"""
pytest — AQOE Spotfire + JMP integration tests (50 tests).
All tests use injectable http_fn — no live AQOE server, Spotfire, or JMP required.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pytest

ROOT     = Path(__file__).parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(ROOT))

# ── file existence ─────────────────────────────────────────────────────────────

class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert (ROOT / "aqoe_http.py").is_file()

    def test_aqoe_spotfire_exists(self):
        assert (ROOT / "aqoe_spotfire.py").is_file()

    def test_aqoe_jmp_exists(self):
        assert (ROOT / "aqoe_jmp.py").is_file()

    def test_aqoe_jmp_jsl_exists(self):
        assert (ROOT / "aqoe_jmp.jsl").is_file()

    def test_readme_exists(self):
        assert (ROOT / "README.md").is_file()


# ── aqoe_http ──────────────────────────────────────────────────────────────────

from aqoe_http import AqoeHttpClient, VERSION, API_V1


class TestAqoeHttp:
    def _mock(self, status, body):
        def _fn(m, u, h, b): return status, json.dumps(body) if isinstance(body, dict) else str(body)
        return _fn

    def test_version_nonempty(self):
        assert VERSION

    def test_api_v1_prefix(self):
        assert API_V1 == "/api/v1"

    def test_health_true(self):
        assert AqoeHttpClient(http_fn=self._mock(200, {"status": "ok"})).health() is True

    def test_health_false(self):
        assert AqoeHttpClient(http_fn=self._mock(503, {})).health() is False

    def test_bearer_auth(self):
        captured: Dict = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="aqoe_live_test", http_fn=_fn).screen(["C"])
        assert captured.get("Authorization", "").startswith("Bearer ")

    def test_license_key_auth(self):
        captured: Dict = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="STARTER-001", http_fn=_fn).screen(["C"])
        assert "X-License-Key" in captured

    def test_engine_header_set_when_provided(self):
        """K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode header
        K-319 wired into aqoe-cli/mcp_server."""
        captured: Dict = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="k", http_fn=_fn, engine="wasm_unlimited").screen(["C"])
        assert captured.get("X-AQOE-Engine-Mode") == "wasm_unlimited"

    def test_engine_header_absent_by_default(self):
        captured: Dict = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="k", http_fn=_fn).screen(["C"])
        assert "X-AQOE-Engine-Mode" not in captured


# ── Spotfire client ────────────────────────────────────────────────────────────

from aqoe_spotfire import SpotfireClient, run_spotfire

_ANALYSIS_ID = "ANALYSIS-001"
_TOKEN       = "sf_token_abc123"

_SAMPLE_CPDS = [
    {"smiles": "CC1=CC2=C(NC(=O)C3=CC=CC=C3)N=CN=C2C=C1", "name": "cpd1"},
    {"smiles": "C1=CN=CN=C1NC2=NC=NC3=CC(=CC(=C23)OCC4CCCO4)OCC5CCCO5", "name": "cpd2"},
    {"smiles": "CC(C)(C)C1=CC2=C(C=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl", "name": "cpd3"},
]


def _sf_mock(
    analysis_id: str = _ANALYSIS_ID,
    token: str = _TOKEN,
    rows_written: int = 3,
):
    def _fn(method, url, headers, body):
        if "/oauth/token" in url:
            return 200, json.dumps({"access_token": token, "token_type": "bearer"})
        if f"/analyses/{analysis_id}" in url and method == "GET" and "data" not in url:
            return 200, json.dumps({"id": analysis_id, "name": "EGFR Campaign"})
        if "/analyses/MISSING" in url and method == "GET":
            return 404, json.dumps({"error": "not found"})
        if url.endswith("/analyses") and method == "GET":
            return 200, json.dumps([{"id": analysis_id}])
        if "/data/tables" in url and method == "PUT":
            return 200, json.dumps({"rows_written": rows_written})
        if "/data/tables" in url and method == "POST":
            req = json.loads(body) if body else {}
            return 201, json.dumps({"tableName": req.get("tableName", "new_table")})
        if "/data/tables/" in url and method == "GET":
            return 200, json.dumps([{"Name": "cpd1"}, {"Name": "cpd2"}])
        return 404, "not found"
    return _fn


def _aqoe_mock():
    def _fn(method, url, headers, body):
        if not body:
            return 200, json.dumps({"status": "ok"})
        b = json.loads(body)
        compounds = b.get("compounds", [])
        hits = [{"smiles": s, "candidate_score": 0.9 - i * 0.05, "rank": i + 1}
                for i, s in enumerate(compounds)]
        return 200, json.dumps({"hits": hits})
    return _fn


class TestSpotfireClient:
    def test_authenticate_returns_token(self):
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_sf_mock())
        token = client.authenticate()
        assert token == _TOKEN

    def test_list_analyses_returns_list(self):
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_sf_mock())
        analyses = client.list_analyses()
        assert isinstance(analyses, list)

    def test_get_analysis_success(self):
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_sf_mock())
        a = client.get_analysis(_ANALYSIS_ID)
        assert a["id"] == _ANALYSIS_ID

    def test_get_analysis_not_found_raises(self):
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_sf_mock())
        with pytest.raises(ValueError, match="not found"):
            client.get_analysis("MISSING")

    def test_get_data_table_returns_rows(self):
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_sf_mock())
        rows = client.get_data_table(_ANALYSIS_ID, "AQOE_Results")
        assert isinstance(rows, list)

    def test_update_data_table_returns_count(self):
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_sf_mock())
        n = client.update_data_table(_ANALYSIS_ID, "AQOE_Results",
                                     [{"SMILES": "CCO", "AQOE_Score": 0.9}])
        assert n == 3

    def test_create_data_table_returns_name(self):
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_sf_mock())
        name = client.create_data_table(_ANALYSIS_ID, "new_table",
                                        ["SMILES", "AQOE_Score"], [])
        assert name == "new_table"

    def test_spotfire_bearer_auth(self):
        captured: Dict = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"analyses": []})
        client = SpotfireClient("http://sf", "user", "pass", http_fn=_fn)
        client._token = "already_set"
        client.list_analyses()
        assert captured.get("Authorization", "").startswith("Bearer ")

    def test_auth_wrong_credentials_raises(self):
        def _fn(method, url, headers, body):
            if "/oauth/token" in url:
                return 401, "unauthorized"
            return 200, "{}"
        client = SpotfireClient("http://sf", "bad", "wrong", http_fn=_fn)
        with pytest.raises(ValueError, match="authentication failed"):
            client.authenticate()

    def test_update_data_table_error_raises(self):
        def _fn(method, url, headers, body):
            if "/oauth/token" in url:
                return 200, json.dumps({"access_token": "tok"})
            return 500, "internal error"
        client = SpotfireClient("http://sf", "u", "p", http_fn=_fn)
        with pytest.raises(RuntimeError):
            client.update_data_table(_ANALYSIS_ID, "t", [{"a": 1}])


class TestRunSpotfire:
    def test_run_spotfire_returns_tuple(self):
        result = run_spotfire(
            _SAMPLE_CPDS, _ANALYSIS_ID,
            sf_http_fn=_sf_mock(), aqoe_http_fn=_aqoe_mock(),
        )
        assert isinstance(result, tuple) and len(result) == 2

    def test_run_spotfire_rows_written(self):
        written, _ = run_spotfire(
            _SAMPLE_CPDS, _ANALYSIS_ID,
            sf_http_fn=_sf_mock(rows_written=3), aqoe_http_fn=_aqoe_mock(),
        )
        assert written == 3

    def test_run_spotfire_table_name_default(self):
        _, tname = run_spotfire(
            _SAMPLE_CPDS, _ANALYSIS_ID,
            sf_http_fn=_sf_mock(), aqoe_http_fn=_aqoe_mock(),
        )
        assert tname == "AQOE_Results"

    def test_run_spotfire_custom_table_name(self):
        _, tname = run_spotfire(
            _SAMPLE_CPDS, _ANALYSIS_ID, table_name="MyTable",
            sf_http_fn=_sf_mock(), aqoe_http_fn=_aqoe_mock(),
        )
        assert tname == "MyTable"

    def test_run_spotfire_no_smiles_raises(self):
        with pytest.raises(ValueError, match="No valid"):
            run_spotfire(
                [{"smiles": "", "name": "bad"}], _ANALYSIS_ID,
                sf_http_fn=_sf_mock(), aqoe_http_fn=_aqoe_mock(),
            )

    def test_run_spotfire_aqoe_score_in_payload(self):
        payloads = []
        def _sf_fn(method, url, headers, body):
            if body:
                payloads.append(body)
            return _sf_mock()(method, url, headers, body)
        run_spotfire(_SAMPLE_CPDS, _ANALYSIS_ID,
                     sf_http_fn=_sf_fn, aqoe_http_fn=_aqoe_mock())
        assert any("AQOE_Score" in p for p in payloads)

    def test_run_spotfire_aqoe_score_uses_candidate_score_value(self):
        # regression for 2026-08-21 fix: hit_entry has no "score" field,
        # only "candidate_score" -- AQOE_Score must carry the real value,
        # not the 0.0 fallback.
        payloads = []
        def _sf_fn(method, url, headers, body):
            if body:
                payloads.append(body)
            return _sf_mock()(method, url, headers, body)
        run_spotfire(_SAMPLE_CPDS, _ANALYSIS_ID,
                     sf_http_fn=_sf_fn, aqoe_http_fn=_aqoe_mock())
        table_payload = next(p for p in payloads if "AQOE_Score" in p)
        rows = json.loads(table_payload)["rows"]
        assert any(r["AQOE_Score"] != 0.0 for r in rows)

    def test_run_spotfire_logs_analysis_verified(self):
        logs = []
        run_spotfire(_SAMPLE_CPDS, _ANALYSIS_ID,
                     sf_http_fn=_sf_mock(), aqoe_http_fn=_aqoe_mock(),
                     log_fn=logs.append)
        assert any("verified" in l for l in logs)

    def test_run_spotfire_logs_aqoe_hits(self):
        logs = []
        run_spotfire(_SAMPLE_CPDS, _ANALYSIS_ID,
                     sf_http_fn=_sf_mock(), aqoe_http_fn=_aqoe_mock(),
                     log_fn=logs.append)
        assert any("AQOE" in l and "hit" in l for l in logs)


# ── JMP bridge ─────────────────────────────────────────────────────────────────

from aqoe_jmp import enrich_jmp_csv, _find_smiles_col


class TestJmpBridge:
    def _mock_screen(self):
        def _fn(method, url, headers, body):
            if not body:
                return 200, json.dumps({"status": "ok"})
            b = json.loads(body)
            compounds = b.get("compounds", [])
            hits = [{"smiles": s, "candidate_score": 0.85 - i * 0.03, "rank": i + 1}
                    for i, s in enumerate(compounds) if s.strip()]
            return 200, json.dumps({"hits": hits})
        return _fn

    def test_find_smiles_col_uppercase(self):
        assert _find_smiles_col(["Name", "SMILES", "MW"]) == "SMILES"

    def test_find_smiles_col_lowercase(self):
        assert _find_smiles_col(["smiles", "Name"]) == "smiles"

    def test_find_smiles_col_structure(self):
        assert _find_smiles_col(["Structure", "Name"]) == "Structure"

    def test_find_smiles_col_not_found(self):
        assert _find_smiles_col(["Name", "MW", "IC50"]) is None

    def test_find_smiles_col_partial_match(self):
        assert _find_smiles_col(["canonical_smiles", "Name"]) == "canonical_smiles"

    def test_enrich_writes_output(self, tmp_path):
        in_csv = FIXTURES / "test_compounds.csv"
        out_csv = tmp_path / "enriched.csv"
        enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())
        assert out_csv.is_file()

    def test_enrich_adds_aqoe_score_col(self, tmp_path):
        in_csv = FIXTURES / "test_compounds.csv"
        out_csv = tmp_path / "enriched.csv"
        enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())
        with open(out_csv, newline="") as f:
            header = next(csv.reader(f))
        assert "AQOE_Score" in header

    def test_enrich_adds_aqoe_rank_col(self, tmp_path):
        in_csv = FIXTURES / "test_compounds.csv"
        out_csv = tmp_path / "enriched.csv"
        enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())
        with open(out_csv, newline="") as f:
            header = next(csv.reader(f))
        assert "AQOE_Rank" in header

    def test_enrich_aqoe_score_uses_candidate_score_value(self, tmp_path):
        # regression for 2026-08-21 fix: hit_entry has no "score" field,
        # only "candidate_score" -- AQOE_Score must not be blank/0.0.
        in_csv = FIXTURES / "test_compounds.csv"
        out_csv = tmp_path / "enriched.csv"
        enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())
        with open(out_csv, newline="") as f:
            rows = list(csv.DictReader(f))
        assert any(r["AQOE_Score"] not in ("", "0", "0.0") for r in rows)

    def test_enrich_preserves_original_cols(self, tmp_path):
        in_csv = FIXTURES / "test_compounds.csv"
        out_csv = tmp_path / "enriched.csv"
        enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())
        with open(out_csv, newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert "MW" in rows[0]
        assert "IC50_uM" in rows[0]
        assert rows[0]["MW"] == "180.16"

    def test_enrich_returns_tuple(self, tmp_path):
        in_csv = FIXTURES / "test_compounds.csv"
        out_csv = tmp_path / "enriched.csv"
        result = enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())
        assert isinstance(result, tuple) and len(result) == 2

    def test_enrich_total_rows_matches_input(self, tmp_path):
        in_csv = FIXTURES / "test_compounds.csv"
        out_csv = tmp_path / "enriched.csv"
        total, _ = enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())
        assert total == 10

    def test_enrich_no_smiles_col_raises(self, tmp_path):
        in_csv = tmp_path / "bad.csv"
        in_csv.write_text("Name,MW\naspirin,180\n")
        out_csv = tmp_path / "out.csv"
        with pytest.raises(RuntimeError, match="No SMILES column"):
            enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())

    def test_enrich_empty_file_raises(self, tmp_path):
        in_csv = tmp_path / "empty.csv"
        in_csv.write_text("SMILES,Name\n")
        out_csv = tmp_path / "out.csv"
        with pytest.raises(ValueError, match="empty"):
            enrich_jmp_csv(str(in_csv), str(out_csv), http_fn=self._mock_screen())

    def test_jsl_has_http_request_call(self):
        content = (ROOT / "aqoe_jmp.jsl").read_text(encoding="utf-8")
        assert "HTTP Request" in content

    def test_jsl_has_screen_endpoint(self):
        # regression for 2026-08-21 fix: "/api/v1/screen" doesn't exist on
        # the real API (404) -- real path is "/api/v1/pharma/screen-smiles"
        # (api/routes/pharma.py).
        content = (ROOT / "aqoe_jmp.jsl").read_text(encoding="utf-8")
        assert "/api/v1/pharma/screen-smiles" in content
        assert 'aqoe_base_url, "/api/v1/screen")' not in content

    def test_jsl_handles_aqoe_score_column(self):
        content = (ROOT / "aqoe_jmp.jsl").read_text(encoding="utf-8")
        assert "AQOE_Score" in content

    def test_jsl_reads_candidate_score_field(self):
        # regression for 2026-08-21 fix: hit_entry has no "score" field,
        # only "candidate_score".
        content = (ROOT / "aqoe_jmp.jsl").read_text(encoding="utf-8")
        assert '["candidate_score"]' in content

    def test_jsl_sends_target_protein_field(self):
        # regression for 2026-08-21 fix: ScreenSmilesRequest has no
        # "target" field, only "target_protein" -- the old body silently
        # dropped the target and always screened against "unknown".
        content = (ROOT / "aqoe_jmp.jsl").read_text(encoding="utf-8")
        assert '\\"target_protein\\"' in content


# ── analytics pipeline structure ───────────────────────────────────────────────

class TestAnalyticsPipelineStructure:
    def _read(self, name: str) -> str:
        return (ROOT / name).read_text(encoding="utf-8")

    def test_pipeline_has_run_analytics_pipeline(self):
        assert "run_analytics_pipeline" in self._read("run_aqoe_analytics.py")

    def test_pipeline_imports_spotfire(self):
        assert "aqoe_spotfire" in self._read("run_aqoe_analytics.py")

    def test_pipeline_imports_jmp(self):
        assert "aqoe_jmp" in self._read("run_aqoe_analytics.py")

    def test_spotfire_has_update_data_table(self):
        assert "update_data_table" in self._read("aqoe_spotfire.py")

    def test_spotfire_has_authenticate(self):
        assert "authenticate" in self._read("aqoe_spotfire.py")

    def test_spotfire_injectable_http(self):
        assert "http_fn" in self._read("aqoe_spotfire.py")

    def test_jmp_injectable_http(self):
        assert "http_fn" in self._read("aqoe_jmp.py")

    def test_jmp_has_enrich_jmp_csv(self):
        assert "enrich_jmp_csv" in self._read("aqoe_jmp.py")

    def test_readme_has_spotfire_section(self):
        readme = self._read("README.md")
        assert "Spotfire" in readme

    def test_readme_has_jmp_section(self):
        readme = self._read("README.md")
        assert "JMP" in readme

    def test_readme_has_quickstart(self):
        readme = self._read("README.md")
        assert "Quick Start" in readme or "quick-start" in readme.lower()

    def test_spotfire_oauth2_grant_type(self):
        assert "grant_type" in self._read("aqoe_spotfire.py")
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
