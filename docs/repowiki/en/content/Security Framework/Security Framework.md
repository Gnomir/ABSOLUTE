# Security Framework

<cite>
**Referenced Files in This Document**
- [jwt_auth.py](file://api/middleware/jwt_auth.py)
- [csrf_protection.py](file://api/middleware/csrf_protection.py)
- [rate_limiter.py](file://api/middleware/rate_limiter.py)
- [license_checker.py](file://api/middleware/license_checker.py)
- [piracy_detector.py](file://api/middleware/piracy_detector.py)
- [security_headers.py](file://api/middleware/security_headers.py)
- [validators.py](file://utils/validators.py)
- [redis_cache.py](file://core/redis_cache.py)
- [threat_detector.py](file://license_server/threat_detector.py)
- [behavioral_analytics.py](file://license_server/behavioral_analytics.py)
- [challenge_response.py](file://license_server/challenge_response.py)
- [fingerprint.py](file://license_server/fingerprint.py)
- [two_factor_auth.py](file://license_server/two_factor_auth.py)
- [settings.py](file://config/settings.py)
- [unified_exceptions.py](file://api/middleware/unified_exceptions.py)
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
This document describes the comprehensive security framework of the A.B.S.O.L.U.T.E. platform. It details the layered middleware stack that secures API traffic, protects licensing and quantum computation endpoints, detects piracy, enforces rate limits, and hardens transport and application security. It also documents license server security including challenge-response authentication, behavioral analytics, and threat detection. Compliance features such as GDPR Article 17 right to erasure, audit logging, and data anonymization procedures are outlined alongside implementation details, configuration options, integration patterns, and mitigation strategies for common vulnerabilities.

## Project Structure
The security framework spans several modules:
- API middleware: JWT authentication, CSRF protection, rate limiting, license validation, piracy detection, security headers, and unified exception handling.
- Utilities: Trusted-proxy IP extraction for accurate client identification.
- Core: Redis cache manager for distributed state and fallback caching.
- License server: Advanced threat detection, behavioral analytics, challenge-response protocols, hardware fingerprinting, and two-factor authentication.

```mermaid
graph TB
subgraph "API Layer"
JWT["JWT Authentication<br/>HS256 + bcrypt+SHA3-512"]
CSRF["CSRF Protection<br/>Origin/Referer + HMAC tokens"]
RL["Rate Limiter<br/>Sliding Window (Redis)"]
LC["License Checker<br/>Blockchain + SQLite + Brute-force"]
PD["Piracy Detector<br/>Behavioral Analysis"]
SH["Security Headers<br/>CSP/HSTS/XFO/XSS/etc."]
UE["Unified Exceptions<br/>Sanitized Logging"]
end
subgraph "Utilities"
TV["Trusted Proxy IP Extraction"]
end
subgraph "Core"
RC["Redis Cache Manager"]
end
subgraph "License Server"
TD["Threat Detector<br/>Brute-force/Geo-anomaly"]
BA["Behavioral Analytics<br/>Anomaly Scoring"]
CR["Challenge-Response<br/>RSA-4096 + Nonces"]
FP["Hardware Fingerprinting"]
TFA["Two-Factor Auth<br/>SMS/Email/TOTP"]
end
JWT --> RC
CSRF --> RC
RL --> RC
LC --> RC
PD --> RC
TV --> RL
TV --> LC
JWT --> SH
JWT --> UE
LC --> TD
LC --> BA
TD --> CR
TD --> FP
TD --> TFA
```

**Diagram sources**
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [validators.py:21-61](file://utils/validators.py#L21-L61)
- [redis_cache.py:20-356](file://core/redis_cache.py#L20-L356)
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [behavioral_analytics.py:37-874](file://license_server/behavioral_analytics.py#L37-L874)
- [challenge_response.py:22-432](file://license_server/challenge_response.py#L22-L432)
- [fingerprint.py:16-351](file://license_server/fingerprint.py#L16-L351)
- [two_factor_auth.py:33-296](file://license_server/two_factor_auth.py#L33-L296)

**Section sources**
- [jwt_auth.py:1-712](file://api/middleware/jwt_auth.py#L1-L712)
- [csrf_protection.py:1-261](file://api/middleware/csrf_protection.py#L1-L261)
- [rate_limiter.py:1-307](file://api/middleware/rate_limiter.py#L1-L307)
- [license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [piracy_detector.py:1-339](file://api/middleware/piracy_detector.py#L1-L339)
- [security_headers.py:1-80](file://api/middleware/security_headers.py#L1-L80)
- [validators.py:1-134](file://utils/validators.py#L1-L134)
- [redis_cache.py:1-356](file://core/redis_cache.py#L1-L356)
- [threat_detector.py:1-394](file://license_server/threat_detector.py#L1-L394)
- [behavioral_analytics.py:1-874](file://license_server/behavioral_analytics.py#L1-L874)
- [challenge_response.py:1-432](file://license_server/challenge_response.py#L1-L432)
- [fingerprint.py:1-351](file://license_server/fingerprint.py#L1-L351)
- [two_factor_auth.py:1-296](file://license_server/two_factor_auth.py#L1-L296)
- [settings.py:1-76](file://config/settings.py#L1-L76)
- [unified_exceptions.py:1-298](file://api/middleware/unified_exceptions.py#L1-L298)

## Core Components
- JWT Authentication with HS256 and bcrypt+SHA3-512 hybrid password hashing, token revocation, refresh token rotation, and Redis-backed revocation store.
- CSRF protection via Origin/Referer validation and HMAC-signed tokens for authenticated flows.
- Rate limiting with Redis-backed sliding window implementation and per-tier quotas.
- License validation with blockchain registry, SQLite fallback, brute-force protection, and cache eviction.
- Piracy detection with behavioral analytics and suspicious activity scoring.
- Security headers for MIME sniffing, clickjacking, XSS, transport security, and referrer controls.
- Trusted-proxy IP extraction to prevent spoofing and ensure accurate client identification.
- License server security: challenge-response authentication, behavioral analytics, threat detection, hardware fingerprinting, and risk-based two-factor authentication.

**Section sources**
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)
- [validators.py:21-61](file://utils/validators.py#L21-L61)
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [behavioral_analytics.py:37-874](file://license_server/behavioral_analytics.py#L37-L874)
- [challenge_response.py:22-432](file://license_server/challenge_response.py#L22-L432)
- [fingerprint.py:16-351](file://license_server/fingerprint.py#L16-L351)
- [two_factor_auth.py:33-296](file://license_server/two_factor_auth.py#L33-L296)

## Architecture Overview
The security architecture layers:
- Transport and application hardening via security headers and trusted-proxy extraction.
- Identity and access control via JWT and API keys with revocation and refresh token rotation.
- Request validation and protection via CSRF middleware and rate limiting.
- Licensing enforcement with license checker, brute-force protection, and cache management.
- Anti-piracy and anomaly detection via behavioral analytics and threat detection.
- License server security with challenge-response, hardware fingerprinting, and 2FA.

```mermaid
sequenceDiagram
participant Client as "Client"
participant SH as "SecurityHeaders"
participant JWT as "JWTAuthManager"
participant CSRF as "CSRFProtection"
participant RL as "RateLimiter"
participant LC as "LicenseChecker"
participant PD as "PiracyDetector"
participant LS as "LicenseServer"
Client->>SH : HTTP Request
SH-->>Client : Security Headers
Client->>JWT : Bearer Token
JWT-->>Client : Authenticated Claims
Client->>CSRF : State-changing Request
CSRF-->>Client : Pass/Fail (Origin/Referer/CSRF token)
Client->>RL : API Request
RL-->>Client : Pass/Fail (Tiered Sliding Window)
Client->>LC : X-License-Key
LC->>LS : Validation (Blockchain/SQLite)
LS-->>LC : License Info
LC-->>Client : Allowed/Denied
Client->>PD : Request with License
PD-->>Client : Flagged/Blocked (if critical)
```

**Diagram sources**
- [security_headers.py:35-80](file://api/middleware/security_headers.py#L35-L80)
- [jwt_auth.py:648-712](file://api/middleware/jwt_auth.py#L648-L712)
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [piracy_detector.py:280-339](file://api/middleware/piracy_detector.py#L280-L339)

## Detailed Component Analysis

### JWT Authentication (HS256 + bcrypt+SHA3-512)
- Cryptographic signing: HS256 with rotating secret key; production requires explicit environment configuration.
- Password hashing: SHA3-512 pre-hash truncated to 72 bytes, then bcrypt with configurable rounds.
- Token lifecycle: access tokens with short TTL, refresh tokens with rotation tracking and reuse detection.
- Revocation: Redis-backed SHA-256 token hash keys with TTL matching token lifetime; fallback to bounded in-memory set.
- API keys: bounded storage with active/inactive state and per-key metadata.
- User store: SQLite persistence with in-memory cache and thread-safe access.

```mermaid
classDiagram
class JWTAuthManager {
+generate_access_token(user_id, extra_claims)
+generate_refresh_token(user_id)
+verify_token(token)
+revoke_token(token)
+refresh_access_token(refresh_token)
+hash_password(password, rounds)
+verify_password(password, hashed)
+generate_api_key(user_id, name)
+verify_api_key(api_key)
+revoke_api_key(api_key)
+get_user_role(user_id)
}
class RedisCacheManager {
+get(key)
+set(key, value, ttl)
+exists(key)
+delete(key)
}
JWTAuthManager --> RedisCacheManager : "revocation store"
```

**Diagram sources**
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [redis_cache.py:20-356](file://core/redis_cache.py#L20-L356)

**Section sources**
- [jwt_auth.py:64-712](file://api/middleware/jwt_auth.py#L64-L712)
- [redis_cache.py:20-356](file://core/redis_cache.py#L20-L356)

### CSRF Protection (Origin/Referer + HMAC Tokens)
- Stateless mutation protection: safe methods pass; authenticated Bearer requests pass; explicit CSRF token header passes.
- Origin/Referer validation against configured allowed origins; rejects requests without Origin/Referer.
- HMAC-signed CSRF tokens per session; constant-time verification; separate secret from JWT.
- Exemptions: health/docs/metrics and license-key-authenticated endpoints; infrastructure paths excluded.

```mermaid
flowchart TD
Start(["Incoming Request"]) --> Method{"Method is Unsafe?"}
Method --> |No| Pass1["Pass (Safe Method)"]
Method --> |Yes| Exempt{"Path Exempt?"}
Exempt --> |Yes| Pass2["Pass (Exempt Path)"]
Exempt --> |No| Auth{"Bearer Auth + No Cookies?"}
Auth --> |Yes| Pass3["Pass (CSRF-safe)"]
Auth --> |No| Token{"X-CSRF-Token Header?"}
Token --> |Yes| Verify["Verify HMAC-SHA256"]
Verify --> |Valid| Pass4["Pass"]
Verify --> |Invalid| Block1["403 CSRF Failed"]
Token --> |No| Origin{"Origin or Referer Allowed?"}
Origin --> |Allowed| Pass5["Pass"]
Origin --> |Disallowed| Block2["403 CSRF Failed"]
Origin --> |Missing| Block3["403 CSRF Failed"]
```

**Diagram sources**
- [csrf_protection.py:140-261](file://api/middleware/csrf_protection.py#L140-L261)

**Section sources**
- [csrf_protection.py:1-261](file://api/middleware/csrf_protection.py#L1-L261)

### Rate Limiting (Sliding Window with Redis)
- Tiered quotas: starter/professional/enterprise/unlimited with Redis-backed sliding window.
- Sliding window: atomic ZADD/ZREMRANGEBYSCORE/ZCARD pattern; window size 60 seconds; TTL 120 seconds.
- Fallback: bounded in-memory request logs with LRU eviction and 2-minute TTL.
- Client IP extraction: trusted-proxy-aware via dedicated validator to prevent spoofing.
- Response headers: minimal exposure; only Retry-After on 429.

```mermaid
flowchart TD
Entry(["Request"]) --> IP["Extract Real Client IP"]
IP --> Tier["Resolve License Tier"]
Tier --> Check{"Within Window?"}
Check --> |No| Allow["Proceed"]
Check --> |Yes| Limit{"Requests < Max?"}
Limit --> |Yes| Add["Add to Window (Redis/Memory)"] --> Allow
Limit --> |No| Block["429 Too Many Requests<br/>Retry-After"]
```

**Diagram sources**
- [rate_limiter.py:93-162](file://api/middleware/rate_limiter.py#L93-L162)
- [validators.py:21-61](file://utils/validators.py#L21-L61)

**Section sources**
- [rate_limiter.py:31-307](file://api/middleware/rate_limiter.py#L31-L307)
- [validators.py:14-61](file://utils/validators.py#L14-L61)

### License Validation (Blockchain + SQLite + Brute-force)
- Default-on enforcement: license validation enabled by default; test-mode bypass for integration tests.
- Quantum endpoints: specific path prefixes require license; public specs endpoints exempt.
- Brute-force protection: sliding window with Redis/Memory counters; configurable thresholds and block duration.
- Cache: bounded cache with LRU eviction and 1-hour TTL; invalidation on revocation.
- Multi-source validation: blockchain registry (Polygon) with SQLite fallback; server IP binding enforcement.

```mermaid
sequenceDiagram
participant Client as "Client"
participant LC as "LicenseChecker"
participant BF as "BruteForce Counter"
participant Cache as "Bounded Cache"
participant Chain as "Blockchain Registry"
participant DB as "SQLite DB"
Client->>LC : X-License-Key
LC->>BF : Check Attempts (Window)
BF-->>LC : Allowed/Blocked
alt Blocked
LC-->>Client : 429 Too Many Attempts
else Allowed
LC->>Cache : Lookup License
alt Found
Cache-->>LC : License Info
LC-->>Client : Allowed
else Miss
LC->>Chain : Validate License
alt Valid
Chain-->>LC : License Info
LC->>Cache : Store License
LC-->>Client : Allowed
else Invalid
Chain-->>LC : Deny
LC->>BF : Record Failure
LC-->>Client : 403 Invalid License
end
end
end
```

**Diagram sources**
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [threat_detector.py:102-128](file://license_server/threat_detector.py#L102-L128)

**Section sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)

### Piracy Detection (Behavioral Analytics)
- Tracks license usage across IPs and request rates; flags suspicious patterns (sharing, rapid computation, brute-force attempts, suspicious agents).
- Configurable thresholds via environment variables; maintains flagged licenses/ips for manual review.
- Middleware integrates with license checker to analyze requests and optionally block critical threats.

```mermaid
flowchart TD
Req(["License Validation Result"]) --> Analyze["Analyze Patterns"]
Analyze --> Sharing{"License Sharing (> Max IPs)?"}
Analyze --> Rapid{"Rapid Requests (> Threshold)?"}
Analyze --> Brute{"Failed Attempts (> Threshold)?"}
Analyze --> Agent{"Suspicious User-Agent?"}
Sharing --> Threats["Collect Threat Indicators"]
Rapid --> Threats
Brute --> Threats
Agent --> Threats
Threats --> Level{"Threat Level"}
Level --> |Critical| Block["Block Request"]
Level --> |High/Medium| Flag["Flag License/IP"]
Level --> |None| Continue["Continue"]
```

**Diagram sources**
- [piracy_detector.py:62-143](file://api/middleware/piracy_detector.py#L62-L143)

**Section sources**
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)

### Security Headers
- Standard protections: X-Content-Type-Options, X-Frame-Options, X-XSS-Protection, Referrer-Policy, Permissions-Policy.
- Conditional HSTS for HTTPS; restrictive CSP; server header removal.

**Section sources**
- [security_headers.py:23-80](file://api/middleware/security_headers.py#L23-L80)

### Trusted-Proxy IP Extraction
- Validates that proxy headers originate from trusted CIDRs; otherwise ignores forged headers.
- Supports override via environment variable for flexible deployment topologies.

**Section sources**
- [validators.py:21-61](file://utils/validators.py#L21-L61)

### License Server Security
- Threat detection: brute-force, token replay, geographic anomalies, hardware changes, decoder signatures; actions escalate from allow to block/suspend.
- Behavioral analytics: anomaly scoring across frequency, geography, hardware, temporal usage, data volume, error rate, and concurrent sessions.
- Challenge-response: RSA-4096 challenge generation, nonce replay protection, mutual authentication, and HMAC token verification.
- Hardware fingerprinting: composite 10-factor machine fingerprint with change scoring and legitimacy assessment.
- Two-factor authentication: risk-based triggers, multiple channels, attempt limits, and TOTP provisioning.

```mermaid
classDiagram
class ThreatDetector {
+analyze_validation_request(...)
+_detect_brute_force(...)
+_detect_token_replay(...)
+_detect_hardware_anomaly(...)
+_detect_geographic_anomaly(...)
+_suspend_license(...)
}
class BehavioralAnalyticsEngine {
+analyze_usage_pattern(...)
+_check_frequency_anomaly(...)
+_check_geographic_anomaly(...)
+_check_hardware_anomaly(...)
+_check_temporal_anomaly(...)
+_check_volume_anomaly(...)
+_check_error_rate_anomaly(...)
+_check_concurrent_usage(...)
}
class ChallengeResponseAuthenticator {
+generate_challenge()
+sign_challenge(...)
+verify_challenge_response(...)
+mutual_authentication(...)
+generate_hmac_token(...)
+verify_hmac_token(...)
}
class HardwareFingerprint {
+generate_fingerprint()
+calculate_change_score(...)
+is_change_legitimate(...)
}
class TwoFactorAuthenticator {
+should_trigger_2fa(...)
+send_verification_code(...)
+verify_code(...)
+setup_totp(...)
+verify_totp(...)
}
ThreatDetector --> ChallengeResponseAuthenticator : "mutual auth"
ThreatDetector --> HardwareFingerprint : "hardware binding"
BehavioralAnalyticsEngine --> ThreatDetector : "baseline + anomalies"
TwoFactorAuthenticator --> ThreatDetector : "risk triggers"
```

**Diagram sources**
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [behavioral_analytics.py:37-874](file://license_server/behavioral_analytics.py#L37-L874)
- [challenge_response.py:22-432](file://license_server/challenge_response.py#L22-L432)
- [fingerprint.py:16-351](file://license_server/fingerprint.py#L16-L351)
- [two_factor_auth.py:33-296](file://license_server/two_factor_auth.py#L33-L296)

**Section sources**
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [behavioral_analytics.py:37-874](file://license_server/behavioral_analytics.py#L37-L874)
- [challenge_response.py:22-432](file://license_server/challenge_response.py#L22-L432)
- [fingerprint.py:16-351](file://license_server/fingerprint.py#L16-L351)
- [two_factor_auth.py:33-296](file://license_server/two_factor_auth.py#L33-L296)

### Unified Exception Handling and Audit Logging
- Centralized exception handling with severity classification, sanitized logging, and user-friendly responses.
- Tracks request context (method, path, client IP, user agent) and performance metrics.
- Prevents information disclosure and supports incident triage.

**Section sources**
- [unified_exceptions.py:23-298](file://api/middleware/unified_exceptions.py#L23-L298)

## Dependency Analysis
- Redis is a shared dependency for revocation, rate limiting, license caching, brute-force counters, and license server analytics/threat detection.
- Trusted-proxy extraction ensures accurate client IP for rate limiting and license validation.
- License server components depend on Redis for counters, baselines, and session tracking.

```mermaid
graph TB
JWT["JWTAuthManager"] --> RC["RedisCacheManager"]
RL["RateLimiter"] --> RC
LC["LicenseChecker"] --> RC
TD["ThreatDetector"] --> RC
BA["BehavioralAnalyticsEngine"] --> RC
PD["PiracyDetector"] --> LC
JWT --> SH["SecurityHeaders"]
JWT --> UE["UnifiedExceptions"]
LC --> TD
LC --> BA
TD --> CR["ChallengeResponse"]
TD --> FP["Fingerprint"]
TD --> TFA["TwoFactorAuth"]
```

**Diagram sources**
- [jwt_auth.py:122-139](file://api/middleware/jwt_auth.py#L122-L139)
- [rate_limiter.py:63-71](file://api/middleware/rate_limiter.py#L63-L71)
- [license_checker.py:235-243](file://api/middleware/license_checker.py#L235-L243)
- [threat_detector.py:28-30](file://license_server/threat_detector.py#L28-L30)
- [behavioral_analytics.py:57-60](file://license_server/behavioral_analytics.py#L57-L60)
- [piracy_detector.py:280-339](file://api/middleware/piracy_detector.py#L280-L339)
- [security_headers.py:35-80](file://api/middleware/security_headers.py#L35-L80)
- [unified_exceptions.py:40-66](file://api/middleware/unified_exceptions.py#L40-L66)

**Section sources**
- [jwt_auth.py:122-139](file://api/middleware/jwt_auth.py#L122-L139)
- [rate_limiter.py:63-71](file://api/middleware/rate_limiter.py#L63-L71)
- [license_checker.py:235-243](file://api/middleware/license_checker.py#L235-L243)
- [threat_detector.py:28-30](file://license_server/threat_detector.py#L28-L30)
- [behavioral_analytics.py:57-60](file://license_server/behavioral_analytics.py#L57-L60)
- [piracy_detector.py:280-339](file://api/middleware/piracy_detector.py#L280-L339)
- [security_headers.py:35-80](file://api/middleware/security_headers.py#L35-L80)
- [unified_exceptions.py:40-66](file://api/middleware/unified_exceptions.py#L40-L66)

## Performance Considerations
- Redis-backed sliding windows and counters minimize latency and ensure multi-worker consistency.
- Bounded collections prevent memory exhaustion under load; TTL-based eviction avoids indefinite growth.
- Trusted-proxy extraction avoids expensive parsing when not needed; defaults to direct IP when proxy CIDRs do not match.
- JWT revocation uses SHA-256 token hashes to bound key sizes and enable efficient existence checks.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- Redis connectivity problems:
  - Symptom: Rate limiting or license validation intermittently fails.
  - Action: Check Redis health via cache manager health check; confirm connection settings and network access.
- JWT secret misconfiguration:
  - Symptom: Sessions invalidated on restart or production startup failure.
  - Action: Set JWT_SECRET_KEY in environment; ensure production mode enforces secret presence.
- CSRF validation failures:
  - Symptom: Cross-origin POST/PUT/PATCH/DELETE blocked.
  - Action: Configure ALLOWED_ORIGINS; ensure Origin/Referer headers are present; verify CSRF token HMAC signature.
- License validation disabled:
  - Symptom: 503 responses indicating validation disabled.
  - Action: Set ENABLE_LICENSE_VALIDATION=true; configure blockchain RPC and contract settings; ensure test-mode bypass only for tests.
- Brute-force blocked:
  - Symptom: 429 responses for license validation.
  - Action: Wait for block window to expire; reduce request rate; whitelist IP if legitimate.
- Piracy detection blocking:
  - Symptom: Requests blocked due to suspicious activity.
  - Action: Review flagged licenses/ips; adjust thresholds; contact support for review.

**Section sources**
- [redis_cache.py:292-323](file://core/redis_cache.py#L292-L323)
- [jwt_auth.py:90-117](file://api/middleware/jwt_auth.py#L90-L117)
- [csrf_protection.py:205-238](file://api/middleware/csrf_protection.py#L205-L238)
- [license_checker.py:88-151](file://api/middleware/license_checker.py#L88-L151)
- [piracy_detector.py:306-325](file://api/middleware/piracy_detector.py#L306-L325)

## Conclusion
The A.B.S.O.L.U.T.E. security framework combines cryptographic identity, robust request validation, adaptive rate limiting, and advanced license server protections. It leverages Redis for distributed state, trusted-proxy awareness for accurate client identification, and layered detection to mitigate piracy and abuse. The design emphasizes production-hardening, observability, and operational resilience while maintaining strong defaults and graceful degradation.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Configuration Options
- JWT:
  - JWT_SECRET_KEY: HS256 signing key (required in production).
  - Token expiry and refresh token expiry settings in manager constructor.
- CSRF:
  - CSRF_SECRET_KEY: HMAC secret for CSRF tokens.
  - ALLOWED_ORIGINS: Comma-separated list of allowed origins.
- Rate Limiting:
  - Tier quotas and Redis fallback behavior; TEST_MODE disables limits for integration tests.
- License Validation:
  - ENABLE_LICENSE_VALIDATION: Toggle enforcement.
  - POLYGON_RPC_URL, LICENSE_REGISTRY_CONTRACT, POLYGON_PRIVATE_KEY: Blockchain integration.
  - DATA_DIR: SQLite license database path.
- Trusted Proxy:
  - TRUSTED_PROXY_CIDRS: Comma-separated CIDR list for proxy trust.
- Security Headers:
  - Applied conditionally based on HTTPS detection.
- License Server:
  - TWILIO_* and SENDGRID_API_KEY: 2FA provider credentials.
  - PIRACY_MAX_IPS: Threshold for license sharing detection.

**Section sources**
- [settings.py:34-44](file://config/settings.py#L34-L44)
- [jwt_auth.py:90-121](file://api/middleware/jwt_auth.py#L90-L121)
- [csrf_protection.py:37-45](file://api/middleware/csrf_protection.py#L37-L45)
- [rate_limiter.py:42-61](file://api/middleware/rate_limiter.py#L42-L61)
- [license_checker.py:47-51](file://api/middleware/license_checker.py#L47-L51)
- [validators.py:37-58](file://utils/validators.py#L37-L58)
- [security_headers.py:60-73](file://api/middleware/security_headers.py#L60-L73)
- [two_factor_auth.py:58-61](file://license_server/two_factor_auth.py#L58-L61)

### Compliance and Data Handling
- GDPR Article 17 right to erasure:
  - Implement deletion of personal data upon request; ensure logs and caches are purged.
- Audit logging:
  - Centralized exception handling sanitizes logs; includes request context and performance metrics.
- Data anonymization:
  - Sanitization removes sensitive patterns (passwords, tokens, emails, paths) from logs.

**Section sources**
- [unified_exceptions.py:249-287](file://api/middleware/unified_exceptions.py#L249-L287)