# Monitoring and Observability

<cite>
**Referenced Files in This Document**
- [prometheus.yml](file://monitoring/prometheus.yml)
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [alertmanager.yml](file://monitoring/alertmanager.yml)
- [prometheus_metrics.py](file://api/routes/prometheus_metrics.py)
- [performance_monitor.py](file://api/middleware/performance_monitor.py)
- [monitor.py](file://kernel/monitor.py)
- [gateway.py](file://api/gateway.py)
- [kernel_route.py](file://api/routes/kernel_route.py)
- [telemetry.py](file://api/routes/telemetry.py)
- [prometheus.yaml](file://monitoring/grafana/datasources/prometheus.yaml)
- [dashboards.yaml](file://monitoring/grafana/dashboards/dashboards.yaml)
- [absolute_overview.json](file://monitoring/grafana/dashboards/absolute_overview.json)
- [grafana-dashboard.json](file://web-platform/monitoring/grafana-dashboard.json)
- [docker-compose.yml](file://docker-compose.yml)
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
This document describes the monitoring and observability stack for the A.B.S.O.L.U.T.E. platform. It covers Prometheus metrics collection, Grafana dashboard configuration, Alertmanager alert routing with Telegram notifications, health checks, performance metrics tracking, telemetry endpoints for SDK heartbeat and machine-to-machine reporting, and practical guidance for tuning alerts, building dashboards, and incident response.

## Project Structure
The observability stack is composed of:
- Prometheus configuration and rule files
- Alertmanager configuration with Telegram receiver
- FastAPI application exposing Prometheus metrics and health endpoints
- Kernel-level performance monitoring
- Grafana provisioning and dashboards
- SDK telemetry endpoints for client-side reporting

```mermaid
graph TB
subgraph "Observability Stack"
prom["Prometheus<br/>monitoring/prometheus.yml"]
am["Alertmanager<br/>monitoring/alertmanager.yml"]
grafana["Grafana<br/>monitoring/grafana/*"]
end
subgraph "Application"
api["FastAPI Gateway<br/>api/gateway.py"]
metrics["Prometheus Metrics<br/>api/routes/prometheus_metrics.py"]
perfmw["Performance Middleware<br/>api/middleware/performance_monitor.py"]
kernelmon["Kernel Monitor<br/>kernel/monitor.py"]
telemetry["Telemetry Endpoints<br/>api/routes/telemetry.py"]
end
subgraph "Targets"
apigw["API Gateway Target<br/>api-gateway:8000"]
lic["License Server Target<br/>license-server:8001"]
redis["Redis Target<br/>redis:6379"]
promself["Prometheus Self-Monitoring<br/>localhost:9090"]
end
api --> metrics
api --> perfmw
api --> telemetry
kernelmon --> metrics
prom --> apigw
prom --> lic
prom --> redis
prom --> promself
am --> grafana
```

**Diagram sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:16-43](file://monitoring/alertmanager.yml#L16-L43)
- [gateway.py:391-456](file://api/gateway.py#L391-L456)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)
- [monitor.py:18-100](file://kernel/monitor.py#L18-L100)
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

**Section sources**
- [prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [alertmanager.yml:1-75](file://monitoring/alertmanager.yml#L1-L75)
- [prometheus_metrics.py:1-438](file://api/routes/prometheus_metrics.py#L1-L438)
- [performance_monitor.py:1-170](file://api/middleware/performance_monitor.py#L1-L170)
- [monitor.py:1-223](file://kernel/monitor.py#L1-L223)
- [gateway.py:1-593](file://api/gateway.py#L1-L593)
- [telemetry.py:1-396](file://api/routes/telemetry.py#L1-L396)

## Core Components
- Prometheus configuration defines scraping jobs for the API gateway, license server, Redis, and Prometheus itself, with global external labels and alertmanager integration.
- Alertmanager configuration routes alerts by severity and service, groups notifications, and sends Telegram messages with templated content.
- Prometheus metrics are exposed via a dedicated endpoint and collected automatically by middleware and manual recording functions.
- Kernel monitor aggregates computation statistics and can be integrated with metrics.
- Grafana dashboards and provisioning files define data source and dashboard discovery.
- Telemetry endpoints accept periodic heartbeat, batch computation reports, and error reports from SDK clients.

**Section sources**
- [prometheus.yml:6-59](file://monitoring/prometheus.yml#L6-L59)
- [alertmanager.yml:11-75](file://monitoring/alertmanager.yml#L11-L75)
- [prometheus_metrics.py:29-317](file://api/routes/prometheus_metrics.py#L29-L317)
- [monitor.py:18-146](file://kernel/monitor.py#L18-L146)
- [prometheus.yaml:1-14](file://monitoring/grafana/datasources/prometheus.yaml#L1-L14)
- [dashboards.yaml:1-13](file://monitoring/grafana/dashboards/dashboards.yaml#L1-L13)
- [absolute_overview.json:1-418](file://monitoring/grafana/dashboards/absolute_overview.json#L1-L418)
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

## Architecture Overview
The monitoring pipeline collects metrics from the API gateway and license server, scrapes Redis, and self-monitors Prometheus. Alerts are routed by severity and service, grouped, and sent to Telegram. Grafana consumes Prometheus metrics to render dashboards.

```mermaid
sequenceDiagram
participant Client as "Clients"
participant API as "API Gateway"
participant Prom as "Prometheus"
participant AM as "Alertmanager"
participant TG as "Telegram Bot"
Client->>API : "Requests"
API->>API : "Middleware records metrics"
API->>Prom : "Expose /metrics"
Prom->>Prom : "Scrape targets"
Prom->>AM : "Send alerts"
AM->>TG : "Telegram notification"
AM-->>AM : "Group, repeat, inhibit"
```

**Diagram sources**
- [gateway.py:391-456](file://api/gateway.py#L391-L456)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:16-66](file://monitoring/alertmanager.yml#L16-L66)

## Detailed Component Analysis

### Prometheus Metrics Collection
- Automatic middleware captures request counts, durations, in-progress requests, and errors.
- Manual metric recording functions track engine computations, license validations, subscriptions, rate limit violations, cache hit rates, and database query durations.
- The metrics endpoint exposes a Prometheus-compatible text format for scraping.

```mermaid
flowchart TD
Start(["Incoming Request"]) --> Inc["Increment in-progress gauge"]
Inc --> Timer["Start timer"]
Timer --> Handler["Call next handler"]
Handler --> Status{"Response status"}
Status --> |5xx| Err["Increment error counter"]
Status --> |Other| Ok["No error increment"]
Err --> Observe["Observe duration histogram"]
Ok --> Observe
Observe --> Dec["Decrement in-progress gauge"]
Dec --> End(["Return Response"])
```

**Diagram sources**
- [prometheus_metrics.py:218-291](file://api/routes/prometheus_metrics.py#L218-L291)

**Section sources**
- [prometheus_metrics.py:29-380](file://api/routes/prometheus_metrics.py#L29-L380)
- [gateway.py:391-396](file://api/gateway.py#L391-L396)

### Alertmanager Routing and Telegram Notifications
- Routes group alerts by alertname, service, and severity, with different repeat intervals.
- Critical and security alerts repeat more frequently; warnings repeat less often.
- Telegram receiver uses environment variables for bot token and chat ID, with HTML-formatted messages and resolved notifications.

```mermaid
flowchart TD
Fire["Alert Firing"] --> Route["Route by severity"]
Route --> |critical| Crit["Repeat 1h"]
Route --> |security| Sec["Repeat 1h, group_wait 10s"]
Route --> |warning| Warn["Repeat 4h"]
Crit --> Telegram["Send Telegram Message"]
Sec --> Telegram
Warn --> Telegram
Telegram --> Resolve["Send Resolved Message"]
```

**Diagram sources**
- [alertmanager.yml:16-66](file://monitoring/alertmanager.yml#L16-L66)

**Section sources**
- [alertmanager.yml:11-75](file://monitoring/alertmanager.yml#L11-L75)

### Alert Rules by Group
The alert rules are organized into four groups with 14 total rules:
- api_availability: API down, high error rate, critical error rate, high latency P99
- engine_performance: WASM engine throughput degradation, engine down, computation failure rate
- license_security: license server down, license validation spike, RLS violations, auth brute force, rate limit violations
- infrastructure: Redis down, high active requests, WebSocket drop, disk space low/critical, memory pressure, SSL certificate nearing expiry

Each rule specifies expression, duration, severity, service label, and annotations.

**Section sources**
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)

### Grafana Dashboards and Provisioning
- Datasource configuration points Grafana to Prometheus.
- Dashboard provider watches a file path for dashboard JSON files.
- Two dashboard JSON files are provided: one under monitoring and one under the web platform.

Key panels include request rate, error rate, active compute jobs, engine ops/sec, engine computation rates, RLS violations, license validations, latency quantiles, and auth attempts with rate limit violations.

**Section sources**
- [prometheus.yaml:1-14](file://monitoring/grafana/datasources/prometheus.yaml#L1-L14)
- [dashboards.yaml:1-13](file://monitoring/grafana/dashboards/dashboards.yaml#L1-L13)
- [absolute_overview.json:20-418](file://monitoring/grafana/dashboards/absolute_overview.json#L20-L418)
- [grafana-dashboard.json:20-418](file://web-platform/monitoring/grafana-dashboard.json#L20-L418)

### Health Checks and Performance Metrics Endpoints
- Health endpoint returns system status, engine and kernel initialization state, WebSocket connections, and cached kernel stats with Redis TTL caching.
- Performance metrics endpoint returns JSON with endpoint-level request counts, error rates, and latency percentiles for dashboards.

**Section sources**
- [gateway.py:398-456](file://api/gateway.py#L398-L456)
- [gateway.py:457-474](file://api/gateway.py#L457-L474)

### Kernel Performance Monitoring
- KernelMonitor tracks total computations, successful/failed counts, execution times, error rates, latency percentiles, engine utilization, and recent errors.
- Provides methods to calculate percentiles, engine utilization percentages, recent errors, and error summaries.

**Section sources**
- [monitor.py:18-223](file://kernel/monitor.py#L18-L223)

### SDK Telemetry Endpoints
- Heartbeat validates license keys, checks expiration, and detects SDK version differences.
- Report accepts batch computation events and writes usage logs asynchronously.
- Error endpoint receives client-side error reports for diagnostics.
- Version endpoint returns the latest SDK version for update detection.

Authentication relies on X-License-Key headers; JWT is not required for these endpoints.

**Section sources**
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

### Middleware Performance Metrics
- PerformanceMonitoringMiddleware measures response times, counts requests, tracks errors, and logs slow requests.
- Exposes metrics for dashboards via a separate endpoint.

**Section sources**
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)
- [gateway.py:457-474](file://api/gateway.py#L457-L474)

## Dependency Analysis
The following diagram shows how components depend on each other in the observability pipeline.

```mermaid
graph LR
A["API Gateway<br/>api/gateway.py"] --> B["Prometheus Metrics<br/>api/routes/prometheus_metrics.py"]
A --> C["Performance Middleware<br/>api/middleware/performance_monitor.py"]
A --> D["Telemetry Endpoints<br/>api/routes/telemetry.py"]
E["Kernel Monitor<br/>kernel/monitor.py"] --> B
F["Prometheus<br/>monitoring/prometheus.yml"] --> G["Targets<br/>api-gateway, license-server, redis, prometheus"]
H["Alertmanager<br/>monitoring/alertmanager.yml"] --> I["Telegram Receiver"]
J["Grafana<br/>monitoring/grafana/*"] --> K["Datasource & Dashboards"]
```

**Diagram sources**
- [gateway.py:391-456](file://api/gateway.py#L391-L456)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)
- [monitor.py:18-100](file://kernel/monitor.py#L18-L100)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:46-66](file://monitoring/alertmanager.yml#L46-L66)
- [prometheus.yaml:1-14](file://monitoring/grafana/datasources/prometheus.yaml#L1-L14)
- [dashboards.yaml:1-13](file://monitoring/grafana/dashboards/dashboards.yaml#L1-L13)

**Section sources**
- [gateway.py:250-278](file://api/gateway.py#L250-L278)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:16-66](file://monitoring/alertmanager.yml#L16-L66)

## Performance Considerations
- Use appropriate histogram buckets for latency to capture meaningful percentiles without excessive cardinality.
- Tune scrape intervals to balance freshness and overhead; shorter intervals increase load.
- Apply rate-limiting and DoS protections at the gateway to reduce noisy neighbor effects.
- Cache health responses where feasible to reduce load on dependent systems.
- Monitor engine ops/sec and computation failure rates to detect performance regressions early.
- Track cache hit rates and database query durations to identify bottlenecks.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Verify Prometheus targets are reachable and scraping; confirm job labels and metrics_path.
- Inspect Alertmanager grouping and inhibition rules to avoid suppressed or delayed notifications.
- Review Grafana dashboards for missing series or unexpected zero values.
- Use the health endpoint to confirm API readiness and kernel stats retrieval.
- For SDK telemetry issues, ensure X-License-Key is present and valid; check license server connectivity.
- Investigate slow requests via performance metrics endpoint and middleware logs.

**Section sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:68-75](file://monitoring/alertmanager.yml#L68-L75)
- [gateway.py:398-456](file://api/gateway.py#L398-L456)
- [telemetry.py:185-193](file://api/routes/telemetry.py#L185-L193)

## Conclusion
The A.B.S.O.L.U.T.E. observability stack integrates Prometheus metrics, Alertmanager routing, and Grafana dashboards with health checks and SDK telemetry. The configuration supports robust alerting with Telegram notifications, comprehensive performance monitoring, and extensible dashboarding suitable for production environments.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Practical Examples

- Dashboard configuration
  - Provisioning: [dashboards.yaml:1-13](file://monitoring/grafana/dashboards/dashboards.yaml#L1-L13)
  - Datasource: [prometheus.yaml:1-14](file://monitoring/grafana/datasources/prometheus.yaml#L1-L14)
  - Example dashboard JSON: [absolute_overview.json:1-418](file://monitoring/grafana/dashboards/absolute_overview.json#L1-L418), [grafana-dashboard.json:1-418](file://web-platform/monitoring/grafana-dashboard.json#L1-L418)

- Alert rule tuning
  - Availability: adjust thresholds for error rate and latency P99 based on SLIs.
  - Engine performance: set baseline ops/sec expectations and failure rate thresholds.
  - License/security: tune rate spikes and violation thresholds according to normal baselines.
  - Infrastructure: configure disk and memory thresholds aligned with capacity planning.

- Incident response procedure
  - Acknowledge critical and security alerts immediately; verify root cause using Grafana dashboards.
  - Use health endpoint to confirm system state and kernel stats.
  - For license or engine issues, consult telemetry endpoints and license server logs.
  - Apply mitigations (scale, restart, patch) and confirm resolution via recurring alerts and dashboards.

**Section sources**
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [gateway.py:398-456](file://api/gateway.py#L398-L456)
- [telemetry.py:207-396](file://api/routes/telemetry.py#L207-L396)

### Capacity Planning Indicators
- Engine ops/sec and computation failure rate trends
- Cache hit rate and database query latency
- Active WebSocket connections and rate limit violations
- Disk and memory utilization with thresholds for proactive scaling

**Section sources**
- [absolute_overview.json:201-416](file://monitoring/grafana/dashboards/absolute_overview.json#L201-L416)
- [grafana-dashboard.json:201-416](file://web-platform/monitoring/grafana-dashboard.json#L201-L416)

### Extending the Monitoring System
- Add new metrics via the Prometheus metrics module and expose them through the metrics endpoint.
- Define new alert rules grouped by domain (e.g., new service-specific groups).
- Integrate additional targets by updating Prometheus scrape configs.
- Extend Grafana dashboards with new panels and queries.
- For external observability platforms, export metrics via Prometheus-compatible endpoints or use exporters and relabeling.

**Section sources**
- [prometheus_metrics.py:29-380](file://api/routes/prometheus_metrics.py#L29-L380)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [absolute_overview.json:20-418](file://monitoring/grafana/dashboards/absolute_overview.json#L20-L418)