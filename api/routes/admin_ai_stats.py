"""
A.B.S.O.L.U.T.E. Admin Statistics for AI Training
===================================================

Endpoint for retrieving AI training statistics from PostgreSQL.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 29, 2026
"""

import logging
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
from sqlalchemy import text, and_, or_

from api.auth.dependencies import require_admin
from api.db.database import get_db_context

logger = logging.getLogger(__name__)
router = APIRouter()


class TrainingStatsResponse(BaseModel):
    """AI training statistics response."""
    total_jobs: int
    total_energy_saved_kwh: float
    total_cost_saved_usd: float
    total_co2_saved_kg: float
    avg_execution_time_ms: float
    avg_amplitude: float
    tasks_by_type: dict
    models_by_scale: dict
    top_models: list


@router.get("/admin/ai/statistics", response_model=TrainingStatsResponse)
async def get_ai_training_statistics(
    current_user: dict = Depends(require_admin)
):
    """
    Get comprehensive AI training statistics.

    Returns:
    - Total training jobs
    - Energy savings (kWh)
    - Cost savings (USD)
    - CO₂ emissions avoided
    - Performance metrics
    - Task type breakdown
    - Model scale distribution
    """
    try:
        async with get_db_context() as session:
            # Total jobs
            result = await session.execute(text("SELECT COUNT(*) FROM ai_training_jobs"))
            total_jobs = result.scalar()

            # Energy & cost savings
            result = await session.execute(text("""
                SELECT 
                    COALESCE(SUM(energy_multiplier), 0) as total_energy_multiplier,
                    COALESCE(SUM(cost_saved_usd), 0) as total_cost_saved,
                    AVG(execution_time_ms) as avg_exec_time,
                    AVG(amplitude) as avg_amplitude
                FROM ai_training_jobs
            """))
            row = result.fetchone()
            total_energy_multiplier = row[0] or 0
            total_cost_saved = row[1] or 0
            avg_exec_time = row[2] or 0
            avg_amplitude = row[3] or 0

            # Energy saved (convert multiplier to kWh)
            # GPT-4 classical: 1,300 MWh = 1,300,000 kWh
            # A.B.S.O.L.U.T.E.: 0.000026 kWh
            # Saved per job: ~1,300,000 kWh
            total_energy_saved = total_energy_multiplier * 0.000026

            # CO₂ saved (0.5 kg per kWh classical)
            total_co2_saved = total_energy_saved * 0.5

            # Tasks by type
            result = await session.execute(text("""
                SELECT task_type, COUNT(*) as count
                FROM ai_training_jobs
                GROUP BY task_type
            """))
            rows = await result.fetchall()
            tasks_by_type = {row[0]: row[1] for row in rows}

            # Models by scale
            result = await session.execute(text("""
                SELECT 
                    CASE 
                        WHEN parameters < 1000000000 THEN '<1B'
                        WHEN parameters < 10000000000 THEN '1B-10B'
                        WHEN parameters < 100000000000 THEN '10B-100B'
                        ELSE '>100B'
                    END as scale,
                    COUNT(*) as count
                FROM ai_training_jobs
                GROUP BY scale
            """))
            rows = await result.fetchall()
            models_by_scale = {row[0]: row[1] for row in rows}

            # Top 10 models by cost saved
            result = await session.execute(text("""
                SELECT model_name, parameters, cost_saved_usd, energy_multiplier
                FROM ai_training_jobs
                ORDER BY cost_saved_usd DESC NULLS LAST
                LIMIT 10
            """))
            rows = await result.fetchall()
            top_models = [
                {
                    "model_name": row[0],
                    "parameters": row[1],
                    "cost_saved_usd": row[2],
                    "energy_multiplier": row[3]
                }
                for row in rows
            ]

            return TrainingStatsResponse(
                total_jobs=total_jobs,
                total_energy_saved_kwh=total_energy_saved,
                total_cost_saved_usd=total_cost_saved,
                total_co2_saved_kg=total_co2_saved,
                avg_execution_time_ms=avg_exec_time,
                avg_amplitude=avg_amplitude,
                tasks_by_type=tasks_by_type,
                models_by_scale=models_by_scale,
                top_models=top_models
            )

    except Exception as e:
        logger.error(f"Failed to get AI training statistics: {e}")
        raise HTTPException(
            status_code=500, detail=f"Не вдалося отримати статистику: {str(e)}")


