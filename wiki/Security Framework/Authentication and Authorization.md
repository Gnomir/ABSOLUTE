# Authentication and Authorization

<cite>
**Referenced Files in This Document**
- [auth.py](file://api/middleware/auth.py)
- [auth_impl.py](file://api/middleware/auth_impl.py)
- [jwt_auth.py](file://api/middleware/jwt_auth.py)
- [auth.py](file://api/routes/auth.py)
- [admin.py](file://api/routes/admin.py)
- [rate_limiter.py](file://api/middleware/rate_limiter.py)
- [license_checker.py](file://api/middleware/license_checker.py)
- [csrf_protection.py](file://api/middleware/csrf_protection.py)
- [security_headers.py](file://api/middleware/security_headers.py)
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

## Introduction
This document describes the authentication and authorization system for the A.B.S.O.L.U.T.E. platform. It covers:
- API key-based authentication with cryptographic validation and registry management
- Role-based access control (RBAC) for service-to-service and admin workflows
- JWT authentication with HS256 signing, token lifecycle, refresh mechanisms, and revocation
- Hybrid password hashing (SHA3-512 + bcrypt) for secure credential storage
- Admin key verification, privilege escalation, and audit logging
- Configuration options for API key expiration, revocation, and rate limiting integration
- Client-side authentication patterns, token management, and error handling
- Security considerations including token leakage prevention, replay attack protection, and secure credential transmission

## Project Structure
The authentication subsystem spans middleware and route modules:
- JWT authentication and RBAC: jwt_auth.py, auth.py, auth.py (routes)
- API key registry and audit logging: auth.py (middleware), auth_impl.py
- Rate limiting: rate_limiter.py
- License validation (quantum endpoints): license_checker.py
- CSRF protection and security headers: csrf_protection.py, security_headers.py
- Admin panel endpoints: admin.py

```mermaid
graph TB
subgraph "API Layer"
RAuth["Routes: /auth/*"]
RAdmin["Routes: /admin/*"]
end
subgraph "Middleware"
MWJWT["JWTAuthManager<br/>HS256, tokens, revocation"]
MWAPI["API Key Registry<br/>audit logging"]
MWRL["Rate Limiter"]
MWLC["License Checker"]
MWCSRF["CSRF Protection"]
MWSEC["Security Headers"]
end
RAuth --> MWJWT
RAuth --> MWRL
RAuth --> MWCSRF
RAuth --> MWSEC
RAdmin --> MWJWT
RAdmin --> MWRL
RAdmin --> MWLC
MWJWT --> MWAPI
```

**Diagram sources**
- [jwt_auth.py:64-711](file://api/middleware/jwt_auth.py#L64-L711)
- [auth.py:1-144](file://api/middleware/auth.py#L1-L144)
- [auth_impl.py:1-94](file://api/middleware/auth_impl.py#L1-L94)
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)

**Section sources**
- [jwt_auth.py:64-711](file://api/middleware/jwt_auth.py#L64-L711)
- [auth.py:1-144](file://api/middleware/auth.py#L1-L144)
- [auth_impl.py:1-94](file://api/middleware/auth_impl.py#L1-L94)
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)

## Core Components
- JWTAuthManager: production-grade JWT with HS256, refresh tokens, revocation, and hybrid password hashing (SHA3-512 + bcrypt). Manages in-memory cache and SQLite persistence for users.
- API key registry: cryptographic validation, expiration, revocation, and audit logging with bounded collections.
- Auth routes: login, refresh, logout, registration, profile, and password change with cookie-based token delivery and CSRF protections.
- Admin routes: admin verification via JWT claims and admin-only endpoints for license and user management.
- Rate limiter: per-tier sliding window with Redis-backed atomic operations and bounded memory fallback.
- License checker: blockchain and SQLite license validation with caching, brute-force protection, and tier propagation.
- CSRF protection: origin/referer validation and HMAC-signed CSRF tokens for unauthenticated state-changing requests.
- Security headers: standardized headers to mitigate common web vulnerabilities.

**Section sources**
- [jwt_auth.py:64-711](file://api/middleware/jwt_auth.py#L64-L711)
- [auth.py:50-144](file://api/middleware/auth.py#L50-L144)
- [auth_impl.py:36-94](file://api/middleware/auth_impl.py#L36-L94)
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)

## Architecture Overview
The system enforces layered authentication:
- API key-based auth for service-to-service and admin flows
- JWT-based auth for human users with refresh and revocation
- License validation for quantum endpoints
- Rate limiting and CSRF protection for resilience and safety
- Security headers for transport and content protection

```mermaid
sequenceDiagram
participant Client as "Client"
participant AuthRoute as "Auth Routes (/auth/*)"
participant JWT as "JWTAuthManager"
participant Cookies as "HttpOnly Cookies"
participant CSRF as "CSRF Middleware"
Client->>AuthRoute : POST /auth/login (user_id, password)
AuthRoute->>CSRF : Validate Origin/Referer or CSRF token
CSRF-->>AuthRoute : OK
AuthRoute->>JWT : verify_password()
JWT-->>AuthRoute : OK or error
AuthRoute->>JWT : generate_access_token(), generate_refresh_token()
JWT-->>AuthRoute : tokens
AuthRoute->>Cookies : set access_token (1h), refresh_token (30d)
AuthRoute-->>Client : {token_type, expires_in_seconds, csrf_token}
```

**Diagram sources**
- [auth.py:274-375](file://api/routes/auth.py#L274-L375)
- [jwt_auth.py:347-429](file://api/middleware/jwt_auth.py#L347-L429)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)

**Section sources**
- [auth.py:274-375](file://api/routes/auth.py#L274-L375)
- [jwt_auth.py:347-429](file://api/middleware/jwt_auth.py#L347-L429)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)

## Detailed Component Analysis

### JWT Authentication and Token Lifecycle
- HS256 signing with configurable secret key resolution (environment-driven) and strict production enforcement.
- Access tokens (24h) and refresh tokens (30d) with JTI and issuance/expiry claims.
- Revocation via Redis-backed set with local fallback and TTL alignment to remaining token lifetime.
- Refresh rotation with “already used” detection to mitigate theft scenarios.
- Hybrid password hashing: SHA3-512 pre-hash truncated to 72 bytes, then bcrypt with automatic salt.
- User store: SQLite persistence with in-memory cache and thread-safe updates.

```mermaid
classDiagram
class JWTAuthManager {
+generate_access_token(user_id, extra_claims)
+generate_refresh_token(user_id)
+verify_token(token)
+refresh_access_token(refresh_token)
+revoke_token(token)
+hash_password(password, rounds)
+verify_password(password, hashed)
+register_user(user_id, password, role)
+get_user_role(user_id)
}
```

**Diagram sources**
- [jwt_auth.py:64-711](file://api/middleware/jwt_auth.py#L64-L711)

**Section sources**
- [jwt_auth.py:64-711](file://api/middleware/jwt_auth.py#L64-L711)

### API Key-Based Authentication and Registry
- Cryptographic validation against a registry with metadata (role, tier, active, created_at, expires_at, usage counters).
- Audit logging with bounded list to prevent memory growth.
- Admin verification checks role membership.
- API key generation with expiration defaults and secure randomization.

```mermaid
flowchart TD
Start(["Incoming API Key"]) --> CheckEmpty["Check empty or blank"]
CheckEmpty --> |Empty| Deny401["401 Invalid credentials"]
CheckEmpty --> |Valid| Lookup["Lookup in registry"]
Lookup --> Found{"Key found?"}
Found --> |No| LogFail["Log audit attempt (fail)"] --> Deny401
Found --> |Yes| Active{"Active?"}
Active --> |No| LogFail2["Log audit attempt (revoked)"] --> Deny403["403 Forbidden"]
Active --> |Yes| ExpCheck{"Has expiry?"}
ExpCheck --> |No| LogPass["Log audit attempt (pass)"] --> Allow["Allow"]
ExpCheck --> |Yes| Expired{"Expired?"}
Expired --> |Yes| LogFail3["Log audit attempt (expired)"] --> Deny401
Expired --> |No| LogPass --> Allow
```

**Diagram sources**
- [auth.py:50-111](file://api/middleware/auth.py#L50-L111)

**Section sources**
- [auth.py:50-144](file://api/middleware/auth.py#L50-L144)
- [auth_impl.py:36-94](file://api/middleware/auth_impl.py#L36-L94)

### Admin Key Verification and Privilege Escalation
- Admin verification extracts JWT claims and checks role equality to “admin”.
- Admin routes enforce dependency-based verification and perform privileged operations (license/user management).

```mermaid
sequenceDiagram
participant Client as "Client"
participant AdminRoute as "Admin Route"
participant JWT as "JWTAuthManager"
participant Claims as "JWT Claims"
Client->>AdminRoute : GET /admin/...
AdminRoute->>JWT : get_current_user_from_request()
JWT-->>AdminRoute : payload (claims)
AdminRoute->>Claims : extract role
alt role != admin
AdminRoute-->>Client : 403 Admin privileges required
else role == admin
AdminRoute-->>Client : 200 OK (privileged action)
end
```

**Diagram sources**
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)
- [jwt_auth.py:685-712](file://api/middleware/jwt_auth.py#L685-L712)

**Section sources**
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)
- [jwt_auth.py:685-712](file://api/middleware/jwt_auth.py#L685-L712)

### Rate Limiting Integration
- Per-tier sliding window with Redis ZSET for atomic operations and bounded memory fallback.
- Tier selection derived from license context; public/auth endpoints default to generous limits.
- 429 responses with Retry-After headers; sensitive rate-limit headers omitted to reduce information leakage.

```mermaid
flowchart TD
Req(["Request"]) --> GetTier["Resolve tier from license context"]
GetTier --> CheckRedis{"Redis available?"}
CheckRedis --> |Yes| SWRedis["Atomic sliding window via ZADD/ZREM/ZCARD"]
CheckRedis --> |No| SWMemory["In-memory sliding window"]
SWRedis --> Allowed{"Within limit?"}
SWMemory --> Allowed
Allowed --> |No| Block["429 Too Many Requests"]
Allowed --> |Yes| Continue["Proceed to handler"]
```

**Diagram sources**
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)

**Section sources**
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)

### License Validation for Quantum Endpoints
- LicenseChecker validates keys against blockchain registry with SQLite fallback and caching.
- Brute-force protection with sliding window counters and blocking thresholds.
- Propagates tier to downstream rate limiter and quantum endpoints.

```mermaid
sequenceDiagram
participant Client as "Client"
participant LC as "LicenseChecker"
participant Cache as "Redis/BoundedDict"
participant Chain as "Blockchain Registry"
participant DB as "SQLite"
Client->>LC : Request with X-License-Key
LC->>Cache : Check cached license
alt cached
Cache-->>LC : license_info
else not cached
LC->>Chain : validate_license()
alt chain ok
Chain-->>LC : {valid : true, tier}
LC->>Cache : cache license_info
else chain fail
LC->>DB : _validate_license_sqlite()
alt sqlite ok
DB-->>LC : {valid : true, tier}
LC->>Cache : cache license_info
else sqlite fail
LC-->>Client : 403 Invalid/expired license
end
end
end
LC-->>Client : Pass with request.state.license
```

**Diagram sources**
- [license_checker.py:192-228](file://api/middleware/license_checker.py#L192-L228)
- [license_checker.py:461-542](file://api/middleware/license_checker.py#L461-L542)

**Section sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)

### CSRF Protection and Secure Cookie Handling
- Origin/Referer validation for unauthenticated state-changing requests.
- HMAC-signed CSRF tokens for explicit client-side validation.
- HttpOnly cookies for tokens with environment-driven secure flags and SameSite=Lax.
- Exemptions for known safe paths and Bearer-token-authenticated requests.

```mermaid
flowchart TD
In(["Incoming Request"]) --> Method{"Safe method?"}
Method --> |Yes| Pass1["Allow"]
Method --> |No| Exempt{"Exempt path?"}
Exempt --> |Yes| Pass2["Allow"]
Exempt --> |No| Bearer{"Bearer token + no cookies?"}
Bearer --> |Yes| Pass3["Allow"]
Bearer --> |No| CSRFHeader{"X-CSRF-Token?"}
CSRFHeader --> |Yes| Verify["HMAC verify token"]
Verify --> |OK| Pass4["Allow"]
Verify --> |Fail| Block["403 CSRF validation failed"]
CSRFHeader --> |No| Origin{"Origin or Referer allowed?"}
Origin --> |Yes| Pass5["Allow"]
Origin --> |No| Block
```

**Diagram sources**
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)

**Section sources**
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [auth.py:334-365](file://api/routes/auth.py#L334-L365)
- [auth.py:429-462](file://api/routes/auth.py#L429-L462)

### Security Headers
- Standardized headers to mitigate MIME sniffing, clickjacking, XSS, protocol downgrade, and referrer leakage.
- HSTS applied only for HTTPS traffic.

**Section sources**
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)

## Dependency Analysis
- JWTAuthManager depends on Redis cache for revocation and CSRF token storage; falls back to bounded in-memory structures.
- Auth routes depend on JWTAuthManager and CSRF middleware; rate limiter is integrated at the router level.
- Admin routes depend on JWTAuthManager for user verification and on license checker for quantum endpoints.
- LicenseChecker depends on Redis cache and blockchain registry; SQLite fallback for local environments.

```mermaid
graph LR
AuthRoutes["Auth Routes"] --> JWT["JWTAuthManager"]
AuthRoutes --> RL["RateLimiter"]
AuthRoutes --> CSRF["CSRF Middleware"]
AdminRoutes["Admin Routes"] --> JWT
AdminRoutes --> RL
AdminRoutes --> LC["LicenseChecker"]
JWT --> Redis["Redis Cache"]
JWT --> SQLite["SQLite Users DB"]
LC --> Redis
LC --> Chain["Blockchain Registry"]
LC --> SQLite2["SQLite License DB"]
```

**Diagram sources**
- [jwt_auth.py:122-166](file://api/middleware/jwt_auth.py#L122-L166)
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)
- [license_checker.py:461-542](file://api/middleware/license_checker.py#L461-L542)

**Section sources**
- [jwt_auth.py:122-166](file://api/middleware/jwt_auth.py#L122-L166)
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)
- [license_checker.py:461-542](file://api/middleware/license_checker.py#L461-L542)

## Performance Considerations
- Memory safety: bounded collections (BoundedDict, BoundedSet, BoundedList) cap growth and enforce eviction policies.
- Redis-backed atomic operations for rate limiting and revocation minimize contention and ensure correctness across workers.
- Hybrid password hashing avoids bcrypt’s 72-byte limit by truncating SHA3-512 output prior to bcrypt hashing.
- SQLite persistence ensures user credentials survive restarts; in-memory cache reduces DB load.
- Token revocation TTL aligns with remaining token lifetime to avoid stale entries.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- 401 Unauthorized on login/refresh: verify credentials and ensure Redis availability for revocation; check JWT_SECRET_KEY configuration in production.
- 403 Admin privileges required: confirm JWT claims include role=admin.
- 429 Too Many Requests: adjust tier limits or configure Redis for multi-worker rate limiting.
- License validation 503: enable license validation in production or configure blockchain/SQLite fallback.
- CSRF validation failed: set ALLOWED_ORIGINS and ensure Origin/Referer headers are present for unauthenticated state-changing requests.

**Section sources**
- [auth.py:291-375](file://api/routes/auth.py#L291-L375)
- [auth.py:394-462](file://api/routes/auth.py#L394-L462)
- [jwt_auth.py:494-536](file://api/middleware/jwt_auth.py#L494-L536)
- [admin.py:156-163](file://api/routes/admin.py#L156-L163)
- [rate_limiter.py:125-141](file://api/middleware/rate_limiter.py#L125-L141)
- [license_checker.py:142-151](file://api/middleware/license_checker.py#L142-L151)
- [csrf_protection.py:240-260](file://api/middleware/csrf_protection.py#L240-L260)

## Conclusion
A.B.S.O.L.U.T.E. employs a robust, layered authentication and authorization system:
- API keys for service-to-service and admin flows with cryptographic validation and audit logging
- JWT with HS256, refresh rotation, and Redis-backed revocation
- Hybrid password hashing for secure credential storage
- Admin verification via JWT claims and admin-only endpoints
- Integrated rate limiting, CSRF protection, and security headers
- License validation for quantum endpoints with caching and brute-force safeguards

This design balances security, scalability, and operational simplicity while providing clear configuration hooks for environment-specific behavior.