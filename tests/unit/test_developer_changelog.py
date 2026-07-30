"""
Unit tests — Open AQOE Developer Platform: Changelog Endpoint

Tests:
  1.  GET /developer/changelog — returns 200
  2.  GET /developer/changelog — response has "entries" and "total" keys
  3.  GET /developer/changelog — total matches len(entries)
  4.  GET /developer/changelog — has at least one entry
  5.  GET /developer/changelog — each entry has required fields
  6.  GET /developer/changelog — all categories are valid
  7.  GET /developer/changelog — all dates are YYYY-MM-DD format
  8.  GET /developer/changelog — entries sorted by date descending (newest first)
  9.  GET /developer/changelog?category=feat — returns only feat entries
  10. GET /developer/changelog?category=fix — returns only fix entries
  11. GET /developer/changelog?category=deprecation — returns only deprecation entries
  12. GET /developer/changelog?category=breaking — returns empty or breaking-only
  13. GET /developer/changelog?category=invalid — returns all entries (no filter)
  14. GET /developer/changelog?since=2026-05-01 — filters by date
  15. GET /developer/changelog?since=2099-01-01 — returns empty list
  16. GET /developer/changelog — no auth required (public endpoint)
  17. GET /developer/changelog?category=feat&since=2026-06-01 — combined filter
"""
from __future__ import annotations

import re
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    pytest.importorskip("numpy", reason="numpy required for full app")
    from api.gateway import create_app
    _app = create_app()
    with TestClient(_app, raise_server_exceptions=False) as c:
        yield c


class TestChangelogEndpoint:
    def test_returns_200(self, client):
        resp = client.get("/api/v1/developer/changelog")
        assert resp.status_code == 200

    def test_response_has_entries_and_total(self, client):
        data = client.get("/api/v1/developer/changelog").json()
        assert "entries" in data
        assert "total" in data

    def test_total_matches_entries_length(self, client):
        data = client.get("/api/v1/developer/changelog").json()
        assert data["total"] == len(data["entries"])

    def test_has_at_least_one_entry(self, client):
        data = client.get("/api/v1/developer/changelog").json()
        assert data["total"] >= 1

    def test_each_entry_has_required_fields(self, client):
        data = client.get("/api/v1/developer/changelog").json()
        required = {"id", "version", "date", "category", "title", "description", "affected_endpoints"}
        for entry in data["entries"]:
            assert required <= set(entry.keys())

    def test_all_categories_are_valid(self, client):
        valid = {"feat", "fix", "breaking", "deprecation"}
        data = client.get("/api/v1/developer/changelog").json()
        for entry in data["entries"]:
            assert entry["category"] in valid

    def test_all_dates_are_iso_format(self, client):
        data = client.get("/api/v1/developer/changelog").json()
        pattern = re.compile(r"^\d{4}-\d{2}-\d{2}$")
        for entry in data["entries"]:
            assert pattern.match(entry["date"]), f"Bad date format: {entry['date']}"

    def test_entries_sorted_newest_first(self, client):
        data = client.get("/api/v1/developer/changelog").json()
        dates = [e["date"] for e in data["entries"]]
        assert dates == sorted(dates, reverse=True)

    def test_filter_by_feat(self, client):
        data = client.get("/api/v1/developer/changelog?category=feat").json()
        assert data["total"] >= 1
        assert all(e["category"] == "feat" for e in data["entries"])

    def test_filter_by_fix(self, client):
        data = client.get("/api/v1/developer/changelog?category=fix").json()
        assert all(e["category"] == "fix" for e in data["entries"])

    def test_filter_by_deprecation(self, client):
        data = client.get("/api/v1/developer/changelog?category=deprecation").json()
        assert all(e["category"] == "deprecation" for e in data["entries"])

    def test_filter_by_breaking_returns_only_breaking(self, client):
        data = client.get("/api/v1/developer/changelog?category=breaking").json()
        assert all(e["category"] == "breaking" for e in data["entries"])

    def test_invalid_category_returns_all(self, client):
        all_data = client.get("/api/v1/developer/changelog").json()
        filtered = client.get("/api/v1/developer/changelog?category=quarterly").json()
        assert filtered["total"] == all_data["total"]

    def test_since_filter_excludes_older_entries(self, client):
        data = client.get("/api/v1/developer/changelog?since=2026-05-01").json()
        for entry in data["entries"]:
            assert entry["date"] >= "2026-05-01"

    def test_since_far_future_returns_empty(self, client):
        data = client.get("/api/v1/developer/changelog?since=2099-01-01").json()
        assert data["total"] == 0
        assert data["entries"] == []

    def test_no_auth_required(self, client):
        resp = client.get("/api/v1/developer/changelog")
        assert resp.status_code == 200

    def test_combined_category_and_since_filter(self, client):
        data = client.get("/api/v1/developer/changelog?category=feat&since=2026-06-01").json()
        for entry in data["entries"]:
            assert entry["category"] == "feat"
            assert entry["date"] >= "2026-06-01"
