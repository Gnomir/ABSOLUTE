"""Google Gemini provider adapter.

Requires the CLIENT'S OWN key (GOOGLE_API_KEY / GEMINI_API_KEY). Never sent
to or stored by A.B.S.O.L.U.T.E.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from .base import ProviderResponse, ToolCall

DEFAULT_MODEL = "gemini-2.5-pro"


class GeminiProvider:
    def __init__(self, api_key: Optional[str] = None, model: str = DEFAULT_MODEL,
                 client: Any = None):
        self.api_key = (
            api_key
            or os.environ.get("GOOGLE_API_KEY", "")
            or os.environ.get("GEMINI_API_KEY", "")
        )
        if not self.api_key and client is None:
            raise ValueError(
                "No Gemini API key found. Set GOOGLE_API_KEY or GEMINI_API_KEY "
                "in your own environment, or pass api_key= explicitly. This "
                "key stays on your machine -- it is never sent to A.B.S.O.L.U.T.E."
            )
        self.model = model
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client
        import google.generativeai as genai  # optional dependency, see pyproject.toml [gemini] extra
        genai.configure(api_key=self.api_key)
        self._client = genai.GenerativeModel(self.model)
        return self._client

    def complete(self, messages: List[Dict[str, Any]],
                 tools: Optional[List[Dict[str, Any]]] = None,
                 system: Optional[str] = None) -> ProviderResponse:
        client = self._get_client()
        history = _to_gemini_history(messages)
        kwargs: Dict[str, Any] = {}
        if tools:
            kwargs["tools"] = [_to_gemini_tool(t) for t in tools]
        if system and hasattr(client, "system_instruction"):
            client.system_instruction = system
        response = client.generate_content(history, **kwargs)
        return _parse_response(response)


def _to_gemini_history(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    role_map = {"assistant": "model", "user": "user"}
    return [{"role": role_map.get(m["role"], m["role"]), "parts": [m["content"]]} for m in messages]


def _to_gemini_tool(tool: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "function_declarations": [{
            "name": tool["name"],
            "description": tool.get("description", ""),
            "parameters": tool.get("input_schema", {"type": "object", "properties": {}}),
        }]
    }


def _parse_response(response: Any) -> ProviderResponse:
    text_parts = []
    tool_calls = []
    candidate = response.candidates[0]
    for i, part in enumerate(candidate.content.parts):
        fn = getattr(part, "function_call", None)
        if fn is not None and getattr(fn, "name", None):
            tool_calls.append(ToolCall(id=f"call_{i}", name=fn.name, arguments=dict(fn.args)))
        elif getattr(part, "text", None):
            text_parts.append(part.text)
    finish_reason = getattr(candidate, "finish_reason", None)
    return ProviderResponse(
        text="".join(text_parts),
        tool_calls=tool_calls,
        stop_reason=str(finish_reason) if finish_reason is not None else "STOP",
        raw=response,
    )
