# -*- coding: utf-8 -*-
"""
Unit tests — api/routes/knowledge_base.py
Tests: KBAddRequest, KBSearchRequest, add/search/stats endpoints (mocked DB + embedding)

Note: knowledge_base.py uses SYNCHRONOUS fetchall/fetchone/scalar on async session.
      Mocks must use MagicMock (not AsyncMock) for those methods.
"""
import os
import sys
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["TEST_MODE"] = "true"

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    from api.routes.knowledge_base import router
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    yield TestClient(app, raise_server_exceptions=True)


def _make_mock_embedding():
    mock_service = MagicMock()
    mock_service.embed_text.return_value = [0.1] * 768
    return mock_service


def _make_row(*values):
    """Create a mock row that supports integer indexing."""
    row = MagicMock()
    row.__getitem__ = lambda s, i: values[i]
    return row


# ── Request Model Validation ──────────────────────────────────────────────────

class TestKBAddRequest:
    def test_valid_request(self):
        from api.routes.knowledge_base import KBAddRequest
        m = KBAddRequest(
            title="Test Entry",
            content="This is a test content for embedding, long enough.",
            content_type="training_result",
        )
        assert m.title == "Test Entry"
        assert m.content_type == "training_result"

    def test_content_too_short_raises(self):
        from api.routes.knowledge_base import KBAddRequest
        with pytest.raises(ValidationError):
            KBAddRequest(title="T", content="short", content_type="training_result")

    def test_optional_metadata(self):
        from api.routes.knowledge_base import KBAddRequest
        m = KBAddRequest(
            title="T",
            content="Content that is long enough to be valid here.",
            content_type="report",
            metadata={"model": "gpt4", "accuracy": 0.95},
        )
        assert m.metadata["model"] == "gpt4"

    def test_optional_tags(self):
        from api.routes.knowledge_base import KBAddRequest
        m = KBAddRequest(
            title="T",
            content="Content that is long enough to be valid here.",
            content_type="insight",
            tags=["ai", "training", "o1"],
        )
        assert "ai" in m.tags


class TestKBSearchRequest:
    def test_valid_search(self):
        from api.routes.knowledge_base import KBSearchRequest
        m = KBSearchRequest(query="neural network optimization", top_k=10)
        assert m.query == "neural network optimization"
        assert m.top_k == 10

    def test_empty_query_raises(self):
        from api.routes.knowledge_base import KBSearchRequest
        with pytest.raises(ValidationError):
            KBSearchRequest(query="", top_k=10)

    def test_top_k_limits(self):
        from api.routes.knowledge_base import KBSearchRequest
        with pytest.raises(ValidationError):
            KBSearchRequest(query="test", top_k=0)
        with pytest.raises(ValidationError):
            KBSearchRequest(query="test", top_k=101)

    def test_top_k_default(self):
        from api.routes.knowledge_base import KBSearchRequest
        m = KBSearchRequest(query="test")
        assert m.top_k == 10

    def test_filter_by_content_type(self):
        from api.routes.knowledge_base import KBSearchRequest
        m = KBSearchRequest(query="test", content_type="training_result")
        assert m.content_type == "training_result"


# ── Add Endpoint ──────────────────────────────────────────────────────────────

class TestKBAddEndpoint:
    def _make_session_for_add(self):
        """Mock session for /kb/add: INSERT returns row with id."""
        mock_session = AsyncMock()

        insert_row = _make_row(42)
        insert_result = MagicMock()
        insert_result.fetchone.return_value = insert_row

        mock_session.execute = AsyncMock(return_value=insert_result)
        mock_session.commit = AsyncMock()
        return mock_session

    def test_add_returns_200(self, client):
        mock_session = self._make_session_for_add()
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.knowledge_base.get_db_context", return_value=mock_ctx):
            with patch("api.routes.knowledge_base.get_embedding_service",
                       return_value=_make_mock_embedding()):
                r = client.post("/api/v1/kb/add", json={
                    "title": "Training Result #1",
                    "content": "GPT-4 scale model optimized with A.B.S.O.L.U.T.E. in O(1).",
                    "content_type": "training_result",
                })

        assert r.status_code == 200

    def test_add_response_structure(self, client):
        mock_session = self._make_session_for_add()
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.knowledge_base.get_db_context", return_value=mock_ctx):
            with patch("api.routes.knowledge_base.get_embedding_service",
                       return_value=_make_mock_embedding()):
                r = client.post("/api/v1/kb/add", json={
                    "title": "Test",
                    "content": "Content that is long enough for the embedding service.",
                    "content_type": "analytics",
                })

        assert r.status_code == 200
        data = r.json()
        assert data["success"] is True
        assert "id" in data
        assert "embedding_generated" in data


