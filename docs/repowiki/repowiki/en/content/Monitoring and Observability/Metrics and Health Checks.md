# Metrics and Health Checks

<cite>
**Referenced Files in This Document**
- [prometheus.yml](file://monitoring/prometheus.yml)
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [alertmanager.yml](file://monitoring/alertmanager.yml)
- [prometheus.yaml](file://monitoring/grafana/datasources/prometheus.yaml)
- [dashboards.yaml](file://monitoring/grafana/dashboards/dashboards.yaml)
- [prometheus_metrics.py](file://api/routes/prometheus_metrics.py)
- [telemetry.py](file://api/routes/telemetry.py)
- [main.py](file://license_server/main.py)
- [redis_cache.py](file://core/redis_cache.py)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [monitor.py](file://kernel/monitor.py)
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
This document describes A.B.S.O.L.U.T.E.’s metrics and health check systems. It covers Prometheus configuration with four scraping jobs (API Gateway, License Server, Redis cache, and Prometheus itself), metric collection intervals, external labels, and service categorization. It also documents health check endpoints, readiness/liveness semantics, telemetry endpoints for SDK heartbeat and machine-to-machine reporting, practical query examples, performance monitoring patterns, and system health verification procedures. Guidance is included on metric naming conventions, label management, data retention, and extending metric collection with custom performance indicators.

## Project Structure
Monitoring and observability in this project is implemented across:
- Prometheus configuration and alerting rules
- Grafana provisioning and datasource configuration
- Application-level metrics exposure via FastAPI middleware and endpoints
- Health endpoints in API Gateway and License Server
- Telemetry endpoints for SDK heartbeat and reporting
- Redis cache health and fallback behavior
- Docker Compose profiles enabling monitoring stack and retention policy

```mermaid
graph TB
subgraph "Monitoring Stack"
P["Prometheus<br/>/etc/prometheus/prometheus.yml"]
AM["Alertmanager<br/>/etc/alertmanager/alertmanager.yml"]
G["Grafana<br/>Dashboards & Datasource"]
end
subgraph "Services"
GW["API Gateway<br/>/metrics, /health"]
LS["License Server<br/>/health"]
RD["Redis<br/>health via cache manager"]
end
subgraph "Telemetry"
SDKHB["SDK Heartbeat<br/>/api/v1/sdk/heartbeat"]
SDKRP["SDK Report<br/>/api/v1/sdk/report"]
SDKER["SDK Error<br/>/api/v1/sdk/error"]
end
GW --- P
LS --- P
RD --- P
P --- AM
G --- P
SDKHB --> GW
SDKRP --> GW
SDKER --> GW
```

**Diagram sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:16-43](file://monitoring/alertmanager.yml#L16-L43)
- [prometheus.yaml:4-14](file://monitoring/grafana/datasources/prometheus.yaml#L4-L14)
- [docker-compose.prod.yml:65-119](file://docker-compose.prod.yml#L65-L119)
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

**Section sources**
- [prometheus.yml:6-59](file://monitoring/prometheus.yml#L6-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [prometheus.yaml:1-14](file://monitoring/grafana/datasources/prometheus.yaml#L1-L14)
- [dashboards.yaml:1-13](file://monitoring/grafana/dashboards/dashboards.yaml#L1-L13)
- [docker-compose.prod.yml:188-279](file://docker-compose.prod.yml#L188-L279)

## Core Components
- Prometheus configuration defines four scrape jobs, global intervals, external labels, and self-monitoring.
- Alerting rules define severity-based alerts for API availability, error rates, latency, engine performance, license/security anomalies, and infrastructure health.
- Grafana datasource and dashboard provisioning integrate visualization.
- API Gateway exposes a Prometheus metrics endpoint and a health endpoint.
- License Server exposes a health endpoint and integrates Redis and database health.
- Telemetry endpoints support SDK heartbeat, batch computation reporting, and error reporting.
- Redis cache manager provides health checks and graceful fallback behavior.
- Docker Compose sets up monitoring stack with retention and healthchecks.

**Section sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:13-253](file://monitoring/alert_rules.yml#L13-L253)
- [prometheus.yaml:4-14](file://monitoring/grafana/datasources/prometheus.yaml#L4-L14)
- [dashboards.yaml:3-12](file://monitoring/grafana/dashboards/dashboards.yaml#L3-L12)
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [main.py:231-252](file://license_server/main.py#L231-L252)
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)
- [redis_cache.py:292-323](file://core/redis_cache.py#L292-L323)
- [docker-compose.prod.yml:191-215](file://docker-compose.prod.yml#L191-L215)

## Architecture Overview
The monitoring architecture comprises:
- Scrape targets: API Gateway, License Server, Redis, and Prometheus self-scrape.
- Metrics pipeline: application metrics, Prometheus scraping, alerting, and visualization.
- Health endpoints: readiness-style checks for database connectivity and subsystems.
- Telemetry ingestion: SDK endpoints for heartbeat, reporting, and error diagnostics.

```mermaid
sequenceDiagram
participant Prom as "Prometheus"
participant GW as "API Gateway"
participant LS as "License Server"
participant RD as "Redis"
Prom->>GW : GET /metrics
Prom->>LS : GET /metrics
Prom->>RD : GET /metrics (via exporter or direct)
Prom->>Prom : Self-scrape (job "prometheus")
Note over Prom,GW : Scrape intervals and external labels configured
```

**Diagram sources**
- [prometheus.yml:27-59](file://monitoring/prometheus.yml#L27-L59)
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [main.py:231-252](file://license_server/main.py#L231-L252)

## Detailed Component Analysis

### Prometheus Configuration and Scraping Jobs
- Global scrape and evaluation intervals, scrape timeout, and external labels (project, env).
- Four scrape jobs:
  - API Gateway: metrics path, custom scrape interval, service/component labels.
  - License Server: metrics path, scrape interval, service/component labels.
  - Redis: scrape interval, service/component labels.
  - Prometheus self-monitoring: scrape targets localhost:9090.
- Grafana datasource configured to POST queries and defaults to 15s time interval.
- Alerting rules grouped by domain (API availability, engine performance, license/security, infrastructure), with severity and service labels.

Practical implications:
- External labels enable cross-environment filtering and service categorization.
- Different scrape intervals balance cardinality vs. freshness (e.g., API Gateway 10s, License Server 30s, Redis 30s).
- Self-monitoring ensures Prometheus health visibility.

**Section sources**
- [prometheus.yml:6-59](file://monitoring/prometheus.yml#L6-L59)
- [prometheus.yaml:4-14](file://monitoring/grafana/datasources/prometheus.yaml#L4-L14)
- [alert_rules.yml:13-253](file://monitoring/alert_rules.yml#L13-L253)

### Health Check Endpoints
- API Gateway:
  - GET /health performs a database connectivity check and returns status, version, database state, and subsystem statuses.
  - Docker Compose healthcheck runs curl against /health.
- License Server:
  - GET /health verifies database connectivity and reports threat detection and rate limiting subsystems.
  - Docker Compose healthcheck runs curl against /health.

Operational guidance:
- Use /health for readiness-style checks (database OK, subsystems active).
- Combine with Docker healthchecks for container orchestration.

**Section sources**
- [main.py:231-252](file://license_server/main.py#L231-L252)
- [docker-compose.prod.yml:65-69](file://docker-compose.prod.yml#L65-L69)
- [docker-compose.prod.yml:114-119](file://docker-compose.prod.yml#L114-L119)

### Telemetry Endpoints for SDK
- POST /api/v1/sdk/heartbeat: Validates license via X-License-Key, checks expiry, logs heartbeat, and indicates update availability.
- POST /api/v1/sdk/report: Accepts batch computation events (up to 1000), writes usage logs, and records telemetry.
- POST /api/v1/sdk/error: Logs client-side errors for diagnostics.
- GET /api/v1/sdk/version: Public endpoint returning latest SDK version.

Security and authentication:
- No JWT required; authentication via X-License-Key header only.
- License validation ensures only active licenses can submit telemetry.

Operational guidance:
- Use heartbeat to detect license status and enforce version upgrades.
- Use report to populate client dashboards with engine usage and qubit distribution.
- Use error to triage field issues and correlate with engine performance.

**Section sources**
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

### Application Metrics Exposure
- Prometheus metrics endpoint at /metrics returns collected metrics.
- FastAPI middleware automatically tracks:
  - HTTP requests total by method/endpoint/status
  - HTTP request duration histogram by method/endpoint
  - Requests in progress gauge by method/endpoint
  - Error counters for server errors
- Additional metrics include authentication attempts, engine computations, license validations, rate limit violations, subscription events, revenue, WebSocket connections, cache hit rates, and database/query durations.

Metric categories and labels:
- HTTP: method, endpoint, status
- Engine: engine_type, status
- License: result
- Cache: cache_type
- Database: operation
- RLS: table, violation_type
- Web platform: endpoint, method, status, page_path

**Section sources**
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [prometheus_metrics.py:218-291](file://api/routes/prometheus_metrics.py#L218-L291)
- [prometheus_metrics.py:324-395](file://api/routes/prometheus_metrics.py#L324-L395)

### Redis Cache Health and Fallback
- RedisCacheManager provides health_check() returning healthy/degraded status, mode, and key metrics.
- Graceful fallback to in-memory cache when Redis is unavailable.
- Health status includes connected clients, memory usage, uptime, and key counts when Redis is reachable.

Operational guidance:
- Monitor Redis health via cache health checks.
- Expect degraded mode with in-memory fallback if Redis fails; cache operations continue but are not shared across workers.

**Section sources**
- [redis_cache.py:292-323](file://core/redis_cache.py#L292-L323)

### Kernel Performance Monitoring
- KernelMonitor tracks computation totals, execution times, throughput, error rates, engine utilization, and latency percentiles.
- Provides performance checkpoints and recent error summaries.

Operational guidance:
- Use kernel stats for operational dashboards and anomaly detection.
- Correlate kernel metrics with engine metrics exposed by the API.

**Section sources**
- [monitor.py:18-223](file://kernel/monitor.py#L18-L223)

## Dependency Analysis
Key dependencies and relationships:
- Prometheus scrapes API Gateway (/metrics), License Server (/metrics), Redis, and itself.
- Alertmanager consumes alerts from Prometheus and routes them by severity/service.
- Grafana reads metrics from Prometheus datasource.
- API Gateway health depends on database connectivity; License Server health depends on database and Redis/rate limiter/threat detection initialization.
- Telemetry endpoints depend on license validation and optional usage logging.

```mermaid
graph LR
P["Prometheus"] --> GW["API Gateway /metrics"]
P --> LS["License Server /metrics"]
P --> RD["Redis"]
P --> P
GW --> PM["Prometheus Metrics"]
LS --> PM
RD --> PM
P --> AR["Alert Rules"]
AR --> AM["Alertmanager"]
G["Grafana"] --> P
SDKHB["/api/v1/sdk/heartbeat"] --> GW
SDKRP["/api/v1/sdk/report"] --> GW
SDKER["/api/v1/sdk/error"] --> GW
```

**Diagram sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [prometheus.yaml:4-14](file://monitoring/grafana/datasources/prometheus.yaml#L4-L14)
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

**Section sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [prometheus.yaml:4-14](file://monitoring/grafana/datasources/prometheus.yaml#L4-L14)
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

## Performance Considerations
- Scraping cadence:
  - API Gateway: 10s for higher resolution of HTTP metrics.
  - License Server: 30s to reduce overhead given lower traffic.
  - Redis: 30s for periodic cache and infrastructure insights.
- External labels:
  - project and env enable cross-service filtering and environment segmentation.
- Retention:
  - Prometheus TSDB retention configured to 30 days in Compose.
- Histogram buckets:
  - HTTP and engine histograms use fine-grained buckets to capture tail latencies effectively.
- In-memory fallback:
  - Redis cache fallback prevents outages but loses cross-worker sharing; monitor health closely.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Prometheus cannot scrape a target:
  - Verify scrape job configuration and target reachability.
  - Check external labels and service/component labels for filtering.
- High error rate or latency:
  - Inspect API availability and error rate rules; review P99 latency thresholds.
- License server down or license validation spikes:
  - Review license server health endpoint and Redis connectivity.
  - Investigate invalid license validation spikes and rate limit violations.
- Infrastructure issues:
  - Watch disk space and memory pressure alerts; check SSL certificate expiry.
- Telemetry ingestion:
  - Ensure X-License-Key is present and license is active.
  - Validate batch sizes and error logs for reporting failures.
- Redis health:
  - Use cache health_check() to confirm mode and status; expect degraded mode if Redis is down.

**Section sources**
- [alert_rules.yml:17-51](file://monitoring/alert_rules.yml#L17-L51)
- [alert_rules.yml:110-161](file://monitoring/alert_rules.yml#L110-L161)
- [alert_rules.yml:166-253](file://monitoring/alert_rules.yml#L166-L253)
- [main.py:231-252](file://license_server/main.py#L231-L252)
- [redis_cache.py:292-323](file://core/redis_cache.py#L292-L323)
- [telemetry.py:185-193](file://api/routes/telemetry.py#L185-L193)

## Conclusion
A.B.S.O.L.U.T.E. employs a robust, layered observability stack: Prometheus for metrics and alerting, Grafana for visualization, health endpoints for readiness checks, and dedicated telemetry endpoints for SDK-driven reporting. The configuration balances freshness and overhead with targeted scrape intervals, external labels for categorization, and comprehensive alert rules. Redis cache health and fallback behavior ensure resilience, while kernel monitoring complements application metrics for end-to-end performance insight.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Practical Metric Queries and Monitoring Patterns
- API availability:
  - up{job="absolute-api"} == 0
  - http_requests_total status 5xx rate over 5 minutes
- Latency:
  - histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))
- Engine performance:
  - sum(engine_ops_per_second{engine_type=~"wasm.*"}) < threshold
  - sum(rate(engine_computations_total{status="failure"}[10m])) / sum(rate(engine_computations_total[10m])) > threshold
- License and security:
  - up{job="absolute-license"} == 0
  - rate(license_validations_total{result="invalid"}[5m]) > threshold
  - rate(rate_limit_violations_total[5m]) > threshold
- Infrastructure:
  - up{job="redis"} == 0
  - sum(http_requests_in_progress) > threshold
  - node_filesystem_* and node_memory_* ratios for low disk/memory

[No sources needed since this section provides general guidance]

### Metric Naming Conventions and Label Management
- Namespaces:
  - http_*, errors_total, auth_*, engine_*, license_*, rate_limit_*, subscription_*, revenue_*, active_websocket_connections, cache_hit_rate, database_query_duration, sqlite_*, job_status_transitions, web_platform_*.
- Labels:
  - method, endpoint, status, error_type, result, engine_type, status, tier, plan, billing_cycle, cache_type, operation, table, violation_type, user_id, from_status, to_status, tenant_id, page_path.
- Recommendations:
  - Keep labels selective to avoid high cardinality.
  - Use external labels (project, env) for environment segmentation.
  - Prefer monotonic counters for totals; histograms for latency distributions.

**Section sources**
- [prometheus_metrics.py:34-190](file://api/routes/prometheus_metrics.py#L34-L190)
- [prometheus_metrics.py:155-210](file://api/routes/prometheus_metrics.py#L155-L210)

### Data Retention Policies
- Prometheus TSDB retention configured to 30 days in Compose.
- Adjust retention based on storage capacity and compliance needs.

**Section sources**
- [docker-compose.prod.yml:213-214](file://docker-compose.prod.yml#L213-L214)

### Extending Metric Collection and Adding Custom Indicators
- Add new metrics using the existing patterns:
  - Define metric objects (Counter/Histogram/Gauge) with appropriate labels.
  - Instrument application code to record values.
  - Expose metrics via the /metrics endpoint.
- Consider:
  - Business KPIs (conversion, churn).
  - Resource utilization (CPU, memory, disk).
  - Third-party integrations (external API latency, error rates).
- Best practices:
  - Use consistent naming and labeling.
  - Avoid excessive label cardinality.
  - Document metric purpose and thresholds.

**Section sources**
- [prometheus_metrics.py:33-395](file://api/routes/prometheus_metrics.py#L33-L395)