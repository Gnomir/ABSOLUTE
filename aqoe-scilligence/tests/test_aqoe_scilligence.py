"""Tests for AQOE → Scilligence ELN adapter (no live servers)."""
import csv
import json
import os
import sys
import tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ── helpers ──────────────────────────────────────────────────────────────────

_SMILES = ["CCO", "c1ccccc1", "CC(=O)O"]


def _aqoe_mock_fn(method, url, headers, body):
    if not body:
        return 200, json.dumps({"status": "ok"})
    compounds = json.loads(body).get("compounds", [])
    top = json.loads(body).get("top_hits", 2)
    # real /pharma/screen-smiles hit_entry shape (api/routes/pharma.py) --
    # a dict with "candidate_score", never a bare SMILES string.
    hits = [{"smiles": s, "candidate_score": round(0.95 - i * 0.05, 4)}
            for i, s in enumerate(compounds[:top])]
    return 200, json.dumps({"hits": hits})


def _sc_mock_fn(method, url, headers, body):
    if "/health" in url:
        return 200, json.dumps({"status": "ok"})
    if "/notebooks" in url and method == "GET":
        return 200, json.dumps({"notebooks": [{"id": "NB-1", "name": "Virtual Screen"}]})
    if "/compounds/search" in url:
        return 200, json.dumps({"results": []})
    if "/compounds" in url and method == "POST":
        return 201, json.dumps({"compound_id": "SC-001"})
    if "/entries" in url and method == "POST":
        return 201, json.dumps({"entry_id": "ENTRY-001"})
    if "/results" in url and method == "POST":
        return 201, json.dumps({"result_id": "RES-001"})
    return 200, json.dumps({})


def _make_csv(path, rows=None):
    if rows is None:
        rows = [{"SMILES": s, "Name": f"cpd_{i}"} for i, s in enumerate(_SMILES)]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


# ── file existence ────────────────────────────────────────────────────────────

class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "aqoe_http.py"))

    def test_aqoe_scilligence_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "aqoe_scilligence.py"))

    def test_run_py_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "run_aqoe_scilligence.py"))

    def test_readme_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "README.md"))


# ── ScilligenceClient ─────────────────────────────────────────────────────────

class TestScilligenceClient:
    def _client(self, fn=None):
        from aqoe_scilligence import ScilligenceClient
        return ScilligenceClient(base_url="http://sc:8200", api_key="key", http_fn=fn or _sc_mock_fn)

    def test_health_true(self):
        assert self._client().health() is True

    def test_health_false(self):
        from aqoe_scilligence import ScilligenceClient
        c = ScilligenceClient(base_url="http://x", api_key="k", http_fn=lambda m, u, h, b: (503, ""))
        assert c.health() is False

    def test_api_key_in_header(self):
        captured = {}
        def fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        self._client(fn).health()
        assert captured.get("X-API-Key") == "key"

    def test_no_key_no_header(self):
        from aqoe_scilligence import ScilligenceClient
        captured = {}
        def fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        ScilligenceClient(base_url="http://x", api_key="", http_fn=fn).health()
        assert "X-API-Key" not in captured

    def test_list_notebooks(self):
        notebooks = self._client().list_notebooks()
        assert isinstance(notebooks, list)
        assert len(notebooks) >= 1

    def test_search_not_found(self):
        result = self._client().search_compound("CCO")
        assert result is None

    def test_search_found(self):
        from aqoe_scilligence import ScilligenceClient
        def fn(m, u, h, b):
            if "/search" in u:
                return 200, json.dumps({"results": [{"compound_id": "SC-X"}]})
            return 200, json.dumps({"status": "ok"})
        c = ScilligenceClient(base_url="http://x", api_key="k", http_fn=fn)
        result = c.search_compound("CCO")
        assert result["compound_id"] == "SC-X"

    def test_register_returns_id(self):
        cid = self._client().register_compound("CCO", "ethanol")
        assert cid == "SC-001"

    def test_create_eln_entry_returns_id(self):
        eid = self._client().create_eln_entry("NB-1", "Test entry", "SC-001")
        assert eid == "ENTRY-001"

    def test_post_assay_result_returns_id(self):
        rid = self._client().post_assay_result("ENTRY-001", "AQOE_Virtual_Screen", 0.91)
        assert rid == "RES-001"

    def test_batch_register_counts(self):
        hits = [{"smiles": s, "name": f"c{i}", "aqoe_score": 0.9} for i, s in enumerate(_SMILES)]
        result = self._client().batch_register(hits)
        assert result["registered"] == 3
        assert result["errors"] == 0

    def test_batch_register_has_compound_ids(self):
        hits = [{"smiles": "CCO", "name": "eth", "aqoe_score": 0.9}]
        result = self._client().batch_register(hits)
        assert len(result["compound_ids"]) == 1


