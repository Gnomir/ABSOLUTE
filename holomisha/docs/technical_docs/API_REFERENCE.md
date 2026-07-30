## API Reference - RealityForge Enhanced Quantum Security Platform

## API Root
- `GET /` - Server status
- `GET /health` - System health
- `GET /quantum-status` - Quantum engine status
- `GET /agents` - Agent status

## API v1 Endpoints

Base URL: `/api/v1`

### Project Management

#### `GET /api/v1/projects`
**Description**: List all projects with pagination and optional status filter

**Query Parameters**:
- `skip`: Integer, minimum 0, default 0
- `limit`: Integer, minimum 1, maximum 1000, default 100
- `status_filter`: Optional[ProjectStatus]

**Response**: List[Project]

#### `POST /api/v1/projects`
**Description**: Create a new project for quantum verification

**Request Body**: ProjectCreate
```json
{
  "name": "string",
  "description": "string",
  "owner_id": "string",
  "verification_level": "enum",
  "quantum_cubits_allocated": 0
}
```

**Response**: Project

#### `GET /api/v1/projects/{project_id}`
**Description**: Get a specific project by ID

**Path Parameter**:
- `project_id`: String

**Response**: Project

#### `PUT /api/v1/projects/{project_id}`
**Description**: Update a specific project

**Path Parameter**:
- `project_id`: String

**Request Body**: ProjectUpdate
```json
{
  "name": "string",
  "description": "string",
  "status": "enum",
  "verification_level": "enum"
}
```

**Response**: Project

#### `DELETE /api/v1/projects/{project_id}`
**Description**: Delete a specific project

**Path Parameter**:
- `project_id`: String

**Response**: 
```json
{
  "message": "string"
}
```

### Quantum Verification

#### `POST /api/v1/quantum/verify`
**Description**: Perform quantum verification on a code artifact

**Query Parameters**:
- `verification_type`: String, description="Type of verification: formal, security, logic", default "formal"

**Request Body**: 
```json
{
  "code_artifact": "string"
}
```

**Response**:
```json
{
  "verification_id": "string",
  "status": "string",
  "result": {},
  "duration_nanoseconds": 0,
  "timestamp": "string",
  "engine_id": "string"
}
```

#### `POST /api/v1/quantum/transformation`
**Description**: Apply a linear transformation to an input vector

**Query Parameters**:
- `matrix_key`: String, description="Key of the transformation matrix to use", default "matrix_0"

**Request Body**: 
```json
{
  "input_vector": [0.0]
}
```

**Response**:
```json
{
  "input_vector": [0.0],
  "matrix_key": "string",
  "transformed_vector": [0.0],
  "timestamp": "string"
}
```

#### `POST /api/v1/quantum/measurement`
**Description**: Perform deterministic measurement on a quantum state

**Request Body**: 
```json
{
  "quantum_state": {}
}
```

**Response**: Deterministic measurement result

### Security Verification

#### `POST /api/v1/security/formal-verification`
**Description**: Verify a formal logic proposition using Linear Mathematics

**Request Body**: 
```json
{
  "proposition": "string"
}
```

**Response**: Formal verification result

#### `POST /api/v1/security/memory-safety`
**Description**: Verify memory safety properties of code

**Request Body**: 
```json
{
  "code_snippet": "string"
}
```

**Response**: Memory safety verification result

#### `POST /api/v1/security/zero-state-integrity`
**Description**: Verify zero-state integrity of a system

**Request Body**: 
```json
{
  "system_state": {}
}
```

**Response**: Zero-state integrity verification result

#### `POST /api/v1/security/infinite-loop-immunity`
**Description**: Verify that an algorithm is immune to infinite loops

**Request Body**: 
```json
{
  "algorithm": {}
}
```

**Response**: Infinite loop immunity verification result

### Agent Coordination

#### `GET /api/v1/agents`
**Description**: List all available agents and their status

**Response**: 
```json
{
  "agents": {},
  "total_agents": 0,
  "active_agents": 0,
  "timestamp": "string"
}
```

#### `POST /api/v1/forge/command`
**Description**: Execute a command through the Forge-Mind coordination system

**Request Body**: 
```json
{
  "type": "string",
  "agents": ["string"],
  "parameters": {}
}
```

**Response**: Command execution result

#### `POST /api/v1/forge/broadcast`
**Description**: Broadcast a message to selected agents

**Query Parameters**:
- `target_agents`: Optional[List[str]]

