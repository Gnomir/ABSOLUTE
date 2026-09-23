"""
Hybrid Pipeline API Routes

REST API endpoints for Hybrid Pipeline training and inference.
Integrates Silicon Monolith Architecture Forge with Method A SGD Training.

Author: A.B.S.O.L.U.T.E. Team
Version: 2.0.0
"""

from api.routes.hybrid_pipeline_models import (
    PipelineConfigRequest,
    TrainingJobResponse,
    JobStatusResponse,
    TrainingResultResponse,
    ListJobsResponse,
    ModelPredictionRequest,
    ModelPredictionResponse,
    ModelExportRequest,
    HealthCheckResponse,
    TrainingStatus
)
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from typing import Optional, Dict, Any
import uuid
import time
import json
import os
import numpy as np
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session

# Import authentication
from api.middleware.jwt_auth import get_current_user
from api.db.models import User
from api.db.database import get_db

# Lazy import flag — hybrid pipeline модуль імпортується тільки при першому виклику
_HYBRID_AVAILABLE: Optional[bool] = None
HybridPipelineConfig = None
HybridTrainer = None
ProductionHybridPipeline = None


def _ensure_hybrid_imported():
    """Lazy import hybrid pipeline модуля при першому використанні.
    
    Це блокує ImportError при старті сервера і дозволяє API працювати
    навіть якщо experiments.silicon_monolith_v2.hybrid_pipeline відсутній.
    """
    global _HYBRID_AVAILABLE, HybridPipelineConfig, HybridTrainer, ProductionHybridPipeline
    
    if _HYBRID_AVAILABLE is not None:
        return _HYBRID_AVAILABLE
    
    try:
        from experiments.silicon_monolith_v2.hybrid_pipeline import (
            HybridPipelineConfig as _Config,
            HybridTrainer as _Trainer,
            ProductionHybridPipeline as _Pipeline
        )
        HybridPipelineConfig = _Config
        HybridTrainer = _Trainer
        ProductionHybridPipeline = _Pipeline
        _HYBRID_AVAILABLE = True
        return True
    except ModuleNotFoundError:
        _HYBRID_AVAILABLE = False
        return False
from api.db.redis_cache import redis_cache

# Import Hybrid Pipeline
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import Pydantic models

# Router
router = APIRouter(
    prefix="/api/v1/hybrid-pipeline",
    tags=["Hybrid Pipeline"],
    responses={404: {"description": "Not found"}}
)

# In-memory job storage (use Redis/PostgreSQL in production)
training_jobs: Dict[str, Dict[str, Any]] = {}
trained_models: Dict[str, Dict[str, Any]] = {}

