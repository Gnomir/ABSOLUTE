# Business Rules Management

<cite>
**Referenced Files in This Document**
- [business/__init__.py](file://business/__init__.py)
- [business/charity_allocation.py](file://business/charity_allocation.py)
- [business/db_handler.py](file://business/db_handler.py)
- [api/middleware/license_checker.py](file://api/middleware/license_checker.py)
- [api/middleware/rls_enforcement.py](file://api/middleware/rls_enforcement.py)
- [api/middleware/piracy_detector.py](file://api/middleware/piracy_detector.py)
- [api/routes/subscriptions.py](file://api/routes/subscriptions.py)
- [kernel/license_orchestrator.py](file://kernel/license_orchestrator.py)
- [kernel/types.py](file://kernel/types.py)
- [license_server/auth.py](file://license_server/auth.py)
- [license_server/models.py](file://license_server/models.py)
- [license_server/routes/validation.py](file://license_server/routes/validation.py)
- [license_server/threat_detector.py](file://license_server/threat_detector.py)
- [docs/for-clients/COMMERCIAL_PRICING_STRATEGY.md](file://docs/for-clients/COMMERCIAL_PRICING_STRATEGY.md)
- [docs/technical/SYSTEM_ARCHITECTURE_GUIDE.md](file://docs/technical/SYSTEM_ARCHITECTURE_GUIDE.md)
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
This document describes the business rules management system that governs license tier enforcement, usage quotas, revenue sharing, and compliance automation. It explains dynamic pricing models, subscription management, entitlement validation, and the charity allocation framework. It also documents integration with billing systems, usage tracking, and audit trail generation, and provides concrete examples for license validation workflows, quota enforcement, and compliance reporting. Regulatory compliance, financial reporting requirements, and stakeholder transparency mechanisms are addressed through documented policies and technical controls.

## Project Structure
The business rules system spans several layers:
- API middleware for license validation, rate limiting, and row-level security
- Kernel orchestrator for license validation, caching, and quota enforcement
- License server for cryptographic validation, hardware binding, and audit logging
- Subscription and billing APIs for Stripe integration and plan management
- Business modules for charity allocation and revenue analytics
- Documentation that defines pricing strategy and system architecture

```mermaid
graph TB
subgraph "API Layer"
MW1["License Checker<br/>(api/middleware/license_checker.py)"]
MW2["RLS Enforcement<br/>(api/middleware/rls_enforcement.py)"]
MW3["Piracy Detector<br/>(api/middleware/piracy_detector.py)"]
SUB["Subscriptions API<br/>(api/routes/subscriptions.py)"]
end
subgraph "Kernel"
K_ORCH["License Orchestrator<br/>(kernel/license_orchestrator.py)"]
TYPES["Types & Limits<br/>(kernel/types.py)"]
end
subgraph "License Server"
AUTH["Auth System<br/>(license_server/auth.py)"]
VAL["Validation Routes<br/>(license_server/routes/validation.py)"]
TD["Threat Detector<br/>(license_server/threat_detector.py)"]
MODELS["Models & DB Schema<br/>(license_server/models.py)"]
end
subgraph "Business"
CHARITY["Charity Allocation<br/>(business/charity_allocation.py)"]
DBH["DB Handler<br/>(business/db_handler.py)"]
end
MW1 --> K_ORCH
K_ORCH --> AUTH
AUTH --> VAL
VAL --> MODELS
MW2 --> SUB
MW3 --> VAL
SUB --> DBH
DBH --> CHARITY
```

**Diagram sources**
- [api/middleware/license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [api/middleware/rls_enforcement.py:1-138](file://api/middleware/rls_enforcement.py#L1-L138)
- [api/middleware/piracy_detector.py:1-339](file://api/middleware/piracy_detector.py#L1-L339)
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [kernel/types.py:1-170](file://kernel/types.py#L1-L170)
- [license_server/auth.py:1-367](file://license_server/auth.py#L1-L367)
- [license_server/routes/validation.py:1-217](file://license_server/routes/validation.py#L1-L217)
- [license_server/threat_detector.py:1-394](file://license_server/threat_detector.py#L1-L394)
- [license_server/models.py:1-493](file://license_server/models.py#L1-L493)
- [business/charity_allocation.py:1-91](file://business/charity_allocation.py#L1-L91)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)

**Section sources**
- [api/middleware/license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [api/middleware/rls_enforcement.py:1-138](file://api/middleware/rls_enforcement.py#L1-L138)
- [api/middleware/piracy_detector.py:1-339](file://api/middleware/piracy_detector.py#L1-L339)
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [kernel/types.py:1-170](file://kernel/types.py#L1-L170)
- [license_server/auth.py:1-367](file://license_server/auth.py#L1-L367)
- [license_server/routes/validation.py:1-217](file://license_server/routes/validation.py#L1-L217)
- [license_server/threat_detector.py:1-394](file://license_server/threat_detector.py#L1-L394)
- [license_server/models.py:1-493](file://license_server/models.py#L1-L493)
- [business/charity_allocation.py:1-91](file://business/charity_allocation.py#L1-L91)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)

## Core Components
- License validation and enforcement:
  - API middleware enforces license validation, rate limiting, and RLS.
  - Kernel orchestrator caches validation results, enforces qubit limits, and tracks usage.
  - License server performs cryptographic validation, hardware binding, and audit logging.
- Dynamic pricing and subscriptions:
  - Stripe-backed subscription management with plan tiers aligned to qubit limits.
  - Automatic license provisioning upon successful payment.
- Compliance and anti-piracy:
  - Threat detection and piracy detection analyze suspicious patterns.
  - RLS ensures tenant isolation for protected endpoints.
- Revenue sharing and charity allocation:
  - Automated allocation of 60% of revenue to a designated foundation.
  - PostgreSQL-backed analytics and audit tables.

**Section sources**
- [api/middleware/license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [license_server/auth.py:1-367](file://license_server/auth.py#L1-L367)
- [license_server/routes/validation.py:1-217](file://license_server/routes/validation.py#L1-L217)
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [business/charity_allocation.py:1-91](file://business/charity_allocation.py#L1-L91)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)

## Architecture Overview
The system integrates API validation, kernel enforcement, and license server verification with Stripe billing and PostgreSQL analytics. The middleware stack enforces security and compliance, while the kernel orchestrator centralizes license validation and quota enforcement. The license server provides cryptographic validation and audit trails. Business modules manage charity allocation and revenue analytics.

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "API Gateway<br/>(FastAPI)"
participant MW as "License Checker<br/>(Middleware)"
participant Kernel as "License Orchestrator"
participant LS as "License Server"
participant Stripe as "Stripe Billing"
Client->>API : "POST /api/v1/optimize"
API->>MW : "Pass request"
MW->>MW : "Validate X-License-Key"
MW->>Kernel : "Cache miss → validate"
Kernel->>LS : "Validate license + hardware binding"
LS-->>Kernel : "Validation result + session token"
Kernel-->>MW : "ValidationResult"
MW-->>API : "Proceed or block"
API-->>Client : "Response"
Note over Stripe,LS : "Billing updates and license provisioning occur asynchronously"
```

**Diagram sources**
- [api/middleware/license_checker.py:73-228](file://api/middleware/license_checker.py#L73-L228)
- [kernel/license_orchestrator.py:91-194](file://kernel/license_orchestrator.py#L91-L194)
- [license_server/auth.py:235-347](file://license_server/auth.py#L235-L347)
- [api/routes/subscriptions.py:135-206](file://api/routes/subscriptions.py#L135-L206)

## Detailed Component Analysis

### License Validation and Enforcement
- API middleware:
  - Enforces license validation by default in production, with safe exemptions for development endpoints.
  - Implements brute-force protection and LRU-bounded caches for license keys and failed attempts.
  - Supports fallback to SQLite for local environments and blockchain validation for production.
- Kernel orchestrator:
  - Centralized validation with 24-hour cache TTL and hardware binding enforcement.
  - Checks qubit limits per tier and records usage statistics.
  - Provides fail-closed behavior on validation errors.
- License server:
  - Generates encrypted session tokens with JWT and AES-256-GCM.
  - Performs hardware binding validation and maintains audit logs.
  - Integrates threat detection to block suspicious activity.

```mermaid
classDiagram
class LicenseValidator {
+enabled : bool
+__call__(request, call_next)
+invalidate_license(license_key)
-_validate_license_blockchain(...)
-_validate_license_sqlite(...)
}
class LicenseOrchestrator {
+validate(license_key, hardware_id)
+check_qubit_limit(license_key, requested_qubits)
+record_usage(license_key, computation)
+invalidate(license_key)
}
class LicenseAuthenticator {
+generate_session_token(license)
+validate_session_token(encrypted_token)
+validate_license_against_hardware(license, hardware_fingerprint)
}
LicenseValidator --> LicenseOrchestrator : "calls validation"
LicenseOrchestrator --> LicenseAuthenticator : "generates tokens"
```

**Diagram sources**
- [api/middleware/license_checker.py:33-228](file://api/middleware/license_checker.py#L33-L228)
- [kernel/license_orchestrator.py:28-194](file://kernel/license_orchestrator.py#L28-L194)
- [license_server/auth.py:30-144](file://license_server/auth.py#L30-L144)

**Section sources**
- [api/middleware/license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [license_server/auth.py:1-367](file://license_server/auth.py#L1-L367)
- [license_server/routes/validation.py:1-217](file://license_server/routes/validation.py#L1-L217)

### Dynamic Pricing Models and Subscription Management
- Tiers and limits:
  - Starter, Professional, Enterprise, Unlimited tiers with qubit limits and concurrent sessions.
  - Aligns pricing with O(1) computational architecture and infrastructure costs.
- Stripe integration:
  - Creates checkout sessions, manages upgrades/downgrades, and cancels subscriptions.
  - Provisions licenses locally upon successful payment completion.
- Usage alignment:
  - Subscription status endpoint falls back to license-based tier info when Stripe is unavailable.

```mermaid
flowchart TD
Start(["User selects plan"]) --> CreateCheckout["Create Stripe Checkout Session"]
CreateCheckout --> Pay["Customer pays"]
Pay --> Webhook["Stripe Webhook: checkout.completed"]
Webhook --> Provision["Provision license in SQLite"]
Provision --> Ready["License ready for validation"]
Ready --> End(["User can compute"])
```

**Diagram sources**
- [api/routes/subscriptions.py:358-470](file://api/routes/subscriptions.py#L358-L470)
- [api/routes/subscriptions.py:135-206](file://api/routes/subscriptions.py#L135-L206)

**Section sources**
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [docs/for-clients/COMMERCIAL_PRICING_STRATEGY.md:1-928](file://docs/for-clients/COMMERCIAL_PRICING_STRATEGY.md#L1-L928)

### Entitlement Validation and Quota Enforcement
- License tiers and qubit limits:
  - Defined in kernel types and enforced by orchestrator.
- Quota enforcement:
  - Orchestrator checks cached validation and compares requested qubits to max allowed.
- Usage tracking:
  - Records computation counts, qubits processed, and execution time per license.

```mermaid
flowchart TD
Req(["Compute request"]) --> CheckCache["Check cached license"]
CheckCache --> |Valid & not expired| Compare["Compare requested qubits vs max"]
Compare --> |Exceeded| Deny["Deny with upgrade suggestion"]
Compare --> |Allowed| Execute["Execute computation"]
CheckCache --> |Missing/Expired| Validate["Validate license"]
Validate --> Cache["Cache result"]
Cache --> Compare
```

**Diagram sources**
- [kernel/license_orchestrator.py:323-373](file://kernel/license_orchestrator.py#L323-L373)
- [kernel/types.py:45-51](file://kernel/types.py#L45-L51)

**Section sources**
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [kernel/types.py:1-170](file://kernel/types.py#L1-L170)

### Compliance Automation and Anti-Piracy
- Row-level security:
  - Middleware attaches user context for protected endpoints to prevent cross-tenant access.
- Piracy detection:
  - Tracks license sharing, rapid request patterns, and suspicious user agents.
  - Blocks or flags critical threats.
- Threat detection:
  - Real-time detection of brute force, token replay, hardware anomalies, and geographic impossibilities.

```mermaid
sequenceDiagram
participant API as "API"
participant RLS as "RLS Enforcement"
participant PD as "Piracy Detector"
participant TD as "Threat Detector"
API->>RLS : "Attach user_id for protected endpoints"
API->>PD : "Analyze request for suspicious patterns"
PD-->>API : "Threat level + flag/block decision"
API->>TD : "Pre-validate with threat checks"
TD-->>API : "Allow/challenge/block"
```

**Diagram sources**
- [api/middleware/rls_enforcement.py:19-137](file://api/middleware/rls_enforcement.py#L19-L137)
- [api/middleware/piracy_detector.py:28-339](file://api/middleware/piracy_detector.py#L28-L339)
- [license_server/threat_detector.py:15-394](file://license_server/threat_detector.py#L15-L394)

**Section sources**
- [api/middleware/rls_enforcement.py:1-138](file://api/middleware/rls_enforcement.py#L1-L138)
- [api/middleware/piracy_detector.py:1-339](file://api/middleware/piracy_detector.py#L1-L339)
- [license_server/threat_detector.py:1-394](file://license_server/threat_detector.py#L1-L394)

### Charity Allocation Framework and Revenue Distribution
- Allocation policy:
  - 60% to Come Back Alive Foundation, 20% to RealityForge operations, 15% to R&D, 5% to inventor.
- Implementation:
  - Manager tracks totals and maintains allocation history.
  - Database handler records allocations and provides summaries.
- Transparency:
  - Audit tables and analytics enable revenue and charity reporting.

```mermaid
flowchart TD
Revenue["Total Revenue"] --> Allocate["Allocate per policy"]
Allocate --> Record["Record allocation in DB"]
Record --> Summary["Generate allocation summary"]
Summary --> Report["Revenue & charity analytics"]
```

**Diagram sources**
- [business/charity_allocation.py:10-91](file://business/charity_allocation.py#L10-L91)
- [business/db_handler.py:477-534](file://business/db_handler.py#L477-L534)

**Section sources**
- [business/charity_allocation.py:1-91](file://business/charity_allocation.py#L1-L91)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)

### Integration with Billing Systems, Usage Tracking, and Audit Trails
- Billing:
  - Stripe checkout, subscription management, and invoice retrieval.
  - License provisioning on successful payment.
- Usage tracking:
  - Kernel orchestrator records usage per license.
  - Database handler logs customer usage and billing records.
- Audit trails:
  - License server writes validation logs with IP, hardware, user agent, and response time.
  - Threat detector logs suspicious activities.

```mermaid
erDiagram
CUSTOMERS {
serial id PK
varchar customer_id UK
varchar company_name
varchar contact_email
varchar plan_type
real monthly_revenue
timestamptz created_at
varchar status
}
BILLING {
serial id PK
varchar customer_id FK
real amount
varchar currency
varchar billing_period
boolean paid
timestamptz created_at
}
USAGE_LOGS {
serial id PK
varchar customer_id FK
varchar endpoint
integer qubit_count
real computation_time
timestamptz timestamp
}
CHARITY_ALLOCATIONS {
serial id PK
real total_revenue
real charity_amount
real charity_percent
varchar charity_fund
timestamptz allocation_date
}
CUSTOMERS ||--o{ BILLING : "has"
CUSTOMERS ||--o{ USAGE_LOGS : "has"
```

**Diagram sources**
- [business/db_handler.py:84-229](file://business/db_handler.py#L84-L229)

**Section sources**
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [kernel/license_orchestrator.py:375-416](file://kernel/license_orchestrator.py#L375-L416)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)
- [license_server/routes/validation.py:31-133](file://license_server/routes/validation.py#L31-L133)

## Dependency Analysis
- Coupling:
  - API middleware depends on kernel orchestrator for validation decisions.
  - Kernel orchestrator depends on license server for cryptographic validation.
  - Subscription API depends on Stripe for payment processing and on local SQLite for license provisioning.
  - Business modules depend on PostgreSQL for analytics and charity tracking.
- Cohesion:
  - Each component encapsulates a single responsibility: validation, enforcement, billing, compliance, or analytics.
- External dependencies:
  - Stripe for payments, Redis for caching, PostgreSQL for persistence, JWT and AES for security.

```mermaid
graph LR
API["API Middleware"] --> KERNEL["License Orchestrator"]
KERNEL --> LS["License Server"]
API --> SUB["Subscriptions API"]
SUB --> STRIPE["Stripe"]
API --> RLS["RLS Enforcement"]
API --> PD["Piracy Detector"]
LS --> TD["Threat Detector"]
SUB --> DB["PostgreSQL"]
DB --> BUSINESS["Business Analytics"]
BUSINESS --> CHARITY["Charity Allocation"]
```

**Diagram sources**
- [api/middleware/license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [license_server/auth.py:1-367](file://license_server/auth.py#L1-L367)
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)
- [business/charity_allocation.py:1-91](file://business/charity_allocation.py#L1-L91)

**Section sources**
- [api/middleware/license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [license_server/auth.py:1-367](file://license_server/auth.py#L1-L367)
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)
- [business/charity_allocation.py:1-91](file://business/charity_allocation.py#L1-L91)

## Performance Considerations
- Caching:
  - Kernel validation cache and license checker cache use bounded LRU with TTL to prevent memory exhaustion.
- Throughput:
  - O(1) engine architecture delivers constant-time computation independent of qubit count.
- Scalability:
  - Horizontal scaling of API servers, Redis clustering, and PostgreSQL read replicas.
- Latency:
  - Deterministic amplitude computation and result caching improve response times.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- License validation failures:
  - Check ENABLE_LICENSE_VALIDATION environment variable and ensure license key is provided.
  - Review license server logs and validation responses for error codes.
- Quota enforcement:
  - Confirm cached validation and qubit limits; invalidate cache if license was recently updated.
- Subscription provisioning:
  - Verify Stripe webhook delivery and local license creation in SQLite.
- Compliance issues:
  - Investigate flagged IPs and licenses; review threat detector logs and piracy detection statistics.

**Section sources**
- [api/middleware/license_checker.py:1-547](file://api/middleware/license_checker.py#L1-L547)
- [kernel/license_orchestrator.py:1-430](file://kernel/license_orchestrator.py#L1-L430)
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)
- [api/middleware/piracy_detector.py:1-339](file://api/middleware/piracy_detector.py#L1-L339)
- [license_server/threat_detector.py:1-394](file://license_server/threat_detector.py#L1-L394)

## Conclusion
The business rules management system enforces license tier-based entitlements, dynamically aligns pricing with computational capabilities, and automates compliance and anti-piracy measures. It integrates billing, usage tracking, and audit trails to ensure transparency and sustainability. The charity allocation framework reflects mission-aligned practices, while robust technical controls protect against misuse and maintain system integrity.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Regulatory Compliance and Financial Reporting
- Compliance:
  - Row-level security and application-level isolation prevent cross-tenant data access.
  - Threat detection and piracy monitoring mitigate fraud and unauthorized use.
- Financial reporting:
  - PostgreSQL tables capture usage, billing, and charity allocations for analytics.
  - Stripe invoices and subscription records support financial reconciliation.

**Section sources**
- [api/middleware/rls_enforcement.py:1-138](file://api/middleware/rls_enforcement.py#L1-L138)
- [business/db_handler.py:1-638](file://business/db_handler.py#L1-L638)
- [api/routes/subscriptions.py:1-800](file://api/routes/subscriptions.py#L1-L800)

### Stakeholder Transparency Mechanisms
- Pricing strategy:
  - Documented commercial pricing aligned with O(1) architecture and tier capabilities.
- System architecture:
  - Technical guide outlines engine selection, middleware stack, and deployment architecture.

**Section sources**
- [docs/for-clients/COMMERCIAL_PRICING_STRATEGY.md:1-928](file://docs/for-clients/COMMERCIAL_PRICING_STRATEGY.md#L1-L928)
- [docs/technical/SYSTEM_ARCHITECTURE_GUIDE.md:1-1407](file://docs/technical/SYSTEM_ARCHITECTURE_GUIDE.md#L1-L1407)