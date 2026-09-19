"""
pytest — AQOE Nextflow / Snakemake integration tests (28 tests).
All tests use injectable http_fn — no live AQOE server required.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

# Make scripts/ importable
SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

# ── file existence ────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent


class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert (ROOT / "scripts" / "aqoe_http.py").is_file()

    def test_aqoe_screen_exists(self):
        assert (ROOT / "scripts" / "aqoe_screen.py").is_file()

    def test_aqoe_admet_exists(self):
        assert (ROOT / "scripts" / "aqoe_admet.py").is_file()

    def test_main_nf_exists(self):
        assert (ROOT / "main.nf").is_file()

    def test_nextflow_config_exists(self):
        assert (ROOT / "nextflow.config").is_file()

    def test_snakefile_exists(self):
        assert (ROOT / "Snakefile").is_file()

    def test_config_yaml_exists(self):
        assert (ROOT / "config.yaml").is_file()

    def test_fixture_smi_exists(self):
        assert (ROOT / "tests" / "fixtures" / "test_compounds.smi").is_file()


# ── aqoe_http module ──────────────────────────────────────────────────────────

from aqoe_http import AqoeHttpClient, default_http, VERSION, API_V1


class TestAqoeHttp:
    def _mock_http(self, status: int, body: Any):
        def _fn(method, url, headers, raw_body) -> Tuple[int, str]:
            return status, json.dumps(body) if isinstance(body, dict) else str(body)
        return _fn

    def test_version_string(self):
        assert isinstance(VERSION, str)
        assert len(VERSION) > 0

    def test_api_v1_prefix(self):
        assert API_V1 == "/api/v1"

    def test_health_ok(self):
        client = AqoeHttpClient(http_fn=self._mock_http(200, {"status": "ok"}))
        assert client.health() is True

    def test_health_fail(self):
        client = AqoeHttpClient(http_fn=self._mock_http(503, {}))
        assert client.health() is False

    def test_bearer_auth(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        client = AqoeHttpClient(api_key="aqoe_live_abc123", http_fn=_fn)
        client.screen(["C"], target="test")
        assert "Authorization" in captured
        assert captured["Authorization"].startswith("Bearer ")

    def test_license_key_auth(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        client = AqoeHttpClient(api_key="STARTER-TEST-001", http_fn=_fn)
        client.screen(["C"], target="test")
        assert "X-License-Key" in captured

    def test_no_auth_when_empty_key(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        client = AqoeHttpClient(api_key="", http_fn=_fn)
        client.screen(["C"])
        assert "Authorization" not in captured
        assert "X-License-Key" not in captured

    def test_screen_posts_correct_payload(self):
        payloads = []
        def _fn(method, url, headers, body):
            payloads.append((method, json.loads(body)))
            return 200, json.dumps({"hits": []})
        client = AqoeHttpClient(http_fn=_fn)
        client.screen(["CCO", "c1ccccc1"], target="EGFR", top_hits=100)
        assert payloads[0][0] == "POST"
        p = payloads[0][1]
        assert p["target_protein"] == "EGFR"
        assert p["top_hits"] == 100
        assert "CCO" in p["compounds"]

    def test_admet_posts_smiles(self):
        payloads = []
        def _fn(method, url, headers, body):
            payloads.append(json.loads(body))
            return 200, json.dumps({"absorption": 0.8})
        client = AqoeHttpClient(http_fn=_fn)
        client.admet("CCO")
        assert payloads[0]["smiles"] == "CCO"

    def test_engine_header_set_when_provided(self):
        """K-320 (19.09.2026, партнер): same X-AQOE-Engine-Mode per-request
        header K-319 wired into aqoe-cli/mcp_server."""
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        client = AqoeHttpClient(http_fn=_fn, engine="wasm_unlimited")
        client.screen(["C"])
        assert captured.get("X-AQOE-Engine-Mode") == "wasm_unlimited"

    def test_no_engine_header_when_not_provided(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        client = AqoeHttpClient(http_fn=_fn)
        client.screen(["C"])
        assert "X-AQOE-Engine-Mode" not in captured


# ── aqoe_screen logic ─────────────────────────────────────────────────────────

from aqoe_screen import run_screen, _read_smiles, _write_csv


class TestAqoeScreen:
    def _make_mock(self, hits_per_batch=3):
        # 2026-08-22 fix: "score" is not a real /pharma/screen-smiles hit
        # field (api/routes/pharma.py) -- these mocks used to encode the
        # same wrong assumption as the bug they were meant to catch, so the
        # tests stayed green while every real call produced an empty score
        # column. Real, always-present ranking field is candidate_score.
        def _fn(method, url, headers, body):
            b = json.loads(body) if body else {}
            compounds = b.get("compounds", [])
            hits = [
                {"smiles": smi, "candidate_score": round(0.9 - i * 0.05, 2), "rank": i + 1}
                for i, smi in enumerate(compounds[:hits_per_batch])
            ]
            return 200, json.dumps({"hits": hits})
        return _fn

    def test_screen_score_column_uses_real_candidate_score_field(self, tmp_path):
        """Regression test for the 2026-08-22 bug: row["score"] used to
        read a nonexistent field and was always "" for every real hit."""
        out = tmp_path / "hits.csv"
        run_screen(
            input_smiles=["CCO"],
            output_path=str(out),
            http_fn=self._make_mock(),
        )
        with open(out, newline="") as f:
            rows = list(csv.DictReader(f))
        assert rows[0]["score"] == "0.9"

    def test_screen_returns_hit_count(self, tmp_path):
        smi_file = tmp_path / "in.smi"
        smi_file.write_text("CCO\nc1ccccc1\nCCN\n")
        out = tmp_path / "hits.csv"
        n = run_screen(
            input_smiles=["CCO", "c1ccccc1", "CCN"],
            output_path=str(out),
            http_fn=self._make_mock(),
        )
        assert n == 3
        assert out.is_file()

    def test_screen_writes_csv_headers(self, tmp_path):
        out = tmp_path / "hits.csv"
        run_screen(
            input_smiles=["CCO"],
            output_path=str(out),
            http_fn=self._make_mock(),
        )
        with open(out) as f:
            header = f.readline()
        assert "smiles" in header.lower()

    def test_screen_batching(self, tmp_path):
        calls = []
        def _fn(method, url, headers, body):
            if not body:  # health check
                return 200, json.dumps({"status": "ok"})
            b = json.loads(body)
            calls.append(len(b.get("compounds", [])))
            return 200, json.dumps({"hits": []})
        out = tmp_path / "hits.csv"
        smiles = [f"C{i}" for i in range(10)]
        run_screen(input_smiles=smiles, output_path=str(out),
                   batch_size=3, http_fn=_fn)
        # 10 compounds / batch 3 = 4 batches (3+3+3+1)
        assert len(calls) == 4

    def test_screen_honours_top_hits(self, tmp_path):
        def _fn(method, url, headers, body):
            if not body:  # health check
                return 200, json.dumps({"status": "ok"})
            b = json.loads(body)
            hits = [{"smiles": s, "candidate_score": 0.9} for s in b["compounds"]]
            return 200, json.dumps({"hits": hits})
        out = tmp_path / "hits.csv"
        smiles = [f"C{i}" for i in range(20)]
        n = run_screen(input_smiles=smiles, output_path=str(out),
                       top_hits=5, http_fn=_fn)
        assert n <= 5

    def test_screen_continues_on_batch_error(self, tmp_path):
        batch_calls = [0]
        def _fn(method, url, headers, body):
            if not body:  # health check
                return 200, json.dumps({"status": "ok"})
            batch_calls[0] += 1
            if batch_calls[0] == 1:
                return 500, "Internal Server Error"
            return 200, json.dumps({"hits": [{"smiles": "c1ccccc1", "candidate_score": 0.8}]})
        out = tmp_path / "hits.csv"
        # should not raise; second batch succeeds
        run_screen(input_smiles=["CCO", "c1ccccc1"], output_path=str(out),
                   batch_size=1, http_fn=_fn)
        assert out.is_file()

    def test_screen_engine_reaches_header(self, tmp_path):
        """K-320 (19.09.2026, партнер): engine= passed to run_screen() must
        reach the /pharma/screen-smiles request as X-AQOE-Engine-Mode."""
        captured_headers = []
        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return self._make_mock()(method, url, headers, body)
        out = tmp_path / "hits.csv"
        run_screen(input_smiles=["CCO"], output_path=str(out),
                   http_fn=_fn, engine="wasm_unlimited")
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_read_smiles_skips_comments(self, tmp_path):
        f = tmp_path / "test.smi"
        f.write_text("# comment\nCCO\nc1ccccc1\n\n")
        result = _read_smiles(str(f))
        assert result == ["CCO", "c1ccccc1"]

    def test_read_smiles_csv_first_col(self, tmp_path):
        f = tmp_path / "test.csv"
        f.write_text("CCO,aspirin\nc1ccccc1,benzene\n")
        result = _read_smiles(str(f))
        assert result == ["CCO", "c1ccccc1"]

    def test_server_unreachable_raises(self, tmp_path):
        def _fn(method, url, headers, body):
            return 503, "unavailable"
        out = tmp_path / "hits.csv"
        with pytest.raises(RuntimeError, match="unreachable"):
            run_screen(input_smiles=["CCO"], output_path=str(out), http_fn=_fn)


# ── aqoe_admet logic ──────────────────────────────────────────────────────────

from aqoe_admet import run_admet, _flatten_admet


class TestAqoeAdmet:
    def _make_mock(self):
        def _fn(method, url, headers, body):
            b = json.loads(body) if body else {}
            smi = b.get("smiles", "")
            data = {
                "absorption": 0.75, "distribution": 0.60, "metabolism": 0.50,
                "excretion": 0.80, "toxicity": 0.10, "bioavailability": 0.82,
                "herg_risk": "low", "logP": 2.1, "mw": 194.0,
            }
            # health check
            if "/health" in url:
                return 200, json.dumps({"status": "ok"})
            return 200, json.dumps(data)
        return _fn

    def test_admet_writes_csv(self, tmp_path):
        in_csv = tmp_path / "hits.csv"
        in_csv.write_text("smiles,score\nCCO,0.9\nc1ccccc1,0.8\n")
        out = tmp_path / "admet.csv"
        n = run_admet(str(in_csv), str(out), http_fn=self._make_mock())
        assert n == 2
        assert out.is_file()

    def test_admet_engine_reaches_header(self, tmp_path):
        """K-320 (19.09.2026, партнер): engine= passed to run_admet() must
        reach the /pharma/admet-smiles request as X-AQOE-Engine-Mode."""
        captured_headers = []
        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return self._make_mock()(method, url, headers, body)
        in_csv = tmp_path / "hits.csv"
        in_csv.write_text("smiles,score\nCCO,0.9\n")
        out = tmp_path / "admet.csv"
        run_admet(str(in_csv), str(out), http_fn=_fn, engine="rust_native")
        assert any(h.get("X-AQOE-Engine-Mode") == "rust_native" for h in captured_headers)

    def test_admet_csv_has_absorption(self, tmp_path):
        in_csv = tmp_path / "hits.csv"
        in_csv.write_text("smiles\nCCO\n")
        out = tmp_path / "admet.csv"
        run_admet(str(in_csv), str(out), http_fn=self._make_mock())
        with open(out, newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 1
        assert "absorption" in rows[0]

    def test_admet_plain_smi_input(self, tmp_path):
        smi = tmp_path / "compounds.smi"
        smi.write_text("CCO\nc1ccccc1\n")
        out = tmp_path / "admet.csv"
        n = run_admet(str(smi), str(out), http_fn=self._make_mock())
        assert n == 2

    def test_admet_handles_api_error_gracefully(self, tmp_path):
        def _fn(method, url, headers, body):
            if "/health" in url:
                return 200, json.dumps({"status": "ok"})
            return 500, "error"
        in_csv = tmp_path / "hits.csv"
        in_csv.write_text("smiles\nCCO\n")
        out = tmp_path / "admet.csv"
        n = run_admet(str(in_csv), str(out), http_fn=_fn)
        assert n == 1  # row written with admet_error field

    def test_flatten_admet_preserves_base_row(self):
        base = {"smiles": "CCO", "score": "0.9", "rank": "1"}
        data = {"absorption": 0.8, "herg_risk": "low"}
        row = _flatten_admet("CCO", data, base)
        assert row["score"] == "0.9"
        # "absorption" isn't a real /pharma/admet-smiles field, but the
        # fallback loop still preserves any unclaimed top-level field
        # under its own name -- exercised here deliberately, not because
        # "absorption" is a real key.
        assert row["absorption"] == 0.8

    def test_flatten_admet_maps_real_fields(self):
        # 2026-08-21 (K-40): _ADMET_FIELDS now uses the real
        # /pharma/admet-smiles field names (api/routes/pharma.py) -- this
        # locks in that the corrected list actually captures real data,
        # not just relying on the fallback loop.
        base = {"smiles": "CCO"}
        data = {
            "caco2_class": "HIGH", "vd_l_kg": 0.60,
            "metabolic_stability": "MEDIUM", "excretion_route": "RENAL",
            "hepatotoxicity_risk": "LOW", "estimated_bioavailability_pct": 82.0,
            "herg_risk": "LOW", "bbb_class": "CNS-",
        }
        row = _flatten_admet("CCO", data, base)
        assert row["caco2_class"] == "HIGH"
        assert row["bbb_class"] == "CNS-"
        assert row["estimated_bioavailability_pct"] == 82.0


# ── Nextflow / Snakemake pipeline structure ────────────────────────────────────

class TestPipelineStructure:
    def test_main_nf_has_dsl2(self):
        nf = (ROOT / "main.nf").read_text()
        assert "dsl=2" in nf

    def test_main_nf_aqoe_screen_process(self):
        nf = (ROOT / "main.nf").read_text()
        assert "process AQOE_SCREEN" in nf

    def test_main_nf_aqoe_admet_process(self):
        nf = (ROOT / "main.nf").read_text()
        assert "process AQOE_ADMET" in nf

    def test_main_nf_params_block(self):
        nf = (ROOT / "main.nf").read_text()
        assert "params.input" in nf
        assert "params.target" in nf
        assert "params.batch_size" in nf

    def test_nextflow_config_profiles(self):
        cfg = (ROOT / "nextflow.config").read_text()
        assert "profiles" in cfg
        assert "cluster" in cfg
        assert "docker" in cfg

    def test_snakefile_has_all_rule(self):
        sf = (ROOT / "Snakefile").read_text()
        assert "rule all:" in sf

    def test_snakefile_aqoe_screen_rule(self):
        sf = (ROOT / "Snakefile").read_text()
        assert "rule aqoe_screen:" in sf

    def test_snakefile_aqoe_admet_rule(self):
        sf = (ROOT / "Snakefile").read_text()
        assert "rule aqoe_admet:" in sf

    def test_config_yaml_aqoe_section(self):
        import yaml
        try:
            import yaml as _yaml
        except ImportError:
            pytest.skip("PyYAML not installed")
        cfg = _yaml.safe_load((ROOT / "config.yaml").read_text())
        assert "aqoe" in cfg
        assert "base_url" in cfg["aqoe"]
        assert "batch_size" in cfg["aqoe"]
