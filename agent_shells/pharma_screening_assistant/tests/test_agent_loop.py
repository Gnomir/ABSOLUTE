# -*- coding: utf-8 -*-
"""Orchestration logic (shell/agent.py), tested with a fake LLM provider
double -- no real network access or API key needed for the LLM side; the
tool side goes through a spy HTTP transport, same as test_tools.py.
"""
import json

from shell.agent import PharmaScreeningAgent
from shell.llm_providers.base import ProviderResponse, ToolCall
from shell.tools.http_transport import PublicApiClient


class SpyTransport:
    def __init__(self, status=200, body=None):
        self.status = status
        self.body = body if body is not None else {}
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append({"method": method, "url": url, "body": body})
        return self.status, json.dumps(self.body)


class FakeProvider:
    """Returns a scripted sequence of responses, one per .complete() call."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def complete(self, messages, tools=None, system=None):
        self.calls.append({"messages": list(messages), "tools": tools, "system": system})
        return self._responses.pop(0)


class TestPharmaScreeningAgent:

    def test_plain_text_response_no_tool_calls(self):
        provider = FakeProvider([ProviderResponse(text="Hello, how can I help?")])
        agent = PharmaScreeningAgent(provider)
        reply = agent.ask("hi")
        assert reply == "Hello, how can I help?"
        assert len(provider.calls) == 1

    def test_system_prompt_reflects_mode_and_level(self):
        provider = FakeProvider([ProviderResponse(text="ok")])
        agent = PharmaScreeningAgent(provider, mode="auto", level="beginner")
        agent.ask("hi")
        system = provider.calls[0]["system"]
        assert "AUTO" in system
        assert "BEGINNER" in system

    def test_tool_call_is_executed_and_result_fed_back(self):
        spy = SpyTransport(body={"hits": [{"smiles": "CCO", "drug_potency_class": "POTENT"}]})
        client = PublicApiClient(base_url="https://api.realityforge.io", http_fn=spy)

        tool_call_response = ProviderResponse(
            text="",
            tool_calls=[ToolCall(id="c1", name="screen_compounds",
                                  arguments={"compounds": ["CCO"], "target_protein": "EGFR"})],
        )
        final_response = ProviderResponse(text="Found 1 potent hit: CCO.")
        provider = FakeProvider([tool_call_response, final_response])

        agent = PharmaScreeningAgent(provider, api_client=client)
        reply = agent.ask("screen ethanol against EGFR")

        assert reply == "Found 1 potent hit: CCO."
        assert len(spy.calls) == 1
        assert spy.calls[0]["url"] == "https://api.realityforge.io/api/v1/pharma/screen-smiles"
        # the tool result must have been fed back into the second .complete() call
        second_call_messages = provider.calls[1]["messages"]
        assert any("screen_compounds" in str(m.get("content", "")) for m in second_call_messages)

    def test_unknown_tool_name_reports_error_without_crashing(self):
        tool_call_response = ProviderResponse(
            text="", tool_calls=[ToolCall(id="c1", name="not_a_real_tool", arguments={})],
        )
        final_response = ProviderResponse(text="handled gracefully")
        provider = FakeProvider([tool_call_response, final_response])
        agent = PharmaScreeningAgent(provider)
        reply = agent.ask("do something weird")
        assert reply == "handled gracefully"

    def test_provider_exception_returns_clean_error_not_crash(self):
        # Found via a real live check (07.08.2026): a fake ANTHROPIC_API_KEY
        # produced a real anthropic.AuthenticationError from the real
        # Anthropic API, and it crashed the whole REPL with an unhandled
        # traceback instead of a usable error message.
        class ExplodingProvider:
            def complete(self, messages, tools=None, system=None):
                raise RuntimeError("Error code: 401 - invalid x-api-key")

        agent = PharmaScreeningAgent(ExplodingProvider())
        reply = agent.ask("hello")
        assert "provider error" in reply.lower()
        assert "401" in reply

    def test_provider_exception_keeps_role_alternation_valid(self):
        class ExplodingProvider:
            def complete(self, messages, tools=None, system=None):
                raise RuntimeError("boom")

        agent = PharmaScreeningAgent(ExplodingProvider())
        agent.ask("hello")
        roles = [m["role"] for m in agent.session.history]
        assert roles == ["user", "assistant"]

    def test_iteration_limit_stops_infinite_tool_loop(self):
        looping_response = ProviderResponse(
            text="", tool_calls=[ToolCall(id="c1", name="screen_compounds",
                                           arguments={"compounds": ["CCO"], "target_protein": "EGFR"})],
        )
        spy = SpyTransport(body={"hits": []})
        client = PublicApiClient(http_fn=spy)
        provider = FakeProvider([looping_response] * 5)
        agent = PharmaScreeningAgent(provider, api_client=client)
        reply = agent.ask("loop forever")
        assert "iteration limit" in reply.lower()
        assert len(provider.calls) == 5
