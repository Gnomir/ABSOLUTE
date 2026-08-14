"""REPL entry point: `pharma-assistant` (see pyproject.toml [project.scripts])."""
from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from .agent import PharmaScreeningAgent
from .llm_providers.factory import get_provider
from .tools.http_transport import PublicApiClient


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pharma-assistant",
        description="Pharma Screening Assistant -- BYOK agent shell",
    )
    parser.add_argument("--provider", default="anthropic",
                         help="anthropic | gemini | openai | qwen | kimi | <custom openai-compatible name>")
    parser.add_argument("--model", default=None)
    parser.add_argument("--base-url", default=None, help="override provider base_url")
    parser.add_argument("--mode", default="semi_auto", choices=["manual", "semi_auto", "auto"])
    parser.add_argument("--level", default="professional", choices=["beginner", "professional"])
    parser.add_argument("--api-base-url", default="https://api.realityforge.io",
                         help="A.B.S.O.L.U.T.E. public pharma API base URL")
    parser.add_argument("--license-key", default="", help="optional -- sandbox tier works without one")
    args = parser.parse_args(argv)

    try:
        provider = get_provider(args.provider, base_url=args.base_url, model=args.model)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    api_client = PublicApiClient(base_url=args.api_base_url, license_key=args.license_key)
    agent = PharmaScreeningAgent(provider, api_client, mode=args.mode, level=args.level)

    print(f"Pharma Screening Assistant ready ({args.provider}, mode={args.mode}). Ctrl-C to exit.")
    try:
        while True:
            user_input = input("\n> ").strip()
            if not user_input:
                continue
            print(agent.ask(user_input))
    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
