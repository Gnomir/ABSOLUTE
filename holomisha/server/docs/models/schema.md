# Data Models and Schema Documentation

## Overview
This document describes the data models and schemas used in the RealityForge system. The system primarily uses Pydantic models for data validation and serialization.

## Core Data Models

### 1. Project Model
Located in `models/project_model.py`

#### Project Model
```python
class Project(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    owner_id: str
    created_at: datetime
    updated_at: datetime
    status: str = "active"
    metadata: Dict[str, Any] = {}
    verification_results: List[Dict[str, Any]] = []
```

**Fields:**
- `id` (str): Unique identifier for the project
- `name` (str): Human-readable name of the project
- `description` (str, optional): Detailed description of the project
- `owner_id` (str): ID of the user who owns the project
- `created_at` (datetime): Timestamp when the project was created
- `updated_at` (datetime): Timestamp when the project was last updated
- `status` (str): Current status of the project (default: "active")
- `metadata` (dict): Additional metadata associated with the project
- `verification_results` (list): List of verification results for the project

### 2. User Model
Located in `models/user_model.py`

#### User Model
```python
class User(BaseModel):
    id: str
    username: str
    email: str
    full_name: Optional[str] = None
    is_active: bool = True
    created_at: datetime
    permissions: List[str] = []
    security_level: int = 1
```

**Fields:**
- `id` (str): Unique identifier for the user
- `username` (str): Username for login
- `email` (str): Email address of the user
- `full_name` (str, optional): Full name of the user
- `is_active` (bool): Whether the user account is active (default: True)
- `created_at` (datetime): Timestamp when the user was created
- `permissions` (list): List of permissions assigned to the user
- `security_level` (int): Security clearance level of the user (default: 1)

### 3. Verification Result Model
Located in `models/verification_model.py`

#### VerificationResult Model
```python
class VerificationResult(BaseModel):
    id: str
    project_id: str
    verification_type: str
    input_data: Dict[str, Any]
    result: Dict[str, Any]
    status: str
    created_at: datetime
    execution_time_ns: float
    mathematical_certainty: float
    linear_mathematics_applied: bool = True
    deterministic_verification: bool = True
```

**Fields:**
- `id` (str): Unique identifier for the verification result
- `project_id` (str): ID of the project being verified
- `verification_type` (str): Type of verification performed
- `input_data` (dict): Input data used for the verification
- `result` (dict): Result of the verification process
- `status` (str): Status of the verification (e.g., "completed", "failed")
- `created_at` (datetime): Timestamp when the verification was created
- `execution_time_ns` (float): Execution time in nanoseconds
- `mathematical_certainty` (float): Level of mathematical certainty achieved
- `linear_mathematics_applied` (bool): Whether Linear Mathematics was applied (default: True)
- `deterministic_verification` (bool): Whether deterministic verification was used (default: True)

## API Request/Response Models

### 1. Authentication Models
Located in `api/v1/auth_endpoints.py`

#### Token Request Model
```python
class TokenRequest(BaseModel):
    username: str
    password: str
```

**Fields:**
- `username` (str): Username for authentication
- `password` (str): Password for authentication

#### Token Response Model
```python
class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
```

**Fields:**
- `access_token` (str): JWT token for authentication
- `token_type` (str): Type of token (usually "bearer")
- `expires_in` (int): Time in seconds until token expiration

### 2. Linear Mathematics Models
Located in `api/v1/linear_mathematics_endpoints.py`

#### Linear Transformation Request Model
```python
class LinearTransformationRequest(BaseModel):
    input_vector: List[float]
    transformation_params: Optional[Dict[str, Any]] = {}
```

**Fields:**
- `input_vector` (list[float]): Input vector for the linear transformation
- `transformation_params` (dict, optional): Additional parameters for the transformation

#### Linear System Solution Request Model
```python
class LinearSystemSolutionRequest(BaseModel):
    coefficients: List[List[float]]
    constants: List[float]
```

**Fields:**
- `coefficients` (list[list[float]]): Coefficient matrix for the linear system
- `constants` (list[float]): Constants vector for the linear system

#### Verification Request Model
```python
class VerificationRequest(BaseModel):
    code_artifact: str
    verification_type: str = "formal"
    options: Optional[Dict[str, Any]] = {}
```

