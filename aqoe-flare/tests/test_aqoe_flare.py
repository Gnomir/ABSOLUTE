"""Tests for AQOE → Cresset Flare adapter (no live servers)."""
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


def _flare_mock_fn(method, url, headers, body):
    if "/health" in url:
        return 200, json.dumps({"status": "ok"})
    if "/projects" in url and method == "GET":
        return 200, json.dumps({"projects": [{"id": "P1", "name": "AQOE_Screen"}]})
    if "/projects/load" in url:
        return 200, json.dumps({"project_id": "PROJ-001"})
    if "/ligands" in url and method == "POST":
        body_data = json.loads(body) if body else {}
        ligands = body_data.get("ligands", [])
        ids = [f"LIG-{i+1:03d}" for i in range(len(ligands))]
        return 201, json.dumps({"added": len(ligands), "ligand_ids": ids})
    if "/docking/run" in url:
        return 202, json.dumps({"job_id": "JOB-001"})
    if "/docking/results" in url:
        return 200, json.dumps({"results": [{"ligand_id": "LIG-001", "docking_score": -8.5}]})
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

    def test_aqoe_flare_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "aqoe_flare.py"))

    def test_run_py_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "run_aqoe_flare.py"))

    def test_readme_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "README.md"))


# ── FlareClient ───────────────────────────────────────────────────────────────

class TestFlareClient:
    def _client(self, fn=None):
        from aqoe_flare import FlareClient
        return FlareClient(base_url="http://flare:8300", api_key="key", http_fn=fn or _flare_mock_fn)

    def test_health_true(self):
        assert self._client().health() is True

    def test_health_false(self):
        from aqoe_flare import FlareClient
        c = FlareClient(base_url="http://x", api_key="k", http_fn=lambda m, u, h, b: (503, ""))
        assert c.health() is False

    def test_api_key_in_header(self):
        captured = {}
        def fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        self._client(fn).health()
        assert captured.get("X-API-Key") == "key"

    def test_no_key_no_header(self):
        from aqoe_flare import FlareClient
        captured = {}
        def fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        FlareClient(base_url="http://x", api_key="", http_fn=fn).health()
        assert "X-API-Key" not in captured

    def test_list_projects(self):
        projects = self._client().list_projects()
        assert isinstance(projects, list)
        assert len(projects) >= 1

    def test_load_project_returns_id(self):
        pid = self._client().load_project("AQOE_Screen")
        assert pid == "PROJ-001"

    def test_add_ligands_count(self):
        result = self._client().add_ligands("PROJ-001", _SMILES, ["eth", "benz", "aa"])
        assert result["added"] == 3
        assert len(result["ligand_ids"]) == 3

    def test_add_ligands_auto_names(self):
        result = self._client().add_ligands("PROJ-001", ["CCO"])
        assert result["added"] == 1

    def test_run_docking_returns_job_id(self):
        job_id = self._client().run_docking("PROJ-001")
        assert job_id == "JOB-001"

    def test_get_docking_results(self):
        results = self._client().get_docking_results("JOB-001")
        assert isinstance(results, list)
        assert len(results) >= 1
        assert "docking_score" in results[0]

    def test_batch_prepare_project_id(self):
        hits = [{"smiles": s, "name": f"c{i}", "aqoe_score": 0.9} for i, s in enumerate(_SMILES)]
        result = self._client().batch_prepare(hits, "AQOE_Screen")
        assert result["project_id"] == "PROJ-001"

    def test_batch_prepare_added(self):
        hits = [{"smiles": s, "name": f"c{i}", "aqoe_score": 0.9} for i, s in enumerate(_SMILES)]
        result = self._client().batch_prepare(hits, "AQOE_Screen")
        assert result["added"] == 3


# ── pipeline ──────────────────────────────────────────────────────────────────

class TestFlarePipeline:
    def test_no_smiles_raises(self):
        from run_aqoe_flare import run_flare_pipeline
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("Name\nethanol\n")
            path = f.name
        try:
            with pytest.raises(RuntimeError, match="No SMILES"):
                run_flare_pipeline(path, _aqoe_http_fn=_aqoe_mock_fn, _flare_http_fn=_flare_mock_fn)
        finally:
            os.unlink(path)

    def test_unreachable_aqoe_raises(self):
        from run_aqoe_flare import run_flare_pipeline
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("SMILES\nCCO\n")
            path = f.name
        try:
            with pytest.raises(RuntimeError, match="unreachable"):
                run_flare_pipeline(path, _aqoe_http_fn=lambda m, u, h, b: (503, ""), _flare_http_fn=_flare_mock_fn)
        finally:
            os.unlink(path)

    def test_writes_csv(self):
        from run_aqoe_flare import run_flare_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_flare_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _flare_http_fn=_flare_mock_fn)
            assert os.path.exists(out)

    def test_engine_reaches_aqoe_screen_call(self):
        """K-320 (19.09.2026, партнер): engine= passed to
        run_flare_pipeline() must reach the AQOE pre-screen request as
        X-AQOE-Engine-Mode."""
        from run_aqoe_flare import run_flare_pipeline
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn(method, url, headers, body)

        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_flare_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_fn,
                               _flare_http_fn=_flare_mock_fn, engine="wasm_unlimited")
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_csv_has_ligand_id(self):
        from run_aqoe_flare import run_flare_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_flare_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _flare_http_fn=_flare_mock_fn)
            with open(out, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            assert "flare_ligand_id" in rows[0]

    def test_csv_aqoe_score_reflects_real_candidate_score(self):
        # regression for 2026-08-21 fix: aqoe_score was a fabricated
        # placeholder (0.95, 0.94, ...) unrelated to any real API data --
        # must now come from the real per-hit "candidate_score" field.
        from run_aqoe_flare import run_flare_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_flare_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _flare_http_fn=_flare_mock_fn)
            with open(out, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        assert rows[0]["aqoe_score"] == "0.95"
        assert rows[1]["aqoe_score"] == "0.9"

    def test_summary_aqoe_hits(self):
        from run_aqoe_flare import run_flare_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_flare_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _flare_http_fn=_flare_mock_fn)
        assert result["aqoe_hits"] == 2

    def test_summary_project_id(self):
        from run_aqoe_flare import run_flare_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_flare_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _flare_http_fn=_flare_mock_fn)
        assert result["flare_project_id"] == "PROJ-001"

    def test_no_hits_returns_early(self):
        from run_aqoe_flare import run_flare_pipeline
        def empty_aqoe(m, u, h, b):
            if not b:
                return 200, json.dumps({"status": "ok"})
            return 200, json.dumps({"hits": []})
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_flare_pipeline(inp, top_hits=0, output_csv=out, _aqoe_http_fn=empty_aqoe, _flare_http_fn=_flare_mock_fn)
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