**Request Body**: 
```json
{
  "message": {}
}
```

**Response**: Broadcast result

#### `POST /api/v1/forge/coordinate-task`
**Description**: Coordinate agents with required specialties for a specific task

**Request Body**: 
```json
{
  "task_description": "string",
  "required_specialties": ["string"]
}
```

**Response**: 
```json
{
  "task_description": "string",
  "required_specialties": ["string"],
  "assigned_agents": ["string"],
  "timestamp": "string"
}
```

### System Metrics

#### `GET /api/v1/metrics/system`
**Description**: Get overall system metrics

**Response**: 
```json
{
  "quantum_engine": {},
  "security_system": {},
  "agents": {
    "total": 0,
    "active": 0,
    "statuses": {}
  },
  "system_uptime": 0,
  "timestamp": "string"
}
```

## Authentication

Most endpoints require JWT authentication via HTTP Bearer token. In development mode, authentication may be optional.

## Error Handling

The API returns appropriate HTTP status codes:
- 200: Success
- 400: Bad Request (validation errors)
- 401: Unauthorized (missing or invalid authentication)
- 404: Not Found (resource not found)
- 500: Internal Server Error (unexpected errors)

## Linear Mathematics Endpoints

### Linear Mathematics Root

#### `GET /api/v1/linear-math/`
**Description**: Linear Mathematics API root endpoint

**Response**: 
```json
{
  "message": "string",
  "version": "string",
  "description": "string",
  "endpoints": ["string"],
  "linear_mathematics_principles": {},
  "timestamp": "string"
}
```

### Linear Transformations

#### `POST /api/v1/linear-math/transform`
**Description**: Apply a Linear Mathematics transformation to an input vector

**Query Parameters**:
- `matrix_key`: String, description="Key of the linear transformation matrix to use", default "optimized_matrix_0"

**Request Body**: 
```json
{
  "input_vector": [0.0]
}
```

**Response**: 
```json
{
  "input_vector": [0.0],
  "matrix_key": "string",
  "transformed_vector": [0.0],
  "linear_mathematics_applied": true,
  "deterministic_result": true,
  "quantum_verification": true,
  "mathematical_certainty": true,
  "timestamp": "string"
}
```

#### `POST /api/v1/linear-math/solve-system`
**Description**: Solve a linear quantum system using Linear Mathematics principles

**Request Body**: 
```json
{
  "coefficients": [[0.0]],
  "constants": [0.0]
}
```

**Response**: 
```json
{
  "solution": [0.0],
  "verification_error": 0.0,
  "linear_mathematics_applied": true,
  "deterministic_solution": true,
  "solution_accuracy": 0.0,
  "quantum_verification": true,
  "mathematical_certainty": true,
  "complexity_analysis": {},
  "timestamp": "string"
}
```

### Quantum Operations

#### `POST /api/v1/linear-math/quantum-operation`
**Description**: Execute a Linear Mathematics-based quantum operation

**Query Parameters**:
- `operation_type`: String, description="Type of quantum operation: superposition, entanglement, measurement", default "superposition"

**Request Body**: 
```json
{
  "parameters": {}
}
```

**Response**: Quantum operation result with Linear Mathematics properties

### Verification

#### `POST /api/v1/linear-math/verification`
**Description**: Perform Linear Mathematics verification on a code artifact

**Query Parameters**:
- `verification_type`: String, description="Type of Linear Mathematics verification: linear, quantum, deterministic", default "linear"

**Request Body**: 
```json
{
  "code_artifact": "string"
}
```

**Response**: Linear Mathematics verification result

### Security Analysis

#### `POST /api/v1/linear-math/security-analysis`
**Description**: Perform Linear Mathematics-based security analysis

**Request Body**: 
```json
{
  "system_state": {}
}
```

**Response**: Linear security analysis result

### Metrics and Optimization

#### `GET /api/v1/linear-math/metrics`
**Description**: Get Linear Mathematics system metrics

**Response**: Linear Mathematics metrics

#### `POST /api/v1/linear-math/optimize-coordination`
**Description**: Optimize agent coordination using Linear Mathematics principles

**Request Body**: 
```json
{
  "task_requirements": ["string"],
  "target_agents": ["string"]
}
```

**Response**: Optimization result with Linear Mathematics properties

## Request/Response Schema

The API uses Pydantic models for request/response validation and serialization. All dates are in ISO 8601 format.
