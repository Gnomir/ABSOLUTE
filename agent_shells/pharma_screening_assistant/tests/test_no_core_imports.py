# -*- coding: utf-8 -*-
"""Guard test: this shell must never import A.B.S.O.L.U.T.E.'s proprietary
core or internal API/holomisha code -- that is the entire point of the
BYOK agent-shell architecture (see docs/strategic/AGENT_SHELLS_BYOK_PLATFORM.md).
This test scans every .py file under shell/ for the forbidden import
patterns, so a future contributor cannot silently reintroduce the coupling
that api/utils/lab_agent.py has.
"""
import re
from pathlib import Path

import pytest

SHELL_ROOT = Path(__file__).resolve().parent.parent / "shell"

_FORBIDDEN_PATTERNS = [
    re.compile(r"^\s*import\s+core(\.|\s|$)", re.MULTILINE),
    re.compile(r"^\s*from\s+core(\.|\s+import)", re.MULTILINE),
    re.compile(r"^\s*import\s+api(\.|\s|$)", re.MULTILINE),
    re.compile(r"^\s*from\s+api(\.|\s+import)", re.MULTILINE),
    re.compile(r"^\s*import\s+holomisha(\.|\s|$)", re.MULTILINE),
    re.compile(r"^\s*from\s+holomisha(\.|\s+import)", re.MULTILINE),
]


def _all_shell_py_files():
    if not SHELL_ROOT.is_dir():
        return []
    return sorted(SHELL_ROOT.rglob("*.py"))


def test_shell_root_exists():
    assert SHELL_ROOT.is_dir(), f"expected {SHELL_ROOT} to exist"


@pytest.mark.parametrize(
    "path", _all_shell_py_files(),
    ids=lambda p: str(p.relative_to(SHELL_ROOT)) if SHELL_ROOT.is_dir() else str(p),
)
def test_file_does_not_import_core_or_api_or_holomisha(path):
    text = path.read_text(encoding="utf-8")
    for pattern in _FORBIDDEN_PATTERNS:
        match = pattern.search(text)
        assert match is None, (
            f"{path.relative_to(SHELL_ROOT)} imports a forbidden module "
            f"({match.group(0)!r}) -- agent shells must never import "
            f"core/api/holomisha, see docs/strategic/AGENT_SHELLS_BYOK_PLATFORM.md"
        )


def test_at_least_one_file_was_scanned():
    # Guards against the parametrize silently collecting zero cases if the
    # shell/ tree is ever moved/renamed -- an empty parametrize passes
    # trivially and would hide a real regression.
    assert len(_all_shell_py_files()) >= 5
