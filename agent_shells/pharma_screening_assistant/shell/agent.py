"""The agent loop -- provider-agnostic session driver.

Shape borrowed from api/utils/lab_agent.py's tool-use loop, but generic
across LLM providers (not just Anthropic) and stripped of every
core-internal tool. The only tools available here are screen_compounds
and predict_admet (shell/tools/), both plain HTTP calls to the public API.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .context.system_prompts import get_system_prompt
from .llm_providers.base import LLMProvider
from .tools import admet_tool, pharma_screen_tool
from .tools.http_transport import PublicApiClient

_MAX_TOOL_ITERATIONS = 5

_TOOLS = {
    pharma_screen_tool.TOOL_SCHEMA["name"]: pharma_screen_tool,
    admet_tool.TOOL_SCHEMA["name"]: admet_tool,
}
TOOL_SCHEMAS = [pharma_screen_tool.TOOL_SCHEMA, admet_tool.TOOL_SCHEMA]


@dataclass
class AgentSession:
    mode: str = "semi_auto"
    level: str = "professional"
    history: List[Dict[str, Any]] = field(default_factory=list)


class PharmaScreeningAgent:
    def __init__(self, provider: LLMProvider, api_client: Optional[PublicApiClient] = None,
                 mode: str = "semi_auto", level: str = "professional"):
        self.provider = provider
        self.api_client = api_client or PublicApiClient()
        self.session = AgentSession(mode=mode, level=level)

    def ask(self, user_message: str) -> str:
        self.session.history.append({"role": "user", "content": user_message})
        system = get_system_prompt(self.session.mode, self.session.level)

        for _ in range(_MAX_TOOL_ITERATIONS):
            try:
                response = self.provider.complete(self.session.history, tools=TOOL_SCHEMAS, system=system)
            except Exception as exc:
                # A raw exception here (auth failure, network error, rate
                # limit...) would otherwise crash the whole REPL session.
                # Recorded as the assistant's turn (not dropped) so role
                # alternation stays valid for providers that enforce it
                # (e.g. Anthropic requires strict user/assistant turns).
                error_text = f"[provider error] {exc}"
                self.session.history.append({"role": "assistant", "content": error_text})
                return error_text
            if not response.tool_calls:
                self.session.history.append({"role": "assistant", "content": response.text})
                return response.text

            self.session.history.append({"role": "assistant", "content": response.text or ""})
            for call in response.tool_calls:
                result = self._execute_tool(call.name, call.arguments)
                self.session.history.append({
                    "role": "user",
                    "content": f"[tool_result:{call.name}] {result}",
                })

        return ("Reached the tool-call iteration limit without a final answer -- "
                "please rephrase or narrow the request.")

    def _execute_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        module = _TOOLS.get(name)
        if module is None:
            return {"error": f"unknown tool '{name}'"}
        try:
            return module.run(self.api_client, **arguments)
        except Exception as exc:
            return {"error": str(exc)}
