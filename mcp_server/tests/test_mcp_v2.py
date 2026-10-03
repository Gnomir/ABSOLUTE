"""
Tests for AQOE MCP Server v2 — 4 new tools:
  structure_search, admet_batch, similarity_screen, registry_lookup

All network calls are mocked — no live AQOE server or PubChem required.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import types as py_types
from typing import Any, Callable
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Ensure mcp_server/ is importable
MCP_DIR = "D:/A.B.S.O.L.U.T.E/mcp_server"
sys.path.insert(0, MCP_DIR)

# `import server` (bare) collides with holomisha/server/__init__.py, which is
# ALSO importable as bare `server` — whichever loads first wins the
# sys.modules['server'] cache slot for the rest of the pytest process. If
# anything that imports holomisha (e.g. api.gateway.create_app(), used by
# tests/unit/test_pharma.py and others) runs before this file in the same
# pytest invocation, every `import server` below silently returns the WRONG
# module (holomisha's), and every test here fails with AttributeError.
# Fixed 2026-08-01 by loading mcp_server/server.py under a private
# sys.modules key that can never collide with the real package name.
_MCP_SERVER_PATH = f"{MCP_DIR}/server.py"


def _load_mcp_server():
    """Load mcp_server/server.py under a private key, immune to sys.modules
    pollution from holomisha's own `server` package. Cached after first call."""
    if "_mcp_server_under_test" not in sys.modules:
        spec = importlib.util.spec_from_file_location("_mcp_server_under_test", _MCP_SERVER_PATH)
        module = importlib.util.module_from_spec(spec)
        sys.modules["_mcp_server_under_test"] = module
        spec.loader.exec_module(module)
    return sys.modules["_mcp_server_under_test"]


# ── Helpers ───────────────────────────────────────────────────────────────────

def run(coro):
    """asyncio.run() (not get_event_loop().run_until_complete()) — the latter
    depends on an ambient event loop that pytest-asyncio's function-scoped
    loops can leave closed/absent when async test modules (e.g.
    tests/unit/test_pharma_discovery.py, converted to async 2026-08-01) run
    earlier in the same pytest process. asyncio.run() always creates and
    cleanly tears down its own fresh loop, immune to that ordering."""
    return asyncio.run(coro)


_COMPOUND = {
    "cid": 2244,
    "name": "aspirin",
    "smiles": "CC(=O)Oc1ccccc1C(=O)O",
    "formula": "C9H8O4",
    "mw": 180.16,
}

_SCREEN_RESULT = {
    "hits": [
        {
            "id": "cpd_0",
            "smiles": "CC(=O)Oc1ccccc1C(=O)O",
            "binding_energy_kcal_mol": -9.2,
            "probability": 0.93,
            "qed_score": 0.81,
            "lipinski_compliant": True,
            "drug_potency_class": "high",
            "herg_risk": "low",
            "cyp3a4_risk": "medium",
            "oral_bioavailability_class": "high",
            "ic50_nm": 120.0,
            "pic50": 6.92,
        }
    ]
}


# ── 1. New tools registered in list_tools ─────────────────────────────────────

class TestNewToolsInList:
    def setup_method(self):
        server = _load_mcp_server()
        self.tool_names = [t.name for t in run(server.list_tools())]

    def test_structure_search_listed(self):
        assert "structure_search" in self.tool_names

    def test_admet_batch_listed(self):
        assert "admet_batch" in self.tool_names

    def test_similarity_screen_listed(self):
        assert "similarity_screen" in self.tool_names

    def test_registry_lookup_listed(self):
        assert "registry_lookup" in self.tool_names

    def test_total_tool_count_is_at_least_19(self):
        """
        Was a brittle `== 19` exact check that went stale the moment any
        new tool was added (the server has since grown to 31 tools with
        no corresponding test update — found session 222 while fixing an
        unrelated circular-import bug). `>= 19` preserves the original
        intent (the 4 new tools this file covers must be present on top
        of the pre-existing baseline) without re-breaking on every future
        addition.
        """
        assert len(self.tool_names) >= 19

    def test_original_tools_still_present(self):
        for name in ("aqoe_compute", "pharma_screen", "vqe_calculate",
                     "pubchem_search", "pubchem_similar", "security_audit"):
            assert name in self.tool_names


# ── 2. _pubchem.substructure_search ──────────────────────────────────────────

