"""
pytest — AQOE StarDrop + ActivityBase integration tests (30 tests).
All tests use injectable http_fn — no live servers required.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Dict, Tuple

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# ── file existence ─────────────────────────────────────────────────────────────

class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert (ROOT / "aqoe_http.py").is_file()

    def test_aqoe_stardrop_exists(self):
        assert (ROOT / "aqoe_stardrop.py").is_file()

    def test_aqoe_activitybase_exists(self):
        assert (ROOT / "aqoe_activitybase.py").is_file()

    def test_run_stardrop_py_exists(self):
        assert (ROOT / "run_aqoe_stardrop.py").is_file()

    def test_readme_exists(self):
        assert (ROOT / "README.md").is_file()


# ── StarDropClient ─────────────────────────────────────────────────────────────

from aqoe_stardrop import StarDropClient, enrich_with_stardrop

_PROFILES = [
    {"id": "oral_drug", "name": "Oral Drug Profile", "parameters": ["logP", "MW", "HBD"]},
    {"id": "cns_pen",   "name": "CNS Penetration",   "parameters": ["logP", "BBB", "PSA"]},
]

_SCORES = [
    {
        "id": "cpd_0", "smiles": "CCO",
        "mpo_score": 0.82, "desirability": "excellent",
        "individual_scores": {"logP": 0.9, "MW": 1.0, "HBD": 0.75},
    },
    {
        "id": "cpd_1", "smiles": "c1ccccc1",
        "mpo_score": 0.55, "desirability": "acceptable",
        "individual_scores": {"logP": 0.5, "MW": 0.9, "HBD": 0.4},
    },
]


def _sd_mock():
    def _fn(method, url, headers, body):
        if "/health" in url:
            return 200, json.dumps({"status": "ok", "version": "7.2.1"})
        if "/profiles/oral_drug" in url:
            return 200, json.dumps(_PROFILES[0])
        if "/profiles" in url and method == "GET" and "/profiles/" not in url:
            return 200, json.dumps({"profiles": _PROFILES})
        if "/scores" in url:
            return 200, json.dumps({"scores": _SCORES})
        return 404, json.dumps({"error": "not found"})
    return _fn


class TestStarDropClient:
    def test_health_true(self):
        client = StarDropClient(http_fn=_sd_mock())
        assert client.health() is True

    def test_health_false_on_503(self):
        def _fn(m, u, h, b): return 503, ""
        client = StarDropClient(http_fn=_fn)
        assert client.health() is False

    def test_api_key_sent_in_header(self):
        captured: Dict = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        StarDropClient(api_key="sd_key_xyz", http_fn=_fn).health()
        assert captured.get("X-API-Key") == "sd_key_xyz"

    def test_no_api_key_header_when_empty(self):
        captured: Dict = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        StarDropClient(api_key="", http_fn=_fn).health()
        assert "X-API-Key" not in captured

    def test_list_profiles_returns_list(self):
        client = StarDropClient(http_fn=_sd_mock())
        profiles = client.list_profiles()
        assert isinstance(profiles, list)
        assert profiles[0]["id"] == "oral_drug"

    def test_get_profile_returns_dict(self):
        client = StarDropClient(http_fn=_sd_mock())
        profile = client.get_profile("oral_drug")
        assert profile["id"] == "oral_drug"
        assert "parameters" in profile

    def test_score_compounds_count_matches_input(self):
        client = StarDropClient(http_fn=_sd_mock())
        scored = client.score_compounds(["CCO", "c1ccccc1"], "oral_drug")
        assert len(scored) == 2

    def test_score_compounds_has_mpo_score(self):
        client = StarDropClient(http_fn=_sd_mock())
        scored = client.score_compounds(["CCO"], "oral_drug")
        assert "mpo_score" in scored[0]
        assert 0.0 <= scored[0]["mpo_score"] <= 1.0

    def test_score_compounds_has_individual_scores(self):
        client = StarDropClient(http_fn=_sd_mock())
        scored = client.score_compounds(["CCO", "c1ccccc1"], "oral_drug")
        assert isinstance(scored[0].get("individual_scores"), dict)

    def test_score_compounds_empty_returns_empty(self):
        client = StarDropClient(http_fn=_sd_mock())
        assert client.score_compounds([], "oral_drug") == []


# ── enrich_with_stardrop ───────────────────────────────────────────────────────

_HITS = [
    {"id": "cpd_0", "smiles": "CCO",        "aqoe_score": 0.91, "rank": 1},
    {"id": "cpd_1", "smiles": "c1ccccc1",   "aqoe_score": 0.85, "rank": 2},
]


class TestEnrichWithStarDrop:
    def test_enrich_adds_mpo_score(self):
        enriched = enrich_with_stardrop(_HITS, "oral_drug", http_fn=_sd_mock())
        assert all("stardrop_mpo_score" in h for h in enriched)

    def test_enrich_adds_desirability(self):
        enriched = enrich_with_stardrop(_HITS, "oral_drug", http_fn=_sd_mock())
        assert enriched[0]["stardrop_desirability"] in (
            "excellent", "good", "acceptable", "poor"
        )

    def test_enrich_preserves_aqoe_score(self):
        enriched = enrich_with_stardrop(_HITS, "oral_drug", http_fn=_sd_mock())
        aqoe_scores = {h["id"]: h["aqoe_score"] for h in enriched}
        assert aqoe_scores["cpd_0"] == 0.91

    def test_enrich_empty_returns_empty(self):
        enriched = enrich_with_stardrop([], "oral_drug", http_fn=_sd_mock())
        assert enriched == []

    def test_enrich_sorted_by_mpo_desc(self):
        enriched = enrich_with_stardrop(_HITS, "oral_drug", http_fn=_sd_mock())
        scores = [h["stardrop_mpo_score"] for h in enriched]
        assert scores == sorted(scores, reverse=True)


# ── ActivityBaseClient ─────────────────────────────────────────────────────────

from aqoe_activitybase import ActivityBaseClient

_AB_TOKEN = "ab_token_xyz"


def _ab_mock(already_registered=False):
    token_issued = [False]
    def _fn(method, url, headers, body):
        if "/auth/login" in url:
            token_issued[0] = True
            return 200, json.dumps({"token": _AB_TOKEN, "session_id": "sess_001"})
        if "/health" in url:
            return 200, json.dumps({"status": "ok"})
        if "/compounds" in url and method == "GET":
            if already_registered:
                return 200, json.dumps({"compounds": [{"id": "AB-001", "smiles": "CCO"}]})
            return 200, json.dumps({"compounds": []})
        if "/compounds" in url and method == "POST":
            return 201, json.dumps({"id": "AB-042", "status": "registered"})
        if "/assay-results" in url and method == "GET":
            return 200, json.dumps({"results": [{"result_id": "RES-001", "value": 0.91}]})
        if "/assay-results" in url and method == "POST":
            return 201, json.dumps({"result_id": "RES-099"})
        return 404, json.dumps({"error": "not found"})
    return _fn


class TestActivityBaseClient:
    def test_health_true(self):
        client = ActivityBaseClient(http_fn=_ab_mock())
        assert client.health() is True

    def test_health_false_on_503(self):
        def _fn(m, u, h, b): return 503, ""
        client = ActivityBaseClient(http_fn=_fn)
        assert client.health() is False

    def test_auth_token_lazy_initialized(self):
        client = ActivityBaseClient(username="u", password="p", http_fn=_ab_mock())
        assert client._token is None
        client._ensure_auth()
        assert client._token == _AB_TOKEN

    def test_search_by_smiles_found(self):
        client = ActivityBaseClient(http_fn=_ab_mock(already_registered=True))
        result = client.search_by_smiles("CCO")
        assert result is not None
        assert result["id"] == "AB-001"

    def test_search_by_smiles_not_found(self):
        client = ActivityBaseClient(http_fn=_ab_mock(already_registered=False))
        result = client.search_by_smiles("CCO")
        assert result is None

    def test_register_compound_returns_id(self):
        client = ActivityBaseClient(http_fn=_ab_mock())
        ab_id = client.register_compound("CCO", name="ethanol")
        assert ab_id == "AB-042"

    def test_post_assay_result_returns_id(self):
        client = ActivityBaseClient(http_fn=_ab_mock())
        result_id = client.post_assay_result("AB-042", "EGFR_IC50", 0.025, "uM")
        assert result_id == "RES-099"

    def test_batch_register_results_registered_count(self):
        client = ActivityBaseClient(http_fn=_ab_mock(already_registered=False))
        items = [
            {"smiles": "CCO", "aqoe_score": 0.91},
            {"smiles": "c1ccccc1", "aqoe_score": 0.85},
        ]
        summary = client.batch_register_results(items)
        assert summary["registered"] == 2
        assert summary["errors"] == 0


# ── Combined pipeline ──────────────────────────────────────────────────────────

from run_aqoe_stardrop import run_stardrop_pipeline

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


class TestCombinedPipeline:
    def _run(self, tmp_path, aqoe_fn=None, sd_fn=None, ab_fn=None):
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        return run_stardrop_pipeline(
            input_csv=str(csv_file),
            target="EGFR",
            top_hits=3,
            profile_id="oral_drug",
            output_csv=str(out_csv),
            _aqoe_http_fn=aqoe_fn or _aqoe_mock_fn(),
            _stardrop_http_fn=sd_fn or _sd_mock(),
            _ab_http_fn=ab_fn or _ab_mock(),
        ), out_csv

    def test_no_smiles_col_raises(self, tmp_path):
        bad = tmp_path / "bad.csv"
        bad.write_text("Name,MW\naspirin,180\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="No SMILES column"):
            run_stardrop_pipeline(
                input_csv=str(bad),
                _aqoe_http_fn=_aqoe_mock_fn(),
                _stardrop_http_fn=_sd_mock(),
                _ab_http_fn=_ab_mock(),
            )

    def test_aqoe_unreachable_raises(self, tmp_path):
        csv_file = tmp_path / "cands.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        def _bad(m, u, h, b): return 503, "down"
        with pytest.raises(RuntimeError, match="unreachable"):
            run_stardrop_pipeline(
                input_csv=str(csv_file),
                _aqoe_http_fn=_bad,
                _stardrop_http_fn=_sd_mock(),
                _ab_http_fn=_ab_mock(),
            )

    def test_pipeline_writes_output_csv(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        assert out_csv.is_file()

    def test_engine_reaches_aqoe_screen_call(self, tmp_path):
        """K-320 (19.09.2026, партнер): engine= passed to
        run_stardrop_pipeline() must reach the AQOE pre-screen request
        (not the StarDrop/ActivityBase calls) as X-AQOE-Engine-Mode."""
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn()(method, url, headers, body)

        run_stardrop_pipeline(
            input_csv=str(csv_file), target="EGFR", top_hits=3,
            profile_id="oral_drug", output_csv=str(out_csv),
            _aqoe_http_fn=_fn, _stardrop_http_fn=_sd_mock(), _ab_http_fn=_ab_mock(),
            engine="wasm_unlimited",
        )
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_pipeline_csv_has_mpo_score_column(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        with open(out_csv, newline="", encoding="utf-8") as fh:
            header = next(csv.reader(fh))
        assert "stardrop_mpo_score" in header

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

    def test_pipeline_summary_ab_registered(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["ab_registered"] == 3
        assert summary["ab_errors"] == 0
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
