"""
K-319 (2026-09-19, партнер): "перевір в cli утіліті, та мсп, там теж ці
режими повинні бути" -- tests for the optional "engine" argument added
to _dispatch() and the JSON schema of the compute-heavy MCP tools.

All network calls are mocked -- no live AQOE server required.
"""
from __future__ import annotations

import asyncio
import importlib.util
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

MCP_DIR = "D:/A.B.S.O.L.U.T.E/mcp_server"
sys.path.insert(0, MCP_DIR)


def _load_mcp_server():
    if "_mcp_server_under_test" not in sys.modules:
        spec = importlib.util.spec_from_file_location("_mcp_server_under_test", f"{MCP_DIR}/server.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["_mcp_server_under_test"] = module
        spec.loader.exec_module(module)
    return sys.modules["_mcp_server_under_test"]


def run(coro):
    return asyncio.run(coro)


class TestApiHeaderEngineOverride:
    """api/_api.py::_headers() -- the actual X-AQOE-Engine-Mode wiring."""

    def test_no_override_omits_header(self):
        server = _load_mcp_server()
        assert server.api._engine_cv.get() is None
        headers = server.api._headers()
        assert "X-AQOE-Engine-Mode" not in headers

    def test_override_sets_header(self):
        server = _load_mcp_server()
        token = server.api.set_engine_override("wasm_unlimited")
        try:
            headers = server.api._headers()
            assert headers["X-AQOE-Engine-Mode"] == "wasm_unlimited"
        finally:
            server.api.reset_engine_override(token)
        assert server.api._engine_cv.get() is None

    def test_reset_restores_none(self):
        server = _load_mcp_server()
        token = server.api.set_engine_override("rust_native")
        server.api.reset_engine_override(token)
        assert server.api._engine_cv.get() is None
        assert "X-AQOE-Engine-Mode" not in server.api._headers()


class TestDispatchEngineArgument:
    """server.py::_dispatch() -- pops "engine", validates it, wraps the
    real tool call so the header is present only for that one call."""

    def test_engine_arg_is_stripped_before_forwarding(self):
        """The MCP-level "engine" argument (compute backend choice) is a
        transport-level concern (a header) popped off before the tool's
        own domain logic runs -- it must never leak into or overwrite
        aqoe_compute's own, unrelated "engine" payload field (a fixed
        domain-module literal, "general", sent to /optimize; same key
        name, different meaning -- a real pre-existing field this test
        must not confuse with the new one)."""
        server = _load_mcp_server()
        captured = {}

        async def fake_post(path, body):
            captured["path"] = path
            captured["body"] = body
            return {"probabilities": [1.0], "amplitudes_x": [0.0], "amplitudes_y": [1.0]}

        with patch.object(server.api, "post", new=fake_post):
            run(server._dispatch("aqoe_compute", {"qubits": 50, "targets": [0.5], "engine": "rust_native"}))

        # Untouched by the MCP-level "rust_native" choice -- still the
        # tool's own hardcoded domain literal.
        assert captured["body"]["engine"] == "general"

    def test_valid_engine_sets_header_during_the_call(self):
        """End-to-end: engine header must be present on the real outbound
        HTTP request while the tool's own api.post() runs, and gone
        immediately after (reset in the finally block)."""
        server = _load_mcp_server()
        seen_headers = {}

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"probabilities": [1.0], "amplitudes_x": [0.0], "amplitudes_y": [1.0]}

        class FakeClient:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, json=None, headers=None):
                seen_headers.update(headers or {})
                return FakeResponse()

        with patch.object(server.api.httpx, "AsyncClient", return_value=FakeClient()):
            run(server._dispatch("aqoe_compute", {"qubits": 50, "targets": [0.5], "engine": "wasm_unlimited"}))

        assert seen_headers.get("X-AQOE-Engine-Mode") == "wasm_unlimited"
        # Override must not leak into the next call.
        assert server.api._engine_cv.get() is None

    def test_no_engine_arg_omits_header(self):
        server = _load_mcp_server()
        seen_headers = {}

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"probabilities": [1.0], "amplitudes_x": [0.0], "amplitudes_y": [1.0]}

        class FakeClient:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, json=None, headers=None):
                seen_headers.update(headers or {})
                return FakeResponse()

        with patch.object(server.api.httpx, "AsyncClient", return_value=FakeClient()):
            run(server._dispatch("aqoe_compute", {"qubits": 50, "targets": [0.5]}))

        assert "X-AQOE-Engine-Mode" not in seen_headers

    def test_invalid_engine_returns_error_without_calling_api(self):
        server = _load_mcp_server()
        with patch.object(server.api, "post", new=AsyncMock()) as mock_post:
            result = run(server._dispatch("aqoe_compute", {"qubits": 50, "targets": [0.5], "engine": "quantum_supremacy"}))
        assert "error" in result
        mock_post.assert_not_called()

    def test_python_is_not_a_valid_engine_choice(self):
        """K-318: python is deliberately excluded from the selectable set
        everywhere, including here."""
        server = _load_mcp_server()
        assert "python" not in server.api.ENGINE_MODES
        result = run(server._dispatch("aqoe_compute", {"qubits": 50, "targets": [0.5], "engine": "python"}))
        assert "error" in result


class TestToolSchemasExposeEngine:
    """The JSON schema itself must document the parameter -- otherwise an
    agent has no way to discover this capability exists."""

    EXPECTED_TOOLS = (
        "aqoe_compute", "pharma_screen", "vqe_calculate", "admet_batch",
        "similarity_screen", "genomics_analyze", "cascade_screen",
    )

    def setup_method(self):
        server = _load_mcp_server()
        self.tools = {t.name: t for t in run(server.list_tools())}

    @pytest.mark.parametrize("tool_name", EXPECTED_TOOLS)
    def test_tool_schema_has_engine_property(self, tool_name):
        props = self.tools[tool_name].inputSchema["properties"]
        assert "engine" in props
        assert set(props["engine"]["enum"]) == {"auto", "rust_native", "wasm", "wasm_unlimited"}

    def test_engine_never_required(self):
        for name in self.EXPECTED_TOOLS:
            assert "engine" not in self.tools[name].inputSchema.get("required", [])
