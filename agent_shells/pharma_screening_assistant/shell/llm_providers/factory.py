"""Single entry point for constructing a provider by name."""
from __future__ import annotations

from typing import Any, Optional

from .anthropic_provider import AnthropicProvider
from .gemini_provider import GeminiProvider
from .openai_compatible_provider import OpenAICompatibleProvider

_OPENAI_COMPATIBLE_PRESETS = ("openai", "qwen", "kimi")


def get_provider(name: str, api_key: Optional[str] = None, base_url: Optional[str] = None,
                  model: Optional[str] = None, client: Any = None):
    """Build an LLMProvider by name.

    name: 'anthropic' | 'gemini' | 'openai' | 'qwen' | 'kimi' | any other
    string, treated as a custom OpenAI-compatible vendor (Groq, Together,
    a local vLLM/Ollama server, ...) -- pass base_url= and model= for those.
    """
    name = name.lower()
    if name == "anthropic":
        kwargs: dict = {"api_key": api_key, "client": client}
        if model:
            kwargs["model"] = model
        return AnthropicProvider(**kwargs)
    if name == "gemini":
        kwargs = {"api_key": api_key, "client": client}
        if model:
            kwargs["model"] = model
        return GeminiProvider(**kwargs)
    preset = name if name in _OPENAI_COMPATIBLE_PRESETS else "openai"
    if name not in _OPENAI_COMPATIBLE_PRESETS and base_url is None:
        # Unrecognized name with no explicit base_url -- surface a clear
        # error rather than silently pointing at api.openai.com.
        raise ValueError(
            f"Unknown provider '{name}'. Use one of "
            f"'anthropic', 'gemini', 'openai', 'qwen', 'kimi', or pass "
            f"base_url= explicitly for a custom OpenAI-compatible endpoint."
        )
    return OpenAICompatibleProvider(preset=preset, api_key=api_key, base_url=base_url,
                                     model=model, client=client)
