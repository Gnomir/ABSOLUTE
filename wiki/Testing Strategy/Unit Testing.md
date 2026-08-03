# Unit Testing

<cite>
**Referenced Files in This Document**
- [pytest.ini](file://pytest.ini)
- [conftest.py](file://conftest.py)
- [tests/conftest.py](file://tests/conftest.py)
- [tests/unit/test_engine_router.py](file://tests/unit/test_engine_router.py)
- [tests/unit/test_wasm_bridge.py](file://tests/unit/test_wasm_bridge.py)
- [tests/unit/test_engine_comprehensive.py](file://tests/unit/test_engine_comprehensive.py)
- [tests/unit/test_engine_shared.py](file://tests/unit/test_engine_shared.py)
- [tests/unit/test_benchmark.py](file://tests/unit/test_benchmark.py)
- [tests/unit/test_optimize_endpoints.py](file://tests/unit/test_optimize_endpoints.py)
- [tests/unit/test_auth_endpoints.py](file://tests/unit/test_auth_endpoints.py)
- [tests/unit/test_compute_api.py](file://tests/unit/test_compute_api.py)
- [tests/audit/test_mathematical_precision.py](file://tests/audit/test_mathematical_precision.py)
- [tests/audit/test_engine_integration.py](file://tests/audit/test_engine_integration.py)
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
This document describes the unit testing methodology for the A.B.S.O.L.U.T.E. platform. It covers the pytest configuration, test organization, fixtures, mocking strategies, and targeted testing of engine components, routing logic, mathematical precision, middleware, authentication, and optimization endpoints. It also provides guidance on parameterized testing, floating-point assertions, and continuous integration practices tailored to this codebase.

## Project Structure
The unit tests are organized primarily under the tests/ directory with a dedicated tests/unit/ area. The pytest configuration restricts scanning to specific directories and registers markers and filters to keep test runs focused and reliable.

```mermaid
graph TB
A["pytest.ini<br/>testpaths, markers, warnings"] --> B["tests/"]
B --> C["unit/"]
C --> D["test_engine_router.py"]
C --> E["test_wasm_bridge.py"]
C --> F["test_engine_comprehensive.py"]
C --> G["test_engine_shared.py"]
C --> H["test_benchmark.py"]
C --> I["test_optimize_endpoints.py"]
C --> J["test_auth_endpoints.py"]
C --> K["test_compute_api.py"]
L["tests/audit/"] --> M["test_mathematical_precision.py"]
L --> N["test_engine_integration.py"]
O["conftest.py (root)"] --> P["Shared fixtures"]
Q["tests/conftest.py"] --> P
```

**Diagram sources**
- [pytest.ini:1-43](file://pytest.ini#L1-L43)
- [tests/unit/test_engine_router.py:1-259](file://tests/unit/test_engine_router.py#L1-L259)
- [tests/unit/test_wasm_bridge.py:1-178](file://tests/unit/test_wasm_bridge.py#L1-L178)
- [tests/unit/test_engine_comprehensive.py:1-648](file://tests/unit/test_engine_comprehensive.py#L1-L648)
- [tests/unit/test_engine_shared.py:1-375](file://tests/unit/test_engine_shared.py#L1-L375)
- [tests/unit/test_benchmark.py:1-262](file://tests/unit/test_benchmark.py#L1-L262)
- [tests/unit/test_optimize_endpoints.py:1-323](file://tests/unit/test_optimize_endpoints.py#L1-L323)
- [tests/unit/test_auth_endpoints.py:1-936](file://tests/unit/test_auth_endpoints.py#L1-L936)
- [tests/unit/test_compute_api.py:1-530](file://tests/unit/test_compute_api.py#L1-L530)
- [tests/audit/test_mathematical_precision.py:1-394](file://tests/audit/test_mathematical_precision.py#L1-L394)
- [tests/audit/test_engine_integration.py:1-319](file://tests/audit/test_engine_integration.py#L1-L319)
- [conftest.py:1-43](file://conftest.py#L1-L43)
- [tests/conftest.py:1-43](file://tests/conftest.py#L1-L43)

**Section sources**
- [pytest.ini:1-43](file://pytest.ini#L1-L43)
- [conftest.py:1-43](file://conftest.py#L1-L43)
- [tests/conftest.py:1-43](file://tests/conftest.py#L1-L43)

## Core Components
- Test discovery and configuration: pytest.ini defines testpaths, markers, and warnings filters to focus on unit and audit tests while suppressing known third-party deprecations.
- Shared fixtures: conftest.py adds project roots to sys.path and provides reusable fixtures for engine instances (AmplitudeEngine, WASMBridgeEngine, OmegaNativeEngine) used across tests.
- Audit-grade precision tests: tests/audit includes comprehensive mathematical precision and engine integration validations.

Key fixture highlights:
- amplitude_engine: Python AmplitudeEngine with 1000 qubits.
- wasm_bridge: WASMBridgeEngine with SIMD enabled.
- native_engine: OmegaNativeEngine with 512 qubits.

**Section sources**
- [pytest.ini:1-43](file://pytest.ini#L1-L43)
- [conftest.py:24-42](file://conftest.py#L24-L42)
- [tests/conftest.py:24-42](file://tests/conftest.py#L24-L42)

## Architecture Overview
The unit tests validate the engine routing and selection logic, WASM bridge functionality, shared engine helpers, and endpoint-level behavior. The following diagram maps major test modules to their target components.

```mermaid
graph TB
subgraph "Routing & Engines"
R1["test_engine_router.py"]
R2["test_engine_shared.py"]
R3["test_engine_comprehensive.py"]
end
subgraph "Bridge & WASM"
W1["test_wasm_bridge.py"]
end
subgraph "Endpoints"
E1["test_optimize_endpoints.py"]
E2["test_auth_endpoints.py"]
E3["test_compute_api.py"]
E4["test_benchmark.py"]
end
subgraph "Audits"
A1["test_mathematical_precision.py"]
A2["test_engine_integration.py"]
end
R1 --> R2
R2 --> W1
E1 --> R2
E2 --> R2
E3 --> R2
E4 --> R2
A1 --> R2
A2 --> R2
```

**Diagram sources**
- [tests/unit/test_engine_router.py:1-259](file://tests/unit/test_engine_router.py#L1-L259)
- [tests/unit/test_engine_shared.py:1-375](file://tests/unit/test_engine_shared.py#L1-L375)
- [tests/unit/test_engine_comprehensive.py:1-648](file://tests/unit/test_engine_comprehensive.py#L1-L648)
- [tests/unit/test_wasm_bridge.py:1-178](file://tests/unit/test_wasm_bridge.py#L1-L178)
- [tests/unit/test_optimize_endpoints.py:1-323](file://tests/unit/test_optimize_endpoints.py#L1-L323)
- [tests/unit/test_auth_endpoints.py:1-936](file://tests/unit/test_auth_endpoints.py#L1-L936)
- [tests/unit/test_compute_api.py:1-530](file://tests/unit/test_compute_api.py#L1-L530)
- [tests/unit/test_benchmark.py:1-262](file://tests/unit/test_benchmark.py#L1-L262)
- [tests/audit/test_mathematical_precision.py:1-394](file://tests/audit/test_mathematical_precision.py#L1-L394)
- [tests/audit/test_engine_integration.py:1-319](file://tests/audit/test_engine_integration.py#L1-L319)

## Detailed Component Analysis

### Engine Router Logic
This suite validates engine selection thresholds, performance priority overrides, metadata, and edge cases. It asserts routing history, engine usage stats, and distribution calculations.

```mermaid
sequenceDiagram
participant T as "Test Case"
participant R as "EngineRouter"
participant S as "Selection Result"
T->>R : select_engine(qubits, performance_priority?)
R-->>T : S (engine, ops/sec, reason)
T->>R : get_engine_info(engine)
R-->>T : info dict
T->>R : get_routing_history()/get_engine_stats()
R-->>T : history/stats
```

**Diagram sources**
- [tests/unit/test_engine_router.py:26-180](file://tests/unit/test_engine_router.py#L26-L180)

Key test areas:
- Threshold boundaries and accuracy/speed/defaults.
- Metadata completeness and history/statistics.
- Edge cases (zero/negative qubits, extreme u64).
- Alias method route() parity with select_engine().

**Section sources**
- [tests/unit/test_engine_router.py:26-255](file://tests/unit/test_engine_router.py#L26-L255)

### WASM Bridge Functionality
This suite validates WASM initialization, execution modes, chunking, limits, arena stats, and thread-safety.

```mermaid
sequenceDiagram
participant T as "Test Case"
participant B as "WASMBridgeEngine"
participant M as "WASM Module"
T->>B : __init__(use_simd?)
B->>M : load omega_core.wasm
T->>B : run(qubits, targets)
alt chunking
B->>B : split into chunks (>30K)
B->>M : process batches
end
B-->>T : (probs, xs, ys)
T->>B : get_max_qubits()/get_arena_stats()
B-->>T : limits/stats
```

**Diagram sources**
- [tests/unit/test_wasm_bridge.py:14-178](file://tests/unit/test_wasm_bridge.py#L14-L178)

Key test areas:
- Initialization with SIMD enabled/disabled.
- Execution with arrays, empty lists, single targets.
- Chunking behavior and order preservation.
- Limits and arena stats.
- Thread-safety across concurrent runs.

**Section sources**
- [tests/unit/test_wasm_bridge.py:14-178](file://tests/unit/test_wasm_bridge.py#L14-L178)

### Engine Selection and Shared Helpers
This suite validates the shared engine selection logic, circuit breaker behavior, license checks, and Python fallback.

```mermaid
flowchart TD
Start(["Call _amplitude(qubits, target)"]) --> TryRust["Try Rust engine"]
TryRust --> RustOK{"Rust available?"}
RustOK --> |Yes| RustRes["Use Rust"]
RustOK --> |No| TryWASM["Try WASM engine"]
TryWASM --> WASMOK{"WASM available?"}
WASMOK --> |Yes| WASMRes["Use WASM"]
WASMOK --> |No| PythonRes["Use Python fallback"]
RustRes --> Done(["Return (prob, x, y, label)"])
WASMRes --> Done
PythonRes --> Done
```

**Diagram sources**
- [tests/unit/test_engine_shared.py:248-331](file://tests/unit/test_engine_shared.py#L248-L331)

Key test areas:
- Circuit breaker state transitions and thread-safety.
- License tier checks and HTTP error codes.
- Python fallback correctness and labels.
- Engine capabilities and build_* helpers.

**Section sources**
- [tests/unit/test_engine_shared.py:82-154](file://tests/unit/test_engine_shared.py#L82-L154)
- [tests/unit/test_engine_shared.py:187-246](file://tests/unit/test_engine_shared.py#L187-L246)
- [tests/unit/test_engine_shared.py:248-331](file://tests/unit/test_engine_shared.py#L248-L331)

### Mathematical Precision and Engine Integration
These audit-grade tests validate Grover’s formula accuracy, determinism, IEEE 754 bypass, cross-engine consistency, and edge cases.

```mermaid
flowchart TD
A["AmplitudeEngine(qubits, precision?)"] --> B["Compute theta = asin(1/sqrt(2^N))"]
B --> C["Compute optimal iterations k"]
C --> D["Run amplification"]
D --> E{"Determinism?"}
E --> |Yes| F["Variance == 0.0"]
E --> |No| G["Fail determinism"]
F --> H["Verify IEEE 754 bypass for large qubits"]
H --> I["Cross-engine consistency"]
```

**Diagram sources**
- [tests/audit/test_mathematical_precision.py:28-105](file://tests/audit/test_mathematical_precision.py#L28-L105)
- [tests/audit/test_mathematical_precision.py:156-204](file://tests/audit/test_mathematical_precision.py#L156-L204)
- [tests/audit/test_engine_integration.py:27-97](file://tests/audit/test_engine_integration.py#L27-L97)

Key test areas:
- Grover formula correctness and optimal iteration counts.
- Determinism across thousands of runs.
- IEEE 754 bypass via log tensors.
- Cross-engine consistency between Python and shared fallback.
- Edge cases around boundaries (53, 1023, 5 billion).

**Section sources**
- [tests/audit/test_mathematical_precision.py:28-312](file://tests/audit/test_mathematical_precision.py#L28-L312)
- [tests/audit/test_engine_integration.py:27-97](file://tests/audit/test_engine_integration.py#L27-L97)

### Optimization Endpoints
This suite validates request/response models, license checks, and endpoint behavior for logistics/finance/general engines.

```mermaid
sequenceDiagram
participant C as "Client"
participant S as "Server"
participant V as "Validator"
participant L as "License Checker"
participant A as "_run_quantum_amplitude"
C->>S : POST /optimize
S->>V : Validate OptimizeRequest
V-->>S : Validated model
S->>L : _check_license(req, qubit_count)
L-->>S : Tier or HTTPException
S->>A : _run_quantum_amplitude(...)
A-->>S : (prob, x, y, engine_label)
S-->>C : OptimizeResponse
```

**Diagram sources**
- [tests/unit/test_optimize_endpoints.py:162-323](file://tests/unit/test_optimize_endpoints.py#L162-L323)

Key test areas:
- Pydantic model validation (engine, qubit_count, locations).
- License enforcement (401/403) and tier limits.
- Successful responses and confidence normalization.
- Engine-specific result fields and error handling.

**Section sources**
- [tests/unit/test_optimize_endpoints.py:23-125](file://tests/unit/test_optimize_endpoints.py#L23-L125)
- [tests/unit/test_optimize_endpoints.py:162-323](file://tests/unit/test_optimize_endpoints.py#L162-L323)

### Authentication Endpoints
This suite validates request models, rate limiting, and endpoint behaviors for login, refresh, logout, registration, and phone verification.

```mermaid
sequenceDiagram
participant C as "Client"
participant S as "Server"
participant RL as "_check_auth_rate_limit"
participant AU as "_get_auth"
C->>S : POST /auth/login
S->>RL : Check rate limit
RL-->>S : Allowed/Blocked
S->>AU : Authenticate user
AU-->>S : Hashed password/token generation
S-->>C : Cookies (access/refresh) + CSRF token
```

**Diagram sources**
- [tests/unit/test_auth_endpoints.py:201-334](file://tests/unit/test_auth_endpoints.py#L201-L334)

Key test areas:
- Pydantic model validation for requests.
- Rate limiting windows and blocking.
- Cookie-based tokens and CSRF handling.
- Registration validation and duplicate detection.
- Phone verification flow and OTP generation.

**Section sources**
- [tests/unit/test_auth_endpoints.py:26-153](file://tests/unit/test_auth_endpoints.py#L26-L153)
- [tests/unit/test_auth_endpoints.py:201-485](file://tests/unit/test_auth_endpoints.py#L201-L485)

### Compute API and Benchmarks
This suite validates job lifecycle, engine status, benchmarking, and Pydantic model validation.

```mermaid
sequenceDiagram
participant C as "Client"
participant S as "Server"
participant JWT as "get_current_user_from_request"
participant R as "repo"
participant ER as "engine_router"
participant AE as "_amplitude"
C->>S : POST /api/v1/compute/jobs
S->>JWT : Extract user_id
JWT-->>S : user_id
S->>ER : select_engine(qubit_count)
ER-->>S : Engine selection
S->>R : create_job(user_id, ...)
S->>AE : _amplitude(...)
AE-->>S : Results
S->>R : update_job_status("running"/"completed"/"failed")
S-->>C : JobResponse
```

**Diagram sources**
- [tests/unit/test_compute_api.py:53-221](file://tests/unit/test_compute_api.py#L53-L221)

Key test areas:
- JWT-derived user_id precedence over request.state.
- DB persistence of job results and statuses.
- Engine status reporting and benchmark determinism.
- Pydantic model validation for requests.

**Section sources**
- [tests/unit/test_compute_api.py:53-221](file://tests/unit/test_compute_api.py#L53-L221)
- [tests/unit/test_benchmark.py:21-196](file://tests/unit/test_benchmark.py#L21-L196)

## Dependency Analysis
The tests depend on shared fixtures and modules across the codebase. The following diagram shows key dependencies among test modules and their targets.

```mermaid
graph LR
TR["test_engine_router.py"] --> ES["api/routes/_engine_shared.py"]
TW["test_wasm_bridge.py"] --> WB["engines/wasm_bridge.py"]
TE["test_engine_comprehensive.py"] --> ES
TE --> WB
TE --> NAT["omega_core_native"]
TS["test_engine_shared.py"] --> ES
TO["test_optimize_endpoints.py"] --> ES
TA["test_auth_endpoints.py"] --> ES
TC["test_compute_api.py"] --> ES
TB["test_benchmark.py"] --> ES
AM["test_mathematical_precision.py"] --> AE["core/amplitude_engine.py"]
AM --> LT["core/log_tensor.py"]
EI["test_engine_integration.py"] --> ES
EI --> WB
EI --> LT
```

**Diagram sources**
- [tests/unit/test_engine_router.py:16-259](file://tests/unit/test_engine_router.py#L16-L259)
- [tests/unit/test_wasm_bridge.py:11-178](file://tests/unit/test_wasm_bridge.py#L11-L178)
- [tests/unit/test_engine_comprehensive.py:17-648](file://tests/unit/test_engine_comprehensive.py#L17-L648)
- [tests/unit/test_engine_shared.py:19-375](file://tests/unit/test_engine_shared.py#L19-L375)
- [tests/unit/test_optimize_endpoints.py:15-323](file://tests/unit/test_optimize_endpoints.py#L15-L323)
- [tests/unit/test_auth_endpoints.py:19-936](file://tests/unit/test_auth_endpoints.py#L19-L936)
- [tests/unit/test_compute_api.py:17-530](file://tests/unit/test_compute_api.py#L17-L530)
- [tests/unit/test_benchmark.py:16-262](file://tests/unit/test_benchmark.py#L16-L262)
- [tests/audit/test_mathematical_precision.py:18-394](file://tests/audit/test_mathematical_precision.py#L18-L394)
- [tests/audit/test_engine_integration.py:17-319](file://tests/audit/test_engine_integration.py#L17-L319)

**Section sources**
- [tests/unit/test_engine_router.py:16-259](file://tests/unit/test_engine_router.py#L16-L259)
- [tests/unit/test_wasm_bridge.py:11-178](file://tests/unit/test_wasm_bridge.py#L11-L178)
- [tests/unit/test_engine_comprehensive.py:17-648](file://tests/unit/test_engine_comprehensive.py#L17-L648)
- [tests/unit/test_engine_shared.py:19-375](file://tests/unit/test_engine_shared.py#L19-L375)
- [tests/unit/test_optimize_endpoints.py:15-323](file://tests/unit/test_optimize_endpoints.py#L15-L323)
- [tests/unit/test_auth_endpoints.py:19-936](file://tests/unit/test_auth_endpoints.py#L19-L936)
- [tests/unit/test_compute_api.py:17-530](file://tests/unit/test_compute_api.py#L17-L530)
- [tests/unit/test_benchmark.py:16-262](file://tests/unit/test_benchmark.py#L16-L262)
- [tests/audit/test_mathematical_precision.py:18-394](file://tests/audit/test_mathematical_precision.py#L18-L394)
- [tests/audit/test_engine_integration.py:17-319](file://tests/audit/test_engine_integration.py#L17-L319)

## Performance Considerations
- Use parameterized tests for qubit configurations to efficiently cover ranges (small, medium, large, extreme).
- Prefer deterministic fixtures and controlled warm-ups to minimize noise in performance measurements.
- Leverage built-in caching (LRU) and singleton patterns where applicable to reduce initialization overhead in tests.
- For WASM chunking and threading tests, validate order preservation and absence of deadlocks.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Import errors for native engines: Skip tests when omega_core_native is unavailable using pytest.skip().
- Rate-limiting failures: Clear or manipulate global rate-limit structures in setup_method to simulate windows and cooldowns.
- License checks: Mock request.state.license and tier to trigger 401/403 scenarios.
- Floating-point comparisons: Use pytest.approx or relative tolerances for probabilistic and amplitude values.
- Engine fallbacks: Patch _get_rust_engine and _get_wasm_engine to force Python fallback paths.

**Section sources**
- [tests/unit/test_engine_comprehensive.py:29-100](file://tests/unit/test_engine_comprehensive.py#L29-L100)
- [tests/unit/test_engine_shared.py:187-246](file://tests/unit/test_engine_shared.py#L187-L246)
- [tests/unit/test_auth_endpoints.py:156-197](file://tests/unit/test_auth_endpoints.py#L156-L197)
- [tests/unit/test_optimize_endpoints.py:169-192](file://tests/unit/test_optimize_endpoints.py#L169-L192)

## Conclusion
The A.B.S.O.L.U.T.E. unit testing strategy combines pytest configuration, shared fixtures, and targeted tests across routing, WASM bridge, shared helpers, endpoints, and audits. The approach emphasizes deterministic behavior, mathematical precision, and robust fallbacks, with strong mocking to isolate components and validate error handling and edge cases.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Test Organization Patterns
- Group related tests in classes (TestEngineRouterThresholds, TestWASMBridgeEngineExecution, etc.) to encapsulate setup and assertions.
- Use parametrize for qubit ranges and performance priorities to reduce duplication.
- Employ fixtures for expensive resources (engines) and temporary environments (compute DB).

**Section sources**
- [tests/unit/test_engine_router.py:26-255](file://tests/unit/test_engine_router.py#L26-L255)
- [tests/unit/test_wasm_bridge.py:14-178](file://tests/unit/test_wasm_bridge.py#L14-L178)
- [tests/unit/test_compute_api.py:26-49](file://tests/unit/test_compute_api.py#L26-L49)

### Mocking Strategies
- Use unittest.mock.patch to replace engine constructors and external services.
- Mock request/response objects to simulate middleware and endpoint behavior.
- Patch global caches and singletons to control state during tests.

**Section sources**
- [tests/unit/test_engine_shared.py:256-331](file://tests/unit/test_engine_shared.py#L256-L331)
- [tests/unit/test_auth_endpoints.py:201-334](file://tests/unit/test_auth_endpoints.py#L201-L334)
- [tests/unit/test_compute_api.py:53-221](file://tests/unit/test_compute_api.py#L53-L221)

### Parameterized Testing for Qubits
- Define parametrized inputs for small (1–100), medium (100–1000), large (1000–1M), and extreme (>1B) qubit counts.
- Assert thresholds, determinism, and precision bounds for each range.

**Section sources**
- [tests/audit/test_mathematical_precision.py:28-150](file://tests/audit/test_mathematical_precision.py#L28-L150)
- [tests/unit/test_engine_router.py:32-70](file://tests/unit/test_engine_router.py#L32-L70)

### Floating-Point Assertions
- Use pytest.approx for probabilistic amplitudes and dominant comparisons.
- Apply relative tolerances for performance metrics and variance checks.

**Section sources**
- [tests/unit/test_engine_shared.py:158-183](file://tests/unit/test_engine_shared.py#L158-L183)
- [tests/audit/test_mathematical_precision.py:85-104](file://tests/audit/test_mathematical_precision.py#L85-L104)

### Continuous Integration Practices
- Keep testpaths focused to avoid scanning non-test files.
- Use markers (e.g., slow) to selectively run subsets of tests.
- Suppress known third-party deprecations to reduce noise.

**Section sources**
- [pytest.ini:18-28](file://pytest.ini#L18-L28)
- [pytest.ini:4-13](file://pytest.ini#L4-L13)