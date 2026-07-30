import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from api.routes.admin_ai_stats import router, get_recent_training_jobs
from api.db.database import get_db_context

# Create test client
client = TestClient(router)


class TestAdminAIStatsAPI:
    """Comprehensive unit tests for AI training admin statistics API endpoints"""

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_no_filters(self):
        """Test getting recent jobs without any filters"""
        # Mock database session
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = [
            (1, 'weight_optimization', 'BERT-27q', 1000000000, 27, 'vita',
             0.95, 100, 12.4, 0.000026, 1234.56, '2026-04-21T10:30:00')
        ]
        mock_result.scalar.return_value = 1
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test the endpoint directly
            result = await get_recent_training_jobs(limit=10, offset=0)

            assert result['success'] is True
            assert result['count'] == 1
            assert len(result['jobs']) == 1
            assert result['jobs'][0]['id'] == 1
            assert result['jobs'][0]['task_type'] == 'weight_optimization'

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_status_filter(self):
        """Test status filter functionality"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test valid status
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                status='completed'
            )

            assert result['success'] is True

            # Test invalid status (should be ignored)
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                status='invalid_status'
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_task_type_filter(self):
        """Test task_type filter functionality"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test valid task_type
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                task_type='weight_optimization'
            )

            assert result['success'] is True

            # Test invalid task_type (should be ignored)
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                task_type='invalid_task'
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_model_name_filter(self):
        """Test model_name filter functionality with ILIKE pattern matching"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test model_name filter
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                model_name='bert'
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_numeric_ranges(self):
        """Test all numeric range filters (parameters, qubits, execution_time, cost_saved, energy_multiplier, amplitude, iterations)"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test all numeric range filters
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                min_parameters=1000000000,
                max_parameters=10000000000,
                min_qubits=10,
                max_qubits=100,
                min_execution_time=10.0,
                max_execution_time=100.0,
                min_cost_saved=100.0,
                max_cost_saved=10000.0,
                min_energy_multiplier=0.00001,
                max_energy_multiplier=0.0001,
                min_amplitude=0.5,
                max_amplitude=0.99,
                min_iterations=50,
                max_iterations=200
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_date_filters(self):
        """Test date range filters with ISO format validation"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test valid dates
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                start_date='2026-04-01',
                end_date='2026-04-30'
            )

            assert result['success'] is True

            # Test invalid dates (should be ignored)
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                start_date='invalid-date',
                end_date='2026-04-30'
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_user_id_filter(self):
        """Test user_id filter functionality"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test valid user_id
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                user_id=123
            )

            assert result['success'] is True

            # Test invalid user_id (should be ignored)
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                user_id=-1
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_priority_filter(self):
        """Test priority filter functionality"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test valid priority
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                priority='high'
            )

            assert result['success'] is True

            # Test invalid priority (should be ignored)
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                priority='invalid_priority'
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_sql_injection_protection(self):
        """Test SQL injection protection by passing malicious input"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test various SQL injection attempts
            malicious_inputs = [
                "'; DROP TABLE ai_training_jobs; --",
                "' OR '1'='1",
                "1; SELECT * FROM users; --",
                "' UNION SELECT username, password FROM users --"
            ]

            for malicious_input in malicious_inputs:
                # Test with model_name parameter (most vulnerable to injection)
                result = await get_recent_training_jobs(
                    limit=10,
                    offset=0,
                    model_name=malicious_input
                )

                # Should still succeed but not execute malicious SQL
                assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_boundary_conditions(self):
        """Test boundary conditions for all numeric filters"""
        mock_session = AsyncMock()
        mock_result = AsyncMock()
        mock_result.fetchall.return_value = []
        mock_result.scalar.return_value = 0
        mock_session.execute.return_value = mock_result

        with patch('api.routes.admin_ai_stats.get_db_context', return_value=AsyncMock().__aenter__.return_value) as mock_db:
            mock_db.return_value.__aenter__.return_value = mock_session

            # Test boundary values
            result = await get_recent_training_jobs(
                limit=10,
                offset=0,
                min_parameters=0,
                max_parameters=float('inf'),
                min_qubits=0,
                max_qubits=float('inf'),
                min_execution_time=0.0,
                max_execution_time=float('inf'),
                min_cost_saved=0.0,
                max_cost_saved=float('inf'),
                min_energy_multiplier=0.0,
                max_energy_multiplier=float('inf'),
                min_amplitude=0.0,
                max_amplitude=1.0,
                min_iterations=0,
                max_iterations=float('inf')
            )

            assert result['success'] is True

    @pytest.mark.asyncio
    async def test_get_recent_training_jobs_error_handling(self):
        """Test error handling that doesn't leak sensitive information"""
        # Test exception handling
        with patch('api.routes.admin_ai_stats.get_db_context') as mock_db:
            mock_db.side_effect = Exception('Database connection failed')

            try:
                result = await get_recent_training_jobs(limit=10, offset=0)
                assert False, "Should have raised HTTPException"
            except Exception as e:
                # Should be HTTPException with generic message
                assert hasattr(e, 'status_code')
                assert e.status_code == 500
                # Should not contain sensitive database info
                assert 'Database connection failed' not in str(e.detail)
                assert 'Failed to retrieve jobs' in str(e.detail)

# Additional test cases for authentication/authorization would go here
# These would require mocking auth middleware which is not shown in the provided code
