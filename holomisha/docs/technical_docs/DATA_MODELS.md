# Data Models - RealityForge Quantum Security Platform

## Overview

The RealityForge platform uses Pydantic models for data validation, serialization, and deserialization. All models are defined in `models/project_model.py`.

## Enums

### ProjectStatus (Enum)
Represents the status of a project in the system:
- `CREATED` - Project has been created but not yet started
- `IN_PROGRESS` - Project is actively being worked on
- `COMPLETED` - Project has been completed
- `FAILED` - Project failed to complete
- `ARCHIVED` - Project has been archived

### VerificationLevel (Enum)
Represents the level of verification applied to a project:
- `BASIC` - Basic verification level
- `STANDARD` - Standard verification level
- `ADVANCED` - Advanced verification level
- `EXPERT` - Expert-level verification
- `MASTER` - Master-level verification
- `QUANTUM` - Quantum-level verification

## Core Data Models

### ProjectBase
Base class containing common attributes for projects.

**Attributes**:
- `name`: str - Name of the project
- `description`: str - Description of the project
- `owner_id`: str - ID of the project owner
- `verification_level`: VerificationLevel - Level of verification for the project
- `quantum_cubits_allocated`: int - Number of quantum cubits allocated to the project

### ProjectCreate (inherits from ProjectBase)
Model for creating new projects.

**Additional Attributes**:
- Inherits all attributes from ProjectBase

### ProjectUpdate
Model for updating existing projects.

**Attributes**:
- `name`: Optional[str] - Updated name of the project
- `description`: Optional[str] - Updated description of the project
- `status`: Optional[ProjectStatus] - Updated status of the project
- `verification_level`: Optional[VerificationLevel] - Updated verification level

### Project (inherits from ProjectBase)
Complete project model with system-managed attributes.

**Attributes**:
- `id`: str - Unique identifier for the project
- `name`: str - Name of the project
- `description`: str - Description of the project
- `owner_id`: str - ID of the project owner
- `status`: ProjectStatus - Current status of the project
- `created_at`: datetime - Timestamp when the project was created
- `updated_at`: datetime - Timestamp when the project was last updated
- `verification_level`: VerificationLevel - Level of verification for the project
- `quantum_cubits_allocated`: int - Number of quantum cubits allocated to the project

### VerificationRequest
Model for quantum verification requests.

**Attributes**:
- `code_artifact`: str - The code to be verified
- `verification_type`: str - Type of verification to perform (e.g., "formal", "security", "logic")
- `parameters`: Dict[str, Any] - Additional parameters for the verification

### VerificationResult
Model for quantum verification results.

**Attributes**:
- `verification_id`: str - Unique identifier for the verification
- `status`: str - Status of the verification ("completed", "failed", etc.)
- `result`: Dict[str, Any] - Detailed verification results
- `duration_nanoseconds`: float - Duration of the verification in nanoseconds
- `timestamp`: str - Timestamp of the verification
- `engine_id`: str - ID of the engine that performed the verification
- `confidence`: float - Confidence level of the verification result
- `proof`: bytes - Formal proof of verification result

### AgentTask
Model for agent coordination tasks.

**Attributes**:
- `task_id`: str - Unique identifier for the task
- `agent_name`: str - Name of the agent assigned to the task
- `task_type`: str - Type of task to perform
- `target`: Dict[str, Any] - Target of the task
- `priority`: int - Priority level of the task (1-10)
- `deadline`: Optional[datetime] - Deadline for task completion
- `status`: str - Current status of the task
- `parameters`: Dict[str, Any] - Additional parameters for the task

### SecurityAssessment
Model for security assessment results.

**Attributes**:
- `assessment_id`: str - Unique identifier for the assessment
- `project_id`: str - ID of the project being assessed
- `assessment_type`: str - Type of security assessment
- `timestamp`: str - When the assessment was performed
- `findings`: List[Dict[str, Any]] - List of security findings
- `risk_score`: float - Overall risk score (0.0-1.0)
- `recommendations`: List[str] - Security recommendations
- `verifier`: str - Entity that performed the assessment

