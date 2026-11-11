# -*- coding: utf-8 -*-
"""A non-finite float in a request body must give 422, never 500 (ISS-091).

THE CLASS, not the instance.

JSON has no NaN or Infinity. Python's `json.loads` accepts all three literals
anyway, and Starlette parses request bodies with it, so a client can put a bare
`NaN` into any JSON body and it arrives as a Python float. Pydantic then
rejects it -- correctly -- and FastAPI raises RequestValidationError whose
errors echo the offending value back in `input` (plus the raised ValueError in
`ctx`). Rendering that 422 then fails inside the strict JSON encoder:

    ValueError: Out of range float values are not JSON compliant

The break is in rendering the error response, which happens after the route
and after every validator, so no per-field `math.isfinite` check inside a
route module can prevent it. The fix therefore has to live in one place: an
`@app.exception_handler(RequestValidationError)` in api/gateway.py that
sanitises the detail.

Measured on the code before that handler existed:

    POST /api/v1/optimize            {"qubits": 10, "targets": [NaN]} -> 500
    POST /api/v1/sufficiency/screen  {"matrix": [[NaN]]}              -> 500
    POST /api/v1/sufficiency/screen  {"matrix": [[Infinity]]}         -> 500
    POST /api/v1/sufficiency/screen  {"matrix": [[1.0, 2.0]]}         -> 422

i.e. only the bodies carrying a non-finite value broke, and they broke on an
endpoint that has shipped for months as well as on a brand-new one. This file
asserts the whole class across several endpoints so that a future route cannot
reintroduce it.
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api.gateway import app                                      # noqa: E402

HEADERS = {
    "Origin": "http://localhost:3000",
    "Referer": "http://localhost:3000/",
    "X-License-Key": "UNLIMITED-TEST-KEY-DEV",
    "Content-Type": "application/json",
}

# (endpoint, raw body). Raw bytes on purpose: `json=` cannot express these,
# because the client-side serialiser refuses them -- which is exactly why the
# defect was invisible to any test that built its body with a dict.
NON_FINITE_BODIES = [
    ("/api/v1/sufficiency/screen", b'{"matrix": [[NaN]]}'),
    ("/api/v1/sufficiency/screen", b'{"matrix": [[Infinity]]}'),
    ("/api/v1/sufficiency/screen", b'{"matrix": [[-Infinity]]}'),
    ("/api/v1/sufficiency/screen", b'{"matrix": [[1.0, NaN], [0.0, 2.0]]}'),
    ("/api/v1/sufficiency/screen", b'{"matrix": [[1.0]], "restarts": NaN}'),
    ("/api/v1/optimize", b'{"qubits": 10, "targets": [NaN]}'),
    ("/api/v1/optimize", b'{"qubits": 10, "targets": [Infinity]}'),
]


@pytest.fixture(scope="module")
def client():
    # raise_server_exceptions=False so a 500 is observed as a 500 instead of
    # propagating out of the test client as the original exception.
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.mark.parametrize("url,body", NON_FINITE_BODIES,
                         ids=[f"{u.split('/')[-1]}:{b[:34].decode()}"
                              for u, b in NON_FINITE_BODIES])
def test_non_finite_literal_gives_422_not_500(client, url, body):
    r = client.post(url, content=body, headers=HEADERS)
    assert r.status_code != 500, (
        f"{url} returned 500 for a non-finite float in the body. This is "
        f"ISS-091: the 422 response itself could not be serialised because "
        f"FastAPI echoes the rejected value in the error detail. The fix is "
        f"the RequestValidationError handler in api/gateway.py, not a check "
        f"inside the route module.")
    assert r.status_code == 422, f"expected 422, got {r.status_code}"


@pytest.mark.parametrize("url,body", NON_FINITE_BODIES,
                         ids=[f"{u.split('/')[-1]}:{b[:34].decode()}"
                              for u, b in NON_FINITE_BODIES])
def test_the_422_body_is_valid_strict_json(client, url, body):
    """A 422 whose body cannot be parsed is as useless to a client as a 500."""
    import json
    r = client.post(url, content=body, headers=HEADERS)
    parsed = json.loads(r.text, parse_constant=_reject_constant)
    assert "detail" in parsed


def _reject_constant(name):
    raise AssertionError(
        f"the error response contains the bare JSON-invalid literal {name!r}; "
        f"a strict client parser would fail on it")


def test_a_finite_but_invalid_body_still_gives_422(client):
    """Control: the handler must not turn ordinary validation into something
    else. Without this, a handler that returned 422 unconditionally would make
    the tests above pass while breaking real validation."""
    r = client.post("/api/v1/sufficiency/screen",
                    content=b'{"matrix": [[1.0, 2.0]]}', headers=HEADERS)
    assert r.status_code == 422
    assert "detail" in r.json()


def test_a_valid_body_still_succeeds(client):
    """Control: the handler must not intercept successful requests."""
    r = client.post("/api/v1/sufficiency/screen",
                    content=b'{"matrix": [[2.0, -1.0], [-1.0, 2.0]], '
                            b'"restarts": 20}',
                    headers=HEADERS)
    assert r.status_code == 200, r.text[:300]


def test_the_rejected_value_is_still_named_in_the_detail(client):
    """The sanitiser must not hide WHICH value was rejected -- a 422 that says
    nothing is a worse client experience than the 500 it replaced."""
    r = client.post("/api/v1/sufficiency/screen",
                    content=b'{"matrix": [[NaN]]}', headers=HEADERS)
    text = r.text
    assert "NaN" in text, (
        "the detail no longer mentions the offending value; the sanitiser "
        "should render it as the string 'NaN', not drop it")
