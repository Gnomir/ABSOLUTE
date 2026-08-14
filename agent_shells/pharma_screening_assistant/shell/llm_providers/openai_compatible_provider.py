"""OpenAI-compatible provider adapter.

Covers OpenAI itself, and any vendor exposing an OpenAI-compatible Chat
Completions wire format via a custom base_url -- notably Qwen (Alibaba
DashScope's OpenAI-compatible endpoint) and Kimi (Moonshot AI's
OpenAI-compatible endpoint). One adapter, several providers, because the
wire format is identical -- only base_url/model/env-var-name differ.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from .base import ProviderResponse, ToolCall

# preset name -> (default base_url, default env var, default model)
_PRESETS: Dict[str, Dict[str, str]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "env_var": "OPENAI_API_KEY",
        "model": "gpt-5",
    },
    "qwen": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "env_var": "QWEN_API_KEY",
        "model": "qwen-max",
    },
    "kimi": {
        "base_url": "https://api.moonshot.cn/v1",
        "env_var": "KIMI_API_KEY",
        "model": "moonshot-v1-32k",
    },
}


class OpenAICompatibleProvider:
    def __init__(self, preset: str = "openai", api_key: Optional[str] = None,
                 base_url: Optional[str] = None, model: Optional[str] = None,
                 client: Any = None):
        defaults = _PRESETS.get(preset, {})
        self.base_url = base_url or defaults.get("base_url")
        self.model = model or defaults.get("model")
        if not self.base_url or not self.model:
            raise ValueError(
                f"Unknown preset '{preset}' -- pass base_url= and model= explicitly"
            )
        env_var = defaults.get("env_var", "OPENAI_API_KEY")
        self.api_key = api_key or os.environ.get(env_var, "")
        if not self.api_key and client is None:
            raise ValueError(
                f"No API key found for preset '{preset}'. Set {env_var} in "
                "your own environment, or pass api_key= explicitly. This "
                "key stays on your machine -- it is never sent to A.B.S.O.L.U.T.E."
            )
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client
        import openai  # optional dependency, see pyproject.toml [openai] extra
        self._client = openai.OpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    def complete(self, messages: List[Dict[str, Any]],
                 tools: Optional[List[Dict[str, Any]]] = None,
                 system: Optional[str] = None) -> ProviderResponse:
        client = self._get_client()
        full_messages = list(messages)
        if system:
            full_messages = [{"role": "system", "content": system}] + full_messages
        kwargs: Dict[str, Any] = {"model": self.model, "messages": full_messages}
        if tools:
            kwargs["tools"] = [_to_openai_tool(t) for t in tools]
        response = client.chat.completions.create(**kwargs)
        return _parse_response(response)


def _to_openai_tool(tool: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool.get("description", ""),
            "parameters": tool.get("input_schema", {"type": "object", "properties": {}}),
        },
    }


def _parse_response(response: Any) -> ProviderResponse:
    choice = response.choices[0]
    message = choice.message
    tool_calls = []
    for call in (getattr(message, "tool_calls", None) or []):
        tool_calls.append(ToolCall(
            id=call.id,
            name=call.function.name,
            arguments=json.loads(call.function.arguments or "{}"),
        ))
    return ProviderResponse(
        text=message.content or "",
        tool_calls=tool_calls,
        stop_reason=choice.finish_reason or "stop",
        raw=response,
    )
