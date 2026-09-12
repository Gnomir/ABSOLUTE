# Administrative API

<cite>
**Referenced Files in This Document**
- [admin.py](file://api/routes/admin.py)
- [jwt_auth.py](file://api/middleware/jwt_auth.py)
- [models.py](file://api/db/models.py)
- [subscriptions.py](file://api/routes/subscriptions.py)
- [license.py](file://api/routes/license.py)
- [finance.py](file://api/routes/finance.py)
- [_engine_shared.py](file://api/routes/_engine_shared.py)
- [roi.py](file://api/routes/roi.py)
- [admin.py](file://license_server/routes/admin.py)
- [input_validator.py](file://license_server/security/input_validator.py)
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
This document provides comprehensive administrative API documentation for user management, billing, license administration, and ROI calculation services. It covers HTTP methods, URL patterns, request/response schemas, role-based access control, security measures, and operational workflows. Administrative endpoints are designed for internal operators and require strict authentication and authorization controls.

## Project Structure
Administrative APIs are implemented across multiple route modules and middleware layers:
- Admin panel endpoints for user/license/job/billing/system analytics
- JWT authentication and authorization
- License server admin endpoints with API key authentication
- Subscription and billing integration with Stripe
- Finance module with quantum engines and license checks
- ROI calculator for prospective clients

```mermaid
graph TB
subgraph "Admin API"
A1["api/routes/admin.py"]
A2["api/middleware/jwt_auth.py"]
A3["api/db/models.py"]
end
subgraph "License Server Admin"
L1["license_server/routes/admin.py"]
L2["license_server/security/input_validator.py"]
end
subgraph "Billing & Subscriptions"
B1["api/routes/subscriptions.py"]
B2["api/routes/license.py"]
end
subgraph "Analytics & Engines"
E1["api/routes/finance.py"]
E2["_engine_shared.py"]
E3["api/routes/roi.py"]
end
A1 --> A2
A1 --> A3
L1 --> L2
B1 --> B2
E1 --> E2
```

**Diagram sources**
- [admin.py:1-1457](file://api/routes/admin.py#L1-L1457)
- [jwt_auth.py:1-712](file://api/middleware/jwt_auth.py#L1-L712)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [admin.py:1-842](file://license_server/routes/admin.py#L1-L842)
- [input_validator.py:1-370](file://license_server/security/input_validator.py#L1-L370)
- [subscriptions.py:1-1202](file://api/routes/subscriptions.py#L1-L1202)
- [license.py:1-416](file://api/routes/license.py#L1-L416)
- [finance.py:1-515](file://api/routes/finance.py#L1-L515)
- [_engine_shared.py:1-393](file://api/routes/_engine_shared.py#L1-L393)
- [roi.py:1-397](file://api/routes/roi.py#L1-L397)

**Section sources**
- [admin.py:1-1457](file://api/routes/admin.py#L1-L1457)
- [jwt_auth.py:1-712](file://api/middleware/jwt_auth.py#L1-L712)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [admin.py:1-842](file://license_server/routes/admin.py#L1-L842)
- [input_validator.py:1-370](file://license_server/security/input_validator.py#L1-L370)
- [subscriptions.py:1-1202](file://api/routes/subscriptions.py#L1-L1202)
- [license.py:1-416](file://api/routes/license.py#L1-L416)
- [finance.py:1-515](file://api/routes/finance.py#L1-L515)
- [_engine_shared.py:1-393](file://api/routes/_engine_shared.py#L1-L393)
- [roi.py:1-397](file://api/routes/roi.py#L1-L397)

## Core Components
- Admin panel router with user/license/job/billing/system endpoints
- JWT authentication middleware for admin routes
- License server admin endpoints with API key authentication
- Subscription management with Stripe integration
- Finance module with quantum engines and license tier validation
- ROI calculator for prospective clients

Key responsibilities:
- User management: list, view, suspend, activate
- License management: create, suspend, reactivate, delete
- Compute job monitoring and statistics
- Subscription and billing oversight
- System analytics and health
- Revenue tracking and reporting
- Fraud detection, portfolio optimization, risk assessment
- ROI estimation for logistics, finance, pharma, and government sectors

**Section sources**
- [admin.py:1-1457](file://api/routes/admin.py#L1-L1457)
- [jwt_auth.py:1-712](file://api/middleware/jwt_auth.py#L1-L712)
- [admin.py:1-842](file://license_server/routes/admin.py#L1-L842)
- [subscriptions.py:1-1202](file://api/routes/subscriptions.py#L1-L1202)
- [finance.py:1-515](file://api/routes/finance.py#L1-L515)
- [roi.py:1-397](file://api/routes/roi.py#L1-L397)

## Architecture Overview
Administrative workflows involve:
- Admin authentication via JWT bearer tokens
- License server validation for admin operations
- Database operations against PostgreSQL models
- Stripe integration for billing and subscriptions
- Quantum engines for finance analytics with license tier checks

```mermaid
sequenceDiagram
participant Admin as "Admin Client"
participant API as "Admin Router (/api/v1/admin)"
participant Auth as "JWT Middleware"
participant DB as "PostgreSQL Models"
participant Stripe as "Stripe API"
Admin->>API : "POST /api/v1/admin/licenses/create"
API->>Auth : "verify_admin()"
Auth-->>API : "admin user info"
API->>DB : "create License record"
DB-->>API : "License created"
API-->>Admin : "201 Created"
Admin->>API : "POST /api/v1/billing/subscribe"
API->>Stripe : "create Checkout session"
Stripe-->>API : "checkout_url"
API-->>Admin : "200 OK {checkout_url}"
```

**Diagram sources**
- [admin.py:334-412](file://api/routes/admin.py#L334-L412)
- [jwt_auth.py:664-712](file://api/middleware/jwt_auth.py#L664-L712)
- [models.py:94-137](file://api/db/models.py#L94-L137)
- [subscriptions.py:358-470](file://api/routes/subscriptions.py#L358-L470)

**Section sources**
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)
- [jwt_auth.py:664-712](file://api/middleware/jwt_auth.py#L664-L712)
- [models.py:94-137](file://api/db/models.py#L94-L137)
- [subscriptions.py:358-470](file://api/routes/subscriptions.py#L358-L470)

## Detailed Component Analysis

### Admin Panel API
Administrative endpoints for user and license management, compute job monitoring, and system analytics.

- Authentication
  - Endpoint: GET /api/v1/admin/users
  - Requires: Bearer JWT token with role=admin
  - Response: Paginated list of users with filters and search

- User Management
  - GET /api/v1/admin/users
    - Filters: status (active, suspended)
    - Search: email
    - Pagination: limit, offset
  - GET /api/v1/admin/users/{user_id}
    - Returns user details, associated licenses, job count, and subscription
  - POST /api/v1/admin/users/{user_id}/suspend
    - Suspends user account
  - POST /api/v1/admin/users/{user_id}/activate
    - Activates suspended user account

- License Management
  - GET /api/v1/admin/licenses
    - Filters: status (active, suspended, expired, cancelled)
    - Filters: tier (starter, professional, enterprise, unlimited)
    - Search: license_key or user_id
    - Pagination: limit, offset
  - POST /api/v1/admin/licenses/create
    - Request body: user_id, tier, max_qubits, expires_in_days, notes
  - POST /api/v1/admin/licenses/{license_key}/suspend
    - Suspends license and invalidates caches
  - POST /api/v1/admin/licenses/{license_key}/reactivate
    - Reactivates suspended license
  - DELETE /api/v1/admin/licenses/{license_key}
    - Permanently deletes license and invalidates caches

- Compute Jobs Monitoring
  - GET /api/v1/admin/compute-jobs/stats
    - Returns total jobs, completed, failed, average execution time, and ops/sec

- System Analytics
  - GET /api/v1/admin/system/health
    - Returns system status, database connectivity, user/license/job counts, revenue, uptime

- Request/Response Schemas
  - AdminLicenseCreate: user_id, tier, max_qubits, expires_in_days, notes
  - AdminLicenseResponse: license_key, user_id, tier, status, max_qubits, created_at, expires_at
  - AdminUserResponse: user_id, email, role, status, created_at, last_login
  - AdminJobStats: total_jobs, completed_jobs, failed_jobs, avg_execution_time_ms, avg_ops_per_sec, total_execution_time_ms
  - AdminRevenueStats: total_invoices, paid_invoices, total_revenue_cents, avg_invoice_cents
  - AdminSystemHealth: status, database, total_users, active_licenses, total_jobs, total_revenue_cents, uptime_hours, timestamp

- Examples
  - Bulk license creation: POST /api/v1/admin/licenses/create with array of license requests
  - License suspension workflow: GET license details, suspend license, invalidate caches, confirm suspension
  - User account lifecycle: suspend user, reactivate user, view user details with licenses and jobs

**Section sources**
- [admin.py:248-580](file://api/routes/admin.py#L248-L580)
- [admin.py:586-800](file://api/routes/admin.py#L586-L800)
- [models.py:67-137](file://api/db/models.py#L67-L137)

### License Server Admin API
Admin endpoints for license management with API key authentication.

- Authentication
  - Header: X-API-Key
  - Roles: admin, super_admin (revocation requires super_admin)

- Endpoints
  - GET /licenses
    - Filters: status, tier, search
    - Pagination: limit, offset
  - GET /licenses/{license_key}
    - Returns license details, validation history, threat events
  - POST /licenses/create
    - Request body: tier, customer_email, customer_name, company_name, hardware_id, modules, max_validations_per_month, expires_at
  - POST /licenses/{license_key}/suspend
    - Optional body: reason
  - POST /licenses/{license_key}/activate
  - POST /licenses/{license_key}/revoke
    - Requires super_admin, body: reason
  - GET /statistics
    - Returns license counts by status and tier

- Input Validation
  - License key format validation (old/new format)
  - Email, name, tier, UUID, integer range, hardware fingerprint validation
  - HMAC signature verification for license keys

- Examples
  - License creation with tier validation and expiry calculation
  - License suspension with reason logging
  - License revocation workflow requiring super_admin role

**Section sources**
- [admin.py:124-771](file://license_server/routes/admin.py#L124-L771)
- [input_validator.py:174-366](file://license_server/security/input_validator.py#L174-L366)

### Subscription & Billing API
Enterprise-grade subscription management integrated with Stripe.

- Endpoints
  - POST /billing/subscribe
    - Request body: plan, billing_cycle, success_url, cancel_url
    - Creates Stripe Checkout session
  - POST /billing/upgrade
    - Request body: new_plan, billing_cycle
    - Updates Stripe subscription with proration
  - POST /billing/cancel
    - Cancels subscription at end of billing period
  - GET /billing/subscription
    - Returns current subscription details and limits
  - GET /billing/invoices
    - Returns invoice history for user

- Models
  - Plan definitions: starter, professional, enterprise, unlimited
  - Price IDs for monthly/annual billing cycles
  - SubscriptionStatus, CheckoutSession, InvoiceItem response models

- Examples
  - New subscription workflow: create checkout session, redirect to Stripe, handle webhook
  - Plan upgrade/downgrade with proration
  - Subscription cancellation at billing period end

**Section sources**
- [subscriptions.py:358-741](file://api/routes/subscriptions.py#L358-L741)
- [models.py:194-239](file://api/db/models.py#L194-L239)

### Finance Module (Quantum Engines)
Finance endpoints leveraging quantum engines with license tier validation.

- Endpoints
  - POST /finance/fraud
    - Request body: transactions, sensitivity
    - Response: fraud detection results, accuracy, computation time
  - POST /finance/portfolio
    - Request body: assets, budget, risk_tolerance, target_return_pct
    - Response: optimal allocation, Sharpe ratio, risk metrics
  - POST /finance/risk
    - Request body: positions, portfolio_value, confidence_level_pct, time_horizon_days
    - Response: VaR, CVaR, risk rating, recommendations
  - GET /finance/capabilities
    - Returns module capabilities and engine information

- License Validation
  - _check_license(request, qubits) validates tier vs qubit count
  - Circuit breaker prevents cascading failures
  - Engine routing: Rust native, WASM log-scalar, WASM unlimited sovereign, Python fallback

- Examples
  - Fraud detection with quantum anomaly scoring
  - Portfolio optimization with amplitude amplification
  - Risk assessment with VaR/CVaR calculations

**Section sources**
- [finance.py:79-471](file://api/routes/finance.py#L79-L471)
- [_engine_shared.py:235-352](file://api/routes/_engine_shared.py#L235-L352)

### ROI Calculator
Public ROI calculator for prospective clients without requiring a license key.

- Endpoints
  - POST /api/v1/roi/logistics
  - POST /api/v1/roi/finance
  - POST /api/v1/roi/pharma
  - POST /api/v1/roi/government

- Request/Response Schemas
  - LogisticsROIRequest, FinanceROIRequest, PharmaROIRequest, GovernmentROIRequest
  - ROIResponse with metrics, savings, recommended tier, payback period

- Examples
  - ROI estimation for logistics fleet optimization
  - ROI estimation for financial fraud detection and portfolio optimization
  - ROI estimation for pharmaceutical screening and government budget optimization

**Section sources**
- [roi.py:85-397](file://api/routes/roi.py#L85-L397)

### Role-Based Access Control and Security
- Admin authentication
  - verify_admin(): validates JWT token and ensures role=admin
  - Returns user_id and role for audit trails
- License server admin
  - verify_admin_api_key(): validates X-API-Key header and role
  - Supports admin and super_admin roles
- JWT authentication
  - get_current_user(): validates Bearer token from Authorization header
  - Token revocation via Redis-backed store with local fallback
  - Password hashing with SHA3-512 + bcrypt hybrid

- Examples
  - Admin login flow: obtain JWT, use in Authorization header for admin endpoints
  - API key generation and usage for license server admin operations
  - Token revocation across workers using Redis

**Section sources**
- [admin.py:127-169](file://api/routes/admin.py#L127-L169)
- [admin.py:32-120](file://license_server/routes/admin.py#L32-L120)
- [jwt_auth.py:664-712](file://api/middleware/jwt_auth.py#L664-L712)

## Dependency Analysis
Administrative components depend on:
- JWT authentication for admin routes
- PostgreSQL models for user/license/job/subscription data
- Stripe SDK for billing operations
- Quantum engines via shared utilities
- License server for license validation and management

```mermaid
graph TB
Admin["Admin Router"] --> JWT["JWT Middleware"]
Admin --> Models["PostgreSQL Models"]
Admin --> Stripe["Stripe SDK"]
Finance["Finance Router"] --> Engines["_engine_shared"]
LicenseServer["License Server Admin"] --> Validator["Input Validator"]
```

**Diagram sources**
- [admin.py:1-1457](file://api/routes/admin.py#L1-L1457)
- [jwt_auth.py:1-712](file://api/middleware/jwt_auth.py#L1-L712)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [finance.py:1-515](file://api/routes/finance.py#L1-L515)
- [_engine_shared.py:1-393](file://api/routes/_engine_shared.py#L1-L393)
- [admin.py:1-842](file://license_server/routes/admin.py#L1-L842)
- [input_validator.py:1-370](file://license_server/security/input_validator.py#L1-L370)

**Section sources**
- [admin.py:1-1457](file://api/routes/admin.py#L1-L1457)
- [jwt_auth.py:1-712](file://api/middleware/jwt_auth.py#L1-L712)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [finance.py:1-515](file://api/routes/finance.py#L1-L515)
- [_engine_shared.py:1-393](file://api/routes/_engine_shared.py#L1-L393)
- [admin.py:1-842](file://license_server/routes/admin.py#L1-L842)
- [input_validator.py:1-370](file://license_server/security/input_validator.py#L1-L370)

## Performance Considerations
- Engine routing and caching
  - Rust native engine LRU cache for qubit counts
  - WASM singleton initialization with eager warm-up
  - Circuit breaker prevents cascading failures
- Database operations
  - Async PostgreSQL repositories for concurrent operations
  - Indexes on frequently queried fields (email, license_key, status)
- License validation
  - Immediate cache invalidation upon license state changes
  - License tier limits enforced before engine invocation

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common administrative issues and resolutions:
- Authentication failures
  - Verify JWT token in Authorization header
  - Check token expiration and revocation status
  - Ensure admin role in JWT claims
- License server admin errors
  - Confirm X-API-Key header and active key
  - Validate tier and license key formats
  - Check HMAC signature for signed license keys
- Billing issues
  - Verify Stripe secret and webhook secrets
  - Confirm customer and subscription IDs
  - Review Stripe error responses for payment failures
- Engine failures
  - Monitor circuit breaker status
  - Check engine availability and initialization logs
  - Validate license tier for requested qubit count

**Section sources**
- [jwt_auth.py:440-537](file://api/middleware/jwt_auth.py#L440-L537)
- [admin.py:32-120](file://license_server/routes/admin.py#L32-L120)
- [subscriptions.py:372-469](file://api/routes/subscriptions.py#L372-L469)
- [_engine_shared.py:47-121](file://api/routes/_engine_shared.py#L47-L121)

## Conclusion
The administrative API provides comprehensive capabilities for managing users, licenses, subscriptions, and system analytics. It integrates robust security measures including JWT authentication, API key validation, and license tier enforcement. The system supports enterprise-grade billing via Stripe and offers advanced analytics powered by quantum engines. Administrative clients can leverage these endpoints for operational workflows, compliance reporting, and revenue tracking.

## Appendices

### Administrative Workflows
- User lifecycle management
  - Create user account (via admin panel)
  - Assign license tier
  - Suspend/activate user accounts
  - View user details with associated licenses and jobs
- License lifecycle management
  - Create licenses with tier and expiry
  - Suspend/reactivate licenses
  - Delete licenses
  - Monitor license usage and validation history
- Subscription management
  - Create checkout sessions
  - Upgrade/downgrade plans
  - Cancel subscriptions at billing period end
  - Retrieve invoice history

### Reporting Capabilities
- System health dashboard
  - Database connectivity status
  - User/license/job counts
  - Revenue metrics
- License statistics
  - Status breakdown by tier
  - Validation trends
  - Threat event monitoring
- Finance analytics
  - Fraud detection accuracy and performance
  - Portfolio optimization results
  - Risk assessment metrics

### Integration Patterns
- Enterprise management systems
  - Webhook integration for subscription events
  - Audit trail logging for admin actions
  - Compliance reporting via standardized schemas
- Client implementation guidelines
  - Use JWT bearer tokens for admin endpoints
  - Implement API key authentication for license server
  - Enforce license tier validation before quantum computations
  - Handle circuit breaker responses gracefully

[No sources needed since this section provides general guidance]