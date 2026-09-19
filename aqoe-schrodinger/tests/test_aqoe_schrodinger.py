"""
pytest — AQOE Schrödinger integration tests (27 tests).
All tests use injectable http_fn — no live AQOE server or Schrödinger license required.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

ROOT    = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# ── file existence ────────────────────────────────────────────────────────────

class TestFileExistence:
    def test_aqoe_http_exists(self):
        assert (ROOT / "aqoe_http.py").is_file()

    def test_aqoe_prefilter_exists(self):
        assert (ROOT / "aqoe_prefilter.py").is_file()

    def test_aqoe_canvas_exists(self):
        assert (ROOT / "aqoe_canvas.py").is_file()

    def test_run_glide_sh_exists(self):
        assert (ROOT / "run_aqoe_glide.sh").is_file()

    def test_readme_exists(self):
        assert (ROOT / "README.md").is_file()


# ── aqoe_http ─────────────────────────────────────────────────────────────────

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
        """K-320 (19.09.2026, партнер): "онови інтеграційні додатки до
        шрьодінгеру та інші" -- same X-AQOE-Engine-Mode per-request
        header K-319 wired into aqoe-cli/mcp_server."""
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="STARTER-001", http_fn=_fn, engine="wasm_unlimited").screen(["C"])
        assert captured.get("X-AQOE-Engine-Mode") == "wasm_unlimited"

    def test_engine_header_absent_by_default(self):
        captured = {}
        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"hits": []})
        AqoeHttpClient(api_key="STARTER-001", http_fn=_fn).screen(["C"])
        assert "X-AQOE-Engine-Mode" not in captured


# ── aqoe_prefilter ────────────────────────────────────────────────────────────

from aqoe_prefilter import run_prefilter, _parse_sdf, _write_sdf, _extract_smiles_from_record

SAMPLE_SDF = """\
compound1
     RDKit          2D

  2  1  0  0  0  0  0  0  0  0999 V2000
    0.0000    0.0000    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
    1.2990    0.7500    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
  1  2  1  0
M  END
>  <SMILES>
CCO

>  <NAME>
ethanol

$$$$
compound2
     RDKit          2D

  6  6  0  0  0  0  0  0  0  0999 V2000
    1.2990    0.7500    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
    1.2990   -0.7500    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
    0.0000   -1.5000    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
   -1.2990   -0.7500    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
   -1.2990    0.7500    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
    0.0000    1.5000    0.0000 C   0  0  0  0  0  0  0  0  0  0  0  0
  1  2  1  0
  2  3  2  0
  3  4  1  0
  4  5  2  0
  5  6  1  0
  6  1  2  0
M  END
>  <SMILES>
c1ccccc1

>  <NAME>
benzene

