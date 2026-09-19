"""
pytest — AQOE Genedata Screener integration tests (22 tests).
All tests use injectable http_fn — no live servers required.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# ── file existence ─────────────────────────────────────────────────────────────

class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert (ROOT / "aqoe_http.py").is_file()

    def test_aqoe_genedata_exists(self):
        assert (ROOT / "aqoe_genedata.py").is_file()

    def test_run_genedata_py_exists(self):
        assert (ROOT / "run_aqoe_genedata.py").is_file()

    def test_readme_exists(self):
        assert (ROOT / "README.md").is_file()


# ── GenedataClient ─────────────────────────────────────────────────────────────

from aqoe_genedata import GenedataClient

_EXPERIMENTS = [
    {"experiment_id": "EXP-001", "name": "EGFR Screen Q1", "target": "EGFR"},
    {"experiment_id": "EXP-002", "name": "CDK2 Screen Q1", "target": "CDK2"},
]

_DR_CURVE = {
    "compound_id": "CPD-001",
    "ic50": 0.025,
    "hill_slope": 1.2,
    "r_squared": 0.98,
    "concentrations": [0.001, 0.01, 0.1, 1.0, 10.0],
    "responses": [2.1, 12.4, 48.3, 82.7, 96.1],
}


def _gd_mock():
    def _fn(method, url, headers, body):
        if "/health" in url:
            return 200, json.dumps({"status": "ok", "version": "17.2"})
        if "/experiments" in url and method == "GET" and "/experiments/" not in url:
            return 200, json.dumps({"experiments": _EXPERIMENTS})
        if "/experiments" in url and method == "POST" and "/compounds" not in url:
            return 201, json.dumps({"experiment_id": "EXP-042"})
        if "/compounds" in url and method == "POST":
            b = json.loads(body)
            count = len(b.get("compounds", []))
            return 201, json.dumps({"uploaded": count, "failed": 0})
        if "/results" in url and method == "GET":
            return 200, json.dumps({"results": [
                {"result_id": "R-001", "compound_id": "CPD-001", "inhibition": 82.7},
                {"result_id": "R-002", "compound_id": "CPD-002", "inhibition": 55.1},
            ]})
        if "/dose-response" in url and method == "GET":
            return 200, json.dumps(_DR_CURVE)
        return 404, json.dumps({"error": "not found"})
    return _fn


class TestGenedataClient:
    def test_health_true(self):
        client = GenedataClient(http_fn=_gd_mock())
        assert client.health() is True

    def test_health_false_on_503(self):
        client = GenedataClient(http_fn=lambda m, u, h, b: (503, ""))
        assert client.health() is False

    def test_api_key_sent_in_header(self):
        captured = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        GenedataClient(api_key="gd_key_xyz", http_fn=_fn).health()
        assert captured.get("X-API-Key") == "gd_key_xyz"

    def test_no_api_key_when_empty(self):
        captured = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        GenedataClient(api_key="", http_fn=_fn).health()
        assert "X-API-Key" not in captured

    def test_list_experiments_returns_list(self):
        client = GenedataClient(http_fn=_gd_mock())
        exps = client.list_experiments()
        assert isinstance(exps, list)
        assert exps[0]["experiment_id"] == "EXP-001"

    def test_create_experiment_returns_id(self):
        client = GenedataClient(http_fn=_gd_mock())
        exp_id = client.create_experiment("Test Screen", target="EGFR")
        assert exp_id == "EXP-042"

    def test_upload_compounds_returns_dict(self):
        client = GenedataClient(http_fn=_gd_mock())
        result = client.upload_compounds(
            "EXP-042",
            [{"smiles": "CCO", "name": "ethanol", "aqoe_score": 0.91}],
        )
        assert isinstance(result, dict)
        assert result.get("uploaded") == 1

    def test_get_results_returns_list(self):
        client = GenedataClient(http_fn=_gd_mock())
        results = client.get_results("EXP-042")
        assert isinstance(results, list)
        assert len(results) == 2

    def test_get_dose_response_returns_dict(self):
        client = GenedataClient(http_fn=_gd_mock())
        dr = client.get_dose_response("EXP-042", "CPD-001")
        assert isinstance(dr, dict)
        assert "ic50" in dr

    def test_batch_upload_experiment_id(self):
        client = GenedataClient(http_fn=_gd_mock())
        hits = [
            {"smiles": "CCO", "aqoe_score": 0.91},
            {"smiles": "c1ccccc1", "aqoe_score": 0.85},
        ]
        summary = client.batch_upload(hits, experiment_name="Test", target="EGFR")
        assert summary["experiment_id"] == "EXP-042"

    def test_batch_upload_count(self):
        client = GenedataClient(http_fn=_gd_mock())
        hits = [
            {"smiles": "CCO",      "aqoe_score": 0.91},
            {"smiles": "c1ccccc1", "aqoe_score": 0.85},
            {"smiles": "CC(=O)O",  "aqoe_score": 0.79},
        ]
        summary = client.batch_upload(hits, experiment_name="Test", target="EGFR")
        assert summary["uploaded"] == 3
        assert summary["errors"] == 0


# ── Combined pipeline ──────────────────────────────────────────────────────────

from run_aqoe_genedata import run_genedata_pipeline

_CSV_ROWS = [
    "SMILES,Name,MW",
    "CCO,ethanol,46.07",
    "c1ccccc1,benzene,78.11",
    "CC(=O)O,acetic_acid,60.05",
    "NC1=CC=CC=C1,aniline,93.13",
    "OC1=CC=CC=C1,phenol,94.11",
]


def _aqoe_mock_fn():
    def _fn(method, url, headers, body):
        if not body:
            return 200, json.dumps({"status": "ok"})
        b = json.loads(body)
        smiles = b.get("compounds", [])
        hits = [
            {"smiles": smi, "candidate_score": 0.9 - i * 0.05, "rank": i + 1}
            for i, smi in enumerate(smiles[:3])
        ]
        return 200, json.dumps({"hits": hits})
    return _fn


class TestGenedataPipeline:
    def _run(self, tmp_path, aqoe_fn=None, gd_fn=None):
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        return run_genedata_pipeline(
            input_csv=str(csv_file),
            target="EGFR",
            top_hits=3,
            output_csv=str(out_csv),
            _aqoe_http_fn=aqoe_fn or _aqoe_mock_fn(),
            _genedata_http_fn=gd_fn or _gd_mock(),
        ), out_csv

    def test_no_smiles_col_raises(self, tmp_path):
        bad = tmp_path / "bad.csv"
        bad.write_text("Name,MW\naspirin,180\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="No SMILES column"):
            run_genedata_pipeline(
                input_csv=str(bad),
                _aqoe_http_fn=_aqoe_mock_fn(),
                _genedata_http_fn=_gd_mock(),
            )

    def test_aqoe_unreachable_raises(self, tmp_path):
        csv_file = tmp_path / "cands.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        with pytest.raises(RuntimeError, match="unreachable"):
            run_genedata_pipeline(
                input_csv=str(csv_file),
                _aqoe_http_fn=lambda m, u, h, b: (503, "down"),
                _genedata_http_fn=_gd_mock(),
            )

    def test_pipeline_writes_output_csv(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        assert out_csv.is_file()

    def test_engine_reaches_aqoe_screen_call(self, tmp_path):
        """K-320 (19.09.2026, партнер): engine= passed to
        run_genedata_pipeline() must reach the AQOE pre-screen request
        as X-AQOE-Engine-Mode."""
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn()(method, url, headers, body)

        run_genedata_pipeline(
            input_csv=str(csv_file), target="EGFR", top_hits=3,
            output_csv=str(out_csv),
            _aqoe_http_fn=_fn, _genedata_http_fn=_gd_mock(),
            engine="wasm_unlimited",
        )
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_pipeline_csv_has_experiment_id_col(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        with open(out_csv, newline="", encoding="utf-8") as fh:
            header = next(csv.reader(fh))
        assert "screener_experiment_id" in header

    def test_pipeline_csv_aqoe_score_uses_candidate_score_value(self, tmp_path):
        # regression for 2026-08-21 fix: hit_entry has no "score" field,
        # only "candidate_score" -- aqoe_score was previously always blank.
        _, out_csv = self._run(tmp_path)
        with open(out_csv, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        assert any(r["aqoe_score"] not in ("", "0", "0.0") for r in rows)
        assert rows[0]["aqoe_score"] == "0.9"

    def test_pipeline_summary_aqoe_hits(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["aqoe_hits"] == 3

    def test_pipeline_summary_uploaded(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["uploaded"] == 3
        assert summary["errors"] == 0

    def test_pipeline_no_hits_returns_early(self, tmp_path):
        csv_file = tmp_path / "cands.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        def _no_hits(m, u, h, b):
            if not b:
                return 200, json.dumps({"status": "ok"})
            return 200, json.dumps({"hits": []})
        summary = run_genedata_pipeline(
            input_csv=str(csv_file),
            _aqoe_http_fn=_no_hits,
            _genedata_http_fn=_gd_mock(),
        )
        assert summary.get("aqoe_hits", 0) == 0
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