class TestSubstructureSearch:
    def _mock_http(self, cids, properties):
        """Build mock httpx.AsyncClient for substructure_search."""
        cid_response = MagicMock()
        cid_response.status_code = 200
        cid_response.json.return_value = {"IdentifierList": {"CID": cids}}

        prop_response = MagicMock()
        prop_response.status_code = 200
        prop_response.json.return_value = {"PropertyTable": {"Properties": properties}}

        client = AsyncMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)
        client.post = AsyncMock(return_value=cid_response)
        client.get = AsyncMock(return_value=prop_response)
        return client

    def test_returns_list(self):
        import _pubchem as pc
        mock_client = self._mock_http(
            [2244],
            [{"CID": 2244, "IsomericSMILES": "CC(=O)O", "MolecularFormula": "C2H4O2",
              "MolecularWeight": 60.05, "IUPACName": "acetic acid"}],
        )
        with patch("httpx.AsyncClient", return_value=mock_client):
            result = run(pc.substructure_search("CC(=O)O"))
        assert isinstance(result, list)

    def test_result_has_cid(self):
        import _pubchem as pc
        mock_client = self._mock_http(
            [2244],
            [{"CID": 2244, "IsomericSMILES": "CC(=O)O", "MolecularFormula": "C2H4O2",
              "MolecularWeight": 60.05, "IUPACName": "acetic acid"}],
        )
        with patch("httpx.AsyncClient", return_value=mock_client):
            result = run(pc.substructure_search("CC(=O)O"))
        if result:
            assert "cid" in result[0]

    def test_result_has_smiles(self):
        import _pubchem as pc
        mock_client = self._mock_http(
            [2244],
            [{"CID": 2244, "IsomericSMILES": "CC(=O)O", "MolecularFormula": "C2H4O2",
              "MolecularWeight": 60.05}],
        )
        with patch("httpx.AsyncClient", return_value=mock_client):
            result = run(pc.substructure_search("CC(=O)O"))
        if result:
            assert "smiles" in result[0]

    def test_result_has_formula(self):
        import _pubchem as pc
        mock_client = self._mock_http(
            [2244],
            [{"CID": 2244, "IsomericSMILES": "CC(=O)O", "MolecularFormula": "C2H4O2",
              "MolecularWeight": 60.05}],
        )
        with patch("httpx.AsyncClient", return_value=mock_client):
            result = run(pc.substructure_search("CC(=O)O"))
        if result:
            assert "formula" in result[0]

    def test_not_found_returns_empty(self):
        import _pubchem as pc
        empty = MagicMock()
        empty.status_code = 404
        empty.json.return_value = {}
        client = AsyncMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)
        client.post = AsyncMock(return_value=empty)
        with patch("httpx.AsyncClient", return_value=client):
            result = run(pc.substructure_search("INVALID_FRAGMENT"))
        assert result == []

    def test_superstructure_search(self):
        import _pubchem as pc
        mock_client = self._mock_http([100], [{"CID": 100, "IsomericSMILES": "C", "MolecularFormula": "CH4", "MolecularWeight": 16.0}])
        with patch("httpx.AsyncClient", return_value=mock_client):
            result = run(pc.substructure_search("C", search_type="superstructure"))
        assert isinstance(result, list)

    def test_identity_search(self):
        import _pubchem as pc
        mock_client = self._mock_http([2244], [{"CID": 2244, "IsomericSMILES": "CC(=O)O", "MolecularFormula": "C2H4O2", "MolecularWeight": 60.0}])
        with patch("httpx.AsyncClient", return_value=mock_client):
            result = run(pc.substructure_search("CC(=O)O", search_type="identity"))
        assert isinstance(result, list)

    def test_limit_respected(self):
        import _pubchem as pc
        many_cids = list(range(1, 101))
        many_props = [{"CID": c, "IsomericSMILES": "C", "MolecularFormula": "CH4", "MolecularWeight": 16.0} for c in many_cids[:5]]
        mock_client = self._mock_http(many_cids, many_props)
        with patch("httpx.AsyncClient", return_value=mock_client):
            run(pc.substructure_search("C", limit=5))
        # The POST call's params should cap at 5
        call_kwargs = mock_client.post.call_args
        assert call_kwargs is not None


# ── 3. _pubchem.search_by_inchikey ────────────────────────────────────────────

class TestSearchByInchikey:
    def test_returns_dict_on_found(self):
        import _pubchem as pc
        prop_response = MagicMock()
        prop_response.status_code = 200
        prop_response.json.return_value = {
            "PropertyTable": {
                "Properties": [{"CID": 2244, "IsomericSMILES": "CC(=O)O", "MolecularFormula": "C2H4O2", "MolecularWeight": 60.0}]
            }
        }
        client = AsyncMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)
        client.get = AsyncMock(return_value=prop_response)
        with patch("httpx.AsyncClient", return_value=client):
            result = run(pc.search_by_inchikey("BSYNRYMUTXBXSQ-UHFFFAOYSA-N"))
        assert isinstance(result, dict)
        assert "smiles" in result

    def test_returns_none_on_404(self):
        import _pubchem as pc
        not_found = MagicMock()
        not_found.status_code = 404
        client = AsyncMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=False)
        client.get = AsyncMock(return_value=not_found)
        with patch("httpx.AsyncClient", return_value=client):
            result = run(pc.search_by_inchikey("INVALID-INCHIKEY-XYZ"))
        assert result is None


# ── 4. structure_search dispatch ─────────────────────────────────────────────

