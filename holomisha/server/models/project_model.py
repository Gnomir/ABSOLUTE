"""
Project Model for RealityForge Server
Defines the data structures for projects and related entities
"""

import hashlib
import logging
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
import uuid
from pydantic import BaseModel, Field


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"


class ProjectStatus(str, Enum):
    """Enumeration of possible project statuses"""
    CREATED = "created"
    QUEUED = "queued"
    RUNNING = "running"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class LinearMathVerificationResult(BaseModel):
    """Model for Linear Mathematics verification results"""
    verification_type: str = Field(description="Type of verification performed")
    result: str = Field(description="Verification result (verified/failed)")
    linear_mathematics_applied: bool = Field(description="Whether Linear Mathematics was applied")
    deterministic_verification: bool = Field(description="Whether deterministic verification was used")
    mathematical_certainty: float = Field(description="Certainty level of the verification")
    verification_confidence: float = Field(description="Confidence level of the verification")
    complexity_analysis: Dict[str, Any] = Field(description="Complexity analysis results")
    performance: Dict[str, Any] = Field(description="Performance metrics")
    core_used: str = Field(description="Core used for verification (rust/python)")
    mathematical_proof_available: bool = Field(description="Whether mathematical proof is available")
    execution_timestamp: str = Field(description="Timestamp of execution")


class ProjectVerification(BaseModel):
    """Model for project verification data"""
    verification_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique verification ID")
    project_id: str = Field(description="Project ID")
    verification_result: LinearMathVerificationResult = Field(description="Verification result")
    status: str = Field(description="Verification status")
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat(), description="Verification timestamp")


class Project(BaseModel):
    """Main project model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique project ID")
    name: str = Field(..., min_length=1, max_length=255, description="Project name")
    description: Optional[str] = Field(None, description="Project description")
    status: ProjectStatus = Field(default=ProjectStatus.CREATED, description="Current project status")
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat(), description="Project creation timestamp")
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat(), description="Last update timestamp")
    verification_results: List[ProjectVerification] = Field(default_factory=list, description="List of verification results")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    complexity_target: str = Field(default="O(√N)", description="Target complexity for the project")
    mathematical_certainty_required: bool = Field(default=True, description="Whether mathematical certainty is required")
    
    class Config:
        """Pydantic configuration"""
        use_enum_values = True  # Store enum values as strings


class ProjectCreate(BaseModel):
    """Model for creating new projects"""
    name: str = Field(..., min_length=1, max_length=255, description="Project name")
    description: Optional[str] = Field(None, description="Project description")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    complexity_target: str = Field(default="O(√N)", description="Target complexity for the project")
    mathematical_certainty_required: bool = Field(default=True, description="Whether mathematical certainty is required")


class ProjectUpdate(BaseModel):
    """Model for updating projects"""
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Project name")
    description: Optional[str] = Field(None, description="Project description")
    status: Optional[ProjectStatus] = Field(None, description="Project status")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")
    complexity_target: Optional[str] = Field(None, description="Target complexity for the project")
    mathematical_certainty_required: Optional[bool] = Field(None, description="Whether mathematical certainty is required")


class VerificationRequest(BaseModel):
    """Model for verification requests"""
    code_artifact: str = Field(..., description="Code artifact to verify")
    verification_type: str = Field(default="deterministic", description="Type of verification to perform")
    complexity_target: str = Field(default="O(√N)", description="Target complexity")
    mathematical_certainty_required: bool = Field(default=True, description="Whether mathematical certainty is required")


class CommandExecutionRequest(BaseModel):
    """Model for command execution requests"""
    command: Dict[str, Any] = Field(..., description="Command to execute")
    verification_required: bool = Field(default=True, description="Whether verification is required")
    complexity_target: str = Field(default="O(√N)", description="Target complexity")


class LinearTransformationRequest(BaseModel):
    """Model for linear transformation requests"""
    input_vector: List[float] = Field(..., description="Input vector for transformation")
    transformation_params: Optional[Dict[str, Any]] = Field(None, description="Transformation parameters")


class SystemVerificationRequest(BaseModel):
    """Model for system verification requests"""
    system_state: Dict[str, Any] = Field(..., description="State of the system to verify")
    verification_type: str = Field(default="deterministic", description="Type of verification to perform")
