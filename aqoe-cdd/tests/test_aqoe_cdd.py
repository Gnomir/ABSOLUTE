"""Tests for AQOE → CDD Vault adapter (no live servers)."""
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


def _cdd_mock_fn(method, url, headers, body):
    if method == "GET" and "/vaults/" in url and not any(x in url for x in ["/projects", "/molecules", "/protocols", "/runs"]):
        return 200, json.dumps({"id": "1", "name": "Test Vault"})
    if "/projects" in url and method == "GET":
        return 200, json.dumps({"objects": [{"id": "P1", "name": "proj"}]})
    if "/molecules/searches" in url:
        return 200, json.dumps({"objects": []})
    if "/molecules" in url and method == "POST":
        return 201, json.dumps({"id": "MOL-001"})
    if "/protocols" in url and method == "POST":
        return 201, json.dumps({"id": "PROT-001"})
    if "/runs" in url and method == "POST":
        return 201, json.dumps({"id": "RUN-001"})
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

    def test_aqoe_cdd_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "aqoe_cdd.py"))

    def test_run_py_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "run_aqoe_cdd.py"))

    def test_readme_exists(self):
        assert os.path.exists(os.path.join(os.path.dirname(__file__), "..", "README.md"))


# ── CddVaultClient ────────────────────────────────────────────────────────────

class TestCddVaultClient:
    def _client(self, fn=None):
        from aqoe_cdd import CddVaultClient
        return CddVaultClient(base_url="http://cdd:8080", api_token="tok", vault_id="1", http_fn=fn or _cdd_mock_fn)

    def test_health_true(self):
        assert self._client().health() is True

    def test_health_false(self):
        from aqoe_cdd import CddVaultClient
        c = CddVaultClient(base_url="http://cdd:8080", api_token="tok", vault_id="1", http_fn=lambda m, u, h, b: (503, ""))
        assert c.health() is False

    def test_api_token_in_header(self):
        captured = {}
        def fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"id": "1", "name": "v"})
        self._client(fn).health()
        assert "X-CDD-Token" in captured
        assert captured["X-CDD-Token"] == "tok"

    def test_no_token_no_header(self):
        from aqoe_cdd import CddVaultClient
        captured = {}
        def fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"id": "1"})
        CddVaultClient(base_url="http://x", api_token="", vault_id="1", http_fn=fn).health()
        assert "X-CDD-Token" not in captured

    def test_list_projects(self):
        projects = self._client().list_projects()
        assert isinstance(projects, list)
        assert len(projects) >= 1

    def test_search_molecule_not_found(self):
        result = self._client().search_molecule("CCO")
        assert result is None

    def test_search_molecule_found(self):
        from aqoe_cdd import CddVaultClient
        def fn(m, u, h, b):
            if "/searches" in u:
                return 200, json.dumps({"objects": [{"id": "MOL-X", "smiles": "CCO"}]})
            return 200, json.dumps({"id": "1"})
        c = CddVaultClient(base_url="http://x", api_token="t", vault_id="1", http_fn=fn)
        result = c.search_molecule("CCO")
        assert result is not None
        assert result["id"] == "MOL-X"

    def test_register_molecule_returns_id(self):
        mol_id = self._client().register_molecule("CCO", "ethanol")
        assert mol_id == "MOL-001"

    def test_post_run_data_returns_id(self):
        run_id = self._client().post_run_data("MOL-001", "PROT-001", "aqoe_score", 0.91)
        assert run_id == "RUN-001"

    def test_batch_register_counts(self):
        from aqoe_cdd import CddVaultClient
        call_count = {"n": 0}
        def fn(m, u, h, b):
            if "/searches" in u:
                return 200, json.dumps({"objects": []})
            if "/molecules" in u and m == "POST":
                call_count["n"] += 1
                return 201, json.dumps({"id": f"MOL-{call_count['n']:03d}"})
            if "/runs" in u:
                return 201, json.dumps({"id": "RUN-001"})
            return 200, json.dumps({"id": "1"})
        hits = [{"smiles": s, "name": f"c{i}", "aqoe_score": 0.9} for i, s in enumerate(_SMILES)]
        c = CddVaultClient(base_url="http://x", api_token="t", vault_id="1", http_fn=fn)
        result = c.batch_register(hits)
        assert result["registered"] == 3
        assert result["skipped"] == 0
        assert result["errors"] == 0


