"""
Industrial Module Parameter Management & Scientist Dashboard

Endpoints:
  GET  /industrial/dashboard          — Full scientist dashboard with all statistics
  GET  /industrial/configs            — List all module configurations (with filters)
  GET  /industrial/configs/{job_id}   — Get specific configuration
  POST /industrial/configs            — Save module configuration
  PUT  /industrial/configs/{job_id}   — Update configuration
  GET  /industrial/stats/summary      — Quick summary statistics
  GET  /industrial/stats/timeline     — Time-series data for charts
  GET  /industrial/stats/by-module    — Per-module breakdown
  GET  /industrial/stats/by-engine    — Per-engine breakdown
  DELETE /industrial/configs/{job_id} — Delete configuration

Author: CTO A.B.S.O.L.U.T.E.
Date: May 10, 2026
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from api.db.database import get_db
from api.db.models import IndustrialModuleConfig, ScientistDashboardStats, User
from api.middleware.jwt_auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Request/Response Models ───────────────────────────────────────────────────

class ModuleConfigCreate(BaseModel):
    """Request model for saving module configuration."""
    module: str = Field(...,
                        description="Module name (pharma, logistics, finance, etc.)")
    endpoint: str = Field(...,
                          description="Endpoint (screen, fold, route, etc.)")
    job_id: Optional[str] = Field(None, description="Unique job ID")
    input_parameters: Dict[str,
                           Any] = Field(..., description="All input parameters")
    dataset_size: Optional[int] = Field(
        None, description="Number of items processed")
    engine_type: Optional[str] = Field(None, description="Engine used")
    qubits_used: Optional[int] = Field(None, description="Qubits used")
    precision: Optional[int] = Field(20, description="Precision level")
    computation_time_ms: Optional[float] = Field(
        None, description="Computation time")
    memory_usage_mb: Optional[float] = Field(None, description="Memory usage")
    throughput_ops: Optional[float] = Field(
        None, description="Operations per second")
    result_summary: Optional[Dict[str, Any]] = Field(
        None, description="Key results")
    output_count: Optional[int] = Field(None, description="Number of outputs")
    success: bool = Field(True, description="Whether execution succeeded")
    error_message: Optional[str] = Field(
        None, description="Error message if failed")


class ModuleConfigUpdate(BaseModel):
    """Request model for updating configuration."""
    status: Optional[str] = Field(None)
    result_summary: Optional[Dict[str, Any]] = Field(None)
    computation_time_ms: Optional[float] = Field(None)
    success: Optional[bool] = Field(None)
    error_message: Optional[str] = Field(None)


class ModuleConfigResponse(BaseModel):
    """Response model for module configuration."""
    id: int
    user_id: int
    module: str
    endpoint: str
    job_id: Optional[str]
    status: str
    input_parameters: Dict[str, Any]
    dataset_size: Optional[int]
    engine_type: Optional[str]
    qubits_used: Optional[int]
    precision: Optional[int]
    computation_time_ms: Optional[float]
    memory_usage_mb: Optional[float]
    throughput_ops: Optional[float]
    result_summary: Optional[Dict[str, Any]]
    output_count: Optional[int]
    success: bool
    error_message: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]


class DashboardStatsResponse(BaseModel):
    """Response model for scientist dashboard."""
    user_id: int
    overall: Dict[str, Any]
    by_module: Dict[str, Any]
    by_engine: Dict[str, Any]
    timeline: List[Dict[str, Any]]
    recent_executions: List[ModuleConfigResponse]


# ── Helper Functions ─────────────────────────────────────────────────────────

def update_dashboard_stats(db: Session, user_id: int):
    """Update aggregated dashboard statistics for a user."""
    # Get or create stats record
    stats = db.query(ScientistDashboardStats).filter_by(
        user_id=user_id).first()
    if not stats:
        stats = ScientistDashboardStats(user_id=user_id)
        db.add(stats)

    # Calculate overall statistics from configs
    total_query = db.query(
        func.count(IndustrialModuleConfig.id).label('total'),
        func.coalesce(func.sum(IndustrialModuleConfig.computation_time_ms), 0).label(
            'total_time'),
        func.coalesce(func.sum(IndustrialModuleConfig.dataset_size), 0).label(
            'total_items'),
        func.avg(IndustrialModuleConfig.computation_time_ms).label('avg_time'),
        func.max(IndustrialModuleConfig.throughput_ops).label(
            'peak_throughput'),
        func.avg(IndustrialModuleConfig.throughput_ops).label(
            'avg_throughput'),
        func.avg(IndustrialModuleConfig.memory_usage_mb).label('avg_memory'),
        func.max(IndustrialModuleConfig.memory_usage_mb).label('peak_memory'),
        func.avg(IndustrialModuleConfig.qubits_used).label('avg_qubits'),
    ).filter_by(user_id=user_id).first()

    # Count successes and failures
    success_count = db.query(func.count()).filter(
        IndustrialModuleConfig.user_id == user_id,
        IndustrialModuleConfig.success == True
    ).scalar()

    error_count = db.query(func.count()).filter(
        IndustrialModuleConfig.user_id == user_id,
        IndustrialModuleConfig.success == False
    ).scalar()

    total_count = total_query.total if total_query.total else 0
    success_rate = (success_count / total_count *
                    100) if total_count > 0 else 100.0

    # Update overall stats
    stats.total_executions = total_count
    stats.total_computation_time_ms = float(total_query.total_time or 0)
    stats.total_items_processed = int(total_query.total_items or 0)
    stats.success_rate = success_rate
    stats.avg_computation_time_ms = float(
        total_query.avg_time) if total_query.avg_time else None
    stats.peak_throughput_ops = float(
        total_query.peak_throughput) if total_query.peak_throughput else None
    stats.avg_throughput_ops = float(
        total_query.avg_throughput) if total_query.avg_throughput else None
    stats.avg_memory_usage_mb = float(
        total_query.avg_memory) if total_query.avg_memory else None
    stats.peak_memory_usage_mb = float(
        total_query.peak_memory) if total_query.peak_memory else None
    stats.avg_qubits_used = float(
        total_query.avg_qubits) if total_query.avg_qubits else None
    stats.total_errors = error_count or 0
    stats.last_execution_at = datetime.utcnow()

    # Calculate per-module statistics
    module_stats = {}
    modules = db.query(IndustrialModuleConfig.module).filter_by(
        user_id=user_id).distinct().all()
    for (module,) in modules:
        module_query = db.query(
            func.count().label('count'),
            func.avg(IndustrialModuleConfig.computation_time_ms).label(
                'avg_time'),
            func.coalesce(func.sum(IndustrialModuleConfig.dataset_size), 0).label(
                'total_items'),
            func.avg(IndustrialModuleConfig.throughput_ops).label(
                'avg_throughput'),
        ).filter_by(user_id=user_id, module=module).first()

        module_stats[module] = {
            'executions': module_query.count,
            'avg_time_ms': float(module_query.avg_time) if module_query.avg_time else None,
            'total_items': int(module_query.total_items or 0),
            'avg_throughput_ops': float(module_query.avg_throughput) if module_query.avg_throughput else None,
        }

    stats.module_stats = module_stats

    # Calculate per-engine statistics
    engine_usage = {}
    engines = db.query(IndustrialModuleConfig.engine_type).filter_by(
        user_id=user_id).distinct().all()
    for (engine,) in engines:
        if engine:
            engine_query = db.query(
                func.count().label('count'),
                func.avg(IndustrialModuleConfig.throughput_ops).label(
                    'avg_ops'),
            ).filter_by(user_id=user_id, engine_type=engine).first()

            engine_usage[engine] = {
                'count': engine_query.count,
                'avg_ops': float(engine_query.avg_ops) if engine_query.avg_ops else None,
            }

    stats.engine_usage = engine_usage

    # Calculate daily statistics (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    daily_stats = {}
    daily_query = db.query(
        func.date(IndustrialModuleConfig.created_at).label('date'),
        func.count().label('count'),
        func.sum(IndustrialModuleConfig.computation_time_ms).label(
            'total_time'),
    ).filter(
        IndustrialModuleConfig.user_id == user_id,
        IndustrialModuleConfig.created_at >= thirty_days_ago
    ).group_by(func.date(IndustrialModuleConfig.created_at)).all()

    for date, count, total_time in daily_query:
        daily_stats[str(date)] = {
            'executions': count,
            'time_ms': float(total_time or 0),
        }

    stats.daily_stats = daily_stats

    db.commit()
    db.refresh(stats)
    return stats


# ── API Endpoints ─────────────────────────────────────────────────────────────

@router.get("/industrial/dashboard", response_model=DashboardStatsResponse)
async def get_scientist_dashboard(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get full scientist dashboard with all statistics."""
    # Update stats first
    stats = update_dashboard_stats(db, current_user.get("user_id") or current_user.get("sub"))

    # Get recent executions
    recent_configs = db.query(IndustrialModuleConfig).filter_by(
        user_id=current_user.get("user_id") or current_user.get("sub")
    ).order_by(desc(IndustrialModuleConfig.created_at)).limit(20).all()

    return DashboardStatsResponse(
        user_id=current_user.get("user_id") or current_user.get("sub"),
        overall={
            'total_executions': stats.total_executions,
            'total_computation_time_ms': stats.total_computation_time_ms,
            'total_items_processed': stats.total_items_processed,
            'success_rate': stats.success_rate,
            'avg_computation_time_ms': stats.avg_computation_time_ms,
            'peak_throughput_ops': stats.peak_throughput_ops,
            'avg_throughput_ops': stats.avg_throughput_ops,
            'avg_memory_usage_mb': stats.avg_memory_usage_mb,
            'peak_memory_usage_mb': stats.peak_memory_usage_mb,
            'avg_qubits_used': stats.avg_qubits_used,
            'total_errors': stats.total_errors,
        },
        by_module=stats.module_stats or {},
        by_engine=stats.engine_usage or {},
        timeline=stats.daily_stats or {},
        recent_executions=[
            ModuleConfigResponse(
                id=c.id, user_id=c.user_id, module=c.module, endpoint=c.endpoint,
                job_id=c.job_id, status=c.status, input_parameters=c.input_parameters,
                dataset_size=c.dataset_size, engine_type=c.engine_type,
                qubits_used=c.qubits_used, precision=c.precision,
                computation_time_ms=c.computation_time_ms, memory_usage_mb=c.memory_usage_mb,
                throughput_ops=c.throughput_ops, result_summary=c.result_summary,
                output_count=c.output_count, success=c.success, error_message=c.error_message,
                created_at=c.created_at, updated_at=c.updated_at
            ) for c in recent_configs
        ]
    )