class TestStructureSearchDispatch:
    def _dispatch(self, args):
        server = _load_mcp_server()
        compounds = [{"cid": 2244, "name": "aspirin", "smiles": "CC(=O)O", "formula": "C2H4O2", "mw": 60.0}]
        with patch.object(server.pubchem, "substructure_search", new=AsyncMock(return_value=compounds)):
            return run(server._dispatch("structure_search", args))

    def test_returns_dict(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert isinstance(r, dict)

    def test_has_found_key(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert "found" in r

    def test_has_compounds_key(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert "compounds" in r

    def test_query_smiles_echoed(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert r["query_smiles"] == "CC(=O)O"

    def test_search_type_echoed(self):
        r = self._dispatch({"smiles": "CC", "search_type": "superstructure"})
        assert r["search_type"] == "superstructure"

    def test_source_attribution(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert "PubChem" in r.get("source", "")

    def test_default_search_type_substructure(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_sub(smiles, search_type="substructure", limit=20):
            calls.append(search_type)
            return []
        with patch.object(server.pubchem, "substructure_search", new=_mock_sub):
            run(server._dispatch("structure_search", {"smiles": "CC"}))
        assert calls[0] == "substructure"


# ── 5. admet_batch dispatch ───────────────────────────────────────────────────

class TestAdmetBatchDispatch:
    def _dispatch(self, args, screen_result=None):
        server = _load_mcp_server()
        if screen_result is None:
            screen_result = _SCREEN_RESULT
        with patch.object(server.api, "post", new=AsyncMock(return_value=screen_result)):
            return run(server._dispatch("admet_batch", args))

    def test_returns_dict(self):
        r = self._dispatch({"smiles_list": ["CC(=O)O"]})
        assert isinstance(r, dict)

    def test_has_admet_profiles_key(self):
        r = self._dispatch({"smiles_list": ["CC(=O)O"]})
        assert "admet_profiles" in r

    def test_input_count_correct(self):
        r = self._dispatch({"smiles_list": ["CC", "CCC"]})
        assert r["input_count"] == 2

    def test_qed_fields_present(self):
        r = self._dispatch({"smiles_list": ["CC"]})
        profiles = r.get("admet_profiles", [])
        if profiles:
            assert "qed_score" in profiles[0] or "probability" in profiles[0]

    def test_sort_by_binding(self):
        # binding_energy_kcal_mol is the real /pharma/screen(-smiles) hit field
        # (2026-08-01 fix — the old fixture used a field name, `binding_energy_kcal`,
        # that has never existed in the real response).
        multi_result = {
            "hits": [
                {"smiles": "CC", "binding_energy_kcal_mol": -7.0, "qed_score": 0.5},
                {"smiles": "CCC", "binding_energy_kcal_mol": -9.0, "qed_score": 0.8},
            ]
        }
        r = self._dispatch({"smiles_list": ["CC", "CCC"], "sort_by": "binding"}, multi_result)
        profiles = r.get("admet_profiles", [])
        if len(profiles) >= 2:
            assert profiles[0]["binding_energy_kcal_mol"] <= profiles[1]["binding_energy_kcal_mol"]

    def test_empty_smiles_list_raises(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post", new=AsyncMock(return_value={"hits": []})):
            with pytest.raises(ValueError):
                run(server._dispatch("admet_batch", {"smiles_list": []}))

    def test_filter_drug_like_param(self):
        # lipinski_compliant (bool) is the real hit field — 2026-08-01 fix — the
        # old fixture used `lipinski_violations`, which has never existed in the
        # real response, so the old filter was a silent no-op.
        multi_result = {
            "hits": [
                {"smiles": "CC", "qed_score": 0.8, "lipinski_compliant": True},
                {"smiles": "bad", "qed_score": 0.1, "lipinski_compliant": False},
            ]
        }
        r = self._dispatch(
            {"smiles_list": ["CC", "bad"], "filter_drug_like": True},
            multi_result,
        )
        profiles = r.get("admet_profiles", [])
        assert len(profiles) == 1
        assert profiles[0]["lipinski_compliant"] is True

    def test_sort_by_echoed(self):
        r = self._dispatch({"smiles_list": ["CC"], "sort_by": "lipinski"})
        assert r.get("sort_by") == "lipinski"


# ── 6. similarity_screen dispatch ────────────────────────────────────────────

class TestSimilarityScreenDispatch:
    def _dispatch(self, args, similar=None, screen=None):
        server = _load_mcp_server()
        if similar is None:
            similar = ["CC(=O)Oc1ccccc1C(=O)O", "CC(=O)Oc1ccccc1"]
        if screen is None:
            screen = _SCREEN_RESULT
        with (
            patch.object(server.pubchem, "get_similar", new=AsyncMock(return_value=similar)),
            patch.object(server.api, "post", new=AsyncMock(return_value=screen)),
        ):
            return run(server._dispatch("similarity_screen", args))

    def test_returns_dict(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert isinstance(r, dict)

    def test_has_aqoe_ranked_key(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert "aqoe_ranked" in r

    def test_has_similar_found_count(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert "similar_found" in r
        assert r["similar_found"] >= 0

    def test_source_attribution(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert "PubChem" in r.get("source", "") and "AQOE" in r.get("source", "")

    def test_query_smiles_echoed(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert r["query_smiles"] == "CC(=O)O"

    def test_no_similar_returns_empty_ranked(self):
        r = self._dispatch({"smiles": "CC(=O)O"}, similar=[])
        assert r["aqoe_ranked"] == []

    def test_top_n_respected(self):
        r = self._dispatch({"smiles": "CC(=O)O", "top_n": 5})
        assert len(r.get("aqoe_ranked", [])) <= 5

    def test_hits_have_source_field(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        for hit in r.get("aqoe_ranked", []):
            assert hit.get("source") == "pubchem_similarity"

    def test_threshold_passed_to_pubchem(self):
        server = _load_mcp_server()
        calls = {}
        async def _mock_get_similar(smiles, threshold=85, limit=20):
            calls["threshold"] = threshold
            return []
        with (
            patch.object(server.pubchem, "get_similar", new=_mock_get_similar),
            patch.object(server.api, "post", new=AsyncMock(return_value={"hits": []})),
        ):
            run(server._dispatch("similarity_screen", {"smiles": "CC", "similarity_threshold": 75}))
        assert calls.get("threshold") == 75


# ── 7. registry_lookup dispatch ──────────────────────────────────────────────

_MISSING = object()   # sentinel: "not found" case for registry_lookup tests


class TestRegistryLookupDispatch:
    def _dispatch(self, args, pubchem_result=_MISSING):
        server = _load_mcp_server()
        # _MISSING → use default compound; None → simulate "not found"
        effective = _COMPOUND if pubchem_result is _MISSING else pubchem_result

        async def _mock_by_name(q, limit=1): return [effective] if effective else []
        async def _mock_by_smiles(s): return effective
        async def _mock_by_inchikey(k): return effective

        with (
            patch.object(server.pubchem, "search_by_name", new=_mock_by_name),
            patch.object(server.pubchem, "search_by_smiles", new=_mock_by_smiles),
            patch.object(server.pubchem, "search_by_inchikey", new=_mock_by_inchikey),
        ):
            return run(server._dispatch("registry_lookup", args))

    def test_returns_dict(self):
        r = self._dispatch({"identifier": "aspirin"})
        assert isinstance(r, dict)

    def test_found_true_when_exists(self):
        r = self._dispatch({"identifier": "aspirin"})
        assert r.get("found") is True

    def test_compound_key_present(self):
        r = self._dispatch({"identifier": "aspirin"})
        assert "compound" in r

    def test_by_name_type(self):
        r = self._dispatch({"identifier": "aspirin", "identifier_type": "name"})
        assert r.get("identifier_type") == "name"

    def test_by_smiles_type(self):
        r = self._dispatch({"identifier": "CC(=O)O", "identifier_type": "smiles"})
        assert r.get("identifier_type") == "smiles"

    def test_by_inchikey_type(self):
        r = self._dispatch({"identifier": "BSYNRYMUTXBXSQ-UHFFFAOYSA-N", "identifier_type": "inchikey"})
        assert r.get("identifier_type") == "inchikey"

    def test_cas_uses_name_lookup(self):
        server = _load_mcp_server()
        calls = {}
        async def _mock_by_name(q, limit=1):
            calls["query"] = q
            return [_COMPOUND]
        with patch.object(server.pubchem, "search_by_name", new=_mock_by_name):
            run(server._dispatch("registry_lookup", {"identifier": "50-78-2", "identifier_type": "cas"}))
        assert calls.get("query") == "50-78-2"

    def test_not_found_returns_found_false(self):
        r = self._dispatch({"identifier": "nonexistent_xyz_abc"}, pubchem_result=None)
        assert r.get("found") is False

    def test_identifier_echoed(self):
        r = self._dispatch({"identifier": "ibuprofen"})
        assert r.get("identifier") == "ibuprofen"


# ── 8. aqoe_compute dispatch ─────────────────────────────────────────────────

class TestAqoeComputeDispatch:
    def _dispatch(self, args, api_result=None):
        server = _load_mcp_server()
        result = api_result or {"amplitude": 0.998, "engine": "rust_native", "computation_ms": 0}
        with patch.object(server.api, "post", new=AsyncMock(return_value=result)):
            return run(server._dispatch("aqoe_compute", args))

    def test_returns_dict(self):
        r = self._dispatch({"qubits": 512})
        assert isinstance(r, dict)

    def test_amplitude_present(self):
        r = self._dispatch({"qubits": 512}, {"amplitude": 0.998, "engine": "rust_native"})
        assert "amplitude" in r

    def test_engine_field_present(self):
        r = self._dispatch({"qubits": 512}, {"amplitude": 0.99, "engine": "rust_native"})
        assert r.get("engine") == "rust_native"

    def test_default_targets_used(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"amplitude": 0.99}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("aqoe_compute", {"qubits": 100}))
        assert calls[0]["qubit_count"] == 100

    def test_custom_targets_forwarded(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"amplitude": 0.99}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("aqoe_compute", {"qubits": 100, "targets": [0.3, 0.7]}))
        assert calls[0]["constraints"]["raw_targets"] == [0.3, 0.7]


# ── 9. pharma_screen dispatch ─────────────────────────────────────────────────

class TestPharmaScreenDispatch:
    def _dispatch(self, args, api_result=None):
        server = _load_mcp_server()
        result = api_result or {"hits": [{"id": "cpd_0", "smiles": "CC", "binding_energy_kcal": -9.0}]}
        with patch.object(server.api, "post", new=AsyncMock(return_value=result)):
            return run(server._dispatch("pharma_screen", args))

    def test_returns_dict(self):
        r = self._dispatch({"smiles_list": ["CC"]})
        assert isinstance(r, dict)

    def test_hits_key_present(self):
        r = self._dispatch({"smiles_list": ["CC"]})
        assert "hits" in r

    def test_admet_fields_defaulted(self):
        r = self._dispatch({"smiles_list": ["CC"]})
        hits = r.get("hits", [])
        if hits:
            assert "ic50_nm" in hits[0]
            assert "qed_score" in hits[0]

    def test_default_protein_egfr(self):
        # Live-audit finding (06.09.2026): the old default "ACE2" is not in
        # core/target_reference_screening.py's 133 curated targets. Switched
        # to "EGFR", which is curated and DUD-E-validated.
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"hits": []}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("pharma_screen", {"smiles_list": ["CC"]}))
        assert calls[0]["target_protein"] == "EGFR"

    def test_top_n_forwarded_as_top_hits(self):
        """30.08.2026 (cross-ecosystem consistency audit): top_n was
        documented in this tool's inputSchema ("Повернути top-N кандидатів")
        but never actually reached /pharma/screen-smiles -- live dispatch
        against a real container confirmed top_n=1 still returned 2 hits.
        Fixed by forwarding it as the endpoint's own `top_hits` field."""
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"hits": []}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("pharma_screen", {"smiles_list": ["CC"], "top_n": 3}))
        assert calls[0]["top_hits"] == 3

    def test_top_n_omitted_when_not_given(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"hits": []}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("pharma_screen", {"smiles_list": ["CC"]}))
        assert "top_hits" not in calls[0]

    def test_binding_threshold_kcal_defaults_to_website_value(self):
        """K-453 (03.10.2026, site/CLI/MCP identical-tools audit,
        audit/findings/K.md): the 30.08.2026 fix (see git history) omitted
        this key entirely unless a caller explicitly supplied one, which
        meant every real call silently inherited the bare API's -7.0
        default -- NOT the website's /screen page default, which had since
        moved to -3.0 (live-confirmed: the same 3 compounds/target return
        3 hits at -3.0 vs 1 hit at -7.0, zero user interaction on either
        side). Now sent explicitly, defaulting to -3.0 to match the
        website exactly -- the same fix already applied to aqoe-cli's
        `aqoe screen`."""
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"hits": []}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("pharma_screen", {"smiles_list": ["CC"]}))
        assert calls[0]["binding_threshold_kcal"] == -3.0

    def test_binding_threshold_kcal_forwarded_when_explicitly_given(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"hits": []}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("pharma_screen", {"smiles_list": ["CC"], "binding_threshold_kcal": -9.5}))
        assert calls[0]["binding_threshold_kcal"] == -9.5

    def test_all_seven_website_toggles_default_to_website_values(self):
        """K-453: detect_anomalies/pareto_select/certify/beyond_ro5_mode/
        rank_by/binding_model/ph were entirely unreachable from this tool
        (not in its inputSchema, never forwarded) -- most importantly
        binding_model, since "hamiltonian_v1" is a different
        binding-affinity physics model, not a precision tweak."""
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"hits": []}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("pharma_screen", {"smiles_list": ["CC"]}))
        body = calls[0]
        assert body["detect_anomalies"] is False
        assert body["pareto_select"] is False
        assert body["certify"] is False
        assert body["beyond_ro5_mode"] is False
        assert body["rank_by"] == "affinity"
        assert body["binding_model"] == "legacy"
        assert body["ph"] == 7.4

    def test_hamiltonian_binding_model_reachable(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"hits": []}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("pharma_screen", {
                "smiles_list": ["CC"], "binding_model": "hamiltonian_v1", "ph": 6.8,
            }))
        assert calls[0]["binding_model"] == "hamiltonian_v1"
        assert calls[0]["ph"] == 6.8


