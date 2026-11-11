# -*- coding: utf-8 -*-
"""Guard for a defect class that has now shipped four times.

A route module that gates itself with `_gate_free_tier()` reads
`request.state.license` to decide whether the caller is licensed or must fall
back to the credit-metered free tier. That attribute is only ever set by
`api/middleware/license_checker.py`, and the middleware returns early unless
the request path is either a "quantum endpoint" or listed in
`_OPTIONAL_LICENSE_PATHS`.

So a new prefix that is absent from that set silently loses license handling:
the middleware skips it, `request.state.license` stays unset, and every
caller -- including one presenting a perfectly valid `X-License-Key` -- is
pushed into the free-tier branch and gets 401 or 402.

Four occurrences so far, each found by running a real request rather than by
reading the code:
  * /api/v1/reproducibility  (13.08.2026)
  * /api/v1/genomics         (K-172, 29.08.2026)
  * /api/v1/universal-cascade(K-173, 29.08.2026)
  * /api/v1/sufficiency      (ISS-090, 10.11.2026)

And the SAME class holds for a second allowlist, `_EXEMPT_PATHS` in
api/middleware/csrf_protection.py: a route missing from THAT one gets 403
"Missing Origin or Referer header" from every command-line and SDK
client, since neither has a browser origin. That list carries its own
record of the same mistake (/api/v1/dialogue, K-123/K-125, 25.08.2026,
"a real SDK caller sends X-License-Key but never Origin/Referer, so
every call 403'd"), and /api/v1/sufficiency repeated it on 10.11.2026
(ISS-093) -- caught by running the real `aqoe sufficiency` command
against the deployed container. A prefix can be present in one list and
absent from the other, which fails DIFFERENTLY (402 vs 403), so both are
checked here for every gated module.

Fixing the fourth instance alone would guarantee a fifth. This test fixes the
class: it derives every gated module's prefix from its own decorators and
fails if the middleware does not know about it.
"""
import ast
from pathlib import Path

import pytest

from api.middleware.csrf_protection import _EXEMPT_PATHS
from api.middleware.license_checker import _OPTIONAL_LICENSE_PATHS

ROUTES_DIR = Path(__file__).resolve().parent.parent.parent / "api" / "routes"
GATE_NAMES = {"_gate_free_tier"}

# Every middleware allowlist a route authenticating by X-License-Key has
# to appear in, with what goes wrong when it does not. Both failures were
# found by running a real client, never by reading the code.
ALLOWLISTS = {
    "_OPTIONAL_LICENSE_PATHS (api/middleware/license_checker.py)":
        (_OPTIONAL_LICENSE_PATHS,
         "the middleware never sets request.state.license, so "
         "_gate_free_tier() pushes every caller into the credit-metered "
         "free tier and a valid X-License-Key gets 401/402 (ISS-090)"),
    "_EXEMPT_PATHS (api/middleware/csrf_protection.py)":
        (_EXEMPT_PATHS,
         "CSRF protection demands an Origin or Referer header, which no "
         "command-line or SDK client has, so every call gets 403 "
         "regardless of the key (ISS-093)"),
}


def _route_prefixes(tree):
    """First path segment of every @router.<verb>("/seg/...") decorator."""
    segs = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call):
                continue
            func = dec.func
            if not (isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "router"):
                continue
            for arg in dec.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    parts = [s for s in arg.value.split("/") if s]
                    if parts:
                        segs.add(parts[0])
    return segs


def _gated_modules():
    """Route modules that call a free-tier gate, with their prefixes."""
    out = {}
    for path in sorted(ROUTES_DIR.glob("*.py")):
        src = path.read_text(encoding="utf-8")
        if not any(g in src for g in GATE_NAMES):
            continue
        tree = ast.parse(src)
        calls = {
            n.func.id
            for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
        }
        if not (calls & GATE_NAMES):
            continue          # imported or defined but never called
        segs = _route_prefixes(tree)
        if segs:
            out[path.name] = segs
    return out


def test_discovery_actually_finds_the_gated_modules():
    """If this finds nothing the real test below would pass vacuously."""
    mods = _gated_modules()
    assert len(mods) >= 3, f"expected several gated modules, found {mods}"
    assert "sufficiency.py" in mods, (
        "sufficiency.py calls _gate_free_tier and must be discovered")


@pytest.mark.parametrize("allowlist", sorted(ALLOWLISTS))
@pytest.mark.parametrize("module", sorted(_gated_modules()))
def test_every_gated_prefix_is_in_every_middleware_allowlist(module, allowlist):
    known, consequence = ALLOWLISTS[allowlist]
    segs = _gated_modules()[module]
    missing = []
    for seg in sorted(segs):
        prefix = f"/api/v1/{seg}"
        if not any(prefix.startswith(k) for k in known):
            missing.append(prefix)
    assert not missing, (
        f"{module} gates itself with _gate_free_tier() and so authenticates "
        f"by X-License-Key, but these prefixes are absent from {allowlist}: "
        f"{missing}. Consequence: {consequence}. Add the prefix to that set "
        f"— the module docstring lists the earlier occurrences."
    )


@pytest.mark.parametrize("allowlist", sorted(ALLOWLISTS))
def test_sufficiency_prefix_is_registered_everywhere(allowlist):
    """The instances that prompted the class guard, pinned explicitly."""
    known, consequence = ALLOWLISTS[allowlist]
    assert "/api/v1/sufficiency" in known, consequence