$$$$
"""


class TestPrefilter:
    def _mock_screen(self, compounds_fn=None):
        """Mock that returns all input compounds as hits.

        2026-08-22 fix: "score" is not a real /pharma/screen-smiles hit
        field (api/routes/pharma.py's ScreenHit) -- this mock used to
        encode the same wrong assumption as the real bug it should have
        caught (AQOE_Score was always "" in the real output SDF, silently
        defeating this script's whole "prefilter before expensive Glide
        docking" purpose). Real, always-present ranking field is
        candidate_score.
        """
        def _fn(method, url, headers, body):
            if not body:  # health check
                return 200, json.dumps({"status": "ok"})
            b = json.loads(body)
            compounds = b.get("compounds", [])
            hits = [{"smiles": s, "candidate_score": 0.9 - i*0.1, "rank": i+1}
                    for i, s in enumerate(compounds)]
            return 200, json.dumps({"hits": hits})
        return _fn

    def test_parse_sdf_count(self, tmp_path):
        sdf = tmp_path / "test.sdf"
        sdf.write_text(SAMPLE_SDF)
        records = _parse_sdf(str(sdf))
        assert len(records) == 2

    def test_parse_sdf_extracts_smiles_prop(self, tmp_path):
        sdf = tmp_path / "test.sdf"
        sdf.write_text(SAMPLE_SDF)
        records = _parse_sdf(str(sdf))
        assert records[0]["props"]["SMILES"] == "CCO"
        assert records[1]["props"]["SMILES"] == "c1ccccc1"

    def test_extract_smiles_from_smiles_prop(self, tmp_path):
        sdf = tmp_path / "test.sdf"
        sdf.write_text(SAMPLE_SDF)
        records = _parse_sdf(str(sdf))
        assert _extract_smiles_from_record(records[0]) == "CCO"

    def test_prefilter_writes_sdf(self, tmp_path):
        sdf = tmp_path / "in.sdf"
        sdf.write_text(SAMPLE_SDF)
        out = tmp_path / "out.sdf"
        total, hits = run_prefilter(
            str(sdf), str(out), http_fn=self._mock_screen()
        )
        assert out.is_file()
        assert total == 2
        assert hits > 0

    def test_prefilter_engine_reaches_screen_call(self, tmp_path):
        """K-320: engine= passed to run_prefilter() must reach the real
        /pharma/screen-smiles request as X-AQOE-Engine-Mode."""
        sdf = tmp_path / "in.sdf"
        sdf.write_text(SAMPLE_SDF)
        out = tmp_path / "out.sdf"
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return self._mock_screen()(method, url, headers, body)

        run_prefilter(str(sdf), str(out), http_fn=_fn, engine="wasm_unlimited")
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_prefilter_adds_aqoe_score(self, tmp_path):
        sdf = tmp_path / "in.sdf"
        sdf.write_text(SAMPLE_SDF)
        out = tmp_path / "out.sdf"
        run_prefilter(str(sdf), str(out), http_fn=self._mock_screen())
        content = out.read_text()
        assert "AQOE_Score" in content
        # Regression test for the real 2026-08-22 bug: AQOE_Score used to
        # read a nonexistent field and was always ">AQOE_Score>\n\n"
        # (empty value) for every real hit -- checking the property name
        # alone would not have caught that.
        assert ">  <AQOE_Score>\n0." in content

    def test_prefilter_sorts_by_real_score_not_arrival_order(self, tmp_path):
        """The script's whole purpose is picking the BEST-scoring hits for
        expensive downstream Glide docking -- if AQOE_Score is always
        empty, the sort is a no-op and it silently keeps arrival order
        instead. Give the second compound (benzene) the higher score and
        confirm it sorts first."""
        sdf = tmp_path / "in.sdf"
        sdf.write_text(SAMPLE_SDF)
        out = tmp_path / "out.sdf"

        def _fn(method, url, headers, body):
            if not body:
                return 200, json.dumps({"status": "ok"})
            b = json.loads(body)
            compounds = b.get("compounds", [])
            # reverse-rank: last input compound gets the highest score
            hits = [{"smiles": s, "candidate_score": 0.1 + 0.8 * i}
                    for i, s in enumerate(compounds)]
            return 200, json.dumps({"hits": hits})

        run_prefilter(str(sdf), str(out), http_fn=_fn)
        records = _parse_sdf(str(out))
        assert records[0]["props"]["AQOE_Score"] == str(0.1 + 0.8 * 1)

    def test_prefilter_adds_aqoe_target(self, tmp_path):
        sdf = tmp_path / "in.sdf"
        sdf.write_text(SAMPLE_SDF)
        out = tmp_path / "out.sdf"
        run_prefilter(str(sdf), str(out), target="EGFR", http_fn=self._mock_screen())
        content = out.read_text()
        assert "EGFR" in content

    def test_prefilter_server_unreachable(self, tmp_path):
        def _fn(method, url, headers, body):
            return 503, "unavailable"
        sdf = tmp_path / "in.sdf"
        sdf.write_text(SAMPLE_SDF)
        out = tmp_path / "out.sdf"
        with pytest.raises(RuntimeError, match="unreachable"):
            run_prefilter(str(sdf), str(out), http_fn=_fn)

    def test_write_sdf_roundtrip(self, tmp_path):
        sdf_in = tmp_path / "in.sdf"
        sdf_in.write_text(SAMPLE_SDF)
        records = _parse_sdf(str(sdf_in))
        sdf_out = tmp_path / "out.sdf"
        _write_sdf(records, str(sdf_out))
        assert sdf_out.is_file()
        recovered = _parse_sdf(str(sdf_out))
        assert len(recovered) == len(records)


# ── aqoe_canvas ───────────────────────────────────────────────────────────────

from aqoe_canvas import run_canvas, _find_smiles_col, _ADMET_MAP


class TestCanvas:
    def _mock(self):
        # 2026-08-21: mock now uses the REAL /pharma/admet-smiles field
        # names (api/routes/pharma.py) -- the old mock ("absorption",
        # "distribution", "toxicity", "logP", "bbb_penetration", etc.)
        # encoded the same wrong assumption as the real bug this fixes:
        # 10 of 11 of those keys never existed in the real response, so
        # every AQOE_* column except AQOE_hERG_Risk was silently written
        # empty on every real call.
        def _fn(method, url, headers, body):
            if not body:
                return 200, json.dumps({"status": "ok"})
            data = {
                "caco2_class": "HIGH", "vd_l_kg": 0.60,
                "metabolic_stability": "MEDIUM", "excretion_route": "RENAL",
                "hepatotoxicity_risk": "LOW", "estimated_bioavailability_pct": 82.0,
                "herg_risk": "LOW", "bbb_class": "CNS-",
            }
            return 200, json.dumps(data)
        return _fn

    def test_find_smiles_col_found(self):
        assert _find_smiles_col(["Title", "SMILES", "MW"]) == "SMILES"

    def test_find_smiles_col_lowercase(self):
        assert _find_smiles_col(["smiles", "Name"]) == "smiles"

    def test_find_smiles_col_not_found(self):
        assert _find_smiles_col(["Name", "MW"]) is None

    def test_canvas_engine_reaches_admet_call(self, tmp_path):
        """K-320: engine= passed to run_canvas() must reach the real
        /pharma/admet-smiles request as X-AQOE-Engine-Mode."""
        in_csv = tmp_path / "canvas.csv"
        in_csv.write_text("SMILES,Name\nCCO,ethanol\n")
        out_csv = tmp_path / "out.csv"
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return self._mock()(method, url, headers, body)

        run_canvas(str(in_csv), str(out_csv), http_fn=_fn, engine="rust_native")
        assert any(h.get("X-AQOE-Engine-Mode") == "rust_native" for h in captured_headers)

    def test_canvas_writes_csv(self, tmp_path):
        in_csv = tmp_path / "canvas.csv"
        in_csv.write_text("SMILES,Name\nCCO,ethanol\nc1ccccc1,benzene\n")
        out = tmp_path / "enriched.csv"
        n = run_canvas(str(in_csv), str(out), http_fn=self._mock())
        assert n == 2
        assert out.is_file()

    def test_canvas_adds_aqoe_columns(self, tmp_path):
        in_csv = tmp_path / "canvas.csv"
        in_csv.write_text("SMILES,Name\nCCO,ethanol\n")
        out = tmp_path / "enriched.csv"
        run_canvas(str(in_csv), str(out), http_fn=self._mock())
        with open(out, newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 1
        assert "AQOE_Absorption" in rows[0]
        assert "AQOE_hERG_Risk" in rows[0]
        assert "AQOE_LogP" not in rows[0]  # dropped -- never real data

    def test_canvas_columns_have_real_values_not_blank(self, tmp_path):
        in_csv = tmp_path / "canvas.csv"
        in_csv.write_text("SMILES,Name\nCCO,ethanol\n")
        out = tmp_path / "enriched.csv"
        run_canvas(str(in_csv), str(out), http_fn=self._mock())
        with open(out, newline="") as f:
            rows = list(csv.DictReader(f))
        assert rows[0]["AQOE_Absorption"] == "HIGH"
        assert rows[0]["AQOE_hERG_Risk"] == "LOW"
        assert rows[0]["AQOE_BBB"] == "CNS-"
        assert rows[0]["AQOE_Bioavailability"] == "82.0"

    def test_canvas_preserves_original_cols(self, tmp_path):
        in_csv = tmp_path / "canvas.csv"
        in_csv.write_text("SMILES,MW,IC50\nCCO,46.07,12.5\n")
        out = tmp_path / "enriched.csv"
        run_canvas(str(in_csv), str(out), http_fn=self._mock())
        with open(out, newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert rows[0]["MW"] == "46.07"
        assert rows[0]["IC50"] == "12.5"

    def test_canvas_no_smiles_col_raises(self, tmp_path):
        in_csv = tmp_path / "bad.csv"
        in_csv.write_text("Name,MW\naspirin,180\n")
        out = tmp_path / "out.csv"
        with pytest.raises(RuntimeError, match="No SMILES column"):
            run_canvas(str(in_csv), str(out), http_fn=self._mock())

    def test_run_glide_sh_has_aqoe_prefilter(self):
        content = (ROOT / "run_aqoe_glide.sh").read_text()
        assert "aqoe_prefilter.py" in content

    def test_run_glide_sh_has_glide_sp(self):
        content = (ROOT / "run_aqoe_glide.sh").read_text()
        assert "glide" in content.lower()
        assert "SP" in content


# ── new file existence (maestro + fep) ───────────────────────────────────────

class TestFileExistenceMaestroFep:
    def test_aqoe_maestro_exists(self):
        assert (ROOT / "aqoe_maestro.py").is_file()

    def test_aqoe_fep_exists(self):
        assert (ROOT / "aqoe_fep.py").is_file()

    def test_run_fep_sh_exists(self):
        assert (ROOT / "run_aqoe_fep.sh").is_file()


# ── MaestroClient ─────────────────────────────────────────────────────────────

from aqoe_maestro import MaestroClient


class TestMaestroClient:
    def _mock(self, responses: Dict):
        """responses: {url_substring: (status, body_str)}"""
        def _fn(method, url, headers, body):
            for key, val in responses.items():
                if key in url:
                    return val
            return 404, json.dumps({"error": "not found"})
        return _fn

    def test_health_true(self):
        client = MaestroClient(
            http_fn=self._mock({"/health": (200, json.dumps({"status": "ok"}))})
        )
        assert client.health() is True

    def test_health_false_on_503(self):
        client = MaestroClient(
            http_fn=self._mock({"/health": (503, "")})
        )
        assert client.health() is False

    def test_health_false_wrong_status_field(self):
        client = MaestroClient(
            http_fn=self._mock({"/health": (200, json.dumps({"status": "degraded"}))})
        )
        assert client.health() is False

    def test_bearer_token_sent_in_header(self):
        captured: Dict[str, str] = {}

        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"status": "ok"})

        MaestroClient(auth_token="my_secret_token", http_fn=_fn).health()
        assert captured.get("Authorization") == "Bearer my_secret_token"

    def test_no_auth_header_when_no_token(self):
        captured: Dict[str, str] = {}

        def _fn(method, url, headers, body):
            captured.update(headers)
            return 200, json.dumps({"status": "ok"})

        MaestroClient(auth_token="", http_fn=_fn).health()
        assert "Authorization" not in captured

    def test_list_jobs_returns_list(self):
        jobs = [{"job_id": "j1", "status": "completed"}]
        client = MaestroClient(
            http_fn=self._mock({"/jobs": (200, json.dumps({"jobs": jobs}))})
        )
        result = client.list_jobs()
        assert isinstance(result, list)
        assert result[0]["job_id"] == "j1"

    def test_submit_glide_job_returns_job_id(self):
        client = MaestroClient(
            http_fn=self._mock({"/jobs": (201, json.dumps({"job_id": "glide_001"}))})
        )
        jid = client.submit_glide_job("library.sdf", "receptor.zip")
        assert jid == "glide_001"

    def test_submit_glide_job_raises_on_error(self):
        client = MaestroClient(
            http_fn=self._mock({"/jobs": (500, json.dumps({"error": "internal"}))})
        )
        with pytest.raises(RuntimeError, match="Glide job submission failed"):
            client.submit_glide_job("lib.sdf", "grid.zip")

    def test_submit_fep_job_returns_job_id(self):
        client = MaestroClient(
            http_fn=self._mock({"/jobs": (201, json.dumps({"job_id": "fep_001"}))})
        )
        jid = client.submit_fep_job({"reference_smiles": "CCO", "perturbations": []})
        assert jid == "fep_001"

    def test_get_results_returns_list(self):
        results = [{"edge_name": "ref_to_cpd001", "ddg_kcal": -1.5}]

        def _fn(method, url, headers, body):
            return 200, json.dumps({"results": results})

        client = MaestroClient(http_fn=_fn)
        r = client.get_results("fep_001")
        assert len(r) == 1
        assert r[0]["edge_name"] == "ref_to_cpd001"

    def test_cancel_job_returns_true_on_204(self):
        def _fn(method, url, headers, body):
            return 204, ""

        client = MaestroClient(http_fn=_fn)
        assert client.cancel_job("fep_001") is True

    def test_poll_job_returns_completed_on_first_check(self):
        def _fn(method, url, headers, body):
            return 200, json.dumps({"job_id": "j1", "status": "completed", "progress": 100})

        client = MaestroClient(http_fn=_fn)
        status = client.poll_job("j1", timeout_s=5.0, poll_interval_s=0.001)
        assert status == "completed"


# ── FepMap ─────────────────────────────────────────────────────────────────────

from aqoe_fep import (
    FepMap,
    FepPerturbation,
    build_fep_map,
    fep_map_to_payload,
    parse_fep_results,
    run_aqoe_fep_pipeline,
)

_REF_SMILES = "c1ccc2c(c1)cc(nc2N)Nc1ncnc2c1cccc2"  # imatinib scaffold
_CAND_SMILES = ["CCO", "c1ccccc1", "CC(=O)O", "NC1=CC=CC=C1", "OC1=CC=CC=C1"]


class TestFepMap:
    def test_build_fep_map_correct_count(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES)
        assert len(fmap.perturbations) == len(_CAND_SMILES)

    def test_build_fep_map_max_edges_cap(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES, max_edges=3)
        assert len(fmap.perturbations) == 3

    def test_build_fep_map_reference_preserved(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES, reference_name="imat")
        assert fmap.reference_smiles == _REF_SMILES
        assert fmap.reference_name == "imat"

    def test_build_fep_map_edge_naming_pattern(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES, reference_name="ref")
        assert fmap.perturbations[0].edge_name == "ref_to_cpd001"
        assert fmap.perturbations[2].edge_name == "ref_to_cpd003"

    def test_fep_map_payload_has_reference_smiles(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES[:2])
        payload = fep_map_to_payload(fmap)
        assert payload["reference_smiles"] == _REF_SMILES

    def test_fep_map_payload_perturbations_list(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES[:2])
        payload = fep_map_to_payload(fmap)
        assert len(payload["perturbations"]) == 2
        assert payload["perturbations"][0]["to_smiles"] == _CAND_SMILES[0]

    def test_parse_results_sorted_ascending_ddg(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES[:3])
        raw = [
            {"edge_name": "ref_to_cpd001", "ddg_kcal": 0.5, "ddg_err": 0.3},
            {"edge_name": "ref_to_cpd002", "ddg_kcal": -1.8, "ddg_err": 0.2},
            {"edge_name": "ref_to_cpd003", "ddg_kcal": -0.3, "ddg_err": 0.4},
        ]
        rows = parse_fep_results(raw, fmap)
        assert rows[0]["ddg_kcal"] == -1.8
        assert rows[1]["ddg_kcal"] == -0.3
        assert rows[2]["ddg_kcal"] == 0.5

    def test_parse_results_failed_edges_last(self):
        fmap = build_fep_map(_REF_SMILES, _CAND_SMILES[:2])
        raw = [{"edge_name": "ref_to_cpd001", "ddg_kcal": -1.0}]
        rows = parse_fep_results(raw, fmap)
        assert rows[0]["status"] == "ok"
        assert rows[1]["status"] == "failed"


# ── FEP pipeline ───────────────────────────────────────────────────────────────

_CSV_ROWS = [
    "SMILES,Name,MW",
    "CCO,ethanol,46.07",
    "c1ccccc1,benzene,78.11",
    "CC(=O)O,acetic_acid,60.05",
    "NC1=CC=CC=C1,aniline,93.13",
    "OC1=CC=CC=C1,phenol,94.11",
]

_FEP_RESULTS_RAW = [
    {"edge_name": "ref_to_cpd001", "ddg_kcal": -1.2, "ddg_err": 0.3, "convergence": "good"},
    {"edge_name": "ref_to_cpd002", "ddg_kcal": -0.5, "ddg_err": 0.4, "convergence": "ok"},
    {"edge_name": "ref_to_cpd003", "ddg_kcal": 0.8, "ddg_err": 0.5, "convergence": "ok"},
]


def _aqoe_mock_fn(health_ok: bool = True, hits_count: int = 3):
    # aqoe_http.screen() sends compounds as List[str] (plain SMILES strings)
    def _fn(method, url, headers, body):
        if not body:
            return (200, json.dumps({"status": "ok"})) if health_ok else (503, "down")
        b = json.loads(body)
        compounds = b.get("compounds", [])  # list of SMILES strings
        # candidate_score (not "score") is the real ScreenHit field --
        # aqoe_fep.py doesn't read a score field at all (it trusts the
        # server's own ranking and takes hits[:max_fep_edges]), so this
        # was never an active bug here, just a misleading mock.
        hits = [
            {"smiles": smi, "candidate_score": 0.9 - i * 0.1, "rank": i + 1}
            for i, smi in enumerate(compounds[:hits_count])
        ]
        return 200, json.dumps({"hits": hits})
    return _fn


def _maestro_mock_fn():
    def _fn(method, url, headers, body):
        if "/health" in url:
            return 200, json.dumps({"status": "ok", "version": "2023.4"})
        if "/results" in url:
            return 200, json.dumps({"results": _FEP_RESULTS_RAW})
        if method == "POST" and "/jobs" in url:
            return 201, json.dumps({"job_id": "fep_job_001"})
        if method == "GET" and "/jobs/" in url:
            return 200, json.dumps({"job_id": "fep_job_001", "status": "completed", "progress": 100})
        if method == "DELETE" and "/jobs/" in url:
            return 204, ""
        return 404, json.dumps({"error": "not found"})
    return _fn


class TestFepPipeline:
    def _run(self, tmp_path, aqoe_fn=None, maestro_fn=None, hits_count=3):
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "fep_results.csv"
        return run_aqoe_fep_pipeline(
            candidates_csv=str(csv_file),
            reference_smiles=_REF_SMILES,
            target="EGFR",
            top_hits=hits_count,
            max_fep_edges=5,
            output_csv=str(out_csv),
            _aqoe_http_fn=aqoe_fn or _aqoe_mock_fn(hits_count=hits_count),
            _maestro_http_fn=maestro_fn or _maestro_mock_fn(),
        ), out_csv

    def test_no_smiles_col_raises(self, tmp_path):
        csv_file = tmp_path / "bad.csv"
        csv_file.write_text("Name,MW\naspirin,180\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="No SMILES column"):
            run_aqoe_fep_pipeline(
                candidates_csv=str(csv_file),
                reference_smiles=_REF_SMILES,
                _aqoe_http_fn=_aqoe_mock_fn(),
                _maestro_http_fn=_maestro_mock_fn(),
            )

    def test_aqoe_unreachable_raises(self, tmp_path):
        csv_file = tmp_path / "cands.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        with pytest.raises(RuntimeError, match="unreachable"):
            run_aqoe_fep_pipeline(
                candidates_csv=str(csv_file),
                reference_smiles=_REF_SMILES,
                _aqoe_http_fn=_aqoe_mock_fn(health_ok=False),
                _maestro_http_fn=_maestro_mock_fn(),
            )

    def test_no_hits_status_returned(self, tmp_path):
        summary, _ = self._run(tmp_path, aqoe_fn=_aqoe_mock_fn(hits_count=0), hits_count=0)
        assert summary["status"] == "no_hits"

    def test_engine_reaches_aqoe_screen_call(self, tmp_path):
        """K-320: engine= passed to run_aqoe_fep_pipeline() must reach
        the AQOE pre-screen request (not the Maestro/FEP+ calls, which
        are a separate system) as X-AQOE-Engine-Mode."""
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "fep_results.csv"
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn()(method, url, headers, body)

        run_aqoe_fep_pipeline(
            candidates_csv=str(csv_file),
            reference_smiles=_REF_SMILES,
            target="EGFR",
            max_fep_edges=5,
            output_csv=str(out_csv),
            _aqoe_http_fn=_fn,
            _maestro_http_fn=_maestro_mock_fn(),
            engine="wasm",
        )
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm" for h in captured_headers)

    def test_pipeline_job_id_in_summary(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary.get("job_id") == "fep_job_001"

    def test_pipeline_total_candidates_count(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["total_candidates"] == 5

    def test_pipeline_aqoe_hits_count(self, tmp_path):
        summary, _ = self._run(tmp_path, hits_count=3)
        assert summary["aqoe_hits"] == 3

    def test_pipeline_writes_output_csv(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        assert out_csv.is_file()

    def test_pipeline_csv_has_required_columns(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        with open(out_csv, newline="", encoding="utf-8") as fh:
            header = next(csv.reader(fh))
        for col in ("rank", "candidate_smiles", "ddg_kcal", "ddg_err"):
            assert col in header, f"Missing column: {col}"

    def test_pipeline_best_ddg_in_summary(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["best_ddg_kcal"] == -1.2

    def test_pipeline_completed_edges_count(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["completed_edges"] == len(_FEP_RESULTS_RAW)