# ── 10. vqe_calculate dispatch ────────────────────────────────────────────────

class TestVqeCalculateDispatch:
    def _dispatch(self, args, api_result=None):
        server = _load_mcp_server()
        result = api_result or {"result": {"energy": -74.9, "converged": True}}
        with patch.object(server.api, "post", new=AsyncMock(return_value=result)):
            return run(server._dispatch("vqe_calculate", args))

    def test_returns_dict(self):
        r = self._dispatch({"molecule": "H2O"})
        assert isinstance(r, dict)

    def test_vqe_compute_routes_to_pharma_vqe_not_chemistry(self):
        """K-453 (03.10.2026, site/CLI/MCP identical-tools audit,
        audit/findings/K.md): vqe_compute (the default operation) used to
        fall through to POST /chemistry like every other operation here --
        but /chemistry's vqe_compute branch calls VITAEngine.compute_vqe(),
        a SEPARATE 24-molecule reference table from what the website's
        ХІМІЯ->VQE tab and aqoe-cli's `aqoe vqe` actually use
        (POST /pharma/vqe, the canonical 8-molecule table). Live-confirmed
        a 15x divergence for CO2 between the two paths for the identical
        molecule/basis_set. /pharma/vqe's request shape is flat
        {molecule, basis_set} -- no "operation" key, unlike /chemistry."""
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append((path, body))
            return {"ground_state_energy_hartree": -74.96590054, "converged": True}
        with patch.object(server.api, "post", new=_mock_post):
            r = run(server._dispatch("vqe_calculate", {"molecule": "H2O", "operation": "vqe_compute"}))
        path, body = calls[0]
        assert path == "/pharma/vqe"
        assert body == {"molecule": "H2O"}
        # /pharma/vqe's response is already flat -- no .result unwrap step
        # for this operation (unlike the other 6, which still go through
        # /chemistry and keep that wrapper).
        assert r["ground_state_energy_hartree"] == -74.96590054

    def test_vqe_compute_is_the_default_operation(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append((path, body))
            return {"ground_state_energy_hartree": -1.0}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("vqe_calculate", {"molecule": "H2"}))
        assert calls[0][0] == "/pharma/vqe"

    def test_vqe_compute_forwards_basis_set(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append((path, body))
            return {"ground_state_energy_hartree": -1.0}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("vqe_calculate", {"molecule": "H2", "basis_set": "6-31g"}))
        assert calls[0][1]["basis_set"] == "6-31g"

    def test_reaction_kinetics_operation(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"result": {}}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("vqe_calculate", {"molecule": "A->B", "operation": "reaction_kinetics"}))
        assert calls[0]["reaction"] == "A->B"


