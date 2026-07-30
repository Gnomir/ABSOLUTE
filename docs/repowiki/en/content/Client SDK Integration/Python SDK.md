# Python SDK

<cite>
**Referenced Files in This Document**
- [pyproject.toml](file://sdk-python/pyproject.toml)
- [__init__.py](file://sdk-python/absolute_sdk/__init__.py)
- [client.py](file://sdk-python/absolute_sdk/client.py)
- [_http.py](file://sdk-python/absolute_sdk/_http.py)
- [modules.py](file://sdk-python/absolute_sdk/modules.py)
- [models.py](file://sdk-python/absolute_sdk/models.py)
- [exceptions.py](file://sdk-python/absolute_sdk/exceptions.py)
- [test_sdk.py](file://sdk-python/tests/test_sdk.py)
- [README.md](file://README.md)
- [USAGE_GUIDE.md](file://docs/for-clients/USAGE_GUIDE.md)
- [API_REFERENCE.md](file://docs/technical/API_REFERENCE.md)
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
This document provides comprehensive Python SDK documentation for the A.B.S.O.L.U.T.E. platform. It explains installation via pip, project configuration, and dependency management. It details client initialization, authentication methods (license keys and JWT), HTTP request handling, and the SDK’s modular architecture across industry domains (logistics, finance, defense, pharma, government, chemistry). It also documents method signatures, parameter validation, error handling patterns, exception types, and practical examples for optimization requests, batch processing, and async operations. Finally, it covers performance considerations, connection pooling, retry mechanisms, timeout configurations, troubleshooting, and best practices for production deployment.

## Project Structure
The Python SDK is organized as a single package with clear separation of concerns:
- Package entry and exports: absolute_sdk/__init__.py
- Client classes: absolute_sdk/client.py
- HTTP transport (sync and async): absolute_sdk/_http.py
- Industry modules: absolute_sdk/modules.py
- Data models: absolute_sdk/models.py
- Exception hierarchy: absolute_sdk/exceptions.py
- Tests: sdk-python/tests/test_sdk.py
- Packaging metadata: sdk-python/pyproject.toml

```mermaid
graph TB
subgraph "SDK Package"
A["absolute_sdk/__init__.py"]
B["absolute_sdk/client.py"]
C["absolute_sdk/_http.py"]
D["absolute_sdk/modules.py"]
E["absolute_sdk/models.py"]
F["absolute_sdk/exceptions.py"]
G["tests/test_sdk.py"]
end
A --> B
A --> E
A --> F
B --> C
B --> D
D --> C
E --> B
F --> B
G --> B
G --> C
G --> D
G --> E
G --> F
```

**Diagram sources**
- [__init__.py:1-64](file://sdk-python/absolute_sdk/__init__.py#L1-L64)
- [client.py:1-231](file://sdk-python/absolute_sdk/client.py#L1-L231)
- [_http.py:1-187](file://sdk-python/absolute_sdk/_http.py#L1-L187)
- [modules.py:1-249](file://sdk-python/absolute_sdk/modules.py#L1-L249)
- [models.py:1-201](file://sdk-python/absolute_sdk/models.py#L1-L201)
- [exceptions.py:1-44](file://sdk-python/absolute_sdk/exceptions.py#L1-L44)
- [test_sdk.py:1-321](file://sdk-python/tests/test_sdk.py#L1-L321)

**Section sources**
- [pyproject.toml:1-43](file://sdk-python/pyproject.toml#L1-L43)
- [__init__.py:1-64](file://sdk-python/absolute_sdk/__init__.py#L1-L64)

## Core Components
- AbsoluteClient: synchronous client exposing core compute, diagnostics, and industry modules.
- AsyncAbsoluteClient: asynchronous client with optional aiohttp support and thread-pool fallback.
- SyncTransport and AsyncTransport: HTTP transport layer with license-key header injection and robust error mapping.
- Industry modules: LogisticsModule, FinanceModule, PharmaModule, GovernmentModule, DefenseModule.
- Data models: AmplitudeResult, HealthResult, BenchmarkResult, and domain-specific results.
- Exception hierarchy: AbsoluteError and subclasses for authentication, license, rate-limit, server, and connection errors.

Key behaviors:
- Authentication: license key via X-License-Key header; JWT is not required by the SDK’s transport layer.
- HTTP: sync via urllib; async via aiohttp or httpx if available, otherwise thread-pool fallback.
- Error mapping: HTTP status codes mapped to SDK exceptions with detail extraction.
- Diagnostics: health, benchmark, and metrics endpoints exposed directly on the client.

**Section sources**
- [client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)
- [_http.py:28-187](file://sdk-python/absolute_sdk/_http.py#L28-L187)
- [modules.py:27-249](file://sdk-python/absolute_sdk/modules.py#L27-L249)
- [models.py:10-201](file://sdk-python/absolute_sdk/models.py#L10-L201)
- [exceptions.py:6-44](file://sdk-python/absolute_sdk/exceptions.py#L6-L44)

## Architecture Overview
The SDK architecture separates concerns across layers:
- Client layer: exposes high-level APIs for compute, diagnostics, and modules.
- Transport layer: encapsulates HTTP communication and error handling.
- Module layer: wraps domain-specific endpoints and payloads.
- Model layer: serializes API responses into typed dataclasses.
- Exception layer: maps HTTP outcomes to SDK-specific exceptions.

```mermaid
graph TB
Client["AbsoluteClient<br/>compute(), health(), benchmark(), modules"]
AsyncClient["AsyncAbsoluteClient<br/>async compute(), health(), benchmark()"]
Transport["SyncTransport / AsyncTransport<br/>HTTP + error mapping"]
Modules["Industry Modules<br/>logistics, finance, pharma, government, defense"]
Models["Models<br/>AmplitudeResult, HealthResult, BenchmarkResult, ..."]
Exceptions["Exceptions<br/>AbsoluteError, AuthenticationError, LicenseError, RateLimitError, ServerError"]
Client --> Transport
Client --> Modules
AsyncClient --> Transport
Modules --> Transport
Transport --> Exceptions
Client --> Models
Modules --> Models
```

**Diagram sources**
- [client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)
- [_http.py:70-187](file://sdk-python/absolute_sdk/_http.py#L70-L187)
- [modules.py:27-249](file://sdk-python/absolute_sdk/modules.py#L27-L249)
- [models.py:10-201](file://sdk-python/absolute_sdk/models.py#L10-L201)
- [exceptions.py:6-44](file://sdk-python/absolute_sdk/exceptions.py#L6-L44)

## Detailed Component Analysis

### Client Initialization and Authentication
- AbsoluteClient(api_url, license_key, timeout)
  - Initializes SyncTransport with base URL, license key, and timeout.
  - Creates module sub-clients: logistics, finance, pharma, government, defense.
- AsyncAbsoluteClient(api_url, license_key, timeout)
  - Initializes AsyncTransport with base URL, license key, and timeout.
  - Provides async compute, health, benchmark, and lifecycle methods.

Authentication:
- The SDK injects X-License-Key header on all requests.
- JWT is not required by the SDK’s transport layer; however, protected endpoints may require Authorization headers in your own HTTP calls.

**Section sources**
- [client.py:42-64](file://sdk-python/absolute_sdk/client.py#L42-L64)
- [client.py:182-188](file://sdk-python/absolute_sdk/client.py#L182-L188)
- [_http.py:28-38](file://sdk-python/absolute_sdk/_http.py#L28-L38)

### HTTP Transport Layer
- SyncTransport
  - Builds headers with Content-Type, Accept, User-Agent, and optional X-License-Key.
  - Performs HTTP requests via urllib with timeout handling and explicit status mapping.
  - Raises SDK exceptions for 401, 403, 429, 5xx, and other client errors.
- AsyncTransport
  - Prefers aiohttp; falls back to thread-pool execution of SyncTransport.
  - Manages a session with configured headers and timeouts.
  - Supports graceful closing of aiohttp sessions.

```mermaid
sequenceDiagram
participant App as "Application"
participant Client as "AbsoluteClient"
participant Transport as "SyncTransport"
participant Server as "A.B.S.O.L.U.T.E. API"
App->>Client : compute(qubits, targets, performance_priority)
Client->>Transport : post("/api/v1/optimize/compute", payload)
Transport->>Transport : build headers (X-License-Key)
Transport->>Server : HTTP POST with payload
Server-->>Transport : HTTP 200 with JSON
Transport-->>Client : parsed JSON
Client-->>App : AmplitudeResult
```

**Diagram sources**
- [client.py:67-100](file://sdk-python/absolute_sdk/client.py#L67-L100)
- [_http.py:76-109](file://sdk-python/absolute_sdk/_http.py#L76-L109)

**Section sources**
- [_http.py:28-109](file://sdk-python/absolute_sdk/_http.py#L28-L109)
- [_http.py:114-187](file://sdk-python/absolute_sdk/_http.py#L114-L187)

### Error Handling and Exception Types
- AbsoluteError: base exception with status_code and detail.
- AuthenticationError: raised for HTTP 401.
- LicenseError: raised for HTTP 401/403 (invalid or quota exceeded).
- RateLimitError: raised for HTTP 429; includes retry_after hint.
- ServerError: raised for HTTP 5xx.
- ConnectionError: raised for network/connectivity issues.

Error mapping logic:
- Parses JSON detail when available; otherwise truncates raw body.
- Raises appropriate SDK exception based on HTTP status.

**Section sources**
- [exceptions.py:6-44](file://sdk-python/absolute_sdk/exceptions.py#L6-L44)
- [_http.py:41-65](file://sdk-python/absolute_sdk/_http.py#L41-L65)

### Data Models
- AmplitudeResult: core quantum amplitude computation result.
- HealthResult: server health and runtime stats.
- BenchmarkResult: per-engine benchmark metrics.
- Domain-specific results: LogisticsRouteResult, FinancePortfolioResult, PharmaScreenResult, GovernmentBudgetResult.

All models include a from_dict constructor and a raw dictionary preservation.

**Section sources**
- [models.py:10-201](file://sdk-python/absolute_sdk/models.py#L10-L201)

### Industry Modules
- LogisticsModule
  - optimize_route(nodes, vehicle_count, performance_priority)
  - optimize_fleet(vehicles, performance_priority)
  - capabilities()
- FinanceModule
  - optimize_portfolio(assets, risk_tolerance, performance_priority)
  - detect_fraud(transactions, performance_priority)
  - capabilities()
- PharmaModule
  - screen_compounds(compounds, target_protein, performance_priority)
  - fold_protein(residues, performance_priority)
  - capabilities()
- GovernmentModule
  - optimize_budget(departments, total_budget, performance_priority)
  - emergency_dispatch(units, incidents, performance_priority)
  - capabilities()
- DefenseModule
  - assess_threat(targets, performance_priority)
  - capabilities()

Each module posts to domain-specific endpoints and returns typed results.

**Section sources**
- [modules.py:27-249](file://sdk-python/absolute_sdk/modules.py#L27-L249)

### Method Signatures and Parameter Validation
- AbsoluteClient.compute(qubits, targets=None, performance_priority="balanced")
- AbsoluteClient.batch_compute(items: list[dict])
- AbsoluteClient.health(), benchmark(iterations=3, qubit_sizes=None), metrics()
- AsyncAbsoluteClient.compute(...), health(), benchmark(), close()
- Module methods follow documented parameter semantics; defaults are applied internally when omitted.

Validation behavior:
- Defaults are applied for optional parameters (e.g., targets default to [1.0]).
- No explicit runtime validation is performed in the SDK; pass-through of payloads to the API server applies.

**Section sources**
- [client.py:67-155](file://sdk-python/absolute_sdk/client.py#L67-L155)
- [client.py:190-218](file://sdk-python/absolute_sdk/client.py#L190-L218)
- [modules.py:37-72](file://sdk-python/absolute_sdk/modules.py#L37-L72)
- [modules.py:87-122](file://sdk-python/absolute_sdk/modules.py#L87-L122)
- [modules.py:136-171](file://sdk-python/absolute_sdk/modules.py#L136-L171)
- [modules.py:185-222](file://sdk-python/absolute_sdk/modules.py#L185-L222)
- [modules.py:236-245](file://sdk-python/absolute_sdk/modules.py#L236-L245)

### Practical Examples
- Basic compute and module usage are demonstrated in the package docstring and tests.
- Batch processing: use batch_compute to submit multiple items in one call.
- Async operations: initialize AsyncAbsoluteClient and await compute/health/benchmark.
- Diagnostics: call health() and benchmark() to inspect engine performance.

Example references:
- Quick start and usage patterns are shown in the package docstring and tests.
- Batch and async patterns are validated by unit tests.

**Section sources**
- [__init__.py:10-24](file://sdk-python/absolute_sdk/__init__.py#L10-L24)
- [test_sdk.py:146-177](file://sdk-python/tests/test_sdk.py#L146-L177)
- [test_sdk.py:255-305](file://sdk-python/tests/test_sdk.py#L255-L305)

## Dependency Analysis
- Packaging metadata defines zero required dependencies; optional dependencies include aiohttp for async performance.
- The SDK relies on Python standard library only (urllib, json, typing) for transport and data handling.
- Tests validate offline behavior using mocks and fixtures.

```mermaid
graph LR
PyProj["pyproject.toml<br/>optional-dependencies: async -> aiohttp"]
SDK["absolute_sdk package"]
Std["Python Standard Library<br/>urllib, json, typing"]
Tests["Unit Tests"]
PyProj --> SDK
SDK --> Std
Tests --> SDK
Tests --> Std
```

**Diagram sources**
- [pyproject.toml:27-29](file://sdk-python/pyproject.toml#L27-L29)
- [client.py:1-17](file://sdk-python/absolute_sdk/client.py#L1-L17)
- [test_sdk.py:8-26](file://sdk-python/tests/test_sdk.py#L8-L26)

**Section sources**
- [pyproject.toml:1-43](file://sdk-python/pyproject.toml#L1-L43)
- [client.py:1-17](file://sdk-python/absolute_sdk/client.py#L1-L17)
- [test_sdk.py:8-26](file://sdk-python/tests/test_sdk.py#L8-L26)

## Performance Considerations
- Engine selection: the API selects the optimal engine based on qubit count (≤1023 → Rust Native; 1024–5B → WASM Log-Scalar; >5B → WASM Unlimited).
- Batch processing: prefer batch_compute or module batch endpoints to minimize per-call overhead.
- Async I/O: install aiohttp for optimal async performance; otherwise, AsyncTransport falls back to thread-pool execution.
- Timeouts: configure client timeout to balance responsiveness and long-running computations.
- Connection reuse: AsyncTransport maintains an aiohttp session when available; close sessions to free resources.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Authentication failures (401): verify license key presence and correctness.
- License errors (403): confirm license tier allows requested qubit count and quotas.
- Rate limit exceeded (429): reduce request rate or increase allowance; observe retry-after hints.
- Server errors (5xx): retry with exponential backoff; monitor health endpoint.
- Network connectivity errors: check base URL, firewall, and DNS resolution.
- Unexpected payloads: inspect raw model attributes and raise detailed logs.

Validation and testing:
- Unit tests demonstrate error mapping and offline behavior using mocks.

**Section sources**
- [_http.py:41-65](file://sdk-python/absolute_sdk/_http.py#L41-L65)
- [test_sdk.py:255-305](file://sdk-python/tests/test_sdk.py#L255-L305)

## Conclusion
The A.B.S.O.L.U.T.E. Python SDK offers a clean, minimal interface to the platform’s quantum amplitude computation and domain-specific optimization endpoints. It emphasizes simplicity (zero required dependencies), robust error handling, and flexible async support. By leveraging batch processing, appropriate timeouts, and module-specific endpoints, developers can integrate high-performance optimization into production systems with confidence.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Installation and Setup
- Install the SDK in editable mode from the repository root:
  - pip install -e sdk-python/
- Optional async dependencies:
  - pip install absolute-sdk[async]

Environment variables and configuration:
- Configure base_url and license_key when instantiating clients.
- For async usage, ensure aiohttp is installed for optimal performance.

**Section sources**
- [pyproject.toml:27-29](file://sdk-python/pyproject.toml#L27-L29)
- [README.md:396-417](file://README.md#L396-L417)

### API Endpoints and Headers
- License key header: X-License-Key
- JWT header (when required by protected endpoints): Authorization: Bearer <token>
- Content-Type: application/json
- Accept: application/json
- User-Agent: absolute-sdk-python/1.0.0

Endpoint coverage:
- Core compute: /api/v1/optimize/compute, /api/v1/batch/compute
- Diagnostics: /health, /api/v1/benchmark, /metrics
- Industry modules: /api/v1/logistics/*, /api/v1/finance/*, /api/v1/pharma/*, /api/v1/government/*, /api/v1/defense/*

**Section sources**
- [API_REFERENCE.md:30-61](file://docs/technical/API_REFERENCE.md#L30-L61)
- [client.py:67-155](file://sdk-python/absolute_sdk/client.py#L67-L155)
- [modules.py:37-245](file://sdk-python/absolute_sdk/modules.py#L37-L245)

### Async Operations
- Initialize AsyncAbsoluteClient with api_url, license_key, and timeout.
- Use await compute(), health(), benchmark().
- Close sessions with close() or async context manager (__aenter__/__aexit__).

**Section sources**
- [client.py:169-231](file://sdk-python/absolute_sdk/client.py#L169-L231)
- [_http.py:114-187](file://sdk-python/absolute_sdk/_http.py#L114-L187)

### Batch Processing
- Use AbsoluteClient.batch_compute(items) to submit multiple amplitude requests in one call.
- Items should include qubits and optional targets/performance_priority.

**Section sources**
- [client.py:102-117](file://sdk-python/absolute_sdk/client.py#L102-L117)
- [test_sdk.py:168-177](file://sdk-python/tests/test_sdk.py#L168-L177)

### Diagnostics and Monitoring
- health(): returns HealthResult with status, uptime, engine, and feature flags.
- benchmark(): returns per-engine BenchmarkResult entries.
- metrics(): returns raw Prometheus-style metrics.

**Section sources**
- [client.py:121-155](file://sdk-python/absolute_sdk/client.py#L121-L155)
- [models.py:50-100](file://sdk-python/absolute_sdk/models.py#L50-L100)

### Production Best Practices
- Use aiohttp for async performance.
- Configure timeouts appropriate for workload.
- Implement retries with exponential backoff for transient errors.
- Monitor health and metrics endpoints regularly.
- Validate license tiers and quotas before large-scale deployments.

**Section sources**
- [README.md:635-697](file://README.md#L635-L697)
- [USAGE_GUIDE.md:794-800](file://docs/for-clients/USAGE_GUIDE.md#L794-L800)