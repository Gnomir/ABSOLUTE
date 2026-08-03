# Alerting and Notifications

<cite>
**Referenced Files in This Document**
- [alert_rules.yml](file://monitoring/alert_rules.yml)
- [alertmanager.yml](file://monitoring/alertmanager.yml)
- [prometheus.yml](file://monitoring/prometheus.yml)
- [docker-compose.prod.yml](file://docker-compose.prod.yml)
- [prometheus_metrics.py](file://api/routes/prometheus_metrics.py)
- [bot.py](file://telegram_bot/bot.py)
- [requirements.txt](file://telegram_bot/requirements.txt)
- [main.py](file://main.py)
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
This document describes A.B.S.O.L.U.T.E.’s alerting and notification system. It covers:
- Four groups of alert rules: API Availability, Engine Performance, License Security, and Infrastructure Monitoring
- Alertmanager configuration with Telegram integration for incident notifications
- Alert rule expressions, severity levels, and notification routing
- Practical examples for tuning thresholds, notification templates, and escalation
- Strategies to prevent alert fatigue and suppress noise
- Guidance for integrating with external monitoring platforms
- How to create custom alert rules and extend the notification system

## Project Structure
The monitoring stack is deployed as part of the production Docker Compose profile and consists of:
- Prometheus scraping the API gateway, license server, Redis, and itself
- Alertmanager receiving alerts and routing them to Telegram
- Grafana dashboards consuming Prometheus metrics
- A Telegram bot for operational commands and optional demonstration

```mermaid
graph TB
subgraph "Monitoring Stack"
P["Prometheus<br/>Scrape Jobs"]
AM["Alertmanager<br/>Routing & Inhibition"]
TG["Telegram Receiver<br/>(Telegram Bot Token)"]
GR["Grafana Dashboards"]
end
subgraph "Application Services"
API["API Gateway<br/>/metrics"]
LS["License Server<br/>/metrics"]
RD["Redis"]
end
API --> P
LS --> P
RD --> P
P --> AM
AM --> TG
P --> GR
```

**Diagram sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [alertmanager.yml:16-43](file://monitoring/alertmanager.yml#L16-L43)
- [docker-compose.prod.yml:189-279](file://docker-compose.prod.yml#L189-L279)

**Section sources**
- [prometheus.yml:1-59](file://monitoring/prometheus.yml#L1-L59)
- [alertmanager.yml:1-75](file://monitoring/alertmanager.yml#L1-L75)
- [docker-compose.prod.yml:1-337](file://docker-compose.prod.yml#L1-L337)

## Core Components
- Prometheus alert rules define 14 alert conditions grouped by domain and severity.
- Alertmanager routes alerts by severity and service, groups them, and sends Telegram messages.
- Telegram bot runs independently and exposes operational commands; it is not used as an alert responder in this configuration.
- Prometheus metrics are exposed by the API gateway and collected by Prometheus.

Key configuration touchpoints:
- Alert rules: [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- Alert routing and inhibition: [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)
- Prometheus scrape and alerting targets: [prometheus.yml:14-59](file://monitoring/prometheus.yml#L14-L59)
- Metrics exposure and middleware: [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- Telegram bot runtime and dependencies: [bot.py:647-702](file://telegram_bot/bot.py#L647-L702), [requirements.txt:1-3](file://telegram_bot/requirements.txt#L1-L3)

**Section sources**
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)
- [prometheus.yml:14-59](file://monitoring/prometheus.yml#L14-L59)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- [bot.py:647-702](file://telegram_bot/bot.py#L647-L702)
- [requirements.txt:1-3](file://telegram_bot/requirements.txt#L1-L3)

## Architecture Overview
The alerting pipeline:
- Prometheus scrapes metrics from API Gateway, License Server, Redis, and itself
- Evaluation of rules produces firing alerts
- Alertmanager groups, deduplicates, and routes alerts by severity and service
- Telegram receiver sends formatted messages to a configured chat
- Inhibition suppresses warnings when critical alerts are present for the same service

```mermaid
sequenceDiagram
participant Prom as "Prometheus"
participant AM as "Alertmanager"
participant TG as "Telegram Chat"
Prom->>AM : "Firing alerts"
AM->>AM : "Group by alertname/service/severity"
AM->>AM : "Apply repeat intervals"
AM->>TG : "Send HTML-formatted message"
Note over AM,TG : "Inhibition : suppress warning when critical is firing"
```

**Diagram sources**
- [prometheus.yml:14-24](file://monitoring/prometheus.yml#L14-L24)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)

## Detailed Component Analysis

### Alert Rule Groups and Severity Matrix
- API Availability
  - AbsoluteAPIDown
  - HighErrorRate
  - CriticalErrorRate
  - HighLatencyP99
- Engine Performance
  - WASMEngineDegraded
  - WASMEngineDown
  - HighComputationFailureRate
- License & Security
  - LicenseServerDown
  - LicenseValidationSpike
  - RLSViolationsBurst
  - AuthBruteForce
  - RateLimitViolationsBurst
- Infrastructure
  - RedisDown
  - HighActiveRequests
  - WebSocketConnectionDrop
  - DiskSpaceLow
  - DiskSpaceCritical
  - HighMemoryPressure
  - SSLCertificateExpiringSoon
  - SSLCertificateExpiryCritical

Severity levels:
- critical: affects service availability or security posture
- security: indicates suspicious activity or policy violations
- warning: performance degradations or near-threshold conditions

Notification routing:
- Grouping: alertname + service + severity
- Repeat intervals vary by severity
- Inhibition: warning suppressed when critical is firing for the same service

**Section sources**
- [alert_rules.yml:14-253](file://monitoring/alert_rules.yml#L14-L253)
- [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)

### Alertmanager Configuration and Telegram Integration
- Global settings: resolve_timeout, TLS requirement for SMTP (optional)
- Routing tree:
  - Default receiver: telegram-alerts
  - Severity-specific overrides:
    - critical: shorter repeat interval
    - security: aggressive grouping and repeat interval
    - warning: default repeat interval
- Telegram receiver:
  - Uses environment variables for bot token and chat ID
  - Sends HTML-formatted messages with summary, detail, and timestamps
  - Includes resolved notifications

Operational notes:
- Environment variables required for Alertmanager:
  - TELEGRAM_BOT_TOKEN
  - TELEGRAM_ALERT_CHAT_ID
- Optional email receiver fields are documented in comments

**Section sources**
- [alertmanager.yml:11-75](file://monitoring/alertmanager.yml#L11-L75)
- [docker-compose.prod.yml:231-234](file://docker-compose.prod.yml#L231-L234)

### Prometheus Scrape Targets and Metrics Exposure
- Scraping:
  - absolute-api: API Gateway metrics endpoint
  - absolute-license: License Server metrics endpoint
  - redis: Redis metrics endpoint
  - prometheus: self-monitoring
- Alerting:
  - Alertmanager targets configured with a 10s timeout
  - Rule files loaded from mounted alert_rules.yml

Metrics exposure:
- API Gateway exposes a /metrics endpoint with Prometheus metrics
- Middleware records HTTP request counts, durations, in-progress requests, and errors
- Additional engine, license, rate-limiting, and system metrics are tracked

**Section sources**
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- [main.py:12-41](file://main.py#L12-L41)

### Telegram Bot Implementation
- Purpose: Operational commands and demonstrations (not an alert responder)
- Commands: /start, /help, /demo, /benchmark, /health, /roi, /nda, /contact
- Conversation handlers for ROI calculation across industries
- HTTP client to call API Gateway endpoints
- Logging and error handling for API calls

Note: The Telegram bot is separate from Alertmanager’s Telegram receiver. It does not process alert notifications.

**Section sources**
- [bot.py:118-284](file://telegram_bot/bot.py#L118-L284)
- [bot.py:647-702](file://telegram_bot/bot.py#L647-L702)
- [requirements.txt:1-3](file://telegram_bot/requirements.txt#L1-L3)

## Architecture Overview

```mermaid
graph TB
subgraph "Prometheus"
PR["Rules & Evaluation"]
SC["Scrape Configs"]
end
subgraph "Alertmanager"
RT["Route Tree"]
IH["Inhibit Rules"]
TG["Telegram Receiver"]
end
subgraph "Targets"
API["API Gateway /metrics"]
LSRV["License Server /metrics"]
RDS["Redis"]
end
PR --> RT
SC --> PR
API --> SC
LSRV --> SC
RDS --> SC
RT --> IH
RT --> TG
```

**Diagram sources**
- [prometheus.yml:14-59](file://monitoring/prometheus.yml#L14-L59)
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)

## Detailed Component Analysis

### API Availability Alerts
- AbsoluteAPIDown: service down detection
- HighErrorRate and CriticalErrorRate: 5xx error rate thresholds over 5m and 2m windows
- HighLatencyP99: P99 HTTP latency threshold

Tuning tips:
- Increase sensitivity windows for noisy environments
- Normalize by endpoint if specific routes are unstable
- Consider adding rate caps to avoid cascading failures

**Section sources**
- [alert_rules.yml:17-64](file://monitoring/alert_rules.yml#L17-L64)
- [prometheus_metrics.py:34-51](file://api/routes/prometheus_metrics.py#L34-L51)

### Engine Performance Alerts
- WASMEngineDegraded: throughput below threshold over 10m
- WASMEngineDown: zero successful computations over 15m
- HighComputationFailureRate: failure ratio over 10m

Tuning tips:
- Align thresholds with baseline performance and workload patterns
- Consider engine-type-specific baselines
- Add saturation signals (queue depth, active jobs) if available

**Section sources**
- [alert_rules.yml:70-104](file://monitoring/alert_rules.yml#L70-L104)
- [prometheus_metrics.py:72-96](file://api/routes/prometheus_metrics.py#L72-L96)

### License & Security Alerts
- LicenseServerDown: license service unavailability
- LicenseValidationSpike: invalid validation rate over 5m
- RLSViolationsBurst: RLS enforcement violations
- AuthBruteForce: failed auth attempts over 5m
- RateLimitViolationsBurst: rate limit violations over 5m

Tuning tips:
- Adjust burst thresholds based on legitimate traffic patterns
- Correlate with rate limiter tiers for targeted suppression
- Combine with authentication success/failure ratios for anomaly detection

**Section sources**
- [alert_rules.yml:110-161](file://monitoring/alert_rules.yml#L110-L161)
- [prometheus_metrics.py:98-116](file://api/routes/prometheus_metrics.py#L98-L116)
- [prometheus_metrics.py:166-177](file://api/routes/prometheus_metrics.py#L166-L177)

### Infrastructure Monitoring Alerts
- RedisDown: cache unavailability
- HighActiveRequests: concurrent in-flight requests
- WebSocketConnectionDrop: sharp drop in active WS connections
- DiskSpaceLow and DiskSpaceCritical: root filesystem utilization
- HighMemoryPressure: available memory ratio
- SSLCertificateExpiringSoon and SSLCertificateExpiryCritical: certificate expiry

Tuning tips:
- Set thresholds relative to capacity and growth trends
- Use historical baselines for disk and memory
- Automate certificate renewal reminders and escalations

**Section sources**
- [alert_rules.yml:166-253](file://monitoring/alert_rules.yml#L166-L253)
- [prometheus_metrics.py:131-141](file://api/routes/prometheus_metrics.py#L131-L141)

### Alertmanager Routing and Suppression
- Grouping: reduces noise by batching similar alerts
- Severity-based repeat intervals: frequent updates for critical/security, periodic for warnings
- Inhibition: warning alerts suppressed while critical alerts are firing for the same service

Practical examples:
- Critical incident: immediate Telegram message with repeat every hour
- Security incident: rapid grouping and hourly repeats
- Warning incident: periodic repeats every 4 hours

**Section sources**
- [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)

### Notification Template and Escalation
Template highlights:
- Status indicator (firing/resolved)
- Severity, service, status
- Summary and description from annotations
- Start time per alert
- Resolved notifications enabled

Escalation procedure:
- Critical and security: immediate repeat
- Warning: periodic repeat
- Inhibited: suppressed until critical clears

**Section sources**
- [alertmanager.yml:51-65](file://monitoring/alertmanager.yml#L51-L65)

### Telegram Bot and Alert Response
- The Telegram bot provides operational commands and demonstrations
- It is not used to process alert notifications
- Dependencies: python-telegram-bot, httpx

**Section sources**
- [bot.py:647-702](file://telegram_bot/bot.py#L647-L702)
- [requirements.txt:1-3](file://telegram_bot/requirements.txt#L1-L3)

## Dependency Analysis

```mermaid
graph LR
PR["Prometheus Rules<br/>alert_rules.yml"] --> AM["Alertmanager<br/>alertmanager.yml"]
PM["API Metrics<br/>prometheus_metrics.py"] --> PR
LS["License Server Metrics"] --> PR
RD["Redis Metrics"] --> PR
AM --> TG["Telegram Chat"]
DC["docker-compose.prod.yml"] --> PR
DC --> AM
```

**Diagram sources**
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- [docker-compose.prod.yml:189-279](file://docker-compose.prod.yml#L189-L279)

**Section sources**
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [alertmanager.yml:16-75](file://monitoring/alertmanager.yml#L16-L75)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)
- [docker-compose.prod.yml:189-279](file://docker-compose.prod.yml#L189-L279)

## Performance Considerations
- Keep evaluation intervals aligned with scrape intervals to avoid staleness
- Use appropriate histogram buckets for latency and duration metrics
- Tune grouping and repeat intervals to balance responsiveness and noise
- Monitor Alertmanager memory and storage usage under high alert volumes
- Ensure Prometheus retention and compaction are configured for long-term stability

## Troubleshooting Guide
- No alerts in Telegram:
  - Verify TELEGRAM_BOT_TOKEN and TELEGRAM_ALERT_CHAT_ID are set in Alertmanager environment
  - Confirm Alertmanager health endpoint responds
- Alerts firing but not grouping:
  - Check group_by labels and ensure alertname/service/severity are consistent
- Excessive noise:
  - Review warning thresholds and consider inhibition rules
  - Adjust repeat intervals for warning severity
- Metric gaps:
  - Validate /metrics endpoint is reachable and Prometheus scrape targets are correct
  - Confirm middleware is registered and metrics are being recorded

**Section sources**
- [alertmanager.yml:11-13](file://monitoring/alertmanager.yml#L11-L13)
- [alertmanager.yml:22-43](file://monitoring/alertmanager.yml#L22-L43)
- [prometheus.yml:25-59](file://monitoring/prometheus.yml#L25-L59)
- [prometheus_metrics.py:218-317](file://api/routes/prometheus_metrics.py#L218-L317)

## Conclusion
A.B.S.O.L.U.T.E. employs a robust, layered alerting system:
- Clear separation of concerns across API, engine, license/security, and infrastructure domains
- Severity-aware routing with grouping and inhibition to reduce noise
- Telegram integration for timely incident notifications
- Extensible Prometheus metrics and alert rules for customization and growth

## Appendices

### Practical Examples

- Tuning an API error rate alert:
  - Observe 5xx error rate over 5-minute windows and adjust thresholds based on SLA
  - Consider endpoint-specific rates if certain routes are unstable

- Customizing a security alert:
  - Increase burst thresholds for legitimate spikes (e.g., audits)
  - Correlate with authentication success/failure metrics to reduce false positives

- Extending notification templates:
  - Add custom annotations to rules for richer context
  - Extend Telegram message template with additional metadata

- Creating custom alert rules:
  - Define new rules in alert_rules.yml with appropriate labels and severity
  - Reference existing metric names from prometheus_metrics.py
  - Test expressions locally in Prometheus console before deploying

- Integrating external monitoring platforms:
  - Use Alertmanager’s webhook receiver to forward alerts to external systems
  - Maintain consistent labels and annotations for cross-platform compatibility

**Section sources**
- [alert_rules.yml:11-253](file://monitoring/alert_rules.yml#L11-L253)
- [prometheus_metrics.py:34-116](file://api/routes/prometheus_metrics.py#L34-L116)
- [alertmanager.yml:45-65](file://monitoring/alertmanager.yml#L45-L65)