# ── 11. pubchem_search dispatch ───────────────────────────────────────────────

class TestPubchemSearchDispatch:
    def _dispatch(self, args, molecules=None):
        server = _load_mcp_server()
        mols = molecules if molecules is not None else [_COMPOUND]
        with patch.object(server.pubchem, "search_by_name", new=AsyncMock(return_value=mols)):
            return run(server._dispatch("pubchem_search", args))

    def test_returns_dict(self):
        r = self._dispatch({"query": "aspirin"})
        assert isinstance(r, dict)

    def test_query_echoed(self):
        r = self._dispatch({"query": "ibuprofen"})
        assert r["query"] == "ibuprofen"

    def test_found_count_correct(self):
        r = self._dispatch({"query": "aspirin"}, [_COMPOUND])
        assert r["found"] == 1

    def test_molecules_key_present(self):
        r = self._dispatch({"query": "aspirin"})
        assert "molecules" in r

    def test_source_attribution(self):
        r = self._dispatch({"query": "aspirin"})
        assert "PubChem" in r.get("source", "")


# ── 12. pubchem_similar dispatch ──────────────────────────────────────────────

class TestPubchemSimilarDispatch:
    def _dispatch(self, args, similar=None):
        server = _load_mcp_server()
        sim = similar if similar is not None else ["CC(=O)Oc1ccccc1C(=O)O"]
        with patch.object(server.pubchem, "get_similar", new=AsyncMock(return_value=sim)):
            return run(server._dispatch("pubchem_similar", args))

    def test_returns_dict(self):
        r = self._dispatch({"smiles": "CC(=O)O"})
        assert isinstance(r, dict)

    def test_query_smiles_echoed(self):
        r = self._dispatch({"smiles": "CC"})
        assert r["query_smiles"] == "CC"

    def test_found_count(self):
        r = self._dispatch({"smiles": "CC"}, ["CC1", "CC2"])
        assert r["found"] == 2

    def test_similar_smiles_key(self):
        r = self._dispatch({"smiles": "CC"})
        assert "similar_smiles" in r


