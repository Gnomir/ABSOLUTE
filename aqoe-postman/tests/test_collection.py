"""
test_collection.py — Structural validation for aqoe.postman_collection.json
Run: pytest tests/test_collection.py -v
"""
import json
import os
import pytest

COLLECTION_PATH = os.path.join(os.path.dirname(__file__), '..', 'aqoe.postman_collection.json')
ENVIRONMENT_PATH = os.path.join(os.path.dirname(__file__), '..', 'aqoe.postman_environment.json')

POSTMAN_SCHEMA_V21 = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"

EXPECTED_ENDPOINTS = [
    ("POST",   "/api/v1/optimize"),
    ("GET",    "/health"),
    ("GET",    "/api/v1/billing/credits/balance"),
    ("GET",    "/api/v1/benchmark/quick"),
    ("POST",   "/api/v1/pharma/screen-smiles"),
    ("POST",   "/api/v1/pharma/admet-smiles"),
    ("POST",   "/api/v1/logistics/route"),
    ("POST",   "/api/v1/finance/portfolio"),
    ("POST",   "/api/v1/government/budget"),
    # 2026-08-22 (K-58): was "/api/v1/energy/optimize" -- the real, live
    # route is "/api/v1/energy/grid/optimize" (api/routes/energy_grid.py).
    # Found by core/integration_contract_sentinel.py's openapi-drift probe.
    ("POST",   "/api/v1/energy/grid/optimize"),
    ("POST",   "/api/v1/developer/keys"),
    ("GET",    "/api/v1/developer/keys"),
    ("GET",    "/api/v1/developer/keys/{{key_id}}/usage"),
    ("DELETE", "/api/v1/developer/keys/{{key_id}}"),
    ("GET",    "/api/v1/developer/tiers"),
    ("GET",    "/api/v1/developer/webhooks/stats"),
    ("GET",    "/api/v1/developer/webhooks/events"),
    # 2026-08-22 (K-67, closing D-01's Postman gap): built from
    # aqoe-openapi/openapi.yaml's synergy paths via
    # scripts/generate_postman_synergy.py -- not hand-typed.
    ("GET",    "/api/v1/synergy/certificates"),
    ("GET",    "/api/v1/synergy/certificates/compliance-summary"),
    ("POST",   "/api/v1/synergy/certificates/validate"),
    ("GET",    "/api/v1/synergy/certificates/{{certificate_id}}"),
    ("GET",    "/api/v1/synergy/certificates/{{certificate_id}}/attestation"),
    ("POST",   "/api/v1/synergy/certificates/{{certificate_id}}/export"),
    ("POST",   "/api/v1/synergy/certificates/{{certificate_id}}/validate-full"),
    ("POST",   "/api/v1/synergy/certified-hyperopt"),
    ("POST",   "/api/v1/synergy/certified-nas"),
    ("POST",   "/api/v1/synergy/certified-nas/stream"),
    ("GET",    "/api/v1/synergy/status"),
    ("POST",   "/api/v1/synergy/verify-architecture"),
]

# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def collection():
    with open(COLLECTION_PATH, encoding="utf-8") as f:
        return json.load(f)

@pytest.fixture(scope="module")
def environment():
    with open(ENVIRONMENT_PATH, encoding="utf-8") as f:
        return json.load(f)

def _collect_requests(items):
    """Recursively yield all request dicts from items (folders + requests)."""
    for item in items:
        if "request" in item:
            yield item
        if "item" in item:
            yield from _collect_requests(item["item"])

def _raw_url(request):
    """Return raw URL string from a Postman request object."""
    url = request.get("url", {})
    if isinstance(url, str):
        return url
    return url.get("raw", "")

def _url_path(raw_url):
    """Extract path from base_url-prefixed raw URL."""
    raw = raw_url.replace("{{base_url}}", "")
    # strip query string
    return raw.split("?")[0]

# ── Collection metadata tests ─────────────────────────────────────────────

def test_collection_file_exists():
    assert os.path.isfile(COLLECTION_PATH)

def test_collection_is_valid_json(collection):
    assert isinstance(collection, dict)

def test_collection_schema_url(collection):
    assert collection["info"]["schema"] == POSTMAN_SCHEMA_V21

def test_collection_name(collection):
    assert collection["info"]["name"] == "AQOE Developer API"

def test_collection_has_version(collection):
    v = collection["info"]["version"]
    assert v["major"] == 1 and v["minor"] == 0

def test_collection_has_items(collection):
    assert len(collection["item"]) >= 5

# ── Variable tests ────────────────────────────────────────────────────────

