# Infrastructure Setup

<cite>
**Referenced Files in This Document**
- [nginx.conf](file://nginx/nginx.conf)
- [docker-compose.yml](file://docker-compose.yml)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [setup_ssl.sh](file://scripts/setup_ssl.sh)
- [prometheus.yml](file://monitoring/prometheus.yml)
- [prometheus.yaml](file://monitoring/grafana/datasources/prometheus.yaml)
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [alertmanager.yml](file://monitoring/alertmanager.yml)
- [absolute_overview.json](file://monitoring/grafana/dashboards/absolute_overview.json)
- [backup.sh](file://scripts/backup.sh)
- [settings.py](file://config/settings.py)
- [connection_pool.py](file://core/connection_pool.py)
- [redis_cache.py](file://core/redis_cache.py)
- [api_redis_cache.py](file://api/db/redis_cache.py)
- [Dockerfile.prod](file://Dockerfile.prod)
- [deploy.sh](file://deploy.sh)
- [prometheus_metrics.py](file://api/routes/prometheus_metrics.py)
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
This document provides comprehensive infrastructure setup guidance for deploying the A.B.S.O.L.U.T.E. platform in production. It covers Nginx reverse proxy configuration (SSL termination, load balancing, static file serving, upstream routing), database infrastructure (PostgreSQL, PgBouncer, replication, and backup), caching (Redis), network infrastructure (firewall, security groups, DNS, SSL), monitoring (Prometheus, Grafana, Alertmanager), capacity planning, scaling strategies, and troubleshooting procedures.

## Project Structure
The platform uses Docker Compose for orchestration. The production stack includes:
- Nginx reverse proxy with SSL termination and routing
- API gateway (FastAPI) behind Gunicorn with Uvicorn workers
- License server (FastAPI)
- PostgreSQL with multiple databases and PgBouncer connection pooling
- Redis cache
- Monitoring stack (Prometheus, Alertmanager, Grafana)

```mermaid
graph TB
subgraph "External Clients"
Users["Browser / SDK Clients"]
end
subgraph "Edge"
Nginx["Nginx (Reverse Proxy)<br/>SSL Termination<br/>Routing to api-gateway/web"]
end
subgraph "Application"
APIGW["API Gateway (FastAPI)<br/>Gunicorn + UvicornWorkers"]
License["License Server (FastAPI)"]
Web["Next.js Frontend"]
end
subgraph "Data"
Postgres["PostgreSQL<br/>absolute_production + absolute_licenses"]
PgBouncer["PgBouncer (Connection Pooler)"]
Redis["Redis Cache"]
end
subgraph "Monitoring"
Prom["Prometheus"]
AM["Alertmanager"]
Graf["Grafana"]
end
Users --> Nginx
Nginx --> APIGW
Nginx --> Web
APIGW --> PgBouncer
License --> Postgres
APIGW --> Redis
APIGW --> Postgres
APIGW --> License
Prom --> APIGW
Prom --> License
Prom --> Redis
AM --> Prom
Graf --> Prom
```

**Diagram sources**
- [docker-compose.prod.yml:281-337](file://docker-compose.prod.yml#L281-L337)
- [nginx.conf:88-264](file://nginx/nginx.conf#L88-L264)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

**Section sources**
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [nginx.conf:1-264](file://nginx/nginx.conf#L1-L264)

## Core Components
- Nginx reverse proxy: Handles SSL termination, HTTP/HTTPS redirect, rate limiting, upstream routing, static asset caching, and security headers.
- API gateway: FastAPI application served by Gunicorn with Uvicorn workers, exposing metrics at /metrics.
- License server: Dedicated FastAPI service for license validation and registry.
- PostgreSQL: Multi-database setup with dedicated production and license databases; managed via PgBouncer.
- Redis: In-memory cache with persistence and connection pooling for rate limiting, JWT revocation, and sessions.
- Monitoring: Prometheus scraping API and Redis, Alertmanager for notifications, Grafana dashboards.

**Section sources**
- [nginx.conf:19-264](file://nginx/nginx.conf#L19-L264)
- [docker-compose.prod.yml:9-120](file://docker-compose.prod.yml#L9-L120)
- [docker-compose.prod.yml:121-187](file://docker-compose.prod.yml#L121-L187)
- [docker-compose.prod.yml:188-337](file://docker-compose.prod.yml#L188-L337)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

## Architecture Overview
The production architecture separates concerns across services and enforces security and scalability through:
- Edge routing and SSL termination via Nginx
- Application isolation with dedicated services (API gateway, license server)
- Database pooling and separation of concerns (production vs. license DBs)
- Caching for rate limiting and session management
- Observability with Prometheus, Alertmanager, and Grafana

```mermaid
sequenceDiagram
participant C as "Client"
participant N as "Nginx"
participant A as "API Gateway"
participant L as "License Server"
participant R as "Redis"
participant P as "PostgreSQL"
participant PB as "PgBouncer"
C->>N : HTTPS request
N->>N : SSL termination, rate limiting, security headers
N->>A : Proxy to api-gateway
A->>R : Redis cache (rate limiting, JWT revocation)
A->>PB : Database connection via PgBouncer
PB->>P : SQL queries
A-->>C : Response
C->>N : /ws (WebSocket)
N->>A : Proxy upgrade
A-->>C : WebSocket stream
C->>N : /metrics (internal)
N->>A : Proxy to /metrics
A-->>N : Prometheus metrics
```

**Diagram sources**
- [nginx.conf:121-245](file://nginx/nginx.conf#L121-L245)
- [docker-compose.prod.yml:9-71](file://docker-compose.prod.yml#L9-L71)
- [prometheus.yml:27-44](file://monitoring/prometheus.yml#L27-L44)

## Detailed Component Analysis

### Nginx Reverse Proxy Configuration
Key capabilities:
- SSL termination with modern ciphers and OCSP stapling
- HTTP to HTTPS redirect and ACME challenge support
- Rate limiting per zone (API, auth, public)
- Upstream routing to api-gateway and Next.js frontend
- Static asset caching and security headers
- Internal-only endpoints for metrics, docs, and health

Operational guidance:
- Replace placeholders in configuration with your domain before deployment.
- Mount SSL certificates and ensure permissions are correct.
- Configure firewall to allow inbound 80/443; restrict Prometheus/Grafana to internal networks.
- Use the provided script to automate certificate issuance and renewal.

**Section sources**
- [nginx.conf:19-264](file://nginx/nginx.conf#L19-L264)
- [setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)

### Database Infrastructure (PostgreSQL + PgBouncer)
- PostgreSQL runs with two databases: production and license.
- PgBouncer provides connection pooling with configurable pool sizes and timeouts.
- Container health checks and resource limits are defined in Compose.
- Development stack also routes through PgBouncer for connection pooling.

Operational guidance:
- Use strong passwords and restrict network exposure (localhost-only ports in production).
- Plan replication and backups separately from this Compose stack.
- Monitor PgBouncer logs for connection spikes and pool exhaustion.

**Section sources**
- [docker-compose.prod.yml:121-157](file://docker-compose.prod.yml#L121-L157)
- [docker-compose.yml:105-142](file://docker-compose.yml#L105-L142)

### Caching Infrastructure (Redis)
- Redis is configured with persistence (AOF) and password protection.
- Connection pooling and TTL-based caching are used across services.
- Fallback to in-memory cache is supported when Redis is unavailable.
- Async Redis client is used in the API for rate limiting and license caching.

Operational guidance:
- Set a strong password and restrict network access to internal services.
- Tune maxmemory and policy based on workload (LRU recommended).
- Monitor memory usage and keyspace hit rates via Prometheus metrics.

**Section sources**
- [docker-compose.prod.yml:158-187](file://docker-compose.prod.yml#L158-L187)
- [api_redis_cache.py:50-331](file://api/db/redis_cache.py#L50-L331)
- [redis_cache.py:20-356](file://core/redis_cache.py#L20-L356)

### Network Infrastructure
- Firewall rules:
  - Allow inbound 80/443 to Nginx.
  - Restrict Prometheus (9090), Alertmanager (9093), and Grafana (3001) to internal networks.
  - Allow PostgreSQL (5432) and Redis (6379) only to internal services.
- DNS:
  - Point your domain to the Nginx server IP.
  - Ensure wildcard records for www subdomain if used.
- SSL certificate management:
  - Use the provided script to request and renew certificates via Let’s Encrypt.
  - Automate renewal with cron.

**Section sources**
- [nginx.conf:74-86](file://nginx/nginx.conf#L74-L86)
- [nginx.conf:180-189](file://nginx/nginx.conf#L180-L189)
- [setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)

### Monitoring Infrastructure (Prometheus, Grafana, Alertmanager)
- Prometheus scrapes API gateway, license server, and Redis.
- Alertmanager routes critical and security alerts to Telegram with grouping and inhibition.
- Grafana dashboards visualize request rates, error rates, engine performance, and license validations.

Operational guidance:
- Ensure internal-only exposure of Prometheus and Grafana.
- Configure Telegram credentials via environment variables.
- Review alert rules and adjust thresholds for your environment.

**Section sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:11-75](file://monitoring/alertmanager.yml#L11-L75)
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [absolute_overview.json:1-418](file://monitoring/grafana/dashboards/absolute_overview.json#L1-L418)

### Capacity Planning and Scaling Strategies
- Horizontal scaling:
  - Scale API gateway workers behind Nginx; ensure PgBouncer pool sizing supports concurrency.
  - Redis can be clustered externally if needed; current setup uses a single instance.
- Resource allocation:
  - CPU/memory limits are defined in Compose; adjust based on observed utilization.
  - WASM engine initialization is preloaded in Gunicorn workers to reduce memory overhead.
- Database scaling:
  - Use PgBouncer to manage connection bursts.
  - Consider read replicas and logical replication for reporting workloads.
- Caching:
  - Increase Redis maxmemory and tune eviction policy for higher throughput.
- Observability:
  - Add more granular metrics and dashboards for autoscaling signals.

**Section sources**
- [Dockerfile.prod:75-88](file://Dockerfile.prod#L75-L88)
- [docker-compose.prod.yml:52-70](file://docker-compose.prod.yml#L52-L70)
- [docker-compose.prod.yml:172-187](file://docker-compose.prod.yml#L172-L187)

### Backup Procedures
- Daily backups include:
  - PostgreSQL databases (absolute_production, absolute_licenses)
  - SQLite databases under the data directory
  - Redis BGSAVE snapshot
- Retention defaults to 30 days; optional offsite S3 upload supported.
- Schedule a daily cron job to execute the script.

**Section sources**
- [backup.sh:1-139](file://scripts/backup.sh#L1-L139)

## Dependency Analysis
The following diagram shows service dependencies and data flows:

```mermaid
graph LR
N["Nginx"] --> GW["API Gateway"]
N --> WEB["Next.js Frontend"]
GW --> PB["PgBouncer"]
PB --> PG["PostgreSQL"]
GW --> RD["Redis"]
GW --> LS["License Server"]
LS --> PG
PM["Prometheus"] --> GW
PM --> LS
PM --> RD
AM["Alertmanager"] --> PM
GF["Grafana"] --> PM
```

**Diagram sources**
- [docker-compose.prod.yml:9-187](file://docker-compose.prod.yml#L9-L187)
- [nginx.conf:121-245](file://nginx/nginx.conf#L121-L245)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

**Section sources**
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)
- [nginx.conf:19-264](file://nginx/nginx.conf#L19-L264)

## Performance Considerations
- Nginx:
  - Keepalive upstream connections and tuned gzip compression for static assets.
  - Use rate limiting zones appropriate to your traffic patterns.
- API Gateway:
  - Gunicorn with Uvicorn workers and preload reduces WASM engine initialization overhead.
  - Expose /metrics for Prometheus scraping.
- Database:
  - PgBouncer default pool size and reserve pool should match expected concurrency.
  - Tune PostgreSQL max connections and autogrowth settings.
- Redis:
  - Connection pool size and socket timeouts should align with worker count.
  - Use AOF with periodic fsync for durability; consider RDB snapshots for faster restarts.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- SSL/TLS problems:
  - Verify certificate paths and permissions; use the provided script to renew.
  - Check stapling and cipher suite compatibility.
- Rate limiting:
  - Review Nginx rate limit zones and consider adjusting burst thresholds.
- Database connectivity:
  - Confirm PgBouncer pool exhaustion; increase pool size or reduce connection lifetime.
- Redis unavailability:
  - Fallback to in-memory cache is enabled; monitor health and restore Redis promptly.
- Monitoring gaps:
  - Ensure Prometheus can reach /metrics endpoints and internal-only endpoints are permitted.
  - Validate Alertmanager Telegram credentials and chat ID.

**Section sources**
- [nginx.conf:57-61](file://nginx/nginx.conf#L57-L61)
- [docker-compose.prod.yml:191-251](file://docker-compose.prod.yml#L191-L251)
- [alertmanager.yml:4-75](file://monitoring/alertmanager.yml#L4-L75)

## Conclusion
The A.B.S.O.L.U.T.E. production stack is containerized and monitored with clear separation of concerns. By following the Nginx configuration, database pooling, Redis setup, network hardening, and monitoring recommendations, you can achieve a secure, scalable, and observable deployment. Regular backups, capacity planning, and incident response procedures will further strengthen operational readiness.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Appendix A: SSL Certificate Management Workflow
```mermaid
flowchart TD
Start(["Start"]) --> Patch["Patch nginx.conf domain placeholder"]
Patch --> HTTP["Start Nginx in HTTP-only mode"]
HTTP --> Request["Request certificate via ACME"]
Request --> Copy["Copy certificates to nginx/certs"]
Copy --> Reload["Reload Nginx with SSL"]
Reload --> End(["Complete"])
```

**Diagram sources**
- [setup_ssl.sh:40-80](file://scripts/setup_ssl.sh#L40-L80)

**Section sources**
- [setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)

### Appendix B: Monitoring Dashboard Highlights
- System Overview dashboard includes request rate, error rate, active compute jobs, engine ops/sec, latency quantiles, RLS violations, license validations, and auth attempts.

**Section sources**
- [absolute_overview.json:1-418](file://monitoring/grafana/dashboards/absolute_overview.json#L1-L418)

### Appendix C: Deployment Script Notes
- The deployment script validates tests, authenticates with Railway, deploys the project, and verifies health.

**Section sources**
- [deploy.sh:1-74](file://deploy.sh#L1-L74)