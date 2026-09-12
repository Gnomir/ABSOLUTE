# Containerization and Deployment

<cite>
**Referenced Files in This Document**
- [Dockerfile](file://Dockerfile)
- [Dockerfile.prod](file://Dockerfile.prod)
- [docker-compose.yml](file://docker-compose.yml)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [deploy.sh](file://deploy.sh)
- [.dockerignore](file://.dockerignore)
- [docker-entrypoint.sh](file://docker-entrypoint.sh)
- [nginx.conf](file://nginx/nginx.conf)
- [setup_ssl.sh](file://scripts/setup_ssl.sh)
- [requirements.txt](file://requirements.txt)
- [prometheus.yml](file://monitoring/prometheus.yml)
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [settings.py](file://config/settings.py)
- [constants.py](file://config/constants.py)
- [gateway.py](file://api/gateway.py)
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
This document provides comprehensive containerization and deployment guidance for the A.B.S.O.L.U.T.E. platform. It covers multi-stage Docker builds, development versus production configurations, docker-compose stacks for local and production environments, deployment automation, best practices, security hardening, networking, volumes and persistence, monitoring and alerting, and troubleshooting strategies.

## Project Structure
The repository includes dedicated containerization and deployment assets:
- Dockerfiles for development and production
- docker-compose stacks for local development and production
- Deployment script for automated production rollout
- Nginx reverse proxy configuration with SSL
- Monitoring stack with Prometheus, Alertmanager, and Grafana
- Entrypoint script for seeding databases on first run
- Ignore rules to minimize image size and improve security

```mermaid
graph TB
subgraph "Local Dev Stack"
A["docker-compose.yml<br/>api, postgres, pgbouncer, redis, web"]
end
subgraph "Production Stack"
B["docker-compose.prod.yml<br/>api-gateway, license-server, postgres, redis, prometheus, alertmanager, grafana, nginx"]
end
subgraph "Images"
C["Dockerfile<br/>dev image"]
D["Dockerfile.prod<br/>prod image"]
end
subgraph "Runtime"
E["docker-entrypoint.sh<br/>seed databases"]
F["nginx.conf<br/>reverse proxy + SSL"]
G["monitoring/<br/>prometheus.yml, alert_rules.yml"]
end
A --> C
B --> D
D --> E
B --> F
B --> G
```

**Diagram sources**
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)
- [nginx.conf:1-264](file://nginx/nginx.conf#L1-L264)
- [prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [alert_rules.yml:1-253](file://monitoring/alert_rules.yml#L1-L253)

**Section sources**
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)
- [.dockerignore:1-69](file://.dockerignore#L1-L69)

## Core Components
- Development Dockerfile: Multi-stage build with slim base, non-root user, health checks, and seeded databases.
- Production Dockerfile: Optimized image with gunicorn workers, preload for WASM singleton sharing, strict health checks, and hardened runtime.
- Local docker-compose: Single-command local stack with Redis, PostgreSQL, PgBouncer, and Next.js frontend.
- Production docker-compose: Full stack with API gateway, license server, PostgreSQL, Redis, monitoring, and Nginx with SSL.
- Deployment script: Automated tests, Railway CLI integration, and verification steps.
- Entrypoint script: Seeds SQLite databases from image into persistent data directory on first run.
- Nginx configuration: Reverse proxy, rate limiting, security headers, SSL termination, and internal-only metrics exposure.
- Monitoring: Prometheus scraping, Alertmanager rules, and Grafana dashboards.

**Section sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [deploy.sh:1-74](file://deploy.sh#L1-L74)
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)
- [nginx.conf:1-264](file://nginx/nginx.conf#L1-L264)
- [prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [alert_rules.yml:1-253](file://monitoring/alert_rules.yml#L1-L253)

## Architecture Overview
The platform runs as a distributed microservice-like architecture inside containers:
- API Gateway (FastAPI) behind Nginx reverse proxy
- License Server (standalone Uvicorn service)
- PostgreSQL (primary and license databases)
- Redis (caching, rate limiting, session state)
- Monitoring stack (Prometheus, Alertmanager, Grafana)
- Optional Next.js frontend (in local stack)

```mermaid
graph TB
Client["Browser / SDK Clients"]
Nginx["Nginx (Reverse Proxy + SSL)"]
API["API Gateway (FastAPI)"]
License["License Server (Uvicorn)"]
Postgres["PostgreSQL (primary + licenses)"]
Redis["Redis (cache + rate limiting)"]
Prom["Prometheus"]
AM["Alertmanager"]
Graf["Grafana"]
Client --> Nginx
Nginx --> API
Nginx --> License
Nginx --> Graf
API --> Postgres
API --> Redis
License --> Postgres
License --> Redis
API --> Prom
Prom --> AM
AM --> Graf
```

**Diagram sources**
- [docker-compose.prod.yml:9-310](file://docker-compose.prod.yml#L9-L310)
- [nginx.conf:88-263](file://nginx/nginx.conf#L88-L263)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

## Detailed Component Analysis

### Development Dockerfile Strategy
- Multi-stage build separates build-time dependencies from runtime image.
- Runtime image uses slim base, installs minimal runtime dependencies, and copies pre-built Python packages.
- Non-root user and secure permissions for data and logs directories.
- Health check validates readiness via HTTP endpoint.
- Entrypoint seeds SQLite databases from image into persistent data directory.

```mermaid
flowchart TD
Start(["Build"]) --> Stage1["Stage 1: Builder<br/>Install Python deps"]
Stage1 --> Stage2["Stage 2: Runtime<br/>Copy deps + app code"]
Stage2 --> Prepare["Create dirs, user, permissions"]
Prepare --> Seed["Seed databases from image to data dir"]
Seed --> Run(["Run with uvicorn"])
```

**Diagram sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)

**Section sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)

### Production Dockerfile Strategy
- Enhanced multi-stage build with explicit build-essential and pip cache control.
- Minimal runtime image with curl for health checks and a dedicated non-root user.
- gunicorn with four workers and UvicornWorker, preload enabled to share WASM singleton across workers.
- Health checks use curl for robustness.
- Exposes port 8000 and runs as non-root user.

```mermaid
flowchart TD
PStart(["Build"]) --> PStage1["Stage 1: Builder<br/>apt build deps + pip install"]
PStage1 --> PStage2["Stage 2: Runtime<br/>minimal base + copy deps + app"]
PStage2 --> PPrepare["Create dirs, set user, chown"]
PPrepare --> PCmd["gunicorn --preload --workers 4<br/>UvicornWorker"]
PCmd --> PHealth["Health check via curl"]
```

**Diagram sources**
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)

**Section sources**
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)

### Local Development Stack (docker-compose.yml)
- Services: api, postgres, pgbouncer, redis, web (Next.js).
- Environment variables for development defaults, JWT/CSRF/license keys, database and Redis connectivity.
- Resource limits and reservations for CPU/memory.
- Health checks for each service.
- Named volumes for persistent data and logs.
- Dependencies: api waits for redis, pgbouncer, and postgres to be healthy.

```mermaid
sequenceDiagram
participant Dev as "Developer"
participant Compose as "docker-compose.yml"
participant API as "api"
participant PgB as "pgbouncer"
participant Pg as "postgres"
participant R as "redis"
Dev->>Compose : up --build
Compose->>Pg : start
Compose->>PgB : start
Compose->>R : start
Compose->>API : start (depends_on : pg, pgb, redis)
API->>PgB : connect (DB_PORT=6432)
API->>R : connect
API-->>Dev : ready on http : //localhost : 8000
```

**Diagram sources**
- [docker-compose.yml:7-196](file://docker-compose.yml#L7-L196)

**Section sources**
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)

### Production Stack (docker-compose.prod.yml)
- Services: api-gateway, license-server, postgres, redis, prometheus, alertmanager, grafana, nginx.
- Network isolation via custom bridge network.
- Resource limits and logging options for each service.
- Health checks for all services.
- Volumes for persistent storage (PostgreSQL, Redis, monitoring).
- Nginx profile for SSL termination and reverse proxy.
- Monitoring profile for Prometheus/Alertmanager/Grafana.

```mermaid
graph TB
subgraph "Network: absolute-network"
A["api-gateway"]
L["license-server"]
P["postgres"]
R["redis"]
N["nginx"]
PM["prometheus"]
AM["alertmanager"]
G["grafana"]
end
N --> A
N --> L
A --> P
A --> R
L --> P
L --> R
PM --> A
PM --> L
PM --> R
AM --> PM
G --> PM
```

**Diagram sources**
- [docker-compose.prod.yml:5-337](file://docker-compose.prod.yml#L5-L337)

**Section sources**
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)

### Deployment Script (deploy.sh)
- Runs tests, verifies Railway CLI, logs in, links or initializes project, deploys, retrieves domain, and performs health check.

```mermaid
flowchart TD
DS0(["Start"]) --> DS1["Run tests"]
DS1 --> DS2{"Tests pass?"}
DS2 -- No --> DSFail["Abort deployment"]
DS2 -- Yes --> DS3["Check Railway CLI"]
DS3 --> DS4["Login to Railway"]
DS4 --> DS5["Link or init project"]
DS5 --> DS6["Deploy"]
DS6 --> DS7["Get domain"]
DS7 --> DS8["Health check"]
DS8 --> DS9(["Done"])
```

**Diagram sources**
- [deploy.sh:1-74](file://deploy.sh#L1-L74)

**Section sources**
- [deploy.sh:1-74](file://deploy.sh#L1-L74)

### Entrypoint Script (docker-entrypoint.sh)
- Seeds SQLite databases from image into persistent data directory on first run.
- Executes the main command (e.g., uvicorn/gunicorn).

```mermaid
flowchart TD
EP0(["Entrypoint"]) --> EP1["Ensure data dir exists"]
EP1 --> EP2{"Seed dir exists?"}
EP2 -- Yes --> EP3["Copy *.db if missing"]
EP2 -- No --> EP4["Skip seeding"]
EP3 --> EP5["Exec main command"]
EP4 --> EP5
```

**Diagram sources**
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)

**Section sources**
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)

### Nginx Reverse Proxy and SSL
- HTTP to HTTPS redirect, SSL certificates, modern cipher suite, security headers.
- Rate limiting zones for API, auth, and public endpoints.
- Upstreams to api-gateway and web frontend.
- Metrics exposed internally, health check endpoint proxied.
- WebSocket support with safe logging format to avoid token leakage.

```mermaid
flowchart TD
N0(["Nginx"]) --> N1["HTTP 80: redirect to HTTPS"]
N0 --> N2["HTTPS 443: SSL + security headers"]
N2 --> N3["Upstream api_backend (api-gateway)"]
N2 --> N4["Upstream web_frontend (Next.js)"]
N2 --> N5["Metrics internal only"]
N2 --> N6["Health check passthrough"]
N2 --> N7["WebSocket with safe logs"]
```

**Diagram sources**
- [nginx.conf:74-263](file://nginx/nginx.conf#L74-L263)

**Section sources**
- [nginx.conf:1-264](file://nginx/nginx.conf#L1-L264)

### Monitoring and Alerting
- Prometheus scrapes API gateway, license server, and Redis.
- Alertmanager rules cover availability, error rates, latency, engine performance, license/security anomalies, infrastructure health, and SSL expiry.
- Grafana dashboards provisioned from repository.

```mermaid
graph LR
P["Prometheus"] --> |scrape| A["api-gateway:8000"]
P --> |scrape| L["license-server:8001"]
P --> |scrape| RD["redis:6379"]
P --> |self| P2["Prometheus"]
A -.-> AR["Alert Rules"]
L -.-> AR
RD -.-> AR
AR --> AM["Alertmanager"]
AM --> G["Grafana"]
```

**Diagram sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

**Section sources**
- [prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [alert_rules.yml:1-253](file://monitoring/alert_rules.yml#L1-L253)

### SSL Certificate Management
- One-time setup script to configure domain, request Let’s Encrypt certificates, copy certs, and reload Nginx.
- Renewal via cron job invoking renewal and reload.

```mermaid
flowchart TD
SSL0(["setup_ssl.sh"]) --> SSL1["Patch nginx.conf domain"]
SSL1 --> SSL2["Start nginx (HTTP) for ACME"]
SSL2 --> SSL3["Request certs via certbot"]
SSL3 --> SSL4["Copy certs to ./nginx/certs"]
SSL4 --> SSL5["Reload nginx with SSL"]
SSL5 --> SSL6["Schedule daily renewal"]
```

**Diagram sources**
- [setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [nginx.conf:74-96](file://nginx/nginx.conf#L74-L96)

**Section sources**
- [setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [nginx.conf:1-264](file://nginx/nginx.conf#L1-L264)

### Environment Configuration and Validation
- Centralized settings loaded from environment variables with validation for production security keys.
- Constants define performance targets and industry-specific parameters.
- API gateway loads environment, validates in production, initializes engine and KERNEL, registers middleware and routes, and exposes health and metrics endpoints.

```mermaid
flowchart TD
CFG0(["Load env"]) --> CFG1["Settings validation (security keys)"]
CFG1 --> CFG2{"Production?"}
CFG2 -- Yes --> CFG3["Require DATABASE_URL, JWT/License keys"]
CFG2 -- No --> CFG4["Defaults acceptable for dev"]
CFG3 --> CFG5["Initialize engine + KERNEL"]
CFG4 --> CFG5
CFG5 --> CFG6["Register middleware + routes"]
CFG6 --> CFG7["Expose /health, /metrics, /ws"]
```

**Diagram sources**
- [settings.py:12-76](file://config/settings.py#L12-L76)
- [constants.py:10-113](file://config/constants.py#L10-L113)
- [gateway.py:81-161](file://api/gateway.py#L81-L161)

**Section sources**
- [settings.py:1-76](file://config/settings.py#L1-L76)
- [constants.py:1-113](file://config/constants.py#L1-L113)
- [gateway.py:1-593](file://api/gateway.py#L1-L593)

## Dependency Analysis
- Python dependencies pinned in requirements.txt for production stability.
- API gateway depends on environment variables for database, Redis, JWT, license, and CORS configuration.
- Local stack depends on service health before starting dependent services.
- Production stack isolates services on a dedicated bridge network and uses named volumes for persistence.

```mermaid
graph LR
Req["requirements.txt"] --> Img["Docker Images"]
Env["Environment Variables"] --> GW["API Gateway"]
GW --> DB["PostgreSQL"]
GW --> RC["Redis"]
LS["License Server"] --> DB
LS --> RC
NG["Nginx"] --> GW
NG --> LS
```

**Diagram sources**
- [requirements.txt:1-39](file://requirements.txt#L1-L39)
- [gateway.py:62-78](file://api/gateway.py#L62-L78)
- [docker-compose.yml:14-67](file://docker-compose.yml#L14-L67)
- [docker-compose.prod.yml:16-49](file://docker-compose.prod.yml#L16-L49)

**Section sources**
- [requirements.txt:1-39](file://requirements.txt#L1-L39)
- [gateway.py:1-593](file://api/gateway.py#L1-L593)
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)

## Performance Considerations
- Preload gunicorn workers to share WASM singleton across workers, reducing memory overhead.
- Use PgBouncer for connection pooling to PostgreSQL in development.
- Tune Redis memory policy and persistence for caching and rate limiting.
- Enable gzip and keepalive in Nginx for improved throughput.
- Configure Prometheus scrape intervals and Alertmanager notifications for timely incident response.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common containerization and deployment issues:
- Health checks failing:
  - Verify service readiness and dependencies (PostgreSQL, Redis, PgBouncer).
  - Confirm health check commands match service endpoints.
- Database connectivity:
  - Ensure DATABASE_URL or DB_* variables are set correctly.
  - Confirm PgBouncer is healthy and accepting connections.
- Redis issues:
  - Check password and memory limits; verify appendonly and maxmemory policies.
- Nginx SSL problems:
  - Validate certificate paths and domain placeholders.
  - Confirm ACME challenge paths and renewal process.
- Monitoring gaps:
  - Verify Prometheus targets and Alertmanager rules.
  - Ensure metrics endpoints are reachable and internal-only.

**Section sources**
- [docker-compose.yml:55-67](file://docker-compose.yml#L55-L67)
- [docker-compose.prod.yml:65-70](file://docker-compose.prod.yml#L65-L70)
- [nginx.conf:74-114](file://nginx/nginx.conf#L74-L114)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

## Conclusion
The A.B.S.O.L.U.T.E. platform employs robust containerization and deployment practices:
- Multi-stage Docker builds for security and image size optimization.
- Clear separation between development and production configurations.
- Comprehensive docker-compose stacks for local development and production orchestration.
- Automated deployment pipeline with environment validation and health verification.
- Strong security posture via non-root users, health checks, CORS restrictions, and SSL termination.
- Persistent storage via named volumes and seeded databases for reliability.
- Monitoring and alerting for operational visibility and rapid incident response.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Development vs Production Differences
- Base images: slim Python base for both; production adds curl for health checks.
- Process model: uvicorn in development; gunicorn with preload and UvicornWorker in production.
- User and permissions: non-root user and chown in both; production uses dedicated absolute user.
- Health checks: Python urllib in development; curl in production.
- Entrypoint behavior: identical seeding logic; production runs gunicorn.

**Section sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)

### Volume Management and Persistence
- Named volumes for PostgreSQL, Redis, monitoring, and Nginx logs.
- Data seeding from image to persistent data directory on first run.
- Local development uses named volumes for SQLite and Redis persistence.

**Section sources**
- [docker-compose.yml:193-204](file://docker-compose.yml#L193-L204)
- [docker-compose.prod.yml:314-326](file://docker-compose.prod.yml#L314-L326)
- [docker-entrypoint.sh:1-26](file://docker-entrypoint.sh#L1-L26)

### Security Hardening Checklist
- Use non-root users and minimal base images.
- Pin Python dependencies and disable pip cache in production.
- Enforce CORS, CSRF protection, JWT secrets, and license validation.
- Enable SSL termination, security headers, and rate limiting in Nginx.
- Restrict Prometheus metrics exposure to internal networks.
- Rotate secrets and enforce environment validation in production.

**Section sources**
- [Dockerfile.prod:48-66](file://Dockerfile.prod#L48-L66)
- [nginx.conf:107-114](file://nginx/nginx.conf#L107-L114)
- [gateway.py:182-220](file://api/gateway.py#L182-L220)
- [settings.py:57-71](file://config/settings.py#L57-L71)

### Scaling Considerations
- Horizontal scaling: increase gunicorn workers in production; ensure shared state via Redis.
- Vertical scaling: adjust CPU/memory limits per service in docker-compose.
- Database scaling: leverage PgBouncer for pooling; consider read replicas for PostgreSQL.
- Monitoring: tune scrape intervals and alerts for higher loads.

**Section sources**
- [Dockerfile.prod:80-87](file://Dockerfile.prod#L80-L87)
- [docker-compose.yml:68-76](file://docker-compose.yml#L68-L76)
- [docker-compose.prod.yml:52-59](file://docker-compose.prod.yml#L52-L59)