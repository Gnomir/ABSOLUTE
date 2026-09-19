"""
pytest — AQOE OpenBabel format conversion integration tests (21 tests).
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

    def test_aqoe_openbabel_exists(self):
        assert (ROOT / "aqoe_openbabel.py").is_file()

    def test_run_openbabel_py_exists(self):
        assert (ROOT / "run_aqoe_openbabel.py").is_file()

    def test_readme_exists(self):
        assert (ROOT / "README.md").is_file()


# ── OpenBabelClient ────────────────────────────────────────────────────────────

from aqoe_openbabel import OpenBabelClient

_INCHI_CCO  = "InChI=1S/C2H6O/c1-2-3/h3H,2H2,1H3"
_INCHI_BEN  = "InChI=1S/C6H6/c1-2-4-6-5-3-1/h1-6H"
_SDF_BLOCK  = "\n  Mrv2211 01010000002D\n\n  2  1  0  0  0  0            999 V2000\n    0.0000    0.0000    0.0000 C   0  0\n    1.2990    0.7500    0.0000 O   0  0\n  1  2  1  0  0  0  0\nM  END\n$$$$\n"
_MOL2_BLOCK = "@<TRIPOS>MOLECULE\nethanol\n 3  2  0  0  0\nSMALL\nGASTEIGER\n@<TRIPOS>ATOM\n      1 C1     0.0000    0.0000    0.0000 C.3     1  LIG1        0.0000\n      2 O1     1.2990    0.7500    0.0000 O.3     1  LIG1        0.0000\n@<TRIPOS>BOND\n     1     1     2    1\n@<TRIPOS>SUBSTRUCTURE\n     1 LIG1        1 TEMP              0 ****  ****    0 ROOT\n"


def _ob_mock():
    def _fn(method, url, headers, body):
        if "/health" in url:
            return 200, json.dumps({"status": "ok", "version": "3.1.1"})
        if "/convert" in url and method == "POST":
            b = json.loads(body)
            out_fmt = b.get("output_format", "inchi")
            if out_fmt == "inchi":
                return 200, json.dumps({"result": _INCHI_CCO})
            if out_fmt == "sdf":
                return 200, json.dumps({"result": _SDF_BLOCK})
            if out_fmt == "mol2":
                return 200, json.dumps({"result": _MOL2_BLOCK})
            return 200, json.dumps({"result": b.get("structure", "")})
        if "/batch" in url and method == "POST":
            b = json.loads(body)
            structs = b.get("structures", [])
            out_fmt = b.get("output_format", "inchi")
            if out_fmt == "inchi":
                results = [_INCHI_CCO if i == 0 else _INCHI_BEN for i in range(len(structs))]
            elif out_fmt == "sdf":
                results = [_SDF_BLOCK for _ in structs]
            elif out_fmt == "mol2":
                results = [_MOL2_BLOCK for _ in structs]
            else:
                results = structs[:]
            return 200, json.dumps({"results": results})
        return 404, json.dumps({"error": "not found"})
    return _fn


class TestOpenBabelClient:
    def test_health_true(self):
        client = OpenBabelClient(http_fn=_ob_mock())
        assert client.health() is True

    def test_health_false_on_503(self):
        client = OpenBabelClient(http_fn=lambda m, u, h, b: (503, ""))
        assert client.health() is False

    def test_api_key_sent_in_header(self):
        captured = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        OpenBabelClient(api_key="ob_key_xyz", http_fn=_fn).health()
        assert captured.get("X-API-Key") == "ob_key_xyz"

    def test_no_api_key_when_empty(self):
        captured = {}
        def _fn(m, u, h, b):
            captured.update(h)
            return 200, json.dumps({"status": "ok"})
        OpenBabelClient(api_key="", http_fn=_fn).health()
        assert "X-API-Key" not in captured

    def test_convert_returns_string(self):
        client = OpenBabelClient(http_fn=_ob_mock())
        result = client.convert("CCO", "smiles", "inchi")
        assert isinstance(result, str)
        assert result.startswith("InChI=")

    def test_batch_convert_count(self):
        client = OpenBabelClient(http_fn=_ob_mock())
        results = client.batch_convert(["CCO", "c1ccccc1"], "smiles", "inchi")
        assert len(results) == 2

    def test_batch_empty_returns_empty(self):
        client = OpenBabelClient(http_fn=_ob_mock())
        assert client.batch_convert([], "smiles", "inchi") == []

    def test_smiles_to_sdf_contains_mol_end(self):
        client = OpenBabelClient(http_fn=_ob_mock())
        sdf = client.smiles_to_sdf(["CCO", "c1ccccc1"])
        assert "M  END" in sdf

    def test_smiles_to_inchi_starts_with_inchi(self):
        client = OpenBabelClient(http_fn=_ob_mock())
        inchi = client.smiles_to_inchi("CCO")
        assert inchi.startswith("InChI=")

    def test_smiles_to_mol2_contains_tripos(self):
        client = OpenBabelClient(http_fn=_ob_mock())
        mol2 = client.smiles_to_mol2(["CCO"])
        assert "@<TRIPOS>" in mol2


# ── Combined pipeline ──────────────────────────────────────────────────────────

from run_aqoe_openbabel import run_openbabel_pipeline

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


class TestOpenBabelPipeline:
    def _run(self, tmp_path, aqoe_fn=None, ob_fn=None, formats="inchi"):
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        return run_openbabel_pipeline(
            input_csv=str(csv_file),
            target="EGFR",
            top_hits=3,
            formats=formats,
            output_csv=str(out_csv),
            _aqoe_http_fn=aqoe_fn or _aqoe_mock_fn(),
            _openbabel_http_fn=ob_fn or _ob_mock(),
        ), out_csv

    def test_no_smiles_col_raises(self, tmp_path):
        bad = tmp_path / "bad.csv"
        bad.write_text("Name,MW\naspirin,180\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="No SMILES column"):
            run_openbabel_pipeline(
                input_csv=str(bad),
                _aqoe_http_fn=_aqoe_mock_fn(),
                _openbabel_http_fn=_ob_mock(),
            )

    def test_aqoe_unreachable_raises(self, tmp_path):
        csv_file = tmp_path / "cands.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        with pytest.raises(RuntimeError, match="unreachable"):
            run_openbabel_pipeline(
                input_csv=str(csv_file),
                _aqoe_http_fn=lambda m, u, h, b: (503, "down"),
                _openbabel_http_fn=_ob_mock(),
            )

    def test_pipeline_writes_output_csv(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        assert out_csv.is_file()

    def test_engine_reaches_aqoe_screen_call(self, tmp_path):
        """K-320 (19.09.2026, партнер): engine= passed to
        run_openbabel_pipeline() must reach the AQOE pre-screen request
        as X-AQOE-Engine-Mode."""
        csv_file = tmp_path / "candidates.csv"
        csv_file.write_text("\n".join(_CSV_ROWS), encoding="utf-8")
        out_csv = tmp_path / "results.csv"
        captured_headers = []

        def _fn(method, url, headers, body):
            if body:
                captured_headers.append(headers)
            return _aqoe_mock_fn()(method, url, headers, body)

        run_openbabel_pipeline(
            input_csv=str(csv_file), target="EGFR", top_hits=3,
            output_csv=str(out_csv),
            _aqoe_http_fn=_fn, _openbabel_http_fn=_ob_mock(),
            engine="wasm_unlimited",
        )
        assert any(h.get("X-AQOE-Engine-Mode") == "wasm_unlimited" for h in captured_headers)

    def test_pipeline_csv_has_inchi_col(self, tmp_path):
        _, out_csv = self._run(tmp_path)
        with open(out_csv, newline="", encoding="utf-8") as fh:
            header = next(csv.reader(fh))
        assert "inchi" in header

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

    def test_pipeline_summary_converted(self, tmp_path):
        summary, _ = self._run(tmp_path)
        assert summary["converted"] == 3

    def test_pipeline_sdf_output_written(self, tmp_path):
        _, out_csv = self._run(tmp_path, formats="inchi,sdf")
        sdf_path = tmp_path / "results.sdf"
        assert sdf_path.is_file()
        assert sdf_path.stat().st_size > 0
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
