# License and Security Validation

<cite>
**Referenced Files in This Document**
- [license_checker.py](file://api/middleware/license_checker.py)
- [piracy_detector.py](file://api/middleware/piracy_detector.py)
- [license.py](file://api/routes/license.py)
- [main.py](file://license_server/main.py)
- [models.py](file://license_server/models.py)
- [auth.py](file://license_server/auth.py)
- [fingerprint.py](file://license_server/fingerprint.py)
- [threat_detector.py](file://license_server/threat_detector.py)
- [behavioral_analytics.py](file://license_server/behavioral_analytics.py)
- [challenge_response.py](file://license_server/challenge_response.py)
- [validation.py](file://license_server/routes/validation.py)
- [validation_client.py](file://license_server/validation_client.py)
- [license_orchestrator.py](file://kernel/license_orchestrator.py)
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
This document provides comprehensive, code-sourced documentation for the A.B.S.O.L.U.T.E. license and security validation system. It covers:
- License checker middleware for API-wide enforcement
- Hardware fingerprinting and binding
- Brute-force protection and tier-based validation
- Piracy detection with behavioral analytics and threat scoring
- Standalone license server with challenge-response authentication, issuance workflows, and distributed validation
- Validation client implementation for license verification, hardware binding, and compliance checking
- Integration patterns with the main API gateway, performance characteristics, and troubleshooting

## Project Structure
The license and security validation spans multiple layers:
- API Gateway middleware: license enforcement and piracy detection
- Kernel orchestrator: centralized validation and enforcement for engine execution
- License Server: challenge-response, authentication, hardware binding, threat detection, and analytics
- Shared models and utilities: license tiers, statuses, and data structures

```mermaid
graph TB
subgraph "API Gateway"
LC["LicenseChecker<br/>Middleware"]
PD["PiracyDetector<br/>Middleware"]
LR["License Self-Service<br/>Routes"]
end
subgraph "Kernel"
LO["LicenseOrchestrator"]
end
subgraph "License Server"
MS["FastAPI App<br/>main.py"]
VA["Validation Routes<br/>validation.py"]
AU["Auth System<br/>auth.py"]
FP["Hardware Fingerprint<br/>fingerprint.py"]
TH["Threat Detector<br/>threat_detector.py"]
BA["Behavioral Analytics<br/>behavioral_analytics.py"]
CR["Challenge-Response<br/>challenge_response.py"]
VC["Validation Client<br/>validation_client.py"]
end
LC --> LO
PD --> LC
LR --> MS
LO --> VC
VC --> MS
MS --> VA
VA --> AU
VA --> TH
VA --> FP
MS --> BA
MS --> CR
```

**Diagram sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [license.py:1-416](file://api/routes/license.py#L1-L416)
- [main.py:178-266](file://license_server/main.py#L178-L266)
- [validation.py:60-134](file://license_server/routes/validation.py#L60-L134)
- [auth.py:30-367](file://license_server/auth.py#L30-L367)
- [fingerprint.py:16-351](file://license_server/fingerprint.py#L16-L351)
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [behavioral_analytics.py:37-800](file://license_server/behavioral_analytics.py#L37-L800)
- [challenge_response.py:22-432](file://license_server/challenge_response.py#L22-L432)
- [validation_client.py:31-416](file://license_server/validation_client.py#L31-L416)
- [license_orchestrator.py:28-430](file://kernel/license_orchestrator.py#L28-L430)

**Section sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [license.py:1-416](file://api/routes/license.py#L1-L416)
- [main.py:178-266](file://license_server/main.py#L178-L266)
- [validation.py:60-134](file://license_server/routes/validation.py#L60-L134)
- [auth.py:30-367](file://license_server/auth.py#L30-L367)
- [fingerprint.py:16-351](file://license_server/fingerprint.py#L16-L351)
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)
- [behavioral_analytics.py:37-800](file://license_server/behavioral_analytics.py#L37-L800)
- [challenge_response.py:22-432](file://license_server/challenge_response.py#L22-L432)
- [validation_client.py:31-416](file://license_server/validation_client.py#L31-L416)
- [license_orchestrator.py:28-430](file://kernel/license_orchestrator.py#L28-L430)

## Core Components
- LicenseChecker middleware: validates license keys against a blockchain registry or local database, enforces tier-based access, caches results, and applies brute-force protection.
- PiracyDetector middleware: monitors suspicious usage patterns and integrates with the license server’s threat detector.
- LicenseOrchestrator: central kernel component that validates licenses, caches results, enforces qubit limits, and tracks usage.
- License Server: FastAPI application providing validation, challenge-response authentication, hardware fingerprinting, threat detection, and behavioral analytics.
- Shared models: license tiers, statuses, validation request/response, and client lab/module/update structures.

**Section sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [license_orchestrator.py:28-430](file://kernel/license_orchestrator.py#L28-L430)
- [models.py:16-493](file://license_server/models.py#L16-L493)

## Architecture Overview
The system enforces license validation at the API gateway and kernel levels, with a dedicated license server handling cryptographic challenge-response, hardware binding, and advanced threat detection. The kernel orchestrator provides offline caching and enforcement for engine execution.

```mermaid
sequenceDiagram
participant Client as "Client App"
participant API as "API Gateway<br/>LicenseChecker"
participant Kernel as "Kernel<br/>LicenseOrchestrator"
participant LS as "License Server<br/>FastAPI App"
participant DB as "PostgreSQL"
Client->>API : Request with X-License-Key
API->>API : Brute-force check + cache lookup
API->>LS : POST /api/v1/validate
LS->>DB : Lookup license + hardware binding
LS-->>API : ValidationResponse (token/session)
API-->>Client : Authorized request or 403
Client->>Kernel : Compute request (with cached license)
Kernel->>LS : Offline/online validation via client
LS-->>Kernel : License details and limits
Kernel-->>Client : Computation proceeds or denied
```

**Diagram sources**
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [validation.py:60-134](file://license_server/routes/validation.py#L60-L134)
- [auth.py:235-347](file://license_server/auth.py#L235-L347)
- [license_orchestrator.py:91-194](file://kernel/license_orchestrator.py#L91-L194)
- [validation_client.py:76-161](file://license_server/validation_client.py#L76-L161)

**Section sources**
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [validation.py:60-134](file://license_server/routes/validation.py#L60-L134)
- [auth.py:235-347](file://license_server/auth.py#L235-L347)
- [license_orchestrator.py:91-194](file://kernel/license_orchestrator.py#L91-L194)
- [validation_client.py:76-161](file://license_server/validation_client.py#L76-L161)

## Detailed Component Analysis

### License Checker Middleware
Responsibilities:
- Enforce license validation for quantum endpoints
- Brute-force protection with sliding-window counters
- Cache validated licenses with bounded LRU and TTL
- Integrate with blockchain registry and SQLite fallback
- Pass license info to downstream handlers via request.state

Key behaviors:
- Production-grade default enablement with strict cache eviction
- Safe passthrough for non-quantum endpoints and development/test modes
- Immediate rejection with 503 when validation disabled in production
- Legacy boolean normalization to dict for compatibility

```mermaid
flowchart TD
Start(["Incoming Request"]) --> CheckEnabled["Check ENABLE_LICENSE_VALIDATION"]
CheckEnabled --> |Disabled| DevSafe["Dev-safe passthrough or 503"]
CheckEnabled --> |Enabled| IsQuantum{"Quantum endpoint?"}
IsQuantum --> |No| Next["Call next handler"]
IsQuantum --> |Yes| HasKey{"Has X-License-Key?"}
HasKey --> |No| Deny401["401 Unauthorized"]
HasKey --> |Yes| BFCheck["Brute-force sliding window"]
BFCheck --> |Blocked| Deny429["429 Too Many Requests"]
BFCheck --> |Allowed| CacheCheck["Cache hit?"]
CacheCheck --> |Yes| UseCache["Attach license info to request.state"]
CacheCheck --> |No| Validate["Blockchain/SQLite validation"]
Validate --> Valid{"Valid?"}
Valid --> |No| RecordFail["Record fail + 403"]
Valid --> |Yes| Cache["Cache license + 1hr TTL"]
Cache --> UseCache
UseCache --> Next
```

**Diagram sources**
- [license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)

**Section sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)

### Piracy Detection Middleware
Responsibilities:
- Monitor license usage patterns for suspicious activity
- Track license-to-IP ratios, rapid request rates, and failed validation attempts
- Integrate with license server threat detector for comprehensive protection
- Flag or block based on calculated threat level

Key behaviors:
- Configurable thresholds via environment variables
- Aggregation of usage over 10-minute windows
- Logging and alerting for flagged activities

```mermaid
flowchart TD
StartPD(["Analyze Request"]) --> Extract["Extract license_key, IP, UA"]
Extract --> Track["Track usage per license/IP"]
Track --> Patterns{"Detect patterns"}
Patterns --> Sharing{"License sharing (> threshold IPs)?"}
Patterns --> Rapid{"Rapid requests (> threshold/min)?"}
Patterns --> Brute{"Failed validations (> threshold/min)?"}
Patterns --> Agents{"Suspicious user agent?"}
Sharing --> Threats["Aggregate threats"]
Rapid --> Threats
Brute --> Threats
Agents --> Threats
Threats --> Level["Calculate threat level"]
Level --> Action{"Block/Flag/Allow"}
```

**Diagram sources**
- [piracy_detector.py:62-143](file://api/middleware/piracy_detector.py#L62-L143)

**Section sources**
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)

### License Server: Challenge-Response Authentication
Responsibilities:
- Cryptographic challenge-response to prevent replay and server spoofing
- Mutual authentication with server challenge and signature verification
- HMAC token generation and verification for lightweight validation
- Nonce replay protection with bounded cache and TTL

Security properties:
- RSA-4096 key pairs for strong hardware-bound licensing
- Anti-replay protection via nonce cache with 5-minute TTL
- Constant-time HMAC verification to prevent timing attacks

```mermaid
sequenceDiagram
participant Client as "Client"
participant Server as "ChallengeResponseAuthenticator"
Client->>Server : Request challenge
Server-->>Client : challenge + timestamp + expires_at
Client->>Server : Signed challenge (client signature)
Server->>Server : Verify signature + nonce TTL
Server-->>Client : Verification result
Server->>Client : Server challenge + signature (mutual auth)
Client->>Server : Verify server signature
Server-->>Client : Session established
```

**Diagram sources**
- [challenge_response.py:91-256](file://license_server/challenge_response.py#L91-L256)

**Section sources**
- [challenge_response.py:22-432](file://license_server/challenge_response.py#L22-L432)

### License Server: Hardware Fingerprinting and Binding
Responsibilities:
- Generate comprehensive hardware fingerprints from 10+ factors
- Calculate change scores and determine legitimacy thresholds
- Enforce hardware binding and tolerance for legitimate changes

Implementation highlights:
- Multi-factor collection (CPU, UUID, MAC, disk, GPU, RAM, OS, TPM)
- Change scoring with weighted components
- Deterministic SHA-256 fingerprint generation

```mermaid
flowchart TD
StartFP(["Generate Fingerprint"]) --> Collect["Collect 10+ factors"]
Collect --> Normalize["Normalize and concatenate"]
Normalize --> Hash["SHA-256 hash"]
Hash --> FP["Hardware fingerprint"]
FP --> Bind["Bind to license or compare"]
```

**Diagram sources**
- [fingerprint.py:35-68](file://license_server/fingerprint.py#L35-L68)

**Section sources**
- [fingerprint.py:16-351](file://license_server/fingerprint.py#L16-L351)

### License Server: Threat Detection and Automated Response
Responsibilities:
- Real-time detection of brute-force, token replay, geographic anomalies, and decoder signatures
- Automated blocking and suspension with configurable thresholds
- Logging and alerting for investigations

Key thresholds:
- Max validations per hour, hardware changes per day, geographic changes per hour
- Temporary IP blocks and license suspensions with persistent thresholds

```mermaid
flowchart TD
StartTD(["Analyze Validation Request"]) --> IPBlock["Known blocked IP?"]
StartTD --> Brute["Brute-force detection"]
StartTD --> Replay["Token replay detection"]
StartTD --> HW["Hardware anomaly"]
StartTD --> Geo["Geographic anomaly"]
StartTD --> Decoder["Decoder signature"]
Brute --> Score["Aggregate threats"]
Replay --> Score
HW --> Score
Geo --> Score
Decoder --> Score
Score --> Level["Calculate threat level"]
Level --> Action{"Allow/Challenge/Block/Investigate"}
```

**Diagram sources**
- [threat_detector.py:41-100](file://license_server/threat_detector.py#L41-L100)

**Section sources**
- [threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)

### License Server: Behavioral Analytics and Anomaly Detection
Responsibilities:
- AI-powered anomaly detection across validation frequency, geographic locations, hardware changes, temporal usage, data volume, and error rates
- Baseline building and updating with Redis-backed persistence
- Weighted scoring and concurrent usage detection

Scoring:
- 0.0–0.3: Normal
- 0.3–0.6: Monitor
- 0.6–0.8: Challenge
- 0.8–1.0: Block

```mermaid
flowchart TD
StartBA(["Analyze Usage Pattern"]) --> Baseline["Load baseline from Redis"]
Baseline --> |Missing| Init["Initialize baseline"]
Baseline --> |Present| Scores["Compute dimension scores"]
Scores --> Frequency["Frequency anomaly"]
Scores --> Geographic["Geographic anomaly"]
Scores --> Hardware["Hardware anomaly"]
Scores --> Temporal["Temporal anomaly"]
Scores --> Volume["Volume anomaly"]
Scores --> Error["Error rate anomaly"]
Scores --> Concurrent["Concurrent usage"]
Frequency --> Weight["Weighted aggregation"]
Geographic --> Weight
Hardware --> Weight
Temporal --> Weight
Volume --> Weight
Error --> Weight
Concurrent --> Weight
Weight --> Final["Final anomaly score"]
Final --> ActionBA{"Action: Allow/Challenge/Block"}
```

**Diagram sources**
- [behavioral_analytics.py:310-447](file://license_server/behavioral_analytics.py#L310-L447)

**Section sources**
- [behavioral_analytics.py:37-800](file://license_server/behavioral_analytics.py#L37-L800)

### License Server: Validation Routes and Issuance Workflows
Responsibilities:
- Validate license keys with hardware binding and threat pre-check
- Issue session tokens with JWT and AES-256-GCM encryption
- Provide status endpoints and 2FA-triggered validation

Workflow:
- Threat pre-check via ThreatDetector
- Database lookup and hardware binding verification
- Session token generation and audit logging

```mermaid
sequenceDiagram
participant Client as "Client"
participant Route as "Validation Route"
participant Threat as "ThreatDetector"
participant Auth as "LicenseAuthenticator"
participant DB as "PostgreSQL"
Client->>Route : POST /validate
Route->>Threat : Analyze threat
Threat-->>Route : Threat score/result
Route->>DB : Lookup license
DB-->>Route : License data
Route->>Auth : Validate hardware + generate token
Auth-->>Route : ValidationResponse + token
Route-->>Client : Response with token
```

**Diagram sources**
- [validation.py:60-134](file://license_server/routes/validation.py#L60-L134)
- [auth.py:235-347](file://license_server/auth.py#L235-L347)

**Section sources**
- [validation.py:60-134](file://license_server/routes/validation.py#L60-L134)
- [auth.py:30-367](file://license_server/auth.py#L30-L367)

### Validation Client Implementation
Responsibilities:
- Validate licenses with online/offline fallback and 24-hour caching
- Generate hardware fingerprints and enforce qubit limits
- Report usage back to the license server

Key features:
- Offline mode with grace period and cached token validation
- Hardware fingerprint generation from system attributes
- Permission gating before engine execution

```mermaid
flowchart TD
StartVC(["validate_before_execution"]) --> Validate["validate()"]
Validate --> Online{"Online validation?"}
Online --> |Success| Cache["Cache result (24h)"]
Online --> |Failure| Offline{"Offline mode?"}
Offline --> |Yes| Cached["Validate cached token"]
Offline --> |No| Deny["Return error"]
Online --> CheckLimit["Check qubit limit"]
Cached --> CheckLimit
CheckLimit --> Allowed{"Within limit?"}
Allowed --> |Yes| Permit["Return allowed"]
Allowed --> |No| Upgrade["Return upgrade required"]
```

**Diagram sources**
- [validation_client.py:113-161](file://license_server/validation_client.py#L113-L161)

**Section sources**
- [validation_client.py:31-416](file://license_server/validation_client.py#L31-L416)

### Kernel License Orchestrator
Responsibilities:
- Centralized validation with 24-hour cache and hardware binding enforcement
- Qubit limit checking per license tier
- Usage statistics tracking and cache invalidation

Integration:
- Uses LicenseValidationClient for server-side validation
- FAIL-CLOSED policy on validation errors
- Bounded caches to prevent memory leaks

```mermaid
flowchart TD
StartLO(["validate"]) --> CacheCheck["Check cache"]
CacheCheck --> |Hit| Expire{"Session expired?"}
Expire --> |Yes| Invalidate["Invalidate cache entry"]
Expire --> |No| ReturnCache["Return cached result"]
CacheCheck --> |Miss| Server["Validate with server/client"]
Server --> Valid{"Valid?"}
Valid --> |Yes| UpdateCache["Update cache + TTL"]
Valid --> |No| Deny["Return invalid result"]
UpdateCache --> ReturnValid["Return valid result"]
```

**Diagram sources**
- [license_orchestrator.py:91-194](file://kernel/license_orchestrator.py#L91-L194)

**Section sources**
- [license_orchestrator.py:28-430](file://kernel/license_orchestrator.py#L28-L430)

## Dependency Analysis
- API Gateway depends on kernel orchestrator for license enforcement and on license server for validation.
- Kernel orchestrator depends on validation client and license server for license verification and hardware binding.
- License server depends on PostgreSQL for persistence, Redis for threat/analytics, and cryptography libraries for challenge-response and encryption.
- Piracy detector middleware depends on license checker middleware for license state and integrates with threat detector.

```mermaid
graph TB
LC["LicenseChecker"] --> LO["LicenseOrchestrator"]
PD["PiracyDetector"] --> LC
LO --> VC["ValidationClient"]
VC --> LS["LicenseServer"]
LS --> DB["PostgreSQL"]
LS --> TH["ThreatDetector"]
LS --> BA["BehavioralAnalytics"]
LS --> CR["ChallengeResponse"]
LS --> FP["Fingerprint"]
```

**Diagram sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [license_orchestrator.py:28-430](file://kernel/license_orchestrator.py#L28-L430)
- [validation_client.py:31-416](file://license_server/validation_client.py#L31-L416)
- [main.py:178-266](file://license_server/main.py#L178-L266)

**Section sources**
- [license_checker.py:33-547](file://api/middleware/license_checker.py#L33-L547)
- [piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [license_orchestrator.py:28-430](file://kernel/license_orchestrator.py#L28-L430)
- [validation_client.py:31-416](file://license_server/validation_client.py#L31-L416)
- [main.py:178-266](file://license_server/main.py#L178-L266)

## Performance Considerations
- Caching: Both API middleware and kernel orchestrator use bounded LRU caches with TTL to minimize repeated validations and database calls.
- Brute-force protection: Sliding window counters with Redis or in-memory fallback prevent abuse without external dependencies.
- Asynchronous operations: License server routes use async PostgreSQL pools and Redis for non-blocking operations.
- Encryption overhead: AES-256-GCM and JWT introduce minimal latency compared to network calls; nonce caching avoids repeated crypto operations.
- Behavioral analytics: Baseline updates are asynchronous and capped to prevent performance degradation.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- License validation disabled in production: Ensure ENABLE_LICENSE_VALIDATION=true; otherwise, requests are rejected with 503.
- Brute-force blocked: Requests receive 429; wait for the 5-minute window to clear.
- Invalid license key: 403 with descriptive error; verify key format and status.
- Hardware mismatch: License bound to different machine; request hardware change via self-service API.
- Threat detection blocked: Review logs and adjust thresholds; temporary IP blocks are enforced.
- Offline mode failures: Ensure cached token exists and is within 24-hour window; otherwise, validation fails closed.

Operational endpoints:
- License self-service endpoints for viewing status, usage, sessions, compliance, and audit logs.

**Section sources**
- [license_checker.py:88-151](file://api/middleware/license_checker.py#L88-L151)
- [piracy_detector.py:280-339](file://api/middleware/piracy_detector.py#L280-L339)
- [license.py:121-416](file://api/routes/license.py#L121-L416)
- [threat_detector.py:298-321](file://license_server/threat_detector.py#L298-L321)

## Conclusion
The A.B.S.O.L.U.T.E. license and security validation system combines robust API enforcement, cryptographic challenge-response, hardware binding, and behavioral analytics to protect the platform against piracy and misuse. The design emphasizes fail-closed security, distributed validation, and operational resilience through caching and offline support.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Configuration Examples
- Environment variables for license server:
  - DATABASE_URL: PostgreSQL connection string
  - JWT_SECRET_KEY: HS256 signing key
  - JWT_EXPIRY_HOURS: Token lifetime
  - REDIS_URL: Redis connection for threat/analytics
  - ALLOWED_ORIGINS: CORS origins list
- API middleware:
  - ENABLE_LICENSE_VALIDATION: Enable/disable enforcement
  - TEST_MODE: Allow passthrough for integration tests
  - PIRACY_MAX_IPS: Maximum IPs per license for sharing detection
- Kernel:
  - ABSOLUTE_LICENSE_SERVER: License server URL override
  - Offline mode: Graceful degradation with 24-hour cache

**Section sources**
- [main.py:28-90](file://license_server/main.py#L28-L90)
- [license_checker.py:45-51](file://api/middleware/license_checker.py#L45-L51)
- [piracy_detector.py:50-52](file://api/middleware/piracy_detector.py#L50-L52)
- [license_orchestrator.py:61-64](file://kernel/license_orchestrator.py#L61-L64)

### License Tiers and Limits
- Starter: Up to 1,023 qubits, monthly validation cap, single session
- Professional: Up to 5 billion qubits, higher validation cap, multiple sessions
- Enterprise: Up to 5 billion qubits, highest validation cap, many sessions
- Unlimited: No qubit or validation caps

**Section sources**
- [license.py:44-49](file://api/routes/license.py#L44-L49)
- [models.py:16-31](file://license_server/models.py#L16-L31)

### Enforcement Policies
- Brute-force protection: 20 invalid attempts per 5 minutes per IP; temporary block
- Hardware binding: Strict enforcement; tolerance score governs acceptable changes
- Threat scoring: Automated actions based on aggregated threat signals
- Piracy detection: License sharing, rapid usage, suspicious agents, and failed validations trigger alerts or blocks

**Section sources**
- [license_checker.py:40-43](file://api/middleware/license_checker.py#L40-L43)
- [threat_detector.py:32-40](file://license_server/threat_detector.py#L32-L40)
- [piracy_detector.py:46-54](file://api/middleware/piracy_detector.py#L46-L54)