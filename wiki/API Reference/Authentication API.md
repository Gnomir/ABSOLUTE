# Authentication API

<cite>
**Referenced Files in This Document**
- [auth.py](file://api/routes/auth.py)
- [jwt_auth.py](file://api/middleware/jwt_auth.py)
- [csrf_protection.py](file://api/middleware/csrf_protection.py)
- [security_headers.py](file://api/middleware/security_headers.py)
- [license_checker.py](file://api/middleware/license_checker.py)
- [piracy_detector.py](file://api/middleware/piracy_detector.py)
- [rate_limiter.py](file://api/middleware/rate_limiter.py)
- [websocket.py](file://api/websocket.py)
- [two_factor_auth.py](file://license_server/two_factor_auth.py)
- [client.ts](file://sdk-js/src/client.ts)
- [http.ts](file://sdk-js/src/http.ts)
- [client.py](file://sdk-python/absolute_sdk/client.py)
- [_http.py](file://sdk-python/absolute_sdk/_http.py)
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
This document provides comprehensive API documentation for authentication endpoints, focusing on login, logout, registration, password reset, and two-factor authentication (2FA) workflows. It explains JWT token management, CSRF protection, security headers, and the middleware stack including license validation, rate limiting, and piracy detection. It also covers WebSocket authentication requirements and client implementation guidelines for browser and SDK clients.

## Project Structure
Authentication endpoints are implemented in the API routes and supported by middleware for JWT, CSRF, rate limiting, license validation, and security headers. The WebSocket layer enforces unified JWT + license authentication. SDK clients encapsulate HTTP transport and error handling.

```mermaid
graph TB
subgraph "API Layer"
RAuth["Routes: /api/v1/auth/*"]
MWJWT["JWT Auth Manager"]
MWCSRF["CSRF Protection"]
MWRL["Rate Limiter"]
MWLicense["License Checker"]
MWHeaders["Security Headers"]
MWPD["Piracy Detector"]
end
subgraph "WebSocket Layer"
WS["WebSocket Manager"]
end
subgraph "Clients"
SDKJS["SDK JS Client"]
SDKPy["SDK Python Client"]
end
RAuth --> MWJWT
RAuth --> MWCSRF
RAuth --> MWRL
RAuth --> MWHeaders
WS --> MWJWT
WS --> MWLicense
SDKJS --> RAuth
SDKPy --> RAuth
```

**Diagram sources**
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [license_checker.py:73-229](file://api/middleware/license_checker.py#L73-L229)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [websocket.py:59-127](file://api/websocket.py#L59-L127)
- [client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)

**Section sources**
- [auth.py:1-1002](file://api/routes/auth.py#L1-L1002)
- [jwt_auth.py:1-712](file://api/middleware/jwt_auth.py#L1-L712)
- [csrf_protection.py:1-261](file://api/middleware/csrf_protection.py#L1-L261)
- [rate_limiter.py:1-307](file://api/middleware/rate_limiter.py#L1-L307)
- [license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [security_headers.py:1-80](file://api/middleware/security_headers.py#L1-L80)
- [websocket.py:1-886](file://api/websocket.py#L1-L886)
- [client.ts:1-143](file://sdk-js/src/client.ts#L1-L143)
- [client.py:1-231](file://sdk-python/absolute_sdk/client.py#L1-L231)

## Core Components
- Authentication routes: login, logout, refresh, register, profile, password change, phone verification.
- JWT authentication manager: token generation, validation, refresh, revocation, password hashing.
- CSRF protection: origin/referer validation and HMAC-signed tokens.
- Rate limiting: per-tier sliding window with Redis/in-memory fallback.
- License validation: blockchain/sqlite-backed license verification with caching and brute-force protection.
- Piracy detection: behavioral analysis for license sharing, rapid usage, and suspicious agents.
- Security headers: standardized protections for MIME sniffing, clickjacking, XSS, HSTS, CSP, and server identity.
- WebSocket authentication: unified JWT + license requirement with rate limiting and message validation.
- SDK clients: HTTP transport with standardized error handling and license key propagation.

**Section sources**
- [auth.py:274-749](file://api/routes/auth.py#L274-L749)
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [license_checker.py:73-229](file://api/middleware/license_checker.py#L73-L229)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [websocket.py:59-127](file://api/websocket.py#L59-L127)

## Architecture Overview
The authentication flow integrates route handlers with JWT, CSRF, rate limiting, and security headers middleware. License validation and piracy detection apply to quantum endpoints. WebSocket connections require JWT + license.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Auth as "Auth Routes (/auth/*)"
participant JWT as "JWT Auth Manager"
participant CSRF as "CSRF Middleware"
participant RL as "Rate Limiter"
participant Sec as "Security Headers"
Client->>RL : "POST /auth/login"
RL-->>Auth : "Allow/Deny"
Auth->>CSRF : "Validate Origin/Referer"
CSRF-->>Auth : "Pass/Fail"
Auth->>JWT : "Verify credentials"
JWT-->>Auth : "Access + Refresh tokens"
Auth-->>Client : "HTTPOnly cookies (access, refresh)<br/>Body : CSRF token"
Client->>Sec : "Subsequent requests"
Sec-->>Client : "Security headers applied"
```

**Diagram sources**
- [auth.py:274-375](file://api/routes/auth.py#L274-L375)
- [jwt_auth.py:440-578](file://api/middleware/jwt_auth.py#L440-L578)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [security_headers.py:35-80](file://api/middleware/security_headers.py#L35-L80)

## Detailed Component Analysis

### Authentication Endpoints
- POST /auth/login
  - Purpose: Authenticate and issue access + refresh tokens.
  - Request: user_id, password, optional extra_claims.
  - Response: token_type, expires_in_seconds, csrf_token (body); httpOnly cookies for access_token and refresh_token.
  - Security: rate limiting, constant-time credential checks, CSRF token storage, secure cookie flags.
  - Notes: Access token expiry is configurable; refresh token path restricted to refresh endpoint.

- POST /auth/refresh
  - Purpose: Rotate access token using refresh token.
  - Request: refresh_token (cookie preferred, body fallback).
  - Response: token_type, expires_in_seconds, csrf_token (body).
  - Security: rate limiting, refresh token rotation, CSRF token rotation.

- POST /auth/logout
  - Purpose: Revoke current access token.
  - Request: Authorization header or access_token cookie.
  - Response: revoked, message.
  - Security: Redis-backed revocation store; cookie deletion with secure flags; partial failure handling when Redis unavailable.

- POST /auth/register
  - Purpose: Register new user with email, password, phone.
  - Request: email, password, phone, optional company.
  - Response: message, user_id, requires_verification.
  - Security: rate limiting, password validation rules, user existence check.

- GET /auth/me, PUT /auth/me
  - Purpose: Retrieve and update user profile.
  - Security: JWT required; in-memory bounded profile store.

- POST /auth/change-password
  - Purpose: Change account password with current password verification.
  - Security: DB persistence with atomic write, in-memory cache update, strict validation.

- POST /auth/send-verification, POST /auth/verify-phone
  - Purpose: Phone verification via OTP (Twilio or dev-mode).
  - Security: OTP storage with TTL, Redis fallback, validation.

**Section sources**
- [auth.py:274-749](file://api/routes/auth.py#L274-L749)

### JWT Authentication Manager
- Responsibilities: token generation/verification, refresh token lifecycle, password hashing, revocation, API key management.
- Secrets: JWT_SECRET_KEY required in production; auto-generation allowed only in development with warnings.
- Revocation: Redis-backed with local fallback; stores hashed tokens; respects remaining TTL.
- Refresh rotation: tracks refresh usage to detect theft; marks tokens as used.
- Password hashing: SHA3-512 pre-hash + bcrypt hybrid; 72-byte limit handling.

```mermaid
classDiagram
class JWTAuthManager {
+generate_access_token(user_id, extra_claims)
+generate_refresh_token(user_id)
+verify_token(token)
+refresh_access_token(refresh_token)
+revoke_token(token) bool
+hash_password(password, rounds)
+verify_password(password, hashed) bool
+register_user(user_id, password, role)
+get_user_role(user_id) str
}
```

**Diagram sources**
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)

**Section sources**
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)

### CSRF Protection
- Strategy: Origin/Referer validation for state-changing requests; exemptions for auth endpoints and license-key-authenticated paths.
- Token validation: HMAC-signed tokens derived from session identifiers.
- Enforcement: Middleware attaches to FastAPI; rejects without Origin/Referer on unauthenticated mutating requests.

**Section sources**
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)

### Rate Limiting
- Implementation: Per-tier sliding window with Redis sorted sets; in-memory fallback with bounded logs.
- Tiers: starter, professional, enterprise, unlimited with different limits.
- Behavior: 429 responses with Retry-After; headers omitted to avoid quota leakage.

**Section sources**
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)

### License Validation and Piracy Detection
- License checker: blockchain/sqlite-backed validation with caching, brute-force protection, and safe passthrough in dev/test modes.
- Piracy detector: tracks license/IP usage, detects sharing, rapid requests, brute force, and suspicious agents; can flag/block.

**Section sources**
- [license_checker.py:73-229](file://api/middleware/license_checker.py#L73-L229)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)

### Security Headers
- Applied to all HTTP responses: X-Content-Type-Options, X-Frame-Options, X-XSS-Protection, Referrer-Policy, Permissions-Policy, HSTS (HTTPS-only), Content-Security-Policy, server header removal.

**Section sources**
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)

### WebSocket Authentication
- Requirements: JWT token and license key mandatory; enforced before accept().
- Controls: connection attempts rate limit, connection limit, message size limits, rate limiting, message validation/sanitization, duplicate connection prevention, stale connection cleanup.

```mermaid
sequenceDiagram
participant Client as "Client"
participant WS as "WebSocket Manager"
participant JWT as "JWT Auth Manager"
participant Lic as "License Validator"
Client->>WS : "Connect(client_id, jwt_token, license_key)"
WS->>WS : "Connection rate limit check"
WS->>JWT : "verify_token(jwt_token)"
JWT-->>WS : "Payload (user_id)"
WS->>Lic : "Validate license (prod only)"
Lic-->>WS : "Validation result"
WS-->>Client : "Accept or reject"
Client->>WS : "Messages (validated, rate-limited)"
WS-->>Client : "Responses (validated, rate-limited)"
```

**Diagram sources**
- [websocket.py:344-421](file://api/websocket.py#L344-L421)
- [jwt_auth.py:440-480](file://api/middleware/jwt_auth.py#L440-L480)
- [license_checker.py:461-542](file://api/middleware/license_checker.py#L461-L542)

**Section sources**
- [websocket.py:59-127](file://api/websocket.py#L59-L127)

### Two-Factor Authentication (2FA)
- Risk-based 2FA: triggers for high-risk events, new hardware/location, license suspension, or medium risk with probability.
- Channels: SMS (Twilio), Email (SendGrid), TOTP (Google Authenticator).
- Storage: Redis-backed codes with expiry and attempt limits.

**Section sources**
- [two_factor_auth.py:33-296](file://license_server/two_factor_auth.py#L33-L296)

### Client Implementation Guidelines
- Browser SDK (JavaScript)
  - Transport sets Content-Type, Accept, User-Agent, and propagates X-License-Key when provided.
  - Handles 401/403/429/5xx with typed errors and Retry-After.
  - Example usage: instantiate client with apiUrl and licenseKey; call compute/batch endpoints.

- Python SDK
  - Sync and async transports; headers include X-License-Key when provided.
  - Error mapping mirrors browser SDK behavior.

- Recommendations
  - Always set X-License-Key for quantum endpoints.
  - Respect Retry-After on 429 responses.
  - Handle 401/403 gracefully and prompt re-authentication or license renewal.

**Section sources**
- [client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [http.ts:17-134](file://sdk-js/src/http.ts#L17-L134)
- [client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)
- [_http.py:68-187](file://sdk-python/absolute_sdk/_http.py#L68-L187)

## Dependency Analysis
Authentication endpoints depend on JWT, CSRF, rate limiting, and security headers middleware. WebSocket depends on JWT and license validation. Clients depend on HTTP transport and standardized error handling.

```mermaid
graph TB
Auth["/auth/* Routes"] --> JWT["JWTAuthManager"]
Auth --> CSRF["CSRF Middleware"]
Auth --> RL["Rate Limiter"]
Auth --> Sec["Security Headers"]
WS["WebSocket"] --> JWT
WS --> Lic["License Checker"]
SDKJS["SDK JS"] --> Auth
SDKPy["SDK Python"] --> Auth
```

**Diagram sources**
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [security_headers.py:35-80](file://api/middleware/security_headers.py#L35-L80)
- [websocket.py:59-127](file://api/websocket.py#L59-L127)
- [license_checker.py:73-229](file://api/middleware/license_checker.py#L73-L229)
- [client.ts:41-143](file://sdk-js/src/client.ts#L41-L143)
- [client.py:20-231](file://sdk-python/absolute_sdk/client.py#L20-L231)

**Section sources**
- [auth.py:274-538](file://api/routes/auth.py#L274-L538)
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [websocket.py:59-127](file://api/websocket.py#L59-L127)

## Performance Considerations
- Memory safety: BoundedDict/BoundedSet usage prevents unbounded growth in JWT refresh tokens, API keys, rate logs, license cache, and WebSocket trackers.
- Redis-backed revocation and rate limiting scale across workers; in-memory fallbacks degrade gracefully.
- Token hashing and constant-time comparisons mitigate timing attacks.
- Message validation and rate limiting in WebSocket prevent resource exhaustion.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Invalid credentials
  - Symptom: 401 with generic message.
  - Cause: Wrong user_id/password; constant-time failure prevents enumeration.
  - Resolution: Verify credentials; ensure user exists and password meets requirements.

- Too many login attempts
  - Symptom: 429 with retry guidance.
  - Cause: Rate limit exceeded.
  - Resolution: Wait for window reset; reduce client-side retries.

- Token refresh failed
  - Symptom: 401 on refresh.
  - Cause: Missing refresh token, invalid/expired token, theft detection.
  - Resolution: Re-login to obtain new tokens; ensure refresh_token cookie is sent.

- Logout partially failed
  - Symptom: 503 indicating Redis unavailable.
  - Cause: Revocation persisted only in current worker.
  - Resolution: Retry logout; restore Redis for cross-worker revocation.

- CSRF validation failed
  - Symptom: 403 on state-changing requests.
  - Cause: Missing Origin/Referer or invalid token.
  - Resolution: Ensure proper headers and CSRF token handling for browser flows.

- License invalid or quota exceeded
  - Symptom: 403 on quantum endpoints.
  - Cause: Expired or invalid license key; tier quota exceeded.
  - Resolution: Renew license; upgrade tier if needed; check rate limits.

- WebSocket authentication failure
  - Symptom: Connection rejected.
  - Cause: Missing/invalid JWT or license key.
  - Resolution: Provide both tokens; ensure license is valid and not flagged.

**Section sources**
- [auth.py:290-375](file://api/routes/auth.py#L290-L375)
- [auth.py:382-462](file://api/routes/auth.py#L382-L462)
- [auth.py:470-538](file://api/routes/auth.py#L470-L538)
- [csrf_protection.py:203-261](file://api/middleware/csrf_protection.py#L203-L261)
- [license_checker.py:160-229](file://api/middleware/license_checker.py#L160-L229)
- [websocket.py:385-421](file://api/websocket.py#L385-L421)

## Conclusion
The authentication system combines robust JWT token management, CSRF protection, rate limiting, license validation, and security headers to provide secure and scalable authentication for both HTTP and WebSocket endpoints. Clients should propagate X-License-Key for quantum endpoints, handle 401/403/429 appropriately, and follow recommended token and cookie handling practices.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### API Reference Summary

- POST /auth/login
  - Request: user_id, password, extra_claims (optional)
  - Response: token_type, expires_in_seconds, csrf_token
  - Cookies: access_token (1 hour), refresh_token (30 days) as httpOnly

- POST /auth/refresh
  - Request: refresh_token (cookie preferred)
  - Response: token_type, expires_in_seconds, csrf_token

- POST /auth/logout
  - Request: Authorization: Bearer <token> or access_token cookie
  - Response: revoked, message

- POST /auth/register
  - Request: email, password, phone, company (optional)
  - Response: message, user_id, requires_verification

- GET /auth/me
  - Response: user_id, email, full_name, phone, company

- PUT /auth/me
  - Request: full_name, phone, company (optional)
  - Response: message, user_id

- POST /auth/change-password
  - Request: current_password, new_password
  - Response: message

- POST /auth/send-verification
  - Request: phone
  - Response: message, dev_code (dev-mode)

- POST /auth/verify-phone
  - Request: code
  - Response: message

**Section sources**
- [auth.py:274-749](file://api/routes/auth.py#L274-L749)

### JWT and Token Management
- Access token expiry: configurable hours; issued with HS256 signed JWT.
- Refresh token: 30-day expiry; rotation marks token as used.
- Revocation: hashed tokens stored with TTL; Redis-backed for multi-worker safety.
- Password hashing: SHA3-512 pre-hash + bcrypt hybrid with 72-byte limit.

**Section sources**
- [jwt_auth.py:347-578](file://api/middleware/jwt_auth.py#L347-L578)

### Security Headers Applied
- X-Content-Type-Options: nosniff
- X-Frame-Options: DENY
- X-XSS-Protection: 1; mode=block
- Referrer-Policy: strict-origin-when-cross-origin
- Permissions-Policy: geolocation=(), microphone=(), camera=()
- Strict-Transport-Security: max-age=31536000; includeSubDomains (HTTPS-only)
- Content-Security-Policy: default-src 'none'; frame-ancestors 'none'
- Server header removed

**Section sources**
- [security_headers.py:35-80](file://api/middleware/security_headers.py#L35-L80)

### WebSocket Authentication Requirements
- Mandatory: JWT access token and license key.
- Controls: connection attempts rate limit, connection limit, message size limits, rate limiting, duplicate prevention, stale cleanup.

**Section sources**
- [websocket.py:344-421](file://api/websocket.py#L344-L421)

### Client Implementation Notes
- Browser SDK: sets X-License-Key; handles 401/403/429; uses fetch with AbortController.
- Python SDK: supports sync/async; sets X-License-Key; maps HTTP errors to typed exceptions.

**Section sources**
- [http.ts:28-134](file://sdk-js/src/http.ts#L28-L134)
- [_http.py:28-187](file://sdk-python/absolute_sdk/_http.py#L28-L187)