# ── Search Endpoint ───────────────────────────────────────────────────────────

class TestKBSearchEndpoint:
    def _make_session_for_search(self):
        """Mock session for /kb/search: SELECT returns empty rows (sync fetchall)."""
        mock_session = AsyncMock()

        # fetchall() is NOT awaited in knowledge_base.py — use regular MagicMock
        search_result = MagicMock()
        search_result.fetchall.return_value = []  # sync return
        mock_session.execute = AsyncMock(return_value=search_result)
        return mock_session

    def test_search_returns_200(self, client):
        mock_session = self._make_session_for_search()
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.knowledge_base.get_db_context", return_value=mock_ctx):
            with patch("api.routes.knowledge_base.get_embedding_service",
                       return_value=_make_mock_embedding()):
                r = client.post("/api/v1/kb/search", json={
                    "query": "neural architecture search O(1)",
                    "top_k": 5,
                })

        assert r.status_code == 200

    def test_search_response_has_results_field(self, client):
        mock_session = self._make_session_for_search()
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.knowledge_base.get_db_context", return_value=mock_ctx):
            with patch("api.routes.knowledge_base.get_embedding_service",
                       return_value=_make_mock_embedding()):
                r = client.post("/api/v1/kb/search", json={"query": "test", "top_k": 3})

        assert r.status_code == 200
        data = r.json()
        assert "results" in data
        assert isinstance(data["results"], list)
        assert data["query"] == "test"


# ── Stats Endpoint ────────────────────────────────────────────────────────────

class TestKBStatsEndpoint:
    def _make_session_for_stats(self):
        """
        Stats endpoint uses 4 queries (sync fetchall/fetchone/scalar):
        1. COUNT(*) → scalar()
        2. GROUP BY content_type → fetchall()
        3. unique tags → fetchone()
        4. date range → fetchone()
        """
        mock_session = AsyncMock()

        # 1. COUNT
        count_result = MagicMock()
        count_result.scalar.return_value = 3

        # 2. GROUP BY → sync fetchall
        type_result = MagicMock()
        type_result.fetchall.return_value = [_make_row("training_result", 3)]

        # 3. tags → sync fetchone: (total_tags, [list_of_tags])
        tags_row = _make_row(2, ["ai", "training"])
        tags_result = MagicMock()
        tags_result.fetchone.return_value = tags_row

        # 4. date range → sync fetchone: (min_date, max_date)
        date_row = _make_row(None, None)
        date_result = MagicMock()
        date_result.fetchone.return_value = date_row

        mock_session.execute = AsyncMock(side_effect=[
            count_result, type_result, tags_result, date_result
        ])
        return mock_session

    def test_stats_returns_200(self, client):
        mock_session = self._make_session_for_stats()
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.knowledge_base.get_db_context", return_value=mock_ctx):
            r = client.get("/api/v1/kb/stats")

        assert r.status_code == 200

    def test_stats_response_fields(self, client):
        mock_session = self._make_session_for_stats()
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.knowledge_base.get_db_context", return_value=mock_ctx):
            r = client.get("/api/v1/kb/stats")

        assert r.status_code == 200
        data = r.json()
        assert "total_entries" in data
        assert data["total_entries"] == 3
        assert "entries_by_type" in data
