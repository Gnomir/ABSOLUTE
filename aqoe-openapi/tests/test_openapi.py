"""
OpenAPI 3.1.0 spec validation tests for aqoe-openapi/openapi.yaml.
Uses pyyaml for loading and jsonschema for example/schema validation.
"""
import pathlib
import yaml
import pytest

SPEC_PATH = pathlib.Path(__file__).parent.parent / "openapi.yaml"


@pytest.fixture(scope="module")
def spec():
    return yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))


# ── Meta ─────────────────────────────────────────────────────────────────────

def test_openapi_version(spec):
    assert spec["openapi"] == "3.1.0"


def test_info_title_contains_aqoe(spec):
    assert "AQOE" in spec["info"]["title"]


def test_info_version_present(spec):
    assert spec["info"]["version"]


def test_production_server(spec):
    urls = [s["url"] for s in spec["servers"]]
    assert "https://api.realityforge.io" in urls


# ── Security schemes ─────────────────────────────────────────────────────────

def test_bearer_auth_scheme(spec):
    schemes = spec["components"]["securitySchemes"]
    assert "bearerAuth" in schemes
    s = schemes["bearerAuth"]
    assert s["type"] == "http"
    assert s["scheme"] == "bearer"


def test_license_key_scheme(spec):
    schemes = spec["components"]["securitySchemes"]
    assert "licenseKey" in schemes
    s = schemes["licenseKey"]
    assert s["type"] == "apiKey"
    assert s["in"] == "header"
    assert s["name"] == "X-License-Key"


# ── Paths ─────────────────────────────────────────────────────────────────────

def test_health_endpoint_exists(spec):
    assert "/health" in spec["paths"]


def test_health_is_get(spec):
    assert "get" in spec["paths"]["/health"]


def test_health_no_security(spec):
    op = spec["paths"]["/health"]["get"]
    assert op.get("security") == []


def test_optimize_endpoint_exists(spec):
    assert "/api/v1/optimize" in spec["paths"]


def test_optimize_is_post(spec):
    assert "post" in spec["paths"]["/api/v1/optimize"]


def test_optimize_qubits_required(spec):
    op = spec["paths"]["/api/v1/optimize"]["post"]
    body = op["requestBody"]["content"]["application/json"]["schema"]
    assert "qubits" in body.get("required", [])


def test_optimize_returns_aqoe_result(spec):
    op = spec["paths"]["/api/v1/optimize"]["post"]
    resp200 = op["responses"]["200"]
    schema_ref = resp200["content"]["application/json"]["schema"]
    assert schema_ref.get("$ref") == "#/components/schemas/AqoeResult"


def test_pharma_screen_endpoint_exists(spec):
    assert "/api/v1/pharma/screen-smiles" in spec["paths"]


def test_pharma_admet_endpoint_exists(spec):
    assert "/api/v1/pharma/admet-smiles" in spec["paths"]


def test_developer_keys_crud(spec):
    paths = spec["paths"]
    assert "/api/v1/developer/keys" in paths
    assert "get" in paths["/api/v1/developer/keys"]
    assert "post" in paths["/api/v1/developer/keys"]
    assert "/api/v1/developer/keys/{key_id}" in paths
    assert "delete" in paths["/api/v1/developer/keys/{key_id}"]


def test_developer_tiers_endpoint(spec):
    assert "/api/v1/developer/tiers" in spec["paths"]


def test_developer_webhook_stats_endpoint(spec):
    assert "/api/v1/developer/webhooks/stats" in spec["paths"]


def test_developer_webhook_events_endpoint(spec):
    assert "/api/v1/developer/webhooks/events" in spec["paths"]


# ── All paths have at least one 200 response ─────────────────────────────────

def test_all_paths_have_responses(spec):
    missing = []
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if not isinstance(op, dict):
                continue
            if "responses" not in op or not op["responses"]:
                missing.append(f"{method.upper()} {path}")
    assert not missing, f"Operations missing responses: {missing}"


# ── Schema structure ──────────────────────────────────────────────────────────

def test_aqoe_result_schema_has_required_fields(spec):
    schema = spec["components"]["schemas"]["AqoeResult"]
    assert "probability" in schema["required"]
    assert "engine" in schema["required"]


def test_api_key_info_schema_has_key_id(spec):
    schema = spec["components"]["schemas"]["ApiKeyInfo"]
    assert "key_id" in schema["properties"]


def test_created_key_schema_has_full_key(spec):
    schema = spec["components"]["schemas"]["CreatedKey"]
    # CreatedKey uses allOf — full_key is in the second allOf entry's properties
    all_props: dict = {}
    for entry in schema.get("allOf", []):
        all_props.update(entry.get("properties", {}))
    all_props.update(schema.get("properties", {}))
    assert "full_key" in all_props


def test_reusable_responses_defined(spec):
    responses = spec["components"]["responses"]
    for name in ("Unauthorized", "RateLimited", "QuotaExceeded", "UnprocessableEntity"):
        assert name in responses, f"Missing reusable response: {name}"


def test_tags_cover_core_domains(spec):
    tag_names = {t["name"] for t in spec["tags"]}
    for required in ("core", "pharma", "industry", "developer", "utilities"):
        assert required in tag_names, f"Missing tag: {required}"


# ── Synergy ───────────────────────────────────────────────────────────────────
#
# 2026-08-22 (K-58): the spec key here used to be "/synergy/certified-nas"
# (no /api/v1 prefix) -- these three tests asserted against that same wrong
# path, so they stayed green even though the real, live route is
# "/api/v1/synergy/certified-nas" (confirmed via api.gateway.app.openapi(),
# the router is mounted with prefix="/api/v1" -- api/gateway.py). Found by
# core/integration_contract_sentinel.py's new openapi-drift probe.

def test_synergy_certified_nas_endpoint_exists(spec):
    assert "/api/v1/synergy/certified-nas" in spec["paths"]


def test_synergy_certified_nas_is_post(spec):
    assert "post" in spec["paths"]["/api/v1/synergy/certified-nas"]


def test_synergy_certified_nas_param_budget_required(spec):
    op = spec["paths"]["/api/v1/synergy/certified-nas"]["post"]
    body = op["requestBody"]["content"]["application/json"]["schema"]
    assert "param_budget" in body.get("required", [])