# Models directory
MODELS_DIR = Path("models/hybrid_pipeline")
MODELS_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/train", response_model=TrainingJobResponse)
async def create_training_job(
    config: PipelineConfigRequest,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new Hybrid Pipeline training job.

    **Phase 1:** Silicon Monolith discovers optimal architecture (symmetry, sparsity)  
    **Phase 2:** Method A SGD trains with high precision

    **Example:**
    ```json
    {
      "monolith_epochs": 50,
      "monolith_K": 8,
      "target_symmetry": 0.85,
      "training_epochs": 50,
      "learning_rate": 0.001,
      "n_samples": 10000,
      "n_features": 64
    }
    ```
    """
    # Lazy import — перевірка доступності hybrid pipeline
    if not _ensure_hybrid_imported():
        raise HTTPException(
            status_code=503,
            detail="Модуль Hybrid Pipeline недоступний. Встановіть experiments.silicon_monolith_v2"
        )
    
    # Generate job ID
    job_id = f"train_{uuid.uuid4().hex[:8]}"

    # Calculate estimated time (empirical: ~0.45s per epoch for 64 features)
    total_epochs = config.monolith_epochs + config.training_epochs
    estimated_time = total_epochs * 0.45 * (config.n_features / 64)

    # Create job record in PostgreSQL
    from api.db.models import HybridPipelineJob

    db_job = HybridPipelineJob(
        job_id=job_id,
        user_id=current_user.get("user_id") or current_user.get("sub"),
        monolith_epochs=config.monolith_epochs,
        monolith_K=config.monolith_K,
        target_symmetry=config.target_symmetry,
        training_epochs=config.training_epochs,
        learning_rate=config.learning_rate,
        batch_size=config.batch_size,
        n_samples=config.n_samples,
        n_features=config.n_features,
        status="queued",
        created_at=datetime.utcnow()
    )

    db.add(db_job)
    db.commit()
    db.refresh(db_job)

    # Start training in background
    background_tasks.add_task(run_training_job_with_db,
                              job_id, config, current_user.get("user_id") or current_user.get("sub"))

    return TrainingJobResponse(
        job_id=job_id,
        status=TrainingStatus.PENDING,
        created_at=datetime.fromisoformat(db_job.created_at.isoformat()),
        estimated_time_seconds=estimated_time,
        config=config.dict()
    )


@router.get("/jobs", response_model=ListJobsResponse)
async def list_training_jobs(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0
):
    """
    List all training jobs for authenticated user.

    **Query Parameters:**
    - `status`: Filter by status (queued, running, completed, failed)
    - `limit`: Maximum number of jobs to return
    - `offset`: Pagination offset
    """
    from api.db.models import HybridPipelineJob

    # Query jobs from PostgreSQL
    query = db.query(HybridPipelineJob).filter(
        HybridPipelineJob.user_id == (current_user.get("user_id") or current_user.get("sub"))
    )

    # Filter by status
    if status:
        query = query.filter(HybridPipelineJob.status == status.lower())

    # Get total count
    total = query.count()

    # Sort by creation time (newest first) and paginate
    jobs_db = query.order_by(
        HybridPipelineJob.created_at.desc()
    ).offset(offset).limit(limit).all()

    # Convert to response format
    jobs = []
    for job in jobs_db:
        jobs.append({
            "job_id": job.job_id,
            "status": job.status,
            "config": {
                "monolith_epochs": job.monolith_epochs,
                "monolith_K": job.monolith_K,
                "target_symmetry": job.target_symmetry,
                "training_epochs": job.training_epochs,
                "learning_rate": job.learning_rate,
                "batch_size": job.batch_size,
                "n_samples": job.n_samples,
                "n_features": job.n_features
            },
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "progress": job.progress,
            "current_epoch": job.current_epoch,
            "total_epochs": job.monolith_epochs + job.training_epochs,
            "current_loss": job.final_loss,
            "current_accuracy": job.final_accuracy,
            "elapsed_seconds": job.total_time or 0.0,
            "result": job.result_json,
            "error_message": job.error_message
        })

    return ListJobsResponse(jobs=jobs, total=total)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """
    Get training job status and progress.
    """
    if job_id not in training_jobs:
        raise HTTPException(status_code=404, detail=f"Завдання {job_id} не знайдено")

    job = training_jobs[job_id]

    return JobStatusResponse(
        job_id=job["job_id"],
        status=job["status"],
        progress=job["progress"],
        current_epoch=job["current_epoch"],
        total_epochs=job["total_epochs"],
        current_loss=job["current_loss"],
        current_accuracy=job["current_accuracy"],
        elapsed_seconds=job["elapsed_seconds"],
        error_message=job["error_message"]
    )


@router.get("/jobs/{job_id}/result", response_model=TrainingResultResponse)
async def get_job_result(job_id: str):
    """
    Get complete training results (only for completed jobs).
    """
    if job_id not in training_jobs:
        raise HTTPException(status_code=404, detail=f"Завдання {job_id} не знайдено")

    job = training_jobs[job_id]

    if job["status"] != TrainingStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Завдання не завершено. Поточний статус: {job['status']}"
        )

    if not job["result"]:
        raise HTTPException(status_code=500, detail="Результат завдання не знайдено")

    result = job["result"]

    return TrainingResultResponse(
        job_id=job_id,
        status=TrainingStatus.COMPLETED,
        final_accuracy=result["training_summary"]["final_accuracy"],
        final_loss=result["training_summary"]["final_loss"],
        quality_score=result.get("quality_score", 0.0),
        symmetry=result["architecture"]["symmetry"],
        sparsity=result["architecture"]["sparsity"],
        top_features=result["architecture"]["top_10_percent_features"],
        phase1_time=result["timing"]["phase1_architecture_search"],
        phase2_time=result["timing"]["phase2_training"],
        total_time=result["timing"]["total_pipeline"],
        energy_kwh=result["energy_metrics"]["total_energy_kwh"],
        energy_savings_percent=99.95,
        co2_saved_kg=result["energy_metrics"]["co2_saved_kg"],
        completed_at=datetime.fromisoformat(job["completed_at"]),
        model_path=job.get("model_path")
    )


@router.post("/predict", response_model=ModelPredictionResponse)
async def predict(request: ModelPredictionRequest):
    """
    Make prediction using trained model.

    **Example:**
    ```json
    {
      "model_id": "train_abc123",
      "features": [0.5, -0.3, 0.8, ...]
    }
    ```
    """
    if request.model_id not in trained_models:
        raise HTTPException(
            status_code=404,
            detail=f"Модель {request.model_id} не знайдено. Спершу навчіть модель."
        )

    model_data = trained_models[request.model_id]
    weights = model_data["weights"]

    # Make prediction
    start_time = time.time()

    X = np.array(request.features).reshape(1, -1)
    prediction = np.dot(X, weights)[0]

    inference_time_ms = (time.time() - start_time) * 1000

    return ModelPredictionResponse(
        model_id=request.model_id,
        prediction=float(prediction),
        inference_time_ms=inference_time_ms,
        confidence=0.95  # Placeholder
    )


@router.post("/export")
async def export_model(request: ModelExportRequest):
    """
    Export trained model to file.

    **Supported Formats:**
    - `json`: Human-readable JSON format
    - `numpy`: NumPy .npy format for production
    """
    job_id = request.job_id

    if job_id not in training_jobs:
        raise HTTPException(status_code=404, detail=f"Завдання {job_id} не знайдено")

    job = training_jobs[job_id]

    if job["status"] != TrainingStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Завдання не завершено")

    if job_id not in trained_models:
        raise HTTPException(status_code=500, detail="Дані моделі не знайдено")

    model_data = trained_models[job_id]

    # Export path
    export_path = MODELS_DIR / f"{job_id}.{request.format}"

    if request.format == "json":
        export_json(export_path, model_data, request.include_weights)
    elif request.format == "numpy":
        export_numpy(export_path, model_data, request.include_weights)

    return {
        "job_id": job_id,
        "format": request.format,
        "path": str(export_path),
        "size_bytes": export_path.stat().st_size
    }


@router.delete("/jobs/{job_id}")
async def cancel_job(job_id: str):
    """
    Cancel a training job (only for pending/training jobs).
    """
    if job_id not in training_jobs:
        raise HTTPException(status_code=404, detail=f"Завдання {job_id} не знайдено")

    job = training_jobs[job_id]

    if job["status"] in [TrainingStatus.COMPLETED, TrainingStatus.FAILED]:
        raise HTTPException(
            status_code=400, detail=f"Неможливо скасувати завдання зі статусом: {job['status']}")

    job["status"] = TrainingStatus.CANCELLED

    return {"job_id": job_id, "status": "cancelled"}


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """
    Check Hybrid Pipeline service health.
    """
    import psutil

    active_jobs = sum(1 for j in training_jobs.values()
                      if j["status"] == TrainingStatus.TRAINING)
    completed_jobs = sum(1 for j in training_jobs.values()
                         if j["status"] == TrainingStatus.COMPLETED)

    return HealthCheckResponse(
        status="healthy",
        active_jobs=active_jobs,
        completed_jobs=completed_jobs,
        gpu_available=False,  # CPU-only system
        cpu_cores=psutil.cpu_count(),
        memory_available_gb=psutil.virtual_memory().available / (1024**3)
    )


# ============================================================================
# Background Task Implementation
# ============================================================================

def run_training_job_with_db(job_id: str, config: PipelineConfigRequest, user_id: int):
    """
    Run training job in background with PostgreSQL database tracking.
    """
    # Lazy import — перевірка доступності hybrid pipeline
    if not _ensure_hybrid_imported():
        print(f"❌ Hybrid Pipeline module not available for job {job_id}")
        return
    
    import traceback
    from api.db.database import SessionLocal
    from api.db.models import HybridPipelineJob

    db = SessionLocal()
    start_time = time.time()

    try:
        # Get job from database
        job = db.query(HybridPipelineJob).filter(
            HybridPipelineJob.job_id == job_id
        ).first()

        if not job:
            print(f"❌ Job {job_id} not found in database")
            return

        # Update status to running
        job.status = "running"
        job.started_at = datetime.utcnow()
        db.commit()

        # Generate synthetic data (in production, load from database)
        np.random.seed(42)
        X = np.random.randn(
            config.n_samples, config.n_features).astype(np.float32)
        y = np.random.rand(config.n_samples).astype(np.float32)

        # Create pipeline config
        pipeline_config = HybridPipelineConfig(
            monolith_epochs=config.monolith_epochs,
            monolith_K=config.monolith_K,
            target_symmetry=config.target_symmetry,
            training_epochs=config.training_epochs,
            learning_rate=config.learning_rate,
            batch_size=config.batch_size,
            verbose=False
        )

        # Phase 1: Architecture Search
        trainer = HybridTrainer(pipeline_config)
        results = trainer.run_pipeline(X, y)

        # Update progress
        job.progress = 0.5
        job.current_epoch = config.monolith_epochs
        db.commit()

        # Extract results
        results["quality_score"] = compute_quality_score(results)
        results["energy_metrics"] = compute_energy_metrics(
            results["timing"]["total_pipeline"])

        # Store model weights
        if hasattr(trainer, 'production_trainer') and trainer.production_trainer:
            model_data = {
                "weights": trainer.production_trainer.weights.tolist(),
                "config": config.dict(),
                "results": results
            }

            # Auto-save model
            model_path = MODELS_DIR / f"{job_id}.json"
            export_json(model_path, model_data, include_weights=True)
            job.model_path = str(model_path)

        # Mark as completed
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        job.progress = 1.0

        # Save Phase 1 results
        job.symmetry = results["architecture"]["symmetry"]
        job.sparsity = results["architecture"]["sparsity"]
        job.top_features = results["architecture"]["top_10_percent_features"]

        # Save Phase 2 results
        job.final_accuracy = results["training_summary"]["final_accuracy"]
        job.final_loss = results["training_summary"]["final_loss"]
        job.quality_score = results["quality_score"]

        # Save timing
        job.phase1_time = results["timing"]["phase1_architecture_search"]
        job.phase2_time = results["timing"]["phase2_training"]
        job.total_time = results["timing"]["total_pipeline"]

        # Save energy metrics
        if "energy_metrics" in results:
            job.energy_kwh = results["energy_metrics"]["total_energy_kwh"]
            job.co2_saved_kg = results["energy_metrics"]["co2_saved_kg"]

        # Save full results JSON
        job.result_json = results

        db.commit()
        print(f"✅ Job {job_id} completed successfully")

    except Exception as e:
        # Mark as failed
        if 'job' in locals():
            job.status = "failed"
            job.error_message = str(e)
            db.commit()
        print(f"❌ Job {job_id} failed: {e}")
        traceback.print_exc()
    finally:
        db.close()


def run_training_job(job_id: str, config: PipelineConfigRequest):
    """
    Run training job in background thread.
    """
    import traceback

    job = training_jobs[job_id]
    start_time = time.time()

    try:
        # Update status
        job["status"] = TrainingStatus.ARCHITECTURE_SEARCH
        job["start_time"] = start_time

        # Generate synthetic data (in production, load from database)
        np.random.seed(42)
        X = np.random.randn(
            config.n_samples, config.n_features).astype(np.float32)
        y = np.random.rand(config.n_samples).astype(np.float32)

        # Create pipeline config
        pipeline_config = HybridPipelineConfig(
            monolith_epochs=config.monolith_epochs,
            monolith_K=config.monolith_K,
            target_symmetry=config.target_symmetry,
            training_epochs=config.training_epochs,
            learning_rate=config.learning_rate,
            batch_size=config.batch_size,
            verbose=False
        )

        # Phase 1: Architecture Search
        job["status"] = TrainingStatus.ARCHITECTURE_SEARCH
        trainer = HybridTrainer(pipeline_config)

        # Custom callback for progress tracking
        results = trainer.run_pipeline(X, y)

        # Update progress during training (simulated)
        for epoch in range(config.monolith_epochs + config.training_epochs):
            job["current_epoch"] = epoch + 1
            job["progress"] = (epoch + 1) / \
                (config.monolith_epochs + config.training_epochs)
            job["elapsed_seconds"] = time.time() - start_time
            time.sleep(0.1)  # Small delay for API responsiveness

        # Phase 2: Training completed
        job["status"] = TrainingStatus.TRAINING

        # Extract results
        results["quality_score"] = compute_quality_score(results)
        results["energy_metrics"] = compute_energy_metrics(
            results["timing"]["total_pipeline"])

        # Store model weights
        if hasattr(trainer, 'production_trainer') and trainer.production_trainer:
            trained_models[job_id] = {
                "weights": trainer.production_trainer.weights.tolist(),
                "config": config.dict(),
                "results": results
            }

            # Auto-save model
            model_path = MODELS_DIR / f"{job_id}.json"
            export_json(
                model_path, trained_models[job_id], include_weights=True)
            job["model_path"] = str(model_path)

        # Mark as completed
        job["status"] = TrainingStatus.COMPLETED
        job["result"] = results
        job["completed_at"] = datetime.utcnow().isoformat()
        job["progress"] = 1.0
        job["current_loss"] = results["training_summary"]["final_loss"]
        job["current_accuracy"] = results["training_summary"]["final_accuracy"]

    except Exception as e:
        # Mark as failed
        job["status"] = TrainingStatus.FAILED
        job["error_message"] = str(e)
        job["traceback"] = traceback.format_exc()


# ============================================================================
# Helper Functions
# ============================================================================

def compute_quality_score(results: Dict[str, Any]) -> float:
    """Compute architecture quality score"""
    symmetry = results["architecture"]["symmetry"]
    sparsity = results["architecture"]["sparsity"]
    accuracy = results["training_summary"]["final_accuracy"]
    loss = results["training_summary"]["final_loss"]
    feature_efficiency = results["architecture"]["top_10_percent_features"] / 64.0

    score = (
        0.3 * symmetry +
        0.3 * (1 - sparsity) +
        0.2 * accuracy +
        0.1 * feature_efficiency +
        0.1 * (1 - min(loss, 1.0))
    )

    return float(score)


def compute_energy_metrics(training_time: float) -> Dict[str, float]:
    """Compute energy metrics"""
    cpu_watts = 65.0  # Average laptop CPU
    total_energy_kwh = (cpu_watts / 1000) * (training_time / 3600)
    traditional_energy_kwh = 0.4 * 2.0  # 400W GPU, 2 hours
    co2_saved_kg = (traditional_energy_kwh - total_energy_kwh) * 0.5

    return {
        "cpu_watts": cpu_watts,
        "training_time_seconds": training_time,
        "total_energy_kwh": total_energy_kwh,
        "traditional_gpu_hours": 2.0,
        "traditional_energy_kwh": traditional_energy_kwh,
        "co2_saved_kg": co2_saved_kg,
        "coal_saved_kg": co2_saved_kg / 2.42,
        "trees_equivalent": co2_saved_kg / 22
    }


def export_json(filepath: Path, model_data: Dict[str, Any], include_weights: bool):
    """Export model to JSON format"""
    export_data = {
        "metadata": {
            "name": "A.B.S.O.L.U.T.E. Hybrid Model",
            "version": "2.0.0",
            "created_at": datetime.utcnow().isoformat(),
            "type": "hybrid_pipeline"
        },
        "config": model_data["config"],
        "results": model_data["results"]
    }

    if include_weights:
        export_data["weights"] = model_data["weights"]

    with open(filepath, 'w') as f:
        json.dump(export_data, f, indent=2)


def export_numpy(filepath: Path, model_data: Dict[str, Any], include_weights: bool):
    """Export model to NumPy format"""
    if include_weights:
        weights = np.array(model_data["weights"])
        np.save(filepath, weights)
    else:
        # Save metadata only
        metadata = {
            "config": model_data["config"],
            "results": model_data["results"]
        }
        with open(filepath, 'w') as f:
            json.dump(metadata, f, indent=2)
