"""Real execute()-level tests for aqoe-knime — actually runs the node logic.

2026-08-04: `test_aqoe_knime.py` is honestly labeled "structural... no KNIME
runtime needed" and never claims to exercise runtime behaviour, but that
also means `AqoeScreenNode.execute()` / `AqoeAdmetNode.execute()` -- the
actual SMILES-column extraction, HTTP payload building, dict-lookup
join, and `pd.concat` column assembly -- had never been runtime-verified
even once. The real KNIME SDK (`knime.extension`) isn't pip-installable
outside the KNIME Analytics Platform, so this stubs the minimal surface
`knime_extension.py` actually touches (decorators as no-ops, parameter
descriptors as plain attribute holders, `Table.from_pandas` returning the
DataFrame itself) and exercises the real classes end-to-end.
"""
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))


def _install_knext_stub():
    knime_pkg = types.ModuleType("knime")
    knext = types.ModuleType("knime.extension")

    def _identity_decorator_factory(*args, **kwargs):
        def _decorator(cls_or_fn):
            return cls_or_fn
        return _decorator

    knext.node = _identity_decorator_factory
    knext.input_table = _identity_decorator_factory
    knext.output_table = _identity_decorator_factory
    knext.category = lambda **kw: MagicMock()

    class _Param:
        def __init__(self, *args, default_value=None, **kwargs):
            self.default_value = default_value

    knext.ColumnParameter = _Param
    knext.StringParameter = _Param
    knext.IntParameter = _Param
    knext.BoolParameter = _Param
    knext.column_is_string = MagicMock()

    knext.NodeType = types.SimpleNamespace(MANIPULATOR="MANIPULATOR")
    knext.Column = lambda *a, **k: MagicMock()
    knext.double = lambda: MagicMock()
    knext.string = lambda: MagicMock()

    class _Table:
        @staticmethod
        def from_pandas(df, exec_context):
            return df  # real DataFrame, so tests can assert on it directly

    knext.Table = _Table

    knime_pkg.extension = knext
    sys.modules["knime"] = knime_pkg
    sys.modules["knime.extension"] = knext


_install_knext_stub()

import knime_extension as ke  # noqa: E402  (must follow stub installation)


class _FakeInputTable:
    """Mimics KNIME's input_table.to_pyarrow().to_pandas() chain."""
    def __init__(self, df: pd.DataFrame):
        self._df = df

    def to_pyarrow(self):
        return self

    def to_pandas(self):
        return self._df


class TestAqoeScreenNodeExecute:
    def _make_node(self):
        node = ke.AqoeScreenNode()
        node.smiles_col = "smiles"
        node.target_protein = "EGFR"
        node.top_hits = 10
        node.apply_lipinski = False
        node.base_url = "http://localhost:8000"
        node.api_key = "aqoe_test_key"
        node.timeout_sec = 30
        return node

    def test_execute_posts_to_the_real_pharma_endpoint_with_correct_fields(self):
        # 2026-08-21: mock uses the REAL /pharma/screen-smiles hit_entry
        # field names (api/routes/pharma.py) -- the old mock ("probability",
        # "qed", "admet_risk", per-hit "engine") encoded the same wrong
        # assumption as the real bug this fixes (K-36/K-35): none of those
        # keys exist on a real hit, so every one silently fell back to its
        # default (0.0/"") on every real call.
        node = self._make_node()
        df = pd.DataFrame({"smiles": ["CCO", "c1ccccc1"]})
        captured = {}

        def fake_post(url, json=None, headers=None, timeout=None):
            captured["url"] = url
            captured["json"] = json
            captured["headers"] = headers
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.json.return_value = {
                "quantum_engine": "O(1)",
                "hits": [
                    {"smiles": "CCO", "candidate_score": 0.9, "ic50_nm": 120.0,
                     "qed_score": 0.7, "herg_risk": "LOW"},
                ],
            }
            return resp

        with patch.object(ke.requests, "post", side_effect=fake_post):
            result = node.execute(MagicMock(), _FakeInputTable(df))

        assert captured["url"] == "http://localhost:8000/api/v1/pharma/screen-smiles"
        assert captured["json"]["target_protein"] == "EGFR"
        assert captured["json"]["compounds"] == ["CCO", "c1ccccc1"]
        assert captured["headers"]["Authorization"] == "Bearer aqoe_test_key"

        # Real join logic: row for "CCO" gets the real hit, "c1ccccc1" (no
        # matching hit in the fake response) gets the zero-value default row.
        assert isinstance(result, pd.DataFrame)
        assert list(result["smiles"]) == ["CCO", "c1ccccc1"]
        assert result.loc[0, "aqoe_probability"] == pytest.approx(0.9)
        assert result.loc[0, "aqoe_ic50_nm"] == pytest.approx(120.0)
        assert result.loc[0, "aqoe_qed"] == pytest.approx(0.7)
        assert result.loc[0, "aqoe_admet_risk"] == "LOW"
        assert result.loc[0, "aqoe_engine"] == "O(1)"
        assert result.loc[1, "aqoe_probability"] == 0.0
        assert result.loc[1, "aqoe_admet_risk"] == ""
        # engine is a per-batch field (quantum_engine), not per-hit -- both
        # rows get it even though only row 0 matched a real hit
        assert result.loc[1, "aqoe_engine"] == "O(1)"

    def test_execute_survives_api_failure_with_zero_value_rows(self):
        node = self._make_node()
        df = pd.DataFrame({"smiles": ["CCO"]})
        exec_context = MagicMock()

        def fake_post(*a, **k):
            raise ConnectionError("simulated network failure")

        with patch.object(ke.requests, "post", side_effect=fake_post):
            result = node.execute(exec_context, _FakeInputTable(df))

        exec_context.set_warning.assert_called_once()
        assert "AQOE API error" in exec_context.set_warning.call_args.args[0]
        assert result.loc[0, "aqoe_probability"] == 0.0


class TestAqoeAdmetNodeExecute:
    def _make_node(self):
        node = ke.AqoeAdmetNode()
        node.smiles_col = "smiles"
        node.base_url = "http://localhost:8000"
        node.api_key = ""
        node.timeout_sec = 30
        return node

    def test_execute_posts_to_the_real_admet_endpoint(self):
        node = self._make_node()
        df = pd.DataFrame({"smiles": ["CCO"]})
        captured = {}

        def fake_post(url, json=None, headers=None, timeout=None):
            captured["url"] = url
            captured["json"] = json
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.json.return_value = {}
            return resp

        with patch.object(ke.requests, "post", side_effect=fake_post):
            node.execute(MagicMock(), _FakeInputTable(df))

        assert captured["url"] == "http://localhost:8000/api/v1/pharma/admet-smiles"
        assert captured["json"] == {"smiles": "CCO"}

    def test_execute_skips_blank_smiles_without_a_network_call(self):
        node = self._make_node()
        df = pd.DataFrame({"smiles": ["", "  ", "CCO"]})
        call_count = {"n": 0}

        def fake_post(*a, **k):
            call_count["n"] += 1
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.json.return_value = {}
            return resp

        with patch.object(ke.requests, "post", side_effect=fake_post):
            result = node.execute(MagicMock(), _FakeInputTable(df))

        assert call_count["n"] == 1  # only the real "CCO" row hits the network
        assert len(result) == 3