**Fields:**
- `code_artifact` (str): Code artifact to verify
- `verification_type` (str): Type of verification to perform (default: "formal")
- `options` (dict, optional): Additional options for the verification

## Database Schema

### PostgreSQL Schema
The system uses PostgreSQL as its primary database. The following tables are created:

#### projects table
```sql
CREATE TABLE projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    owner_id VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    status VARCHAR(50) DEFAULT 'active',
    metadata JSONB DEFAULT '{}',
    verification_results JSONB DEFAULT '[]'
);
```

#### users table
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(255),
    hashed_password VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    permissions JSONB DEFAULT '[]',
    security_level INTEGER DEFAULT 1
);
```

#### verification_results table
```sql
CREATE TABLE verification_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID REFERENCES projects(id),
    verification_type VARCHAR(100) NOT NULL,
    input_data JSONB NOT NULL,
    result JSONB NOT NULL,
    status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    execution_time_ns DOUBLE PRECISION,
    mathematical_certainty DOUBLE PRECISION,
    linear_mathematics_applied BOOLEAN DEFAULT TRUE,
    deterministic_verification BOOLEAN DEFAULT TRUE
);
```

## Configuration Schema

### Config Model
Located in `config.py`

```python
class Config(BaseModel):
    ENVIRONMENT: str = "development"
    DEBUG_MODE: bool = False
    SECRET_KEY: str
    DATABASE_URL: str
    RUST_BINARY_PATH: Optional[str] = None
    OPERATION_LATENCY_NS_MIN: int = 5
    OPERATION_LATENCY_NS_MAX: int = 500000
    SECURITY_TEMPER_LEVELS: int = 7
    ZERO_STATE_INTEGRITY_ENABLED: bool = True
    MEMORY_SAFETY_PROOF_ENABLED: bool = True
    LOGICAL_INVARIANCE_ENABLED: bool = True
    INFINITE_LOOP_IMMUNITY_ENABLED: bool = True
    NIST_PQC_COMPLIANT: bool = True
    FIPS_203_COMPLIANT: bool = True
    FIPS_204_COMPLIANT: bool = True
    FIPS_205_COMPLIANT: bool = True
```

**Fields:**
- `ENVIRONMENT` (str): Application environment (default: "development")
- `DEBUG_MODE` (bool): Enable debug mode (default: False)
- `SECRET_KEY` (str): Secret key for JWT signing
- `DATABASE_URL` (str): Database connection URL
- `RUST_BINARY_PATH` (str, optional): Path to Rust binary
- `OPERATION_LATENCY_NS_MIN` (int): Minimum operation latency in nanoseconds (default: 5)
- `OPERATION_LATENCY_NS_MAX` (int): Maximum operation latency in nanoseconds (default: 500000)
- `SECURITY_TEMPER_LEVELS` (int): Number of security temper levels (default: 7)
- `ZERO_STATE_INTEGRITY_ENABLED` (bool): Enable zero-state integrity (default: True)
- `MEMORY_SAFETY_PROOF_ENABLED` (bool): Enable memory safety proof (default: True)
- `LOGICAL_INVARIANCE_ENABLED` (bool): Enable logical invariance (default: True)
- `INFINITE_LOOP_IMMUNITY_ENABLED` (bool): Enable infinite loop immunity (default: True)
- `NIST_PQC_COMPLIANT` (bool): Enable NIST PQC compliance (default: True)
- `FIPS_203_COMPLIANT` (bool): Enable FIPS 203 compliance (default: True)
- `FIPS_204_COMPLIANT` (bool): Enable FIPS 204 compliance (default: True)
- `FIPS_205_COMPLIANT` (bool): Enable FIPS 205 compliance (default: True)

## Agent-Specific Models

### Mission Request Model
Used by Digital Specnaz agents

```python
class MissionRequest(BaseModel):
    mission_type: str
    target: str
    priority: int = 5
    parameters: Optional[Dict[str, Any]] = {}
    verification_required: bool = True
    mathematical_certainty_level: float = 1.0
