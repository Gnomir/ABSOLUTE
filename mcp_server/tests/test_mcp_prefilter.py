"""Tests for the prefilter_docking_export MCP tool (K-270).

Follows test_mcp_v2.py's own convention: this suite verifies tool
registration/schema (mocked network only for the dispatch test) --
the underlying core logic (RDKit 3D embedding, SDF building) already
has its own thorough live tests in tests/unit/test_prefilter_docking_
bridge.py, and the HTTP endpoint has its own in tests/unit/
test_pharma_prefilter.py plus a live curl verification against the
real deployed container (K-270, audit/findings/K.md).
"""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from unittest.mock import AsyncMock, patch

import pytest

MCP_DIR = "D:/A.B.S.O.L.U.T.E/mcp_server"
sys.path.insert(0, MCP_DIR)
_MCP_SERVER_PATH = f"{MCP_DIR}/server.py"


def _load_mcp_server():
    """Same private sys.modules key as test_mcp_v2.py -- immune to the
    `server` name collision with holomisha/server/__init__.py."""
    if "_mcp_server_under_test" not in sys.modules:
        spec = importlib.util.spec_from_file_location("_mcp_server_under_test", _MCP_SERVER_PATH)
        module = importlib.util.module_from_spec(spec)
        sys.modules["_mcp_server_under_test"] = module
        spec.loader.exec_module(module)
    return sys.modules["_mcp_server_under_test"]


def run(coro):
    return asyncio.run(coro)


class TestPrefilterScreenListed:
    """K-274 (14.09.2026, audit/findings/K.md): prefilter_screen had ZERO
    dispatch test coverage before this class -- only prefilter_docking_
    export and alphafold_protein_lookup (both newer additions) had tests.
    Also closes a real parity gap found by comparing the site UI
    (medicine-portal/app/(dashboard)/prefilter/page.tsx) and aqoe-cli
    (aqoe-cli/aqoe_cli/main.py's `prefilter upload`, already fully
    parameter-complete) against this MCP tool: curated_target/detailed_
    rejection_log/structural_filter/gate_on_structural_filter/
    cascade_depth were present on the site and CLI but entirely absent
    from this tool's schema AND its dispatch body (never passed to
    upload_data at all)."""

    def setup_method(self):
        server = _load_mcp_server()
        self.tools = {t.name: t for t in run(server.list_tools())}

    def test_tool_is_registered(self):
        assert "prefilter_screen" in self.tools

    def test_schema_has_full_parity_with_site_and_cli(self):
        props = self.tools["prefilter_screen"].inputSchema["properties"]
        for field in (
            "curated_target", "detailed_rejection_log", "structural_filter",
            "gate_on_structural_filter", "cascade_depth",
        ):
            assert field in props, f"{field} missing from prefilter_screen schema"

    def test_cascade_depth_enum_matches_site_and_cli(self):
        prop = self.tools["prefilter_screen"].inputSchema["properties"]["cascade_depth"]
        assert prop["enum"] == ["stage0_only", "stage0_1", "full"]
        assert prop["default"] == "full"