@router.get("/industrial/configs", response_model=List[ModuleConfigResponse])
async def list_module_configs(
    module: Optional[str] = Query(None, description="Filter by module"),
    status: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all module configurations with filters."""
    query = db.query(IndustrialModuleConfig).filter_by(user_id=current_user.get("user_id") or current_user.get("sub"))

    if module:
        query = query.filter_by(module=module)
    if status:
        query = query.filter_by(status=status)

    configs = query.order_by(desc(IndustrialModuleConfig.created_at)).offset(
        offset).limit(limit).all()

    return [
        ModuleConfigResponse(
            id=c.id, user_id=c.user_id, module=c.module, endpoint=c.endpoint,
            job_id=c.job_id, status=c.status, input_parameters=c.input_parameters,
            dataset_size=c.dataset_size, engine_type=c.engine_type,
            qubits_used=c.qubits_used, precision=c.precision,
            computation_time_ms=c.computation_time_ms, memory_usage_mb=c.memory_usage_mb,
            throughput_ops=c.throughput_ops, result_summary=c.result_summary,
            output_count=c.output_count, success=c.success, error_message=c.error_message,
            created_at=c.created_at, updated_at=c.updated_at
        ) for c in configs
    ]


@router.get("/industrial/configs/{job_id}", response_model=ModuleConfigResponse)
async def get_module_config(
    job_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get specific module configuration by job ID."""
    config = db.query(IndustrialModuleConfig).filter_by(
        user_id=current_user.get("user_id") or current_user.get("sub"), job_id=job_id
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail="Конфігурацію не знайдено")

    return ModuleConfigResponse(
        id=config.id, user_id=config.user_id, module=config.module, endpoint=config.endpoint,
        job_id=config.job_id, status=config.status, input_parameters=config.input_parameters,
        dataset_size=config.dataset_size, engine_type=config.engine_type,
        qubits_used=config.qubits_used, precision=config.precision,
        computation_time_ms=config.computation_time_ms, memory_usage_mb=config.memory_usage_mb,
        throughput_ops=config.throughput_ops, result_summary=config.result_summary,
        output_count=config.output_count, success=config.success, error_message=config.error_message,
        created_at=config.created_at, updated_at=config.updated_at
    )


@router.post("/industrial/configs", response_model=ModuleConfigResponse, status_code=201)
async def create_module_config(
    config_data: ModuleConfigCreate,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Save module configuration and parameters."""
    config = IndustrialModuleConfig(
        user_id=current_user.get("user_id") or current_user.get("sub"),
        module=config_data.module,
        endpoint=config_data.endpoint,
        job_id=config_data.job_id,
        input_parameters=config_data.input_parameters,
        dataset_size=config_data.dataset_size,
        engine_type=config_data.engine_type,
        qubits_used=config_data.qubits_used,
        precision=config_data.precision,
        computation_time_ms=config_data.computation_time_ms,
        memory_usage_mb=config_data.memory_usage_mb,
        throughput_ops=config_data.throughput_ops,
        result_summary=config_data.result_summary,
        output_count=config_data.output_count,
        success=config_data.success,
        error_message=config_data.error_message,
    )

    db.add(config)
    db.commit()
    db.refresh(config)

    # Update dashboard stats asynchronously
    update_dashboard_stats(db, current_user.get("user_id") or current_user.get("sub"))

    return ModuleConfigResponse(
        id=config.id, user_id=config.user_id, module=config.module, endpoint=config.endpoint,
        job_id=config.job_id, status=config.status, input_parameters=config.input_parameters,
        dataset_size=config.dataset_size, engine_type=config.engine_type,
        qubits_used=config.qubits_used, precision=config.precision,
        computation_time_ms=config.computation_time_ms, memory_usage_mb=config.memory_usage_mb,
        throughput_ops=config.throughput_ops, result_summary=config.result_summary,
        output_count=config.output_count, success=config.success, error_message=config.error_message,
        created_at=config.created_at, updated_at=config.updated_at
    )


@router.get("/industrial/stats/summary")
async def get_stats_summary(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get quick summary statistics."""
    stats = update_dashboard_stats(db, current_user.get("user_id") or current_user.get("sub"))

    return {
        'user_id': current_user.get("user_id") or current_user.get("sub"),
        'total_executions': stats.total_executions,
        'success_rate': stats.success_rate,
        'total_items_processed': stats.total_items_processed,
        'avg_computation_time_ms': stats.avg_computation_time_ms,
        'peak_throughput_ops': stats.peak_throughput_ops,
        'modules_used': list(stats.module_stats.keys()) if stats.module_stats else [],
    }


@router.get("/industrial/stats/by-module")
async def get_stats_by_module(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get per-module statistics breakdown."""
    stats = update_dashboard_stats(db, current_user.get("user_id") or current_user.get("sub"))
    return stats.module_stats or {}


@router.get("/industrial/stats/by-engine")
async def get_stats_by_engine(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get per-engine usage statistics."""
    stats = update_dashboard_stats(db, current_user.get("user_id") or current_user.get("sub"))
    return stats.engine_usage or {}
