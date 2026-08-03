# Rate Limiting and Protection

<cite>
**Referenced Files in This Document**
- [rate_limiter.py](file://api/middleware/rate_limiter.py)
- [csrf_protection.py](file://api/middleware/csrf_protection.py)
- [csrf_middleware.py](file://api/middleware/csrf_middleware.py)
- [security_headers.py](file://api/middleware/security_headers.py)
- [performance_monitor.py](file://api/middleware/performance_monitor.py)
- [redis_cache.py](file://core/redis_cache.py)
- [validators.py](file://utils/validators.py)
- [gateway.py](file://api/gateway.py)
- [auth.py](file://api/routes/auth.py)
- [settings.py](file://config/settings.py)
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [prometheus.yml](file://monitoring/prometheus.yml)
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
This document explains the rate limiting and protection subsystems of the A.B.S.O.L.U.T.E. platform. It covers:
- Redis-backed sliding window rate limiter with per-tier limits and Redis persistence
- CSRF protection middleware with Origin/Referer validation and token mechanisms
- Security header configuration (including CSP, X-Frame-Options, X-Content-Type-Options, HSTS)
- Performance monitoring middleware for request metrics and latency
- Trusted-proxy IP extraction for accurate client IP detection behind load balancers
- Configuration examples for rate tiers, CSRF token lifetimes, and security policies
- Integration with Redis cluster deployment, monitoring/alerting for rate limit violations, and troubleshooting

## Project Structure
The protection and monitoring features are implemented as FastAPI middleware and route handlers, integrated into the API gateway. Key modules:
- Rate limiting: middleware that uses Redis for distributed counters
- CSRF protection: middleware validating Origin/Referer and optional X-CSRF-Token
- Security headers: middleware adding protective headers to responses
- Performance monitoring: middleware collecting request metrics and latency
- Trusted proxy extraction: utility to derive real client IP from headers when proxied
- Redis cache: centralized Redis client with fallback and health checks
- Gateway: registers middleware in the correct order and exposes metrics endpoints
- Auth routes: demonstrate CSRF token storage and rotation

```mermaid
graph TB
subgraph "API Gateway"
GW[gateway.py]
RL[rate_limiter.py]
CSRF[csrf_protection.py]
SEC[security_headers.py]
PERF[performance_monitor.py]
end
subgraph "Utilities"
VAL[validators.py]
end
subgraph "Core"
RC[redis_cache.py]
end
subgraph "Routes"
AUTH[auth.py]
end
GW --> SEC
GW --> PERF
GW --> CSRF
GW --> RL
RL --> RC
CSRF --> AUTH
VAL --> RL
```

**Diagram sources**
- [gateway.py:222-278](file://api/gateway.py#L222-L278)
- [rate_limiter.py:31-92](file://api/middleware/rate_limiter.py#L31-L92)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)
- [redis_cache.py:20-68](file://core/redis_cache.py#L20-L68)
- [validators.py:21-61](file://utils/validators.py#L21-L61)
- [auth.py:98-191](file://api/routes/auth.py#L98-L191)

**Section sources**
- [gateway.py:222-278](file://api/gateway.py#L222-L278)

## Core Components
- Redis-backed sliding window rate limiter: per-tier limits with Redis sorted sets and in-memory fallback
- CSRF protection middleware: Origin/Referer validation plus optional X-CSRF-Token header
- Security headers middleware: adds protective headers and HSTS when served over HTTPS
- Performance monitoring middleware: records request counts, error rates, and latency percentiles
- Trusted-proxy IP extraction: safely resolves client IP from X-Real-IP/X-Forwarded-For when proxied

**Section sources**
- [rate_limiter.py:31-92](file://api/middleware/rate_limiter.py#L31-L92)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)
- [validators.py:21-61](file://utils/validators.py#L21-L61)

## Architecture Overview
The middleware pipeline is registered in a specific order to ensure correct dependency resolution. The license validator populates request state with tier information, enabling the rate limiter and CSRF protection to behave appropriately for different client types.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Sec as "SecurityHeadersMiddleware"
participant Perf as "PerformanceMonitoringMiddleware"
participant CSRF as "csrf_protection_middleware"
participant RL as "RateLimiter"
participant Lic as "license_validator"
participant Handler as "Endpoint Handler"
Client->>Sec : HTTP Request
Sec->>Perf : Dispatch
Perf->>CSRF : Dispatch
CSRF->>RL : Dispatch
RL->>Lic : Dispatch
Lic-->>RL : request.state.license (tier)
RL-->>CSRF : Allow/Deny (429)
CSRF-->>Handler : Allow/Deny (403)
Handler-->>Client : Response (+Security Headers)
```

**Diagram sources**
- [gateway.py:222-278](file://api/gateway.py#L222-L278)
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [security_headers.py:35-80](file://api/middleware/security_headers.py#L35-L80)

## Detailed Component Analysis

### Redis-Backed Sliding Window Rate Limiter
- Purpose: Protect against DoS by enforcing per-tier request quotas within a 1-minute window
- Backend: Redis sorted set with atomic ZADD/ZREMRANGEBYSCORE/ZCARD operations; falls back to in-memory BoundedDict when Redis is unavailable
- Limits: Starter, Professional, Enterprise, Unlimited tiers; configurable per environment
- Reset timing: Accurate Retry-After derived from the oldest in-window timestamp
- Headers: X-RateLimit-Reset exposed on successful responses; sensitive quota headers omitted to avoid information leakage

```mermaid
flowchart TD
Start(["Request"]) --> GetTier["Resolve license tier<br/>from request.state"]
GetTier --> GetIP["Extract real client IP<br/>via trusted proxy rules"]
GetIP --> CheckRedis{"Redis available?"}
CheckRedis --> |Yes| SWRedis["Atomic sliding window:<br/>clean window, count, add, expire"]
CheckRedis --> |No| SWMemory["In-memory sliding window:<br/>filter old timestamps,<br/>append current"]
SWRedis --> Allowed{"Within limit?"}
SWMemory --> Allowed
Allowed --> |No| Block["Return 429 with Retry-After"]
Allowed --> |Yes| Next["Call next handler"]
Next --> AddHeader["Set X-RateLimit-Reset"]
AddHeader --> End(["Response"])
Block --> End
```

**Diagram sources**
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [rate_limiter.py:171-206](file://api/middleware/rate_limiter.py#L171-L206)
- [rate_limiter.py:211-236](file://api/middleware/rate_limiter.py#L211-L236)
- [rate_limiter.py:253-284](file://api/middleware/rate_limiter.py#L253-L284)
- [validators.py:21-61](file://utils/validators.py#L21-L61)

**Section sources**
- [rate_limiter.py:31-92](file://api/middleware/rate_limiter.py#L31-L92)
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [rate_limiter.py:171-206](file://api/middleware/rate_limiter.py#L171-L206)
- [rate_limiter.py:211-236](file://api/middleware/rate_limiter.py#L211-L236)
- [rate_limiter.py:241-284](file://api/middleware/rate_limiter.py#L241-L284)
- [redis_cache.py:20-68](file://core/redis_cache.py#L20-L68)
- [validators.py:21-61](file://utils/validators.py#L21-L61)

### CSRF Protection Middleware
- Strategy: Origin/Referer validation for state-changing requests; Bearer-authenticated requests are inherently CSRF-safe; optional X-CSRF-Token header validated via HMAC
- Allowed origins: Configured via environment variable; enforced for unauthenticated mutating requests
- Exemptions: Health/docs/metrics and selected industry endpoints that authenticate via license key rather than Bearer tokens
- Token lifecycle: Generated per session and stored server-side; supports rotation on refresh

```mermaid
flowchart TD
Start(["HTTP Request"]) --> Method{"Safe method?"}
Method --> |Yes| Pass1["Allow"]
Method --> |No| PathExempt{"Exempt path?"}
PathExempt --> |Yes| Pass2["Allow"]
PathExempt --> |No| Bearer{"Bearer token present<br/>and no cookies?"}
Bearer --> |Yes| Pass3["Allow"]
Bearer --> |No| TokenHdr{"X-CSRF-Token header?"}
TokenHdr --> |Yes| Verify["Verify HMAC signature<br/>with session_id"]
Verify --> |Valid| Pass4["Allow"]
Verify --> |Invalid| Deny1["403 CSRF invalid token"]
TokenHdr --> |No| Origin{"Origin header present?"}
Origin --> |Yes| CheckOrigin{"Allowed?"}
CheckOrigin --> |Yes| Pass5["Allow"]
CheckOrigin --> |No| Deny2["403 Origin not allowed"]
Origin --> |No| Referer{"Referer header present?"}
Referer --> |Yes| CheckReferer{"Referer origin allowed?"}
CheckReferer --> |Yes| Pass6["Allow"]
CheckReferer --> |No| Deny3["403 Referer not allowed"]
Referer --> |No| Deny4["403 Missing Origin/Referer"]
Pass1 --> End(["Response"])
Pass2 --> End
Pass3 --> End
Pass4 --> End
Pass5 --> End
Pass6 --> End
Deny1 --> End
Deny2 --> End
Deny3 --> End
Deny4 --> End
```

**Diagram sources**
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [auth.py:98-191](file://api/routes/auth.py#L98-L191)

**Section sources**
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [auth.py:98-191](file://api/routes/auth.py#L98-L191)

### Security Headers Middleware
- Adds protective headers to all responses:
  - X-Content-Type-Options: nosniff
  - X-Frame-Options: DENY
  - X-XSS-Protection: 1; mode=block
  - Referrer-Policy: strict-origin-when-cross-origin
  - Permissions-Policy: restricts sensors/camera/microphone
  - HSTS: max-age=31536000; includeSubDomains when served over HTTPS
  - Content-Security-Policy: restrictive policy
  - Removes Server header to reduce fingerprinting

**Section sources**
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)

### Performance Monitoring Middleware
- Collects:
  - Total requests per endpoint
  - Error counts and error rates
  - Response time statistics (avg, min, max, p95)
  - Slow request logging threshold
- Exposes X-Response-Time header and a JSON metrics endpoint for dashboards

**Section sources**
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)

### Trusted Proxy IP Extraction
- Safely resolves the real client IP by trusting proxy headers only when the immediate TCP peer is within configured trusted CIDRs
- Supports X-Real-IP and X-Forwarded-For; defaults to RFC 1918 ranges plus loopback

**Section sources**
- [validators.py:21-61](file://utils/validators.py#L21-L61)

## Dependency Analysis
- Rate limiter depends on Redis cache for distributed counters and on trusted IP extraction for accurate client identification
- CSRF protection depends on license state to distinguish machine-to-machine vs browser sessions and on allowed origins configuration
- Security headers are applied globally to all responses
- Performance monitoring is independent and augments request metrics
- Auth routes provide CSRF token storage and rotation for browser sessions

```mermaid
graph LR
VAL["validators.py:get_real_client_ip"] --> RL["rate_limiter.py"]
RC["redis_cache.py"] --> RL
GW["gateway.py"] --> SEC["security_headers.py"]
GW --> PERF["performance_monitor.py"]
GW --> CSRF["csrf_protection.py"]
GW --> RL
AUTH["auth.py:_csrf_store"] --> CSRF
```

**Diagram sources**
- [rate_limiter.py:108-121](file://api/middleware/rate_limiter.py#L108-L121)
- [redis_cache.py:20-68](file://core/redis_cache.py#L20-L68)
- [validators.py:21-61](file://utils/validators.py#L21-L61)
- [gateway.py:222-278](file://api/gateway.py#L222-L278)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [auth.py:98-191](file://api/routes/auth.py#L98-L191)

**Section sources**
- [rate_limiter.py:31-92](file://api/middleware/rate_limiter.py#L31-L92)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)
- [redis_cache.py:20-68](file://core/redis_cache.py#L20-L68)
- [validators.py:21-61](file://utils/validators.py#L21-L61)
- [gateway.py:222-278](file://api/gateway.py#L222-L278)
- [auth.py:98-191](file://api/routes/auth.py#L98-L191)

## Performance Considerations
- Redis sliding window operations are atomic and efficient; ensure Redis is reachable to avoid in-memory fallback
- In-memory fallback uses BoundedDict with LRU eviction and TTL to prevent memory exhaustion
- Trusted proxy extraction avoids expensive parsing when headers are not trusted
- Performance monitoring maintains rolling windows and computes quantiles efficiently

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Redis connectivity problems:
  - Symptoms: Rate limiter falls back to in-memory; counters not shared across workers
  - Resolution: Configure REDIS_URL and ensure network access; monitor health via cache health checks
- Incorrect client IP:
  - Symptoms: Rate limits appear to apply to proxies instead of clients
  - Resolution: Set TRUSTED_PROXY_CIDRS to include your load balancer/proxy networks
- CSRF failures:
  - Symptoms: 403 errors on unauthenticated mutating requests
  - Resolution: Ensure ALLOWED_ORIGINS is set; verify Origin/Referer headers; use X-CSRF-Token for programmatic clients
- HSTS not applied:
  - Symptoms: Mixed content warnings or downgrade attempts
  - Resolution: Serve via HTTPS and ensure x-forwarded-proto is set by your reverse proxy
- Excessive 429 responses:
  - Symptoms: Clients frequently blocked
  - Resolution: Adjust tier limits; review client behavior; monitor rate limit violation alerts

**Section sources**
- [redis_cache.py:292-324](file://core/redis_cache.py#L292-L324)
- [rate_limiter.py:63-81](file://api/middleware/rate_limiter.py#L63-L81)
- [validators.py:21-61](file://utils/validators.py#L21-L61)
- [csrf_protection.py:110-129](file://api/middleware/csrf_protection.py#L110-L129)
- [security_headers.py:60-68](file://api/middleware/security_headers.py#L60-L68)
- [alert_rules.yml:152-161](file://monitoring/alert_rules.yml#L152-L161)

## Conclusion
The A.B.S.O.L.U.T.E. platform implements robust, layered protections:
- Distributed rate limiting with Redis-backed sliding windows and per-tier quotas
- CSRF mitigation via Origin/Referer validation and optional signed tokens
- Strong security headers and HSTS enforcement
- Comprehensive performance monitoring with percentile metrics
- Accurate client IP detection behind proxies
These controls integrate seamlessly with Redis clusters and monitoring/alerting stacks to provide production-grade resilience and observability.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Configuration Examples

- Rate limiting tiers (per environment):
  - Starter: 10/minute
  - Professional: 100/minute
  - Enterprise: 500/minute
  - Unlimited: 10,000/minute (for internal or special clients)
  - Behavior: Tier resolved from request.state.license; public/auth endpoints default to professional-equivalent limits

- Trusted proxy CIDRs:
  - Default: RFC 1918 ranges plus loopback
  - Override via TRUSTED_PROXY_CIDRS environment variable (comma-separated CIDR list)

- CSRF allowed origins:
  - Configure ALLOWED_ORIGINS environment variable (comma-separated)
  - Development defaults are provided when unset; production requires explicit configuration

- Security headers policy:
  - X-Content-Type-Options: nosniff
  - X-Frame-Options: DENY
  - X-XSS-Protection: 1; mode=block
  - Referrer-Policy: strict-origin-when-cross-origin
  - Permissions-Policy: geolocation=(), microphone=(), camera=()
  - HSTS: max-age=31536000; includeSubDomains (HTTPS only)
  - Content-Security-Policy: restrictive default
  - Server header removed

- Performance monitoring thresholds:
  - Slow request threshold: 1000 ms by default
  - Metrics endpoint: /metrics/performance returns aggregated statistics per endpoint

- Redis integration:
  - Use REDIS_URL for connection; health checks available via cache health API
  - Multi-worker deployments require Redis for consistent CSRF token storage and rate limiting

**Section sources**
- [rate_limiter.py:48-61](file://api/middleware/rate_limiter.py#L48-L61)
- [rate_limiter.py:108-121](file://api/middleware/rate_limiter.py#L108-L121)
- [validators.py:17-18](file://utils/validators.py#L17-L18)
- [csrf_protection.py:110-129](file://api/middleware/csrf_protection.py#L110-L129)
- [security_headers.py:43-78](file://api/middleware/security_headers.py#L43-L78)
- [performance_monitor.py:106-116](file://api/middleware/performance_monitor.py#L106-L116)
- [redis_cache.py:292-324](file://core/redis_cache.py#L292-L324)

### Monitoring and Alerting for Rate Limit Violations
- Prometheus metrics:
  - Exposed via /metrics endpoint; use Grafana dashboards for visualization
- Alert rules:
  - RateLimitViolationsBurst: triggers when rate limit violations exceed a threshold
  - RedisDown: warns when Redis is unreachable (affects distributed rate limiting and CSRF token storage)
  - HighErrorRate/CriticalErrorRate: general error rate monitoring
- Alertmanager:
  - Integrated with Prometheus; configure receivers for notifications

**Section sources**
- [gateway.py:391-396](file://api/gateway.py#L391-L396)
- [gateway.py:457-474](file://api/gateway.py#L457-L474)
- [alert_rules.yml:152-161](file://monitoring/alert_rules.yml#L152-L161)
- [prometheus.yml:22-24](file://monitoring/prometheus.yml#L22-L24)