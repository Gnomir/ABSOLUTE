# -*- coding: utf-8 -*-
"""Provider adapters, each exercised against an injected fake client double --
no real network access or API key needed. Mirrors the injectable-transport
testing pattern already used across aqoe-* packages (aqoe_http.py, http_fn).
"""
from types import SimpleNamespace

import pytest

from shell.llm_providers.anthropic_provider import AnthropicProvider
from shell.llm_providers.gemini_provider import GeminiProvider
from shell.llm_providers.openai_compatible_provider import OpenAICompatibleProvider
from shell.llm_providers.factory import get_provider

_TOOLS = [{
    "name": "screen_compounds",
    "description": "screen",
    "input_schema": {"type": "object", "properties": {"compounds": {"type": "array"}}},
}]


class FakeAnthropicMessages:
    def __init__(self, response):
        self._response = response
        self.last_kwargs = None

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return self._response


class FakeAnthropicClient:
    def __init__(self, response):
        self.messages = FakeAnthropicMessages(response)


def _text_block(text):
    return SimpleNamespace(type="text", text=text)


def _tool_use_block(id_, name, input_):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=input_)


class TestAnthropicProvider:

    def test_requires_api_key_without_injected_client(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        with pytest.raises(ValueError):
            AnthropicProvider()

    def test_plain_text_response(self):
        response = SimpleNamespace(content=[_text_block("hello")], stop_reason="end_turn")
        client = FakeAnthropicClient(response)
        provider = AnthropicProvider(api_key="test-key", client=client)
        result = provider.complete([{"role": "user", "content": "hi"}])
        assert result.text == "hello"
        assert result.tool_calls == []
        assert client.messages.last_kwargs["model"] == provider.model

    def test_tool_use_response_is_parsed(self):
        response = SimpleNamespace(
            content=[_tool_use_block("call_1", "screen_compounds", {"compounds": ["CCO"]})],
            stop_reason="tool_use",
        )
        client = FakeAnthropicClient(response)
        provider = AnthropicProvider(api_key="test-key", client=client)
        result = provider.complete([{"role": "user", "content": "screen ethanol"}], tools=_TOOLS)
        assert result.tool_calls[0].name == "screen_compounds"
        assert result.tool_calls[0].arguments == {"compounds": ["CCO"]}
        assert client.messages.last_kwargs["tools"][0]["name"] == "screen_compounds"

    def test_system_prompt_forwarded(self):
        response = SimpleNamespace(content=[_text_block("ok")], stop_reason="end_turn")
        client = FakeAnthropicClient(response)
        provider = AnthropicProvider(api_key="test-key", client=client)
        provider.complete([{"role": "user", "content": "hi"}], system="be terse")
        assert client.messages.last_kwargs["system"] == "be terse"


class FakeOpenAIChatCompletions:
    def __init__(self, response):
        self._response = response
        self.last_kwargs = None

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return self._response


class FakeOpenAIClient:
    def __init__(self, response):
        self.chat = SimpleNamespace(completions=FakeOpenAIChatCompletions(response))


def _openai_response(content=None, tool_calls=None, finish_reason="stop"):
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    choice = SimpleNamespace(message=message, finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice])


