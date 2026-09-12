# Database Design

<cite>
**Referenced Files in This Document**
- [models.py](file://api/db/models.py)
- [database.py](file://api/db/database.py)
- [redis_cache.py](file://api/db/redis_cache.py)
- [async_repo.py](file://api/db/async_repo.py)
- [db_handler.py](file://business/db_handler.py)
- [async_db_handler.py](file://business/async_db_handler.py)
- [env.py](file://alembic/env.py)
- [business_001_initial.py](file://alembic/versions/business_001_initial.py)
- [charity_alloc_001_add_charity_allocations_table.py](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py)
- [rls_enforcement.py](file://api/middleware/rls_enforcement.py)
- [rls_validator.py](file://api/middleware/rls_validator.py)
- [migrate_sqlite_to_postgres.py](file://scripts/migrate_sqlite_to_postgres.py)
- [settings.py](file://config/settings.py)
- [init_db.sql](file://license_server/init_db.sql)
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
This document provides comprehensive database design documentation for the A.B.S.O.L.U.T.E. platform. It covers the production PostgreSQL schema for compute jobs, licensing, subscriptions, billing, usage logs, and business tables, along with Redis caching, Alembic migrations, row-level security enforcement, and operational performance considerations. The goal is to enable developers, operators, and auditors to understand entity relationships, constraints, indexes, validation rules, and operational patterns for high-throughput quantum computation tracking.

## Project Structure
The database layer is organized around:
- SQLAlchemy ORM models for PostgreSQL (core compute and billing entities)
- Async database repositories and handlers for compute and business data
- Alembic migrations for schema evolution
- Redis cache for license, token revocation, rate limiting, and session storage
- Row-level security enforcement middleware for tenant isolation
- Migration scripts for moving from SQLite to PostgreSQL

```mermaid
graph TB
subgraph "PostgreSQL (Production)"
U["users"]
L["licenses"]
CJ["compute_jobs"]
S["subscriptions"]
I["invoices"]
CL["customers"]
UL["usage_logs"]
BL["billing"]
CA["charity_allocations"]
MI["missions"]
VL["verification_logs"]
end
subgraph "Redis (Caching)"
RC["RedisCache"]
end
subgraph "Migrations"
AE["Alembic env.py"]
V1["business_001_initial.py"]
V2["charity_alloc_001_add_charity_allocations_table.py"]
end
subgraph "Access Control"
RLS["RLSEnforcementMiddleware"]
RLV["RLSValidator"]
end
CJ --- L
S --- I
CL --- UL
CL --- BL
MI --- VL
RC -. "License cache<br/>Rate limits<br/>Revocations" .- L
AE --> V1
AE --> V2
RLS --> CJ
RLS --> S
RLS --> I
```

**Diagram sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)
- [redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)
- [env.py:17-33](file://alembic/env.py#L17-L33)
- [business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [charity_alloc_001_add_charity_allocations_table.py:19-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L19-L61)
- [rls_enforcement.py:19-138](file://api/middleware/rls_enforcement.py#L19-L138)
- [rls_validator.py:132-248](file://api/middleware/rls_validator.py#L132-L248)

**Section sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)
- [database.py:19-325](file://api/db/database.py#L19-L325)
- [redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)
- [env.py:17-33](file://alembic/env.py#L17-L33)
- [business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [charity_alloc_001_add_charity_allocations_table.py:19-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L19-L61)
- [rls_enforcement.py:19-138](file://api/middleware/rls_enforcement.py#L19-L138)
- [rls_validator.py:132-248](file://api/middleware/rls_validator.py#L132-L248)

## Core Components
This section documents the core relational models, enums, indexes, and constraints used in production.

- Users
  - Table: users
  - Fields: id (PK, serial), email (unique, indexed), password_hash, phone, two_factor_enabled, two_factor_secret, role, is_active, created_at (timestamptz), last_login_at
  - Indexes: idx_users_email
  - Notes: Email is used as the identity string in auth; integer FKs were removed to align with auth system.

- Licenses
  - Table: licenses
  - Fields: id (PK, UUID), license_key (unique, indexed), user_id (string), plan_type (enum), status, max_qubits, max_jobs_per_day, created_at (timestamptz), expires_at, last_validated_at
  - Indexes: idx_licenses_user_id, idx_licenses_status, idx_licenses_license_key
  - Constraints: unique license_key; defaults for plan_type and status

- Compute Jobs
  - Table: compute_jobs
  - Fields: id (PK, UUID), user_id (string), license_key (indexed), problem_type, qubit_count, algorithm_params (JSON), engine_used, performance_priority, status (enum), results (JSON), execution_time_ms, ops_per_sec, progress, created_at (timestamptz), started_at, completed_at, error_message
  - Indexes: idx_jobs_user_id, idx_jobs_status, idx_jobs_created_at, idx_jobs_license_key
  - Defaults: status queued, performance_priority balanced

- Subscriptions
  - Table: subscriptions
  - Fields: id (PK, serial), user_id (string), stripe_subscription_id (unique), stripe_customer_id, plan (enum), billing_cycle, status (enum), current_period_start/end (timestamptz), cancel_at_period_end, created_at (timestamptz), updated_at (timestamptz)
  - Indexes: idx_subscriptions_user_id, idx_subscriptions_stripe_id, idx_subscriptions_status

- Invoices
  - Table: invoices
  - Fields: id (PK, serial), subscription_id (FK), user_id (string), stripe_invoice_id (unique), stripe_payment_intent_id, amount (cents), currency, status, paid_at (timestamptz), created_at (timestamptz), invoice_url
  - Indexes: idx_invoices_user_id, idx_invoices_subscription_id, idx_invoices_status

- Business Tables (PostgreSQL migration)
  - Customers: customer_id (PK, unique), company_name, contact_email, plan_type, monthly_revenue, status, created_at
  - Usage Logs: customer_id (FK), endpoint, qubit_count, computation_time, timestamp
  - Billing: customer_id (FK), amount, currency, billing_period, paid, created_at
  - Charity Allocations: total_revenue, charity_amount, charity_percent, charity_fund, allocation_date
  - Missions: mission_id (PK, unique), qubits, target_count, timestamp, status
  - Verification Logs: mission_id (FK), agent_name, probability, shadow_amplitude, light_amplitude, unitarity_verified, created_at

- Enums
  - JobStatus: queued, running, completed, failed, cancelled
  - PlanType: free, starter, professional, enterprise, unlimited
  - SubscriptionStatus: active, cancelled, past_due, trialing

- Indexes and Constraints
  - Primary keys are declared as PK in models.
  - Unique constraints: users.email, licenses.license_key, subscriptions.stripe_subscription_id, invoices.stripe_invoice_id, customers.customer_id, missions.mission_id.
  - Foreign keys: compute_jobs.license_key → licenses.license_key; subscriptions.id → invoices.subscription_id; customers.customer_id → usage_logs.customer_id and billing.customer_id; missions.mission_id → verification_logs.mission_id.

**Section sources**
- [models.py:37-422](file://api/db/models.py#L37-L422)

## Architecture Overview
The database architecture combines:
- PostgreSQL for production compute and billing data
- Redis for caching and rate limiting
- Alembic for controlled schema evolution
- Application-level RLS enforcement for tenant isolation
- Async repositories and handlers for high-throughput operations

```mermaid
graph TB
Client["Client SDK / Web Platform"] --> API["FastAPI Routes"]
API --> Repo["AsyncComputeRepository"]
Repo --> DB["PostgreSQL (asyncpg)"]
API --> Cache["RedisCache"]
Cache --> Redis["Redis Server"]
subgraph "Security"
RLS["RLSEnforcementMiddleware"]
VAL["RLSValidator"]
end
API --> RLS
RLS --> VAL
subgraph "Migrations"
ENV["Alembic env.py"]
MIG1["business_001_initial.py"]
MIG2["charity_alloc_001_add_charity_allocations_table.py"]
end
ENV --> MIG1
ENV --> MIG2
```

**Diagram sources**
- [async_repo.py:51-576](file://api/db/async_repo.py#L51-L576)
- [database.py:192-211](file://api/db/database.py#L192-L211)
- [redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)
- [rls_enforcement.py:47-81](file://api/middleware/rls_enforcement.py#L47-L81)
- [rls_validator.py:155-194](file://api/middleware/rls_validator.py#L155-L194)
- [env.py:36-97](file://alembic/env.py#L36-L97)
- [business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [charity_alloc_001_add_charity_allocations_table.py:19-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L19-L61)

## Detailed Component Analysis

### PostgreSQL Schema and Entity Relationships
```mermaid
erDiagram
USERS {
int id PK
varchar email UK
varchar password_hash
varchar phone
boolean two_factor_enabled
varchar two_factor_secret
varchar role
boolean is_active
timestamptz created_at
timestamptz last_login_at
}
LICENSES {
uuid id PK
varchar license_key UK
varchar user_id
enum plan_type
varchar status
int max_qubits
int max_jobs_per_day
timestamptz created_at
timestamptz expires_at
timestamptz last_validated_at
}
COMPUTE_JOBS {
uuid id PK
varchar user_id
varchar license_key
varchar problem_type
int qubit_count
json algorithm_params
varchar engine_used
varchar performance_priority
enum status
json results
float execution_time_ms
float ops_per_sec
int progress
timestamptz created_at
timestamptz started_at
timestamptz completed_at
text error_message
}
SUBSCRIPTIONS {
int id PK
varchar user_id
varchar stripe_subscription_id UK
varchar stripe_customer_id
enum plan
varchar billing_cycle
enum status
timestamptz current_period_start
timestamptz current_period_end
boolean cancel_at_period_end
timestamptz created_at
timestamptz updated_at
}
INVOICES {
int id PK
int subscription_id FK
varchar user_id
varchar stripe_invoice_id UK
varchar stripe_payment_intent_id
int amount
varchar currency
varchar status
timestamptz paid_at
timestamptz created_at
varchar invoice_url
}
CUSTOMERS {
int id PK
varchar customer_id UK
varchar company_name
varchar contact_email
varchar plan_type
float monthly_revenue
varchar status
timestamptz created_at
}
USAGE_LOGS {
int id PK
varchar customer_id FK
varchar endpoint
int qubit_count
float computation_time
timestamptz timestamp
}
BILLING {
int id PK
varchar customer_id FK
float amount
varchar currency
varchar billing_period
boolean paid
timestamptz created_at
}
MISSIONS {
int id PK
varchar mission_id UK
int qubits
int target_count
varchar timestamp
varchar status
}
VERIFICATION_LOGS {
int id PK
varchar mission_id FK
varchar agent_name
float probability
float shadow_amplitude
float light_amplitude
boolean unitarity_verified
timestamptz created_at
}
CHARITY_ALLOCATIONS {
int id PK
float total_revenue
float charity_amount
float charity_percent
varchar charity_fund
timestamptz allocation_date
}
COMPUTE_JOBS }o--|| LICENSES : "license_key"
INVOICES }o--|| SUBSCRIPTIONS : "subscription_id"
USAGE_LOGS }o--|| CUSTOMERS : "customer_id"
VERIFICATION_LOGS }o--|| MISSIONS : "mission_id"
```

**Diagram sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)

**Section sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)

### Data Types and Constraints
- Primary keys: serial for integer PKs; UUID for distributed-safe keys
- Enumerations: JobStatus, PlanType, SubscriptionStatus
- JSON fields: algorithm_params, results
- Timestamps: timestamptz with server_default and explicit updates
- Unique constraints: email, license_key, stripe ids, customer_id, mission_id
- Foreign keys: enforce referential integrity across compute_jobs, invoices, usage_logs, billing, verification_logs

**Section sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)

### Indexes and Query Optimization
- compute_jobs: idx_jobs_user_id, idx_jobs_status, idx_jobs_created_at, idx_jobs_license_key
- licenses: idx_licenses_user_id, idx_licenses_status, idx_licenses_license_key
- subscriptions: idx_subscriptions_user_id, idx_subscriptions_stripe_id, idx_subscriptions_status
- invoices: idx_invoices_user_id, idx_invoices_subscription_id, idx_invoices_status
- usage_logs: idx_usage_customer, idx_usage_timestamp
- billing: idx_billing_customer, idx_billing_period
- missions: idx_mission
- verification_logs: idx_verification_timestamp
- charity_allocations: idx_charity_allocation_date
- users: idx_users_email

These indexes support:
- Tenant scoping by user_id/customer_id
- Status filtering and time-series analytics
- License and subscription lookups
- Revenue and usage analytics

**Section sources**
- [models.py:89-136](file://api/db/models.py#L89-L136)
- [models.py:186-239](file://api/db/models.py#L186-L239)
- [models.py:271-275](file://api/db/models.py#L271-L275)
- [business_001_initial.py:128-148](file://alembic/versions/business_001_initial.py#L128-L148)

### Data Validation Rules and Business Rules
- Enums: JobStatus, PlanType, SubscriptionStatus ensure valid states
- Defaults: status queued, performance_priority balanced, plan_type free
- Amounts: invoices amount stored in cents; billing amounts as floats
- Timestamps: created_at and updated_at managed by server_default/onupdate
- License constraints: license_key uniqueness; plan_type/status defaults; expiry and validation tracking
- Business tables: customers monthly_revenue default 0.0; billing.paid default false; charity percent default 0.60

**Section sources**
- [models.py:37-61](file://api/db/models.py#L37-L61)
- [models.py:98-127](file://api/db/models.py#L98-L127)
- [models.py:143-181](file://api/db/models.py#L143-L181)
- [models.py:198-233](file://api/db/models.py#L198-L233)
- [models.py:246-269](file://api/db/models.py#L246-L269)
- [business_001_initial.py:40-126](file://alembic/versions/business_001_initial.py#L40-L126)

### Audit Logging Mechanisms
- RLS Enforcement Middleware logs user_id and path for audit trail
- RLS Validator audits access attempts and violations with bounded memory usage
- Usage logs track endpoint, qubit_count, computation_time, and timestamp for analytics
- Verification logs capture mission outcomes and timestamps

**Section sources**
- [rls_enforcement.py:76-81](file://api/middleware/rls_enforcement.py#L76-L81)
- [rls_validator.py:37-73](file://api/middleware/rls_validator.py#L37-L73)
- [models.py:343-356](file://api/db/models.py#L343-L356)
- [models.py:407-421](file://api/db/models.py#L407-L421)

### Data Access Patterns and Repositories
- AsyncComputeRepository encapsulates CRUD and analytics for compute_jobs and subscriptions
- AsyncDatabaseHandler (business module) provides ORM-based operations for customers, usage, billing, charity, missions, and verification logs
- Raw SQL analytics for compute and revenue metrics
- Retry logic for transient DB errors

```mermaid
sequenceDiagram
participant Client as "Client SDK"
participant API as "FastAPI Route"
participant Repo as "AsyncComputeRepository"
participant DB as "PostgreSQL"
Client->>API : "Create job"
API->>Repo : "create_job(...)"
Repo->>DB : "INSERT compute_jobs"
DB-->>Repo : "OK"
Repo-->>API : "True"
API-->>Client : "Job created"
```

**Diagram sources**
- [async_repo.py:74-117](file://api/db/async_repo.py#L74-L117)
- [async_repo.py:504-541](file://api/db/async_repo.py#L504-L541)

**Section sources**
- [async_repo.py:51-576](file://api/db/async_repo.py#L51-L576)
- [async_db_handler.py:17-509](file://business/async_db_handler.py#L17-L509)

### Caching Strategies with Redis
- License caching: TTL 1 hour; set/get/invalidate operations
- JWT token revocation: TTL 24 hours; atomic existence checks
- Rate limiting: sliding window using sorted sets; atomic pipeline
- Session storage: generic TTL-based cache
- Connection pooling: configurable max connections and timeouts; fallback to in-memory if unavailable

```mermaid
flowchart TD
Start(["Cache Request"]) --> CheckAvail["Check Redis availability"]
CheckAvail --> |Available| UseRedis["Use Redis client"]
CheckAvail --> |Unavailable| Fallback["In-memory fallback"]
UseRedis --> OpType{"Operation"}
OpType --> |License| LicenseOps["get/set/invalidate"]
OpType --> |Token| TokenOps["exists/setex"]
OpType --> |RateLimit| RL["zremrange/zadd/zcard/expire"]
OpType --> |Generic| GenOps["get/set/delete"]
LicenseOps --> End(["Return"])
TokenOps --> End
RL --> End
GenOps --> End
Fallback --> End
```

**Diagram sources**
- [redis_cache.py:125-169](file://api/db/redis_cache.py#L125-L169)
- [redis_cache.py:174-204](file://api/db/redis_cache.py#L174-L204)
- [redis_cache.py:210-244](file://api/db/redis_cache.py#L210-L244)
- [redis_cache.py:275-317](file://api/db/redis_cache.py#L275-L317)

**Section sources**
- [redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)

### Data Lifecycle Management and Retention
- Time-series indexes on created_at/timestamp enable efficient time-bound queries
- Usage logs and verification logs include timestamps for historical analysis
- Charity allocations include allocation_date for compliance reporting
- Consider implementing partitioning or external archival for long-term retention of compute_jobs and usage_logs based on policy

[No sources needed since this section provides general guidance]

### Data Security and Access Control
- Row-Level Security (RLS) enforcement middleware scopes compute_jobs, subscriptions, and invoices by user_id extracted from JWT
- RLS validator audits queries and enforces user_id filters for protected tables
- License server PostgreSQL schema includes security fields (fraud_score, suspension_reason) and blockchain fields for provenance
- Settings module validates critical security keys and environment variables

```mermaid
sequenceDiagram
participant Client as "Client"
participant MW as "RLSEnforcementMiddleware"
participant Val as "RLSValidator"
participant DB as "PostgreSQL"
Client->>MW : "Request with Authorization : Bearer ..."
MW->>MW : "Extract user_id from token"
MW->>Val : "Validate query includes user_id filter"
Val-->>MW : "Compliant/Non-compliant"
MW->>DB : "Forward request with user_id context"
DB-->>Client : "Response"
```

**Diagram sources**
- [rls_enforcement.py:101-133](file://api/middleware/rls_enforcement.py#L101-L133)
- [rls_validator.py:155-194](file://api/middleware/rls_validator.py#L155-L194)

**Section sources**
- [rls_enforcement.py:19-138](file://api/middleware/rls_enforcement.py#L19-L138)
- [rls_validator.py:132-248](file://api/middleware/rls_validator.py#L132-L248)
- [settings.py:57-71](file://config/settings.py#L57-L71)
- [init_db.sql:7-47](file://license_server/init_db.sql#L7-L47)

### Schema Evolution and Migrations
- Alembic env.py targets Base.metadata for autogenerate
- business_001_initial.py creates business tables and indexes
- charity_alloc_001_add_charity_allocations_table.py conditionally creates charity_allocations and index
- Scripts migrate SQLite compute_jobs, subscriptions, invoices to PostgreSQL with data integrity checks

```mermaid
flowchart TD
Init["Alembic env.py"] --> LoadModels["Import ORM models"]
LoadModels --> Autogen["Autogenerate revisions"]
Autogen --> Apply["alembic upgrade head"]
Apply --> Business["business_001_initial.py"]
Apply --> Charity["charity_alloc_001_add_charity_allocations_table.py"]
Init --> Migrate["migrate_sqlite_to_postgres.py"]
Migrate --> PG["PostgreSQL"]
```

**Diagram sources**
- [env.py:17-33](file://alembic/env.py#L17-L33)
- [business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [charity_alloc_001_add_charity_allocations_table.py:19-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L19-L61)
- [migrate_sqlite_to_postgres.py:141-175](file://scripts/migrate_sqlite_to_postgres.py#L141-L175)

**Section sources**
- [env.py:36-97](file://alembic/env.py#L36-L97)
- [business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [charity_alloc_001_add_charity_allocations_table.py:19-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L19-L61)
- [migrate_sqlite_to_postgres.py:141-175](file://scripts/migrate_sqlite_to_postgres.py#L141-L175)

## Dependency Analysis
- Models depend on SQLAlchemy declarative base and enums
- Repositories depend on AsyncSessionLocal and models
- Handlers depend on repositories and models
- Redis cache depends on redis.asyncio and environment variables
- Alembic depends on env.py and model imports
- RLS middleware depends on JWT auth manager and protected endpoints

```mermaid
graph LR
Models["ORM Models"] --> Repo["AsyncComputeRepository"]
Models --> Handler["AsyncDatabaseHandler"]
Repo --> DB["PostgreSQL"]
Handler --> DB
Redis["RedisCache"] --> CacheOps["Cache Ops"]
Alembic["Alembic env.py"] --> Migrations["Migration Scripts"]
RLS["RLSEnforcementMiddleware"] --> Validators["RLSValidator"]
```

**Diagram sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)
- [async_repo.py:51-576](file://api/db/async_repo.py#L51-L576)
- [async_db_handler.py:17-509](file://business/async_db_handler.py#L17-L509)
- [redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)
- [env.py:17-33](file://alembic/env.py#L17-L33)

**Section sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)
- [async_repo.py:51-576](file://api/db/async_repo.py#L51-L576)
- [async_db_handler.py:17-509](file://business/async_db_handler.py#L17-L509)
- [redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)
- [env.py:17-33](file://alembic/env.py#L17-L33)

## Performance Considerations
- Connection pooling: asyncpg with pool_size, max_overflow, pool_timeout, pool_recycle, pool_pre_ping tuned for 1000+ concurrent requests
- Indexes optimized for frequent filters: user_id, status, created_at, license_key
- Async repositories with retry logic mitigate transient DB errors
- Redis caching reduces load for license checks, token revocation, and rate limiting
- Consider partitioning compute_jobs and usage_logs by time for very large datasets

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Database connectivity: test_connection() verifies asyncpg connectivity
- Pool status: get_pool_status() exposes checked_in/out, overflow, invalidated counts
- Redis availability: initialize_redis() falls back to in-memory cache if Redis is down
- RLS violations: RLSAuditLogger tracks and reports violations with stats
- Migration issues: migrate_sqlite_to_postgres.py validates enums and handles FK mapping via stripe ids

**Section sources**
- [database.py:257-271](file://api/db/database.py#L257-L271)
- [database.py:295-324](file://api/db/database.py#L295-L324)
- [redis_cache.py:72-104](file://api/db/redis_cache.py#L72-L104)
- [rls_validator.py:111-129](file://api/middleware/rls_validator.py#L111-L129)
- [migrate_sqlite_to_postgres.py:756-800](file://scripts/migrate_sqlite_to_postgres.py#L756-L800)

## Conclusion
The A.B.S.O.L.U.T.E. database design leverages PostgreSQL for production-grade reliability, async access patterns for throughput, and Redis for low-latency caching and rate limiting. Alembic governs schema evolution, while RLS middleware enforces tenant isolation. The schema, indexes, and enums provide strong constraints for correctness and performance, enabling robust analytics and compliance.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Sample Data Structures
- Compute Job
  - id: UUID
  - user_id: string
  - license_key: string
  - problem_type: string
  - qubit_count: integer
  - algorithm_params: JSON
  - engine_used: string
  - performance_priority: string
  - status: enum
  - results: JSON
  - execution_time_ms: float
  - ops_per_sec: float
  - progress: integer
  - created_at/started_at/completed_at: timestamptz
  - error_message: text

- Subscription
  - id: integer
  - user_id: string
  - stripe_subscription_id: string
  - stripe_customer_id: string
  - plan: enum
  - billing_cycle: string
  - status: enum
  - current_period_start/end: timestamptz
  - cancel_at_period_end: boolean
  - created_at/updated_at: timestamptz

- Invoice
  - id: integer
  - subscription_id: integer
  - user_id: string
  - stripe_invoice_id: string
  - stripe_payment_intent_id: string
  - amount: integer (cents)
  - currency: string
  - status: string
  - paid_at: timestamptz
  - created_at: timestamptz
  - invoice_url: string

- Usage Log
  - id: integer
  - customer_id: string
  - endpoint: string
  - qubit_count: integer
  - computation_time: float
  - timestamp: timestamptz

- Billing Record
  - id: integer
  - customer_id: string
  - amount: float
  - currency: string
  - billing_period: string
  - paid: boolean
  - created_at: timestamptz

**Section sources**
- [models.py:143-181](file://api/db/models.py#L143-L181)
- [models.py:198-233](file://api/db/models.py#L198-L233)
- [models.py:246-269](file://api/db/models.py#L246-L269)
- [models.py:343-356](file://api/db/models.py#L343-L356)
- [models.py:366-380](file://api/db/models.py#L366-L380)