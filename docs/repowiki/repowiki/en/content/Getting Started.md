# Getting Started

> ⚠️ **Archival snapshot, 2026-04-24 — not current.** See
> `docs/repowiki/README.md` for details; use `docs/ENVIRONMENT.md` for
> up-to-date setup commands.

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [docker-compose.yml](file://docker-compose.yml)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [Dockerfile](file://Dockerfile)
- [Dockerfile.prod](file://Dockerfile.prod)
- [nginx.conf](file://nginx/nginx.conf)
- [scripts/setup_ssl.sh](file://scripts/setup_ssl.sh)
- [requirements.txt](file://requirements.txt)
- [config/settings.py](file://config/settings.py)
- [sdk-python/pyproject.toml](file://sdk-python/pyproject.toml)
- [sdk-js/package.json](file://sdk-js/package.json)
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
Welcome to A.B.S.O.L.U.T.E. — a deterministic quantum amplitude amplification platform delivering O(1) computation complexity across six industries. This guide helps you set up a local development environment using Docker, authenticate, and run your first computation in five minutes. It also includes practical examples using curl and the Python SDK, plus troubleshooting tips and service URLs.

## Project Structure
A.B.S.O.L.U.T.E. is organized into modular components:
- API Gateway (FastAPI) with middleware and route handlers
- Engines (WASM and VITA)
- Kernel orchestration and license management
- Supporting services (PostgreSQL, Redis, monitoring)
- Web dashboard (Next.js)
- Client SDKs (Python and JavaScript/TypeScript)
- Monitoring stack (Prometheus, Alertmanager, Grafana)
- Nginx reverse proxy and SSL automation

```mermaid
graph TB
subgraph "Local Dev Stack"
API["API Gateway<br/>FastAPI + uvicorn"]
WEB["Web Dashboard<br/>Next.js"]
REDIS["Redis"]
PG["PostgreSQL"]
PB["PgBouncer"]
end
subgraph "Supporting Services"
MON["Monitoring Stack<br/>Prometheus + Alertmanager + Grafana"]
NGINX["Nginx<br/>Reverse Proxy + SSL"]
end
WEB --> API
API --> REDIS
API --> PG
API --> PB
MON -. optional .-> API
NGINX -. optional .-> API
```

**Diagram sources**
- [docker-compose.yml:7-204](file://docker-compose.yml#L7-L204)
- [docker-compose.prod.yml:5-337](file://docker-compose.prod.yml#L5-L337)

**Section sources**
- [README.md:701-774](file://README.md#L701-L774)
- [docker-compose.yml:1-204](file://docker-compose.yml#L1-L204)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)

## Core Components
- API Gateway: exposes REST endpoints, security middleware, and routing to industry modules.
- Engines: Rust native (OmegaNativeEngine), WASM Log-Scalar, and Unlimited Sovereign.
- Kernel: orchestrates computations, license checks, and resource management.
- Web Platform: Next.js dashboard for compute, license, analytics, billing, and admin.
- Client SDKs: Python and JavaScript/TypeScript clients for programmatic access.
- Monitoring: Prometheus metrics, Alertmanager notifications, Grafana dashboards.
- Nginx: reverse proxy and SSL termination for production deployments.

**Section sources**
- [README.md:66-114](file://README.md#L66-L114)
- [docker-compose.yml:7-204](file://docker-compose.yml#L7-L204)
- [docker-compose.prod.yml:5-337](file://docker-compose.prod.yml#L5-L337)

## Architecture Overview
The platform uses a layered architecture with clear separation of concerns:
- Clients interact with the API Gateway via HTTPS.
- Nginx terminates SSL and forwards traffic to the API Gateway.
- API Gateway applies security middleware and routes to industry-specific endpoints.
- Engines handle computation; the kernel coordinates licensing and resource allocation.
- Supporting services (PostgreSQL, Redis) provide persistence and rate limiting.

```mermaid
graph TB
Client["Client Apps<br/>curl · Python SDK · JS SDK · VS Code"]
Nginx["Nginx<br/>SSL + rate zones"]
API["API Gateway<br/>FastAPI + gunicorn"]
Sec["Security Middleware<br/>Headers · Piracy · License · Rate Limit · CSRF · RLS · JWT"]
Router["Engine Router<br/>≤1023 qubits → Rust<br/>1024–5B → WASM Log-Scalar<br/>5B+ → Unlimited"]
Eng["Engines<br/>OmegaNativeEngine · WASM · VITA"]
DB["PostgreSQL"]
Cache["Redis"]
Client --> Nginx --> API
API --> Sec --> Router --> Eng
API --> DB
API --> Cache
```

**Diagram sources**
- [README.md:66-114](file://README.md#L66-L114)
- [docker-compose.prod.yml:9-88](file://docker-compose.prod.yml#L9-L88)
- [nginx/nginx.conf:19-264](file://nginx/nginx.conf#L19-L264)

**Section sources**
- [README.md:66-114](file://README.md#L66-L114)

## Detailed Component Analysis

### 5-Minute Quick Start
Follow these steps to get A.B.S.O.L.U.T.E. running locally and perform your first computation.

Prerequisites
- Docker 20.10+
- Docker Compose 2.0+

Step 1: Clone and generate secrets
- Clone the repository and navigate to the project root.
- Generate secrets and append them to .env:
  - JWT_SECRET_KEY
  - LICENSE_SECRET_KEY
  - REDIS_PASSWORD
  - CSRF_SECRET_KEY

Step 2: Start services
- Build and start the stack:
  - docker compose up --build

Step 3: Access services
- API: http://localhost:8000
- Web Dashboard: http://localhost:3000
- Swagger UI: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Metrics: http://localhost:8000/metrics

Step 4: Authenticate
- Use curl to log in:
  - POST /api/v1/auth/login with credentials
  - Store the returned access_token for subsequent requests

Step 5: Run your first computation
- Use curl to submit a computation request:
  - POST /api/v1/optimize with a license key and payload
  - Include Authorization: Bearer <token> and X-License-Key headers

Example outputs show success with amplitude, probability, and timing metrics.

**Section sources**
- [README.md:118-197](file://README.md#L118-L197)

### Practical Examples: curl and Python SDK
Curl examples
- Authentication:
  - POST http://localhost:8000/api/v1/auth/login with JSON body containing user_id and password
- First computation:
  - POST http://localhost:8000/api/v1/optimize with Authorization and X-License-Key headers

Python SDK example
- Install the SDK from sdk-python/
- Initialize AbsoluteClient with base_url, license_key, and jwt_token
- Call optimize with engine, qubit_count, and targets

JavaScript/TypeScript SDK example
- Install dependencies in sdk-js/
- Instantiate AbsoluteClient with baseUrl, licenseKey, and jwtToken
- Call optimize with engine, qubitCount, and targets

**Section sources**
- [README.md:391-447](file://README.md#L391-L447)
- [sdk-python/pyproject.toml:1-43](file://sdk-python/pyproject.toml#L1-L43)
- [sdk-js/package.json:1-51](file://sdk-js/package.json#L1-L51)

### Service Ports and URLs
Development stack (docker-compose.yml)
- API: http://localhost:8000
- Web Dashboard: http://localhost:3000
- Swagger UI: http://localhost:8000/docs
- Health: http://localhost:8000/health
- Metrics: http://localhost:8000/metrics

Production stack (docker-compose.prod.yml)
- API Gateway: http://localhost:8000
- License Server: http://localhost:8001
- PostgreSQL: localhost:5432
- Redis: localhost:6379
- Prometheus: http://localhost:9090
- Alertmanager: http://localhost:9093
- Grafana: http://localhost:3000 (requires GRAFANA_PASSWORD)

Nginx SSL
- HTTP: http://your-domain.com → redirects to HTTPS
- HTTPS: Terminated by Nginx; proxies to API Gateway

**Section sources**
- [README.md:140-146](file://README.md#L140-L146)
- [docker-compose.yml:12-13](file://docker-compose.yml#L12-L13)
- [docker-compose.prod.yml:14-15](file://docker-compose.prod.yml#L14-L15)
- [nginx/nginx.conf:74-86](file://nginx/nginx.conf#L74-L86)

### Environment Configuration
Critical environment variables
- JWT_SECRET_KEY: HS256 signing key for JWT
- LICENSE_SECRET_KEY: License signing key
- REDIS_PASSWORD: Redis password
- CSRF_SECRET_KEY: CSRF protection key
- DB_PASSWORD: PostgreSQL password
- ALLOWED_ORIGINS: CORS origins (e.g., https://your-domain.com)
- POLYGON_RPC_URL, POLYGON_PRIVATE_KEY, LICENSE_REGISTRY_CONTRACT: Polygon blockchain integration for license validation
- TELEGRAM_BOT_TOKEN, TELEGRAM_ALERT_CHAT_ID: Alertmanager Telegram notifications

Development defaults
- .env variables are injected via docker-compose.yml for local development
- TEST_MODE remains false to enable rate limiting and security checks

Production configuration
- Use docker-compose.prod.yml and set environment variables in .env
- Nginx requires SSL certificates; use scripts/setup_ssl.sh to provision

**Section sources**
- [README.md:679-697](file://README.md#L679-L697)
- [docker-compose.yml:14-50](file://docker-compose.yml#L14-L50)
- [docker-compose.prod.yml:16-42](file://docker-compose.prod.yml#L16-L42)
- [scripts/setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)

### Monitoring and Alerts
Health check
- curl http://localhost:8000/health

Prometheus + Grafana + Alertmanager
- Start monitoring profile:
  - docker compose -f docker-compose.prod.yml --profile monitoring up -d
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (password from GRAFANA_PASSWORD)
- Alertmanager: http://localhost:9093

Alert rules (examples)
- API availability: AbsoluteAPIDown, HighErrorRate, CriticalErrorRate, HighLatency
- Engine performance: WASMEngineDown, LowWASMThroughput, RustEngineDown
- License/security: LicenseServerDown, RLSViolationsBurst, AuthBruteForce, QuotaExceedanceBurst
- Infrastructure: RedisDown, HighMemoryUsage, HighCPUUsage

Telegram notifications
- Configure TELEGRAM_BOT_TOKEN and TELEGRAM_ALERT_CHAT_ID in .env

**Section sources**
- [README.md:450-513](file://README.md#L450-L513)
- [docker-compose.prod.yml:191-278](file://docker-compose.prod.yml#L191-L278)

## Architecture Overview

```mermaid
sequenceDiagram
participant Client as "Client App"
participant Nginx as "Nginx"
participant API as "API Gateway"
participant MW as "Security Middleware"
participant Router as "Engine Router"
participant Eng as "Engines"
Client->>Nginx : HTTPS request
Nginx->>API : Forward to API Gateway
API->>MW : Apply security headers, rate limit, CSRF, JWT, RLS
MW->>Router : Route to appropriate endpoint
Router->>Eng : Select engine (Rust/WASM/Unlimited)
Eng-->>Router : Computation result
Router-->>API : Enrich with metadata
API-->>Client : JSON response
```

**Diagram sources**
- [README.md:66-114](file://README.md#L66-L114)
- [nginx/nginx.conf:121-245](file://nginx/nginx.conf#L121-L245)
- [docker-compose.prod.yml:9-88](file://docker-compose.prod.yml#L9-L88)

## Detailed Component Analysis

### Docker-Based Development Environment
Local stack composition
- api: FastAPI app with uvicorn, environment variables, volumes, health checks
- postgres: PostgreSQL 16 with connection pooling via PgBouncer
- pgbouncer: Transaction-mode pooler with reserve pools
- redis: Redis 7 with persistence and LRU eviction
- web: Next.js dashboard with API proxy configuration

Resource limits and health checks ensure stability during development.

**Section sources**
- [docker-compose.yml:7-204](file://docker-compose.yml#L7-L204)

### Production Deployment Stack
Production services
- api-gateway: FastAPI behind gunicorn with --preload for WASM singleton sharing
- license-server: Dedicated license validation service
- postgres: PostgreSQL 15 with dual database initialization
- redis: Redis with requirepass and persistence
- monitoring: Prometheus, Alertmanager, Grafana (profile: monitoring)
- nginx: Reverse proxy with SSL termination and rate zones

Network segmentation and localhost-only exposure for sensitive ports.

**Section sources**
- [docker-compose.prod.yml:5-337](file://docker-compose.prod.yml#L5-L337)

### SSL Certificate Automation
Automated setup
- scripts/setup_ssl.sh provisions Let's Encrypt certificates for your domain
- Patches nginx/nginx.conf placeholders and reloads Nginx
- Adds automatic renewal to crontab

**Section sources**
- [scripts/setup_ssl.sh:1-88](file://scripts/setup_ssl.sh#L1-L88)
- [nginx/nginx.conf:1-264](file://nginx/nginx.conf#L1-L264)

### Client SDKs
Python SDK
- Zero required dependencies; stdlib only
- Install via sdk-python/pyproject.toml
- Provides AbsoluteClient for optimize and other endpoints

JavaScript/TypeScript SDK
- Built with tsup, tested with Jest
- Install via sdk-js/package.json
- Provides AbsoluteClient for browser and Node environments

**Section sources**
- [sdk-python/pyproject.toml:1-43](file://sdk-python/pyproject.toml#L1-L43)
- [sdk-js/package.json:1-51](file://sdk-js/package.json#L1-L51)

## Dependency Analysis

```mermaid
graph LR
A["requirements.txt"] --> B["FastAPI"]
A --> C["Uvicorn"]
A --> D["Gunicorn"]
A --> E["Pydantic"]
A --> F["WASM Runtime (wasmtime)"]
A --> G["Redis"]
A --> H["SQLAlchemy / asyncpg"]
A --> I["Stripe"]
A --> J["Prometheus client"]
```

**Diagram sources**
- [requirements.txt:5-39](file://requirements.txt#L5-L39)

**Section sources**
- [requirements.txt:1-39](file://requirements.txt#L1-L39)

## Performance Considerations
- Batch dependency: WASM has fixed overhead per call; batch requests for higher throughput.
- Multi-worker WASM optimization: gunicorn --preload loads the app in master before forking workers, sharing the WASM JIT across 4 workers.
- Resource limits: Configure CPU/memory caps in docker-compose.yml for development and docker-compose.prod.yml for production.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common setup issues
- Missing secrets in .env: Ensure JWT_SECRET_KEY, LICENSE_SECRET_KEY, REDIS_PASSWORD, CSRF_SECRET_KEY are generated and persisted.
- Database connectivity: Verify POSTGRES_MAX_CONNECTIONS and PgBouncer settings; confirm pgbouncer health on port 6432.
- Redis authentication: Ensure REDIS_PASSWORD matches the requirepass setting.
- CORS errors: Set ALLOWED_ORIGINS to include http://localhost:3000 and http://localhost:8000.
- Rate limiting: TEST_MODE=false enables rate limiting; adjust limits in Nginx or API middleware as needed.
- License validation: Without Polygon RPC configuration, license validation may fail; configure POLYGON_RPC_URL, POLYGON_PRIVATE_KEY, and LICENSE_REGISTRY_CONTRACT for production.

Health checks
- curl http://localhost:8000/health to verify API status.
- docker compose ps to check service health and logs.

**Section sources**
- [README.md:607-632](file://README.md#L607-L632)
- [docker-compose.yml:55-60](file://docker-compose.yml#L55-L60)
- [docker-compose.prod.yml:65-70](file://docker-compose.prod.yml#L65-L70)

## Conclusion
You now have the essentials to run A.B.S.O.L.U.T.E. locally, authenticate, and execute your first computation. Use the provided curl and Python SDK examples to integrate programmatically, and leverage the monitoring stack for observability. For production, adopt the docker-compose.prod.yml stack, configure SSL with scripts/setup_ssl.sh, and harden security with environment variables and middleware.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Service Ports Reference
- Development
  - API: 8000
  - Web Dashboard: 3000
  - Swagger UI: 8000/docs
  - Health: 8000/health
  - Metrics: 8000/metrics
- Production
  - API Gateway: 8000
  - License Server: 8001
  - PostgreSQL: 5432
  - Redis: 6379
  - Prometheus: 9090
  - Alertmanager: 9093
  - Grafana: 3000
  - Nginx: 80/443

**Section sources**
- [README.md:140-146](file://README.md#L140-L146)
- [docker-compose.yml:12-13](file://docker-compose.yml#L12-L13)
- [docker-compose.prod.yml:14-15](file://docker-compose.prod.yml#L14-L15)