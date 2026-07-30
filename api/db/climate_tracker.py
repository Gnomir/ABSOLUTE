"""
Climate Module — PostgreSQL Integration Utilities

This module provides database tracking for climate module executions.
Integrates with the existing industrial module tracking system.

Usage:
    from api.db.climate_tracker import track_climate_execution
    
    # In your endpoint:
    result = await track_climate_execution(
        user_id=user_id,
        endpoint="predict",
        input_params=request.dict(),
        result_summary=response.dict(),
        computation_time_ms=elapsed_ms,
        qubits_used=512,
        engine_type="rust_native",
        license_key=license_key,
        license_tier="professional",
    )

Author: Chief Architect (CTO, A.B.S.O.L.U.T.E.)
Date: May 13, 2026
"""

import logging
from typing import Any, Dict, Optional

from api.utils.industrial_tracker import track_industrial_execution

logger = logging.getLogger(__name__)


async def track_climate_execution(
    user_id: int,
    endpoint: str,  # "predict", "ocean-turbulence", "urban-heat"
    input_params: Dict[str, Any],
    result_summary: Dict[str, Any],
    computation_time_ms: float,
    qubits_used: int,
    engine_type: str,
    license_key: Optional[str] = None,
    license_tier: Optional[str] = None,
    job_id: Optional[str] = None,
    project_name: Optional[str] = None,
    tags: Optional[list] = None,
) -> Dict[str, Any]:
    """
    Track climate module execution in PostgreSQL database.

    This wraps the industrial tracker with climate-specific defaults.

    Args:
        user_id: User ID from authentication
        endpoint: Climate endpoint name
        input_params: Request parameters
        result_summary: Response summary
        computation_time_ms: Execution time
        qubits_used: Number of qubits used
        engine_type: Engine used (rust_native, wasm_bridge, etc.)
        license_key: User's license key
        license_tier: License tier (free, starter, professional, etc.)
        job_id: Optional unique job identifier
        project_name: Optional project name
        tags: Optional tags for categorization

    Returns:
        Database record dict
    """
    try:
        # Extract dataset size from input params
        dataset_size = _extract_dataset_size(endpoint, input_params)

        # Build result summary for storage
        stored_summary = _build_result_summary(endpoint, result_summary)

        # Track using industrial tracker (climate is just another module)
        record = await track_industrial_execution(
            user_id=user_id,
            module="climate",
            endpoint=endpoint,
            input_parameters=input_params,
            dataset_size=dataset_size,
            engine_type=engine_type,
            qubits_used=qubits_used,
            precision=20,  # Default precision
            license_key=license_key,
            license_tier=license_tier,
            computation_time_ms=computation_time_ms,
            result_summary=stored_summary,
            job_id=job_id,
            project_name=project_name,
            tags=tags or ["climate"],
        )

        logger.info(
            f"Climate execution tracked: {endpoint}, "
            f"user={user_id}, time={computation_time_ms:.1f}ms"
        )

        return record

    except Exception as e:
        # Don't fail the request if tracking fails
        logger.error(f"Failed to track climate execution: {e}", exc_info=True)
        return {}


def _extract_dataset_size(endpoint: str, params: Dict[str, Any]) -> int:
    """Extract dataset size from request parameters."""
    if endpoint == "predict":
        # Estimate based on horizon hours and disaster types
        horizon = params.get("horizon_hours", 72)
        disasters = len(params.get("disaster_types", []))
        return horizon * disasters * 100  # Rough estimate

    elif endpoint == "ocean-turbulence":
        # Based on sensor count if provided
        return params.get("sensor_count", 10000)

    elif endpoint == "urban-heat":
        # Based on city area and population
        population = params.get("population", 100000)
        return population // 100  # Sample rate

    return 10000  # Default


def _build_result_summary(endpoint: str, result: Dict[str, Any]) -> Dict[str, Any]:
    """Build concise result summary for database storage."""
    summary = {
        "endpoint": endpoint,
        "status": result.get("status", "unknown"),
        "quantum_engine": result.get("quantum_engine", "unknown"),
        "qubits_used": result.get("qubits_used", 0),
        "computation_time_ms": result.get("computation_time_ms", 0),
    }

    if endpoint == "predict":
        # Summarize predictions
        predictions = result.get("predictions", [])
        summary["prediction_count"] = len(predictions)
        summary["max_risk_level"] = _get_max_risk_level(predictions)
        summary["avg_confidence"] = _avg_confidence(predictions)

    elif endpoint == "ocean-turbulence":
        summary["turbulence_intensity"] = result.get("turbulence_intensity")
        summary["anomaly_detected"] = result.get("anomaly_detected", False)
        summary["phi_resonance"] = result.get("phi_resonance")

    elif endpoint == "urban-heat":
        summary["heat_reduction_pct"] = result.get("heat_reduction_pct")
        summary["planting_sites"] = len(
            result.get("recommended_planting_sites", []))
        summary["voronoi_cells"] = result.get("voronoi_cells_count")

    return summary


def _get_max_risk_level(predictions: list) -> str:
    """Get maximum risk level from predictions."""
    risk_order = ["minimal", "low", "medium", "high", "critical"]
    max_risk = "minimal"

    for pred in predictions:
        risk = pred.get("risk_level", "minimal")
        if risk_order.index(risk) > risk_order.index(max_risk):
            max_risk = risk

    return max_risk


def _avg_confidence(predictions: list) -> float:
    """Calculate average confidence from predictions."""
    if not predictions:
        return 0.0

    total = sum(pred.get("confidence", 0.0) for pred in predictions)
    return round(total / len(predictions), 4)


# Export for easy import
__all__ = ["track_climate_execution"]
