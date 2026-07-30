"""
Unit tests — Open AQOE Developer Platform: API Documentation

Tests:
  1.  GET /developer/docs/endpoints — returns 200
  2.  GET /developer/docs/endpoints — is public (no auth)
  3.  GET /developer/docs/endpoints — has required keys
  4.  GET /developer/docs/endpoints — endpoints is a list
  5.  GET /developer/docs/endpoints — total matches list length
  6.  GET /developer/docs/endpoints — has all categories
  7.  GET /developer/docs/endpoints — category filter works
  8.  GET /developer/docs/endpoints — unknown category returns empty
  9.  GET /developer/docs/endpoints — each endpoint has required fields
  10. GET /developer/docs/endpoints — code_examples has curl and python
  11. GET /developer/docs/endpoints — slugs are unique
  12. GET /developer/docs/endpoints — each endpoint has params list
  13. GET /developer/docs/schemas — returns 200
  14. GET /developer/docs/schemas — is public (no auth)
  15. GET /developer/docs/schemas — has ComputeRequest schema
  16. GET /developer/docs/schemas — has ErrorResponse schema
  17. GET /developer/docs/search — returns 200
  18. GET /developer/docs/search — is public (no auth)
  19. GET /developer/docs/search — ?q=pharma filters correctly
  20. GET /developer/docs/search — empty q returns all endpoints
  21. GET /developer/docs/search — non-matching q returns empty
  22. _docs_category_from_path — extracts category correctly
  23. _search_endpoints_by_keyword — filters by keyword
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

_USER_A = {"user_id": "docs_user_a", "sub": "docs_user_a", "role": "user"}

_REQUIRED_EP_KEYS   = {"slug", "method", "path", "category", "summary", "description", "params", "response", "code_examples", "rate_limit"}
_REQUIRED_LIST_KEYS = {"endpoints", "total", "categories", "filtered_by"}


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    from api.middleware.jwt_auth import get_current_user

    _app = create_app()
    _app.dependency_overrides[get_current_user] = lambda: _USER_A
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture()
def unauthed_client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


class TestDocsEndpoints:
    def test_returns_200(self, client):
        assert client.get("/api/v1/developer/docs/endpoints").status_code == 200

    def test_is_public_no_auth(self, unauthed_client):
        assert unauthed_client.get("/api/v1/developer/docs/endpoints").status_code == 200

    def test_has_required_keys(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        assert _REQUIRED_LIST_KEYS <= set(data.keys())

    def test_endpoints_is_list(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        assert isinstance(data["endpoints"], list)

    def test_total_matches_list_length(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        assert data["total"] == len(data["endpoints"])

    def test_has_all_categories(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        cats = set(data["categories"])
        for expected in ("compute", "pharma", "logistics", "finance", "certify", "benchmark"):
            assert expected in cats

    def test_category_filter_works(self, client):
        data = client.get("/api/v1/developer/docs/endpoints?category=compute").json()
        assert data["filtered_by"] == "compute"
        for ep in data["endpoints"]:
            assert ep["category"] == "compute"

    def test_unknown_category_returns_empty(self, client):
        data = client.get("/api/v1/developer/docs/endpoints?category=xyzunknown").json()
        assert data["endpoints"] == []
        assert data["total"] == 0

    def test_each_endpoint_has_required_fields(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        assert len(data["endpoints"]) > 0
        for ep in data["endpoints"]:
            assert _REQUIRED_EP_KEYS <= set(ep.keys())

    def test_code_examples_has_curl_and_python(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        for ep in data["endpoints"]:
            assert "curl"   in ep["code_examples"]
            assert "python" in ep["code_examples"]
            assert ep["code_examples"]["curl"]
            assert ep["code_examples"]["python"]

    def test_slugs_are_unique(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        slugs = [ep["slug"] for ep in data["endpoints"]]
        assert len(slugs) == len(set(slugs))

    def test_each_endpoint_has_params_list(self, client):
        data = client.get("/api/v1/developer/docs/endpoints").json()
        for ep in data["endpoints"]:
            assert isinstance(ep["params"], list)


class TestDocsSchemas:
    def test_schemas_returns_200(self, client):
        assert client.get("/api/v1/developer/docs/schemas").status_code == 200

    def test_schemas_is_public(self, unauthed_client):
        assert unauthed_client.get("/api/v1/developer/docs/schemas").status_code == 200

    def test_has_compute_request_schema(self, client):
        data = client.get("/api/v1/developer/docs/schemas").json()
        assert "ComputeRequest" in data["schemas"]
        schema = data["schemas"]["ComputeRequest"]
        assert "qubits" in schema
        assert "targets" in schema

    def test_has_error_response_schema(self, client):
        data = client.get("/api/v1/developer/docs/schemas").json()
        assert "ErrorResponse" in data["schemas"]


class TestDocsSearch:
    def test_search_returns_200(self, client):
        assert client.get("/api/v1/developer/docs/search").status_code == 200

    def test_search_is_public(self, unauthed_client):
        assert unauthed_client.get("/api/v1/developer/docs/search").status_code == 200

    def test_search_filters_by_keyword(self, client):
        data = client.get("/api/v1/developer/docs/search?q=pharma").json()
        assert data["total"] > 0
        for ep in data["results"]:
            text = (ep["path"] + ep["summary"] + ep["description"] + ep["category"]).lower()
            assert "pharma" in text

    def test_empty_query_returns_all(self, client):
        all_data    = client.get("/api/v1/developer/docs/endpoints").json()
        search_data = client.get("/api/v1/developer/docs/search?q=").json()
        assert search_data["total"] == all_data["total"]

    def test_non_matching_query_returns_empty(self, client):
        data = client.get("/api/v1/developer/docs/search?q=xyzNeverMatches12345").json()
        assert data["results"] == []
        assert data["total"] == 0


class TestDocsHelpers:
    def test_category_from_pharma_path(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _docs_category_from_path
        assert _docs_category_from_path("/api/v1/pharma/screen") == "pharma"

    def test_category_from_compute_path(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _docs_category_from_path
        assert _docs_category_from_path("/api/v1/compute") == "compute"

    def test_category_from_health_returns_platform(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _docs_category_from_path
        assert _docs_category_from_path("/api/v1/health") == "platform"

    def test_search_filters_by_keyword(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _search_endpoints_by_keyword, _DOCS_ENDPOINTS
        results = _search_endpoints_by_keyword(_DOCS_ENDPOINTS, "pharma")
        assert all("pharma" in (ep["category"] + ep["path"] + ep["summary"]).lower() for ep in results)

    def test_search_empty_query_returns_all(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _search_endpoints_by_keyword, _DOCS_ENDPOINTS
        results = _search_endpoints_by_keyword(_DOCS_ENDPOINTS, "")
        assert results == _DOCS_ENDPOINTS

    def test_search_no_match_returns_empty(self):
        pytest.importorskip("numpy", reason="numpy required for full app")
        from api.routes.developer import _search_endpoints_by_keyword, _DOCS_ENDPOINTS
        results = _search_endpoints_by_keyword(_DOCS_ENDPOINTS, "xyzNeverMatches99999")
        assert results == []
