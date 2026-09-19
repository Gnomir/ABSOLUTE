"""
pytest — AQOE LiveDesign + Benchling integration tests (55 tests).
All tests use injectable http_fn — no live AQOE server, LiveDesign, or Benchling required.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# ── file existence ─────────────────────────────────────────────────────────────

class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert (ROOT / "aqoe_http.py").is_file()

    def test_aqoe_livedesign_exists(self):
        assert (ROOT / "aqoe_livedesign.py").is_file()

    def test_aqoe_benchling_exists(self):
        assert (ROOT / "aqoe_benchling.py").is_file()

    def test_run_aqoe_pipeline_exists(self):
        assert (ROOT / "run_aqoe_pipeline.py").is_file()

    def test_readme_exists(self):
        assert (ROOT / "README.md").is_file()


# ── aqoe_http ──────────────────────────────────────────────────────────────────

from aqoe_http import AqoeHttpClient, VERSION, API_V1


class TestAqoeHttp:
    def _mock(self, status, body):
        def _fn(method, url, headers, body_str):
            return status, json.dumps(body) if isinstance(body, dict) else str(body)
        return _fn

    def test_version_nonempty(self):
        assert VERSION

    def test_api_v1_prefix(self):
        assert API_V1 == "/api/v1"

    def test_health_true(self):
        client = AqoeHttpClient(http_fn=self._mock(200, {"status": "ok"}))
        assert client.health() is True

    def test_health_false(self):
        client = AqoeHttpClient(http_fn=self._mock(503, {}))
        assert client.health() is False

    def test_bearer_auth_aqoe_key(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="aqoe_live_test", http_fn=_fn).screen(["C"])
        assert captured.get("Authorization", "").startswith("Bearer ")

    def test_license_key_auth(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="STARTER-001", http_fn=_fn).screen(["C"])
        assert "X-License-Key" in captured

    def test_engine_header_set_when_provided(self):
        """K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode header
        K-319 wired into aqoe-cli/mcp_server."""
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="k", http_fn=_fn, engine="wasm_unlimited").screen(["C"])
        assert captured.get("X-AQOE-Engine-Mode") == "wasm_unlimited"

    def test_engine_header_absent_by_default(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="k", http_fn=_fn).screen(["C"])
        assert "X-AQOE-Engine-Mode" not in captured


# ── LiveDesign client ──────────────────────────────────────────────────────────

from aqoe_livedesign import LiveDesignClient, run_livedesign

_SAMPLE_HITS = [
    {"smiles": "CC1=CC2=C(NC(=O)C3=CC=CC=C3)N=CN=C2C=C1", "name": "cpd1",
     "aqoe_score": 0.9481, "aqoe_rank": 1},
    {"smiles": "C1=CN=CN=C1NC2=NC=NC3=CC(=CC(=C23)OCC4CCCO4)OCC5CCCO5", "name": "cpd2",
     "aqoe_score": 0.9312, "aqoe_rank": 2},
    {"smiles": "CC(C)(C)C1=CC2=C(C=C1)N=CN=C2NC3=CC(=C(C=C3)F)Cl", "name": "cpd3",
     "aqoe_score": 0.9187, "aqoe_rank": 3},
]


def _ld_mock(
    project_data: Optional[Dict] = None,
    add_ids: Optional[List[str]] = None,
    updated: int = 3,
):
    """Factory: returns an http_fn that simulates LiveDesign responses."""
    project_data = project_data or {"id": "PROJ-042", "name": "EGFR Campaign"}
    add_ids      = add_ids      or ["LD-1001", "LD-1002", "LD-1003"]

    def _fn(method, url, headers, body):
        if "/project/PROJ-042" in url and method == "GET":
            return 200, json.dumps(project_data)
        if "/project/MISSING" in url and method == "GET":
            return 404, json.dumps({"error": "not found"})
        if url.endswith("/project") and method == "GET":
            return 200, json.dumps([project_data])
        if "/compound" in url and method == "POST":
            return 201, json.dumps({"compound_ids": add_ids})
        if url.endswith("/livedescriptor") and method == "POST":
            return 201, json.dumps({"updated": updated})
        if "/export" in url and method == "POST":
            return 200, json.dumps([{"id": cid, "AQOE_Score": 0.9} for cid in add_ids])
        if "/project/PROJ-042/compound" in url:
            return 200, json.dumps([{"id": cid} for cid in add_ids])
        return 404, "not found"
    return _fn


class TestLiveDesignClient:
    def test_list_projects_returns_list(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        projects = client.list_projects()
        assert isinstance(projects, list)
        assert len(projects) >= 1

    def test_get_project_success(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        proj = client.get_project("PROJ-042")
        assert proj["id"] == "PROJ-042"

    def test_get_project_not_found_raises(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        with pytest.raises(ValueError, match="not found"):
            client.get_project("MISSING")

    def test_add_compounds_returns_ids(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        ids = client.add_compounds("MODEL-007", _SAMPLE_HITS)
        assert isinstance(ids, list)
        assert len(ids) == 3
        assert ids[0] == "LD-1001"

    def test_add_compounds_empty_raises(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        with pytest.raises(ValueError, match="empty"):
            client.add_compounds("MODEL-007", [])

    def test_update_aqoe_scores_success(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        updated = client.update_aqoe_scores(
            "MODEL-007",
            ["LD-1001", "LD-1002", "LD-1003"],
            [0.94, 0.93, 0.91],
            [1, 2, 3],
        )
        assert updated == 3

    def test_update_aqoe_scores_returns_int(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        result = client.update_aqoe_scores("M", ["X"], [0.9], [1])
        assert isinstance(result, int)

    def test_get_project_compounds(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        compounds = client.get_project_compounds("PROJ-042")
        assert isinstance(compounds, list)

    def test_export_project_returns_rows(self):
        client = LiveDesignClient("http://ld:9000", "user", "pass", http_fn=_ld_mock())
        rows = client.export_project("PROJ-042", columns=["AQOE_Score"])
        assert isinstance(rows, list)
        assert len(rows) == 3

    def test_ld_uses_basic_auth(self):
        captured: Dict = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"id": "PROJ-042"})
        LiveDesignClient("http://ld", "alice", "secret", http_fn=_fn).get_project("PROJ-042")
        assert captured.get("Authorization", "").startswith("Basic ")


class TestRunLivedesign:
    def test_run_livedesign_returns_tuple(self):
        result = run_livedesign(
            _SAMPLE_HITS, "PROJ-042", "MODEL-007",
            base_url="http://ld", username="u", password="p",
            http_fn=_ld_mock(),
        )
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_run_livedesign_success_count(self):
        count, _ = run_livedesign(
            _SAMPLE_HITS, "PROJ-042", "MODEL-007",
            base_url="http://ld", username="u", password="p",
            http_fn=_ld_mock(),
        )
        assert count == 3

    def test_run_livedesign_compound_ids(self):
        _, ids = run_livedesign(
            _SAMPLE_HITS, "PROJ-042", "MODEL-007",
            base_url="http://ld", username="u", password="p",
            http_fn=_ld_mock(),
        )
        assert isinstance(ids, list)
        assert len(ids) == 3

    def test_run_livedesign_skips_no_smiles(self):
        hits_with_empty = _SAMPLE_HITS + [{"smiles": "", "name": "bad"}]
        logs = []
        run_livedesign(
            hits_with_empty, "PROJ-042", "MODEL-007",
            base_url="http://ld", username="u", password="p",
            http_fn=_ld_mock(), log_fn=logs.append,
        )
        assert any("skipped" in l for l in logs)

    def test_run_livedesign_all_no_smiles_raises(self):
        with pytest.raises(ValueError, match="No valid"):
            run_livedesign(
                [{"smiles": "", "name": "bad"}], "PROJ-042", "MODEL-007",
                base_url="http://ld", username="u", password="p",
                http_fn=_ld_mock(),
            )

    def test_run_livedesign_invalid_project_raises(self):
        with pytest.raises((ValueError, RuntimeError)):
            run_livedesign(
                _SAMPLE_HITS, "MISSING", "MODEL-007",
                base_url="http://ld", username="u", password="p",
                http_fn=_ld_mock(),
            )

    def test_run_livedesign_aqoe_score_property_name(self):
        """Property name must be AQOE_Score (capital S) to match LiveDesign schema."""
        payloads = []
        def _fn(method, url, headers, body):
            if body:
                payloads.append(body)
            return _ld_mock()(method, url, headers, body)
        run_livedesign(_SAMPLE_HITS, "PROJ-042", "MODEL-007",
                       base_url="http://ld", username="u", password="p", http_fn=_fn)
        descriptor_payload = next((p for p in payloads if "AQOE_Score" in p), None)
        assert descriptor_payload is not None

    def test_run_livedesign_aqoe_rank_attached(self):
        payloads = []
        def _fn(method, url, headers, body):
            if body:
                payloads.append(body)
            return _ld_mock()(method, url, headers, body)
        run_livedesign(_SAMPLE_HITS, "PROJ-042", "MODEL-007",
                       base_url="http://ld", username="u", password="p", http_fn=_fn)
        assert any("AQOE_Rank" in p for p in payloads)

    def test_run_livedesign_logs_added_count(self):
        logs = []
        run_livedesign(_SAMPLE_HITS, "PROJ-042", "MODEL-007",
                       base_url="http://ld", username="u", password="p",
                       http_fn=_ld_mock(), log_fn=logs.append)
        assert any("added" in l and "3" in l for l in logs)

    def test_run_livedesign_logs_descriptors(self):
        logs = []
        run_livedesign(_SAMPLE_HITS, "PROJ-042", "MODEL-007",
                       base_url="http://ld", username="u", password="p",
                       http_fn=_ld_mock(), log_fn=logs.append)
        assert any("AQOE" in l for l in logs)


# ── Benchling client ───────────────────────────────────────────────────────────

from aqoe_benchling import BenchlingClient, run_benchling_register

_ENTRY_ID = "etr_benchling_001"
_MOL_IDS  = ["mol_001", "mol_002", "mol_003"]


def _bl_mock(
    notebook_id: str = "NB-001",
    mol_ids: Optional[List[str]] = None,
    entry_id: str = _ENTRY_ID,
):
    mol_ids = mol_ids or _MOL_IDS
    mol_iter = iter(mol_ids)

    def _fn(method, url, headers, body):
        if "/notebooks/NB-001" in url:
            return 200, json.dumps({"id": notebook_id, "name": "EGFR Screen Notebook"})
        if "/notebooks/MISSING" in url:
            return 404, json.dumps({"error": "not found"})
        if url.endswith("/notebooks/") or ("/notebooks" in url and method == "GET"):
            return 200, json.dumps({"notebooks": [{"id": notebook_id}]})
        if url.endswith("/molecules") and method == "POST":
            mol_id = next(mol_iter, "mol_999")
            req = json.loads(body) if body else {}
            return 201, json.dumps({
                "id":             mol_id,
                "canonicalSmiles": req.get("canonicalSmiles", ""),
                "name":            req.get("name", ""),
            })
        if url.endswith("/entries") and method == "POST":
            req = json.loads(body) if body else {}
            return 201, json.dumps({
                "id":     entry_id,
                "name":   req.get("name", ""),
                "webURL": f"https://company.benchling.com/entries/{entry_id}",
            })
        if f"/entries/{entry_id}" in url and method == "PATCH":
            return 200, json.dumps({"id": entry_id, "fields": json.loads(body or "{}")})
        if f"/entries/{entry_id}" in url and method == "GET":
            return 200, json.dumps({"id": entry_id})
        if url.endswith("/projects") and method == "GET":
            return 200, json.dumps({"projects": [{"id": "SRC_001", "name": "EGFR"}]})
        return 404, "not found"
    return _fn


class TestBenchlingClient:
    def test_list_projects_returns_list(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        projects = client.list_projects()
        assert isinstance(projects, list)

    def test_get_notebook_success(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        nb = client.get_notebook("NB-001")
        assert nb["id"] == "NB-001"

    def test_get_notebook_not_found_raises(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        with pytest.raises(ValueError, match="not found"):
            client.get_notebook("MISSING")

    def test_register_molecule_returns_id(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        mol = client.register_molecule("CCO", "ethanol")
        assert "id" in mol
        assert mol["id"] == "mol_001"

    def test_register_molecule_sets_smiles(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        mol = client.register_molecule("CCO", "ethanol")
        assert mol.get("canonicalSmiles") == "CCO"

    def test_register_molecule_sets_name(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        mol = client.register_molecule("CCO", "ethanol")
        assert mol.get("name") == "ethanol"

    def test_batch_register_returns_all(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        cpds = [{"smiles": "CCO", "name": "e"}, {"smiles": "c1ccccc1", "name": "b"}]
        results = client.batch_register_molecules(cpds)
        assert len(results) == 2

    def test_create_entry_returns_id(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        entry = client.create_entry("NB-001", "AQOE Screen 2026-06-02")
        assert entry["id"] == _ENTRY_ID

    def test_create_entry_returns_url(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        entry = client.create_entry("NB-001", "AQOE Screen")
        assert "webURL" in entry
        assert "benchling.com" in entry["webURL"]

    def test_update_entry_success(self):
        client = BenchlingClient("http://bl", "key_abc", http_fn=_bl_mock())
        result = client.update_entry(_ENTRY_ID, {"fields": {"note": "updated"}})
        assert "id" in result

    def test_benchling_uses_bearer_auth(self):
        captured: Dict = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"id": "NB-001", "name": "nb"})
        BenchlingClient("http://bl", "sk_benchling_xyz", http_fn=_fn).get_notebook("NB-001")
        assert captured.get("Authorization", "").startswith("Bearer ")


class TestRunBenchling:
    def test_run_benchling_returns_tuple(self):
        result = run_benchling_register(
            _SAMPLE_HITS, "NB-001",
            base_url="http://bl", api_key="sk_abc",
            http_fn=_bl_mock(),
        )
        assert isinstance(result, tuple) and len(result) == 2

    def test_run_benchling_count_matches(self):
        count, _ = run_benchling_register(
            _SAMPLE_HITS, "NB-001",
            base_url="http://bl", api_key="sk_abc",
            http_fn=_bl_mock(),
        )
        assert count == len(_SAMPLE_HITS)

    def test_run_benchling_entry_id_nonempty(self):
        _, entry_id = run_benchling_register(
            _SAMPLE_HITS, "NB-001",
            base_url="http://bl", api_key="sk_abc",
            http_fn=_bl_mock(),
        )
        assert entry_id != ""

    def test_run_benchling_entry_id_is_expected(self):
        _, entry_id = run_benchling_register(
            _SAMPLE_HITS, "NB-001",
            base_url="http://bl", api_key="sk_abc",
            http_fn=_bl_mock(),
        )
        assert entry_id == _ENTRY_ID

    def test_run_benchling_empty_hits_raises(self):
        with pytest.raises(ValueError, match="empty"):
            run_benchling_register(
                [], "NB-001",
                base_url="http://bl", api_key="sk_abc",
                http_fn=_bl_mock(),
            )

    def test_run_benchling_invalid_notebook_raises(self):
        with pytest.raises((ValueError, RuntimeError)):
            run_benchling_register(
                _SAMPLE_HITS, "MISSING",
                base_url="http://bl", api_key="sk_abc",
                http_fn=_bl_mock(),
            )

    def test_run_benchling_entry_title_contains_target(self):
        payloads = []
        def _fn(method, url, headers, body):
            if body:
                payloads.append(body)
            return _bl_mock()(method, url, headers, body)
        run_benchling_register(_SAMPLE_HITS, "NB-001",
                               base_url="http://bl", api_key="sk_abc",
                               target="EGFR", http_fn=_fn)
        entry_payload = next((p for p in payloads if '"name"' in p and "EGFR" in p), None)
        assert entry_payload is not None, "Entry title should contain target name"

    def test_run_benchling_results_table_in_entry(self):
        payloads = []
        def _fn(method, url, headers, body):
            if body:
                payloads.append(body)
            return _bl_mock()(method, url, headers, body)
        run_benchling_register(_SAMPLE_HITS, "NB-001",
                               base_url="http://bl", api_key="sk_abc",
                               http_fn=_fn)
        table_payload = next((p for p in payloads if "aqoe_results_table" in p), None)
        assert table_payload is not None

    def test_run_benchling_molecule_ids_in_entry(self):
        payloads = []
        def _fn(method, url, headers, body):
            if body:
                payloads.append(body)
            return _bl_mock()(method, url, headers, body)
        run_benchling_register(_SAMPLE_HITS, "NB-001",
                               base_url="http://bl", api_key="sk_abc",
                               http_fn=_fn)
        ids_payload = next((p for p in payloads if "molecule_ids" in p), None)
        assert ids_payload is not None

    def test_run_benchling_logs_notebook_verified(self):
        logs = []
        run_benchling_register(_SAMPLE_HITS, "NB-001",
                               base_url="http://bl", api_key="sk_abc",
                               http_fn=_bl_mock(), log_fn=logs.append)
        assert any("notebook" in l and "verified" in l for l in logs)

    def test_run_benchling_logs_registered_count(self):
        logs = []
        run_benchling_register(_SAMPLE_HITS, "NB-001",
                               base_url="http://bl", api_key="sk_abc",
                               http_fn=_bl_mock(), log_fn=logs.append)
        assert any("registered" in l for l in logs)

    def test_run_benchling_logs_entry_created(self):
        logs = []
        run_benchling_register(_SAMPLE_HITS, "NB-001",
                               base_url="http://bl", api_key="sk_abc",
                               http_fn=_bl_mock(), log_fn=logs.append)
        assert any("created entry" in l for l in logs)


# ── pipeline structure tests ───────────────────────────────────────────────────

class TestPipelineStructure:
    def _read(self, name: str) -> str:
        return (ROOT / name).read_text(encoding="utf-8")

    def test_pipeline_script_has_aqoe_screen(self):
        assert "_aqoe_screen" in self._read("run_aqoe_pipeline.py")

    def test_pipeline_script_imports_livedesign(self):
        assert "aqoe_livedesign" in self._read("run_aqoe_pipeline.py")

    def test_pipeline_script_imports_benchling(self):
        assert "aqoe_benchling" in self._read("run_aqoe_pipeline.py")

    def test_pipeline_script_has_run_pipeline(self):
        assert "run_pipeline" in self._read("run_aqoe_pipeline.py")

    def test_livedesign_has_update_aqoe_scores(self):
        assert "update_aqoe_scores" in self._read("aqoe_livedesign.py")

    def test_livedesign_has_live_descriptor_endpoint(self):
        assert "livedescriptor" in self._read("aqoe_livedesign.py")

    def test_benchling_has_register_molecule(self):
        assert "register_molecule" in self._read("aqoe_benchling.py")

    def test_benchling_has_create_entry(self):
        assert "create_entry" in self._read("aqoe_benchling.py")

    def test_benchling_has_update_entry(self):
        assert "update_entry" in self._read("aqoe_benchling.py")

    def test_readme_has_livedesign_section(self):
        readme = self._read("README.md")
        assert "LiveDesign" in readme

    def test_readme_has_benchling_section(self):
        readme = self._read("README.md")
        assert "Benchling" in readme

    def test_readme_has_quickstart(self):
        readme = self._read("README.md")
        assert "Quick Start" in readme or "quick-start" in readme.lower()

    def test_livedesign_injectable_http(self):
        assert "http_fn" in self._read("aqoe_livedesign.py")

    def test_benchling_injectable_http(self):
        assert "http_fn" in self._read("aqoe_benchling.py")

    def test_aqoe_score_column_name_canonical(self):
        assert "AQOE_Score" in self._read("aqoe_livedesign.py")

    def test_aqoe_rank_column_name_canonical(self):
        assert "AQOE_Rank" in self._read("aqoe_livedesign.py")


# ── _aqoe_screen behavior ────────────────────────────────────────────────────────
# regression for 2026-08-21 fix: hit_entry from /pharma/screen-smiles has no
# "score" field, only "candidate_score" -- this function's sort and aqoe_score
# assignment previously used the wrong name (always 0.0, sort was a no-op).
# It also dropped the per-hit "herg_risk" that /pharma/screen-smiles already
# returns, leaving aqoe_benchling.py's results-table column permanently blank.

from run_aqoe_pipeline import _aqoe_screen


class TestAqoeScreenFunction:
    def _screen_mock(self, hits):
        def _fn(method, url, headers, body):
            if not body:
                return 200, json.dumps({"status": "ok"})
            return 200, json.dumps({"hits": hits})
        return _fn

    def test_aqoe_score_uses_candidate_score_value(self):
        hits = [
            {"smiles": "CC", "candidate_score": 0.42, "herg_risk": "LOW"},
            {"smiles": "CCC", "candidate_score": 0.91, "herg_risk": "HIGH"},
        ]
        result = _aqoe_screen(
            [{"smiles": "CC"}, {"smiles": "CCC"}], "EGFR", 10,
            "http://aqoe", "", http_fn=self._screen_mock(hits),
        )
        by_smiles = {r["smiles"]: r for r in result}
        assert by_smiles["CC"]["aqoe_score"] == 0.42
        assert by_smiles["CCC"]["aqoe_score"] == 0.91

    def test_ranks_hits_by_candidate_score_descending(self):
        hits = [
            {"smiles": "CC", "candidate_score": 0.10},
            {"smiles": "CCC", "candidate_score": 0.99},
        ]
        result = _aqoe_screen(
            [{"smiles": "CC"}, {"smiles": "CCC"}], "EGFR", 10,
            "http://aqoe", "", http_fn=self._screen_mock(hits),
        )
        assert result[0]["smiles"] == "CCC"
        assert result[0]["aqoe_rank"] == 1
        assert result[1]["smiles"] == "CC"
        assert result[1]["aqoe_rank"] == 2

    def test_carries_through_herg_risk_from_screen_hit(self):
        hits = [{"smiles": "CC", "candidate_score": 0.5, "herg_risk": "LOW"}]
        result = _aqoe_screen(
            [{"smiles": "CC"}], "EGFR", 10, "http://aqoe", "",
            http_fn=self._screen_mock(hits),
        )
        assert result[0]["herg_risk"] == "LOW"


# ── _aqoe_admet_enrich behavior ──────────────────────────────────────────────────
# 2026-08-21: closes the gap flagged (but deliberately not fixed) alongside the
# _aqoe_screen fix above -- aqoe_benchling.py's results table has always had
# "absorption"/"toxicity" columns that nothing in this pipeline ever populated.

from run_aqoe_pipeline import _aqoe_admet_enrich


class TestAqoeAdmetEnrichFunction:
    def _admet_mock(self, by_smiles):
        def _fn(method, url, headers, body):
            if not body:
                return 200, json.dumps({"status": "ok"})
            req = json.loads(body)
            data = by_smiles.get(req.get("smiles", ""), {})
            return 200, json.dumps(data)
        return _fn

    def test_sets_absorption_from_caco2_class(self):
        hits = [{"smiles": "CC"}]
        _aqoe_admet_enrich(
            hits, "http://aqoe", "",
            http_fn=self._admet_mock({"CC": {"caco2_class": "HIGH", "hepatotoxicity_risk": "LOW"}}),
        )
        assert hits[0]["absorption"] == "HIGH"

    def test_sets_toxicity_from_hepatotoxicity_risk(self):
        hits = [{"smiles": "CC"}]
        _aqoe_admet_enrich(
            hits, "http://aqoe", "",
            http_fn=self._admet_mock({"CC": {"caco2_class": "HIGH", "hepatotoxicity_risk": "LOW"}}),
        )
        assert hits[0]["toxicity"] == "LOW"

    def test_per_hit_admet_failure_leaves_others_intact(self):
        hits = [{"smiles": "BAD"}, {"smiles": "CC"}]
        def _fn(method, url, headers, body):
            if not body:
                return 200, json.dumps({"status": "ok"})
            req = json.loads(body)
            if req.get("smiles") == "BAD":
                return 500, json.dumps({"error": "boom"})
            return 200, json.dumps({"caco2_class": "HIGH", "hepatotoxicity_risk": "LOW"})
        _aqoe_admet_enrich(hits, "http://aqoe", "", http_fn=_fn)
        assert hits[0]["absorption"] == ""
        assert hits[1]["absorption"] == "HIGH"

    def test_no_smiles_leaves_blank_fields(self):
        hits = [{"smiles": ""}]
        _aqoe_admet_enrich(hits, "http://aqoe", "", http_fn=self._admet_mock({}))
        assert hits[0]["absorption"] == ""
        assert hits[0]["toxicity"] == ""


class TestRunPipelineAdmetWiring:
    """End-to-end: confirm run_pipeline() actually wires ADMET enrichment
    into the Benchling results table, not just that the isolated function
    works in unit tests."""

    def _aqoe_full_mock(self):
        def _fn(method, url, headers, body):
            if not body:
                return 200, json.dumps({"status": "ok"})
            req = json.loads(body)
            if "compounds" in req:
                hits = [{"smiles": s, "candidate_score": 0.9, "herg_risk": "LOW"}
                        for s in req["compounds"]]
                return 200, json.dumps({"hits": hits})
            if "smiles" in req:
                return 200, json.dumps({"caco2_class": "HIGH", "hepatotoxicity_risk": "LOW"})
            return 404, "not found"
        return _fn

    def test_benchling_row_has_real_absorption_toxicity(self, tmp_path):
        from run_aqoe_pipeline import run_pipeline

        csv_path = tmp_path / "compounds.csv"
        csv_path.write_text("smiles,name\nCC,ethane\n", encoding="utf-8")

        bl_payloads: List[str] = []
        def _bl_fn(method, url, headers, body):
            if body:
                bl_payloads.append(body)
            return _bl_mock()(method, url, headers, body)

        run_pipeline(
            input_csv=str(csv_path), target="EGFR", top_hits=10,
            aqoe_url="http://aqoe", aqoe_key="",
            ld_url="http://ld", ld_username="u", ld_password="p",
            ld_project="PROJ-042", ld_model="MODEL-007",
            bl_url="http://bl", bl_key="sk_abc", bl_notebook="NB-001",
            _aqoe_http_fn=self._aqoe_full_mock(),
            _ld_http_fn=_ld_mock(),
            _bl_http_fn=_bl_fn,
        )

        patch_payload = next(p for p in bl_payloads if "aqoe_results_table" in p)
        rows = json.loads(patch_payload)["fields"]["aqoe_results_table"]
        assert rows[0]["absorption"] == "HIGH"
        assert rows[0]["toxicity"] == "LOW"

    def test_summary_reports_admet_enriched_count(self, tmp_path):
        from run_aqoe_pipeline import run_pipeline

        csv_path = tmp_path / "compounds.csv"
        csv_path.write_text("smiles,name\nCC,ethane\n", encoding="utf-8")

        summary = run_pipeline(
            input_csv=str(csv_path), target="EGFR", top_hits=10,
            aqoe_url="http://aqoe", aqoe_key="",
            ld_url="http://ld", ld_username="u", ld_password="p",
            ld_project="PROJ-042", ld_model="MODEL-007",
            bl_url="http://bl", bl_key="sk_abc", bl_notebook="NB-001",
            _aqoe_http_fn=self._aqoe_full_mock(),
            _ld_http_fn=_ld_mock(),
            _bl_http_fn=_bl_mock(),
        )
        assert summary["admet_enriched"] == 1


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
