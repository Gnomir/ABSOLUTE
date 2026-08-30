"""Server-side LLM provider adapters for the BYOK Lab Assistant.

Same contract as agent_shells/pharma_screening_assistant/shell/llm_providers/
(sessions 230-231) -- deliberately a SEPARATE, duplicated module, not an
import from that package. agent_shells/ is an independent, distributable
client tool; api/ is our own server. Neither should depend on the other:
agent_shells/ must never import api/*, and api/ importing agent_shells/
would be an odd, backwards coupling for two products with different
release lifecycles.

Unlike the client-side adapters (which read the key from the CALLER's own
environment), these take the plaintext API key directly as a constructor
argument -- the caller (api/utils/lab_agent.py) is responsible for
decrypting it via api/utils/credential_vault.py just-in-time and never
persisting or logging the plaintext.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class ProviderResponse:
    text: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    stop_reason: str = "end_turn"
    raw: Any = None


class EmptyProviderResponse(Exception):
    """Raised when an OpenAI-compatible provider returns HTTP 200 with no
    completion choices -- seen in practice on OpenRouter free-tier models
    under multi-turn tool-calling load (upstream capacity/moderation/timeout
    passed through as an empty completion rather than a non-2xx error).
    Callers may retry once; this is not necessarily a permanent failure."""


class LLMProvider(Protocol):
    def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        system: Optional[str] = None,
    ) -> ProviderResponse:
        ...


# ─── Anthropic ──────────────────────────────────────────────────────────────

class AnthropicProvider:
    def __init__(self, api_key: str, model: str = "claude-sonnet-5", client: Any = None):
        if not api_key and client is None:
            raise ValueError("AnthropicProvider requires a non-empty api_key")
        self.api_key = api_key
        self.model = model
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client
        import anthropic
        self._client = anthropic.Anthropic(api_key=self.api_key)
        return self._client

    def complete(self, messages, tools=None, system=None) -> ProviderResponse:
        client = self._get_client()
        kwargs: Dict[str, Any] = {"model": self.model, "max_tokens": 4096, "messages": messages}
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = [_to_anthropic_tool(t) for t in tools]
        response = client.messages.create(**kwargs)
        return _parse_anthropic_response(response)


def _to_anthropic_tool(tool: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": tool["name"],
        "description": tool.get("description", ""),
        "input_schema": tool.get("input_schema", {"type": "object", "properties": {}}),
    }


def _parse_anthropic_response(response: Any) -> ProviderResponse:
    text_parts, tool_calls = [], []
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


# ─── Gemini ─────────────────────────────────────────────────────────────────

class GeminiProvider:
    def __init__(self, api_key: str, model: str = "gemini-2.5-pro", client: Any = None):
        if not api_key and client is None:
            raise ValueError("GeminiProvider requires a non-empty api_key")
        self.api_key = api_key
        self.model = model
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client
        import google.generativeai as genai
        genai.configure(api_key=self.api_key)
        self._client = genai.GenerativeModel(self.model)
        return self._client

    def complete(self, messages, tools=None, system=None) -> ProviderResponse:
        client = self._get_client()
        history = _to_gemini_history(messages)
        kwargs: Dict[str, Any] = {}
        if tools:
            kwargs["tools"] = [_to_gemini_tool(t) for t in tools]
        if system and hasattr(client, "system_instruction"):
            client.system_instruction = system
        response = client.generate_content(history, **kwargs)
        return _parse_gemini_response(response)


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


def _parse_gemini_response(response: Any) -> ProviderResponse:
    text_parts, tool_calls = [], []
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


# ─── OpenAI-compatible (OpenAI / Qwen / Kimi / OpenRouter) ───────────────────

_PRESETS: Dict[str, Dict[str, str]] = {
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-5"},
    "qwen": {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-max"},
    "kimi": {"base_url": "https://api.moonshot.cn/v1", "model": "moonshot-v1-32k"},
    # OpenRouter proxies a single OpenAI-shaped API to 300+ upstream models;
    # model IDs are vendor-prefixed ("openai/gpt-5", "anthropic/claude-sonnet-5",
    # "google/gemini-2.5-pro", ...). Default mirrors the "openai" preset's own
    # model choice, just routed through OpenRouter instead of api.openai.com.
    # Client picks a different model via SaveCredentialRequest.model_override.
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "model": "openai/gpt-5"},
    # xAI's Grok API is OpenAI-compatible (same request/response shape) --
    # added K-185 for the multi-LLM alt-signal probe (Claude/Gemini/GPT/Grok).
    "grok": {"base_url": "https://api.x.ai/v1", "model": "grok-4"},
}


class OpenAICompatibleProvider:
    def __init__(self, api_key: str, preset: str = "openai", base_url: Optional[str] = None,
                 model: Optional[str] = None, client: Any = None):
        defaults = _PRESETS.get(preset, {})
        self.base_url = base_url or defaults.get("base_url")
        self.model = model or defaults.get("model")
        if not self.base_url or not self.model:
            raise ValueError(f"Unknown preset '{preset}' -- pass base_url= and model= explicitly")
        if not api_key and client is None:
            raise ValueError("OpenAICompatibleProvider requires a non-empty api_key")
        self.api_key = api_key
        self._client = client

    def _get_client(self):
        if self._client is not None:
            return self._client
        import openai
        self._client = openai.OpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    def complete(self, messages, tools=None, system=None) -> ProviderResponse:
        client = self._get_client()
        full_messages = list(messages)
        if system:
            full_messages = [{"role": "system", "content": system}] + full_messages
        kwargs: Dict[str, Any] = {"model": self.model, "messages": full_messages}
        if tools:
            kwargs["tools"] = [_to_openai_tool(t) for t in tools]
        response = client.chat.completions.create(**kwargs)
        return _parse_openai_response(response)


def _to_openai_tool(tool: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool.get("description", ""),
            "parameters": tool.get("input_schema", {"type": "object", "properties": {}}),
        },
    }


def _parse_openai_response(response: Any) -> ProviderResponse:
    if not getattr(response, "choices", None):
        raise EmptyProviderResponse(
            f"No completion choices in response (id={getattr(response, 'id', '?')}, "
            f"model={getattr(response, 'model', '?')})"
        )
    choice = response.choices[0]
    message = choice.message
    tool_calls = []
    for call in (getattr(message, "tool_calls", None) or []):
        tool_calls.append(ToolCall(
            id=call.id, name=call.function.name,
            arguments=json.loads(call.function.arguments or "{}"),
        ))
    return ProviderResponse(
        text=message.content or "",
        tool_calls=tool_calls,
        stop_reason=choice.finish_reason or "stop",
        raw=response,
    )


# ─── Factory ────────────────────────────────────────────────────────────────

_OPENAI_COMPATIBLE_PRESETS = ("openai", "qwen", "kimi", "openrouter", "grok")
SUPPORTED_PROVIDERS = ("anthropic", "gemini") + _OPENAI_COMPATIBLE_PRESETS


def get_provider(provider_name: str, api_key: str, model: Optional[str] = None,
                  base_url: Optional[str] = None, client: Any = None) -> LLMProvider:
    """provider_name: 'anthropic' | 'gemini' | 'openai' | 'qwen' | 'kimi' | 'openrouter' | 'grok'."""
    name = provider_name.lower()
    if name == "anthropic":
        kwargs: Dict[str, Any] = {"api_key": api_key, "client": client}
        if model:
            kwargs["model"] = model
        return AnthropicProvider(**kwargs)
    if name == "gemini":
        kwargs = {"api_key": api_key, "client": client}
        if model:
            kwargs["model"] = model
        return GeminiProvider(**kwargs)
    if name in _OPENAI_COMPATIBLE_PRESETS:
        return OpenAICompatibleProvider(api_key=api_key, preset=name, base_url=base_url,
                                         model=model, client=client)
    raise ValueError(
        f"Unknown provider '{provider_name}'. Supported: {', '.join(SUPPORTED_PROVIDERS)}."
    )