# ── pipeline ──────────────────────────────────────────────────────────────────

class TestScilligencePipeline:
    def test_no_smiles_raises(self):
        from run_aqoe_scilligence import run_scilligence_pipeline
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("Name\nethanol\n")
            path = f.name
        try:
            with pytest.raises(RuntimeError, match="No SMILES"):
                run_scilligence_pipeline(path, _aqoe_http_fn=_aqoe_mock_fn, _scilligence_http_fn=_sc_mock_fn)
        finally:
            os.unlink(path)

    def test_unreachable_aqoe_raises(self):
        from run_aqoe_scilligence import run_scilligence_pipeline
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("SMILES\nCCO\n")
            path = f.name
        try:
            with pytest.raises(RuntimeError, match="unreachable"):
                run_scilligence_pipeline(path, _aqoe_http_fn=lambda m, u, h, b: (503, ""), _scilligence_http_fn=_sc_mock_fn)
        finally:
            os.unlink(path)

    def test_writes_csv(self):
        from run_aqoe_scilligence import run_scilligence_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_scilligence_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _scilligence_http_fn=_sc_mock_fn)
            assert os.path.exists(out)

    def test_engine_reaches_aqoe_screen_call(self):
        """K-320 (19.09.2026, партнер): engine= passed to
        run_scilligence_pipeline() must reach the AQOE pre-screen
        request as X-AQOE-Engine-Mode."""
        from run_aqoe_scilligence import run_scilligence_pipeline
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn(method, url, headers, body)

        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_scilligence_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_fn,
                                     _scilligence_http_fn=_sc_mock_fn, engine="wasm_unlimited")
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_csv_has_compound_id(self):
        from run_aqoe_scilligence import run_scilligence_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_scilligence_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _scilligence_http_fn=_sc_mock_fn)
            with open(out, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            assert "scilligence_compound_id" in rows[0]

    def test_csv_aqoe_score_reflects_real_candidate_score(self):
        # regression for 2026-08-21 fix: aqoe_score was a fabricated
        # placeholder (0.95, 0.94, ...) unrelated to any real API data --
        # must now come from the real per-hit "candidate_score" field.
        from run_aqoe_scilligence import run_scilligence_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_scilligence_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _scilligence_http_fn=_sc_mock_fn)
            with open(out, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        assert rows[0]["aqoe_score"] == "0.95"
        assert rows[1]["aqoe_score"] == "0.9"

    def test_summary_aqoe_hits(self):
        from run_aqoe_scilligence import run_scilligence_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_scilligence_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _scilligence_http_fn=_sc_mock_fn)
        assert result["aqoe_hits"] == 2

    def test_summary_registered(self):
        from run_aqoe_scilligence import run_scilligence_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_scilligence_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _scilligence_http_fn=_sc_mock_fn)
        assert result["scilligence_registered"] >= 0

    def test_no_hits_returns_early(self):
        from run_aqoe_scilligence import run_scilligence_pipeline
        def empty_aqoe(m, u, h, b):
            if not b:
                return 200, json.dumps({"status": "ok"})
            return 200, json.dumps({"hits": []})
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_scilligence_pipeline(inp, top_hits=0, output_csv=out, _aqoe_http_fn=empty_aqoe, _scilligence_http_fn=_sc_mock_fn)
        assert result["aqoe_hits"] == 0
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
