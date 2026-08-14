"""LLM provider adapters -- one per vendor wire format, not per vendor.

Anthropic and Gemini have their own formats; OpenAI, Qwen (DashScope) and
Kimi (Moonshot) all speak the OpenAI Chat Completions wire format, so they
share OpenAICompatibleProvider (see openai_compatible_provider.py).
"""
