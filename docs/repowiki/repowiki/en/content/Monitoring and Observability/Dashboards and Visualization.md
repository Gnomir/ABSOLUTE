# Dashboards and Visualization

<cite>
**Referenced Files in This Document**
- [absolute_overview.json](file://monitoring/grafana/dashboards/absolute_overview.json)
- [dashboards.yaml](file://monitoring/grafana/dashboards/dashboards.yaml)
- [prometheus.yaml](file://monitoring/grafana/datasources/prometheus.yaml)
- [prometheus.yml](file://monitoring/prometheus.yml)
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [alertmanager.yml](file://monitoring/alertmanager.yml)
- [prometheus_metrics.py](file://api/routes/prometheus_metrics.py)
- [grafana-dashboard.json](file://web-platform/monitoring/grafana-dashboard.json)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [production_dashboard.py](file://kernel/production_dashboard.py)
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
This document explains A.B.S.O.L.U.T.E.’s Grafana dashboard system and Prometheus-based monitoring. It covers the absolute overview dashboard, Prometheus datasource setup, panel categories (system health, API performance, engine utilization, license monitoring), query patterns, visualization best practices, and operational procedures for importing/exporting dashboards. It also provides guidance on performance optimization, data retention, alerting integration, and extending the visualization capabilities.

## Project Structure
The monitoring stack is composed of:
- Prometheus scraping metrics from the API gateway and license server
- Alertmanager configured for Telegram and optional email notifications
- Grafana provisioned with a dashboard provider and a Prometheus datasource
- Docker Compose profiles enabling monitoring services independently

```mermaid
graph TB
subgraph "Monitoring Stack"
PROM["Prometheus<br/>Scrape Configs"]
AM["Alertmanager<br/>Routing & Receivers"]
GRAF["Grafana<br/>Dashboards Provider"]
DS["Datasource: Prometheus"]
end
subgraph "Application Services"
API["API Gateway<br/>/metrics"]
LS["License Server<br/>/metrics"]
REDIS["Redis"]
end
API --> PROM
LS --> PROM
REDIS --> PROM
PROM --> AM
GRAF --> DS
DS --> PROM
```

**Diagram sources**
- [docker-compose.prod.yml:191-279](file://docker-compose.prod.yml#L191-L279)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:15-75](file://monitoring/alertmanager.yml#L15-L75)
- [dashboards.yaml:3-13](file://monitoring/grafana/dashboards/dashboards.yaml#L3-L13)
- [prometheus.yaml:3-14](file://monitoring/grafana/datasources/prometheus.yaml#L3-L14)

**Section sources**
- [docker-compose.prod.yml:191-279](file://docker-compose.prod.yml#L191-L279)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [dashboards.yaml:3-13](file://monitoring/grafana/dashboards/dashboards.yaml#L3-L13)
- [prometheus.yaml:3-14](file://monitoring/grafana/datasources/prometheus.yaml#L3-L14)

## Core Components
- Absolute Overview Dashboard: A single-file Grafana dashboard JSON defining panels for request rate, error rate, engine metrics, latency, and license/security events.
- Prometheus Datasource: A Grafana datasource definition pointing to the Prometheus service with a default HTTP method and scrape interval.
- Prometheus Scrape Configs: Targets for the API gateway, license server, Redis, and Prometheus itself, with project and environment labels.
- Alert Rules: Comprehensive alerting covering API availability, error rates, latency, engine performance, license/security anomalies, and infrastructure health.
- Alertmanager: Telegram-based routing with grouping, inhibition, and repeat intervals.
- Metrics Exposure: FastAPI middleware and endpoints that export Prometheus metrics for HTTP requests, engine operations, license validation, and more.

**Section sources**
- [absolute_overview.json:1-418](file://monitoring/grafana/dashboards/absolute_overview.json#L1-L418)
- [prometheus.yaml:1-14](file://monitoring/grafana/datasources/prometheus.yaml#L1-L14)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:15-75](file://monitoring/alertmanager.yml#L15-L75)
- [prometheus_metrics.py:29-438](file://api/routes/prometheus_metrics.py#L29-L438)

## Architecture Overview
The monitoring pipeline integrates application metrics, storage, alerting, and visualization:

```mermaid
sequenceDiagram
participant App as "API/License Server"
participant Prom as "Prometheus"
participant AM as "Alertmanager"
participant Graf as "Grafana"
participant DS as "Datasource : Prometheus"
App->>Prom : Expose /metrics (Counters, Gauges, Histograms)
Prom->>Prom : Scrape jobs (api-gateway, license-server, redis, prometheus)
Prom->>AM : Fire alerts based on rules
Graf->>DS : Query Prometheus for dashboard panels
DS-->>Graf : Time-series data
AM-->>AM : Group, inhibit, repeat alerts
```

**Diagram sources**
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [prometheus.yaml:3-14](file://monitoring/grafana/datasources/prometheus.yaml#L3-L14)

## Detailed Component Analysis

### Absolute Overview Dashboard
The dashboard aggregates key production signals:
- System health: request rate, error rate, active compute jobs, engine ops/sec
- API performance: request rate over time, error rate over time, latency quantiles
- Engine utilization: ops/sec by engine type, computation rate by engine type
- License monitoring: validations by result
- Security and rate limiting: RLS violations, auth attempts, rate limit violations

Panel types include stat cards and time-series charts. Panels reference a Prometheus datasource and use expressions like:
- Summed request rates and error percentages
- Engine ops/sec gauges and counters
- Latency quantiles derived from histograms
- Aggregated counters grouped by labels

Best practices reflected in the dashboard:
- Use of rate() and sum() to normalize and aggregate
- Label-based filtering for multi-dimensional metrics
- Quantile calculations for latency percentiles

**Section sources**
- [absolute_overview.json:20-418](file://monitoring/grafana/dashboards/absolute_overview.json#L20-L418)

### Prometheus Datasource Setup
- Name and UID: Prometheus
- Type: prometheus
- Access: proxy
- URL: http://prometheus:9090
- Default: true
- HTTP method: POST
- Time interval: 15s

This datasource is mounted into Grafana via provisioning and is used by all panels in the absolute overview dashboard.

**Section sources**
- [prometheus.yaml:1-14](file://monitoring/grafana/datasources/prometheus.yaml#L1-L14)

### Grafana Dashboard Provisioning
- Provider name: absolute-dashboards
- Organization: 1
- Type: file
- Update interval: 30 seconds
- Allow UI updates: true
- Path: /etc/grafana/provisioning/dashboards
- Folder structure: disabled

This enables automatic loading of dashboard JSON files from the mounted path.

**Section sources**
- [dashboards.yaml:1-13](file://monitoring/grafana/dashboards/dashboards.yaml#L1-L13)

### Prometheus Scrape Configuration
Targets:
- API Gateway: metrics_path /metrics, scrape_interval 10s
- License Server: metrics_path /metrics, scrape_interval 30s
- Redis: scrape_interval 30s
- Prometheus self-monitoring: localhost:9090

Global settings include scrape/evaluation intervals, timeouts, and external labels for project and environment.

**Section sources**
- [prometheus.yml:6-12](file://monitoring/prometheus.yml#L6-L12)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)

### Alerting Rules and Alertmanager
Alert groups:
- API Availability: down detection, high error rate thresholds, high latency thresholds
- Engine Performance: degraded WASM throughput, zero successful computations, high failure rate
- License & Security: license server down, validation spikes, RLS violations, auth brute force, rate limit bursts
- Infrastructure: Redis down, high active requests, WebSocket drops, disk and memory pressure, SSL expiry

Alertmanager routing:
- Grouping by alertname/service/severity
- Telegram receiver with HTML-formatted messages
- Inhibition rules suppressing warnings when critical alerts fire

**Section sources**
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:15-75](file://monitoring/alertmanager.yml#L15-L75)

### Application Metrics Exposure
FastAPI middleware and endpoint:
- Middleware tracks requests in progress, durations, and counts by method/endpoint/status
- Exceptions are recorded as errors
- Dedicated metrics endpoint serves latest metrics for Prometheus scraping

Manual recording helpers:
- Authentication attempts
- Engine computations (counters and duration histograms, ops/sec gauge, active jobs gauge)
- License validations
- Subscriptions and revenue
- Rate limit violations
- Cache hit rates and database query durations

These metrics feed the absolute overview dashboard and enable deeper drill-down.

**Section sources**
- [prometheus_metrics.py:218-291](file://api/routes/prometheus_metrics.py#L218-L291)
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [prometheus_metrics.py:324-395](file://api/routes/prometheus_metrics.py#L324-L395)

### Web Platform Grafana Dashboard
A mirror of the absolute overview dashboard exists under the web platform module. It contains identical panels and queries, ensuring consistent visibility across environments.

**Section sources**
- [grafana-dashboard.json:1-418](file://web-platform/monitoring/grafana-dashboard.json#L1-L418)

### Production Readiness Dashboard
While not a Grafana dashboard, this Python module computes a production readiness score aggregating security, reliability, performance, monitoring, and documentation factors. It complements the Grafana dashboards by providing a structured readiness assessment.

**Section sources**
- [production_dashboard.py:19-391](file://kernel/production_dashboard.py#L19-L391)

## Dependency Analysis
Key dependencies and relationships:
- Grafana panels depend on Prometheus metrics exported by the API gateway and license server
- Prometheus scrape configs define targets and intervals
- Alert rules depend on metric names emitted by the application
- Alertmanager depends on Prometheus firing alerts
- Docker Compose profiles enable/disabled monitoring services

```mermaid
graph LR
API["API Gateway /metrics"] --> PROM["Prometheus Scrape"]
LS["License Server /metrics"] --> PROM
REDIS["Redis"] --> PROM
PROM --> AM["Alertmanager"]
GRAF["Grafana"] --> DS["Prometheus Datasource"]
DS --> PROM
```

**Diagram sources**
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [prometheus.yaml:3-14](file://monitoring/grafana/datasources/prometheus.yaml#L3-L14)

**Section sources**
- [prometheus_metrics.py:298-317](file://api/routes/prometheus_metrics.py#L298-L317)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [prometheus.yaml:3-14](file://monitoring/grafana/datasources/prometheus.yaml#L3-L14)

## Performance Considerations
- Scraping cadence: Prometheus scrapes at 15s intervals globally; service-specific jobs adjust intervals (e.g., API 10s, license server 30s, Redis 30s). Tune intervals to balance fidelity vs. overhead.
- Query granularity: Dashboard queries use short windows (e.g., 2m–5m) to reduce cardinality and improve responsiveness.
- Histogram buckets: Carefully chosen buckets for latency and computation duration reduce quantile estimation overhead while preserving accuracy.
- Panel complexity: Prefer aggregated queries (sum, rate) and avoid excessive label cardinality in panels.
- Retention: Prometheus retention configured to 30 days; ensure disk capacity aligns with scrape volume and retention policy.
- Grafana provisioning: Update interval 30s allows near-real-time dashboard reloads without manual intervention.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- No data in Grafana:
  - Verify Prometheus is reachable at http://prometheus:9090
  - Confirm datasource UID matches dashboard references
  - Check scrape targets are healthy and exposing /metrics
- Alerts not firing:
  - Review alert rules for correct metric names and thresholds
  - Validate Alertmanager routing and Telegram credentials
- Dashboard panels missing labels:
  - Ensure metrics are labeled consistently (e.g., engine_type, result)
  - Confirm Prometheus relabeling or metric transformations if needed
- Slow dashboard rendering:
  - Reduce panel time windows or simplify queries
  - Limit label cardinality in group_by clauses
  - Increase Grafana update interval if acceptable

**Section sources**
- [prometheus.yaml:3-14](file://monitoring/grafana/datasources/prometheus.yaml#L3-L14)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:15-75](file://monitoring/alertmanager.yml#L15-L75)

## Conclusion
A.B.S.O.L.U.T.E. employs a robust, production-ready monitoring stack with Prometheus metrics, Grafana dashboards, and Alertmanager notifications. The absolute overview dashboard consolidates critical signals across system health, API performance, engine utilization, and license/security monitoring. With clear datasource and provisioning configurations, the system supports efficient troubleshooting, alert-driven operations, and scalable extensibility.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Dashboard Import/Export Procedures
- Import:
  - Place dashboard JSON into Grafana’s provisioning path (/etc/grafana/provisioning/dashboards) or upload via Grafana UI
  - Ensure datasource UID matches the dashboard’s datasource reference
- Export:
  - From Grafana UI, navigate to the dashboard and select “Save JSON to file”
  - Alternatively, copy the dashboard JSON from the dashboard editor

**Section sources**
- [dashboards.yaml:10-12](file://monitoring/grafana/dashboards/dashboards.yaml#L10-L12)
- [absolute_overview.json:1-20](file://monitoring/grafana/dashboards/absolute_overview.json#L1-L20)

### Template Variables Usage
- The dashboard does not define template variables in the provided JSON
- To add templating (e.g., time range, engine type filters), configure variables in Grafana and reference them in panel queries

**Section sources**
- [absolute_overview.json:15-19](file://monitoring/grafana/dashboards/absolute_overview.json#L15-L19)

### Practical Examples
- Customizing panels:
  - Adjust time window in panel queries (e.g., switch from 2m to 5m)
  - Add legend formatting or aliasing for clarity
- Creating new panels:
  - Use existing metric names (e.g., http_requests_total, engine_ops_per_second)
  - Apply aggregation functions (sum, rate, histogram_quantile)
- Metric correlation:
  - Combine request rate with error rate to detect anomalies
  - Correlate engine ops/sec with latency to assess saturation

**Section sources**
- [absolute_overview.json:139-158](file://monitoring/grafana/dashboards/absolute_overview.json#L139-L158)
- [absolute_overview.json:211-239](file://monitoring/grafana/dashboards/absolute_overview.json#L211-L239)
- [absolute_overview.json:346-374](file://monitoring/grafana/dashboards/absolute_overview.json#L346-L374)

### Data Retention Configuration
- Prometheus retention configured to 30 days in Docker Compose
- Ensure persistent volumes are mounted for long-term storage

**Section sources**
- [docker-compose.prod.yml:213-214](file://docker-compose.prod.yml#L213-L214)

### Integration with External Tools
- Telegram: Alertmanager Telegram receiver configured with environment variables
- Optional email: SMTP configuration supported via environment variables
- Grafana: Datasource and dashboard provisioning enable seamless integration

**Section sources**
- [alertmanager.yml:46-65](file://monitoring/alertmanager.yml#L46-L65)
- [docker-compose.prod.yml:231-233](file://docker-compose.prod.yml#L231-L233)

### Creating Custom Dashboards and Extending Visualization
- Define new panels using application metrics (request/response, engine stats, license validation)
- Use rate(), sum(), histogram_quantile(), and label filters to tailor views
- Add alerting rules for new metrics to integrate with Alertmanager
- Provision dashboards via file provider for automatic deployment

**Section sources**
- [prometheus_metrics.py:330-395](file://api/routes/prometheus_metrics.py#L330-L395)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [dashboards.yaml:3-13](file://monitoring/grafana/dashboards/dashboards.yaml#L3-L13)