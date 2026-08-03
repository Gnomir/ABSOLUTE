# Migration and Data Integrity

<cite>
**Referenced Files in This Document**
- [alembic.ini](file://alembic.ini)
- [env.py](file://alembic/env.py)
- [business_001_initial.py](file://alembic/versions/business_001_initial.py)
- [charity_alloc_001_add_charity_allocations_table.py](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py)
- [models.py](file://api/db/models.py)
- [database.py](file://api/db/database.py)
- [migrate_sqlite_to_postgres.py](file://scripts/migrate_sqlite_to_postgres.py)
- [fix_alembic_migration.py](file://scripts/fix_alembic_migration.py)
- [init_db.sql](file://license_server/init_db.sql)
- [DATABASE_VERIFICATION_REPORT.md](file://docs/DATABASE_VERIFICATION_REPORT.md)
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
This document provides comprehensive migration and data integrity guidance for A.B.S.O.L.U.T.E.’s database evolution. It covers the Alembic migration system configuration, migration file structure, and version management strategies. It documents the initial business schema migration and the charity allocation table addition, migration execution and rollback procedures, data preservation during schema changes, validation rules and database constraints, audit logging mechanisms, testing strategies, production deployment procedures, and rollback protocols. It also includes data seeding procedures, test data management, schema comparison tools, backward compatibility considerations, deprecation strategies, and gradual feature rollout patterns.

## Project Structure
The migration system centers around Alembic with PostgreSQL as the production database. The repository includes:
- Alembic configuration and environment setup
- Migration scripts for business schema and charity allocations
- SQLAlchemy models for both development and production
- Scripts for migrating from SQLite to PostgreSQL and for quick fixes
- License server initialization SQL with database constraints and indexes
- A database verification report for empirical validation

```mermaid
graph TB
A["alembic.ini<br/>Configuration"] --> B["env.py<br/>Alembic environment"]
B --> C["versions/<br/>Migration scripts"]
C --> D["charity_alloc_001_add_charity_allocations_table.py"]
C --> E["business_001_initial.py"]
F["api/db/models.py<br/>SQLAlchemy models"] --> G["api/db/database.py<br/>Async engine & sessions"]
H["scripts/migrate_sqlite_to_postgres.py<br/>Migration script"] --> G
I["scripts/fix_alembic_migration.py<br/>Quick fix script"] --> G
J["license_server/init_db.sql<br/>License server schema"] --> G
K["docs/DATABASE_VERIFICATION_REPORT.md<br/>Empirical SQLite verification"] --> G
```

**Diagram sources**
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [env.py:1-98](file://alembic/env.py#L1-L98)
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)
- [init_db.sql:1-131](file://license_server/init_db.sql#L1-L131)
- [DATABASE_VERIFICATION_REPORT.md:1-419](file://docs/DATABASE_VERIFICATION_REPORT.md#L1-L419)

**Section sources**
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [env.py:1-98](file://alembic/env.py#L1-L98)
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)
- [init_db.sql:1-131](file://license_server/init_db.sql#L1-L131)
- [DATABASE_VERIFICATION_REPORT.md:1-419](file://docs/DATABASE_VERIFICATION_REPORT.md#L1-L419)

## Core Components
- Alembic configuration and environment:
  - Configuration file sets script location, path separators, and logging.
  - Environment script wires Alembic to SQLAlchemy declarative base and imports models for autogenerate.
- Migration scripts:
  - Initial business schema migration creates business tables and indexes.
  - Charity allocation table migration adds the charity allocations table with constraints and indexes.
- SQLAlchemy models and database:
  - Models define tables, indexes, enums, and constraints.
  - Database module configures async PostgreSQL engine, connection pooling, and session management.
- Migration and fix scripts:
  - SQLite to PostgreSQL migration script performs safe data extraction, transformation, and loading with validation.
  - Quick fix script runs SQL directly to create missing tables and stamp Alembic version.
- License server schema:
  - Initialization SQL defines license server tables with constraints and indexes.
- Verification report:
  - Empirical SQLite verification report confirms integrity, concurrency, and CRUD operations.

**Section sources**
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [env.py:1-98](file://alembic/env.py#L1-L98)
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)
- [init_db.sql:1-131](file://license_server/init_db.sql#L1-L131)
- [DATABASE_VERIFICATION_REPORT.md:1-419](file://docs/DATABASE_VERIFICATION_REPORT.md#L1-L419)

## Architecture Overview
The migration architecture integrates Alembic with SQLAlchemy models and PostgreSQL. The environment script imports models to enable autogenerate and targets the declarative base metadata. Migration scripts define forward and reverse operations with explicit dependencies and indexes. The database module manages async connections and sessions, while migration scripts provide offline and online execution modes.

```mermaid
graph TB
subgraph "Alembic Layer"
A1["alembic.ini"]
A2["env.py"]
A3["versions/charity_alloc_001.py"]
A4["versions/business_001_initial.py"]
end
subgraph "Application Layer"
B1["api/db/models.py"]
B2["api/db/database.py"]
end
subgraph "Migration Utilities"
C1["scripts/migrate_sqlite_to_postgres.py"]
C2["scripts/fix_alembic_migration.py"]
end
subgraph "External Schemas"
D1["license_server/init_db.sql"]
D2["docs/DATABASE_VERIFICATION_REPORT.md"]
end
A1 --> A2
A2 --> B1
A3 --> A4
A4 --> B2
C1 --> B2
C2 --> B2
D1 --> B2
D2 --> B2
```

**Diagram sources**
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [env.py:1-98](file://alembic/env.py#L1-L98)
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)
- [init_db.sql:1-131](file://license_server/init_db.sql#L1-L131)
- [DATABASE_VERIFICATION_REPORT.md:1-419](file://docs/DATABASE_VERIFICATION_REPORT.md#L1-L419)

## Detailed Component Analysis

### Alembic Configuration and Environment
- Configuration:
  - Sets script location, path separators, and logging levels.
  - Defines database URL for Alembic migrations.
- Environment:
  - Prepends project root to sys.path.
  - Imports models to expose metadata for autogenerate.
  - Provides offline and online migration runners with URL resolution from environment.

**Section sources**
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [env.py:1-98](file://alembic/env.py#L1-L98)

### Migration Scripts: Charity Allocations and Business Schema
- Charity allocations migration:
  - Creates the charity allocations table conditionally and indexes it.
  - Includes downgrade to remove table and index.
- Business schema migration:
  - Creates business tables (customers, usage_logs, billing, missions, verification_logs) with indexes.
  - Handles conditional creation of charity allocations table and index.
  - Downgrade drops indexes first, then tables in reverse dependency order.

```mermaid
flowchart TD
Start(["Run Alembic Upgrade"]) --> CheckCharity["Check if charity_allocations exists"]
CheckCharity --> |Exists| CreateBusiness["Create business tables"]
CheckCharity --> |Not Exists| CreateCharity["Create charity_allocations"]
CreateCharity --> CreateBusiness
CreateBusiness --> CreateIndexes["Create indexes"]
CreateIndexes --> End(["Upgrade Complete"])
DowngradeStart(["Run Alembic Downgrade"]) --> DropIndexes["Drop indexes (reverse order)"]
DropIndexes --> DropTables["Drop tables (reverse dependency)"]
DropTables --> DowngradeEnd(["Downgrade Complete"])
```

**Diagram sources**
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)

**Section sources**
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)

### SQLAlchemy Models and Constraints
- Models define tables, indexes, enums, and constraints:
  - Enums for job status, plan types, and subscription status.
  - Tables for users, licenses, compute jobs, subscriptions, invoices, charity allocations, customers, usage logs, billing records, missions, and verification logs.
  - Indexes for performance and referential integrity.
- Database configuration:
  - Async PostgreSQL engine with connection pooling tuned for production.
  - Environment detection and URL building with safe handling of special characters.
  - Session management with automatic commit/rollback.

**Section sources**
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [database.py:1-325](file://api/db/database.py#L1-L325)

### SQLite to PostgreSQL Migration Script
- Purpose:
  - Migrate compute_jobs, subscriptions, and invoices from SQLite to PostgreSQL with data integrity validation.
- Execution:
  - Reads SQLite data with type handling and JSON parsing.
  - Writes to PostgreSQL using sync SQLAlchemy with batch commits.
  - Validates counts and FK mappings, handles errors with rollbacks.
- Safety:
  - Uses psycopg2 for Windows compatibility.
  - Validates enums and timestamps.
  - Builds subscription ID mapping via Stripe identifiers.

```mermaid
sequenceDiagram
participant Admin as "Admin"
participant Script as "migrate_sqlite_to_postgres.py"
participant SQLite as "SQLite Source"
participant PG as "PostgreSQL Target"
Admin->>Script : Run migration
Script->>SQLite : Connect and read compute_jobs/subscriptions/invoices
SQLite-->>Script : Data batches
Script->>PG : Create schema (SQLAlchemy Base)
Script->>PG : Write subscriptions (FK base)
Script->>PG : Write compute_jobs
Script->>PG : Write invoices (FK mapping)
Script->>PG : Validate counts and FKs
PG-->>Script : Validation results
Script-->>Admin : Summary and logs
```

**Diagram sources**
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)

**Section sources**
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)

### Quick Fix Migration Script
- Purpose:
  - Run SQL directly to create missing business tables and stamp Alembic version.
- Execution:
  - Drops alembic_version, creates tables, indexes, and stamps version.
  - Useful for recovery scenarios when Alembic state is inconsistent.

**Section sources**
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)

### License Server Initialization SQL
- Purpose:
  - Initialize license server schema with constraints and indexes.
- Features:
  - License table with tier and status checks, customer info, hardware binding, temporal fields, usage tracking, modules, blockchain, and security fields.
  - Validation logs with audit fields.
  - Client labs, modules, update packages, and update status tables with appropriate constraints and indexes.

**Section sources**
- [init_db.sql:1-131](file://license_server/init_db.sql#L1-L131)

### Database Verification Report
- Purpose:
  - Empirical verification of SQLite database integrity, concurrency, and CRUD operations.
- Findings:
  - Integrity check passed, WAL mode enabled, foreign keys enforced.
  - All tables created and integrated with LocalDatabase class.
  - Data persistence verified across restarts.

**Section sources**
- [DATABASE_VERIFICATION_REPORT.md:1-419](file://docs/DATABASE_VERIFICATION_REPORT.md#L1-L419)

## Dependency Analysis
- Alembic depends on SQLAlchemy models for metadata and on environment configuration for URL resolution.
- Migration scripts depend on Alembic’s op API and SQLAlchemy’s DDL constructs.
- Application database module depends on environment variables and URL building for connection configuration.
- Migration scripts depend on sync SQLAlchemy and psycopg2 for cross-database operations.
- License server schema is independent and uses PostgreSQL-native constraints and indexes.

```mermaid
graph LR
Env["env.py"] --> Models["api/db/models.py"]
Ini["alembic.ini"] --> Env
Charity["versions/charity_alloc_001.py"] --> Models
Business["versions/business_001_initial.py"] --> Models
Migrate["scripts/migrate_sqlite_to_postgres.py"] --> DB["api/db/database.py"]
Fix["scripts/fix_alembic_migration.py"] --> DB
License["license_server/init_db.sql"] --> DB
```

**Diagram sources**
- [env.py:1-98](file://alembic/env.py#L1-L98)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)
- [init_db.sql:1-131](file://license_server/init_db.sql#L1-L131)
- [database.py:1-325](file://api/db/database.py#L1-L325)

**Section sources**
- [env.py:1-98](file://alembic/env.py#L1-L98)
- [models.py:1-422](file://api/db/models.py#L1-L422)
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [migrate_sqlite_to_postgres.py:1-1214](file://scripts/migrate_sqlite_to_postgres.py#L1-L1214)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)
- [init_db.sql:1-131](file://license_server/init_db.sql#L1-L131)
- [database.py:1-325](file://api/db/database.py#L1-L325)

## Performance Considerations
- Connection pooling:
  - PostgreSQL engine uses configurable pool size, overflow, timeouts, and pre-ping to handle high concurrency.
- Indexes:
  - Business migrations create indexes on frequently queried columns to improve query performance.
- Batch processing:
  - Migration script writes in batches to reduce memory usage and improve throughput.
- WAL mode:
  - SQLite verification report highlights WAL mode benefits for concurrency and durability.

**Section sources**
- [database.py:148-211](file://api/db/database.py#L148-L211)
- [business_001_initial.py:128-149](file://alembic/versions/business_001_initial.py#L128-L149)
- [migrate_sqlite_to_postgres.py:134-175](file://scripts/migrate_sqlite_to_postgres.py#L134-L175)
- [DATABASE_VERIFICATION_REPORT.md:196-221](file://docs/DATABASE_VERIFICATION_REPORT.md#L196-L221)

## Troubleshooting Guide
- Alembic version inconsistencies:
  - Use the quick fix script to drop alembic_version, recreate tables, and stamp the correct version.
- Migration failures:
  - Review logs for batch commit errors and rollbacks; ensure FK mappings are correct.
- Connection issues:
  - Verify DATABASE_URL and environment variables; confirm PostgreSQL availability and credentials.
- Data integrity:
  - Use the migration script’s validation routines to compare row counts and FK mappings.

**Section sources**
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)
- [migrate_sqlite_to_postgres.py:462-483](file://scripts/migrate_sqlite_to_postgres.py#L462-L483)
- [database.py:257-271](file://api/db/database.py#L257-L271)

## Conclusion
A.B.S.O.L.U.T.E. employs a robust migration and data integrity framework centered on Alembic and SQLAlchemy for PostgreSQL, with complementary scripts for cross-database migration and recovery. The business schema and charity allocation migrations are designed with explicit dependencies, indexes, and reversible operations. The application database configuration supports production-scale performance with connection pooling and environment-driven URL construction. Empirical verification and validation routines ensure data integrity across schema changes and migrations.

## Appendices

### Migration Execution Procedures
- Prepare environment:
  - Set DATABASE_URL or individual DB_* environment variables.
  - Ensure Alembic configuration points to the correct script location.
- Run migrations:
  - Alembic upgrade/downgrade commands execute based on target metadata and revision dependencies.
- Post-deployment:
  - Verify schema and indexes; confirm application connectivity and basic operations.

**Section sources**
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [env.py:1-98](file://alembic/env.py#L1-L98)
- [business_001_initial.py:1-174](file://alembic/versions/business_001_initial.py#L1-L174)
- [charity_alloc_001_add_charity_allocations_table.py:1-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L1-L61)

### Rollback Strategies
- Reversible migrations:
  - Business and charity allocation migrations include downgrade steps that drop indexes first and tables in reverse dependency order.
- Recovery:
  - Use the quick fix script to recreate tables and stamp Alembic version when state is inconsistent.

**Section sources**
- [business_001_initial.py:151-174](file://alembic/versions/business_001_initial.py#L151-L174)
- [charity_alloc_001_add_charity_allocations_table.py:56-61](file://alembic/versions/charity_alloc_001_add_charity_allocations_table.py#L56-L61)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)

### Data Preservation During Schema Changes
- Constraints and indexes:
  - Models and migrations define constraints and indexes to maintain referential integrity and query performance.
- Validation:
  - Migration script validates counts and FK mappings to ensure data preservation.

**Section sources**
- [models.py:278-422](file://api/db/models.py#L278-L422)
- [business_001_initial.py:128-149](file://alembic/versions/business_001_initial.py#L128-L149)
- [migrate_sqlite_to_postgres.py:932-1014](file://scripts/migrate_sqlite_to_postgres.py#L932-L1014)

### Data Validation Rules and Database Constraints
- Enumerations:
  - JobStatus, PlanType, SubscriptionStatus enums enforce domain-specific values.
- Constraints:
  - License server schema uses CHECK constraints for tiers and statuses.
  - Unique constraints on license_key and client lab identifiers.
- Indexes:
  - Strategic indexes on frequently filtered and joined columns.

**Section sources**
- [models.py:37-61](file://api/db/models.py#L37-L61)
- [init_db.sql:10-41](file://license_server/init_db.sql#L10-L41)

### Audit Logging Mechanisms
- Verification logs:
  - Business schema includes verification_logs table for mission verification results.
- Validation logs:
  - License server includes validation_logs for audit trails.

**Section sources**
- [business_001_initial.py:113-126](file://alembic/versions/business_001_initial.py#L113-L126)
- [init_db.sql:51-66](file://license_server/init_db.sql#L51-L66)

### Migration Testing Strategies
- Empirical verification:
  - SQLite verification report confirms integrity, concurrency, and CRUD operations.
- Cross-database validation:
  - Migration script validates row counts and FK mappings after writing to PostgreSQL.

**Section sources**
- [DATABASE_VERIFICATION_REPORT.md:1-419](file://docs/DATABASE_VERIFICATION_REPORT.md#L1-L419)
- [migrate_sqlite_to_postgres.py:932-1014](file://scripts/migrate_sqlite_to_postgres.py#L932-L1014)

### Production Deployment Procedures
- Environment configuration:
  - Use DATABASE_URL or individual DB_* variables; ensure URL safety and driver compatibility.
- Connection pooling:
  - Tune pool_size, max_overflow, pool_timeout, and pool_recycle for production load.
- Monitoring:
  - Use pool status functions to monitor connection usage.

**Section sources**
- [database.py:58-133](file://api/db/database.py#L58-L133)
- [database.py:148-211](file://api/db/database.py#L148-L211)
- [database.py:295-325](file://api/db/database.py#L295-L325)

### Rollback Protocols
- Alembic downgrade:
  - Execute downgrade to revert schema changes in reverse dependency order.
- Quick fix recovery:
  - Recreate tables and stamp Alembic version using the quick fix script.

**Section sources**
- [business_001_initial.py:151-174](file://alembic/versions/business_001_initial.py#L151-L174)
- [fix_alembic_migration.py:1-150](file://scripts/fix_alembic_migration.py#L1-L150)

### Data Seeding and Test Data Management
- Seed data:
  - Use application-level seeders or Alembic data-migration scripts to populate initial data.
- Test data:
  - Maintain separate test databases and use fixtures for integration tests.

**Section sources**
- [business_001_initial.py:1-25](file://alembic/versions/business_001_initial.py#L1-L25)

### Schema Comparison Tools
- Alembic autogenerate:
  - Compare current models with database schema using Alembic’s autogenerate feature.
- Third-party tools:
  - Use PostgreSQL schema diff tools to compare and synchronize schemas.

**Section sources**
- [env.py:16-33](file://alembic/env.py#L16-L33)

### Backward Compatibility and Deprecation Strategies
- Gradual rollout:
  - Introduce new tables and indexes alongside old ones; deprecate old structures over time.
- Constraints:
  - Use CHECK constraints and enums to enforce backward-compatible domains.

**Section sources**
- [init_db.sql:10-41](file://license_server/init_db.sql#L10-L41)
- [models.py:37-61](file://api/db/models.py#L37-L61)

### Gradual Feature Rollout Patterns
- Feature flags:
  - Gate new features behind environment flags or configuration toggles.
- Incremental migrations:
  - Split large schema changes into smaller, reversible migrations.

**Section sources**
- [alembic.ini:1-117](file://alembic.ini#L1-L117)
- [business_001_initial.py:1-25](file://alembic/versions/business_001_initial.py#L1-L25)