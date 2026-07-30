# WebSocket Real-time API

<cite>
**Referenced Files in This Document**
- [api/websocket.py](file://api/websocket.py)
- [api/gateway.py](file://api/gateway.py)
- [api/middleware/jwt_auth.py](file://api/middleware/jwt_auth.py)
- [api/middleware/license_checker.py](file://api/middleware/license_checker.py)
- [kernel/session_manager.py](file://kernel/session_manager.py)
- [kernel/types.py](file://kernel/types.py)
- [tests/integration/test_websocket.py](file://tests/integration/test_websocket.py)
- [sdk-js/src/client.ts](file://sdk-js/src/client.ts)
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
This document provides comprehensive WebSocket real-time API documentation for the A.B.S.O.L.U.T.E. system. It covers connection handling, authentication, message protocols, streaming services, and operational best practices. The WebSocket endpoint streams quantum computation results and system notifications in real time, with robust security, rate limiting, and lifecycle management.

## Project Structure
The WebSocket implementation centers around a dedicated manager and gateway endpoint, integrated with JWT authentication and license validation middleware. Supporting kernel components manage sessions and engine routing for computation results.

```mermaid
graph TB
subgraph "WebSocket Layer"
WS["WebSocket Endpoint<br/>/ws/stream"]
WSM["WebSocketManager"]
end
subgraph "Auth & Licensing"
JWT["JWTAuthManager"]
LIC["LicenseValidator"]
end
subgraph "Kernel & Engines"
SM["SessionManager"]
TYPES["Engine Types & Limits"]
end
WS --> WSM
WSM --> JWT
WSM --> LIC
WSM --> SM
SM --> TYPES
```

**Diagram sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)
- [api/websocket.py:59-886](file://api/websocket.py#L59-L886)
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [kernel/session_manager.py:66-620](file://kernel/session_manager.py#L66-L620)
- [kernel/types.py:15-170](file://kernel/types.py#L15-L170)

**Section sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)
- [api/websocket.py:59-886](file://api/websocket.py#L59-L886)

## Core Components
- WebSocketManager: Central manager for connection lifecycle, authentication, rate limiting, message validation, and broadcasting.
- WebSocket Endpoint: Validates Origin, extracts token, authenticates via JWT, and manages message loops.
- JWTAuthManager: Cryptographically signed JWT validation with token revocation and bounded caches.
- LicenseValidator: License key validation against blockchain or SQLite with brute-force protection and bounded caches.
- SessionManager: Tracks active sessions, enforces license-based limits, and maintains health/anomaly scoring.
- Engine Types: Defines engine routing thresholds and qubit limits for computation.

**Section sources**
- [api/websocket.py:59-886](file://api/websocket.py#L59-L886)
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [kernel/session_manager.py:66-620](file://kernel/session_manager.py#L66-L620)
- [kernel/types.py:15-170](file://kernel/types.py#L15-L170)

## Architecture Overview
The WebSocket endpoint enforces strict origin validation and mandatory JWT authentication. Upon successful authentication, the manager tracks the connection, applies rate limits, validates and sanitizes messages, and streams computation progress and results.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Gateway as "WebSocket Endpoint"
participant JWT as "JWTAuthManager"
participant WSM as "WebSocketManager"
Client->>Gateway : "Connect /ws/stream?client_id=ID&token=TOKEN"
Gateway->>Gateway : "Validate Origin header"
Gateway->>JWT : "verify_token(TOKEN)"
JWT-->>Gateway : "Decoded payload (user_id)"
Gateway->>WSM : "connect(websocket, client_id, jwt_token=TOKEN)"
WSM-->>Gateway : "Accepted"
Gateway-->>Client : "Connected"
loop "Message Loop"
Client->>Gateway : "Send JSON message"
Gateway->>WSM : "receive_message(client_id, websocket)"
WSM-->>Gateway : "Validated message"
Gateway-->>Client : "Echo/Processed response"
end
Gateway->>WSM : "disconnect(client_id)"
WSM-->>Gateway : "Cleanup complete"
```

**Diagram sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)
- [api/middleware/jwt_auth.py:440-480](file://api/middleware/jwt_auth.py#L440-L480)
- [api/websocket.py:344-524](file://api/websocket.py#L344-L524)

## Detailed Component Analysis

### WebSocket Endpoint and Connection Handling
- Origin validation: Rejects connections from non-allowed origins.
- Authentication: Requires a valid JWT token via Authorization header or query parameter.
- Client ID validation: Enforces alphanumeric, underscore, and hyphen format.
- Connection acceptance: Uses WebSocketManager to track and initialize metadata.

```mermaid
flowchart TD
Start(["Incoming WebSocket"]) --> Origin["Extract Origin header"]
Origin --> Allowed{"Origin allowed?"}
Allowed --> |No| Close4003["Close 4003: Origin not allowed"]
Allowed --> |Yes| Token["Extract token (header or query)"]
Token --> HasToken{"Token present?"}
HasToken --> |No| Close4003b["Close 4003: Token required"]
HasToken --> |Yes| Verify["Verify JWT token"]
Verify --> Verified{"Valid?"}
Verified --> |No| Close4001["Close 4001: Invalid token"]
Verified --> |Yes| CID["Validate client_id format"]
CID --> CIDOK{"Format OK?"}
CIDOK --> |No| Close4002["Close 4002: Invalid client_id"]
CIDOK --> |Yes| Accept["Accept connection via WebSocketManager"]
Accept --> Loop["Message loop: receive/send"]
Loop --> Disconnect["Graceful disconnect"]
```

**Diagram sources**
- [api/gateway.py:499-564](file://api/gateway.py#L499-L564)

**Section sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)

### WebSocketManager: Security, Rate Limiting, and Lifecycle
- Connection limits: Enforced via BoundedDict with eviction policy.
- Authentication: JWT + License requirement for all connections.
- Rate limiting: Sliding window per client; connection attempt rate limiting per IP.
- Message validation: Size limits, type whitelist, and sanitization.
- Broadcasting: Validates once, rate-limits per client, cleans up failed connections.
- Cleanup: Periodic stale connection cleanup and immediate cleanup on disconnect.

```mermaid
classDiagram
class WebSocketManager {
+connect(websocket, client_id, jwt_token, license_key)
+receive_message(client_id, websocket) Dict
+send_message(client_id, message)
+broadcast(message)
+stream_computation(client_id, computation_func, ...)
+disconnect(client_id)
+get_active_connections() int
+get_connection_stats() Dict
+cleanup_task()
-_check_connection_limit()
-_validate_client_authenticated(client_id, jwt_token, license_key) bool
-_check_rate_limit(client_id) bool
-_check_connection_rate_limit(client_ip) bool
-_validate_message(message) Dict
-_sanitize_message_content(obj, depth, max_depth)
-_cleanup_stale_connections()
}
```

**Diagram sources**
- [api/websocket.py:59-886](file://api/websocket.py#L59-L886)

**Section sources**
- [api/websocket.py:59-886](file://api/websocket.py#L59-L886)

### JWT Authentication Integration
- Token verification: HS256 signature verification with expiration and revocation checks.
- Revocation store: Redis-backed with local fallback; bounded sets/dicts to prevent memory growth.
- User store: SQLite persistence with in-memory cache and thread-safe access.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Gateway as "WebSocket Endpoint"
participant JWT as "JWTAuthManager"
participant Redis as "Redis Cache"
Client->>Gateway : "Connect with Authorization : Bearer <token>"
Gateway->>JWT : "verify_token(token)"
JWT->>Redis : "Check revocation (keyed by token hash)"
Redis-->>JWT : "Exists?"
alt "Token revoked"
JWT-->>Gateway : "HTTPException : revoked/expired"
Gateway-->>Client : "Close 4001"
else "Token valid"
JWT-->>Gateway : "Decoded payload"
Gateway-->>Client : "Proceed to connect"
end
```

**Diagram sources**
- [api/middleware/jwt_auth.py:440-537](file://api/middleware/jwt_auth.py#L440-L537)
- [api/gateway.py:528-541](file://api/gateway.py#L528-L541)

**Section sources**
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)

### License Validation and Origin Enforcement
- LicenseValidator: Validates license keys against blockchain or SQLite, with brute-force protection and bounded caches.
- Origin enforcement: WebSocket endpoint validates Origin header against ALLOWED_ORIGINS environment variable.
- Test mode: Integration tests disable license validation and rate limiting for controlled scenarios.

```mermaid
flowchart TD
Req["HTTP Request"] --> CheckEnv{"ENABLE_LICENSE_VALIDATION?"}
CheckEnv --> |Disabled & Test Mode| PassThrough["Pass through (test mode)"]
CheckEnv --> |Enabled| PathCheck{"Quantum endpoint?"}
PathCheck --> |No| Next["Call next handler"]
PathCheck --> |Yes| Extract["Extract X-License-Key"]
Extract --> ValidKey{"License key present?"}
ValidKey --> |No| Deny401["401 License required"]
ValidKey --> |Yes| CacheCheck["Check cache (BoundedDict)"]
CacheCheck --> Cached{"Cached and valid?"}
Cached --> |Yes| Next
Cached --> |No| Validate["Validate via blockchain/SQLite"]
Validate --> Valid{"Valid?"}
Valid --> |No| Deny403["403 Invalid/expired license"]
Valid --> |Yes| Cache["Cache license info"] --> Next
```

**Diagram sources**
- [api/middleware/license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

**Section sources**
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [api/gateway.py:499-511](file://api/gateway.py#L499-L511)
- [tests/integration/test_websocket.py:23-29](file://tests/integration/test_websocket.py#L23-L29)

### Session Management and Engine Routing
- SessionManager: Tracks sessions, enforces license-based limits, and maintains health/anomaly scoring.
- Engine Types: Defines routing thresholds and qubit limits for Rust Native, WASM Log-Scalar, and WASM Unlimited engines.

```mermaid
classDiagram
class SessionManager {
+create_session(license_key, license_tier, ip_address, user_agent) str
+get_session(session_id) Session
+update_computation_stats(session_id, computation) bool
+close_session(session_id) bool
+cleanup_expired_sessions() int
+get_active_session_count() int
+get_session_stats(session_id) Dict
+should_cleanup() bool
+update_session_health(session_id)
+get_active_sessions_by_license(license_key) List
}
class EngineType {
<<enumeration>>
+RUST_NATIVE
+WASM_LOG_TENSOR
+WASM_UNLIMITED
}
class LicenseTier {
<<enumeration>>
+STARTER
+PROFESSIONAL
+ENTERPRISE
+UNLIMITED
}
SessionManager --> EngineType : "uses"
SessionManager --> LicenseTier : "enforces"
```

**Diagram sources**
- [kernel/session_manager.py:66-620](file://kernel/session_manager.py#L66-L620)
- [kernel/types.py:15-170](file://kernel/types.py#L15-L170)

**Section sources**
- [kernel/session_manager.py:66-620](file://kernel/session_manager.py#L66-L620)
- [kernel/types.py:15-170](file://kernel/types.py#L15-L170)

## Dependency Analysis
The WebSocket layer depends on JWT authentication and license validation middleware, and integrates with kernel components for session tracking and engine routing.

```mermaid
graph TB
GW["api/gateway.py"]
WS["api/websocket.py"]
JWT["api/middleware/jwt_auth.py"]
LIC["api/middleware/license_checker.py"]
SM["kernel/session_manager.py"]
TYPES["kernel/types.py"]
GW --> WS
WS --> JWT
WS --> LIC
WS --> SM
SM --> TYPES
```

**Diagram sources**
- [api/gateway.py:32-34](file://api/gateway.py#L32-L34)
- [api/websocket.py:29-34](file://api/websocket.py#L29-L34)
- [kernel/session_manager.py](file://kernel/session_manager.py#L40)

**Section sources**
- [api/gateway.py:32-34](file://api/gateway.py#L32-L34)
- [api/websocket.py:29-34](file://api/websocket.py#L29-L34)

## Performance Considerations
- Connection limits: MAX_CONNECTIONS caps concurrent connections to prevent resource exhaustion.
- Message size limits: MAX_MESSAGE_SIZE prevents oversized payloads.
- Rate limiting: Sliding window per client and connection attempt limits protect against abuse.
- Bounded collections: BoundedDict/BoundedSet with TTL and eviction policies prevent memory leaks.
- Cleanup tasks: Periodic stale connection cleanup and immediate cleanup on disconnect.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Connection rejected with 4003: Origin not allowed. Ensure Origin is included in ALLOWED_ORIGINS.
- Connection rejected with 4003: Authentication token required. Provide a valid JWT via Authorization header.
- Connection rejected with 4001: Invalid authentication token. Verify token signature and expiration.
- Connection rejected with 4002: Invalid client_id format. Use alphanumeric, underscore, and hyphen only.
- Rate limit exceeded: Slow down message frequency; the manager sends a direct error message and disconnects if exceeded repeatedly.
- Stale connections: The manager periodically removes connections exceeding CONNECTION_TIMEOUT.

**Section sources**
- [api/gateway.py:499-564](file://api/gateway.py#L499-L564)
- [api/websocket.py:344-524](file://api/websocket.py#L344-L524)
- [api/websocket.py:865-882](file://api/websocket.py#L865-L882)

## Conclusion
The WebSocket API provides a secure, scalable, and efficient real-time streaming platform for quantum computation results. With strict authentication, origin validation, bounded memory usage, and comprehensive rate limiting, it ensures reliable operation under load while maintaining strong security guarantees.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### WebSocket Endpoint Specifications
- Path: /ws/stream
- Required headers: Authorization: Bearer <JWT_TOKEN>
- Query parameters:
  - client_id: Unique client identifier (alphanumeric, underscore, hyphen)
  - token: JWT token (deprecated; prefer Authorization header)
- Origin validation: Must match ALLOWED_ORIGINS environment variable.

**Section sources**
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)

### Authentication Methods
- JWT token: Required for all connections; validated via HS256 signature.
- License key: Optional for WebSocket connections; JWT + License enforced for all connections.
- Token revocation: Redis-backed with local fallback; bounded storage prevents memory growth.

**Section sources**
- [api/middleware/jwt_auth.py:440-537](file://api/middleware/jwt_auth.py#L440-L537)
- [api/websocket.py:145-231](file://api/websocket.py#L145-L231)

### Message Formats and Event Types
Allowed message types:
- computation_start
- computation_progress
- computation_complete
- computation_error
- ping
- pong
- heartbeat

Message validation:
- Size limit: MAX_MESSAGE_SIZE
- Type whitelist: ALLOWED_MESSAGE_TYPES
- Sanitization: XSS and injection prevention for string values
- Error handling: Secure error messages without stack traces

**Section sources**
- [api/websocket.py:46-54](file://api/websocket.py#L46-L54)
- [api/websocket.py:582-626](file://api/websocket.py#L582-L626)

### Streaming Services and Examples
- Computation streaming: The manager emits start, progress, and completion messages during async computation.
- Broadcast: Sends validated messages to all connected clients with per-client rate limiting.
- Graceful disconnect: Removes client from active connections and metadata; cleans up rate limiter entries.

**Section sources**
- [api/websocket.py:760-838](file://api/websocket.py#L760-L838)
- [api/websocket.py:719-758](file://api/websocket.py#L719-L758)

### Connection Lifecycle Management
- Acceptance: Validates origin, token, and client_id; initializes metadata and rate limit trackers.
- Activity tracking: Updates last activity timestamps on send/receive.
- Cleanup: Periodic stale connection removal and immediate cleanup on disconnect.

**Section sources**
- [api/websocket.py:344-524](file://api/websocket.py#L344-L524)
- [api/websocket.py:865-882](file://api/websocket.py#L865-L882)

### Heartbeat and Monitoring
- Heartbeat mechanism: Clients can send ping/heartbeat messages; echo responses indicate liveness.
- Health endpoint: Provides WebSocket connection count and kernel statistics.

**Section sources**
- [api/gateway.py:499-564](file://api/gateway.py#L499-L564)
- [api/gateway.py:397-455](file://api/gateway.py#L397-L455)

### Security Considerations
- Origin validation: Prevents CSRF by restricting allowed origins.
- Token validation: Cryptographic signature verification with expiration and revocation checks.
- Message validation: Size limits, type whitelisting, and sanitization prevent injection and memory exhaustion.
- Rate limiting: Sliding window and connection attempt limits mitigate abuse.
- Credential handling: Raw credentials are not stored; only hashes are retained for metadata.

**Section sources**
- [api/gateway.py:499-511](file://api/gateway.py#L499-L511)
- [api/middleware/jwt_auth.py:440-537](file://api/middleware/jwt_auth.py#L440-L537)
- [api/websocket.py:422-496](file://api/websocket.py#L422-L496)

### Rate Limiting for Streaming Connections
- Per-client message rate: 60 messages per minute (sliding window).
- Connection attempt rate: 10 attempts per minute per IP.
- Enforcement: Atomic checks with locks to prevent race conditions.
- Direct error delivery: On rate limit exceed, sends a targeted error message to the client.

**Section sources**
- [api/websocket.py:37-45](file://api/websocket.py#L37-L45)
- [api/websocket.py:233-274](file://api/websocket.py#L233-L274)
- [api/websocket.py:301-342](file://api/websocket.py#L301-L342)
- [api/websocket.py:685-703](file://api/websocket.py#L685-L703)

### Client Implementation Guidelines
- Browser: Use WebSocket API with Authorization header containing Bearer token.
- Node.js: Use WebSocket libraries supporting Authorization headers; pass token via headers.
- SDK usage: The JavaScript SDK demonstrates HTTP transport; adapt WebSocket usage similarly.

**Section sources**
- [sdk-js/src/client.ts:41-69](file://sdk-js/src/client.ts#L41-L69)
- [tests/integration/test_websocket.py:129-171](file://tests/integration/test_websocket.py#L129-L171)

### Event-Driven Architecture and Real-time Synchronization
- Event types: computation_start, computation_progress, computation_complete, computation_error.
- Synchronization: Clients receive ordered progress updates; broadcast enables system-wide notifications.
- Session integration: Kernel session tracking aligns with WebSocket connections for resource accounting.

**Section sources**
- [api/websocket.py:760-838](file://api/websocket.py#L760-L838)
- [kernel/session_manager.py:294-339](file://kernel/session_manager.py#L294-L339)