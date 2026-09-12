# JavaScript/TypeScript SDK

<cite>
**Referenced Files in This Document**
- [package.json](file://sdk-js/package.json)
- [tsconfig.json](file://sdk-js/tsconfig.json)
- [index.ts](file://sdk-js/src/index.ts)
- [client.ts](file://sdk-js/src/client.ts)
- [http.ts](file://sdk-js/src/http.ts)
- [types.ts](file://sdk-js/src/types.ts)
- [modules.ts](file://sdk-js/src/modules.ts)
- [errors.ts](file://sdk-js/src/errors.ts)
- [client.test.ts](file://sdk-js/tests/client.test.ts)
- [README.md](file://README.md)
- [API_REFERENCE.md](file://docs/technical/API_REFERENCE.md)
- [USAGE_GUIDE.md](file://docs/for-clients/USAGE_GUIDE.md)
- [websocket.py](file://api/websocket.py)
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
This document provides comprehensive documentation for the JavaScript/TypeScript SDK of the A.B.S.O.L.U.T.E. platform. It explains how to install and configure the SDK, initialize the client, handle authentication, and communicate with the A.B.S.O.L.U.T.E. API. It also documents the SDK architecture, exported types and errors, and provides practical examples for Node.js and browsers. Additionally, it covers bundling considerations, polyfills, integration with React/Vue/Angular, debugging techniques, performance optimization, and troubleshooting.

## Project Structure
The SDK is organized as a modern TypeScript library with a clear separation of concerns:
- Entry point exports the main client and types.
- Core client orchestrates HTTP transport and domain-specific modules.
- HTTP transport encapsulates network requests and error mapping.
- Domain modules expose industry-focused APIs (logistics, finance, pharma, government, defense).
- Types define the public API surface and response models.
- Errors define a hierarchy for robust error handling.
- Tests validate behavior and HTTP interactions.

```mermaid
graph TB
subgraph "SDK Package"
IDX["index.ts<br/>Exports"]
CLI["client.ts<br/>AbsoluteClient"]
HTTP["http.ts<br/>HttpTransport"]
MOD["modules.ts<br/>Industry Modules"]
TYP["types.ts<br/>Types & Interfaces"]
ERR["errors.ts<br/>Error Hierarchy"]
end
IDX --> CLI
CLI --> HTTP
CLI --> MOD
CLI --> TYP
HTTP --> ERR
MOD --> TYP
```

**Diagram sources**
- [index.ts:1-28](file://sdk-js/src/index.ts#L1-L28)
- [client.ts:1-143](file://sdk-js/src/client.ts#L1-L143)
- [http.ts:1-134](file://sdk-js/src/http.ts#L1-L134)
- [modules.ts:1-184](file://sdk-js/src/modules.ts#L1-L184)
- [types.ts:1-100](file://sdk-js/src/types.ts#L1-L100)
- [errors.ts:1-61](file://sdk-js/src/errors.ts#L1-L61)

**Section sources**
- [package.json:1-51](file://sdk-js/package.json#L1-L51)
- [tsconfig.json:1-18](file://sdk-js/tsconfig.json#L1-L18)
- [index.ts:1-28](file://sdk-js/src/index.ts#L1-L28)

## Core Components
- AbsoluteClient: Main SDK class exposing compute, batchCompute, health, benchmark, metrics, and domain modules.
- HttpTransport: Encapsulates HTTP requests, headers, timeouts, and error mapping.
- Industry Modules: Logistics, Finance, Pharma, Government, and Defense modules with typed endpoints.
- Types: Strongly typed request/response models and options.
- Errors: Hierarchical error types for connection, authentication, license, rate limit, and server errors.

Key capabilities:
- Zero-dependency design using native fetch.
- Automatic engine routing for compute requests.
- Batch compute for improved throughput.
- Health, benchmark, and metrics diagnostics.
- Strict TypeScript types for all responses.

**Section sources**
- [client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [http.ts:17-134](file://sdk-js/src/http.ts#L17-L134)
- [modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)
- [types.ts:5-100](file://sdk-js/src/types.ts#L5-L100)
- [errors.ts:5-61](file://sdk-js/src/errors.ts#L5-L61)

## Architecture Overview
The SDK follows a layered architecture:
- Client layer: Provides high-level methods and delegates to transport.
- Transport layer: Handles HTTP requests, headers, timeouts, and error mapping.
- Domain modules: Provide typed industry-specific endpoints.
- Types and errors: Define the contract and error semantics.

```mermaid
classDiagram
class AbsoluteClient {
+logistics : LogisticsModule
+finance : FinanceModule
+pharma : PharmaModule
+government : GovernmentModule
+defense : DefenseModule
+compute(options) AmplitudeResult
+batchCompute(items) AmplitudeResult[]
+health() HealthResult
+benchmark(options) BenchmarkResult[]
+metrics() Record
+toString() string
}
class HttpTransport {
+baseUrl : string
+get(path) Promise
+post(path, body) Promise
-request(method, path, body) Promise
-headers() Record
}
class LogisticsModule {
+optimizeRoute(options) LogisticsRouteResult
+optimizeFleet(options) Record
+capabilities() Record
}
class FinanceModule {
+optimizePortfolio(options) FinancePortfolioResult
+detectFraud(options) Record
+capabilities() Record
}
class PharmaModule {
+screenCompounds(options) PharmaScreenResult
+foldProtein(options) Record
+capabilities() Record
}
class GovernmentModule {
+optimizeBudget(options) GovernmentBudgetResult
+emergencyDispatch(options) Record
+capabilities() Record
}
class DefenseModule {
+assessThreat(options) Record
+capabilities() Record
}
AbsoluteClient --> HttpTransport : "uses"
AbsoluteClient --> LogisticsModule : "exposes"
AbsoluteClient --> FinanceModule : "exposes"
AbsoluteClient --> PharmaModule : "exposes"
AbsoluteClient --> GovernmentModule : "exposes"
AbsoluteClient --> DefenseModule : "exposes"
```

**Diagram sources**
- [client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [http.ts:17-134](file://sdk-js/src/http.ts#L17-L134)
- [modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)

## Detailed Component Analysis

### Installation and Configuration
- Install the SDK package and ensure Node.js version compatibility.
- Configure TypeScript target/lib and strictness settings.
- The SDK exposes both CommonJS and ES modules and includes TypeScript declarations.

```mermaid
flowchart TD
Start(["Install SDK"]) --> NPM["npm install absolute-sdk"]
NPM --> Engines["Node >= 18 required"]
Engines --> TSConfig["Configure tsconfig.json target/lib"]
TSConfig --> Build["Build with tsup (CJS/ESM + DTS)"]
Build --> Ready(["SDK Ready"])
```

**Diagram sources**
- [package.json:27-32](file://sdk-js/package.json#L27-L32)
- [tsconfig.json:3-14](file://sdk-js/tsconfig.json#L3-L14)

**Section sources**
- [package.json:47-49](file://sdk-js/package.json#L47-L49)
- [tsconfig.json:3-14](file://sdk-js/tsconfig.json#L3-L14)

### Client Initialization and Options
- AbsoluteClient accepts options for apiUrl, licenseKey, and timeout.
- Defaults to a local development server and a 30-second timeout.
- Exposes domain modules for logistics, finance, pharma, government, and defense.

```mermaid
sequenceDiagram
participant App as "Application"
participant Client as "AbsoluteClient"
participant Transport as "HttpTransport"
App->>Client : new AbsoluteClient({ apiUrl, licenseKey, timeout })
Client->>Transport : construct(HttpTransport)
Client->>Client : initialize domain modules
Client-->>App : instance ready
```

**Diagram sources**
- [client.ts:55-69](file://sdk-js/src/client.ts#L55-L69)

**Section sources**
- [client.ts:55-69](file://sdk-js/src/client.ts#L55-L69)

### Authentication and Headers
- The SDK sends the license key via the X-License-Key header.
- The HTTP transport sets Content-Type, Accept, and User-Agent headers.
- Authentication errors are mapped to AuthenticationError when the server responds with 401.

```mermaid
flowchart TD
A["Call API"] --> B["Set headers (JSON, UA, License)"]
B --> C["Send request with fetch"]
C --> D{"Response OK?"}
D --> |Yes| E["Parse JSON"]
D --> |No| F["Map HTTP status to error type"]
E --> G["Return typed result"]
F --> H["Throw mapped error"]
```

**Diagram sources**
- [http.ts:28-38](file://sdk-js/src/http.ts#L28-L38)
- [http.ts:81-121](file://sdk-js/src/http.ts#L81-L121)

**Section sources**
- [http.ts:28-38](file://sdk-js/src/http.ts#L28-L38)
- [http.ts:81-121](file://sdk-js/src/http.ts#L81-L121)

### HTTP Communication Patterns
- The SDK uses native fetch with AbortController for timeouts.
- Errors are caught and mapped to AbsoluteConnectionError for network failures or timeouts.
- Responses are parsed as JSON; non-JSON bodies are captured for error reporting.

```mermaid
sequenceDiagram
participant Client as "AbsoluteClient"
participant Transport as "HttpTransport"
participant Server as "A.B.S.O.L.U.T.E. API"
Client->>Transport : request(GET|POST, path, body?)
Transport->>Transport : create AbortController
Transport->>Server : fetch(url, { headers, signal })
Server-->>Transport : Response
Transport->>Transport : parse text, JSON.parse
Transport->>Transport : check response.ok
alt OK
Transport-->>Client : typed data
else Not OK
Transport-->>Client : throw mapped error
end
```

**Diagram sources**
- [http.ts:40-124](file://sdk-js/src/http.ts#L40-L124)

**Section sources**
- [http.ts:40-124](file://sdk-js/src/http.ts#L40-L124)

### Domain-Specific Modules
- Logistics: optimizeRoute, optimizeFleet, capabilities.
- Finance: optimizePortfolio, detectFraud, capabilities.
- Pharma: screenCompounds, foldProtein, capabilities.
- Government: optimizeBudget, emergencyDispatch, capabilities.
- Defense: assessThreat, capabilities.

Each module forwards typed requests to the transport layer with domain-specific payloads.

**Section sources**
- [modules.ts:14-184](file://sdk-js/src/modules.ts#L14-L184)

### Exported Interfaces, Types, and Enums
- PerformancePriority: speed | balanced | accuracy.
- Response models: AmplitudeResult, HealthResult, BenchmarkResult, LogisticsRouteResult, FinancePortfolioResult, PharmaScreenResult, GovernmentBudgetResult, BatchComputeResponse.
- Request options: ClientOptions with apiUrl, licenseKey, timeout.

These types are exported from the SDK’s public API.

**Section sources**
- [types.ts:5-100](file://sdk-js/src/types.ts#L5-L100)
- [index.ts:16-27](file://sdk-js/src/index.ts#L16-L27)

### Error Handling
- AbsoluteError: base error with statusCode and detail.
- AbsoluteConnectionError: connection failures and timeouts.
- AuthenticationError: 401 responses.
- LicenseError: 403 responses.
- RateLimitError: 429 responses with optional Retry-After.
- ServerError: 5xx responses.

Tests demonstrate mapping of HTTP statuses to SDK errors.

**Section sources**
- [errors.ts:5-61](file://sdk-js/src/errors.ts#L5-L61)
- [client.test.ts:186-226](file://sdk-js/tests/client.test.ts#L186-L226)

### Examples: Node.js and Browser Environments
- Node.js: Use the SDK client to compute, batch compute, and call domain modules.
- Browser: Use the same SDK in modern browsers; ensure fetch availability or provide a polyfill if targeting legacy environments.

Examples in the repository documentation show:
- Using the SDK in Node.js with TypeScript.
- Performing authentication and making requests with proper headers.

**Section sources**
- [README.md:421-446](file://README.md#L421-L446)
- [USAGE_GUIDE.md:725-790](file://docs/for-clients/USAGE_GUIDE.md#L725-L790)

### WebSocket Streaming (Optional Real-Time Data)
While the JavaScript SDK does not include a WebSocket client, the backend provides a WebSocket streaming service for real-time computation results. The service enforces:
- JWT + License authentication for all connections.
- Connection limits, rate limiting, and message validation.
- Bounded dictionaries to prevent memory exhaustion.

Applications can integrate WebSocket streaming by connecting to the backend WebSocket endpoint and implementing client-side consumers.

**Section sources**
- [websocket.py:1-800](file://api/websocket.py#L1-L800)

## Dependency Analysis
- Zero runtime dependencies: relies on native fetch.
- Build-time dependencies: TypeScript, tsup, Jest, and related tooling.
- Exports: CommonJS and ES modules with TypeScript declarations.

```mermaid
graph LR
Pkg["package.json"] --> Build["tsup (CJS/ESM/DTS)"]
Pkg --> Test["Jest"]
Pkg --> TS["TypeScript"]
Build --> Dist["dist/*"]
Test --> Tests["tests/*"]
```

**Diagram sources**
- [package.json:27-46](file://sdk-js/package.json#L27-L46)

**Section sources**
- [package.json:27-46](file://sdk-js/package.json#L27-L46)

## Performance Considerations
- Prefer batchCompute for higher throughput; the backend exhibits significant gains with larger batches.
- Use performancePriority to tune engine selection for speed, balance, or accuracy.
- Leverage health and benchmark endpoints to diagnose engine availability and performance.
- Use metrics for operational insights.

**Section sources**
- [client.ts:97-110](file://sdk-js/src/client.ts#L97-L110)
- [client.ts:122-132](file://sdk-js/src/client.ts#L122-L132)
- [client.ts:114-117](file://sdk-js/src/client.ts#L114-L117)

## Troubleshooting Guide
Common issues and resolutions:
- Network failures or timeouts: Ensure apiUrl is reachable and timeout is sufficient; inspect AbsoluteConnectionError details.
- Authentication failures (401): Verify licenseKey and ensure proper JWT usage for protected endpoints.
- License errors (403): Confirm license validity and quota; check RateLimitError for retry-after guidance.
- Rate limiting (429): Implement exponential backoff and reduce request frequency.
- Unexpected errors: Use health and benchmark endpoints to verify service status.

**Section sources**
- [http.ts:57-69](file://sdk-js/src/http.ts#L57-L69)
- [http.ts:87-121](file://sdk-js/src/http.ts#L87-L121)
- [client.test.ts:186-226](file://sdk-js/tests/client.test.ts#L186-L226)

## Conclusion
The JavaScript/TypeScript SDK provides a concise, strongly typed interface to the A.B.S.O.L.U.T.E. platform. It emphasizes zero dependencies, modern TypeScript, and robust error handling. By leveraging domain modules, batch compute, and diagnostic endpoints, developers can integrate high-performance quantum amplitude amplification into Node.js and browser applications with confidence.

## Appendices

### A. Browser Compatibility and Polyfills
- The SDK requires native fetch support. Modern browsers provide fetch; for legacy environments, include a fetch polyfill.
- Ensure AbortController is available; polyfill if needed for older browsers.

**Section sources**
- [http.ts:46-47](file://sdk-js/src/http.ts#L46-L47)

### B. Integration with React, Vue, Angular
- React: Use AbsoluteClient in hooks or effects; manage tokens and license keys in state.
- Vue: Integrate in composables; handle async/await in setup() or lifecycle hooks.
- Angular: Inject AbsoluteClient into services; subscribe to observables or use async/await in methods.

**Section sources**
- [README.md:421-446](file://README.md#L421-L446)

### C. Debugging Techniques
- Enable logging around HTTP requests and responses.
- Use health and metrics endpoints to validate connectivity and performance.
- Capture and log error details (statusCode, detail) for precise diagnosis.

**Section sources**
- [client.ts:114-137](file://sdk-js/src/client.ts#L114-L137)
- [errors.ts:5-17](file://sdk-js/src/errors.ts#L5-L17)