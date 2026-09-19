"""
pytest — AQOE Dotmatics Studies integration tests (22 tests).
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

    def test_aqoe_dotmatics_exists(self):
        assert (ROOT / "aqoe_dotmatics.py").is_file()

    def test_run_dotmatics_py_exists(self):
        assert (ROOT / "run_aqoe_dotmatics.py").is_file()

    def test_readme_exists(self):
        assert (ROOT / "README.md").is_file()


# ── DotmaticsClient ────────────────────────────────────────────────────────────

from aqoe_dotmatics import DotmaticsClient

_ASSAYS = [
    {"id": "AQOE_VS",    "name": "AQOE Virtual Screen"},
    {"id": "EGFR_IC50",  "name": "EGFR IC50 Assay"},
]

_COMPOUNDS_DB = [{"id": "DTX-001", "smiles": "CCO", "name": "ethanol"}]
_RESULTS_DB   = [{"result_id": "RES-001", "compound_id": "DTX-001", "value": 0.91}]


def _dtx_mock(already_registered=False):
    def _fn(method, url, headers, body):
        if "/health" in url:
            return 200, json.dumps({"status": "ok", "version": "3.6.1"})
        if "/assays" in url and method == "GET":
            return 200, json.dumps({"assays": _ASSAYS})
        if "/compounds" in url and method == "GET":
            if already_registered:
                return 200, json.dumps({"compounds": _COMPOUNDS_DB})
            return 200, json.dumps({"compounds": []})
        if "/compounds" in url and method == "POST":
            return 201, json.dumps({"id": "DTX-042", "status": "registered"})
        if "/assay-results" in url and method == "GET":
            return 200, json.dumps({"results": _RESULTS_DB})
        if "/assay-results" in url and method == "POST":
            return 201, json.dumps({"result_id": "RES-099"})
        return 404, json.dumps({"error": "not found"})
    return _fn


class TestDotmaticsClient:
    def test_health_true(self):
        client = DotmaticsClient(http_fn=_dtx_mock())
        assert client.health() is True

    def test_health_false_on_503(self):
        client = DotmaticsClient(http_fn=lambda m, u, h, b: (503, ""))
        assert client.health() is False

    def test_api_key_sent_in_header(self):
        captured = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        DotmaticsClient(api_key="dtx_key_xyz", http_fn=_fn).health()
        assert captured.get("X-API-Key") == "dtx_key_xyz"

    def test_no_api_key_when_empty(self):
        captured = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        DotmaticsClient(api_key="", http_fn=_fn).health()
        assert "X-API-Key" not in captured

    def test_list_assays_returns_list(self):
        client = DotmaticsClient(http_fn=_dtx_mock())
        assays = client.list_assays()
        assert isinstance(assays, list)
        assert assays[0]["id"] == "AQOE_VS"

    def test_search_by_smiles_found(self):
        client = DotmaticsClient(http_fn=_dtx_mock(already_registered=True))
        result = client.search_by_smiles("CCO")
        assert result is not None
        assert result["id"] == "DTX-001"

    def test_search_by_smiles_not_found(self):
        client = DotmaticsClient(http_fn=_dtx_mock(already_registered=False))
        result = client.search_by_smiles("CCO")
        assert result is None

    def test_register_compound_returns_id(self):
        client = DotmaticsClient(http_fn=_dtx_mock())
        dtx_id = client.register_compound("CCO", name="ethanol")
        assert dtx_id == "DTX-042"

    def test_post_assay_result_returns_id(self):
        client = DotmaticsClient(http_fn=_dtx_mock())
        result_id = client.post_assay_result("DTX-042", "AQOE_VS", 0.91)
        assert result_id == "RES-099"

    def test_batch_register_count(self):
        client = DotmaticsClient(http_fn=_dtx_mock(already_registered=False))
        items = [
            {"smiles": "CCO",      "aqoe_score": 0.91},
            {"smiles": "c1ccccc1", "aqoe_score": 0.85},
        ]
        summary = client.batch_register(items)
        assert summary["registered"] == 2
        assert summary["errors"] == 0


# ── Combined pipeline ──────────────────────────────────────────────────────────

from run_aqoe_dotmatics import run_dotmatics_pipeline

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


class TestDotmaticsPipeline:
    def _run(self, tmp_path, aqoe_fn=None, dtx_fn=None):
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        return run_dotmatics_pipeline(
            input_csv=str(csv_file),
            target="EGFR",
            top_hits=3,
            output_csv=str(out_csv),
            _aqoe_http_fn=aqoe_fn or _aqoe_mock_fn(),
            _dotmatics_http_fn=dtx_fn or _dtx_mock(),
        ), out_csv

    def test_no_smiles_col_raises(self, tmp_path):
        bad = tmp_path / "bad.csv"
        bad.write_text("Name,MW\naspirin,180\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="No SMILES column"):
            run_dotmatics_pipeline(
                input_csv=str(bad),
                _aqoe_http_fn=_aqoe_mock_fn(),
                _dotmatics_http_fn=_dtx_mock(),
            )

    def test_aqoe_unreachable_raises(self, tmp_path):
        csv_file = tmp_path / "cands.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        with pytest.raises(RuntimeError, match="unreachable"):
            run_dotmatics_pipeline(
                input_csv=str(csv_file),
                _aqoe_http_fn=lambda m, u, h, b: (503, "down"),
                _dotmatics_http_fn=_dtx_mock(),
            )

    def test_pipeline_writes_output_csv(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        assert out_csv.is_file()

    def test_engine_reaches_aqoe_screen_call(self, tmp_path):
        """K-320 (19.09.2026, партнер): engine= passed to
        run_dotmatics_pipeline() must reach the AQOE pre-screen request
        as X-AQOE-Engine-Mode."""
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn()(method, url, headers, body)

        run_dotmatics_pipeline(
            input_csv=str(csv_file), target="EGFR", top_hits=3,
            output_csv=str(out_csv),
            _aqoe_http_fn=_fn, _dotmatics_http_fn=_dtx_mock(),
            engine="wasm_unlimited",
        )
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_pipeline_csv_has_studies_compound_id(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        with open(out_csv, newline="", encoding="utf-8") as fh:
            header = next(csv.reader(fh))
        assert "studies_compound_id" in header

    def test_pipeline_csv_aqoe_score_uses_candidate_score_value(self, tmp_path):
        # regression for 2026-08-21 fix: aqoe_score was never set at all
        # (hit_entry has "candidate_score", not "aqoe_score" or "score").
        _, out_csv = self._run(tmp_path)
        with open(out_csv, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        assert any(r["aqoe_score"] not in ("", "0", "0.0") for r in rows)
        assert rows[0]["aqoe_score"] == "0.9"

    def test_pipeline_summary_aqoe_hits(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["aqoe_hits"] == 3

    def test_pipeline_summary_dtx_registered(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["dtx_registered"] == 3
        assert summary["dtx_errors"] == 0

    def test_pipeline_no_hits_returns_early(self, tmp_path):
        csv_file = tmp_path / "cands.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        def _no_hits(m, u, h, b):
            if not body_has_content(b):
                return 200, json.dumps({"status": "ok"})
            return 200, json.dumps({"hits": []})
        def body_has_content(b):
            return bool(b)
        summary = run_dotmatics_pipeline(
            input_csv=str(csv_file),
            _aqoe_http_fn=_no_hits,
            _dotmatics_http_fn=_dtx_mock(),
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