### SystemState
Model for system state information.

**Attributes**:
- `state_id`: str - Unique identifier for the state
- `timestamp`: str - When the state was captured
- `state_properties`: Dict[str, bool] - Properties of the system state
- `integrity_checks`: Dict[str, bool] - Results of integrity checks
- `security_metrics`: Dict[str, Any] - Security-related metrics

### AlgorithmSpecification
Model for algorithm specifications used in verification.

**Attributes**:
- `id`: str - Unique identifier for the algorithm
- `name`: str - Name of the algorithm
- `description`: str - Description of the algorithm
- `loops`: List[Dict[str, Any]] - Loop constructs in the algorithm
- `termination_conditions`: List[Dict[str, Any]] - Conditions for termination
- `complexity`: str - Computational complexity of the algorithm
- `inputs`: List[Dict[str, str]] - Input specifications
- `outputs`: List[Dict[str, str]] - Output specifications

### LinearTransformation
Model for linear transformation operations.

**Attributes**:
- `transformation_id`: str - Unique identifier for the transformation
- `input_vector`: List[float] - Input vector to transform
- `transformation_matrix`: List[List[float]] - Matrix for the transformation
- `result_vector`: List[float] - Result of the transformation
- `timestamp`: str - When the transformation was performed
- `confidence`: float - Confidence level of the result

### QuantumState
Model for quantum state representations.

**Attributes**:
- `id`: str - Unique identifier for the quantum state
- `properties`: Dict[str, Any] - Properties of the quantum state
- `basis`: str - Measurement basis (default: "computational")
- `amplitudes`: List[complex] - Quantum amplitudes
- `eigenvalues`: List[float] - Eigenvalues of the state
- `expected_value`: float - Expected measurement value
- `timestamp`: str - When the state was created

### SecurityEvent
Model for security-related events.

**Attributes**:
- `event_id`: str - Unique identifier for the event
- `event_type`: str - Type of security event
- `timestamp`: str - When the event occurred
- `severity`: str - Severity level (INFO, WARNING, ERROR, CRITICAL)
- `source`: str - Source of the event
- `details`: Dict[str, Any] - Additional details about the event
- `resolved`: bool - Whether the event has been resolved

### AgentStatus
Model for agent status information.

**Attributes**:
- `agent_name`: str - Name of the agent
- `active`: bool - Whether the agent is currently active
- `status`: str - Current status of the agent
- `last_contact`: str - Timestamp of last contact
- `missions_completed`: int - Number of missions completed
- `errors`: int - Number of errors encountered
- `capabilities`: List[str] - Capabilities of the agent
- `specialization`: str - Specialization of the agent

## Relationships

The data models have the following relationships:

### Project Relationships
- Each Project can have multiple VerificationResults associated with it
- Each Project can have multiple AgentTasks assigned to it
- Each Project can have multiple SecurityAssessments performed on it

### Agent Relationships
- Each Agent can have multiple AgentTasks assigned to it
- Each Agent can perform multiple VerificationResults
- Each Agent can conduct multiple SecurityAssessments

### Security Relationships
- Each SecurityAssessment is associated with one Project
- Each SecurityAssessment can have multiple SecurityEvents
- Each VerificationResult can contribute to SecurityAssessment findings

## Database Schema Considerations

While the current implementation uses in-memory storage for demonstration purposes, the models are designed to work with SQLAlchemy ORM for production use:

- Primary keys are defined with `id` fields
- Foreign key relationships are implicitly defined through ID references
- Timestamps use datetime objects for proper timezone handling
- Enum fields provide type safety for predefined values
- Optional fields allow for nullable database columns

## Serialization and Validation

All models use Pydantic for automatic validation and serialization:

- Type hints ensure proper data types
- Field validators can be added for custom validation
- JSON serialization/deserialization is automatic
- Error messages are clear and informative
- Nested models are properly validated recursively

These data models provide the foundation for the RealityForge platform's data management and ensure consistency across all components of the system.
