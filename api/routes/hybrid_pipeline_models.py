"""
Hybrid Pipeline API Models

Pydantic models for Hybrid Pipeline training requests and responses.
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum


class TrainingStatus(str, Enum):
    """Training job status"""
    PENDING = "pending"
    ARCHITECTURE_SEARCH = "architecture_search"
    TRAINING = "training"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PipelineConfigRequest(BaseModel):
    """Configuration for Hybrid Pipeline training"""

    # Phase 1: Architecture Search
    monolith_epochs: int = Field(
        default=50, ge=10, le=500, description="Epochs for Silicon Monolith")
    monolith_K: int = Field(default=8, ge=2, le=16,
                            description="Binary decomposition levels (2^K)")
    target_symmetry: float = Field(
        default=0.85, ge=0.5, le=1.0, description="Target symmetry (0.5-1.0)")

    # Phase 2: Training
    training_epochs: int = Field(
        default=50, ge=10, le=500, description="Epochs for SGD training")
    learning_rate: float = Field(
        default=0.001, ge=0.0001, le=0.1, description="Learning rate")
    batch_size: int = Field(default=32, ge=8, le=256, description="Batch size")

    # Data
    n_samples: int = Field(default=10000, ge=100, le=1000000,
                           description="Number of training samples")
    n_features: int = Field(default=64, ge=8, le=1024,
                            description="Number of features")

    # Optimization
    enable_optimization: bool = Field(
        default=False, description="Enable hyperparameter optimization")
    optimization_trials: int = Field(
        default=3, ge=1, le=10, description="Number of optimization trials")

    # Metadata
    model_name: Optional[str] = Field(
        default=None, max_length=100, description="Model name")
    description: Optional[str] = Field(
        default=None, max_length=500, description="Model description")

    @field_validator('monolith_K')
    @classmethod
    def validate_k(cls, v):
        levels = 2 ** v
        if levels > 65536:
            raise ValueError(
                f"2^{v} = {levels} рівнів — це забагато (макс. 65536)")
        return v


class TrainingJobResponse(BaseModel):
    """Response when creating a training job"""

    job_id: str = Field(..., description="Unique job ID")
    status: TrainingStatus = Field(..., description="Job status")
    created_at: datetime = Field(..., description="Job creation time")
    estimated_time_seconds: float = Field(...,
                                          description="Estimated training time")
    config: Dict[str, Any] = Field(..., description="Training configuration")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "job_id": "train_abc123",
            "status": "pending",
            "created_at": "2026-05-18T10:42:00Z",
            "estimated_time_seconds": 25.0,
            "config": {
                "monolith_epochs": 50,
                "monolith_K": 8,
                "target_symmetry": 0.85,
                "training_epochs": 50
            }
        }
    })


class JobStatusResponse(BaseModel):
    """Response for job status query"""

    job_id: str = Field(..., description="Job ID")
    status: TrainingStatus = Field(..., description="Current status")
    progress: float = Field(default=0.0, ge=0.0, le=1.0,
                            description="Progress (0-1)")
    current_epoch: int = Field(default=0, description="Current epoch")
    total_epochs: int = Field(default=0, description="Total epochs")
    current_loss: Optional[float] = Field(
        default=None, description="Current loss")
    current_accuracy: Optional[float] = Field(
        default=None, description="Current accuracy")
    elapsed_seconds: float = Field(default=0.0, description="Elapsed time")
    error_message: Optional[str] = Field(
        default=None, description="Error message if failed")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "job_id": "train_abc123",
            "status": "training",
            "progress": 0.45,
            "current_epoch": 45,
            "total_epochs": 100,
            "current_loss": 0.0005,
            "current_accuracy": 0.995,
            "elapsed_seconds": 12.5
        }
    })


class TrainingResultResponse(BaseModel):
    """Complete training results"""

    job_id: str = Field(..., description="Job ID")
    status: TrainingStatus = Field(..., description="Final status")

    # Performance metrics
    final_accuracy: float = Field(..., description="Final accuracy (0-1)")
    final_loss: float = Field(..., description="Final loss")
    quality_score: float = Field(..., description="Architecture quality score")

    # Architecture metrics
    symmetry: float = Field(..., description="Final symmetry (0-1)")
    sparsity: float = Field(..., description="Final sparsity (0-1)")
    top_features: int = Field(..., description="Number of top features")

    # Timing
    phase1_time: float = Field(..., description="Phase 1 time (seconds)")
    phase2_time: float = Field(..., description="Phase 2 time (seconds)")
    total_time: float = Field(..., description="Total time (seconds)")

    # Energy
    energy_kwh: float = Field(..., description="Energy consumed (kWh)")
    energy_savings_percent: float = Field(...,
                                          description="Energy savings vs GPU (%)")
    co2_saved_kg: float = Field(..., description="CO2 saved (kg)")

    # Metadata
    completed_at: datetime = Field(..., description="Completion time")
    model_path: Optional[str] = Field(
        default=None, description="Path to exported model")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "job_id": "train_abc123",
            "status": "completed",
            "final_accuracy": 1.0,
            "final_loss": 0.000166,
            "quality_score": 0.7906,
            "symmetry": 0.938,
            "sparsity": 0.062,
            "top_features": 7,
            "phase1_time": 17.52,
            "phase2_time": 4.54,
            "total_time": 22.41,
            "energy_kwh": 0.000403,
            "energy_savings_percent": 99.95,
            "co2_saved_kg": 0.3998,
            "completed_at": "2026-05-18T10:42:22Z",
            "model_path": "models/train_abc123.json"
        }
    })


class ListJobsResponse(BaseModel):
    """List of training jobs"""

    jobs: List[Dict[str, Any]] = Field(..., description="List of jobs")
    total: int = Field(..., description="Total number of jobs")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "jobs": [
                {
                    "job_id": "train_abc123",
                    "status": "completed",
                    "accuracy": 1.0,
                    "created_at": "2026-05-18T10:42:00Z"
                }
            ],
            "total": 1
        }
    })


class ModelPredictionRequest(BaseModel):
    """Request for model prediction"""

    model_id: str = Field(..., description="Trained model ID")
    features: List[float] = Field(..., description="Input features",
                                  min_length=1, max_length=1024)

    @field_validator('features')
    @classmethod
    def validate_features(cls, v):
        import math
        for i, val in enumerate(v):
            if not math.isfinite(val):
                raise ValueError(f"Ознака {i} не є скінченним числом: {val}")
        return v


class ModelPredictionResponse(BaseModel):
    """Prediction result"""

    model_id: str = Field(..., description="Model ID")
    prediction: float = Field(..., description="Predicted value")
    inference_time_ms: float = Field(...,
                                     description="Inference time (milliseconds)")
    confidence: Optional[float] = Field(
        default=None, description="Prediction confidence (0-1)")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "model_id": "train_abc123",
            "prediction": 0.7856,
            "inference_time_ms": 0.5,
            "confidence": 0.95
        }
    })


class ModelExportRequest(BaseModel):
    """Request to export trained model"""

    job_id: str = Field(..., description="Training job ID")
    format: str = Field(
        default="json", description="Export format (json, numpy)")
    include_weights: bool = Field(
        default=True, description="Include model weights")

    @field_validator('format')
    @classmethod
    def validate_format(cls, v):
        if v not in ['json', 'numpy']:
            raise ValueError(f"Непідтримуваний формат: {v}. Використайте 'json' або 'numpy'")
        return v


class HealthCheckResponse(BaseModel):
    """Hybrid Pipeline health check"""

    status: str = Field(..., description="Service status")
    active_jobs: int = Field(..., description="Number of active training jobs")
    completed_jobs: int = Field(..., description="Number of completed jobs")
    gpu_available: bool = Field(
        default=False, description="GPU availability (always False - CPU only)")
    cpu_cores: int = Field(..., description="Available CPU cores")
    memory_available_gb: float = Field(...,
                                       description="Available memory (GB)")
