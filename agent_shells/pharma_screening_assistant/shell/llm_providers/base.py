"""Provider-agnostic LLM interface -- every adapter implements this contract.

The shell never hard-imports a vendor SDK at module load time; each SDK is
an optional extra (see pyproject.toml) so a client only installs the
dependency for the provider they actually use.
"""
from __future__ import annotations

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


class LLMProvider(Protocol):
    """A single request/response turn against a chat-completion API.

    `messages` follows the common [{"role": ..., "content": ...}, ...]
    shape. `tools` is the shell's own tool schema (shell/tools/) -- each
    adapter translates it into whatever shape its vendor API expects.
    """

    def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        system: Optional[str] = None,
    ) -> ProviderResponse:
        ...