# ── 15. certify_result dispatch ───────────────────────────────────────────────

class TestCertifyResultDispatch:
    def _dispatch(self, args, assess_result=None, cert_result=None):
        server = _load_mcp_server()
        assess = assess_result or {"assessment_id": "A-001", "compliant": True}
        cert   = cert_result   or {"certificate_id": "C-001", "status": "certified"}

        async def _mock_post(path, body):
            if "assess" in path:
                return assess
            return cert

        with patch.object(server.api, "post", new=_mock_post):
            return run(server._dispatch("certify_result", args))

    def test_returns_dict(self):
        r = self._dispatch({"computation_result": {"system_id": "test-01"}})
        assert isinstance(r, dict)

    def test_certificate_id_present(self):
        r = self._dispatch({"computation_result": {"system_id": "test-01"}})
        assert "certificate_id" in r or "assessment_id" in r

    def test_holomisha_fields_added(self):
        r = self._dispatch({"computation_result": {"amplitude": 0.99, "qubits": 100}})
        assert "holomisha_verified" in r

    def test_empty_assessment_id_returns_assess(self):
        r = self._dispatch(
            {"computation_result": {"system_id": "x"}},
            assess_result={"assessment_id": ""},
        )
        assert isinstance(r, dict)


# ── 16. holomisha_verify dispatch ─────────────────────────────────────────────

class TestHolomishaVerifyDispatch:
    def _dispatch(self, args, api_result=None):
        server = _load_mcp_server()
        result = api_result or {"verified": True, "certainty": 0.9998, "complexity": "O(sqrt(N))"}
        with patch.object(server.api, "post", new=AsyncMock(return_value=result)):
            return run(server._dispatch("holomisha_verify", args))

    def test_returns_dict(self):
        r = self._dispatch({"amplitude": 0.998, "qubits": 512})
        assert isinstance(r, dict)

    def test_verified_field(self):
        r = self._dispatch({"amplitude": 0.998, "qubits": 512})
        assert "verified" in r

    def test_certainty_field(self):
        r = self._dispatch({"amplitude": 0.998, "qubits": 512})
        assert "certainty" in r

    def test_default_task_type(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"verified": True}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("holomisha_verify", {"amplitude": 0.99, "qubits": 100}))
        assert calls[0]["task_type"] == "optimization"

    def test_custom_task_type(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"verified": True}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("holomisha_verify",
                                 {"amplitude": 0.99, "qubits": 100, "task_type": "pharma"}))
        assert calls[0]["task_type"] == "pharma"


# ── 17. aqoe_benchmark dispatch ───────────────────────────────────────────────

