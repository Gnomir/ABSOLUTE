# Security Testing

<cite>
**Referenced Files in This Document**
- [license_server/security/input_validator.py](file://license_server/security/input_validator.py)
- [api/middleware/license_checker.py](file://api/middleware/license_checker.py)
- [api/middleware/rate_limiter.py](file://api/middleware/rate_limiter.py)
- [api/middleware/csrf_protection.py](file://api/middleware/csrf_protection.py)
- [api/middleware/security_headers.py](file://api/middleware/security_headers.py)
- [license_server/threat_detector.py](file://license_server/threat_detector.py)
- [api/middleware/piracy_detector.py](file://api/middleware/piracy_detector.py)
- [api/middleware/auth.py](file://api/middleware/auth.py)
- [api/middleware/jwt_auth.py](file://api/middleware/jwt_auth.py)
- [api/middleware/auth_impl.py](file://api/middleware/auth_impl.py)
- [tests/security/automated_security_audit.py](file://tests/security/automated_security_audit.py)
- [tests/audit/test_security_comprehensive.py](file://tests/audit/test_security_comprehensive.py)
- [docs/archive/test_phase4_2_security_audit_results.json](file://docs/archive/test_phase4_2_security_audit_results.json)
- [docs/for-admin/INCIDENT_RUNBOOKS.md](file://docs/for-admin/INCIDENT_RUNBOOKS.md)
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
This document provides comprehensive security testing guidance for the A.B.S.O.L.U.T.E. platform. It consolidates automated security audit procedures, vulnerability assessment methodologies, and penetration testing strategies. It explains security testing of authentication systems, authorization mechanisms, and license validation components. It also covers rate limiting, CSRF protection, piracy detection, and security header enforcement. Additional coverage includes security audit testing for mathematical precision validation, memory safety verification, and input sanitization. Compliance testing for data protection regulations, access control validation, and audit trail verification are addressed alongside security regression testing, vulnerability scanning automation, and security performance monitoring. Guidance is provided for designing security test cases, integrating threat modeling, and conducting security incident response testing, with examples for license server security, API endpoint protection, and sensitive data handling validation.

## Project Structure
The security capabilities are implemented across middleware, kernel orchestration, license server, and testing infrastructure:
- API middleware enforces license validation, rate limiting, CSRF protection, and security headers.
- Kernel orchestrators coordinate license validation and enforce fail-closed behavior.
- License server provides cryptographic input validation, threat detection, and license validation.
- Automated tests and runbooks define audit procedures and incident response.

```mermaid
graph TB
subgraph "API Layer"
A["FastAPI App"]
L["License Checker Middleware"]
RL["Rate Limiter Middleware"]
CSRF["CSRF Protection Middleware"]
SH["Security Headers Middleware"]
A --> L
A --> RL
A --> CSRF
A --> SH
end
subgraph "Kernel"
KO["License Orchestrator"]
end
subgraph "License Server"
IV["Input Validator"]
TD["Threat Detector"]
end
subgraph "Testing & Docs"
SA["Automated Security Audit"]
TA["Security Audit Tests"]
IR["Incident Runbooks"]
end
A --> KO
KO --> IV
KO --> TD
SA --> A
TA --> A
TA --> KO
TA --> IV
TA --> TD
IR --> A
```

**Diagram sources**
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [api/middleware/rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [api/middleware/security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [kernel/license_orchestrator.py](file://kernel/license_orchestrator.py)
- [license_server/security/input_validator.py:23-370](file://license_server/security/input_validator.py#L23-L370)
- [license_server/threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [tests/security/automated_security_audit.py:25-580](file://tests/security/automated_security_audit.py#L25-L580)
- [tests/audit/test_security_comprehensive.py:24-554](file://tests/audit/test_security_comprehensive.py#L24-L554)
- [docs/for-admin/INCIDENT_RUNBOOKS.md:1-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L1-L426)

**Section sources**
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [api/middleware/rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [api/middleware/security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [license_server/security/input_validator.py:23-370](file://license_server/security/input_validator.py#L23-L370)
- [license_server/threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [tests/security/automated_security_audit.py:25-580](file://tests/security/automated_security_audit.py#L25-L580)
- [tests/audit/test_security_comprehensive.py:24-554](file://tests/audit/test_security_comprehensive.py#L24-L554)
- [docs/for-admin/INCIDENT_RUNBOOKS.md:1-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L1-L426)

## Core Components
This section outlines the primary security components and their roles in protecting the platform.

- License Validation Middleware
  - Enforces license validation for quantum endpoints, integrates with blockchain registry, and supports SQLite fallback.
  - Implements brute-force protection, license caching, and fail-closed behavior.
  - Provides safe bypass for development and specific endpoints.

- Rate Limiter Middleware
  - Implements per-tier sliding window rate limiting with Redis-backed atomic operations.
  - Uses bounded collections to prevent memory exhaustion and includes cleanup logic.
  - Omits sensitive quota headers to minimize information leakage.

- CSRF Protection Middleware
  - Validates Origin/Referer for state-changing requests and supports HMAC-signed CSRF tokens.
  - Exempts known safe paths and Bearer-authenticated requests.
  - Requires ALLOWED_ORIGINS configuration and warns when unset.

- Security Headers Middleware
  - Adds industry-standard headers to mitigate MIME sniffing, clickjacking, XSS, protocol downgrade, and referrer leakage.
  - Applies HSTS conditionally for HTTPS and removes server headers.

- Input Validator (License Server)
  - Enforces strict input validation with whitelisting, type enforcement, length limits, and character restrictions.
  - Generates and verifies cryptographically signed license keys using HMAC-SHA256.
  - Validates emails, tiers, UUIDs, names, integers, and hardware fingerprints.

- Threat Detector (License Server)
  - Performs real-time threat detection for brute force, token replay, hardware anomalies, geographic impossibilities, and decoder signatures.
  - Implements temporary and permanent blocking with Redis-backed counters and state.

- Piracy Detector (API)
  - Monitors suspicious usage patterns including license sharing, rapid requests, brute force attempts, and suspicious user agents.
  - Integrates with license validation to flag and potentially block suspicious activity.

- Authentication and Authorization
  - JWT Authentication Manager: cryptographic HS256 signing, bcrypt password hashing, refresh token rotation, and Redis-backed revocation.
  - API Key Middleware: secure API key validation with role-based access control and audit logging.
  - Admin key verification with role checks.

**Section sources**
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [api/middleware/rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [api/middleware/security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [license_server/security/input_validator.py:23-370](file://license_server/security/input_validator.py#L23-L370)
- [license_server/threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [api/middleware/piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [api/middleware/auth.py:29-144](file://api/middleware/auth.py#L29-L144)
- [api/middleware/auth_impl.py:18-94](file://api/middleware/auth_impl.py#L18-L94)

## Architecture Overview
The security architecture integrates middleware, kernel orchestration, and license server components to provide layered protection.

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "FastAPI App"
participant CSRF as "CSRF Middleware"
participant RL as "Rate Limiter"
participant LC as "License Checker"
participant KO as "License Orchestrator"
participant LS as "License Server"
participant IV as "Input Validator"
participant TD as "Threat Detector"
Client->>API : "HTTP Request"
API->>CSRF : "Validate Origin/Referer"
CSRF-->>API : "Pass/Fail"
API->>RL : "Check per-tier rate limit"
RL-->>API : "Pass/Fail"
API->>LC : "Validate license for quantum endpoints"
LC->>KO : "Delegate validation"
KO->>LS : "Blockchain/SQLite lookup"
LS->>IV : "Validate inputs (if applicable)"
LS->>TD : "Analyze validation request"
TD-->>LS : "Threat action"
LS-->>KO : "Validation result"
KO-->>LC : "Normalized result"
LC-->>API : "Allow/Deny"
API-->>Client : "Response with Security Headers"
```

**Diagram sources**
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [api/middleware/rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [api/middleware/license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [kernel/license_orchestrator.py](file://kernel/license_orchestrator.py)
- [license_server/security/input_validator.py:174-208](file://license_server/security/input_validator.py#L174-L208)
- [license_server/threat_detector.py:41-100](file://license_server/threat_detector.py#L41-L100)

**Section sources**
- [api/middleware/license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [api/middleware/rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [license_server/security/input_validator.py:174-208](file://license_server/security/input_validator.py#L174-L208)
- [license_server/threat_detector.py:41-100](file://license_server/threat_detector.py#L41-L100)

## Detailed Component Analysis

### License Validation and Enforcement
- License Checker Middleware
  - Validates license keys against blockchain registry with SQLite fallback.
  - Implements brute-force protection with sliding windows and Redis-backed counters.
  - Caches validated licenses with bounded collections and TTL.
  - Enforces fail-closed behavior and supports safe bypass for development and specific endpoints.

- License Orchestrator
  - Coordinates validation with fail-closed behavior on server errors and import errors.
  - Enforces hardware ID binding and session expiration checks.

- Input Validator (License Server)
  - Validates license key formats (legacy and signed), email, tier, UUID, names, integers, and hardware fingerprints.
  - Generates cryptographically signed license keys using HMAC-SHA256 with environment-managed secrets.

- Threat Detector (License Server)
  - Detects brute force, token replay, hardware anomalies, geographic impossibilities, and decoder signatures.
  - Implements temporary and permanent blocking with Redis-backed counters.

```mermaid
flowchart TD
Start(["Request Received"]) --> CheckQuantum["Is Quantum Endpoint?"]
CheckQuantum --> |No| PassThrough["Proceed Without License Check"]
CheckQuantum --> |Yes| ExtractKey["Extract X-License-Key Header"]
ExtractKey --> HasKey{"License Key Present?"}
HasKey --> |No| Return401["Return 401 Unauthorized"]
HasKey --> |Yes| BruteForce["Check IP Against Brute-Force Logs"]
BruteForce --> Blocked{"IP Blocked?"}
Blocked --> |Yes| Return429["Return 429 Too Many Requests"]
Blocked --> |No| CacheCheck["Check License Cache"]
CacheCheck --> Cached{"Cached Valid?"}
Cached --> |Yes| AddState["Add License Info to Request State"] --> Proceed["Call Next Handler"]
Cached --> |No| Validate["Validate Against Blockchain/SQLite"]
Validate --> Valid{"Valid?"}
Valid --> |No| RecordFail["Record Failure Attempt"] --> Return403["Return 403 Forbidden"]
Valid --> |Yes| CacheStore["Cache License Info"] --> AddState --> Proceed
```

**Diagram sources**
- [api/middleware/license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

**Section sources**
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [license_server/security/input_validator.py:74-172](file://license_server/security/input_validator.py#L74-L172)
- [license_server/threat_detector.py:41-100](file://license_server/threat_detector.py#L41-L100)
- [tests/audit/test_security_comprehensive.py:260-300](file://tests/audit/test_security_comprehensive.py#L260-L300)

### Rate Limiting and DoS Mitigation
- Rate Limiter Middleware
  - Implements per-tier sliding window with Redis-backed atomic operations.
  - Uses bounded collections to prevent memory exhaustion and includes cleanup logic.
  - Omits sensitive quota headers to minimize information leakage.

```mermaid
flowchart TD
Entry(["Request"]) --> GetTier["Get License Tier from Request State"]
GetTier --> CheckRedis["Redis Available?"]
CheckRedis --> |Yes| RedisCheck["Atomic Sliding Window Check"]
CheckRedis --> |No| MemoryCheck["In-Memory Sliding Window Check"]
RedisCheck --> Allowed{"Allowed?"}
MemoryCheck --> Allowed
Allowed --> |No| Return429["Return 429 with Retry-After"]
Allowed --> |Yes| AddHeaders["Set X-RateLimit-Reset Header"] --> Next["Call Next Handler"]
```

**Diagram sources**
- [api/middleware/rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)

**Section sources**
- [api/middleware/rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [tests/audit/test_security_comprehensive.py:95-136](file://tests/audit/test_security_comprehensive.py#L95-L136)

### CSRF Protection and Cross-Origin Security
- CSRF Protection Middleware
  - Validates Origin/Referer for state-changing requests and supports HMAC-signed CSRF tokens.
  - Exempts known safe paths and Bearer-authenticated requests.
  - Requires ALLOWED_ORIGINS configuration and warns when unset.

```mermaid
flowchart TD
Req(["HTTP Request"]) --> Method{"Safe Method?"}
Method --> |Yes| Pass["Pass Through"]
Method --> |No| Exempt{"Exempt Path?"}
Exempt --> |Yes| Pass
Exempt --> |No| AuthCheck{"Bearer Token + No Cookies?"}
AuthCheck --> |Yes| Pass
AuthCheck --> |No| TokenCheck{"X-CSRF-Token Provided?"}
TokenCheck --> |Yes| VerifyToken["Verify HMAC Signature"] --> Verified{"Valid?"}
Verified --> |Yes| Pass
Verified --> |No| Return403["Return 403 CSRF Failed"]
TokenCheck --> |No| OriginCheck{"Origin/Referer Present?"}
OriginCheck --> |Yes| Allowed{"Allowed Origin?"}
Allowed --> |Yes| Pass
Allowed --> |No| Return403
OriginCheck --> |No| Return403
```

**Diagram sources**
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)

**Section sources**
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [tests/audit/test_security_comprehensive.py:28-90](file://tests/audit/test_security_comprehensive.py#L28-L90)

### Security Headers Enforcement
- Security Headers Middleware
  - Adds X-Content-Type-Options, X-Frame-Options, X-XSS-Protection, Referrer-Policy, Permissions-Policy, and HSTS for HTTPS.
  - Removes server headers to minimize information disclosure.

**Section sources**
- [api/middleware/security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)

### Authentication Systems and Authorization
- JWT Authentication Manager
  - Cryptographic HS256 signing, bcrypt password hashing, refresh token rotation, and Redis-backed revocation.
  - Enforces production-grade secret key management and graceful fallbacks.

- API Key Middleware
  - Secure API key validation with role-based access control and audit logging.
  - Generates and revokes API keys with metadata for audit trails.

```mermaid
classDiagram
class JWTAuthManager {
+generate_access_token(user_id, extra_claims)
+generate_refresh_token(user_id)
+verify_token(token)
+revoke_token(token)
+refresh_access_token(refresh_token)
+generate_api_key(user_id, name)
+verify_api_key(api_key)
+revoke_api_key(api_key)
}
class APIKeyAuth {
+verify_api_key(credentials)
+verify_admin_key(credentials)
-_log_auth_attempt(api_key, success, ip_address, endpoint)
}
JWTAuthManager <.. APIKeyAuth : "complementary auth"
```

**Diagram sources**
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [api/middleware/auth.py:29-144](file://api/middleware/auth.py#L29-L144)
- [api/middleware/auth_impl.py:18-94](file://api/middleware/auth_impl.py#L18-L94)

**Section sources**
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [api/middleware/auth.py:29-144](file://api/middleware/auth.py#L29-L144)
- [api/middleware/auth_impl.py:18-94](file://api/middleware/auth_impl.py#L18-L94)

### Piracy Detection and Anti-Piracy Measures
- Piracy Detector Middleware
  - Monitors license sharing, rapid request patterns, brute force attempts, and suspicious user agents.
  - Integrates with license validation to flag and potentially block suspicious activity.

**Section sources**
- [api/middleware/piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [tests/audit/test_security_comprehensive.py:306-378](file://tests/audit/test_security_comprehensive.py#L306-L378)

### Input Validation and Mathematical Precision
- Input Validator (License Server)
  - Enforces strict input validation with whitelisting, type enforcement, length limits, and character restrictions.
  - Validates license keys, emails, tiers, UUIDs, names, integers, and hardware fingerprints.

- Security Audit Results
  - Highlights medium and high severity warnings for license key format validation and hardware fingerprint verification.

**Section sources**
- [license_server/security/input_validator.py:174-365](file://license_server/security/input_validator.py#L174-L365)
- [docs/archive/test_phase4_2_security_audit_results.json:5-18](file://docs/archive/test_phase4_2_security_audit_results.json#L5-L18)

### Security Audit and Compliance Testing
- Automated Security Audit
  - Scans for dependency vulnerabilities, secret exposure, security headers, CORS configuration, CSRF protection, rate limiting, SSL configuration, database security, file permissions, Docker security, logging security, input validation, authentication security, and authorization controls.
  - Produces structured JSON reports with categorized findings.

- Security Audit Tests
  - Confirms vulnerabilities such as WebSocket token exposure in URL parameters, lack of WebSocket connection rate limiting, JWT secret enforcement in production, database credential exposure, license validation fail-closed behavior, hardware ID binding enforcement, session expiration validation, and input sanitization.

**Section sources**
- [tests/security/automated_security_audit.py:25-580](file://tests/security/automated_security_audit.py#L25-L580)
- [tests/audit/test_security_comprehensive.py:24-554](file://tests/audit/test_security_comprehensive.py#L24-L554)
- [docs/archive/test_phase4_2_security_audit_results.json:1-213](file://docs/archive/test_phase4_2_security_audit_results.json#L1-L213)

## Dependency Analysis
The security components depend on each other and on external systems:
- License Checker depends on License Orchestrator, which depends on License Server and Input Validator.
- Rate Limiter and CSRF Middleware operate independently but rely on Redis availability for multi-worker safety.
- JWT Authentication Manager relies on Redis for revocation and API key management.
- Piracy Detector integrates with License Checker to analyze suspicious usage patterns.

```mermaid
graph TB
LC["License Checker"] --> KO["License Orchestrator"]
KO --> LS["License Server"]
LS --> IV["Input Validator"]
LS --> TD["Threat Detector"]
RL["Rate Limiter"] --> Redis["Redis"]
CSRF["CSRF Protection"] --> Redis
JWT["JWT Auth Manager"] --> Redis
PD["Piracy Detector"] --> LC
```

**Diagram sources**
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [license_server/security/input_validator.py:23-370](file://license_server/security/input_validator.py#L23-L370)
- [license_server/threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [api/middleware/rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [api/middleware/piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)

**Section sources**
- [api/middleware/license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [api/middleware/rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [api/middleware/csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [api/middleware/jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [api/middleware/piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [license_server/security/input_validator.py:23-370](file://license_server/security/input_validator.py#L23-L370)
- [license_server/threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)

## Performance Considerations
- Memory Safety
  - Bounded collections are used across rate limiting, license caching, JWT refresh tokens, API keys, and audit logs to prevent memory exhaustion and ensure automatic eviction.
- Redis Backends
  - Redis-backed rate limiting, revocation, and brute-force counters provide multi-worker safety and persistence.
- Fail-Closed Behavior
  - License validation fails closed on server errors and import errors to prevent accidental access during outages.
- Information Disclosure
  - Rate limiter headers omit exact quotas to minimize information leakage; security headers remove server identity.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Incident Runbooks
  - Comprehensive runbooks for API gateway downtime, high error rates, WASM engine degradation, license server downtime, Redis downtime, auth brute force attacks, RLS violations, JWT secret leaks, and database connection exhaustion.
  - Include diagnostic commands, resolution steps, and escalation contacts.

- Security Regression Testing
  - Use automated security audit and security audit tests to validate middleware configurations, license validation behavior, and input sanitization.
  - Monitor security header presence and CORS configuration.

- Security Performance Monitoring
  - Leverage Prometheus alerts and runbooks to detect and respond to security incidents promptly.

**Section sources**
- [docs/for-admin/INCIDENT_RUNBOOKS.md:1-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L1-L426)
- [tests/security/automated_security_audit.py:25-580](file://tests/security/automated_security_audit.py#L25-L580)
- [tests/audit/test_security_comprehensive.py:24-554](file://tests/audit/test_security_comprehensive.py#L24-L554)

## Conclusion
The A.B.S.O.L.U.T.E. platform implements robust security controls across middleware, kernel orchestration, and license server components. Automated security audits and comprehensive test suites validate critical protections including license validation, rate limiting, CSRF protection, security headers, input sanitization, and anti-piracy measures. Incident runbooks provide structured response procedures for security events. Continuous monitoring and adherence to fail-closed principles ensure resilient and secure operations.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Security Test Case Design Guidelines
- Authentication and Authorization
  - Validate JWT secret enforcement in production, API key lifecycle, and admin privilege checks.
- License Validation
  - Test fail-closed behavior, hardware ID binding, session expiration, and license key format validation.
- Input Validation
  - Verify sanitization of client IDs, license keys, and other inputs; confirm presence of validation logic.
- Rate Limiting and CSRF
  - Validate per-tier limits, Redis-backed counters, and Origin/Referer enforcement.
- Security Headers
  - Confirm presence of required headers and absence of server identity disclosures.

[No sources needed since this section provides general guidance]