class TestPrefilterScreenDispatch:
    """Live-shaped dispatch tests -- mocks only the HTTP boundary
    (api.post_multipart/api.get), same convention as
    TestPrefilterDockingExportDispatch above."""

    @staticmethod
    def _mock_job(**overrides):
        job = {
            "status": "completed", "total_input": 1, "stage0_survivors": 1,
            "stage1_survivors": 1, "total_retained": 1, "mean_score": 0.9,
            "p50_score": 0.9, "p90_score": 0.9, "p99_score": 0.9,
            "audit_hash": "deadbeef", "rejection_log": None, "results": [],
        }
        job.update(overrides)
        return job

    def test_new_parameters_reach_upload_data(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post_multipart",
                           AsyncMock(return_value={"job_id": "job-1"})) as mock_upload, \
             patch.object(server.api, "get", AsyncMock(return_value=self._mock_job())):
            run(server.call_tool("prefilter_screen", {
                "compounds": [{"smiles": "CC(=O)Oc1ccccc1C(O)=O"}],
                "structural_filter": "BRENK",
                "gate_on_structural_filter": True,
                "cascade_depth": "stage0_1",
                "detailed_rejection_log": True,
            }))
        _, kwargs = mock_upload.await_args
        data = kwargs["data"]
        assert data["structural_filter"] == "BRENK"
        assert data["gate_on_structural_filter"] == "true"
        assert data["cascade_depth"] == "stage0_1"
        assert data["detailed_rejection_log"] == "true"

    def test_defaults_match_site_and_cli(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post_multipart",
                           AsyncMock(return_value={"job_id": "job-1"})) as mock_upload, \
             patch.object(server.api, "get", AsyncMock(return_value=self._mock_job())):
            run(server.call_tool("prefilter_screen", {
                "compounds": [{"smiles": "CC(=O)Oc1ccccc1C(O)=O"}],
            }))
        _, kwargs = mock_upload.await_args
        data = kwargs["data"]
        assert data["structural_filter"] == "PAINS"
        assert data["cascade_depth"] == "full"
        assert "gate_on_structural_filter" not in data
        assert "detailed_rejection_log" not in data

    def test_curated_target_takes_priority_over_reference_smiles(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post_multipart",
                           AsyncMock(return_value={"job_id": "job-1"})) as mock_upload, \
             patch.object(server.api, "get", AsyncMock(return_value=self._mock_job())):
            run(server.call_tool("prefilter_screen", {
                "compounds": [{"smiles": "CC(=O)Oc1ccccc1C(O)=O"}],
                "curated_target": "egfr",
                "reference_active_smiles": ["CCO"],
                "target_similarity_weight": 0.7,
            }))
        _, kwargs = mock_upload.await_args
        data = kwargs["data"]
        assert data["curated_target"] == "egfr"
        assert "reference_active_smiles" not in data
        assert data["target_similarity_weight"] == 0.7

    def test_response_includes_audit_hash_and_rejection_log(self):
        server = _load_mcp_server()
        job = self._mock_job(audit_hash="realhash123",
                              rejection_log=[{"compound_id": "c1", "stage": "stage_0", "reason": "x"}])
        with patch.object(server.api, "post_multipart",
                           AsyncMock(return_value={"job_id": "job-1"})), \
             patch.object(server.api, "get", AsyncMock(return_value=job)):
            result = run(server.call_tool("prefilter_screen", {
                "compounds": [{"smiles": "CC(=O)Oc1ccccc1C(O)=O"}],
            }))
        text = result[0].text
        assert "realhash123" in text
        assert "stage_0" in text

    def test_certify_forwarded_and_response_includes_certificate(self):
        """K-276: EU AI Act Article 9 assessment/certificate."""
        server = _load_mcp_server()
        job = self._mock_job(eu_ai_act_certificate={
            "certificate_id": "cert123", "risk_level": "high", "overall_score": 1.0,
            "immutable_hash": "a" * 64,
        })
        with patch.object(server.api, "post_multipart",
                           AsyncMock(return_value={"job_id": "job-1"})) as mock_upload, \
             patch.object(server.api, "get", AsyncMock(return_value=job)):
            result = run(server.call_tool("prefilter_screen", {
                "compounds": [{"smiles": "CC(=O)Oc1ccccc1C(O)=O"}],
                "certify": True,
            }))
        _, kwargs = mock_upload.await_args
        assert kwargs["data"]["certify"] == "true"
        assert "cert123" in result[0].text

    def test_certify_off_by_default(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post_multipart",
                           AsyncMock(return_value={"job_id": "job-1"})) as mock_upload, \
             patch.object(server.api, "get", AsyncMock(return_value=self._mock_job())):
            run(server.call_tool("prefilter_screen", {
                "compounds": [{"smiles": "CC(=O)Oc1ccccc1C(O)=O"}],
            }))
        assert "certify" not in mock_upload.await_args[1]["data"]


class TestPrefilterDockingExportListed:
    def setup_method(self):
        server = _load_mcp_server()
        self.tools = {t.name: t for t in run(server.list_tools())}

    def test_tool_is_registered(self):
        assert "prefilter_docking_export" in self.tools

    def test_job_id_required(self):
        schema = self.tools["prefilter_docking_export"].inputSchema
        assert schema["required"] == ["job_id"]

    def test_top_n_default_and_bounds(self):
        prop = self.tools["prefilter_docking_export"].inputSchema["properties"]["top_n"]
        assert prop["default"] == 50
        assert prop["minimum"] == 1
        assert prop["maximum"] == 200