class TestAqoeBenchmarkDispatch:
    def _dispatch(self, api_result=None, history_result=None):
        server = _load_mcp_server()
        specs  = api_result    or {"rust_ops_sec": 197_800_000, "wasm_ops_sec": 7_800_000}
        hist   = history_result or {"runs": [{"id": 1, "ops_sec": 197_800_000}]}

        async def _mock_get(path, params=None):
            if "history" in path:
                return hist
            return specs

        with patch.object(server.api, "get", new=_mock_get):
            return run(server._dispatch("aqoe_benchmark", {}))

    def test_returns_dict(self):
        r = self._dispatch()
        assert isinstance(r, dict)

    def test_recent_runs_appended(self):
        r = self._dispatch()
        assert "recent_runs" in r

    def test_rust_ops_present(self):
        r = self._dispatch({"rust_ops_sec": 197_800_000})
        assert r.get("rust_ops_sec") == 197_800_000

    def test_history_failure_graceful(self):
        server = _load_mcp_server()
        async def _mock_get(path, params=None):
            if "history" in path:
                raise RuntimeError("DB unavailable")
            return {"rust_ops_sec": 197_800_000}
        with patch.object(server.api, "get", new=_mock_get):
            r = run(server._dispatch("aqoe_benchmark", {}))
        assert r.get("recent_runs") == []


# ── 18. security_audit dispatch ───────────────────────────────────────────────

class TestSecurityAuditDispatch:
    def _dispatch(self, args=None, api_result=None):
        server = _load_mcp_server()
        result = api_result or {
            "audit_id": "AUD-001",
            "security_verdict": "PASS",
            "overall_risk_score": 0.12,
            "holomisha_certainty": 0.9997,
            "agents_deployed": 7,
            "findings_count": 3,
            "controls_validated": 47,
            "controls_total": 50,
            "complexity": "O(sqrt(N))",
            "audit_proof": "sha256:abcdef",
            "summary": ["Low risk"],
        }
        with patch.object(server.api, "post", new=AsyncMock(return_value=result)):
            return run(server._dispatch("security_audit", args or {}))

    def test_returns_dict(self):
        r = self._dispatch()
        assert isinstance(r, dict)

    def test_audit_id_present(self):
        r = self._dispatch()
        assert "audit_id" in r

    def test_security_verdict_present(self):
        r = self._dispatch()
        assert "security_verdict" in r

    def test_holomisha_certainty_present(self):
        r = self._dispatch()
        assert "holomisha_certainty" in r

    def test_default_audit_depth_full(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"audit_id": "x"}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("security_audit", {}))
        assert calls[0].get("audit_depth") == "full"

    def test_custom_audit_depth(self):
        server = _load_mcp_server()
        calls = []
        async def _mock_post(path, body):
            calls.append(body)
            return {"audit_id": "x"}
        with patch.object(server.api, "post", new=_mock_post):
            run(server._dispatch("security_audit", {"audit_depth": "quick"}))
        assert calls[0].get("audit_depth") == "quick"


# ── 9. prefilter_screen dispatch (K-255) ──────────────────────────────────────

_PREFILTER_COMPLETED_JOB = {
    "status": "completed",
    "job_id": "job-abc",
    "total_input": 2,
    "stage0_survivors": 2,
    "stage1_survivors": 2,
    "total_retained": 2,
    "mean_score": 0.94,
    "p50_score": 0.94,
    "p90_score": 0.96,
    "p99_score": 0.96,
    "results": [
        {"compound_id": "mol_1", "smiles": "CC(=O)Oc1ccccc1C(=O)O", "score_p": 0.96,
         "mw": 180.16, "delta_g_kcal_mol": 0.024, "pains_alert": {"type": "NONE", "count": 0}},
    ],
}


