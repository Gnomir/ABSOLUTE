# Optimization API

<cite>
**Referenced Files in This Document**
- [optimize.py](file://api/routes/optimize.py)
- [compute.py](file://api/routes/compute.py)
- [kernel_route.py](file://api/routes/kernel_route.py)
- [_engine_shared.py](file://api/routes/_engine_shared.py)
- [gateway.py](file://api/gateway.py)
- [websocket.py](file://api/websocket.py)
- [models.py](file://api/db/models.py)
- [async_repo.py](file://api/db/async_repo.py)
- [engine_router.py](file://kernel/engine_router.py)
- [types.py](file://kernel/types.py)
- [license_checker.py](file://api/middleware/license_checker.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Architecture Overview](#architecture-overview)
5. [Detailed Component Analysis](#detailed-component-analysis)
6. [Dependency Analysis](#dependency-analysis)
7. [Performance Considerations](#performance-considerations)
8. [Troubleshooting Guide](#troubleshooting-guide)
9. [Conclusion](#conclusion)
10. [Appendices](#appendices)

## Introduction
This document provides comprehensive API documentation for optimization endpoints and related compute/job management within the A.B.S.O.L.U.T.E. platform. It covers:
- Optimization problem submission and result retrieval
- Kernel orchestration endpoints
- Compute job management with database-backed persistence
- Real-time WebSocket streaming for live updates
- Batch processing, job queuing, and progress tracking
- Error handling for malformed inputs, timeouts, and resource limitations
- Parameter specifications, result formats, and performance characteristics

## Project Structure
The optimization and compute functionality spans several modules:
- API routes for optimization, compute, kernel orchestration, and WebSocket streaming
- Shared engine utilities for amplitude computation and license validation
- Database models and asynchronous repository for job persistence
- Kernel orchestration types and engine routing logic
- Middleware for license validation and request processing

```mermaid
graph TB
subgraph "API Layer"
GW["Gateway (FastAPI)"]
OPT["Optimization Routes (/optimize)"]
CMP["Compute Routes (/compute)"]
KRN["Kernel Routes (/kernel)"]
WS["WebSocket (/ws/stream)"]
end
subgraph "Shared Engines"
ENG["_engine_shared.py<br/>_amplitude(), _check_license()"]
ERT["EngineRouter<br/>select_engine()"]
end
subgraph "Kernel Orchestration"
TYP["kernel/types.py<br/>EngineType, thresholds"]
end
subgraph "Persistence"
DBM["db/models.py<br/>ComputeJob, enums"]
DBR["db/async_repo.py<br/>AsyncComputeRepository"]
end
subgraph "Middleware"
LIC["license_checker.py<br/>LicenseValidator"]
end
GW --> OPT
GW --> CMP
GW --> KRN
GW --> WS
OPT --> ENG
CMP --> ENG
CMP --> DBR
KRN --> ERT
KRN --> TYP
CMP --> DBM
OPT --> LIC
CMP --> LIC
KRN --> LIC
```

**Diagram sources**
- [gateway.py:333-390](file://api/gateway.py#L333-L390)
- [optimize.py:92-240](file://api/routes/optimize.py#L92-L240)
- [compute.py:229-397](file://api/routes/compute.py#L229-L397)
- [kernel_route.py:57-142](file://api/routes/kernel_route.py#L57-L142)
- [_engine_shared.py:235-351](file://api/routes/_engine_shared.py#L235-L351)
- [engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [types.py:15-107](file://kernel/types.py#L15-L107)
- [models.py:139-191](file://api/db/models.py#L139-L191)
- [async_repo.py:74-285](file://api/db/async_repo.py#L74-L285)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

**Section sources**
- [gateway.py:333-390](file://api/gateway.py#L333-L390)

## Core Components
- Optimization endpoint: POST /api/v1/optimize for submitting optimization problems and receiving results enriched by engine type
- Compute jobs endpoint: POST /api/v1/compute/jobs for asynchronous job creation, GET /api/v1/compute/jobs for listing, GET /api/v1/compute/jobs/{job_id} for details, POST /api/v1/compute/jobs/{job_id}/cancel for cancellation
- Kernel orchestration endpoint: POST /api/v1/kernel/compute for production-grade orchestration with license validation and resource management
- WebSocket streaming: /ws/stream for real-time progress and results
- Database-backed persistence: ComputeJob model and AsyncComputeRepository for job lifecycle management
- License validation middleware: Ensures license presence and enforces tier-based qubit limits

**Section sources**
- [optimize.py:92-240](file://api/routes/optimize.py#L92-L240)
- [compute.py:229-397](file://api/routes/compute.py#L229-L397)
- [kernel_route.py:57-142](file://api/routes/kernel_route.py#L57-L142)
- [websocket.py:476-564](file://api/websocket.py#L476-L564)
- [models.py:139-191](file://api/db/models.py#L139-L191)
- [async_repo.py:74-285](file://api/db/async_repo.py#L74-L285)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

## Architecture Overview
The system integrates FastAPI endpoints with shared engine utilities, kernel orchestration, and persistent storage. License validation is enforced early in the request pipeline to gate quantum-related endpoints.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Gateway as "FastAPI Gateway"
participant License as "LicenseValidator"
participant Opt as "Optimization Route"
participant Eng as "_engine_shared._amplitude()"
participant Repo as "AsyncComputeRepository"
Client->>Gateway : POST /api/v1/optimize
Gateway->>License : Validate X-License-Key
License-->>Gateway : License info (tier, qubit limit)
Gateway->>Opt : Invoke handler
Opt->>Eng : Compute amplitude (qubits, target)
Eng-->>Opt : (prob, x_amp, y_amp, engine_label)
Opt-->>Client : OptimizeResponse
Client->>Gateway : POST /api/v1/compute/jobs
Gateway->>License : Validate X-License-Key
License-->>Gateway : License info
Gateway->>Opt : _check_license()
Opt-->>Gateway : OK or 403
Gateway->>Repo : create_job(...)
Repo-->>Gateway : Job created
Gateway-->>Client : JobResponse
```

**Diagram sources**
- [gateway.py:272-277](file://api/gateway.py#L272-L277)
- [optimize.py:107-221](file://api/routes/optimize.py#L107-L221)
- [_engine_shared.py:235-351](file://api/routes/_engine_shared.py#L235-L351)
- [compute.py:247-313](file://api/routes/compute.py#L247-L313)
- [async_repo.py:74-117](file://api/db/async_repo.py#L74-L117)

## Detailed Component Analysis

### Optimization Endpoints
- Endpoint: POST /api/v1/optimize
  - Purpose: Submit optimization problems and receive enriched results
  - Request body:
    - engine: "logistics", "finance", or "general"
    - qubit_count: integer within license tier limit
    - locations: optional array of coordinate pairs
    - constraints: optional free-form constraints object
  - Response fields:
    - status: "success"
    - engine: input engine type
    - qubit_count: input qubit count
    - result: engine-specific enrichment
      - logistics: amplitude, probability, estimated fuel/time savings, route quality score
      - finance: amplitude, probability, estimated return increase/risk reduction, Sharpe ratio improvement
      - general: amplitude, probability, x/y components
    - computation_time: elapsed wall-clock time in seconds
    - confidence: probability of optimal solution found (min of computed probability and 1.0)
  - Security:
    - License validation via middleware
    - License tier enforced against qubit limits
    - Locations coordinates validated for finite values
  - Error responses:
    - 400 for invalid engine type
    - 401 for missing license
    - 403 for exceeding qubit limit
    - 500 for internal errors

- Endpoint: GET /api/v1/optimize/engines
  - Purpose: List available optimization engines and their capabilities
  - Response: Array of engine objects with name, description, and max_qubits

Example request (logistics):
{
  "engine": "logistics",
  "qubit_count": 1000,
  "locations": [[50.4501, 30.5234], [50.4421, 30.5167]],
  "constraints": { "vehicles": 5, "capacity": 100 }
}

Example response (logistics):
{
  "status": "success",
  "engine": "logistics",
  "qubit_count": 1000,
  "result": {
    "type": "logistics",
    "quantum_engine": "rust_native",
    "amplitude": 0.9876543210,
    "probability": 0.9754614106,
    "estimated_fuel_savings_pct": 14.82,
    "estimated_time_savings_pct": 19.75,
    "route_quality_score": 0.9755
  },
  "computation_time": 0.042,
  "confidence": 0.975461
}

**Section sources**
- [optimize.py:40-90](file://api/routes/optimize.py#L40-L90)
- [optimize.py:92-240](file://api/routes/optimize.py#L92-L240)
- [optimize.py:241-263](file://api/routes/optimize.py#L241-L263)

### Compute Jobs Management
- Endpoint: POST /api/v1/compute/jobs
  - Purpose: Asynchronously create a computation job
  - Request body:
    - problem_type: "optimization", "chemistry", "finance", "logistics", "defense", "pharma", "roi", "custom"
    - qubit_count: integer within engine limits
    - algorithm_params: dict with up to 50 keys, depth ≤ 5, string values ≤ 1000 chars
    - performance_priority: "speed", "accuracy", or "balanced"
    - target: float in (0, 1]
  - Response fields:
    - job_id, status, engine_used, qubit_count, estimated_time_ms, created_at

- Endpoint: GET /api/v1/compute/jobs
  - Purpose: List user's jobs with pagination and filtering
  - Query parameters: limit (default 50), offset (default 0), status_filter

- Endpoint: GET /api/v1/compute/jobs/{job_id}
  - Purpose: Retrieve detailed job information including progress, results, execution metrics, and timestamps

- Endpoint: POST /api/v1/compute/jobs/{job_id}/cancel
  - Purpose: Cancel a queued or running job (cannot cancel completed/failed/cancelled)

- Endpoint: GET /api/v1/compute/engines/status
  - Purpose: Get engine status (online/offline/degraded), qubit range, peak ops/sec, current load

- Endpoint: POST /api/v1/compute/benchmark
  - Purpose: Run performance benchmark; returns ops/sec, variance, and deterministic flag

Processing flow:
- License validation ensures qubit count fits tier
- EngineRouter selects optimal engine based on qubit count and priority
- Job is persisted to PostgreSQL via AsyncComputeRepository
- Computation executes via shared amplitude function
- Job status updated with results, execution time, and ops/sec

```mermaid
flowchart TD
Start([Submit Job]) --> Validate["Validate license and inputs"]
Validate --> LicenseOK{"License OK?"}
LicenseOK --> |No| Err403["Return 403/401"]
LicenseOK --> |Yes| Route["Select engine via EngineRouter"]
Route --> Persist["Persist job to DB (ComputeJob)"]
Persist --> Exec["Execute computation (_amplitude)"]
Exec --> Update["Update job status/results"]
Update --> Done([Return JobResponse])
Err403 --> Done
```

**Diagram sources**
- [compute.py:229-397](file://api/routes/compute.py#L229-L397)
- [_engine_shared.py:235-351](file://api/routes/_engine_shared.py#L235-L351)
- [engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [async_repo.py:74-285](file://api/db/async_repo.py#L74-L285)

**Section sources**
- [compute.py:54-186](file://api/routes/compute.py#L54-L186)
- [compute.py:229-397](file://api/routes/compute.py#L229-L397)
- [compute.py:535-643](file://api/routes/compute.py#L535-L643)
- [models.py:139-191](file://api/db/models.py#L139-L191)
- [async_repo.py:74-285](file://api/db/async_repo.py#L74-L285)

### Kernel Orchestration Endpoints
- Endpoint: POST /api/v1/kernel/compute
  - Purpose: Production-grade orchestration using KERNEL layer
  - Request body:
    - qubits: 1 to u64::MAX
    - targets: list of amplitude targets (min 1, max 10M)
    - performance_priority: "speed", "accuracy", or "balanced"
  - Response fields:
    - success, engine_used, qubits_processed, execution_time_ms, ops_per_sec, results, metadata, error

- Endpoint: GET /api/v1/kernel/status
  - Purpose: Comprehensive KERNEL status report (total computations, active sessions, error rate, resource status)

Integration highlights:
- License validation enforced by middleware
- Session token support for tracking
- Full KERNEL initialization and lifecycle managed by gateway

**Section sources**
- [kernel_route.py:28-55](file://api/routes/kernel_route.py#L28-L55)
- [kernel_route.py:57-142](file://api/routes/kernel_route.py#L57-L142)
- [gateway.py:81-161](file://api/gateway.py#L81-L161)

### WebSocket Streaming for Real-Time Updates
- Endpoint: /ws/stream
  - Purpose: Real-time streaming of computation progress and results
  - Authentication: JWT token required (Authorization header preferred)
  - Message types:
    - computation_start, computation_progress, computation_complete, computation_error, ping, pong, heartbeat
  - Security:
    - Connection limit (1000), rate limiting (60/min), message size limit (1MB), connection timeout (1h)
    - JWT + License authentication required
    - Bounded dictionaries to prevent memory exhaustion
  - Client implementation guidelines:
    - Connect with Authorization: Bearer <token>
    - Validate Origin header against ALLOWED_ORIGINS
    - Implement ping/pong handling and exponential backoff on reconnect
    - Respect rate limits and message size constraints

```mermaid
sequenceDiagram
participant Client as "Client"
participant WS as "WebSocket Manager"
participant Auth as "JWT/License Validator"
participant Comp as "Computation Loop"
Client->>WS : Connect /ws/stream?client_id=...
WS->>Auth : Validate JWT + License
Auth-->>WS : OK or error
WS-->>Client : Accepted
WS->>Comp : Start streaming computation
loop Progress
Comp-->>WS : Progress update
WS-->>Client : computation_progress
end
Comp-->>WS : Final result
WS-->>Client : computation_complete
Client-->>WS : ping/pong
```

**Diagram sources**
- [websocket.py:476-564](file://api/websocket.py#L476-L564)
- [websocket.py:59-111](file://api/websocket.py#L59-L111)
- [websocket.py:344-421](file://api/websocket.py#L344-L421)
- [websocket.py:657-718](file://api/websocket.py#L657-L718)

**Section sources**
- [websocket.py:18-80](file://api/websocket.py#L18-L80)
- [websocket.py:476-564](file://api/websocket.py#L476-L564)
- [websocket.py:59-111](file://api/websocket.py#L59-L111)

### Database-Backed Optimization Storage
- Model: ComputeJob
  - Fields: id, user_id, license_key, problem_type, qubit_count, algorithm_params, engine_used, performance_priority, status, results, execution_time_ms, ops_per_sec, progress, timestamps, error_message
  - Indexes: user_id, status, created_at, license_key
- Repository: AsyncComputeRepository
  - Methods: create_job, get_job, list_jobs, update_job_status, cancel_job, get_job_count, plus subscription and telemetry helpers
  - Retry logic for transient DB errors

```mermaid
erDiagram
COMPUTE_JOB {
uuid id PK
string user_id
string license_key
string problem_type
integer qubit_count
json algorithm_params
string engine_used
string performance_priority
enum status
json results
float execution_time_ms
float ops_per_sec
integer progress
timestamp created_at
timestamp started_at
timestamp completed_at
text error_message
}
LICENSE {
uuid id PK
string license_key UK
string user_id
enum plan_type
string status
integer max_qubits
integer max_jobs_per_day
timestamp created_at
timestamp expires_at
timestamp last_validated_at
}
COMPUTE_JOB }o--|| LICENSE : "license_key"
```

**Diagram sources**
- [models.py:139-191](file://api/db/models.py#L139-L191)
- [models.py:94-136](file://api/db/models.py#L94-L136)

**Section sources**
- [models.py:139-191](file://api/db/models.py#L139-L191)
- [async_repo.py:74-285](file://api/db/async_repo.py#L74-L285)

### Batch Processing, Job Queuing, and Progress Tracking
- Batch processing:
  - Shared amplitude function supports batched targets (see KERNELComputeRequest.targets)
  - EngineRouter can select engines for large batches
- Job queuing:
  - Jobs are persisted as "queued" initially
  - Execution transitions to "running", then "completed" or "failed"
  - Progress tracked via progress percentage and incremental updates
- Progress tracking:
  - WebSocket streaming supports computation_progress messages
  - Polling via GET /api/v1/compute/jobs/{job_id} for status and results

**Section sources**
- [kernel_route.py:28-55](file://api/routes/kernel_route.py#L28-L55)
- [engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [compute.py:400-490](file://api/routes/compute.py#L400-L490)
- [websocket.py:760-800](file://api/websocket.py#L760-L800)

### Error Handling
Common error scenarios and responses:
- Malformed inputs:
  - 400 Bad Request for invalid engine type or validation failures
  - 400 for oversized payloads (payload size limit middleware)
- License and authorization:
  - 401 Unauthorized for missing license key
  - 403 Forbidden for exceeding qubit limits based on tier
  - 429 Too Many Requests for rate limiting (license validation brute-force and WebSocket)
- Resource limitations:
  - 503 Service Unavailable when circuit breaker opens due to engine failures
  - 503 when KERNEL not initialized
  - Connection limit exceeded for WebSocket (policy violation)
- Database errors:
  - Transient DB errors retried with exponential backoff
  - Integrity errors handled gracefully

**Section sources**
- [optimize.py:152-151](file://api/routes/optimize.py#L152-L151)
- [optimize.py:227-238](file://api/routes/optimize.py#L227-L238)
- [_engine_shared.py:254-267](file://api/routes/_engine_shared.py#L254-L267)
- [gateway.py:282-307](file://api/gateway.py#L282-L307)
- [license_checker.py:160-228](file://api/middleware/license_checker.py#L160-L228)
- [websocket.py:134-143](file://api/websocket.py#L134-L143)
- [kernel_route.py:81-85](file://api/routes/kernel_route.py#L81-L85)

## Dependency Analysis
Key dependencies and relationships:
- API routes depend on shared engine utilities for amplitude computation and license checks
- Compute jobs rely on PostgreSQL models and async repository for persistence
- Kernel orchestration depends on centralized engine types and routing thresholds
- License validation middleware is registered early in the middleware chain to protect quantum endpoints

```mermaid
graph LR
OPT["optimize.py"] --> SHARED["_engine_shared.py"]
CMP["compute.py"] --> SHARED
CMP --> REPO["async_repo.py"]
CMP --> MODELS["models.py"]
KRN["kernel_route.py"] --> ERT["engine_router.py"]
KRN --> TYP["kernel/types.py"]
GATEWAY["gateway.py"] --> OPT
GATEWAY --> CMP
GATEWAY --> KRN
GATEWAY --> WS["websocket.py"]
GATEWAY --> LIC["license_checker.py"]
```

**Diagram sources**
- [optimize.py:22](file://api/routes/optimize.py#L22)
- [compute.py:29-37](file://api/routes/compute.py#L29-L37)
- [kernel_route.py:79-89](file://api/routes/kernel_route.py#L79-L89)
- [engine_router.py:21-26](file://kernel/engine_router.py#L21-L26)
- [types.py:32-36](file://kernel/types.py#L32-L36)
- [gateway.py:333-390](file://api/gateway.py#L333-L390)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

**Section sources**
- [optimize.py:22](file://api/routes/optimize.py#L22)
- [compute.py:29-37](file://api/routes/compute.py#L29-L37)
- [kernel_route.py:79-89](file://api/routes/kernel_route.py#L79-L89)
- [engine_router.py:21-26](file://kernel/engine_router.py#L21-L26)
- [types.py:32-36](file://kernel/types.py#L32-L36)
- [gateway.py:333-390](file://api/gateway.py#L333-L390)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

## Performance Considerations
- Engine selection thresholds:
  - Rust Native: up to 1,023 qubits (maximum performance)
  - WASM Log-Scalar: up to 5 billion qubits (logarithmic representation)
  - WASM Unlimited: beyond 5 billion qubits (sovereign architecture)
- Deterministic O(1) complexity with 100% variance elimination for benchmark runs
- Throughput targets:
  - Rust Native: ~271M ops/sec
  - WASM engines: ~2.2M ops/sec
- Recommendations:
  - Prefer balanced performance priority for typical workloads
  - Use accuracy priority for qubit counts > 53 to bypass IEEE 754 precision limits
  - Leverage WebSocket streaming for long-running computations

**Section sources**
- [types.py:90-107](file://kernel/types.py#L90-L107)
- [engine_router.py:54-57](file://kernel/engine_router.py#L54-L57)
- [compute.py:585-643](file://api/routes/compute.py#L585-L643)

## Troubleshooting Guide
- 400 Bad Request:
  - Verify engine type is one of "logistics", "finance", "general"
  - Ensure qubit_count is within accepted range
  - Validate locations coordinates are finite numbers
- 401 Unauthorized:
  - Provide X-License-Key header
  - Ensure JWT token is valid and not expired
- 403 Forbidden:
  - Upgrade license tier or reduce qubit_count
- 429 Too Many Requests:
  - Respect rate limits for license validation and WebSocket
- 500 Internal Server Error:
  - Inspect server logs for full traceback
  - Retry after brief delay
- 503 Service Unavailable:
  - Circuit breaker may be open due to repeated engine failures
  - Wait for cooldown period or switch to a different engine tier

**Section sources**
- [optimize.py:152-151](file://api/routes/optimize.py#L152-L151)
- [optimize.py:227-238](file://api/routes/optimize.py#L227-L238)
- [license_checker.py:160-228](file://api/middleware/license_checker.py#L160-L228)
- [websocket.py:134-143](file://api/websocket.py#L134-L143)
- [gateway.py:282-307](file://api/gateway.py#L282-L307)

## Conclusion
The A.B.S.O.L.U.T.E. optimization API provides robust, production-grade endpoints for submitting optimization problems, managing compute jobs, and streaming real-time results. With strict license enforcement, intelligent engine routing, and comprehensive error handling, it supports scalable quantum-inspired computations across diverse domains.

## Appendices

### API Reference Summary
- POST /api/v1/optimize
  - Request: engine, qubit_count, locations, constraints
  - Response: status, engine, qubit_count, result, computation_time, confidence
- GET /api/v1/optimize/engines
  - Response: engines with name, description, max_qubits
- POST /api/v1/compute/jobs
  - Request: problem_type, qubit_count, algorithm_params, performance_priority, target
  - Response: job_id, status, engine_used, qubit_count, estimated_time_ms, created_at
- GET /api/v1/compute/jobs
  - Query: limit, offset, status_filter
  - Response: array of JobStatus
- GET /api/v1/compute/jobs/{job_id}
  - Response: JobStatus
- POST /api/v1/compute/jobs/{job_id}/cancel
  - Response: { message, job_id, status }
- GET /api/v1/compute/engines/status
  - Response: array of EngineStatus
- POST /api/v1/compute/benchmark
  - Request: qubit_count, iterations
  - Response: engine_used, qubit_count, iterations, total_time_ms, ops_per_sec, variance, deterministic
- POST /api/v1/kernel/compute
  - Request: qubits, targets, performance_priority
  - Response: success, engine_used, qubits_processed, execution_time_ms, ops_per_sec, results, metadata, error
- GET /api/v1/kernel/status
  - Response: KERNEL status report
- WebSocket /ws/stream
  - Messages: computation_start, computation_progress, computation_complete, computation_error, ping, pong, heartbeat

**Section sources**
- [optimize.py:92-263](file://api/routes/optimize.py#L92-L263)
- [compute.py:229-643](file://api/routes/compute.py#L229-L643)
- [kernel_route.py:57-142](file://api/routes/kernel_route.py#L57-L142)
- [websocket.py:476-564](file://api/websocket.py#L476-L564)