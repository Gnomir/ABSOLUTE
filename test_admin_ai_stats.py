import unittest
import asyncio
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from api.routes.admin_ai_stats import router, TrainingStatsResponse
from api.db.database import get_db_context

# Mock database context for testing


class MockSession:
    def __init__(self):
        self.executed_queries = []

    async def execute(self, query, params=None):
        self.executed_queries.append((query, params))
        # Simulate different query results based on the query text
        if 'COUNT(*)' in str(query):
            return MockResult(125)
        elif 'SUM(energy_multiplier)' in str(query):
            return MockResult((124500.0, 3630000000.0, 22.4, 0.987))
        elif 'task_type' in str(query):
            return MockResult([('weight_optimization', 45), ('neural_architecture_search', 32)])
        elif 'CASE WHEN parameters' in str(query):
            return MockResult([('<1B', 25), ('1B-10B', 42)])
        elif 'ORDER BY cost_saved_usd' in str(query):
            return MockResult([
                ('BERT-27q', 300000000, 3630000000.0, 124500.0),
                ('GPT-4-41q', 1800000000000, 3620000000.0, 124000.0)
            ])
        return MockResult([])

    async def commit(self):
        pass


class MockResult:
    def __init__(self, result):
        self._result = result

    def scalar(self):
        return self._result

    def fetchone(self):
        if isinstance(self._result, tuple):
            return self._result
        return None

    def fetchall(self):
        if isinstance(self._result, list):
            return self._result
        return [self._result]


@patch('api.routes.admin_ai_stats.get_db_context')
class TestAdminAIStats(unittest.TestCase):
    def setUp(self):
        from api.routes.admin_ai_stats import router
        self.client = TestClient(router)

    def test_get_ai_training_statistics_success(self, mock_db):
        """Test successful retrieval of AI training statistics"""
        # Setup mock session
        mock_session = MockSession()
        mock_db.return_value.__aenter__.return_value = mock_session

        # Make request
        response = self.client.get('/admin/ai/statistics')

        # Assert success
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Verify response structure
        self.assertEqual(data['total_jobs'], 125)
        self.assertGreater(data['total_energy_saved_kwh'], 0)
        self.assertGreater(data['total_cost_saved_usd'], 0)
        self.assertGreater(data['total_co2_saved_kg'], 0)
        self.assertGreater(data['avg_execution_time_ms'], 0)
        self.assertGreater(data['avg_amplitude'], 0)

        # Verify task type breakdown
        self.assertIn('weight_optimization', data['tasks_by_type'])
        self.assertIn('neural_architecture_search', data['tasks_by_type'])

        # Verify models by scale
        self.assertIn('<1B', data['models_by_scale'])
        self.assertIn('1B-10B', data['models_by_scale'])

        # Verify top models
        self.assertEqual(len(data['top_models']), 2)
        self.assertEqual(data['top_models'][0]['model_name'], 'BERT-27q')

    def test_get_recent_training_jobs_success(self, mock_db):
        """Test successful retrieval of recent training jobs"""
        mock_session = MockSession()
        mock_db.return_value.__aenter__.return_value = mock_session

        response = self.client.get('/admin/ai/recent-jobs?limit=10')

        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertTrue(data['success'])
        self.assertEqual(data['count'], 10)
        self.assertIn('jobs', data)


if __name__ == '__main__':
    unittest.main()