@router.get("/admin/ai/recent-jobs")
async def get_recent_training_jobs(
    limit: int = 50,
    offset: int = 0,
    status: Optional[str] = None,
    task_type: Optional[str] = None,
    model_name: Optional[str] = None,
    min_parameters: Optional[float] = None,
    max_parameters: Optional[float] = None,
    min_qubits: Optional[float] = None,
    max_qubits: Optional[float] = None,
    min_execution_time: Optional[float] = None,
    max_execution_time: Optional[float] = None,
    min_cost_saved: Optional[float] = None,
    max_cost_saved: Optional[float] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    user_id: Optional[int] = None,
    min_energy_multiplier: Optional[float] = None,
    max_energy_multiplier: Optional[float] = None,
    min_amplitude: Optional[float] = None,
    max_amplitude: Optional[float] = None,
    min_iterations: Optional[int] = None,
    max_iterations: Optional[int] = None,
    priority: Optional[str] = None,
    current_user: dict = Depends(require_admin),
):
    """
    Get recent AI training jobs with optional filtering.

    Args:
        limit: Number of jobs to return (default 50, max 500)
        offset: Pagination offset (default 0)
        status: Job status filter (completed, failed, running, queued)
        task_type: Task type filter
        model_name: Model name substring filter
        min_parameters: Minimum parameters filter
        max_parameters: Maximum parameters filter
        min_qubits: Minimum qubits filter
        max_qubits: Maximum qubits filter
        min_execution_time: Minimum execution time filter (ms)
        max_execution_time: Maximum execution time filter (ms)
        min_cost_saved: Minimum cost saved filter (USD)
        max_cost_saved: Maximum cost saved filter (USD)
        start_date: Start date filter (ISO format)
        end_date: End date filter (ISO format)
        user_id: User ID filter
        min_energy_multiplier: Minimum energy multiplier filter
        max_energy_multiplier: Maximum energy multiplier filter
        min_amplitude: Minimum amplitude filter
        max_amplitude: Maximum amplitude filter
        min_iterations: Minimum iterations filter
        max_iterations: Maximum iterations filter
        priority: Job priority filter (low, medium, high, critical)
    """
    limit = min(limit, 500)  # Cap at 500

    try:
        async with get_db_context() as session:
            # Build base query
            query_parts = [
                "SELECT ",
                "    id, task_type, model_name, parameters, qubits,",
                "    engine_type, amplitude, iterations,",
                "    execution_time_ms, energy_multiplier,",
                "    cost_saved_usd, created_at",
                "FROM ai_training_jobs",
                "WHERE 1=1"
            ]

            # Build WHERE conditions and parameters
            conditions = []
            params = {}

            # Validate and add status filter
            if status and status in ['completed', 'failed', 'running', 'queued']:
                conditions.append("status = :status")
                params['status'] = status

            # Validate and add task_type filter
            if task_type and task_type in ['weight_optimization', 'neural_architecture_search', 'hyperparameter_optimization', 'model_pruning', 'curriculum_optimization']:
                conditions.append("task_type = :task_type")
                params['task_type'] = task_type

            # Add model_name filter with proper escaping
            if model_name:
                conditions.append("model_name ILIKE :model_name")
                params['model_name'] = f'%{model_name}%'

            # Add numeric filters with validation
            if min_parameters is not None and isinstance(min_parameters, (int, float)) and min_parameters >= 0:
                conditions.append("parameters >= :min_parameters")
                params['min_parameters'] = min_parameters

            if max_parameters is not None and isinstance(max_parameters, (int, float)) and max_parameters >= 0:
                conditions.append("parameters <= :max_parameters")
                params['max_parameters'] = max_parameters

            if min_qubits is not None and isinstance(min_qubits, (int, float)) and min_qubits >= 0:
                conditions.append("qubits >= :min_qubits")
                params['min_qubits'] = min_qubits

            if max_qubits is not None and isinstance(max_qubits, (int, float)) and max_qubits >= 0:
                conditions.append("qubits <= :max_qubits")
                params['max_qubits'] = max_qubits

            if min_execution_time is not None and isinstance(min_execution_time, (int, float)) and min_execution_time >= 0:
                conditions.append("execution_time_ms >= :min_execution_time")
                params['min_execution_time'] = min_execution_time

            if max_execution_time is not None and isinstance(max_execution_time, (int, float)) and max_execution_time >= 0:
                conditions.append("execution_time_ms <= :max_execution_time")
                params['max_execution_time'] = max_execution_time

            if min_cost_saved is not None and isinstance(min_cost_saved, (int, float)) and min_cost_saved >= 0:
                conditions.append("cost_saved_usd >= :min_cost_saved")
                params['min_cost_saved'] = min_cost_saved

            if max_cost_saved is not None and isinstance(max_cost_saved, (int, float)) and max_cost_saved >= 0:
                conditions.append("cost_saved_usd <= :max_cost_saved")
                params['max_cost_saved'] = max_cost_saved

            # Additional filter criteria for administrators
            if min_amplitude is not None and isinstance(min_amplitude, (int, float)) and min_amplitude >= 0:
                conditions.append("amplitude >= :min_amplitude")
                params['min_amplitude'] = min_amplitude

            if max_amplitude is not None and isinstance(max_amplitude, (int, float)) and max_amplitude >= 0:
                conditions.append("amplitude <= :max_amplitude")
                params['max_amplitude'] = max_amplitude

            if min_iterations is not None and isinstance(min_iterations, int) and min_iterations >= 0:
                conditions.append("iterations >= :min_iterations")
                params['min_iterations'] = min_iterations

            if max_iterations is not None and isinstance(max_iterations, int) and max_iterations >= 0:
                conditions.append("iterations <= :max_iterations")
                params['max_iterations'] = max_iterations

            if priority is not None and priority in ['low', 'medium', 'high', 'critical']:
                conditions.append("priority = :priority")
                params['priority'] = priority

            # Validate and add date filters
            if start_date:
                try:
                    from datetime import datetime
                    datetime.fromisoformat(start_date)
                    conditions.append("created_at >= :start_date")
                    params['start_date'] = start_date
                except ValueError:
                    pass  # Invalid date format, skip filter

            if end_date:
                try:
                    from datetime import datetime
                    datetime.fromisoformat(end_date)
                    conditions.append("created_at <= :end_date")
                    params['end_date'] = end_date
                except ValueError:
                    pass  # Invalid date format, skip filter

            if user_id is not None and isinstance(user_id, int) and user_id > 0:
                conditions.append("user_id = :user_id")
                params['user_id'] = user_id

            if min_energy_multiplier is not None and isinstance(min_energy_multiplier, (int, float)) and min_energy_multiplier >= 0:
                conditions.append(
                    "energy_multiplier >= :min_energy_multiplier")
                params['min_energy_multiplier'] = min_energy_multiplier

            if max_energy_multiplier is not None and isinstance(max_energy_multiplier, (int, float)) and max_energy_multiplier >= 0:
                conditions.append(
                    "energy_multiplier <= :max_energy_multiplier")
                params['max_energy_multiplier'] = max_energy_multiplier

            # Add conditions to query
            if conditions:
                query_parts.append("AND " + " AND ".join(conditions))

            # Add ordering and pagination
            query_parts.extend([
                "ORDER BY created_at DESC",
                f"LIMIT {limit}",
                f"OFFSET {offset}"
            ])

            # Execute query with parameters
            query = " ".join(query_parts)
            result = await session.execute(text(query), params)

            jobs = []
            rows = await result.fetchall()
            for row in rows:
                jobs.append({
                    "id": row[0],
                    "task_type": row[1],
                    "model_name": row[2],
                    "parameters": row[3],
                    "qubits": row[4],
                    "engine_type": row[5],
                    "amplitude": row[6],
                    "iterations": row[7],
                    "execution_time_ms": row[8],
                    "energy_multiplier": row[9],
                    "cost_saved_usd": row[10],
                    "created_at": row[11].isoformat() if hasattr(row[11], 'isoformat') and callable(getattr(row[11], 'isoformat')) else row[11] if row[11] else None
                })

            # Get total count for pagination
            count_query_parts = [
                "SELECT COUNT(*)",
                "FROM ai_training_jobs",
                "WHERE 1=1"
            ]

            if conditions:
                count_query_parts.append("AND " + " AND ".join(conditions))

            count_query = " ".join(count_query_parts)
            count_result = await session.execute(text(count_query), params)
            total_count = await count_result.scalar()

            return {
                "success": True,
                "count": len(jobs),
                "total_count": total_count,
                "jobs": jobs
            }

    except Exception as e:
        logger.error(f"Failed to get recent jobs: {e}")
        # Generic error message to prevent information leakage
        raise HTTPException(
            status_code=500, detail="Не вдалося отримати завдання. Спробуйте пізніше.")
