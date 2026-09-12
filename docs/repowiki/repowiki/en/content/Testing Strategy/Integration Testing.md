# Integration Testing

<cite>
**Referenced Files in This Document**
- [conftest.py](file://tests/integration/conftest.py)
- [test_endpoints.py](file://tests/integration/test_endpoints.py)
- [test_admin_integration.py](file://tests/integration/test_admin_integration.py)
- [test_user_activation_flow.py](file://tests/integration/test_user_activation_flow.py)
- [test_websocket.py](file://tests/integration/test_websocket.py)
- [gateway.py](file://api/gateway.py)
- [websocket.py](file://api/websocket.py)
- [database.py](file://api/db/database.py)
- [license_checker.py](file://api/middleware/license_checker.py)
- [engine_router.py](file://kernel/engine_router.py)
- [session_manager.py](file://kernel/session_manager.py)
- [license_orchestrator.py](file://kernel/license_orchestrator.py)
- [main.py](file://license_server/main.py)
- [test_phase3_verification.py](file://tests/integration/test_phase3_verification.py)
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
This document describes the integration testing approach for the A.B.S.O.L.U.T.E. platform. It focuses on validating complete request-response flows across the API gateway, kernel orchestrator, engine routing, and business logic modules. It also covers database interaction testing, session management validation, license validation integration, WebSocket real-time streaming, admin panel functionality, and user activation workflows. The guide includes environment setup, test data preparation, cleanup procedures, execution strategies, parallel testing approaches, and dependency management.

## Project Structure
The integration tests reside under the tests/integration directory and exercise the FastAPI application created by the API gateway. They validate:
- API endpoint behavior and middleware interactions
- Admin workflows and role enforcement
- WebSocket connection lifecycle and message flow
- Database session management and transaction rollback
- License validation integration and caching
- Kernel orchestration and engine routing decisions

```mermaid
graph TB
subgraph "Integration Tests"
T1["test_endpoints.py"]
T2["test_admin_integration.py"]
T3["test_user_activation_flow.py"]
T4["test_websocket.py"]
T5["test_phase3_verification.py"]
CF["conftest.py"]
end
subgraph "API Layer"
GW["gateway.py"]
WS["websocket.py"]
DB["database.py"]
LC["license_checker.py"]
end
subgraph "Kernel Layer"
ER["engine_router.py"]
SM["session_manager.py"]
LO["license_orchestrator.py"]
end
subgraph "License Server"
LS["license_server/main.py"]
end
T1 --> GW
T2 --> GW
T3 --> GW
T4 --> GW
T5 --> GW
GW --> LC
GW --> DB
GW --> WS
GW --> ER
GW --> SM
ER --> LO
LC --> LS
```

**Diagram sources**
- [conftest.py:1-74](file://tests/integration/conftest.py#L1-L74)
- [test_endpoints.py:1-391](file://tests/integration/test_endpoints.py#L1-L391)
- [test_admin_integration.py:1-310](file://tests/integration/test_admin_integration.py#L1-L310)
- [test_user_activation_flow.py:1-316](file://tests/integration/test_user_activation_flow.py#L1-L316)
- [test_websocket.py:1-335](file://tests/integration/test_websocket.py#L1-L335)
- [gateway.py:1-593](file://api/gateway.py#L1-L593)
- [websocket.py:1-886](file://api/websocket.py#L1-L886)
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [engine_router.py:1-269](file://kernel/engine_router.py#L1-L269)
- [session_manager.py:1-620](file://kernel/session_manager.py#L1-L620)
- [license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [main.py:1-282](file://license_server/main.py#L1-L282)

**Section sources**
- [conftest.py:1-74](file://tests/integration/conftest.py#L1-L74)
- [test_endpoints.py:1-391](file://tests/integration/test_endpoints.py#L1-L391)
- [test_admin_integration.py:1-310](file://tests/integration/test_admin_integration.py#L1-L310)
- [test_user_activation_flow.py:1-316](file://tests/integration/test_user_activation_flow.py#L1-L316)
- [test_websocket.py:1-335](file://tests/integration/test_websocket.py#L1-L335)
- [gateway.py:1-593](file://api/gateway.py#L1-L593)

## Core Components
- API Gateway and Middleware: The gateway composes routes, registers middleware in a strict order, and exposes health, metrics, and WebSocket endpoints. It integrates license validation, CSRF protection, rate limiting, and performance monitoring.
- Kernel Orchestration: The kernel provides engine routing, session management, and license orchestration with bounded collections and security hardening.
- Database Layer: Asynchronous SQLAlchemy engine with connection pooling and session management for PostgreSQL or SQLite fallback.
- License Validation: Dual-path validation against blockchain registry with SQLite fallback and caching.
- WebSocket Streaming: Secure, rate-limited, and authenticated real-time messaging with bounded structures and message sanitization.

**Section sources**
- [gateway.py:220-278](file://api/gateway.py#L220-L278)
- [engine_router.py:44-165](file://kernel/engine_router.py#L44-L165)
- [session_manager.py:66-274](file://kernel/session_manager.py#L66-L274)
- [database.py:139-211](file://api/db/database.py#L139-L211)
- [license_checker.py:33-228](file://api/middleware/license_checker.py#L33-L228)
- [websocket.py:59-127](file://api/websocket.py#L59-L127)

## Architecture Overview
The integration tests validate end-to-end flows from HTTP/S routes through middleware, kernel orchestration, and business logic, then optionally to WebSocket streaming and database persistence.

```mermaid
sequenceDiagram
participant Client as "TestClient"
participant Gateway as "API Gateway"
participant MW as "Middleware Stack"
participant Kernel as "Kernel Orchestrator"
participant DB as "Database"
participant WS as "WebSocket"
Client->>Gateway : HTTP Request
Gateway->>MW : Apply middleware (license, CSRF, rate limiter)
MW-->>Gateway : Pass/Fail
Gateway->>Kernel : Route to business logic
Kernel->>DB : Read/Write sessions, jobs, licenses
DB-->>Kernel : Results
Kernel-->>Gateway : Response payload
Gateway-->>Client : HTTP Response
Client->>Gateway : WebSocket Upgrade
Gateway->>WS : Authenticate + connect
WS-->>Client : Streaming messages
```

**Diagram sources**
- [gateway.py:220-278](file://api/gateway.py#L220-L278)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [engine_router.py:166-187](file://kernel/engine_router.py#L166-L187)
- [session_manager.py:294-340](file://kernel/session_manager.py#L294-L340)
- [database.py:217-237](file://api/db/database.py#L217-L237)
- [websocket.py:344-421](file://api/websocket.py#L344-L421)

## Detailed Component Analysis

### API Endpoint Validation
- Health and rate limit headers: Confirms health endpoint returns 200 and rate limit reset headers are present without exposing quotas.
- Auth endpoints: Validates login, refresh, logout flows, bearer token handling, and CSRF behavior with allowed origins.
- License validation: With license validation enabled/disabled, ensures quantum endpoints return 401 without a license while auth endpoints remain accessible.
- Industry module payloads: Exercises valid/invalid payloads for industry endpoints and validates capability endpoints.

```mermaid
flowchart TD
Start(["Test Entry"]) --> Health["Call /health"]
Health --> Check200{"Status 200?"}
Check200 --> |Yes| Ratelimit["Check x-ratelimit-reset header"]
Check200 --> |No| Fail["Fail Test"]
Ratelimit --> Headers["Verify no quota leakage"]
Headers --> Auth["Auth flow: login → refresh → logout"]
Auth --> CSRF["CSRF behavior with allowed/denied origins"]
CSRF --> License["License-enabled path: quantum 401, auth 200"]
License --> Payloads["Industry payloads: valid 200/401, invalid 422"]
Payloads --> End(["Test Exit"])
```

**Diagram sources**
- [test_endpoints.py:118-391](file://tests/integration/test_endpoints.py#L118-L391)

**Section sources**
- [test_endpoints.py:118-391](file://tests/integration/test_endpoints.py#L118-L391)

### Admin Panel and User Activation Workflows
- Admin authentication and role enforcement: Ensures admin-only endpoints return 403 for non-admins and 200 when properly authenticated.
- License CRUD operations: Verifies listing and creating licenses through admin endpoints.
- User management: Lists users and fetches details; validates maintenance mode toggling.
- User activation flow: Confirms activation endpoint existence, authentication requirements, admin-only access, and audit logging presence. Includes rollback verification and security hardening checks.

```mermaid
sequenceDiagram
participant Test as "Integration Test"
participant Auth as "Auth Routes"
participant Admin as "Admin Routes"
participant DB as "Database"
Test->>Auth : Register + Login (admin)
Auth-->>Test : Bearer token
Test->>Admin : GET /admin/licenses
Admin->>DB : Query licenses
DB-->>Admin : Results
Admin-->>Test : 200/403
Test->>Admin : POST /admin/licenses/create
Admin->>DB : Insert license
DB-->>Admin : Commit/Rollback
Admin-->>Test : 200/201/400/403
Test->>Admin : POST /admin/users/{id}/activate
Admin->>DB : Update user active flag
DB-->>Admin : Commit/Rollback
Admin-->>Test : 200/401/403/404
```

**Diagram sources**
- [test_admin_integration.py:128-310](file://tests/integration/test_admin_integration.py#L128-L310)
- [test_user_activation_flow.py:139-185](file://tests/integration/test_user_activation_flow.py#L139-L185)
- [test_phase3_verification.py:105-125](file://tests/integration/test_phase3_verification.py#L105-L125)

**Section sources**
- [test_admin_integration.py:128-310](file://tests/integration/test_admin_integration.py#L128-L310)
- [test_user_activation_flow.py:139-185](file://tests/integration/test_user_activation_flow.py#L139-L185)
- [test_phase3_verification.py:105-125](file://tests/integration/test_phase3_verification.py#L105-L125)

### WebSocket Integration Testing
- Connection lifecycle: Validates JWT-required connections, rejects missing/invalid tokens, and cleans up gracefully.
- Message flow: Sends ping/pong and computation messages; verifies connection remains active.
- Concurrent connections: Opens multiple connections sequentially to validate manager behavior.
- Security: Enforces message size limits, type whitelisting, and sanitization; applies rate limiting and connection attempt limits.

```mermaid
sequenceDiagram
participant Test as "Integration Test"
participant WS as "WebSocket Endpoint"
participant Manager as "WebSocketManager"
participant Auth as "JWT/License Validator"
Test->>WS : websocket_connect(token, client_id)
WS->>Auth : verify_token()
Auth-->>WS : Valid payload
WS->>Manager : connect()
Manager-->>WS : Accepted
Test->>WS : send_json({"type" : "ping"})
WS-->>Test : echo/ack
Test->>WS : send_json({"type" : "computation_start", ...})
WS-->>Test : ok
Test->>WS : close()
Manager-->>WS : disconnect(client_id)
```

**Diagram sources**
- [test_websocket.py:126-335](file://tests/integration/test_websocket.py#L126-L335)
- [gateway.py:475-564](file://api/gateway.py#L475-L564)
- [websocket.py:344-421](file://api/websocket.py#L344-L421)

**Section sources**
- [test_websocket.py:126-335](file://tests/integration/test_websocket.py#L126-L335)
- [gateway.py:475-564](file://api/gateway.py#L475-L564)
- [websocket.py:59-127](file://api/websocket.py#L59-L127)

### Database Interaction Testing and Transactions
- Session management: Creates, updates, and closes sessions; enforces license-based limits and bounded memory structures.
- Transaction rollback: Confirms admin license creation uses try/except with rollback on failures.
- Connection pooling: Validates async engine configuration and pool status retrieval.

```mermaid
flowchart TD
S(["Start Test"]) --> Create["Create Session"]
Create --> Update["Update Computation Stats"]
Update --> Close["Close Session"]
Close --> Limits{"Per-license limits?"}
Limits --> |Exceeded| Error["Raise RuntimeError"]
Limits --> |OK| Done["Commit"]
S --> Txn["Admin License Create"]
Txn --> Try["Try Block"]
Try --> Commit["Commit"]
Try --> |Exception| Rollback["Rollback"]
Rollback --> Done
```

**Diagram sources**
- [session_manager.py:177-274](file://kernel/session_manager.py#L177-L274)
- [session_manager.py:294-340](file://kernel/session_manager.py#L294-L340)
- [test_phase3_verification.py:105-125](file://tests/integration/test_phase3_verification.py#L105-L125)
- [database.py:217-237](file://api/db/database.py#L217-L237)

**Section sources**
- [session_manager.py:177-274](file://kernel/session_manager.py#L177-L274)
- [session_manager.py:294-340](file://kernel/session_manager.py#L294-L340)
- [test_phase3_verification.py:105-125](file://tests/integration/test_phase3_verification.py#L105-L125)
- [database.py:217-237](file://api/db/database.py#L217-L237)

### License Validation Integration
- Middleware behavior: Validates quantum endpoints require license keys; supports cache eviction and brute-force protection; bypasses in test mode for endpoint logic validation.
- Kernel integration: LicenseOrchestrator caches validation results with TTL and enforces hardware binding; provides qubit limit checks and usage tracking.
- License server: Provides health, validation, admin, and billing endpoints; initializes database, Redis, and rate limiting.

```mermaid
sequenceDiagram
participant Client as "TestClient"
participant GW as "API Gateway"
participant LC as "LicenseValidator"
participant LS as "License Server"
Client->>GW : Request with X-License-Key
GW->>LC : __call__()
LC->>LS : Validate license (blockchain/sqlite)
LS-->>LC : {"valid","tier","source"}
LC-->>GW : request.state.license
GW-->>Client : Response (401/403/200)
```

**Diagram sources**
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [license_orchestrator.py:91-177](file://kernel/license_orchestrator.py#L91-L177)
- [main.py:218-253](file://license_server/main.py#L218-L253)

**Section sources**
- [license_checker.py:33-228](file://api/middleware/license_checker.py#L33-L228)
- [license_orchestrator.py:91-177](file://kernel/license_orchestrator.py#L91-L177)
- [main.py:218-253](file://license_server/main.py#L218-L253)

### Kernel Routing and Business Logic
- Engine routing: Selects optimal engine based on qubit count and performance priority; maintains bounded routing history and engine usage statistics.
- Session management: Tracks per-license sessions, enforces limits, and provides anomaly and health scoring.
- Multi-component scenarios: Engine selection influences compute job processing; session updates reflect job execution; notifications can leverage WebSocket streaming.

```mermaid
classDiagram
class EngineRouter {
+select_engine(qubit_count, precision_required, performance_priority)
+route(qubit_count, performance_priority)
+get_engine_info(engine)
+get_routing_history()
+get_engine_stats()
+clear_history()
}
class SessionManager {
+create_session(license_key, license_tier, ip_address, user_agent)
+get_session(session_id)
+update_computation_stats(session_id, computation)
+close_session(session_id)
+cleanup_expired_sessions()
+get_active_session_count()
+get_session_stats(session_id)
+get_all_sessions_summary()
+should_cleanup()
+update_session_health(session_id)
+get_active_sessions_by_license(license_key)
}
EngineRouter --> SessionManager : "used by compute flows"
```

**Diagram sources**
- [engine_router.py:44-165](file://kernel/engine_router.py#L44-L165)
- [session_manager.py:66-274](file://kernel/session_manager.py#L66-L274)

**Section sources**
- [engine_router.py:44-165](file://kernel/engine_router.py#L44-L165)
- [session_manager.py:66-274](file://kernel/session_manager.py#L66-L274)

### Conceptual Overview
The integration tests simulate complete user journeys and administrative workflows, ensuring that:
- Requests traverse middleware in the correct order
- Kernel routing selects appropriate engines
- Sessions are created, tracked, and cleaned up
- License validation integrates with both blockchain and local databases
- WebSocket streams real-time updates securely
- Database transactions roll back on errors

```mermaid
flowchart TD
UJ["User Journey"] --> Auth["Authenticate"]
Auth --> Compute["Compute Request"]
Compute --> Route["Engine Routing"]
Route --> Exec["Execute Job"]
Exec --> Session["Update Session Stats"]
Session --> Notify["WebSocket Notifications"]
Notify --> Result["Return Result"]
Admin["Admin Workflow"] --> Lic["License CRUD"]
Lic --> Audit["Audit Logging"]
```

[No sources needed since this diagram shows conceptual workflow, not actual code structure]

[No sources needed since this section doesn't analyze specific files]

## Dependency Analysis
- Middleware registration order is critical: license_validator must run before CSRF and rate limiter to populate request.state.license.
- WebSocket authentication depends on JWT and license validation; connection attempts are rate-limited.
- Database sessions use async context managers with automatic commit/rollback.
- License validation caches results and supports offline fallback.

```mermaid
graph LR
LC["license_checker.py"] --> GW["gateway.py"]
WS["websocket.py"] --> GW
DB["database.py"] --> GW
ER["engine_router.py"] --> GW
SM["session_manager.py"] --> GW
LO["license_orchestrator.py"] --> ER
LS["license_server/main.py"] --> LC
```

**Diagram sources**
- [gateway.py:220-278](file://api/gateway.py#L220-L278)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [websocket.py:344-421](file://api/websocket.py#L344-L421)
- [database.py:217-237](file://api/db/database.py#L217-L237)
- [engine_router.py:166-187](file://kernel/engine_router.py#L166-L187)
- [session_manager.py:294-340](file://kernel/session_manager.py#L294-L340)
- [license_orchestrator.py:244-298](file://kernel/license_orchestrator.py#L244-L298)
- [main.py:218-253](file://license_server/main.py#L218-L253)

**Section sources**
- [gateway.py:220-278](file://api/gateway.py#L220-L278)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [websocket.py:344-421](file://api/websocket.py#L344-L421)
- [database.py:217-237](file://api/db/database.py#L217-L237)
- [engine_router.py:166-187](file://kernel/engine_router.py#L166-L187)
- [session_manager.py:294-340](file://kernel/session_manager.py#L294-L340)
- [license_orchestrator.py:244-298](file://kernel/license_orchestrator.py#L244-L298)
- [main.py:218-253](file://license_server/main.py#L218-L253)

## Performance Considerations
- Connection pooling: PostgreSQL engine uses increased pool_size and max_overflow to handle load testing scenarios.
- Rate limiting: Middleware and WebSocket managers enforce sliding-window rate limits; test mode disables rate limiting for integration runs.
- Memory safety: Bounded collections (BoundedDict, BoundedList) prevent memory exhaustion in routing history, session tracking, and license caches.
- Monitoring: Prometheus metrics and performance endpoints provide runtime insights.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- 429 Too Many Requests: Ensure rate limiter is reset between tests and that test mode disables production limits.
- License validation failures: Confirm ENABLE_LICENSE_VALIDATION and TEST_MODE environment flags; verify license server health.
- WebSocket authentication errors: Ensure Bearer token is provided via Authorization header or query param; verify allowed origins.
- Database connection errors: Validate DATABASE_URL and pool settings; confirm PostgreSQL availability or SQLite fallback.
- Session limit exceeded: Review license tier limits and active session counts.

**Section sources**
- [conftest.py:14-73](file://tests/integration/conftest.py#L14-L73)
- [test_endpoints.py:80-99](file://tests/integration/test_endpoints.py#L80-L99)
- [license_checker.py:91-151](file://api/middleware/license_checker.py#L91-L151)
- [websocket.py:370-381](file://api/websocket.py#L370-L381)
- [database.py:257-271](file://api/db/database.py#L257-L271)
- [session_manager.py:206-236](file://kernel/session_manager.py#L206-L236)

## Conclusion
The integration tests comprehensively validate the A.B.S.O.L.U.T.E. platform’s end-to-end flows, including API endpoints, kernel orchestration, license validation, database transactions, and WebSocket streaming. By leveraging FastAPI TestClient, environment-driven middleware behavior, and bounded kernel components, the suite ensures correctness, security, and performance across multi-component scenarios.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Testing Environment Setup
- Set TEST_MODE=true to disable production rate limits and license validation for tests.
- Configure ALLOWED_ORIGINS for CSRF validation and WebSocket origin checks.
- Ensure database connectivity (PostgreSQL or SQLite) and license server availability for full validation.

**Section sources**
- [conftest.py:14-25](file://tests/integration/conftest.py#L14-L25)
- [gateway.py:182-221](file://api/gateway.py#L182-L221)

### Test Data Preparation and Cleanup
- Fixture-based registration of test users for auth flows.
- Rate limiter resets via autouse fixtures to avoid 429 responses.
- WebSocket connection attempts are tracked and cleared between tests.

**Section sources**
- [test_endpoints.py:49-78](file://tests/integration/test_endpoints.py#L49-L78)
- [test_websocket.py:48-75](file://tests/integration/test_websocket.py#L48-L75)
- [conftest.py:27-73](file://tests/integration/conftest.py#L27-L73)

### Execution Strategies and Parallel Testing
- Use pytest markers to categorize tests by severity and scope.
- Run tests in parallel cautiously; avoid concurrent WebSocket connections in TestClient; prefer sequential validation of concurrent behavior.
- Separate suites for endpoints, admin, user activation, and WebSocket to minimize cross-test interference.

[No sources needed since this section provides general guidance]

### Examples of Complete User Journeys
- Authentication and compute request: Register → Login → Refresh → Compute → Session update → WebSocket notifications.
- Admin license management: Admin login → List licenses → Create license → Audit logs.
- User activation: Admin login → Activate user → Audit trail → Error handling.

**Section sources**
- [test_endpoints.py:132-206](file://tests/integration/test_endpoints.py#L132-L206)
- [test_admin_integration.py:128-157](file://tests/integration/test_admin_integration.py#L128-L157)
- [test_user_activation_flow.py:139-185](file://tests/integration/test_user_activation_flow.py#L139-L185)