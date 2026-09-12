# Client SDK Integration

<cite>
**Referenced Files in This Document**
- [sdk-python/pyproject.toml](file://sdk-python/pyproject.toml)
- [sdk-python/absolute_sdk/__init__.py](file://sdk-python/absolute_sdk/__init__.py)
- [sdk-python/absolute_sdk/client.py](file://sdk-python/absolute_sdk/client.py)
- [sdk-python/absolute_sdk/_http.py](file://sdk-python/absolute_sdk/_http.py)
- [sdk-js/package.json](file://sdk-js/package.json)
- [sdk-js/src/index.ts](file://sdk-js/src/index.ts)
- [sdk-js/src/client.ts](file://sdk-js/src/client.ts)
- [sdk-js/src/http.ts](file://sdk-js/src/http.ts)
- [sdk-js/src/modules.ts](file://sdk-js/src/modules.ts)
- [sdk-js/src/errors.ts](file://sdk-js/src/errors.ts)
- [sdk-js/src/types.ts](file://sdk-js/src/types.ts)
- [vscode-extension/package.json](file://vscode-extension/package.json)
- [vscode-extension/src/extension.ts](file://vscode-extension/src/extension.ts)
- [vscode-extension/snippets/python.json](file://vscode-extension/snippets/python.json)
- [vscode-extension/snippets/typescript.json](file://vscode-extension/snippets/typescript.json)
- [vscode-extension/snippets/javascript.json](file://vscode-extension/snippets/javascript.json)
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
This document provides comprehensive client SDK integration guidance for the A.B.S.O.L.U.T.E. platform. It covers:
- Python SDK installation and usage, including synchronous and asynchronous clients
- JavaScript/TypeScript SDK installation and usage
- SDK architecture, authentication via license keys, error handling, and retry strategies
- Practical examples for initialization, license key configuration, JWT token management, and computation request processing
- VS Code extension functionality, including snippets, debugging support, and development workflow integration
- API reference for SDK classes, methods, parameters, and return values
- Best practices for production deployment, error handling patterns, and SDK version management

## Project Structure
The repository includes first-party SDKs for Python and JavaScript/TypeScript, along with a VS Code extension that integrates A.B.S.O.L.U.T.E. into developer workflows.

```mermaid
graph TB
subgraph "Python SDK"
PY_PKG["sdk-python/pyproject.toml"]
PY_INIT["sdk-python/absolute_sdk/__init__.py"]
PY_CLIENT["sdk-python/absolute_sdk/client.py"]
PY_HTTP["_http.py"]
end
subgraph "JavaScript/TypeScript SDK"
JS_PKG["sdk-js/package.json"]
JS_IDX["sdk-js/src/index.ts"]
JS_CLIENT["sdk-js/src/client.ts"]
JS_HTTP["sdk-js/src/http.ts"]
JS_MOD["sdk-js/src/modules.ts"]
JS_ERR["sdk-js/src/errors.ts"]
JS_TYPES["sdk-js/src/types.ts"]
end
subgraph "VS Code Extension"
EXT_PKG["vscode-extension/package.json"]
EXT_MAIN["vscode-extension/src/extension.ts"]
SNIPPETS_PY["vscode-extension/snippets/python.json"]
SNIPPETS_TS["vscode-extension/snippets/typescript.json"]
SNIPPETS_JS["vscode-extension/snippets/javascript.json"]
end
PY_PKG --> PY_INIT --> PY_CLIENT --> PY_HTTP
JS_PKG --> JS_IDX --> JS_CLIENT --> JS_HTTP
JS_CLIENT --> JS_MOD
JS_CLIENT --> JS_TYPES
JS_CLIENT --> JS_ERR
EXT_PKG --> EXT_MAIN --> SNIPPETS_PY
EXT_MAIN --> SNIPPETS_TS
EXT_MAIN --> SNIPPETS_JS
```

**Diagram sources**
- [sdk-python/pyproject.toml:1-43](file://sdk-python/pyproject.toml#L1-L43)
- [sdk-python/absolute_sdk/__init__.py:1-64](file://sdk-python/absolute_sdk/__init__.py#L1-L64)
- [sdk-python/absolute_sdk/client.py:1-231](file://sdk-python/absolute_sdk/client.py#L1-L231)
- [sdk-python/absolute_sdk/_http.py:1-187](file://sdk-python/absolute_sdk/_http.py#L1-L187)
- [sdk-js/package.json:1-51](file://sdk-js/package.json#L1-L51)
- [sdk-js/src/index.ts:1-28](file://sdk-js/src/index.ts#L1-L28)
- [sdk-js/src/client.ts:1-143](file://sdk-js/src/client.ts#L1-L143)
- [sdk-js/src/http.ts:1-134](file://sdk-js/src/http.ts#L1-L134)
- [sdk-js/src/modules.ts:1-184](file://sdk-js/src/modules.ts#L1-L184)
- [sdk-js/src/errors.ts:1-61](file://sdk-js/src/errors.ts#L1-L61)
- [sdk-js/src/types.ts:1-100](file://sdk-js/src/types.ts#L1-L100)
- [vscode-extension/package.json:1-172](file://vscode-extension/package.json#L1-L172)
- [vscode-extension/src/extension.ts:1-641](file://vscode-extension/src/extension.ts#L1-L641)
- [vscode-extension/snippets/python.json:1-106](file://vscode-extension/snippets/python.json#L1-L106)
- [vscode-extension/snippets/typescript.json:1-85](file://vscode-extension/snippets/typescript.json#L1-L85)
- [vscode-extension/snippets/javascript.json:1-90](file://vscode-extension/snippets/javascript.json#L1-L90)

**Section sources**
- [sdk-python/pyproject.toml:1-43](file://sdk-python/pyproject.toml#L1-L43)
- [sdk-js/package.json:1-51](file://sdk-js/package.json#L1-L51)
- [vscode-extension/package.json:1-172](file://vscode-extension/package.json#L1-L172)

## Core Components
- Python SDK
  - Provides synchronous and asynchronous clients with zero required dependencies (stdlib only).
  - Supports license key authentication via the X-License-Key header.
  - Includes diagnostic endpoints (health, benchmark, metrics) and industry modules (logistics, finance, pharma, government, defense).
- JavaScript/TypeScript SDK
  - Works in Node.js ≥18 and modern browsers using native fetch.
  - Offers typed models and error classes aligned with the Python SDK.
  - Provides the same functional surface as the Python SDK.
- VS Code Extension
  - Adds inline compute, status bar, benchmarks, and snippets for Python, TypeScript, and JavaScript.
  - Integrates configuration for API URL and license key, plus retry logic with exponential backoff.

**Section sources**
- [sdk-python/absolute_sdk/__init__.py:1-64](file://sdk-python/absolute_sdk/__init__.py#L1-L64)
- [sdk-python/absolute_sdk/client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)
- [sdk-python/absolute_sdk/_http.py:28-187](file://sdk-python/absolute_sdk/_http.py#L28-L187)
- [sdk-js/src/index.ts:1-28](file://sdk-js/src/index.ts#L1-L28)
- [sdk-js/src/client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [sdk-js/src/http.ts:17-134](file://sdk-js/src/http.ts#L17-L134)
- [sdk-js/src/modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)
- [sdk-js/src/errors.ts:5-61](file://sdk-js/src/errors.ts#L5-L61)
- [sdk-js/src/types.ts:5-100](file://sdk-js/src/types.ts#L5-L100)
- [vscode-extension/src/extension.ts:47-150](file://vscode-extension/src/extension.ts#L47-L150)

## Architecture Overview
The SDKs share a consistent architecture:
- Client classes expose high-level methods for compute, diagnostics, and industry-specific modules.
- Transport layers handle HTTP requests, authentication headers, timeouts, and error mapping.
- Error classes encapsulate HTTP status semantics for robust error handling.
- The VS Code extension wraps the same API surface with retry logic and UI integrations.

```mermaid
graph TB
subgraph "Clients"
PYC["Python AbsoluteClient / AsyncAbsoluteClient"]
JSC["JS/TS AbsoluteClient"]
end
subgraph "Transports"
PYT["SyncTransport / AsyncTransport"]
JST["HttpTransport"]
end
subgraph "Modules"
MODS["Logistics / Finance / Pharma / Government / Defense"]
end
subgraph "Errors"
ERR["AbsoluteError / AuthenticationError / LicenseError / RateLimitError / ServerError"]
end
PYC --> PYT
JSC --> JST
PYC --> MODS
JSC --> MODS
PYT --> ERR
JST --> ERR
```

**Diagram sources**
- [sdk-python/absolute_sdk/client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)
- [sdk-python/absolute_sdk/_http.py:70-187](file://sdk-python/absolute_sdk/_http.py#L70-L187)
- [sdk-js/src/client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [sdk-js/src/http.ts:17-134](file://sdk-js/src/http.ts#L17-L134)
- [sdk-js/src/modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)
- [sdk-js/src/errors.ts:5-61](file://sdk-js/src/errors.ts#L5-L61)

## Detailed Component Analysis

### Python SDK
- Installation
  - The package metadata declares zero required dependencies and supports optional async extras.
- Initialization and configuration
  - Clients accept api_url, license_key, and timeout parameters.
  - License key is propagated via the X-License-Key header.
- Core compute and diagnostics
  - compute, batch_compute, health, benchmark, metrics methods.
- Industry modules
  - Sub-clients for logistics, finance, pharma, government, and defense.
- Error handling
  - HTTP status mapping to specific error classes.
- Async client
  - Uses aiohttp when available; otherwise runs sync transport in a thread pool.

```mermaid
classDiagram
class AbsoluteClient {
+compute(qubits, targets, performance_priority) AmplitudeResult
+batch_compute(items) AmplitudeResult[]
+health() HealthResult
+benchmark(iterations, qubit_sizes) BenchmarkResult[]
+metrics() dict
}
class AsyncAbsoluteClient {
+compute(qubits, targets, performance_priority) AmplitudeResult
+health() HealthResult
+benchmark(iterations, qubit_sizes) BenchmarkResult[]
+close() void
}
class SyncTransport {
+request(method, path, body, extra_headers) dict
+get(path) dict
+post(path, body) dict
}
class AsyncTransport {
+request(method, path, body) dict
+get(path) dict
+post(path, body) dict
+close() void
}
AbsoluteClient --> SyncTransport : "uses"
AsyncAbsoluteClient --> AsyncTransport : "uses"
```

**Diagram sources**
- [sdk-python/absolute_sdk/client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)
- [sdk-python/absolute_sdk/_http.py:70-187](file://sdk-python/absolute_sdk/_http.py#L70-L187)

**Section sources**
- [sdk-python/pyproject.toml:27-29](file://sdk-python/pyproject.toml#L27-L29)
- [sdk-python/absolute_sdk/client.py:42-166](file://sdk-python/absolute_sdk/client.py#L42-L166)
- [sdk-python/absolute_sdk/_http.py:28-110](file://sdk-python/absolute_sdk/_http.py#L28-L110)

### JavaScript/TypeScript SDK
- Installation
  - Published as a dual CommonJS/ES module with TypeScript declarations.
- Initialization and configuration
  - ClientOptions include apiUrl, licenseKey, and timeout.
- Core compute and diagnostics
  - compute, batchCompute, health, benchmark, metrics methods.
- Industry modules
  - LogisticsModule, FinanceModule, PharmaModule, GovernmentModule, DefenseModule.
- Error handling
  - Typed error classes mirror Python SDK semantics.
- Transport
  - Uses native fetch with AbortController for timeouts; falls back to node-fetch if needed.

```mermaid
classDiagram
class AbsoluteClient {
+compute(options) AmplitudeResult
+batchCompute(items) AmplitudeResult[]
+health() HealthResult
+benchmark(options) BenchmarkResult[]
+metrics() Record
}
class HttpTransport {
+get(path) any
+post(path, body) any
}
class LogisticsModule {
+optimizeRoute(options) LogisticsRouteResult
+optimizeFleet(options) any
+capabilities() any
}
class FinanceModule {
+optimizePortfolio(options) FinancePortfolioResult
+detectFraud(options) any
+capabilities() any
}
class PharmaModule {
+screenCompounds(options) PharmaScreenResult
+foldProtein(options) any
+capabilities() any
}
class GovernmentModule {
+optimizeBudget(options) GovernmentBudgetResult
+emergencyDispatch(options) any
+capabilities() any
}
class DefenseModule {
+assessThreat(options) any
+capabilities() any
}
AbsoluteClient --> HttpTransport : "uses"
AbsoluteClient --> LogisticsModule : "has"
AbsoluteClient --> FinanceModule : "has"
AbsoluteClient --> PharmaModule : "has"
AbsoluteClient --> GovernmentModule : "has"
AbsoluteClient --> DefenseModule : "has"
```

**Diagram sources**
- [sdk-js/src/client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [sdk-js/src/http.ts:17-134](file://sdk-js/src/http.ts#L17-L134)
- [sdk-js/src/modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)

**Section sources**
- [sdk-js/package.json:16-26](file://sdk-js/package.json#L16-L26)
- [sdk-js/src/index.ts:7-27](file://sdk-js/src/index.ts#L7-L27)
- [sdk-js/src/client.ts:55-142](file://sdk-js/src/client.ts#L55-L142)
- [sdk-js/src/http.ts:22-133](file://sdk-js/src/http.ts#L22-L133)
- [sdk-js/src/modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)
- [sdk-js/src/errors.ts:5-61](file://sdk-js/src/errors.ts#L5-L61)
- [sdk-js/src/types.ts:92-100](file://sdk-js/src/types.ts#L92-L100)

### VS Code Extension
- Features
  - Inline compute for selections, engine benchmark, health panel, and documentation links.
  - Snippets for Python, TypeScript, and JavaScript.
  - Status bar indicator with periodic updates and offline detection.
- Configuration
  - Settings for API URL, license key, status bar visibility and refresh interval, default qubits, and inline decorations.
- Retry and timeout behavior
  - Exponential backoff for 5xx and 429 responses; connection refused and timeout retries.
- Commands and menus
  - Keyboard shortcuts and command palette entries for common tasks.

```mermaid
sequenceDiagram
participant User as "Developer"
participant VSCE as "VS Code Extension"
participant API as "A.B.S.O.L.U.T.E. API"
User->>VSCE : "Compute Amplitude for Selection"
VSCE->>VSCE : "Parse selection as qubits"
VSCE->>API : "POST /api/v1/optimize/compute {qubits, ...}"
API-->>VSCE : "AmplitudeResult"
VSCE->>VSCE : "Render inline decoration and notification"
VSCE-->>User : "Display probability and dominant amplitude"
```

**Diagram sources**
- [vscode-extension/src/extension.ts:184-245](file://vscode-extension/src/extension.ts#L184-L245)

**Section sources**
- [vscode-extension/package.json:31-150](file://vscode-extension/package.json#L31-L150)
- [vscode-extension/src/extension.ts:47-150](file://vscode-extension/src/extension.ts#L47-L150)
- [vscode-extension/snippets/python.json:1-106](file://vscode-extension/snippets/python.json#L1-L106)
- [vscode-extension/snippets/typescript.json:1-85](file://vscode-extension/snippets/typescript.json#L1-L85)
- [vscode-extension/snippets/javascript.json:1-90](file://vscode-extension/snippets/javascript.json#L1-L90)

## Dependency Analysis
- Python SDK
  - Zero required runtime dependencies; optional aiohttp for async performance.
- JavaScript/TypeScript SDK
  - Zero runtime dependencies; relies on native fetch with optional node-fetch fallback.
- VS Code Extension
  - Depends on VS Code APIs and Node.js http/https for network requests.

```mermaid
graph LR
PY_SDK["Python SDK"] --> |stdlib only| PY_REQ["No required deps"]
PY_SDK -. optional aiohttp .-> PY_ASYNC["Async mode"]
JS_SDK["JS/TS SDK"] --> |native fetch| JS_REQ["No required deps"]
JS_SDK -. optional node-fetch .-> JS_FALLBACK["Fallback"]
VSC_EXT["VS Code Extension"] --> VSC_API["VS Code API"]
VSC_EXT --> NODE_NET["Node.js http/https"]
```

**Diagram sources**
- [sdk-python/pyproject.toml:25-29](file://sdk-python/pyproject.toml#L25-L29)
- [sdk-js/package.json:33-40](file://sdk-js/package.json#L33-L40)
- [vscode-extension/package.json:8-10](file://vscode-extension/package.json#L8-L10)

**Section sources**
- [sdk-python/pyproject.toml:25-29](file://sdk-python/pyproject.toml#L25-L29)
- [sdk-js/package.json:33-40](file://sdk-js/package.json#L33-L40)
- [vscode-extension/package.json:8-10](file://vscode-extension/package.json#L8-L10)

## Performance Considerations
- Choose the async client in Python when throughput demands justify the overhead of aiohttp.
- Prefer native fetch in Node.js ≥18 for minimal overhead; ensure node-fetch is available if using older environments.
- Use batch_compute to reduce round-trips for multiple amplitude requests.
- Configure appropriate timeouts and leverage built-in retry/backoff in the extension for transient failures.
- Monitor metrics from the metrics endpoint to tune workloads and detect performance regressions.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Authentication failures
  - Verify the license key is set and matches the expected format; ensure the X-License-Key header is present.
- Rate limiting
  - Respect Retry-After when provided; implement exponential backoff in custom integrations.
- Connectivity issues
  - Confirm the API URL is reachable; adjust timeouts; check for proxy or firewall restrictions.
- Extension offline status
  - The status bar turns warning when the server is unreachable; verify configuration and network connectivity.
- Error classes
  - Catch specific error types to differentiate authentication, licensing, rate limit, and server errors.

**Section sources**
- [sdk-python/absolute_sdk/_http.py:41-66](file://sdk-python/absolute_sdk/_http.py#L41-L66)
- [sdk-js/src/http.ts:87-121](file://sdk-js/src/http.ts#L87-L121)
- [sdk-js/src/errors.ts:5-61](file://sdk-js/src/errors.ts#L5-L61)
- [vscode-extension/src/extension.ts:103-140](file://vscode-extension/src/extension.ts#L103-L140)

## Conclusion
The A.B.S.O.L.U.T.E. platform provides first-party SDKs for Python and JavaScript/TypeScript with a consistent API surface, robust error handling, and strong integration support via the VS Code extension. By following the installation steps, configuration guidance, and best practices outlined here, teams can integrate quantum amplitude amplification into their applications efficiently and reliably.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### API Reference

- Python SDK
  - AbsoluteClient
    - compute(qubits, targets=None, performance_priority="balanced") -> AmplitudeResult
    - batch_compute(items) -> list[AmplitudeResult]
    - health() -> HealthResult
    - benchmark(iterations=3, qubit_sizes=None) -> list[BenchmarkResult]
    - metrics() -> dict[str, Any]
  - AsyncAbsoluteClient
    - compute(...) -> AmplitudeResult
    - health() -> HealthResult
    - benchmark(...) -> list[BenchmarkResult]
    - close() -> None
  - Transport
    - SyncTransport, AsyncTransport
  - Errors
    - AbsoluteError, AuthenticationError, LicenseError, RateLimitError, ServerError

- JavaScript/TypeScript SDK
  - AbsoluteClient
    - compute({ qubits, targets?, performancePriority? }) -> Promise<AmplitudeResult>
    - batchCompute(items) -> Promise<AmplitudeResult[]>
    - health() -> Promise<HealthResult>
    - benchmark({ iterations?, qubitSizes? }) -> Promise<BenchmarkResult[]>
    - metrics() -> Promise<Record<string, unknown>>
  - Modules
    - LogisticsModule, FinanceModule, PharmaModule, GovernmentModule, DefenseModule
  - Transport
    - HttpTransport
  - Errors
    - AbsoluteError, AbsoluteConnectionError, AuthenticationError, LicenseError, RateLimitError, ServerError
  - Types
    - ClientOptions, AmplitudeResult, HealthResult, BenchmarkResult, etc.

**Section sources**
- [sdk-python/absolute_sdk/client.py:67-156](file://sdk-python/absolute_sdk/client.py#L67-L156)
- [sdk-python/absolute_sdk/_http.py:70-187](file://sdk-python/absolute_sdk/_http.py#L70-L187)
- [sdk-js/src/client.ts:81-137](file://sdk-js/src/client.ts#L81-L137)
- [sdk-js/src/modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)
- [sdk-js/src/http.ts:40-133](file://sdk-js/src/http.ts#L40-L133)
- [sdk-js/src/errors.ts:5-61](file://sdk-js/src/errors.ts#L5-L61)
- [sdk-js/src/types.ts:9-100](file://sdk-js/src/types.ts#L9-L100)

### Installation Procedures

- Python SDK
  - Install from source or package index; no required dependencies.
  - Optional: install async extras for aiohttp-backed async performance.

- JavaScript/TypeScript SDK
  - Install via npm; published as dual CJS/ESM with TypeScript definitions.

- VS Code Extension
  - Install from marketplace or package the extension locally; configure API URL and license key in settings.

**Section sources**
- [sdk-python/pyproject.toml:27-29](file://sdk-python/pyproject.toml#L27-L29)
- [sdk-js/package.json:27-32](file://sdk-js/package.json#L27-L32)
- [vscode-extension/package.json:151-161](file://vscode-extension/package.json#L151-L161)

### Implementation Patterns

- SDK initialization
  - Python: instantiate AbsoluteClient or AsyncAbsoluteClient with api_url and license_key.
  - JavaScript/TypeScript: construct AbsoluteClient with ClientOptions.

- License key configuration
  - Set X-License-Key header via SDK options or environment variables before invoking methods.

- JWT token management
  - The SDKs described here use X-License-Key. No JWT token handling is implemented in the referenced files.

- Computation request processing
  - Use compute or module-specific methods; handle results and errors with the provided error classes.

**Section sources**
- [sdk-python/absolute_sdk/client.py:42-63](file://sdk-python/absolute_sdk/client.py#L42-L63)
- [sdk-js/src/client.ts:55-69](file://sdk-js/src/client.ts#L55-L69)
- [sdk-js/src/http.ts:28-38](file://sdk-js/src/http.ts#L28-L38)
- [sdk-python/absolute_sdk/_http.py:28-38](file://sdk-python/absolute_sdk/_http.py#L28-L38)

### VS Code Extension Workflow Integration

- Snippets
  - Python, TypeScript, and JavaScript snippets accelerate common API calls.

- Debugging support
  - Use inline compute to evaluate expressions and visualize results directly in the editor.

- Development workflow
  - Set API URL and license key globally; toggle status bar updates; run benchmarks and health checks from the command palette.

**Section sources**
- [vscode-extension/snippets/python.json:1-106](file://vscode-extension/snippets/python.json#L1-L106)
- [vscode-extension/snippets/typescript.json:1-85](file://vscode-extension/snippets/typescript.json#L1-L85)
- [vscode-extension/snippets/javascript.json:1-90](file://vscode-extension/snippets/javascript.json#L1-L90)
- [vscode-extension/src/extension.ts:318-331](file://vscode-extension/src/extension.ts#L318-L331)

### Retry Mechanisms

- Python SDK
  - AsyncTransport falls back to thread pool; no explicit retry logic in the transport layer.

- JavaScript/TypeScript SDK
  - No built-in retry; rely on application-level retry policies.

- VS Code Extension
  - Implements exponential backoff for 5xx and 429 responses; retries on connection refused and timeout.

**Section sources**
- [sdk-python/absolute_sdk/_http.py:114-187](file://sdk-python/absolute_sdk/_http.py#L114-L187)
- [sdk-js/src/http.ts:40-133](file://sdk-js/src/http.ts#L40-L133)
- [vscode-extension/src/extension.ts:85-149](file://vscode-extension/src/extension.ts#L85-L149)

### Best Practices for Production Deployment

- Version management
  - Pin SDK versions in requirements.txt or package.json; track breaking changes in releases.

- Error handling patterns
  - Wrap SDK calls with try/catch using specific error classes; implement circuit breakers for transient failures.

- Performance optimization
  - Use batch_compute for multiple requests; monitor metrics and adjust workload sizing.

- Security
  - Store license keys in secure configuration stores; avoid embedding secrets in client code.

[No sources needed since this section provides general guidance]