# ── pipeline ──────────────────────────────────────────────────────────────────

class TestCddPipeline:
    def test_no_smiles_raises(self):
        from run_aqoe_cdd import run_cdd_pipeline
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("Name\nethanol\n")
            path = f.name
        try:
            with pytest.raises(RuntimeError, match="No SMILES"):
                run_cdd_pipeline(path, _aqoe_http_fn=_aqoe_mock_fn, _cdd_http_fn=_cdd_mock_fn)
        finally:
            os.unlink(path)

    def test_unreachable_aqoe_raises(self):
        from run_aqoe_cdd import run_cdd_pipeline
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("SMILES\nCCO\n")
            path = f.name
        try:
            with pytest.raises(RuntimeError, match="unreachable"):
                run_cdd_pipeline(path, _aqoe_http_fn=lambda m, u, h, b: (503, ""), _cdd_http_fn=_cdd_mock_fn)
        finally:
            os.unlink(path)

    def test_writes_csv(self):
        from run_aqoe_cdd import run_cdd_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_cdd_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _cdd_http_fn=_cdd_mock_fn)
            assert os.path.exists(out)

    def test_engine_reaches_aqoe_screen_call(self):
        """K-320 (19.09.2026, партнер): engine= passed to
        run_cdd_pipeline() must reach the AQOE pre-screen request as
        X-AQOE-Engine-Mode."""
        from run_aqoe_cdd import run_cdd_pipeline
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn(method, url, headers, body)

        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_cdd_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_fn,
                             _cdd_http_fn=_cdd_mock_fn, engine="wasm_unlimited")
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_csv_has_cdd_molecule_id(self):
        from run_aqoe_cdd import run_cdd_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_cdd_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _cdd_http_fn=_cdd_mock_fn)
            with open(out, encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                rows = list(reader)
            assert "cdd_molecule_id" in rows[0]

    def test_csv_aqoe_score_reflects_real_candidate_score(self):
        # regression for 2026-08-21 fix: aqoe_score was a fabricated
        # placeholder (0.95, 0.94, ...) unrelated to any real API data --
        # must now come from the real per-hit "candidate_score" field.
        from run_aqoe_cdd import run_cdd_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            run_cdd_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _cdd_http_fn=_cdd_mock_fn)
            with open(out, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        assert rows[0]["aqoe_score"] == "0.95"
        assert rows[1]["aqoe_score"] == "0.9"

    def test_summary_aqoe_hits(self):
        from run_aqoe_cdd import run_cdd_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_cdd_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _cdd_http_fn=_cdd_mock_fn)
        assert result["aqoe_hits"] == 2

    def test_summary_registered(self):
        from run_aqoe_cdd import run_cdd_pipeline
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_cdd_pipeline(inp, top_hits=2, output_csv=out, _aqoe_http_fn=_aqoe_mock_fn, _cdd_http_fn=_cdd_mock_fn)
        assert result["cdd_registered"] >= 0

    def test_no_hits_returns_early(self):
        from run_aqoe_cdd import run_cdd_pipeline
        def empty_aqoe(m, u, h, b):
            if not b:
                return 200, json.dumps({"status": "ok"})
            return 200, json.dumps({"hits": []})
        with tempfile.TemporaryDirectory() as td:
            inp = os.path.join(td, "in.csv")
            out = os.path.join(td, "out.csv")
            _make_csv(inp)
            result = run_cdd_pipeline(inp, top_hits=0, output_csv=out, _aqoe_http_fn=empty_aqoe, _cdd_http_fn=_cdd_mock_fn)
            assert result["aqoe_hits"] == 0
            assert os.path.exists(out)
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
