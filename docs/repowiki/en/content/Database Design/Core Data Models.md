# Core Data Models

<cite>
**Referenced Files in This Document**
- [models.py](file://api/db/models.py)
- [database.py](file://api/db/database.py)
- [db_handler.py](file://business/db_handler.py)
- [charity_allocation.py](file://business/charity_allocation.py)
- [types.py](file://kernel/types.py)
- [redis_cache.py](file://api/db/redis_cache.py)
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
This document provides comprehensive data model documentation for A.B.S.O.L.U.T.E.’s core entities. It covers the User, License, ComputeJob, Subscription, Invoice, CharityAllocation, Customer, UsageLog, BillingRecord, Mission, and VerificationLog models. For each model, we describe fields, data types, constraints, validation rules, primary keys, foreign keys, and indexing strategies. We also define the enums JobStatus, PlanType, and SubscriptionStatus and explain their business significance. The document outlines SQLAlchemy-specific features, JSON field usage for flexible algorithm parameters, and operational patterns for typical CRUD operations. Finally, it includes diagrams and practical guidance for performance and reliability.

## Project Structure
The data models are defined in a centralized SQLAlchemy module and integrated with an async PostgreSQL engine. Business logic for customer, usage, billing, and legacy mission/verification tracking is encapsulated in a dedicated handler. Redis caching complements database operations for license validation and rate limiting. Kernel-level type definitions inform engine selection and qubit limits.

```mermaid
graph TB
subgraph "Database Layer"
Models["SQLAlchemy Models<br/>api/db/models.py"]
Engine["Async Engine & Sessions<br/>api/db/database.py"]
end
subgraph "Business Layer"
Handler["Business DB Handler<br/>business/db_handler.py"]
CharityMgr["Charity Allocation Manager<br/>business/charity_allocation.py"]
end
subgraph "Kernel Layer"
Types["Shared Types & Limits<br/>kernel/types.py"]
end
subgraph "Caching"
Redis["Redis Cache<br/>api/db/redis_cache.py"]
end
Models --> Engine
Handler --> Engine
Handler --> Models
Handler --> CharityMgr
Types --> Handler
Redis --> Handler
```

**Diagram sources**
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [db_handler.py:1-638](file://business/db_handler.py#L1-L638)
- [charity_allocation.py:1-91](file://business/charity_allocation.py#L1-L91)
- [types.py:1-170](file://kernel/types.py#L1-L170)
- [redis_cache.py:1-331](file://api/db/redis_cache.py#L1-L331)

**Section sources**
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)

## Core Components
This section summarizes each model’s purpose, fields, constraints, and indexes. It also highlights enum usage and JSON fields for flexibility.

- User
  - Purpose: Account and authentication metadata.
  - Fields: id (primary key), email (unique, indexed), password_hash, phone, two_factor_* flags, role, is_active, created_at (timezone-aware), last_login_at.
  - Constraints: email uniqueness; defaults for role and is_active; timezone-aware timestamps.
  - Indexes: idx_users_email.
  - Notes: Relationships are declared but not populated in current models.

- License
  - Purpose: Per-user license with plan and quotas.
  - Fields: id (UUID primary key), license_key (unique, indexed), user_id (string), plan_type (enum), status, max_qubits, max_jobs_per_day, created_at, expires_at, last_validated_at.
  - Constraints: license_key uniqueness; defaults for plan_type and quotas; timezone-aware timestamps.
  - Indexes: idx_licenses_user_id, idx_licenses_status, idx_licenses_license_key.
  - Notes: user_id is stored as a string (email) to align with auth system; relationships declared.

- ComputeJob
  - Purpose: Track compute job lifecycle and results.
  - Fields: id (UUID primary key), user_id (string), license_key (indexed), problem_type, qubit_count, algorithm_params (JSON), engine_used, performance_priority, status (enum), results (JSON), execution_time_ms, ops_per_sec, progress, created_at, started_at, completed_at, error_message.
  - Constraints: defaults for status and priority; timezone-aware timestamps; JSON fields for flexible parameters/results.
  - Indexes: idx_jobs_user_id, idx_jobs_status, idx_jobs_created_at, idx_jobs_license_key.
  - Notes: Relationships declared.

- Subscription
  - Purpose: Recurring billing and plan management.
  - Fields: id (primary key), user_id (string), stripe_* identifiers (unique where applicable), plan (enum), billing_cycle, status (enum), period dates, cancel_at_period_end, created_at, updated_at (onupdate).
  - Constraints: defaults for plan and status; timezone-aware timestamps.
  - Indexes: idx_subscriptions_user_id, idx_subscriptions_stripe_id, idx_subscriptions_status.

- Invoice
  - Purpose: Stripe-backed invoices linked to Subscriptions.
  - Fields: id (primary key), subscription_id (foreign key), user_id (string), stripe_* identifiers, amount (cents), currency, status, paid_at, created_at, invoice_url.
  - Constraints: amount in cents; defaults; timezone-aware timestamps.
  - Indexes: idx_invoices_user_id, idx_invoices_subscription_id, idx_invoices_status.

- CharityAllocation
  - Purpose: Track revenue allocations to charity.
  - Fields: id (primary key), total_revenue, charity_amount, charity_percent, charity_fund, allocation_date.
  - Constraints: defaults for percent and fund; timezone-aware date.
  - Indexes: idx_charity_allocation_date.

- Customer
  - Purpose: B2B customer lifecycle tracking.
  - Fields: id (primary key), customer_id (unique, indexed), company_name, contact_email, plan_type, monthly_revenue, status, created_at.
  - Constraints: defaults; unique customer_id; indexed contact_email.
  - Indexes: idx_customers_customer_id, idx_customers_status, idx_customers_email.

- UsageLog
  - Purpose: API usage analytics per customer.
  - Fields: id (primary key), customer_id (indexed), endpoint, qubit_count, computation_time, timestamp.
  - Constraints: indexed customer_id and timestamp; timezone-aware timestamp.
  - Indexes: idx_usage_customer, idx_usage_timestamp.

- BillingRecord
  - Purpose: Internal billing records for customers.
  - Fields: id (primary key), customer_id (indexed), amount, currency, billing_period, paid, created_at.
  - Constraints: indexed customer_id and billing_period; timezone-aware timestamp.
  - Indexes: idx_billing_customer, idx_billing_period.

- Mission
  - Purpose: Legacy mission tracking.
  - Fields: id (primary key), mission_id (unique, indexed), qubits, target_count, timestamp.
  - Indexes: implicit unique on mission_id.

- VerificationLog
  - Purpose: Legacy verification results.
  - Fields: id (primary key), mission_id (indexed), agent_name, probability, shadow_amplitude, light_amplitude, unitarity_verified, timestamp.
  - Indexes: idx_verification_mission.

- Enums
  - JobStatus: queued, running, completed, failed, cancelled.
  - PlanType: free, starter, professional, enterprise, unlimited.
  - SubscriptionStatus: active, cancelled, past_due, trialing.

- JSON Fields
  - algorithm_params and results in ComputeJob enable flexible parameterization and result structures.

**Section sources**
- [models.py:37-61](file://api/db/models.py#L37-L61)
- [models.py:67-92](file://api/db/models.py#L67-L92)
- [models.py:94-137](file://api/db/models.py#L94-L137)
- [models.py:139-192](file://api/db/models.py#L139-L192)
- [models.py:194-240](file://api/db/models.py#L194-L240)
- [models.py:242-276](file://api/db/models.py#L242-L276)
- [models.py:278-302](file://api/db/models.py#L278-L302)
- [models.py:304-334](file://api/db/models.py#L304-L334)
- [models.py:336-357](file://api/db/models.py#L336-L357)
- [models.py:359-381](file://api/db/models.py#L359-L381)
- [models.py:383-399](file://api/db/models.py#L383-L399)
- [models.py:400-422](file://api/db/models.py#L400-L422)

## Architecture Overview
The system uses an async SQLAlchemy engine against PostgreSQL. Models are mapped to tables with explicit indexes for hot queries. Business logic for customer, usage, billing, and charity allocation is encapsulated in a dedicated handler. Redis is used for license caching and rate limiting. Kernel types define engine selection thresholds and qubit limits that influence job routing and validation.

```mermaid
classDiagram
class User {
+int id
+string email
+string password_hash
+string phone
+boolean two_factor_enabled
+string role
+boolean is_active
+datetime created_at
+datetime last_login_at
}
class License {
+uuid id
+string license_key
+string user_id
+PlanType plan_type
+string status
+int max_qubits
+int max_jobs_per_day
+datetime created_at
+datetime expires_at
+datetime last_validated_at
}
class ComputeJob {
+uuid id
+string user_id
+string license_key
+string problem_type
+int qubit_count
+json algorithm_params
+string engine_used
+string performance_priority
+JobStatus status
+json results
+float execution_time_ms
+float ops_per_sec
+int progress
+datetime created_at
+datetime started_at
+datetime completed_at
+string error_message
}
class Subscription {
+int id
+string user_id
+string stripe_subscription_id
+string stripe_customer_id
+PlanType plan
+string billing_cycle
+SubscriptionStatus status
+datetime current_period_start
+datetime current_period_end
+boolean cancel_at_period_end
+datetime created_at
+datetime updated_at
}
class Invoice {
+int id
+int subscription_id
+string user_id
+string stripe_invoice_id
+string stripe_payment_intent_id
+int amount
+string currency
+string status
+datetime paid_at
+datetime created_at
+string invoice_url
}
class CharityAllocation {
+int id
+float total_revenue
+float charity_amount
+float charity_percent
+string charity_fund
+datetime allocation_date
}
class Customer {
+int id
+string customer_id
+string company_name
+string contact_email
+string plan_type
+float monthly_revenue
+string status
+datetime created_at
}
class UsageLog {
+int id
+string customer_id
+string endpoint
+int qubit_count
+float computation_time
+datetime timestamp
}
class BillingRecord {
+int id
+string customer_id
+float amount
+string currency
+string billing_period
+boolean paid
+datetime created_at
}
class Mission {
+int id
+string mission_id
+int qubits
+int target_count
+datetime timestamp
}
class VerificationLog {
+int id
+string mission_id
+string agent_name
+float probability
+float shadow_amplitude
+float light_amplitude
+boolean unitarity_verified
+datetime timestamp
}
Invoice --> Subscription : "foreign key"
```

**Diagram sources**
- [models.py:67-422](file://api/db/models.py#L67-L422)

**Section sources**
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)

## Detailed Component Analysis

### Enums and Business Significance
- JobStatus: Governs job lifecycle transitions and visibility in scheduling/monitoring.
- PlanType: Aligns quotas and pricing tiers; influences engine routing thresholds.
- SubscriptionStatus: Drives billing workflows and access control.

**Section sources**
- [models.py:37-61](file://api/db/models.py#L37-L61)
- [types.py:37-51](file://kernel/types.py#L37-L51)

### User Model
- Primary key: id (auto-increment integer).
- Unique constraints: email.
- Indexes: idx_users_email.
- Typical operations: create, update profile, authenticate, deactivate.

**Section sources**
- [models.py:67-92](file://api/db/models.py#L67-L92)

### License Model
- Primary key: id (UUID).
- Unique constraints: license_key; optional unique on user_id if used as FK.
- Indexes: idx_licenses_user_id, idx_licenses_status, idx_licenses_license_key.
- Validation rules: plan_type must be from PlanType; defaults applied for quotas and status.
- JSON fields: none.
- Typical operations: create license, assign user/email, update quotas, renew/expiry.

**Section sources**
- [models.py:94-137](file://api/db/models.py#L94-L137)

### ComputeJob Model
- Primary key: id (UUID).
- Indexes: idx_jobs_user_id, idx_jobs_status, idx_jobs_created_at, idx_jobs_license_key.
- JSON fields: algorithm_params (flexible parameters), results (structured output).
- Validation rules: status constrained to JobStatus; qubit_count validated by PlanType limits; performance_priority defaults to balanced.
- Typical operations: submit job, poll status, update progress, capture results/error.

```mermaid
flowchart TD
Start(["Submit ComputeJob"]) --> Validate["Validate user_id/license_key<br/>and qubit_count vs PlanType"]
Validate --> Valid{"Valid?"}
Valid --> |No| Reject["Reject with error message"]
Valid --> |Yes| Enqueue["Set status=queued<br/>assign algorithm_params"]
Enqueue --> Process["Dispatch to engine<br/>record started_at"]
Process --> Running["status=running"]
Running --> Complete{"Completed?"}
Complete --> |Yes| Save["Save results<br/>set completed_at"]
Complete --> |No| Retry["Retry or fail with error_message"]
Save --> End(["Done"])
Retry --> End
Reject --> End
```

**Diagram sources**
- [models.py:139-192](file://api/db/models.py#L139-L192)
- [types.py:45-51](file://kernel/types.py#L45-L51)

**Section sources**
- [models.py:139-192](file://api/db/models.py#L139-L192)
- [types.py:37-51](file://kernel/types.py#L37-L51)

### Subscription Model
- Primary key: id (auto-increment integer).
- Indexes: idx_subscriptions_user_id, idx_subscriptions_stripe_id, idx_subscriptions_status.
- Validation rules: plan constrained to PlanType; status constrained to SubscriptionStatus; period dates managed by Stripe.
- Typical operations: create/update subscription, sync Stripe events, manage cancellation.

**Section sources**
- [models.py:194-240](file://api/db/models.py#L194-L240)

### Invoice Model
- Primary key: id (auto-increment integer).
- Foreign key: subscription_id -> subscriptions.id.
- Indexes: idx_invoices_user_id, idx_invoices_subscription_id, idx_invoices_status.
- Validation rules: amount stored in cents; currency defaults to USD; status defaults to pending.
- Typical operations: create invoice, reconcile Stripe payment, mark paid.

**Section sources**
- [models.py:242-276](file://api/db/models.py#L242-L276)

### CharityAllocation Model
- Primary key: id (auto-increment integer).
- Indexes: idx_charity_allocation_date.
- Validation rules: defaults for charity_percent and charity_fund; allocation_date defaults to now.
- Typical operations: record revenue allocation, summarize totals.

**Section sources**
- [models.py:278-302](file://api/db/models.py#L278-L302)

### Customer Model
- Primary key: id (auto-increment integer).
- Unique constraints: customer_id.
- Indexes: idx_customers_customer_id, idx_customers_status, idx_customers_email.
- Validation rules: defaults for plan_type and status; monthly_revenue numeric.
- Typical operations: create customer, update revenue, list by status.

**Section sources**
- [models.py:304-334](file://api/db/models.py#L304-L334)

### UsageLog Model
- Primary key: id (auto-increment integer).
- Indexes: idx_usage_customer, idx_usage_timestamp.
- Validation rules: qubit_count and computation_time positive; timestamp timezone-aware.
- Typical operations: log usage, compute usage stats, export analytics.

**Section sources**
- [models.py:336-357](file://api/db/models.py#L336-L357)

### BillingRecord Model
- Primary key: id (auto-increment integer).
- Indexes: idx_billing_customer, idx_billing_period.
- Validation rules: amount numeric; currency defaults to USD; paid defaults to false.
- Typical operations: create billing record, mark paid, list unpaid.

**Section sources**
- [models.py:359-381](file://api/db/models.py#L359-L381)

### Mission and VerificationLog Models
- Primary key: id (auto-increment integer).
- Indexes: idx_mission (implicit unique on mission_id), idx_verification_mission.
- Validation rules: mission_id unique; timestamp defaults to now.
- Typical operations: create mission, log verification results.

**Section sources**
- [models.py:383-422](file://api/db/models.py#L383-L422)

### JSON Field Usage and Serialization
- algorithm_params (ComputeJob): Stores structured parameters for the algorithm; supports dynamic schema per job.
- results (ComputeJob): Stores computed outcomes; supports nested structures.
- Serialization considerations:
  - Use typed serialization/deserialization around JSON fields.
  - Validate schema before persisting results.
  - Consider adding JSON schema validation at the application boundary.

**Section sources**
- [models.py:154-170](file://api/db/models.py#L154-L170)

### CRUD Operation Patterns
- Create: Insert new entity with defaults and constraints enforced by SQLAlchemy.
- Read: Select by primary key or filtered by indexed columns (e.g., email, license_key, customer_id).
- Update: Patch mutable fields; ensure concurrency-safe updates (e.g., optimistic locking where applicable).
- Delete: Soft-delete pattern recommended for auditability (add is_deleted flag if needed).

**Section sources**
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [db_handler.py:235-327](file://business/db_handler.py#L235-L327)

## Dependency Analysis
- Database engine and sessions are configured for async PostgreSQL with connection pooling and pre-ping.
- Models depend on Base and SQLAlchemy constructs (Columns, Index, Enum, JSON, Uuid).
- Business handler coordinates schema initialization and CRUD operations for customer, usage, billing, and charity allocation.
- Redis cache integrates for license caching and rate limiting.

```mermaid
graph LR
DB["PostgreSQL Engine<br/>api/db/database.py"] --> ORM["SQLAlchemy Base & Models<br/>api/db/models.py"]
Handler["Business Handler<br/>business/db_handler.py"] --> ORM
Handler --> DB
Redis["Redis Cache<br/>api/db/redis_cache.py"] --> Handler
Types["Kernel Types<br/>kernel/types.py"] --> Handler
```

**Diagram sources**
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [db_handler.py:1-638](file://business/db_handler.py#L1-L638)
- [redis_cache.py:1-331](file://api/db/redis_cache.py#L1-L331)
- [types.py:1-170](file://kernel/types.py#L1-L170)

**Section sources**
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [db_handler.py:1-638](file://business/db_handler.py#L1-L638)

## Performance Considerations
- Connection pooling: PostgreSQL engine configured with adjustable pool_size, max_overflow, pool_timeout, pool_recycle, and pool_pre_ping for high-concurrency workloads.
- Indexing: Strategic indexes on frequently filtered/sorted columns (email, license_key, status, timestamps) improve query performance.
- JSON fields: Use JSON fields judiciously; consider normalization if frequent structured queries are required.
- Redis caching: License caching and rate limiting offload database pressure and improve latency.

**Section sources**
- [database.py:148-211](file://api/db/database.py#L148-L211)
- [models.py:89-191](file://api/db/models.py#L89-L191)
- [redis_cache.py:30-47](file://api/db/redis_cache.py#L30-L47)

## Troubleshooting Guide
- Connection failures: Verify DATABASE_URL construction and credentials; confirm asyncpg driver compatibility.
- Pool exhaustion: Increase pool_size and max_overflow; monitor pool status via get_pool_status.
- Integrity errors: Handle unique constraint violations (e.g., duplicate email, license_key) gracefully.
- Schema drift: Use Alembic migrations; do not rely on runtime schema initialization in production.
- Redis unavailability: Fallback behavior is limited; ensure Redis is monitored and reachable.

**Section sources**
- [database.py:58-133](file://api/db/database.py#L58-L133)
- [database.py:295-325](file://api/db/database.py#L295-L325)
- [db_handler.py:68-82](file://business/db_handler.py#L68-L82)

## Conclusion
The data models form a robust foundation for A.B.S.O.L.U.T.E., supporting compute job orchestration, subscription billing, customer analytics, and charitable allocation. Enums and indexes encode business semantics and performance intent. The async PostgreSQL engine, combined with Redis caching and a dedicated business handler, enables scalable operations. Adhering to constraints, indexes, and JSON field best practices ensures correctness and performance.

## Appendices

### Enum Definitions and Business Significance
- JobStatus: Queuing, execution, completion, failure, and cancellation states.
- PlanType: Free, Starter, Professional, Enterprise, Unlimited tiers with distinct quotas.
- SubscriptionStatus: Active, Cancelled, Past Due, Trialing states for billing workflows.

**Section sources**
- [models.py:37-61](file://api/db/models.py#L37-L61)

### Kernel Type Alignment
- LicenseTier and qubit limits align with business quotas and engine selection thresholds.
- Engine routing thresholds guide job dispatch and performance expectations.

**Section sources**
- [types.py:37-51](file://kernel/types.py#L37-L51)
- [types.py:90-107](file://kernel/types.py#L90-L107)