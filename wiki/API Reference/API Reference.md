# API Reference

<cite>
**Referenced Files in This Document**
- [api/gateway.py](file://api/gateway.py)
- [api/websocket.py](file://api/websocket.py)
- [api/routes/optimize.py](file://api/routes/optimize.py)
- [api/routes/auth.py](file://api/routes/auth.py)
- [api/routes/batch.py](file://api/routes/batch.py)
- [api/routes/compute.py](file://api/routes/compute.py)
- [api/routes/logistics.py](file://api/routes/logistics.py)
- [api/routes/finance.py](file://api/routes/finance.py)
- [api/middleware/jwt_auth.py](file://api/middleware/jwt_auth.py)
- [api/middleware/license_checker.py](file://api/middleware/license_checker.py)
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
This document provides a comprehensive API reference for the A.B.S.O.L.U.T.E. platform. It covers all RESTful endpoints, including optimization, industry-specific APIs (logistics, finance, defense, pharma, government, chemistry), administrative and billing endpoints, license management, batch processing, authentication, and benchmark services. It also documents WebSocket endpoints for real-time communication and streaming updates, along with security considerations (JWT authentication, rate limiting, CSRF protection, license validation), and practical guidance for client implementation and performance optimization.

## Project Structure
The API is implemented as a FastAPI application with modular routing and middleware layers. The gateway initializes the system, registers routes, and applies security and performance middleware. Industry-specific modules are organized under dedicated route files, while shared engine orchestration and licensing are handled centrally.

```mermaid
graph TB
GW["Gateway (FastAPI)"]
MW1["Security Headers"]
MW2["Performance Monitoring"]
MW3["CSRF Protection"]
MW4["Rate Limiter"]
MW5["Piracy Detector"]
MW6["License Validator"]
MW7["Metrics Middleware"]
R_OPT["Routes: optimize"]
R_BATCH["Routes: batch"]
R_COMP["Routes: compute"]
R_LOG["Routes: logistics"]
R_FIN["Routes: finance"]
R_AUTH["Routes: auth"]
R_LIC["Routes: license"]
R_SUB["Routes: subscriptions"]
R_ADMIN["Routes: admin"]
R_BENCH["Routes: benchmark"]
R_TELE["Routes: telemetry"]
WS["WebSocket: /ws/stream"]
GW --> MW1
GW --> MW2
GW --> MW3
GW --> MW4
GW --> MW5
GW --> MW6
GW --> MW7
GW --> R_OPT
GW --> R_BATCH
GW --> R_COMP
GW --> R_LOG
GW --> R_FIN
GW --> R_AUTH
GW --> R_LIC
GW --> R_SUB
GW --> R_ADMIN
GW --> R_BENCH
GW --> R_TELE
GW --> WS
```

**Diagram sources**
- [api/gateway.py:332-390](file://api/gateway.py#L332-L390)
- [api/gateway.py:250-278](file://api/gateway.py#L250-L278)

**Section sources**
- [api/gateway.py:163-576](file://api/gateway.py#L163-L576)

## Core Components
- FastAPI Application: Centralized configuration, CORS, middleware chain, route registration, health and metrics endpoints, and WebSocket endpoint.
- Middleware Layer: Security headers, performance monitoring, CSRF protection, rate limiting, piracy detection, license validation, and payload size enforcement.
- Route Modules: Industry-specific endpoints (logistics, finance), optimization, batch processing, compute jobs, authentication, billing, administration, license management, benchmarking, and telemetry.
- WebSocket Manager: Secure, rate-limited, and bounded real-time streaming with JWT and license authentication.

**Section sources**
- [api/gateway.py:163-576](file://api/gateway.py#L163-L576)
- [api/websocket.py:59-800](file://api/websocket.py#L59-L800)

## Architecture Overview
The gateway composes a strict middleware execution order to ensure license validation precedes rate limiting and CSRF checks. Routes are grouped by domain (optimization, industry verticals, compute, auth, billing, admin, license, benchmark, telemetry), and WebSocket endpoints provide real-time streaming with robust security and rate controls.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Gateway as "FastAPI Gateway"
participant LicenseMW as "License Validator"
participant PiracyMW as "Piracy Detector"
participant RateMW as "Rate Limiter"
participant CSRFMW as "CSRF Protection"
participant MetricsMW as "Metrics Middleware"
participant Route as "Endpoint Handler"
Client->>Gateway : HTTP Request
Gateway->>LicenseMW : Validate license (X-License-Key)
LicenseMW-->>Gateway : request.state.license
Gateway->>PiracyMW : License-aware checks
PiracyMW-->>Gateway : OK
Gateway->>RateMW : Tier-based rate limits
RateMW-->>Gateway : OK
Gateway->>CSRFMW : Validate CSRF token for browser
CSRFMW-->>Gateway : OK
Gateway->>MetricsMW : Instrumentation
MetricsMW-->>Gateway : OK
Gateway->>Route : Invoke endpoint
Route-->>Gateway : Response
Gateway-->>Client : HTTP Response
```

**Diagram sources**
- [api/gateway.py:222-278](file://api/gateway.py#L222-L278)
- [api/middleware/license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

## Detailed Component Analysis

### Authentication and Authorization
- Purpose: JWT-based authentication with refresh tokens, password hashing, and token revocation.
- Endpoints:
  - POST /api/v1/auth/login: Issues access and refresh tokens via httpOnly cookies; returns CSRF token in body.
  - POST /api/v1/auth/refresh: Rotates access token using refresh token; updates cookies and CSRF token.
  - POST /api/v1/auth/logout: Revokes current access token and clears cookies; may return 503 if revocation store unavailable.
  - POST /api/v1/auth/register: Registers new user with rate limiting and strong password policy.
  - GET /api/v1/auth/me: Retrieves current user profile.
  - PUT /api/v1/auth/me: Updates profile.
  - POST /api/v1/auth/change-password: Changes password with atomic DB and cache updates.
- Security:
  - JWT tokens are stored in httpOnly cookies to mitigate XSS.
  - CSRF tokens are required for browser-originated requests.
  - Rate limiting protects against brute force.
  - Password hashing uses SHA3-512 + bcrypt hybrid.
  - Token revocation is persisted via Redis with in-memory fallback.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Auth as "Auth Routes"
participant JWT as "JWTAuthManager"
participant Cookies as "HttpOnly Cookies"
participant CSRF as "CSRF Store"
Client->>Auth : POST /api/v1/auth/login
Auth->>JWT : Verify credentials
JWT-->>Auth : User roles and claims
Auth->>Cookies : Set access_token, refresh_token
Auth->>CSRF : Store CSRF token
Auth-->>Client : {csrf_token}
Client->>Auth : POST /api/v1/auth/refresh
Auth->>JWT : Refresh access token
JWT-->>Auth : New access token
Auth->>Cookies : Update access_token
Auth-->>Client : {csrf_token}
Client->>Auth : POST /api/v1/auth/logout
Auth->>JWT : Revoke token
JWT-->>Auth : Revocation status
Auth->>Cookies : Delete tokens
Auth-->>Client : {revoked, message}
```

**Diagram sources**
- [api/routes/auth.py:274-537](file://api/routes/auth.py#L274-L537)
- [api/middleware/jwt_auth.py:647-712](file://api/middleware/jwt_auth.py#L647-L712)

**Section sources**
- [api/routes/auth.py:274-537](file://api/routes/auth.py#L274-L537)
- [api/middleware/jwt_auth.py:647-712](file://api/middleware/jwt_auth.py#L647-L712)

### Optimization Endpoints
- Purpose: Run optimization using O(1) quantum amplitude amplification across logistics, finance, and general domains.
- Endpoints:
  - POST /api/v1/optimize: Executes optimization with license tier enforcement and qubit validation.
  - GET /api/v1/optimize/engines: Lists available engines and max qubits.
- Request/Response Models:
  - OptimizeRequest: engine, qubit_count, optional locations/constraints.
  - OptimizeResponse: status, engine, qubit_count, result, computation_time, confidence.
- Security:
  - License validation via middleware; tier-based qubit limits enforced.

```mermaid
flowchart TD
Start(["POST /api/v1/optimize"]) --> Validate["Validate license and tier limits"]
Validate --> Engine["Select engine and run amplitude"]
Engine --> Enrich["Enrich result by engine type"]
Enrich --> Return["Return OptimizeResponse"]
Validate --> |Fail| Error["Raise HTTPException"]
```

**Diagram sources**
- [api/routes/optimize.py:92-238](file://api/routes/optimize.py#L92-L238)

**Section sources**
- [api/routes/optimize.py:92-263](file://api/routes/optimize.py#L92-L263)

### Batch Processing
- Purpose: High-throughput batch optimization with parallel execution and progress tracking.
- Endpoints:
  - POST /api/v1/batch: Processes multiple optimization items in parallel or sequentially.
- Request/Response Models:
  - BatchRequest: items (up to 10,000), parallel flag.
  - BatchResult: index, status, result, computation_time.
  - BatchResponse: status, total_items, successful, failed, results[], total_time, avg_time_per_item.
- Security:
  - License validation and tier enforcement per item.

```mermaid
flowchart TD
Start(["POST /api/v1/batch"]) --> Validate["Validate batch size and license"]
Validate --> Loop{"Parallel?"}
Loop --> |Yes| Gather["Gather tasks with semaphore"]
Loop --> |No| ForEach["Iterate items sequentially"]
Gather --> Exec["Execute items concurrently"]
ForEach --> Exec
Exec --> Aggregate["Aggregate results and timings"]
Aggregate --> Return["Return BatchResponse"]
Validate --> |Fail| Error["Raise HTTPException"]
```

**Diagram sources**
- [api/routes/batch.py:104-224](file://api/routes/batch.py#L104-L224)

**Section sources**
- [api/routes/batch.py:104-268](file://api/routes/batch.py#L104-L268)

### Compute Jobs and Benchmarks
- Purpose: Manage asynchronous computation jobs, engine status, and performance benchmarks.
- Endpoints:
  - POST /api/v1/compute/jobs: Create a job with problem_type, qubit_count, params, priority, target.
  - GET /api/v1/compute/jobs: List user’s jobs with filters and pagination.
  - GET /api/v1/compute/jobs/{job_id}: Retrieve job details.
  - POST /api/v1/compute/jobs/{job_id}/cancel: Cancel queued/running jobs.
  - GET /api/v1/compute/engines/status: Engine availability and performance.
  - POST /api/v1/compute/benchmark: Run performance benchmark with variance and determinism.
- Request/Response Models:
  - JobRequest/JobResponse, JobStatus, EngineStatus, BenchmarkRequest/BenchmarkResponse.
- Security:
  - License checks and engine routing with capability validation.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Compute as "Compute Routes"
participant Engine as "EngineRouter"
participant Repo as "AsyncComputeRepository"
participant DB as "PostgreSQL"
Client->>Compute : POST /api/v1/compute/jobs
Compute->>Compute : _check_license()
Compute->>Engine : select_engine(qubits, priority)
Engine-->>Compute : engine selection
Compute->>Repo : create_job(...)
Repo->>DB : INSERT job
Compute->>Compute : run amplitude computation
Compute->>Repo : update_job_status(completed)
Repo->>DB : UPDATE job
Compute-->>Client : JobResponse
```

**Diagram sources**
- [api/routes/compute.py:229-397](file://api/routes/compute.py#L229-L397)

**Section sources**
- [api/routes/compute.py:229-643](file://api/routes/compute.py#L229-L643)

### Industry-Specific APIs

#### Logistics
- Endpoints:
  - POST /api/v1/logistics/route: VRP/TSP route optimization with quantum amplitude.
  - POST /api/v1/logistics/fleet: Predictive maintenance and fleet health.
  - POST /api/v1/logistics/forecast: Demand forecasting with seasonality.
  - GET /api/v1/logistics/capabilities: Module capabilities and engine/license tiers.
- Security:
  - License validation and qubit estimation per workload.

**Section sources**
- [api/routes/logistics.py:117-419](file://api/routes/logistics.py#L117-L419)

#### Finance
- Endpoints:
  - POST /api/v1/finance/fraud: Real-time fraud detection via quantum anomaly scoring.
  - POST /api/v1/finance/portfolio: Portfolio optimization with Sharpe-like ranking.
  - POST /api/v1/finance/risk: VaR, CVaR, concentration risk assessment.
  - GET /api/v1/finance/capabilities: Module capabilities and improvements.
- Security:
  - License validation and qubit scaling with feature vectors.

**Section sources**
- [api/routes/finance.py:79-515](file://api/routes/finance.py#L79-L515)

### License Management
- Purpose: Enforce license validation against blockchain registry or local SQLite, with caching and brute-force protection.
- Middleware:
  - LicenseValidator: Validates X-License-Key, caches results, blocks abusive IPs, and injects request.state.license.
- Endpoints:
  - GET /api/v1/license/hardware-change: Reset server IP binding (admin).
  - POST /api/v1/license/suspend: Suspend license (admin).
  - POST /api/v1/license/reinstate: Reinstate license (admin).
- Notes:
  - License validation is mandatory for quantum endpoints unless explicitly allowed in development/test modes.

**Section sources**
- [api/middleware/license_checker.py:73-547](file://api/middleware/license_checker.py#L73-L547)

### Administrative and Billing APIs
- Admin:
  - Endpoints for user management, job monitoring, and system settings are exposed under /api/v1/admin.
- Billing/Subscriptions:
  - Endpoints for subscription plans, invoices, and billing events are under /api/v1/subscriptions.

**Section sources**
- [api/gateway.py:378-383](file://api/gateway.py#L378-L383)

### Benchmark Services
- Endpoints:
  - GET /api/v1/benchmark/specs: Static system specs.
  - GET /api/v1/benchmark/quick: Quick performance check.
  - POST /api/v1/compute/benchmark: Detailed benchmark with variance and determinism.
- Notes:
  - Benchmarks demonstrate O(1) determinism and ops/sec metrics.

**Section sources**
- [api/routes/compute.py:585-643](file://api/routes/compute.py#L585-L643)

### Telemetry
- Endpoints:
  - /api/v1/sdk/telemetry: SDK telemetry ingestion (managed via separate routes module).

**Section sources**
- [api/gateway.py:388-389](file://api/gateway.py#L388-L389)

### WebSocket Endpoints
- Endpoint: GET /ws/stream
- Authentication:
  - Requires JWT token via Authorization header (preferred) or query parameter token (deprecated).
  - Origin header validation to prevent CSRF.
  - JWT + License authentication enforced before accept.
- Security Controls:
  - Connection and message rate limits, bounded connection pools, message size limits, type whitelisting, XSS sanitization, and credential hashing in metadata.
- Streaming:
  - Supports computation progress and live updates; rate-limit error sent directly to client.

```mermaid
sequenceDiagram
participant Client as "Client"
participant WS as "WebSocket Endpoint"
participant JWT as "JWTAuthManager"
participant WM as "WebSocketManager"
Client->>WS : Connect /ws/stream?client_id=...
WS->>WS : Validate Origin header
WS->>JWT : verify_token(Authorization or token)
JWT-->>WS : Verified payload
WS->>WM : connect(websocket, client_id, jwt_token, license_key)
WM-->>Client : Accepted
loop While connected
Client->>WS : Text message
WS->>WM : receive_message(client_id)
WM-->>Client : send_message({type : computation_*})
end
WS->>WM : disconnect(client_id)
```

**Diagram sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)
- [api/websocket.py:344-524](file://api/websocket.py#L344-L524)

**Section sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)
- [api/websocket.py:59-800](file://api/websocket.py#L59-L800)

## Dependency Analysis
- Gateway depends on route modules and middleware for security and performance.
- Routes depend on shared engine orchestration and license validation.
- WebSocket manager depends on JWT and license validators and uses bounded collections for safety.

```mermaid
graph TB
GW["api/gateway.py"]
MW_LIC["api/middleware/license_checker.py"]
MW_JWT["api/middleware/jwt_auth.py"]
WS["api/websocket.py"]
RO_OPT["api/routes/optimize.py"]
RO_BATCH["api/routes/batch.py"]
RO_COMP["api/routes/compute.py"]
RO_LOG["api/routes/logistics.py"]
RO_FIN["api/routes/finance.py"]
RO_AUTH["api/routes/auth.py"]
GW --> MW_LIC
GW --> MW_JWT
GW --> WS
GW --> RO_OPT
GW --> RO_BATCH
GW --> RO_COMP
GW --> RO_LOG
GW --> RO_FIN
GW --> RO_AUTH
```

**Diagram sources**
- [api/gateway.py:13-39](file://api/gateway.py#L13-L39)

**Section sources**
- [api/gateway.py:13-39](file://api/gateway.py#L13-L39)

## Performance Considerations
- Response Targets: Sub-500 ms response time, 100 req/sec typical.
- Payload Protection: Requests exceeding 10 MB are rejected to prevent DoS.
- Engine Selection: Centralized routing chooses optimal engine (Rust/WASM) with caching and circuit-breaker protections.
- Batch Processing: Parallel execution with semaphore limits to avoid event-loop starvation.
- WebSocket: Bounded connection pools, rate limiting, and message size validation to prevent resource exhaustion.
- Metrics: Prometheus metrics endpoint and performance metrics endpoint for dashboards.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- 401 Unauthorized:
  - Missing or invalid X-License-Key for quantum endpoints.
  - Missing or invalid Authorization header or access_token cookie for protected endpoints.
- 403 Forbidden:
  - License invalid/expired or tier limit exceeded.
- 429 Too Many Requests:
  - Auth endpoints and license validation attempts are rate limited.
- 503 Service Unavailable:
  - License validation disabled in production; allowlisted safe endpoints only.
- WebSocket Errors:
  - Policy violations (connection/message limits), invalid client_id, or invalid token lead to closure with specific codes.

**Section sources**
- [api/middleware/license_checker.py:142-228](file://api/middleware/license_checker.py#L142-L228)
- [api/routes/auth.py:291-398](file://api/routes/auth.py#L291-L398)
- [api/websocket.py:128-184](file://api/websocket.py#L128-L184)

## Conclusion
The A.B.S.O.L.U.T.E. API provides a secure, high-performance, and modular REST interface with specialized industry endpoints, robust authentication and license enforcement, and real-time WebSocket streaming. Clients should implement JWT-based authentication, adhere to license tier limits, and leverage batch processing and benchmarks for optimal throughput and reliability.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Authentication Requirements
- JWT:
  - Access tokens in httpOnly cookies; refresh tokens for rotation.
  - CSRF tokens required for browser-originated requests.
- License:
  - `X-License-Key` header for quantum endpoints; validated via middleware and cached.
- Engine override (optional):
  - `X-AQOE-Engine-Mode` header for per-request engine selection.
  - Accepted values: `rust_native`, `wasm`, `python`, `auto` (and short aliases: `rust`, `max_speed`, `balanced`, `max_precision`).
  - Takes highest priority in the override chain: header > saved pref > tier default > Poincaré routing.
  - Value `auto` forces Poincaré routing even for Enterprise/Unlimited tier clients.
  - Unrecognised values are silently ignored — normal resolution proceeds.

**Section sources**
- [api/routes/auth.py:274-537](file://api/routes/auth.py#L274-L537)
- [api/middleware/license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

### Rate Limiting and Security Headers
- Rate limiting: Tier-aware for quantum endpoints; brute-force protection for license validation; auth endpoints rate limited.
- Security headers: Applied globally to mitigate common web vulnerabilities.
- CSRF protection: Origin validation and CSRF token enforcement for browser flows.

**Section sources**
- [api/gateway.py:250-278](file://api/gateway.py#L250-L278)
- [api/middleware/license_checker.py:245-286](file://api/middleware/license_checker.py#L245-L286)
- [api/routes/auth.py:37-89](file://api/routes/auth.py#L37-L89)

### Client Implementation Guidelines
- Use Authorization: Bearer <token> or httpOnly cookies for JWT.
- Include `X-License-Key` for quantum endpoints.
- To force a specific engine, add `X-AQOE-Engine-Mode: rust_native` (or `wasm` / `python`). Omit the header to use automatic Poincaré routing.
- Enterprise/Unlimited clients receive `rust_native` automatically (Turbo Mode) when no header and no saved preference are set.
- When `rust_native` is forced but N > 1,023, the server transparently falls back to WASM SIMD128 — check `engine_label` in the response to detect this.
- For batch workloads, split large batches to stay under 10,000 items.
- For real-time updates, connect via WebSocket with JWT and license keys.
- VS Code extension users: install v3.1.0, click the status bar to open the engine picker, or set `absolute.engineMode` in VS Code settings — the header is injected automatically.

**Section sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)
- [api/routes/batch.py:48-51](file://api/routes/batch.py#L48-L51)