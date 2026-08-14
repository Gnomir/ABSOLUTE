"""Anthropic (Claude) provider adapter.

Requires the CLIENT'S OWN key, read from ANTHROPIC_API_KEY (or passed
explicitly). This key is used only for direct calls to Anthropic's API
from wherever this process runs -- it is never sent to, logged by, or
stored on any A.B.S.O.L.U.T.E. server.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from .base import ProviderResponse, ToolCall

DEFAULT_MODEL = "claude-sonnet-5"


class AnthropicProvider:
    def __init__(self, api_key: Optional[str] = None, model: str = DEFAULT_MODEL,
                 client: Any = None):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        if not self.api_key and client is None:
            raise ValueError(
                "No Anthropic API key found. Set ANTHROPIC_API_KEY in your "
                "own environment, or pass api_key= explicitly. This key "
                "stays on your machine -- it is never sent to A.B.S.O.L.U.T.E."
            )
        self.model = model
        self._client = client  # injectable for tests -- avoids a hard runtime dependency

    def _get_client(self):
        if self._client is not None:
            return self._client
        import anthropic  # optional dependency, see pyproject.toml [anthropic] extra
        self._client = anthropic.Anthropic(api_key=self.api_key)
        return self._client

    def complete(self, messages: List[Dict[str, Any]],
                 tools: Optional[List[Dict[str, Any]]] = None,
                 system: Optional[str] = None) -> ProviderResponse:
        client = self._get_client()
        kwargs: Dict[str, Any] = {"model": self.model, "max_tokens": 4096, "messages": messages}
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = [_to_anthropic_tool(t) for t in tools]
        response = client.messages.create(**kwargs)
        return _parse_response(response)


def _to_anthropic_tool(tool: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": tool["name"],
        "description": tool.get("description", ""),
        "input_schema": tool.get("input_schema", {"type": "object", "properties": {}}),
    }


def _parse_response(response: Any) -> ProviderResponse:
    text_parts = []
    tool_calls = []
    for block in getattr(response, "content", []):
        block_type = getattr(block, "type", None)
        if block_type == "text":
            text_parts.append(block.text)
        elif block_type == "tool_use":
            tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=dict(block.input)))
    return ProviderResponse(
        text="".join(text_parts),
        tool_calls=tool_calls,
        stop_reason=getattr(response, "stop_reason", "end_turn") or "end_turn",
        raw=response,
    )