class TestOpenAICompatibleProvider:

    def test_requires_api_key_without_injected_client(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(ValueError):
            OpenAICompatibleProvider(preset="openai")

    def test_plain_text_response(self):
        response = _openai_response(content="hello")
        client = FakeOpenAIClient(response)
        provider = OpenAICompatibleProvider(preset="openai", api_key="test-key", client=client)
        result = provider.complete([{"role": "user", "content": "hi"}])
        assert result.text == "hello"
        assert result.tool_calls == []

    def test_tool_call_response_is_parsed(self):
        function = SimpleNamespace(name="screen_compounds", arguments='{"compounds": ["CCO"]}')
        tool_call = SimpleNamespace(id="call_1", function=function)
        response = _openai_response(content=None, tool_calls=[tool_call], finish_reason="tool_calls")
        client = FakeOpenAIClient(response)
        provider = OpenAICompatibleProvider(preset="openai", api_key="test-key", client=client)
        result = provider.complete([{"role": "user", "content": "screen ethanol"}], tools=_TOOLS)
        assert result.tool_calls[0].name == "screen_compounds"
        assert result.tool_calls[0].arguments == {"compounds": ["CCO"]}

    def test_qwen_preset_uses_dashscope_base_url(self):
        response = _openai_response(content="ok")
        client = FakeOpenAIClient(response)
        provider = OpenAICompatibleProvider(preset="qwen", api_key="test-key", client=client)
        assert "dashscope.aliyuncs.com" in provider.base_url

    def test_kimi_preset_uses_moonshot_base_url(self):
        response = _openai_response(content="ok")
        client = FakeOpenAIClient(response)
        provider = OpenAICompatibleProvider(preset="kimi", api_key="test-key", client=client)
        assert "moonshot.cn" in provider.base_url

    def test_system_prompt_prepended_as_message(self):
        response = _openai_response(content="ok")
        client = FakeOpenAIClient(response)
        provider = OpenAICompatibleProvider(preset="openai", api_key="test-key", client=client)
        provider.complete([{"role": "user", "content": "hi"}], system="be terse")
        first_message = client.chat.completions.last_kwargs["messages"][0]
        assert first_message == {"role": "system", "content": "be terse"}

    def test_unknown_preset_without_base_url_raises(self):
        with pytest.raises(ValueError):
            OpenAICompatibleProvider(preset="totally-unknown-vendor", api_key="test-key")


class FakePart:
    def __init__(self, text=None, function_call=None):
        self.text = text
        self.function_call = function_call


class FakeContent:
    def __init__(self, parts):
        self.parts = parts


class FakeCandidate:
    def __init__(self, parts, finish_reason="STOP"):
        self.content = FakeContent(parts)
        self.finish_reason = finish_reason


class FakeGeminiClient:
    def __init__(self, response):
        self._response = response
        self.last_call = None
        self.system_instruction = None

    def generate_content(self, history, **kwargs):
        self.last_call = (history, kwargs)
        return self._response


class TestGeminiProvider:

    def test_requires_api_key_without_injected_client(self, monkeypatch):
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with pytest.raises(ValueError):
            GeminiProvider()

    def test_plain_text_response(self):
        response = SimpleNamespace(candidates=[FakeCandidate([FakePart(text="hello")])])
        client = FakeGeminiClient(response)
        provider = GeminiProvider(api_key="test-key", client=client)
        result = provider.complete([{"role": "user", "content": "hi"}])
        assert result.text == "hello"
        assert result.tool_calls == []

    def test_tool_call_response_is_parsed(self):
        fn = SimpleNamespace(name="screen_compounds", args={"compounds": ["CCO"]})
        response = SimpleNamespace(candidates=[FakeCandidate([FakePart(function_call=fn)])])
        client = FakeGeminiClient(response)
        provider = GeminiProvider(api_key="test-key", client=client)
        result = provider.complete([{"role": "user", "content": "screen ethanol"}], tools=_TOOLS)
        assert result.tool_calls[0].name == "screen_compounds"
        assert result.tool_calls[0].arguments == {"compounds": ["CCO"]}

    def test_assistant_role_mapped_to_model(self):
        response = SimpleNamespace(candidates=[FakeCandidate([FakePart(text="ok")])])
        client = FakeGeminiClient(response)
        provider = GeminiProvider(api_key="test-key", client=client)
        provider.complete([{"role": "assistant", "content": "prior turn"}])
        history, _ = client.last_call
        assert history[0]["role"] == "model"


class TestProviderFactory:

    def test_get_anthropic_provider(self):
        provider = get_provider("anthropic", api_key="k", client=FakeAnthropicClient(
            SimpleNamespace(content=[], stop_reason="end_turn")))
        assert isinstance(provider, AnthropicProvider)

    def test_get_gemini_provider(self):
        provider = get_provider("gemini", api_key="k", client=FakeGeminiClient(
            SimpleNamespace(candidates=[])))
        assert isinstance(provider, GeminiProvider)

    def test_get_qwen_provider_via_factory(self):
        provider = get_provider("qwen", api_key="k", client=FakeOpenAIClient(_openai_response("ok")))
        assert isinstance(provider, OpenAICompatibleProvider)
        assert "dashscope" in provider.base_url

    def test_unknown_provider_without_base_url_raises(self):
        with pytest.raises(ValueError):
            get_provider("mystery-vendor", api_key="k")

    def test_custom_provider_with_base_url_works(self):
        provider = get_provider("groq", api_key="k", base_url="https://api.groq.com/openai/v1",
                                 model="llama-3", client=FakeOpenAIClient(_openai_response("ok")))
        assert isinstance(provider, OpenAICompatibleProvider)
        assert provider.base_url == "https://api.groq.com/openai/v1"