class TestPrefilterDockingExportDispatch:
    def test_calls_get_raw_with_top_n_and_shapes_result(self):
        server = _load_mcp_server()
        sdf_bytes = b"aspirin\n     RDKit          3D\n...\n$$$$\n"
        headers = {
            "x-docking-attempted": "2", "x-docking-succeeded": "2",
            "x-docking-failed": "0", "x-docking-failed-ids": "",
        }
        with patch.object(server.api, "get_raw", AsyncMock(return_value=(sdf_bytes, headers))) as mock_get_raw:
            result = run(server.call_tool("prefilter_docking_export", {"job_id": "job-1", "top_n": 20}))

        mock_get_raw.assert_awaited_once_with(
            "/pharma/prefilter/jobs/job-1/docking-export", params={"top_n": 20},
        )
        text = result[0].text
        assert '"succeeded": 2' in text
        assert '"failed": 0' in text
        assert "AutoDock" in text or "PDBQT" in text

    def test_top_n_clamped_to_200(self):
        server = _load_mcp_server()
        with patch.object(server.api, "get_raw", AsyncMock(return_value=(b"", {}))) as mock_get_raw:
            run(server.call_tool("prefilter_docking_export", {"job_id": "job-1", "top_n": 9999}))
        _, kwargs = mock_get_raw.await_args
        assert kwargs["params"]["top_n"] == 200

    def test_default_top_n_is_50(self):
        server = _load_mcp_server()
        with patch.object(server.api, "get_raw", AsyncMock(return_value=(b"", {}))) as mock_get_raw:
            run(server.call_tool("prefilter_docking_export", {"job_id": "job-1"}))
        _, kwargs = mock_get_raw.await_args
        assert kwargs["params"]["top_n"] == 50

    def test_failed_ids_parsed_from_header(self):
        server = _load_mcp_server()
        headers = {
            "x-docking-attempted": "2", "x-docking-succeeded": "1",
            "x-docking-failed": "1", "x-docking-failed-ids": "garbage",
        }
        with patch.object(server.api, "get_raw", AsyncMock(return_value=(b"...", headers))):
            result = run(server.call_tool("prefilter_docking_export", {"job_id": "job-1"}))
        assert "garbage" in result[0].text


class TestAlphafoldProteinLookup:
    """K-271: /pharma-chem/protein-batch (real AlphaFold DB + UniProt) had
    zero MCP exposure despite being live on the site's /ask protein tab."""

    def test_tool_is_registered(self):
        server = _load_mcp_server()
        names = [t.name for t in run(server.list_tools())]
        assert "alphafold_protein_lookup" in names

    def test_empty_proteins_returns_error_text(self):
        """call_tool's own outer try/except converts a raised ValueError into
        an error TextContent (same convention as every other tool here) --
        it never propagates out of call_tool itself."""
        server = _load_mcp_server()
        result = run(server.call_tool("alphafold_protein_lookup", {"proteins": []}))
        assert "Помилка" in result[0].text

    def test_calls_batch_endpoint_with_default_organism(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post", AsyncMock(return_value={"status": "success"})) as mock_post:
            run(server.call_tool("alphafold_protein_lookup", {"proteins": ["insulin"]}))
        mock_post.assert_awaited_once_with(
            "/pharma-chem/protein-batch", {"proteins": ["insulin"], "organism": "human"},
        )

    def test_organism_forwarded_when_given(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post", AsyncMock(return_value={"status": "success"})) as mock_post:
            run(server.call_tool("alphafold_protein_lookup", {"proteins": ["EGFR"], "organism": "mouse"}))
        _, kwargs_or_body = mock_post.await_args
        body = mock_post.await_args[0][1]
        assert body["organism"] == "mouse"

    def test_proteins_list_capped_at_50(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post", AsyncMock(return_value={"status": "success"})) as mock_post:
            run(server.call_tool("alphafold_protein_lookup", {"proteins": [f"p{i}" for i in range(60)]}))
        body = mock_post.await_args[0][1]
        assert len(body["proteins"]) == 50
