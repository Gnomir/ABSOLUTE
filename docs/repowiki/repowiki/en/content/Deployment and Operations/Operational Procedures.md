# Operational Procedures

<cite>
**Referenced Files in This Document**
- [check_production_ready.py](file://scripts/check_production_ready.py)
- [rotate_secrets.py](file://scripts/rotate_secrets.py)
- [backup.sh](file://scripts/backup.sh)
- [setup_ssl.sh](file://scripts/setup_ssl.sh)
- [migrate_sqlite_to_postgres.py](file://scripts/migrate_sqlite_to_postgres.py)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [prometheus.yml](file://monitoring/prometheus.yml)
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [settings.py](file://config/settings.py)
- [constants.py](file://config/constants.py)
- [PRODUCTION_HARDENING_GUIDE.md](file://docs/technical/PRODUCTION_HARDENING_GUIDE.md)
- [INCIDENT_RUNBOOKS.md](file://docs/for-admin/INCIDENT_RUNBOOKS.md)
- [QUICKSTART_GUIDE.md](file://docs/for-admin/QUICKSTART_GUIDE.md)
- [deploy.sh](file://deploy.sh)
- [deploy_license_server.sh](file://deploy_license_server.sh)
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
This document defines comprehensive operational procedures for the A.B.S.O.L.U.T.E. platform across production readiness, secrets rotation, backup and recovery, maintenance, incident response, monitoring, and capacity planning. It consolidates verified scripts, configuration, and runbooks from the repository to enable repeatable, secure, and reliable operations in production.

## Project Structure
The operational tooling and configuration are organized as follows:
- scripts: Automation for production readiness, secrets rotation, backups, SSL setup, and migrations
- monitoring: Prometheus configuration and alert rules
- docker-compose.prod.yml: Production stack orchestration
- config: Application settings and constants
- docs: Operational runbooks and hardening guides
- deploy scripts: One-click deployment helpers

```mermaid
graph TB
subgraph "Automation Scripts"
A["scripts/check_production_ready.py"]
B["scripts/rotate_secrets.py"]
C["scripts/backup.sh"]
D["scripts/setup_ssl.sh"]
E["scripts/migrate_sqlite_to_postgres.py"]
end
subgraph "Monitoring"
F["monitoring/prometheus.yml"]
G["monitoring/alert_rules.yml"]
end
subgraph "Orchestration"
H["docker-compose.prod.yml"]
end
subgraph "Config"
I["config/settings.py"]
J["config/constants.py"]
end
subgraph "Docs"
K["docs/technical/PRODUCTION_HARDENING_GUIDE.md"]
L["docs/for-admin/INCIDENT_RUNBOOKS.md"]
M["docs/for-admin/QUICKSTART_GUIDE.md"]
end
A --> H
B --> H
C --> H
D --> H
E --> H
F --> H
G --> H
I --> H
J --> H
K --> H
L --> H
M --> H
```

**Diagram sources**
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [alert_rules.yml:1-253](file://monitoring/alert_rules.yml#L1-L253)
- [check_production_ready.py:1-382](file://scripts/check_production_ready.py#L1-L382)
- [rotate_secrets.py:1-285](file://scripts/rotate_secrets.py#L1-L285)
- [backup.sh:1-139](file://scripts/backup.sh#L1-L139)
- [setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [migrate_sqlite_to_postgres.py:1-800](file://scripts/migrate_sqlite_to_postgres.py#L1-L800)
- [settings.py:1-76](file://config/settings.py#L1-L76)
- [constants.py:1-113](file://config/constants.py#L1-L113)
- [PRODUCTION_HARDENING_GUIDE.md:1-800](file://docs/technical/PRODUCTION_HARDENING_GUIDE.md#L1-L800)
- [INCIDENT_RUNBOOKS.md:1-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L1-L426)
- [QUICKSTART_GUIDE.md:1-308](file://docs/for-admin/QUICKSTART_GUIDE.md#L1-L308)

**Section sources**
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [alert_rules.yml:1-253](file://monitoring/alert_rules.yml#L1-L253)
- [check_production_ready.py:1-382](file://scripts/check_production_ready.py#L1-L382)
- [rotate_secrets.py:1-285](file://scripts/rotate_secrets.py#L1-L285)
- [backup.sh:1-139](file://scripts/backup.sh#L1-L139)
- [setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [migrate_sqlite_to_postgres.py:1-800](file://scripts/migrate_sqlite_to_postgres.py#L1-L800)
- [settings.py:1-76](file://config/settings.py#L1-L76)
- [constants.py:1-113](file://config/constants.py#L1-L113)
- [PRODUCTION_HARDENING_GUIDE.md:1-800](file://docs/technical/PRODUCTION_HARDENING_GUIDE.md#L1-L800)
- [INCIDENT_RUNBOOKS.md:1-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L1-L426)
- [QUICKSTART_GUIDE.md:1-308](file://docs/for-admin/QUICKSTART_GUIDE.md#L1-L308)

## Core Components
- Production readiness checker validates environment, health, auth, ROI endpoints, benchmark, security headers, SSL, rate limiting, and database connectivity.
- Secrets rotation script generates secure keys, writes .env and web .env, and enforces safety rules for production.
- Backup script automates PostgreSQL, SQLite, and Redis snapshots with retention and optional S3 upload.
- SSL setup script provisions and renews Let’s Encrypt certificates for production domains.
- Migration script moves compute_jobs, subscriptions, and invoices from SQLite to PostgreSQL with integrity checks.
- Monitoring stack exports Prometheus metrics and alert rules for availability, error rates, engine performance, license/security, and infrastructure.
- Orchestration defines production containers, resource limits, healthchecks, and logging.
- Operational docs define runbooks, hardening, and quick start procedures.

**Section sources**
- [check_production_ready.py:92-382](file://scripts/check_production_ready.py#L92-L382)
- [rotate_secrets.py:47-285](file://scripts/rotate_secrets.py#L47-L285)
- [backup.sh:52-139](file://scripts/backup.sh#L52-L139)
- [setup_ssl.sh:17-88](file://scripts/setup_ssl.sh#L17-L88)
- [migrate_sqlite_to_postgres.py:137-800](file://scripts/migrate_sqlite_to_postgres.py#L137-L800)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [docker-compose.prod.yml:9-337](file://docker-compose.prod.yml#L9-L337)
- [PRODUCTION_HARDENING_GUIDE.md:189-417](file://docs/technical/PRODUCTION_HARDENING_GUIDE.md#L189-L417)
- [INCIDENT_RUNBOOKS.md:27-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L27-L426)
- [QUICKSTART_GUIDE.md:197-308](file://docs/for-admin/QUICKSTART_GUIDE.md#L197-L308)

## Architecture Overview
The production stack comprises:
- API Gateway (FastAPI) behind Nginx with SSL termination
- License Server for activation and validation
- PostgreSQL for production and license data
- Redis for caching, rate limiting, and JWT revocation
- Monitoring stack (Prometheus, Alertmanager, Grafana)
- Optional license server standalone deployment

```mermaid
graph TB
Client["Clients"] --> Nginx["Nginx (SSL/TLS)"]
Nginx --> API["API Gateway (FastAPI)"]
Nginx --> License["License Server (FastAPI)"]
API --> Redis["Redis"]
API --> Postgres["PostgreSQL"]
License --> Postgres
License --> Redis
subgraph "Monitoring"
Prom["Prometheus"]
AM["Alertmanager"]
Graf["Grafana"]
end
API --> Prom
License --> Prom
Redis --> Prom
Prom --> AM
Prom --> Graf
```

**Diagram sources**
- [docker-compose.prod.yml:9-337](file://docker-compose.prod.yml#L9-L337)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

**Section sources**
- [docker-compose.prod.yml:9-337](file://docker-compose.prod.yml#L9-L337)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

## Detailed Component Analysis

### Production Readiness Checking
- Validates environment variables, health endpoint, auth endpoints, ROI calculators, benchmark endpoints, security headers, SSL certificate, rate limiting headers, and database connectivity.
- Exits with success or failure codes to support CI/CD gating.

```mermaid
flowchart TD
Start(["Start"]) --> Env["Check environment variables"]
Env --> Health["Call /health"]
Health --> Auth["Test login/logout"]
Auth --> ROI["Test ROI endpoints"]
ROI --> Bench["Run benchmark endpoints"]
Bench --> SecHeaders["Check security headers"]
SecHeaders --> SSL["Validate SSL certificate"]
SSL --> RL["Check rate limiting headers"]
RL --> DB["Check database connectivity"]
DB --> Summary["Aggregate results and exit"]
```

**Diagram sources**
- [check_production_ready.py:92-382](file://scripts/check_production_ready.py#L92-L382)

**Section sources**
- [check_production_ready.py:92-382](file://scripts/check_production_ready.py#L92-L382)

### Secrets Rotation Procedures
- Generates cryptographically strong secrets for JWT, license, CSRF, NextAuth, DB, and Redis.
- Writes to .env and web .env with safe defaults and preserves existing keys unless forced.
- Enforces production safety: warns before overwriting session-critical keys; confirms production rotation.

```mermaid
flowchart TD
Start(["Start"]) --> Gen["Generate new secrets"]
Gen --> UpdateEnv[".env update (safe by default)"]
Gen --> UpdateWeb["web .env update (safe by default)"]
UpdateEnv --> DryRun{"Dry-run?"}
UpdateWeb --> DryRun
DryRun --> |Yes| Preview["Preview changes"]
DryRun --> |No| Write["Write files"]
Write --> Safety{"Production?"}
Safety --> |Yes| Confirm["Require explicit confirmation"]
Safety --> |No| Done(["Done"])
Confirm --> Done
```

**Diagram sources**
- [rotate_secrets.py:47-285](file://scripts/rotate_secrets.py#L47-L285)

**Section sources**
- [rotate_secrets.py:47-285](file://scripts/rotate_secrets.py#L47-L285)

### Backup and Recovery Procedures
- Backs up PostgreSQL databases, SQLite databases, and Redis snapshots.
- Verifies backup integrity and applies retention policy.
- Optionally uploads to S3 and cleans old backups.

```mermaid
sequenceDiagram
participant Ops as "Operator"
participant Script as "backup.sh"
participant PG as "PostgreSQL Container"
participant RD as "Redis Container"
Ops->>Script : Execute backup
Script->>PG : pg_dump databases
Script->>RD : BGSAVE + copy dump.rdb
Script->>Script : Verify gzip and sizes
Script->>Script : Apply retention and cleanup
Script->>Ops : Report completion and totals
```

**Diagram sources**
- [backup.sh:52-139](file://scripts/backup.sh#L52-L139)

**Section sources**
- [backup.sh:52-139](file://scripts/backup.sh#L52-L139)

### SSL Certificate Management
- Sets up and renews Let’s Encrypt certificates for production domains.
- Updates Nginx configuration and reloads services.

```mermaid
sequenceDiagram
participant Ops as "Operator"
participant Script as "setup_ssl.sh"
participant Certbot as "Certbot"
participant Nginx as "Nginx"
Ops->>Script : Run setup/renew
Script->>Certbot : Request/renew certificate
Script->>Nginx : Copy certs and reload
Script-->>Ops : Success and renewal schedule
```

**Diagram sources**
- [setup_ssl.sh:17-88](file://scripts/setup_ssl.sh#L17-L88)

**Section sources**
- [setup_ssl.sh:17-88](file://scripts/setup_ssl.sh#L17-L88)

### Database Migration (SQLite to PostgreSQL)
- Reads SQLite tables compute_jobs, subscriptions, invoices with strict type handling.
- Writes to PostgreSQL with batch commits, enum validation, and FK mapping.
- Handles invalid IDs by generating new UUIDs and logs warnings.

```mermaid
flowchart TD
Start(["Start"]) --> Read["Read SQLite tables"]
Read --> Validate["Validate enums and timestamps"]
Validate --> Map["Build subscription FK map"]
Map --> WriteJobs["Write compute_jobs (batch)"]
WriteJobs --> WriteSubs["Write subscriptions (batch)"]
WriteSubs --> WriteInvoices["Write invoices (batch)"]
WriteInvoices --> Commit["Commit batches and handle rollbacks"]
Commit --> End(["End"])
```

**Diagram sources**
- [migrate_sqlite_to_postgres.py:182-800](file://scripts/migrate_sqlite_to_postgres.py#L182-L800)

**Section sources**
- [migrate_sqlite_to_postgres.py:182-800](file://scripts/migrate_sqlite_to_postgres.py#L182-L800)

### Maintenance Procedures
- System updates and patch management: apply OS/container patches, rebuild images, and restart services.
- Patch management: run tests, verify health, and deploy via orchestration.
- Log rotation and cleanup: leverage container logging drivers and periodic pruning.
- Cleanup tasks: prune unused images, volumes, and old backups.

**Section sources**
- [docker-compose.prod.yml:65-71](file://docker-compose.prod.yml#L65-L71)
- [backup.sh:114-139](file://scripts/backup.sh#L114-L139)
- [deploy.sh:15-74](file://deploy.sh#L15-L74)

### Incident Response Procedures
- Runbooks for API gateway down, high error rates, WASM engine degradation, license server down, Redis down, brute force, and RLS violations.
- Priority runbooks for JWT secret leak and database connection exhaustion with immediate remediation steps.

```mermaid
sequenceDiagram
participant Alert as "Alertmanager"
participant Ops as "Operator"
participant Runbook as "Incident Runbook"
participant Compose as "docker-compose.prod.yml"
Alert->>Ops : Notify incident
Ops->>Runbook : Select runbook by alert
Runbook->>Compose : Execute diagnostics and fixes
Compose-->>Ops : Service restored
```

**Diagram sources**
- [INCIDENT_RUNBOOKS.md:27-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L27-L426)

**Section sources**
- [INCIDENT_RUNBOOKS.md:27-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L27-L426)

### Operational Monitoring
- Prometheus scrapes API gateway, license server, and Redis with labeled jobs.
- Alert rules cover availability, error rates, engine performance, license/security anomalies, and infrastructure health.
- Grafana dashboards visualize metrics and integrate with Prometheus.

```mermaid
graph LR
Jobs["Scrape Jobs"] --> Prom["Prometheus"]
Prom --> Rules["Alert Rules"]
Prom --> Graf["Grafana"]
Rules --> AM["Alertmanager"]
AM --> Ops["Operators"]
```

**Diagram sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

**Section sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

### Capacity Planning and Performance Tuning
- Performance targets and constants define expected ops/sec and response times for engines.
- Resource limits and reservations are configured in the production compose.
- Monitoring thresholds guide capacity planning and tuning decisions.

**Section sources**
- [constants.py:69-113](file://config/constants.py#L69-L113)
- [docker-compose.prod.yml:52-59](file://docker-compose.prod.yml#L52-L59)
- [alert_rules.yml:66-253](file://monitoring/alert_rules.yml#L66-L253)

## Dependency Analysis
- API Gateway depends on Redis for rate limiting and JWT revocation, and on PostgreSQL for data persistence.
- License Server depends on PostgreSQL and Redis and integrates with blockchain for license validation.
- Monitoring stack depends on Prometheus scraping configured targets and Alertmanager for notifications.
- SSL relies on Nginx and Certbot managed certificates.

```mermaid
graph TB
API["API Gateway"] --> Redis["Redis"]
API --> Postgres["PostgreSQL"]
License["License Server"] --> Postgres
License --> Redis
Nginx["Nginx"] --> API
Nginx --> License
Prom["Prometheus"] --> API
Prom --> License
Prom --> Redis
AM["Alertmanager"] --> Ops["Operators"]
```

**Diagram sources**
- [docker-compose.prod.yml:9-337](file://docker-compose.prod.yml#L9-L337)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

**Section sources**
- [docker-compose.prod.yml:9-337](file://docker-compose.prod.yml#L9-L337)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

## Performance Considerations
- Baseline performance targets are defined in constants for Rust native, WASM, and Python fallback engines.
- Resource allocation (CPUs/memory) and worker counts are tuned in the production compose.
- Monitoring tracks error rates, latency, and engine throughput to detect regressions.

**Section sources**
- [constants.py:69-113](file://config/constants.py#L69-L113)
- [docker-compose.prod.yml:52-59](file://docker-compose.prod.yml#L52-L59)
- [alert_rules.yml:66-105](file://monitoring/alert_rules.yml#L66-L105)

## Troubleshooting Guide
- Use runbooks for diagnosing and resolving incidents such as API down, high error rates, WASM degradation, license server issues, Redis problems, brute force attacks, and RLS violations.
- For JWT secret leaks, rotate secrets immediately, restart services, flush revocation DB, and audit logs.
- For database connection exhaustion, terminate idle connections, restart PgBouncer, or adjust pool size.

**Section sources**
- [INCIDENT_RUNBOOKS.md:27-426](file://docs/for-admin/INCIDENT_RUNBOOKS.md#L27-L426)

## Conclusion
These operational procedures provide a complete, repeatable framework for maintaining A.B.S.O.L.U.T.E. in production. They combine automated checks, secure secrets management, robust backups, comprehensive monitoring, and practical runbooks to ensure reliability, security, and performance.

## Appendices

### Appendix A: Production Readiness Checklist
- Environment variables validated
- Health, auth, ROI, and benchmark endpoints healthy
- Security headers and rate limiting present
- SSL certificate valid and renewed as needed
- Database connectivity verified

**Section sources**
- [check_production_ready.py:92-382](file://scripts/check_production_ready.py#L92-L382)

### Appendix B: Deployment and Orchestration
- Use production compose to start services with healthchecks and logging.
- Quick start guide for development and production deployment options.

**Section sources**
- [docker-compose.prod.yml:9-337](file://docker-compose.prod.yml#L9-L337)
- [QUICKSTART_GUIDE.md:197-308](file://docs/for-admin/QUICKSTART_GUIDE.md#L197-L308)
- [deploy.sh:15-74](file://deploy.sh#L15-L74)
- [deploy_license_server.sh:15-321](file://deploy_license_server.sh#L15-L321)