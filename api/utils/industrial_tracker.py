"""
Industrial Module Parameter Tracker

Automatically saves module execution parameters and results to the database.
Use this decorator/helper in all industrial module endpoints.

Usage:
    from api.utils.industrial_tracker import track_module_execution
    
    @router.post("/pharma/screen")
    async def virtual_screening(request: Request, body: ScreenRequest):
        with track_module_execution(
            module="pharma",
            endpoint="screen",
            user_id=user_id,
            db=db_session,
            input_parameters=body.dict(),
            engine_type="Rust Native",
            qubits_used=1000
        ) as tracker:
            # Your computation here
            result = compute_screening(body)
            
            # Track results
            tracker.set_result_summary({
                "compounds_screened": len(body.compounds),
                "hits": len(result.hits),
                "hit_rate": result.hit_rate
            })
            tracker.set_output_count(len(result.hits))
"""

import logging
import uuid
import time
from contextlib import contextmanager
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


@contextmanager
def track_module_execution(
    module: str,
    endpoint: str,
    user_id: int,
    db,  # SQLAlchemy session
    input_parameters: Dict[str, Any],
    dataset_size: Optional[int] = None,
    engine_type: Optional[str] = None,
    qubits_used: Optional[int] = None,
    precision: int = 20,
):
    """
    Context manager for tracking module execution.
    
    Automatically:
    - Creates configuration record
    - Measures computation time
    - Tracks success/failure
    - Updates dashboard statistics
    
    Args:
        module: Module name (pharma, logistics, finance, etc.)
        endpoint: Endpoint name (screen, fold, route, etc.)
        user_id: User ID from authentication
        db: SQLAlchemy database session
        input_parameters: All input parameters as dict
        dataset_size: Number of items processed
        engine_type: Engine used (Rust Native, WASM, etc.)
        qubits_used: Number of qubits used
        precision: Precision level (default 20)
    
    Yields:
        tracker: ExecutionTracker instance to set results
    
    Example:
        with track_module_execution(...) as tracker:
            result = compute()
            tracker.set_result_summary(result.dict())
            tracker.set_output_count(len(result.items))
    """
    from api.db.models import IndustrialModuleConfig
    from datetime import datetime
    
    # Generate unique job ID
    job_id = str(uuid.uuid4())
    
    # Create config record
    config = IndustrialModuleConfig(
        user_id=user_id,
        module=module,
        endpoint=endpoint,
        job_id=job_id,
        status="running",
        input_parameters=input_parameters,
        dataset_size=dataset_size,
        engine_type=engine_type,
        qubits_used=qubits_used,
        precision=precision,
        success=True,
    )
    
    db.add(config)
    db.flush()  # Get ID without committing
    
    logger.info(f"Module execution started: {module}/{endpoint} (job_id={job_id})")
    
    # Create tracker
    tracker = ExecutionTracker(db, config, job_id)
    
    start_time = time.perf_counter()
    
    try:
        yield tracker
        
        # Success
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        config.status = "completed"
        config.computation_time_ms = elapsed_ms
        config.success = True
        
        logger.info(
            f"Module execution completed: {module}/{endpoint} "
            f"(job_id={job_id}, time={elapsed_ms:.2f}ms)"
        )
        
    except Exception as e:
        # Failure
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        config.status = "failed"
        config.computation_time_ms = elapsed_ms
        config.success = False
        config.error_message = str(e)
        
        logger.error(
            f"Module execution failed: {module}/{endpoint} "
            f"(job_id={job_id}, error={e})"
        )
    
    # Commit and update dashboard
    try:
        db.commit()
        _update_dashboard_async(db, user_id)
    except Exception as e:
        logger.error(f"Failed to commit module config: {e}")
        db.rollback()


class ExecutionTracker:
    """Helper class to track execution results within context manager."""
    
    def __init__(self, db, config, job_id: str):
        self.db = db
        self.config = config
        self.job_id = job_id
    
    def set_result_summary(self, summary: Dict[str, Any]):
        """Set result summary (JSON)."""
        self.config.result_summary = summary
    
    def set_output_count(self, count: int):
        """Set number of outputs."""
        self.config.output_count = count
    
    def set_memory_usage(self, memory_mb: float):
        """Set memory usage in MB."""
        self.config.memory_usage_mb = memory_mb
    
    def set_throughput(self, ops: float):
        """Set throughput (operations per second)."""
        self.config.throughput_ops = ops
    
    def add_to_result_summary(self, key: str, value: Any):
        """Add a single key-value pair to result summary."""
        if self.config.result_summary is None:
            self.config.result_summary = {}
        self.config.result_summary[key] = value


def _update_dashboard_async(db, user_id: int):
    """Update dashboard statistics (can be made async later)."""
    try:
        from api.routes.industrial_dashboard import update_dashboard_stats
        update_dashboard_stats(db, user_id)
    except Exception as e:
        logger.error(f"Failed to update dashboard stats: {e}")
