# Schema Relationships and Constraints

<cite>
**Referenced Files in This Document**
- [api/db/models.py](file://api/db/models.py)
- [api/db/database.py](file://api/db/database.py)
- [alembic/versions/business_001_initial.py](file://alembic/versions/business_001_initial.py)
- [alembic/versions/charity_alloc_001_add_charity_allocations_table.py](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py)
- [license_server/init_db.sql](file://license_server/init_db.sql)
- [license_server/models.py](file://license_server/models.py)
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
This document provides a comprehensive schema relationship and constraint guide for A.B.S.O.L.O.T.E.’s database design. It focuses on:
- Foreign key relationships among user-licenses, user-compute_jobs, subscriptions-invoices, and customer-billing entities
- Referential integrity constraints, cascade behaviors, and relationship cardinalities
- Index configurations for performance optimization (including composite and partial indexes)
- Table partitioning strategies, sequence usage, and auto-increment patterns
- Rationale behind UUID primary keys versus auto-increment integers
- Entity relationship diagrams showing table dependencies and constraint enforcement
- Circular dependency prevention and self-referencing relationships

## Project Structure
The database schema is defined across:
- SQLAlchemy ORM models for PostgreSQL-backed business tables
- Alembic migrations for production-grade schema evolution
- License server schema and indexes for license and client lab management
- Database engine configuration supporting async PostgreSQL with connection pooling

```mermaid
graph TB
subgraph "Application Layer"
API["FastAPI Application"]
Kernel["Kernel Services"]
end
subgraph "Database Layer"
Engine["Async SQLAlchemy Engine"]
Pool["Connection Pool"]
Postgres["PostgreSQL"]
end
subgraph "Schema Definitions"
Models["SQLAlchemy Models<br/>users, licenses, compute_jobs,<br/>subscriptions, invoices,<br/>customers, billing, usage_logs,<br/>missions, verification_logs"]
Alembic["Alembic Migrations<br/>business_001_initial.py,<br/>charity_alloc_001.py"]
LicenseSchema["License Server Schema<br/>init_db.sql"]
end
API --> Engine
Kernel --> Engine
Engine --> Pool
Pool --> Postgres
Engine --> Models
Alembic --> Postgres
LicenseSchema --> Postgres
```

**Diagram sources**
- [api/db/database.py:139-211](file://api/db/database.py#L139-L211)
- [api/db/models.py:67-422](file://api/db/models.py#L67-L422)
- [alembic/versions/business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)

**Section sources**
- [api/db/database.py:139-211](file://api/db/database.py#L139-L211)
- [api/db/models.py:67-422](file://api/db/models.py#L67-L422)
- [alembic/versions/business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)

## Core Components
This section outlines the primary tables and their roles in the A.B.S.O.L.U.T.E. database.

- Users: Account management for platform users
- Licenses: License lifecycle and entitlements
- Compute Jobs: Quantum computation job orchestration and tracking
- Subscriptions: Recurring billing and plan management
- Invoices: Payment and billing reconciliation
- Customers: Business customer accounts and revenue tracking
- Billing Records: Payment events and settlement
- Usage Logs: API usage analytics per customer
- Missions and Verification Logs: Legacy quantum mission tracking and verification

Key design characteristics:
- Primary keys: UUID for most business entities; auto-increment integers for legacy and historical tables
- Foreign keys: Explicitly defined in ORM and Alembic migrations
- Indexes: Optimized for frequent queries on user_id, license_key, timestamps, and customer_id

**Section sources**
- [api/db/models.py:67-422](file://api/db/models.py#L67-L422)
- [alembic/versions/business_001_initial.py:40-126](file://alembic/versions/business_001_initial.py#L40-L126)

## Architecture Overview
The schema supports two complementary domains:
- Platform licensing and client labs (license server)
- Business operations (subscriptions, invoices, customers, billing, usage)

```mermaid
erDiagram
USERS {
integer id PK
string email UK
string password_hash
string phone
boolean two_factor_enabled
string two_factor_secret
string role
boolean is_active
timestamptz created_at
timestamptz last_login_at
}
LICENSES {
uuid id PK
string license_key UK
string user_id
enum plan_type
string status
integer max_qubits
integer max_jobs_per_day
timestamptz created_at
timestamptz expires_at
timestamptz last_validated_at
}
COMPUTE_JOBS {
uuid id PK
string user_id
string license_key
string problem_type
integer qubit_count
jsonb algorithm_params
string engine_used
string performance_priority
enum status
jsonb results
float execution_time_ms
float ops_per_sec
integer progress
timestamptz created_at
timestamptz started_at
timestamptz completed_at
text error_message
}
SUBSCRIPTIONS {
integer id PK
string user_id
string stripe_subscription_id UK
string stripe_customer_id
enum plan
string billing_cycle
enum status
timestamptz current_period_start
timestamptz current_period_end
boolean cancel_at_period_end
timestamptz created_at
timestamptz updated_at
}
INVOICES {
integer id PK
integer subscription_id FK
string user_id
string stripe_invoice_id UK
string stripe_payment_intent_id
integer amount
string currency
string status
timestamptz paid_at
timestamptz created_at
string invoice_url
}
CUSTOMERS {
integer id PK
string customer_id UK
string company_name
string contact_email
string plan_type
float monthly_revenue
string status
timestamptz created_at
}
BILLING {
integer id PK
string customer_id
float amount
string currency
string billing_period
boolean paid
timestamptz created_at
}
USAGE_LOGS {
integer id PK
string customer_id
string endpoint
integer qubit_count
float computation_time
timestamptz timestamp
}
MISSIONS {
integer id PK
string mission_id UK
integer qubits
integer target_count
string timestamp
string status
}
VERIFICATION_LOGS {
integer id PK
string mission_id
string agent_name
float probability
float shadow_amplitude
float light_amplitude
boolean unitarity_verified
timestamptz timestamp
}
LICENSES }o--o| COMPUTE_JOBS : "license_key"
SUBSCRIPTIONS ||--o{ INVOICES : "subscription_id"
CUSTOMERS ||--o{ BILLING : "customer_id"
CUSTOMERS ||--o{ USAGE_LOGS : "customer_id"
MISSIONS ||--o{ VERIFICATION_LOGS : "mission_id"
```

**Diagram sources**
- [api/db/models.py:67-422](file://api/db/models.py#L67-L422)
- [alembic/versions/business_001_initial.py:40-126](file://alembic/versions/business_001_initial.py#L40-L126)

## Detailed Component Analysis

### User-Licenses Relationship
- Cardinality: One-to-many (one user may hold multiple licenses; license_key is unique)
- Foreign key: ComputeJobs.license_key references Licenses.license_key
- Indexes: Licenses.license_key is indexed; ComputeJobs.license_key is indexed
- Cascade behavior: Not specified in ORM; defaults apply per database policy
- Notes: Licenses.user_id is stored as a string (email) to align with legacy auth; no integer user FK

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "API Layer"
participant DB as "PostgreSQL"
Client->>API : Submit compute job with license_key
API->>DB : Insert compute_jobs row (user_id, license_key)
DB-->>API : OK
API-->>Client : Job accepted
```

**Diagram sources**
- [api/db/models.py:139-191](file://api/db/models.py#L139-L191)
- [api/db/models.py:94-136](file://api/db/models.py#L94-L136)

**Section sources**
- [api/db/models.py:94-136](file://api/db/models.py#L94-L136)
- [api/db/models.py:139-191](file://api/db/models.py#L139-L191)

### User-Compute Jobs Relationship
- Cardinality: One-to-many (user_id to many compute_jobs)
- Foreign key: ComputeJobs.user_id references Users.email (stored as string)
- Indexes: ComputeJobs.user_id is indexed
- Cascade behavior: Not specified; defaults apply
- Notes: Legacy auth uses email as identity; integer user_id FK was historically NULL

```mermaid
flowchart TD
Start(["Job Submission"]) --> Validate["Validate license_key and user_id"]
Validate --> InsertJob["Insert compute_jobs row"]
InsertJob --> Enqueue["Enqueue job for processing"]
Enqueue --> End(["Done"])
```

**Diagram sources**
- [api/db/models.py:139-191](file://api/db/models.py#L139-L191)

**Section sources**
- [api/db/models.py:139-191](file://api/db/models.py#L139-L191)

### Subscriptions-Invoices Relationship
- Cardinality: One-to-many (subscription to invoices)
- Foreign key: Invoices.subscription_id references Subscriptions.id
- Indexes: Invoices.subscription_id is indexed
- Cascade behavior: Not specified; defaults apply
- Notes: Stripe integration fields present for reconciliation

```mermaid
sequenceDiagram
participant Stripe as "Stripe"
participant API as "API Layer"
participant DB as "PostgreSQL"
Stripe-->>API : Webhook event (payment succeeded)
API->>DB : Upsert invoices row (subscription_id, status, paid_at)
DB-->>API : OK
API-->>Stripe : Acknowledge
```

**Diagram sources**
- [api/db/models.py:242-275](file://api/db/models.py#L242-L275)
- [api/db/models.py:194-240](file://api/db/models.py#L194-L240)

**Section sources**
- [api/db/models.py:242-275](file://api/db/models.py#L242-L275)
- [api/db/models.py:194-240](file://api/db/models.py#L194-L240)

### Customer-Billing Relationship
- Cardinality: One-to-many (customer to billing records)
- Foreign key: Billing.customer_id references Customers.customer_id
- Indexes: Billing.customer_id is indexed
- Cascade behavior: Not specified; defaults apply
- Notes: UsageLogs also references Customers.customer_id for analytics

```mermaid
erDiagram
CUSTOMERS {
integer id PK
string customer_id UK
string company_name
string contact_email
string plan_type
float monthly_revenue
string status
timestamptz created_at
}
BILLING {
integer id PK
string customer_id FK
float amount
string currency
string billing_period
boolean paid
timestamptz created_at
}
USAGE_LOGS {
integer id PK
string customer_id FK
string endpoint
integer qubit_count
float computation_time
timestamptz timestamp
}
CUSTOMERS ||--o{ BILLING : "customer_id"
CUSTOMERS ||--o{ USAGE_LOGS : "customer_id"
```

**Diagram sources**
- [api/db/models.py:304-333](file://api/db/models.py#L304-L333)
- [api/db/models.py:359-380](file://api/db/models.py#L359-L380)
- [api/db/models.py:336-356](file://api/db/models.py#L336-L356)

**Section sources**
- [api/db/models.py:304-333](file://api/db/models.py#L304-L333)
- [api/db/models.py:359-380](file://api/db/models.py#L359-L380)
- [api/db/models.py:336-356](file://api/db/models.py#L336-L356)

### License Server Schema (Client Labs and Modules)
- Entities: licenses, validation_logs, client_labs, client_modules, update_packages, client_update_status
- Foreign keys:
  - client_labs.license_key → licenses.license_key
  - client_modules.lab_id → client_labs.lab_id
  - client_update_status.lab_id → client_labs.lab_id
  - client_update_status.update_id → update_packages.update_id
- Indexes: Composite and single-column indexes optimized for lookups
- Notes: UUID primary keys; explicit indexes; no cascade clauses defined in schema

```mermaid
erDiagram
LICENSES {
uuid id PK
string license_key UK
string customer_email
string customer_name
string company_name
string hardware_id
integer hardware_tolerance_score
timestamptz created_at
timestamptz expires_at
timestamptz last_validated_at
string status
}
VALIDATION_LOGS {
uuid id PK
uuid license_id FK
timestamptz validation_timestamp
inet ip_address
string hardware_id
text user_agent
jsonb geographic_location
string validation_result
decimal threat_score
integer response_time_ms
}
CLIENT_LABS {
uuid id PK
string lab_id UK
string organization_name
string license_key FK
string isolation_namespace UK
bigint allowed_qubit_limit
string sdk_version
string lab_status
jsonb allowed_modules
timestamptz created_at
timestamptz activated_at
string contact_email
}
CLIENT_MODULES {
uuid id PK
string module_id UK
string lab_id FK
string module_name
string module_version
string checksum_sha256
text signature
string module_status
text description
timestamptz published_at
timestamptz created_at
timestamptz revoked_at
text revoke_reason
}
UPDATE_PACKAGES {
uuid id PK
string update_id UK
string version
string priority
string title
text description
string checksum_sha256
text signature
string min_sdk_version
jsonb target_tiers
timestamptz published_at
text changelog_url
}
CLIENT_UPDATE_STATUS {
uuid id PK
string lab_id FK
string update_id FK
boolean acknowledged
timestamptz applied_at
}
LICENSES ||--o| VALIDATION_LOGS : "id → license_id"
LICENSES ||--o| CLIENT_LABS : "license_key"
CLIENT_LABS ||--o{ CLIENT_MODULES : "lab_id"
CLIENT_LABS ||--o{ CLIENT_UPDATE_STATUS : "lab_id"
UPDATE_PACKAGES ||--o| CLIENT_UPDATE_STATUS : "update_id"
```

**Diagram sources**
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)
- [license_server/models.py:331-393](file://license_server/models.py#L331-L393)

**Section sources**
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)
- [license_server/models.py:331-393](file://license_server/models.py#L331-L393)

## Dependency Analysis
- Alembic migrations define production-ready schema and indexes
- ORM models define relationships and indexes for application-level usage
- License server schema complements business schema with licensing and client lab domains
- No circular dependencies observed among core business tables; foreign keys enforce acyclic relationships

```mermaid
graph LR
Alembic["Alembic Migrations"] --> Postgres["PostgreSQL"]
Models["SQLAlchemy Models"] --> Postgres
LicenseSchema["License Server Schema"] --> Postgres
Models --> |ORM relationships| Postgres
Alembic --> |FK constraints| Postgres
LicenseSchema --> |FK constraints| Postgres
```

**Diagram sources**
- [alembic/versions/business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [api/db/models.py:67-422](file://api/db/models.py#L67-L422)
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)

**Section sources**
- [alembic/versions/business_001_initial.py:37-174](file://alembic/versions/business_001_initial.py#L37-L174)
- [api/db/models.py:67-422](file://api/db/models.py#L67-L422)
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)

## Performance Considerations
- Indexes
  - Single-column: email (users), license_key (licenses), user_id (compute_jobs), status (licenses/subscriptions), created_at (compute_jobs), stripe ids (subscriptions/invoices), customer_id (billing/usage_logs), mission_id (verification_logs)
  - Composite/partial: Not explicitly defined in the provided files; consider adding composite indexes for frequent filter combinations (e.g., customer_id + timestamp on usage_logs)
- Partitioning
  - No table partitioning detected in the provided schema; consider time-based partitioning for usage_logs and verification_logs to manage growth
- Sequences and Auto-increment
  - Auto-increment sequences used for integer PKs (users, compute_jobs, subscriptions, invoices, customers, billing, usage_logs, missions, verification_logs, charity_allocations)
  - UUIDs generated via gen_random_uuid() for license server and business tables requiring globally unique identifiers
- UUID vs Auto-increment
  - UUIDs chosen for distributed systems, observability, and reduced predictability; auto-increment used for internal analytics and legacy tables
- Connection Pooling
  - Async SQLAlchemy with configurable pool_size, max_overflow, pool_timeout, pool_recycle, and pre-ping enabled for PostgreSQL

**Section sources**
- [api/db/models.py:67-422](file://api/db/models.py#L67-L422)
- [api/db/database.py:148-195](file://api/db/database.py#L148-L195)
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)
- [alembic/versions/business_001_initial.py:128-148](file://alembic/versions/business_001_initial.py#L128-L148)

## Troubleshooting Guide
- Connection Issues
  - Verify DATABASE_URL construction and environment variables; ensure special characters in passwords are handled via URL.create()
  - Confirm pool settings appropriate for workload (pool_size, max_overflow, pool_timeout)
- Migration Failures
  - Ensure Alembic revisions are applied in order; check for table existence before creation (as seen in charity_alloc_001 migration)
- Index Performance
  - Monitor slow queries on customer_id, license_key, and timestamp columns; add composite indexes if missing
- Data Integrity
  - Validate foreign key constraints; confirm no orphaned rows in compute_jobs, invoices, billing, usage_logs, verification_logs
- License Server
  - Confirm license_key uniqueness and referential integrity between client_labs and licenses; verify indexes on license_key and lab_id

**Section sources**
- [api/db/database.py:58-132](file://api/db/database.py#L58-L132)
- [alembic/versions/charity_alloc_001_add_charity_allocations_table.py:19-54](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L19-L54)
- [license_server/init_db.sql:7-131](file://license_server/init_db.sql#L7-L131)

## Conclusion
A.B.S.O.L.U.T.E.’s schema is designed around clear separation of concerns:
- Licensing and client labs managed by the license server schema
- Business operations (subscriptions, invoices, customers, billing, usage) managed by PostgreSQL with Alembic migrations
- Robust indexing and UUID primary keys for scalability and global uniqueness
- Explicit foreign keys and indexes enable efficient querying and strong referential integrity

Future enhancements could include:
- Adding composite and partial indexes for high-cardinality filters
- Introducing table partitioning for time-series tables
- Defining explicit cascade behaviors for critical FK relationships
- Standardizing user_id storage across platforms to eliminate string-based references