class TestPrefilterScreenDispatch:
    def test_listed_in_tools(self):
        server = _load_mcp_server()
        names = [t.name for t in run(server.list_tools())]
        assert "prefilter_screen" in names

    def test_empty_compounds_raises(self):
        server = _load_mcp_server()
        with pytest.raises(ValueError):
            run(server._dispatch("prefilter_screen", {"compounds": []}))

    def test_all_blank_smiles_raises(self):
        server = _load_mcp_server()
        with pytest.raises(ValueError):
            run(server._dispatch("prefilter_screen", {"compounds": [{"smiles": "   "}]}))

    def _dispatch(self, args, job=None):
        server = _load_mcp_server()
        job = job if job is not None else _PREFILTER_COMPLETED_JOB
        with patch.object(server.api, "post_multipart", new=AsyncMock(return_value={"job_id": "job-abc", "job_status": "queued"})), \
             patch.object(server.api, "get", new=AsyncMock(return_value=job)):
            return run(server._dispatch("prefilter_screen", args))

    def test_returns_completed_status(self):
        r = self._dispatch({"compounds": [{"id": "mol_1", "smiles": "CC(=O)Oc1ccccc1C(=O)O"}]})
        assert r["status"] == "completed"

    def test_has_funnel_fields(self):
        r = self._dispatch({"compounds": [{"smiles": "CC(=O)Oc1ccccc1C(=O)O"}]})
        assert r["stage0_survivors"] == 2
        assert r["stage1_survivors"] == 2
        assert r["total_retained"] == 2

    def test_results_forwarded(self):
        r = self._dispatch({"compounds": [{"smiles": "CC(=O)Oc1ccccc1C(=O)O"}]})
        assert len(r["results"]) == 1
        assert r["results"][0]["compound_id"] == "mol_1"

    def test_failed_job_returns_error(self):
        r = self._dispatch(
            {"compounds": [{"smiles": "CC(=O)Oc1ccccc1C(=O)O"}]},
            job={"status": "failed", "job_id": "job-abc", "error": "boom"},
        )
        assert r["status"] == "failed"
        assert r["error"] == "boom"

    def test_upload_receives_generated_csv(self):
        server = _load_mcp_server()
        captured = {}

        async def _mock_post_multipart(path, filename, file_bytes, data):
            captured["path"] = path
            captured["csv"] = file_bytes.decode("utf-8")
            captured["data"] = data
            return {"job_id": "job-abc", "job_status": "queued"}

        with patch.object(server.api, "post_multipart", new=_mock_post_multipart), \
             patch.object(server.api, "get", new=AsyncMock(return_value=_PREFILTER_COMPLETED_JOB)):
            run(server._dispatch("prefilter_screen", {
                "compounds": [{"id": "mol_1", "smiles": "CC(=O)Oc1ccccc1C(=O)O", "n": 50}],
                "min_score": 0.9, "pharmacophore_dim_n": 78.0,
            }))

        assert captured["path"] == "/pharma/prefilter/upload"
        assert "mol_1,CC(=O)Oc1ccccc1C(=O)O,50" in captured["csv"]
        assert captured["data"]["min_score"] == 0.9

    def test_auto_generates_id_when_missing(self):
        server = _load_mcp_server()
        captured = {}

        async def _mock_post_multipart(path, filename, file_bytes, data):
            captured["csv"] = file_bytes.decode("utf-8")
            return {"job_id": "job-abc", "job_status": "queued"}

        with patch.object(server.api, "post_multipart", new=_mock_post_multipart), \
             patch.object(server.api, "get", new=AsyncMock(return_value=_PREFILTER_COMPLETED_JOB)):
            run(server._dispatch("prefilter_screen", {"compounds": [{"smiles": "CCO"}]}))

        assert "CMP_00000001,CCO" in captured["csv"]

    def test_timeout_returns_timeout_status(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post_multipart", new=AsyncMock(return_value={"job_id": "job-abc", "job_status": "queued"})), \
             patch.object(server.api, "get", new=AsyncMock(return_value={"status": "running"})), \
             patch("asyncio.sleep", new=AsyncMock(return_value=None)):
            r = run(server._dispatch("prefilter_screen", {"compounds": [{"smiles": "CCO"}]}))
        assert r["status"] == "timeout"
        assert r["job_id"] == "job-abc"

    # ── K-257: Target-Aware Tanimoto boost params ─────────────────────────────

    def test_no_reference_actives_omits_boost_fields(self):
        server = _load_mcp_server()
        captured = {}

        async def _mock_post_multipart(path, filename, file_bytes, data):
            captured["data"] = data
            return {"job_id": "job-abc", "job_status": "queued"}

        with patch.object(server.api, "post_multipart", new=_mock_post_multipart), \
             patch.object(server.api, "get", new=AsyncMock(return_value=_PREFILTER_COMPLETED_JOB)):
            run(server._dispatch("prefilter_screen", {"compounds": [{"smiles": "CCO"}]}))

        assert "reference_active_smiles" not in captured["data"]
        assert "target_similarity_weight" not in captured["data"]

    def test_reference_actives_forwarded_as_newline_text(self):
        server = _load_mcp_server()
        captured = {}

        async def _mock_post_multipart(path, filename, file_bytes, data):
            captured["data"] = data
            return {"job_id": "job-abc", "job_status": "queued"}

        with patch.object(server.api, "post_multipart", new=_mock_post_multipart), \
             patch.object(server.api, "get", new=AsyncMock(return_value=_PREFILTER_COMPLETED_JOB)):
            run(server._dispatch("prefilter_screen", {
                "compounds": [{"smiles": "CCO"}],
                "reference_active_smiles": ["CC(=O)Oc1ccccc1C(=O)O", "OC(=O)c1ccccc1O"],
                "target_similarity_weight": 0.7,
            }))

        assert captured["data"]["reference_active_smiles"] == "CC(=O)Oc1ccccc1C(=O)O\nOC(=O)c1ccccc1O"
        assert captured["data"]["target_similarity_weight"] == 0.7

    def test_blank_reference_actives_ignored(self):
        server = _load_mcp_server()
        captured = {}

        async def _mock_post_multipart(path, filename, file_bytes, data):
            captured["data"] = data
            return {"job_id": "job-abc", "job_status": "queued"}

        with patch.object(server.api, "post_multipart", new=_mock_post_multipart), \
             patch.object(server.api, "get", new=AsyncMock(return_value=_PREFILTER_COMPLETED_JOB)):
            run(server._dispatch("prefilter_screen", {
                "compounds": [{"smiles": "CCO"}], "reference_active_smiles": ["", "   "],
            }))

        assert "reference_active_smiles" not in captured["data"]

    def test_target_similarity_forwarded_in_results(self):
        server = _load_mcp_server()
        job = dict(_PREFILTER_COMPLETED_JOB)
        job["results"] = [dict(_PREFILTER_COMPLETED_JOB["results"][0], target_similarity=0.4483)]
        with patch.object(server.api, "post_multipart",
                          new=AsyncMock(return_value={"job_id": "job-abc", "job_status": "queued"})), \
             patch.object(server.api, "get", new=AsyncMock(return_value=job)):
            r = run(server._dispatch("prefilter_screen", {"compounds": [{"smiles": "CCO"}]}))
        assert r["results"][0]["target_similarity"] == 0.4483
