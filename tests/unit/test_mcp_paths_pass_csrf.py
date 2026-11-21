"""ISS-108: кожен POST, який робить MCP-сервер, мусить пройти CSRF без Origin.

MCP-клієнт (stdio, Claude Desktop) автентифікується заголовком X-License-Key і
ніколи не надсилає Origin/Referer. Шлях, якого немає в `_EXEMPT_PATHS`,
отримує «403 Missing Origin or Referer header» з будь-яким валідним ключем —
так 21.11.2026 впали `holomisha_certify` і `holomisha_self_heal`. Запобіжник
ISS-090/093 (`test_license_path_registration.py`) охоплює лише маршрути з
`_gate_free_tier()`, тому маршрут без цього гейта з нього випав.

Тут джерело правди — сам MCP-сервер: AST бере кожен літеральний шлях з
`api.post(...)` / `api.post_multipart(...)`, а не перелік, який хтось
підтримує вручну.
"""
import ast
from pathlib import Path

import pytest

from api.middleware.csrf_protection import _EXEMPT_PATHS

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "mcp_server" / "server.py"
API_PREFIX = "/api/v1"   # mcp_server/_api.py::_BASE
_UNSAFE_CALLS = {"post", "post_multipart"}


def _mcp_post_paths():
    tree = ast.parse(SERVER.read_text(encoding="utf-8"))
    paths = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in _UNSAFE_CALLS
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "api"):
            first = node.args[0] if node.args else None
            assert isinstance(first, ast.Constant) and isinstance(first.value, str), (
                f"server.py:{node.lineno}: шлях POST не літерал — запобіжник не може "
                "його перевірити; винесіть шлях у літерал")
            paths.add(API_PREFIX + first.value)
    return sorted(paths)


def test_the_scan_sees_the_mcp_calls():
    paths = _mcp_post_paths()
    assert len(paths) >= 15, paths   # 21.11.2026: 19 POST-шляхів
    assert "/api/v1/holomisha/certify" in paths


@pytest.mark.parametrize("path", _mcp_post_paths())
def test_every_mcp_post_path_is_csrf_exempt(path):
    # та сама перевірка, що в csrf_protection_middleware (крок 2)
    assert any(path.startswith(p) for p in _EXEMPT_PATHS), (
        f"{path}: MCP-клієнт не надсилає Origin — без запису в "
        "api/middleware/csrf_protection.py::_EXEMPT_PATHS кожен виклик дасть 403")


def test_certify_result_domains_are_accepted_by_the_api():
    """ISS-108(б): MCP пропонував і за замовчуванням слав домен "general",
    а API приймає лише значення AISystemDomain — кожен виклик давав 422."""
    import asyncio
    import sys
    from api.utils.eu_ai_act import AISystemDomain

    sys.path.insert(0, str(ROOT / "mcp_server"))
    import server  # noqa: E402

    tool = next(t for t in asyncio.run(server.list_tools()) if t.name == "certify_result")
    dom = tool.inputSchema["properties"]["domain"]
    valid = {d.value for d in AISystemDomain}
    assert set(dom["enum"]) <= valid, set(dom["enum"]) - valid
    assert dom["default"] in dom["enum"]
