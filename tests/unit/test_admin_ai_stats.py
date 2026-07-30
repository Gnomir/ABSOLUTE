# -*- coding: utf-8 -*-
"""
Unit tests — api/routes/admin_ai_stats.py
Tests: TrainingStatsResponse model, statistics endpoint (mocked DB), recent-jobs endpoint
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


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    from api.routes.admin_ai_stats import router
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    # Override require_admin dependency to bypass JWT check in unit tests
    from api.auth.dependencies import require_admin
    app.dependency_overrides[require_admin] = lambda: {"user_id": "admin", "role": "admin"}

    yield TestClient(app, raise_server_exceptions=True)


# ── Response Model Tests ──────────────────────────────────────────────────────

class TestTrainingStatsResponse:
    def test_model_instantiation(self):
        from api.routes.admin_ai_stats import TrainingStatsResponse
        m = TrainingStatsResponse(
            total_jobs=42,
            total_energy_saved_kwh=1_300_000.0,
            total_cost_saved_usd=100_000_000.0,
            total_co2_saved_kg=650_000.0,
            avg_execution_time_ms=0.5,
            avg_amplitude=0.9997,
            tasks_by_type={"weight_optimization": 20, "nas": 12, "hyperopt": 10},
            models_by_scale={"1B-10B": 25, ">100B": 17},
            top_models=[],
        )
        assert m.total_jobs == 42
        assert m.total_cost_saved_usd == 100_000_000.0

    def test_empty_top_models(self):
        from api.routes.admin_ai_stats import TrainingStatsResponse
        m = TrainingStatsResponse(
            total_jobs=0,
            total_energy_saved_kwh=0,
            total_cost_saved_usd=0,
            total_co2_saved_kg=0,
            avg_execution_time_ms=0,
            avg_amplitude=0,
            tasks_by_type={},
            models_by_scale={},
            top_models=[],
        )
        assert m.top_models == []


# ── Statistics Endpoint ───────────────────────────────────────────────────────

class TestAIStatisticsEndpoint:
    def _mock_db_stats(self):
        """Returns mocked async session for DB with 5 training jobs."""
        mock_session = AsyncMock()

        # scalar() return for COUNT (not awaited in code: result.scalar())
        scalar_result = MagicMock()
        scalar_result.scalar.return_value = 5

        # fetchone() for aggregates (not awaited)
        agg_result = MagicMock()
        agg_row = MagicMock()
        agg_row.__getitem__ = lambda self, i: [3_846_153, 500_000_000.0, 0.5, 0.9997][i]
        agg_result.fetchone.return_value = agg_row

        # fetchall() for GROUP BY — code does `await result.fetchall()`, so AsyncMock
        async_empty = AsyncMock(return_value=[])
        empty_async_result = MagicMock()
        empty_async_result.fetchall = async_empty

        mock_session.execute = AsyncMock(side_effect=[
            scalar_result,        # COUNT(*)
            agg_result,           # SUM/AVG aggregates
            empty_async_result,   # tasks_by_type
            empty_async_result,   # models_by_scale
            empty_async_result,   # top_models
        ])
        return mock_session

    def test_statistics_returns_200(self, client):
        mock_session = self._mock_db_stats()

        # Need to mock get_db_context as async context manager
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.admin_ai_stats.get_db_context", return_value=mock_ctx):
            r = client.get("/api/v1/admin/ai/statistics")

        assert r.status_code == 200

    def test_statistics_response_structure(self, client):
        mock_session = self._mock_db_stats()
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.admin_ai_stats.get_db_context", return_value=mock_ctx):
            r = client.get("/api/v1/admin/ai/statistics")

        if r.status_code == 200:
            data = r.json()
            assert "total_jobs" in data
            assert "total_cost_saved_usd" in data
            assert "total_energy_saved_kwh" in data

    def test_statistics_db_error_returns_500(self, client):
        with patch("api.routes.admin_ai_stats.get_db_context", side_effect=Exception("DB down")):
            r = client.get("/api/v1/admin/ai/statistics")
        assert r.status_code == 500


# ── Recent Jobs Endpoint ──────────────────────────────────────────────────────

class TestRecentJobsEndpoint:
    def test_recent_jobs_returns_200(self, client):
        mock_session = AsyncMock()

        # fetchall is awaited in code: `await result.fetchall()`
        async_fetchall = AsyncMock(return_value=[])
        query_result = MagicMock()
        query_result.fetchall = async_fetchall

        # scalar may also be awaited
        async_scalar = AsyncMock(return_value=0)
        count_result = MagicMock()
        count_result.scalar = async_scalar

        mock_session.execute = AsyncMock(side_effect=[query_result, count_result])

        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.admin_ai_stats.get_db_context", return_value=mock_ctx):
            r = client.get("/api/v1/admin/ai/recent-jobs")

        assert r.status_code == 200

    def test_recent_jobs_returns_list(self, client):
        mock_session = AsyncMock()
        async_fetchall = AsyncMock(return_value=[])
        query_result = MagicMock()
        query_result.fetchall = async_fetchall
        async_scalar = AsyncMock(return_value=0)
        count_result = MagicMock()
        count_result.scalar = async_scalar
        mock_session.execute = AsyncMock(side_effect=[query_result, count_result])
        mock_ctx = MagicMock()
        mock_ctx.__aenter__ = AsyncMock(return_value=mock_session)
        mock_ctx.__aexit__ = AsyncMock(return_value=False)

        with patch("api.routes.admin_ai_stats.get_db_context", return_value=mock_ctx):
            r = client.get("/api/v1/admin/ai/recent-jobs")

        if r.status_code == 200:
            data = r.json()
            assert isinstance(data, (dict, list))

    def test_recent_jobs_db_error_returns_500(self, client):
        with patch("api.routes.admin_ai_stats.get_db_context", side_effect=Exception("DB down")):
            r = client.get("/api/v1/admin/ai/recent-jobs")
        assert r.status_code == 500