def test_collection_has_variable_base_url(collection):
    keys = {v["key"] for v in collection["variable"]}
    assert "base_url" in keys

def test_collection_has_variable_api_key(collection):
    keys = {v["key"] for v in collection["variable"]}
    assert "api_key" in keys

def test_collection_has_variable_key_id(collection):
    keys = {v["key"] for v in collection["variable"]}
    assert "key_id" in keys

def test_base_url_default_value(collection):
    for v in collection["variable"]:
        if v["key"] == "base_url":
            assert "realityforge.io" in v["value"]

# ── Auth tests ────────────────────────────────────────────────────────────

def test_collection_has_auth(collection):
    assert "auth" in collection

def test_collection_auth_type_bearer(collection):
    assert collection["auth"]["type"] == "bearer"

def test_collection_auth_uses_api_key_variable(collection):
    bearer = collection["auth"]["bearer"]
    tokens = [b["value"] for b in bearer]
    assert any("api_key" in t for t in tokens)

# ── Pre-request script tests ──────────────────────────────────────────────

def test_collection_has_prerequest_script(collection):
    scripts = [e for e in collection.get("event", []) if e["listen"] == "prerequest"]
    assert len(scripts) >= 1

def test_prerequest_routes_x_license_key(collection):
    scripts = [e for e in collection.get("event", []) if e["listen"] == "prerequest"]
    code = "\n".join(scripts[0]["script"]["exec"])
    assert "X-License-Key" in code
    assert "aqoe_" in code

# ── Endpoint presence tests ───────────────────────────────────────────────

def _endpoint_exists(collection, method, path):
    for req in _collect_requests(collection["item"]):
        raw = _raw_url(req["request"])
        if req["request"]["method"].upper() == method.upper():
            if _url_path(raw) == path:
                return True
    return False

@pytest.mark.parametrize("method,path", EXPECTED_ENDPOINTS)
def test_endpoint_present(collection, method, path):
    assert _endpoint_exists(collection, method, path), \
        f"Missing endpoint: {method} {path}"

# ── Request quality tests ─────────────────────────────────────────────────

def test_all_post_requests_have_body(collection):
    for req in _collect_requests(collection["item"]):
        r = req["request"]
        if r["method"].upper() == "POST":
            body = r.get("body", {})
            assert body.get("mode") == "raw" and body.get("raw"), \
                f"POST request '{req['name']}' missing raw body"

def test_all_requests_have_test_events(collection):
    for req in _collect_requests(collection["item"]):
        events = req.get("event", [])
        test_events = [e for e in events if e["listen"] == "test"]
        assert len(test_events) >= 1, \
            f"Request '{req['name']}' has no test event"

def test_compute_request_body_has_qubits(collection):
    for req in _collect_requests(collection["item"]):
        raw = _raw_url(req["request"])
        if "/optimize" in raw and req["request"]["method"] == "POST":
            body = json.loads(req["request"]["body"]["raw"])
            assert "qubits" in body
            assert "target" in body
            return
    pytest.fail("Compute (optimize) request not found")

def test_screen_request_body_has_compounds(collection):
    for req in _collect_requests(collection["item"]):
        raw = _raw_url(req["request"])
        if "screen-smiles" in raw:
            body = json.loads(req["request"]["body"]["raw"])
            assert "compounds" in body
            assert isinstance(body["compounds"], list)
            assert len(body["compounds"]) > 0
            return
    pytest.fail("Screen SMILES request not found")

def test_create_key_test_saves_key_id(collection):
    for req in _collect_requests(collection["item"]):
        if req["name"] == "Create Key":
            events = req.get("event", [])
            test_events = [e for e in events if e["listen"] == "test"]
            code = "\n".join(test_events[0]["script"]["exec"])
            assert "key_id" in code
            return
    pytest.fail("Create Key request not found")

def test_total_request_count(collection):
    reqs = list(_collect_requests(collection["item"]))
    assert len(reqs) == len(EXPECTED_ENDPOINTS), \
        f"Expected {len(EXPECTED_ENDPOINTS)} requests, found {len(reqs)}"

# ── Environment file tests ────────────────────────────────────────────────

def test_environment_file_exists():
    assert os.path.isfile(ENVIRONMENT_PATH)

def test_environment_has_base_url(environment):
    keys = {v["key"] for v in environment["values"]}
    assert "base_url" in keys

def test_environment_has_api_key(environment):
    keys = {v["key"] for v in environment["values"]}
    assert "api_key" in keys

def test_environment_api_key_is_secret_type(environment):
    for v in environment["values"]:
        if v["key"] == "api_key":
            assert v["type"] == "secret"
            return
    pytest.fail("api_key variable not found in environment")
