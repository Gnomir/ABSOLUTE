# Deployment and Operations

<cite>
**Referenced Files in This Document**
- [Dockerfile](file://Dockerfile)
- [Dockerfile.prod](file://Dockerfile.prod)
- [docker-compose.yml](file://docker-compose.yml)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [nginx.conf (reverse proxy)](file://nginx.conf)
- [nginx/nginx.conf](file://nginx/nginx.conf)
- [monitoring/prometheus.yml](file://monitoring/prometheus.yml)
- [monitoring/alert_rules.yml](file://monitoring/alert_rules.yml)
- [scripts/setup_ssl.sh](file://scripts/setup_ssl.sh)
- [scripts/rotate_secrets.py](file://scripts/rotate_secrets.py)
- [scripts/backup.sh](file://scripts/backup.sh)
- [deploy.sh](file://deploy.sh)
- [config/settings.py](file://config/settings.py)
- [config/validate_env.py](file://config/validate_env.py)
- [api/db/database.py](file://api/db/database.py)
- [api/db/redis_cache.py](file://api/db/redis_cache.py)
- [core/redis_cache.py](file://core/redis_cache.py)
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
This document provides comprehensive deployment and operations guidance for the A.B.S.O.L.U.T.E. platform. It covers containerization strategies (development and production), infrastructure setup (load balancing with Nginx, database and Redis configuration), scaling approaches, production deployment procedures, SSL certificate management, security hardening, operational procedures (maintenance, secrets rotation, backup and recovery, disaster recovery), monitoring and alerting, and performance tuning practices.

## Project Structure
The repository includes:
- Containerization: Dockerfiles for development and production, Docker Compose stacks for local and production environments
- Infrastructure: Nginx reverse proxy configuration for SSL termination and load balancing
- Monitoring: Prometheus and Alertmanager configuration with Grafana dashboards
- Operational scripts: SSL setup, secrets rotation, backup automation
- Configuration: Centralized settings and environment validation for production readiness

```mermaid
graph TB
subgraph "Containerization"
D1["Dockerfile<br/>Dev multi-stage build"]
D2["Dockerfile.prod<br/>Prod multi-stage build"]
DC1["docker-compose.yml<br/>Local dev stack"]
DC2["docker-compose.prod.yml<br/>Production stack"]
end
subgraph "Infrastructure"
NGINX["Nginx<br/>Reverse proxy + SSL"]
end
subgraph "Monitoring"
PROM["Prometheus"]
AM["Alertmanager"]
GRAF["Grafana"]
end
subgraph "Operations"
SSL["scripts/setup_ssl.sh"]
SECRET["scripts/rotate_secrets.py"]
BACKUP["scripts/backup.sh"]
DEPLOY["deploy.sh"]
end
subgraph "App Config"
CFG["config/settings.py"]
ENV["config/validate_env.py"]
end
D1 --> DC1
D2 --> DC2
DC2 --> NGINX
DC2 --> PROM
DC2 --> AM
DC2 --> GRAF
NGINX --> DC2
SSL --> NGINX
SECRET --> DC2
BACKUP --> DC2
DEPLOY --> DC2
CFG --> DC2
ENV --> DC2
```

**Diagram sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [nginx/nginx.conf:1-264](file://nginx/nginx.conf#L1-L264)
- [monitoring/prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [monitoring/alert_rules.yml:1-253](file://monitoring/alert_rules.yml#L1-L253)
- [scripts/setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [scripts/rotate_secrets.py:1-285](file://scripts/rotate_secrets.py#L1-L285)
- [scripts/backup.sh:1-139](file://scripts/backup.sh#L1-L139)
- [deploy.sh:1-74](file://deploy.sh#L1-L74)
- [config/settings.py:1-76](file://config/settings.py#L1-L76)
- [config/validate_env.py:1-113](file://config/validate_env.py#L1-L113)

**Section sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)

## Core Components
- Containerization
  - Development: Multi-stage build with slim base image, non-root user, health checks, and entrypoint-driven startup
  - Production: Optimized multi-stage build with gunicorn workers, preload for WASM engine sharing, health checks, and hardened runtime
- Database
  - Async SQLAlchemy engine with connection pooling for PostgreSQL; fallback to SQLite in development
  - Pool sizing tuned for high concurrency workloads
- Redis
  - Async Redis client with connection pooling, TTL-based caches, rate limiting, and graceful fallback behavior
- Reverse Proxy
  - Nginx with SSL/TLS, HSTS, security headers, rate limiting, WebSocket passthrough, and internal/public routing
- Monitoring
  - Prometheus scraping API, license server, and Redis; Alertmanager rules; Grafana dashboards
- Operational Scripts
  - SSL provisioning and renewal, secrets rotation, backup automation, and deployment orchestration

**Section sources**
- [Dockerfile.prod:75-88](file://Dockerfile.prod#L75-L88)
- [api/db/database.py:148-202](file://api/db/database.py#L148-L202)
- [api/db/redis_cache.py:30-120](file://api/db/redis_cache.py#L30-L120)
- [nginx/nginx.conf:88-264](file://nginx/nginx.conf#L88-L264)
- [monitoring/prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [monitoring/alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [scripts/setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [scripts/rotate_secrets.py:1-285](file://scripts/rotate_secrets.py#L1-L285)
- [scripts/backup.sh:1-139](file://scripts/backup.sh#L1-L139)
- [deploy.sh:1-74](file://deploy.sh#L1-L74)

## Architecture Overview
The production architecture consists of:
- API Gateway (FastAPI) behind gunicorn with uvicorn workers
- License Server microservice
- PostgreSQL (primary and license databases)
- Redis cache and session store
- Nginx reverse proxy terminating TLS and load balancing
- Monitoring stack (Prometheus, Alertmanager, Grafana)
- Optional external deployment via Railway with CI-tested rollout

```mermaid
graph TB
subgraph "External Traffic"
U["Users/Browsers"]
end
subgraph "Edge"
RP["Nginx Reverse Proxy<br/>TLS + Rate Limiting + HSTS"]
end
subgraph "Services"
GW["API Gateway<br/>FastAPI + gunicorn"]
LS["License Server<br/>FastAPI"]
WEB["Next.js Frontend"]
end
subgraph "Data"
PG["PostgreSQL<br/>absolute_production + absolute_licenses"]
RD["Redis<br/>Caching + Rate Limiting"]
end
subgraph "Monitoring"
PM["Prometheus"]
AM["Alertmanager"]
GF["Grafana"]
end
U --> RP
RP --> GW
RP --> WEB
RP --> LS
GW --> PG
GW --> RD
LS --> PG
LS --> RD
GW --> PM
LS --> PM
RD --> PM
PM --> AM
AM --> GF
```

**Diagram sources**
- [docker-compose.prod.yml:9-119](file://docker-compose.prod.yml#L9-L119)
- [nginx/nginx.conf:88-264](file://nginx/nginx.conf#L88-L264)
- [monitoring/prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

## Detailed Component Analysis

### Containerization Strategy
- Development
  - Multi-stage build with Python slim base, build-time dependency installation, non-root user, health checks, and entrypoint-driven startup
  - Ports exposed: 8000; health check via HTTP GET to /health
- Production
  - Multi-stage build with gunicorn workers, preload to share WASM engine across workers, uvicorn workers for asyncio support
  - Non-root user, hardened runtime, health checks, and optimized environment variables
  - Ports exposed: 8000; health check via HTTP GET to /health

```mermaid
flowchart TD
Start(["Build"]) --> DevStage1["Stage 1: Builder<br/>Install Python deps"]
DevStage1 --> DevStage2["Stage 2: Runtime<br/>Copy deps + app code"]
DevStage2 --> DevFinal["Non-root user<br/>Health check<br/>Entrypoint"]
ProdStage1["Stage 1: Builder<br/>Install Python deps"] --> ProdStage2["Stage 2: Runtime<br/>Copy deps + app code"]
ProdStage2 --> ProdRun["gunicorn --preload<br/>uvicorn workers<br/>Health check"]
```

**Diagram sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)

**Section sources**
- [Dockerfile:1-50](file://Dockerfile#L1-L50)
- [Dockerfile.prod:1-88](file://Dockerfile.prod#L1-L88)

### Database Configuration and Scaling
- PostgreSQL connection management
  - Async SQLAlchemy engine with connection pooling tuned for high concurrency
  - Pool size, overflow, timeouts, recycle, and pre-ping configurable via environment
  - Fallback to SQLite in development when no PostgreSQL credentials are present
- Scaling approaches
  - Horizontal scaling: add more API Gateway instances behind Nginx upstream
  - Connection pooling: increase pool size and overflow for higher concurrency
  - PgBouncer: connection pooling and transaction-mode pooling in development stack

```mermaid
flowchart TD
A["Application Requests"] --> B["Connection Pool<br/>size/overflow/timeouts"]
B --> C{"Pool available?"}
C --> |Yes| D["Allocate connection"]
C --> |No| E["Wait up to pool_timeout<br/>or fail fast"]
D --> F["Execute queries"]
F --> G["Release connection"]
G --> B
```

**Diagram sources**
- [api/db/database.py:148-202](file://api/db/database.py#L148-L202)

**Section sources**
- [api/db/database.py:58-133](file://api/db/database.py#L58-L133)
- [api/db/database.py:148-202](file://api/db/database.py#L148-L202)
- [docker-compose.yml:105-135](file://docker-compose.yml#L105-L135)

### Redis Cache and Rate Limiting
- Async Redis client with connection pooling and graceful fallback
- TTL-based caches for license validation, JWT revocation, and generic items
- Sliding window rate limiting using sorted sets
- Graceful degradation when Redis is unavailable

```mermaid
classDiagram
class RedisCache {
+initialize()
+close()
+client
+is_available
+get_license()
+set_license()
+invalidate_license()
+is_token_revoked()
+revoke_token()
+check_rate_limit()
+get_rate_limit_remaining()
+get()/set()/delete()
}
```

**Diagram sources**
- [api/db/redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)

**Section sources**
- [api/db/redis_cache.py:30-120](file://api/db/redis_cache.py#L30-L120)
- [api/db/redis_cache.py:210-270](file://api/db/redis_cache.py#L210-L270)
- [core/redis_cache.py:20-356](file://core/redis_cache.py#L20-L356)

### Reverse Proxy and Load Balancing (Nginx)
- SSL/TLS termination with modern ciphers, HSTS, and stapling
- Rate limiting per zone for API, auth, and public endpoints
- WebSocket passthrough with secure logging format to avoid token leakage
- Internal-only metrics exposure and public health endpoint
- Upstream load balancing to API Gateway and Next.js frontend

```mermaid
sequenceDiagram
participant C as "Client"
participant N as "Nginx"
participant A as "API Gateway"
participant W as "Next.js"
C->>N : HTTPS request
N->>N : Apply rate limits / security headers
alt API route
N->>A : proxy_pass to api_backend
A-->>N : HTTP response
else Frontend route
N->>W : proxy_pass to web_frontend
W-->>N : HTTP response
end
N-->>C : HTTPS response
```

**Diagram sources**
- [nginx/nginx.conf:88-264](file://nginx/nginx.conf#L88-L264)

**Section sources**
- [nginx/nginx.conf:57-120](file://nginx/nginx.conf#L57-L120)
- [nginx/nginx.conf:121-206](file://nginx/nginx.conf#L121-L206)
- [nginx/nginx.conf:208-264](file://nginx/nginx.conf#L208-L264)

### Monitoring, Alerting, and Dashboards
- Prometheus scrapes API Gateway, License Server, and Redis
- Alertmanager rules for availability, error rates, latency, engine performance, license validation, security, infrastructure, and SSL expiry
- Grafana dashboards provisioned via mounted configs

```mermaid
graph LR
S["Services"] --> P["Prometheus"]
P --> A["Alertmanager"]
A --> O["Operators"]
P --> G["Grafana"]
```

**Diagram sources**
- [monitoring/prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [monitoring/alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

**Section sources**
- [monitoring/prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [monitoring/alert_rules.yml:1-253](file://monitoring/alert_rules.yml#L1-L253)

### SSL Certificate Management
- One-time setup script provisions Let’s Encrypt certificates and reloads Nginx
- Renewal script supports manual and cron-based renewal
- Nginx configuration expects certificate files in a mounted directory

```mermaid
flowchart TD
Prep["Prepare domain and DNS"] --> Patch["Patch nginx.conf placeholders"]
Patch --> StartNginx["Start Nginx (HTTP only)"]
StartNginx --> Cert["Request certificates via Certbot"]
Cert --> Copy["Copy certs to ./nginx/certs"]
Copy --> Reload["Reload Nginx with SSL"]
Reload --> Schedule["Schedule daily renewal cron"]
```

**Diagram sources**
- [scripts/setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [nginx/nginx.conf:74-86](file://nginx/nginx.conf#L74-L86)

**Section sources**
- [scripts/setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [nginx/nginx.conf:93-113](file://nginx/nginx.conf#L93-L113)

### Secrets Rotation
- Generates cryptographically strong secrets and writes them to .env and web platform env
- Preserves critical session keys by default; force override logs all users out
- Includes safety reminders for file permissions and offsite backups

```mermaid
flowchart TD
Start(["Run rotate_secrets.py"]) --> Gen["Generate new secrets"]
Gen --> Merge["Merge into .env and web .env"]
Merge --> Preserve{"Existing session-critical keys?"}
Preserve --> |Yes| Skip["Skip (unless --force)"]
Preserve --> |No| Write["Write new values"]
Skip --> Review["Review skipped keys"]
Write --> Review
Review --> Warn["Print security reminders"]
Warn --> End(["Done"])
```

**Diagram sources**
- [scripts/rotate_secrets.py:89-154](file://scripts/rotate_secrets.py#L89-L154)

**Section sources**
- [scripts/rotate_secrets.py:1-285](file://scripts/rotate_secrets.py#L1-L285)

### Backup and Recovery
- Daily backup script for PostgreSQL (two databases), SQLite databases, and Redis snapshots
- Optional S3 upload and retention policy
- Verification of backup integrity and cleanup of old backups

```mermaid
flowchart TD
Start(["Run backup.sh"]) --> Check["Check prerequisites"]
Check --> DumpPG["Dump PostgreSQL databases (gzipped)"]
DumpPG --> CopySQLite["Copy SQLite databases"]
CopySQLite --> SaveRedis["BGSAVE Redis and copy dump.rdb"]
SaveRedis --> Verify["Verify backups (gzip integrity)"]
Verify --> Cleanup["Remove backups older than retention_days"]
Cleanup --> S3{"S3 bucket configured?"}
S3 --> |Yes| Upload["Upload to S3"]
S3 --> |No| End(["Complete"])
Upload --> End
```

**Diagram sources**
- [scripts/backup.sh:52-139](file://scripts/backup.sh#L52-L139)

**Section sources**
- [scripts/backup.sh:1-139](file://scripts/backup.sh#L1-L139)

### Production Deployment Procedures
- Local production stack via Docker Compose with dedicated profiles for SSL and monitoring
- Optional external deployment using Railway with automated tests and domain verification
- Health checks and readiness validation before traffic switching

```mermaid
sequenceDiagram
participant O as "Operator"
participant RC as "Railway CLI"
participant RT as "Railway Platform"
participant SVC as "Absolute Services"
O->>RC : railway login
O->>RC : railway up
RC->>RT : Deploy latest commit
RT-->>O : Deployment URL
O->>SVC : curl /health (post-deploy)
```

**Diagram sources**
- [deploy.sh:35-65](file://deploy.sh#L35-L65)

**Section sources**
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [deploy.sh:1-74](file://deploy.sh#L1-L74)

## Dependency Analysis
- Application configuration depends on environment variables validated at startup
- Database and Redis clients depend on environment variables for connection parameters
- Nginx depends on mounted certificate files and upstream service endpoints
- Monitoring depends on service endpoints exposing metrics and health

```mermaid
graph LR
ENV["Environment Variables"] --> CFG["Settings"]
ENV --> DB["Database Engine"]
ENV --> RDS["Redis Client"]
ENV --> NG["Nginx Config"]
ENV --> MON["Prometheus Config"]
CFG --> APP["API Gateway"]
DB --> APP
RDS --> APP
NG --> APP
MON --> APP
```

**Diagram sources**
- [config/settings.py:12-76](file://config/settings.py#L12-L76)
- [config/validate_env.py:30-74](file://config/validate_env.py#L30-L74)
- [api/db/database.py:58-133](file://api/db/database.py#L58-L133)
- [api/db/redis_cache.py:24-42](file://api/db/redis_cache.py#L24-L42)
- [nginx/nginx.conf:88-264](file://nginx/nginx.conf#L88-L264)
- [monitoring/prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

**Section sources**
- [config/settings.py:12-76](file://config/settings.py#L12-L76)
- [config/validate_env.py:30-113](file://config/validate_env.py#L30-L113)
- [api/db/database.py:58-133](file://api/db/database.py#L58-L133)
- [api/db/redis_cache.py:24-42](file://api/db/redis_cache.py#L24-L42)
- [nginx/nginx.conf:88-264](file://nginx/nginx.conf#L88-L264)
- [monitoring/prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

## Performance Considerations
- Containerization
  - gunicorn preload shares WASM engine across workers to reduce memory footprint
  - Health checks ensure readiness and liveness
- Database
  - Connection pool sizing and pre-ping to handle high concurrency
  - Async drivers for improved throughput
- Redis
  - Connection pooling and atomic operations for rate limiting
  - TTL-based caching to minimize database load
- Nginx
  - Keepalive upstreams, gzip compression, and optimized timeouts
  - Rate limiting zones tailored to API, auth, and public endpoints
- Monitoring
  - Dedicated metrics for latency, error rates, and engine performance

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Environment validation failures
  - Ensure required environment variables are set and formatted correctly
  - Use the validation utility to detect missing or weakly configured values
- Database connectivity
  - Verify PostgreSQL credentials and network reachability
  - Confirm pool settings and timeouts under load
- Redis unavailability
  - Check Redis connection parameters and password
  - Monitor fallback behavior and degraded mode
- Nginx SSL and routing
  - Confirm certificate paths and file permissions
  - Validate upstream endpoints and health checks
- Monitoring gaps
  - Verify Prometheus targets and scrape intervals
  - Check Alertmanager routes and contact points

**Section sources**
- [config/validate_env.py:30-113](file://config/validate_env.py#L30-L113)
- [api/db/database.py:257-271](file://api/db/database.py#L257-L271)
- [api/db/redis_cache.py:72-110](file://api/db/redis_cache.py#L72-L110)
- [nginx/nginx.conf:93-113](file://nginx/nginx.conf#L93-L113)
- [monitoring/prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

## Conclusion
A.B.S.O.L.U.T.E. provides a robust, production-ready deployment and operations framework. The combination of multi-stage containerization, hardened runtime configuration, scalable database and cache layers, Nginx reverse proxy with SSL, and comprehensive monitoring ensures reliable operation at scale. Adhering to the operational procedures outlined here will maintain security, performance, and resilience in production environments.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Capacity Planning and Scaling Checklist
- Horizontal scaling
  - Add API Gateway instances behind Nginx upstream
  - Scale Redis and PostgreSQL as needed
- Performance tuning
  - Adjust database pool sizes and timeouts
  - Tune Nginx keepalive and gzip settings
  - Optimize Redis connection pool and TTL policies
- Disaster recovery
  - Automate backups and verify restoration
  - Plan failover for Redis and PostgreSQL
  - Maintain offsite encrypted backups

[No sources needed since this section provides general guidance]