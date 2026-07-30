"""API key resolution — env var, config file, or direct."""

import os
import json
from pathlib import Path

_CONFIG_PATH = Path.home() / ".aqoe" / "config.json"
_ENV_VAR = "AQOE_API_KEY"


def resolve_api_key(api_key: str | None = None) -> str | None:
    """Resolve API key from (in priority order):
    1. Directly passed api_key argument
    2. AQOE_API_KEY environment variable
    3. ~/.aqoe/config.json
    """
    if api_key:
        return api_key

    env_key = os.environ.get(_ENV_VAR)
    if env_key:
        return env_key

    if _CONFIG_PATH.exists():
        try:
            cfg = json.loads(_CONFIG_PATH.read_text())
            return cfg.get("api_key")
        except Exception:
            pass

    return None


def save_api_key(api_key: str) -> None:
    """Save API key to ~/.aqoe/config.json."""
    _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    cfg = {}
    if _CONFIG_PATH.exists():
        try:
            cfg = json.loads(_CONFIG_PATH.read_text())
        except Exception:
            pass
    cfg["api_key"] = api_key
    _CONFIG_PATH.write_text(json.dumps(cfg, indent=2))


def get_config_path() -> Path:
    return _CONFIG_PATH