```

**Fields:**
- `mission_type` (str): Type of mission to execute
- `target` (str): Target of the mission
- `priority` (int): Priority level of the mission (default: 5)
- `parameters` (dict, optional): Additional parameters for the mission
- `verification_required` (bool): Whether verification is required (default: True)
- `mathematical_certainty_level` (float): Required level of mathematical certainty (default: 1.0)

## Dual-Core Engine Models

### Command Model
Used by dual-core engine for executing commands

```python
class Command(BaseModel):
    operation: str
    parameters: Dict[str, Any]
    verification_type: str = "deterministic"
    complexity_target: str = "O(√N)"
    mathematical_certainty_required: bool = True
```

**Fields:**
- `operation` (str): Operation to execute
- `parameters` (dict): Parameters for the operation
- `verification_type` (str): Type of verification to use (default: "deterministic")
- `complexity_target` (str): Target complexity (default: "O(√N)")
- `mathematical_certainty_required` (bool): Whether mathematical certainty is required (default: True)

## Security Models

### Security Event Model
Used by security manager for tracking security events

```python
class SecurityEvent(BaseModel):
    event_type: str
    timestamp: datetime
    severity: str
    description: str
    affected_component: str
    mitigation_applied: bool = False
    mathematical_verification_used: bool = True
    linear_mathematics_applied: bool = True
```

**Fields:**
- `event_type` (str): Type of security event
- `timestamp` (datetime): When the event occurred
- `severity` (str): Severity level of the event
- `description` (str): Description of the event
- `affected_component` (str): Component affected by the event
- `mitigation_applied` (bool): Whether mitigation was applied (default: False)
- `mathematical_verification_used` (bool): Whether mathematical verification was used (default: True)
- `linear_mathematics_applied` (bool): Whether Linear Mathematics was applied (default: True)

## Coordinator Models

### Synergy Matrix Entry Model
Used by Linear Mathematics coordinator for agent coordination

```python
class SynergyMatrixEntry(BaseModel):
    agent_pair: Tuple[str, str]
    synergy_type: str
    synergy_factor: float
    mathematical_optimization: bool = True
    linear_mathematics_applied: bool = True
    deterministic_verification: bool = True
```

**Fields:**
- `agent_pair` (tuple[str, str]): Pair of agents being coordinated
- `synergy_type` (str): Type of synergy (e.g., "verification", "protection", "intelligence")
- `synergy_factor` (float): Factor representing the strength of the synergy
- `mathematical_optimization` (bool): Whether mathematical optimization is used (default: True)
- `linear_mathematics_applied` (bool): Whether Linear Mathematics is applied (default: True)
- `deterministic_verification` (bool): Whether deterministic verification is used (default: True)

## Validation Rules

### Field Validation
All models implement the following validation rules:

1. **String Fields**: 
   - Minimum length of 1 character for required strings
   - Maximum length of 255 characters for short strings
   - Proper sanitization to prevent injection attacks

2. **Numeric Fields**:
   - Range validation based on business requirements
   - Precision validation for floating-point numbers
   - Non-negative validation where appropriate

3. **DateTime Fields**:
   - Must be in ISO 8601 format
   - Cannot be in the future (for historical timestamps)
   - Must include timezone information

4. **List and Dictionary Fields**:
   - Size limits to prevent excessive memory usage
   - Content validation for nested elements
   - Type consistency validation

### Custom Validators
Models implement custom validators for:

1. **JWT Token Validation**: Ensures tokens are properly formatted
2. **Email Validation**: Validates email format and domain
3. **UUID Validation**: Ensures UUID format compliance
4. **URL Validation**: Validates URL format and accessibility
5. **Security Level Validation**: Ensures security levels are within allowed range

## Serialization Formats

### JSON Serialization
All models support JSON serialization with the following features:
- DateTime fields serialized in ISO 8601 format
- Decimal fields serialized as strings to preserve precision
- Complex nested objects serialized as JSON
- Custom encoders for special data types

### Database Serialization
When storing in the database:
- JSONB fields used for flexible nested data
- Proper indexing on commonly queried fields
- Foreign key constraints enforced
- Cascade delete rules where appropriate

## Schema Evolution

### Versioning Strategy
Schema changes follow semantic versioning:
- Major version changes: Breaking changes to the schema
- Minor version changes: Non-breaking additions
- Patch version changes: Bug fixes and corrections

### Migration Strategy
Database migrations are handled using Alembic:
- Automatic generation of migration scripts
- Manual review and approval of changes
- Rollback capabilities for each migration
- Data preservation during schema evolution
