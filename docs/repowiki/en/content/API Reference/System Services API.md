# System Services API

<cite>
**Referenced Files in This Document**
- [README.md](file://README.md)
- [api/gateway.py](file://api/gateway.py)
- [api/websocket.py](file://api/websocket.py)
- [api/routes/batch.py](file://api/routes/batch.py)
- [api/routes/benchmark.py](file://api/routes/benchmark.py)
- [api/routes/blockchain.py](file://api/routes/blockchain.py)
- [api/routes/demo.py](file://api/routes/demo.py)
- [api/routes/telemetry.py](file://api/routes/telemetry.py)
- [api/routes/_engine_shared.py](file://api/routes/_engine_shared.py)
- [api/routes/prometheus_metrics.py](file://api/routes/prometheus_metrics.py)
- [kernel/monitor.py](file://kernel/monitor.py)
- [kernel/demo_mode.py](file://kernel/demo_mode.py)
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
This document provides comprehensive API documentation for system-level services, covering batch processing, benchmarking, demonstration, blockchain integration, and telemetry endpoints. It describes HTTP methods, URL patterns, request/response schemas, and operational guidance for monitoring, health checks, and performance metrics collection. It also documents WebSocket endpoints for real-time status updates and administrative oversight.

## Project Structure
The system exposes a FastAPI application with modular routing and middleware-driven security and observability. Key areas:
- API Gateway: central entry point, middleware registration, health and metrics endpoints, WebSocket streaming
- Industry modules: logistics, finance, defense, pharma, government
- System services: batch, benchmark, demo, blockchain, telemetry
- Monitoring: Prometheus metrics, performance metrics, kernel monitor

```mermaid
graph TB
subgraph "API Gateway"
GW["Gateway (FastAPI)"]
WS["WebSocket Endpoint"]
MET["/metrics"]
HL["/health"]
end
subgraph "Routes"
BATCH["/api/v1/batch"]
BM["/api/v1/benchmark"]
DEMO["/api/v1/demo"]
BLK["/api/v1/blockchain/*"]
TEL["/api/v1/sdk/*"]
end
subgraph "Supporting"
ENG["_engine_shared.py"]
PROM["Prometheus Metrics"]
KM["Kernel Monitor"]
end
GW --> BATCH
GW --> BM
GW --> DEMO
GW --> BLK
GW --> TEL
GW --> WS
GW --> MET
GW --> HL
BATCH --> ENG
BM --> ENG
DEMO --> ENG
BLK --> ENG
TEL --> PROM
GW --> KM
```

**Diagram sources**
- [api/gateway.py:332-396](file://api/gateway.py#L332-L396)
- [api/websocket.py:475-564](file://api/websocket.py#L475-L564)
- [api/routes/_engine_shared.py:235-351](file://api/routes/_engine_shared.py#L235-L351)
- [api/routes/prometheus_metrics.py:298-316](file://api/routes/prometheus_metrics.py#L298-L316)
- [kernel/monitor.py:18-223](file://kernel/monitor.py#L18-L223)

**Section sources**
- [README.md:700-774](file://README.md#L700-L774)
- [api/gateway.py:332-396](file://api/gateway.py#L332-L396)

## Core Components
- Batch Processing: parallel computation with license enforcement, qubit limits, and progress tracking
- Benchmarking: three-engine performance verification, quick benchmark, and system specs
- Demo Mode: time-limited access with quotas and watermarked results
- Blockchain Integration: license registration, validation, suspension, revocation, usage recording, and health
- Telemetry: SDK heartbeat, computation reporting, error reporting, and public version endpoint
- Monitoring: Prometheus metrics, performance metrics, and kernel monitor statistics
- WebSocket Streaming: real-time computation results with authentication and rate limiting

**Section sources**
- [api/routes/batch.py:104-224](file://api/routes/batch.py#L104-L224)
- [api/routes/benchmark.py:155-275](file://api/routes/benchmark.py#L155-L275)
- [api/routes/demo.py:91-239](file://api/routes/demo.py#L91-L239)
- [api/routes/blockchain.py:101-438](file://api/routes/blockchain.py#L101-L438)
- [api/routes/telemetry.py:207-395](file://api/routes/telemetry.py#L207-L395)
- [api/routes/prometheus_metrics.py:218-316](file://api/routes/prometheus_metrics.py#L218-L316)
- [kernel/monitor.py:18-223](file://kernel/monitor.py#L18-L223)
- [api/websocket.py:59-800](file://api/websocket.py#L59-L800)

## Architecture Overview
The API Gateway initializes core engines and KERNEL, registers middleware in a strict order, and exposes endpoints grouped by functional area. Prometheus metrics are collected automatically, and health endpoints aggregate system status.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Gateway as "API Gateway"
participant Middleware as "Middleware Chain"
participant Handler as "Route Handler"
participant Engine as "_engine_shared"
participant Monitor as "Kernel Monitor"
Client->>Gateway : HTTP Request
Gateway->>Middleware : Apply security and monitoring
Middleware->>Handler : Invoke endpoint
alt Batch/Demo/Benchmark
Handler->>Engine : _amplitude(qubits, target)
Engine-->>Handler : (prob, x, y, engine_label)
Handler->>Monitor : record_computation(...)
Monitor-->>Handler : stats
Handler-->>Client : Response
else Telemetry
Handler-->>Client : Response
end
```

**Diagram sources**
- [api/gateway.py:222-277](file://api/gateway.py#L222-L277)
- [api/routes/_engine_shared.py:235-351](file://api/routes/_engine_shared.py#L235-L351)
- [kernel/monitor.py:44-145](file://kernel/monitor.py#L44-L145)

## Detailed Component Analysis

### Batch Processing API
- Purpose: High-volume batch operations for enterprise workloads
- License enforcement: validates tier and qubit limits per item
- Parallel execution: controlled concurrency with semaphore to prevent event-loop starvation
- Response: aggregated results with timing metrics

Endpoints
- POST /api/v1/batch
  - Request: BatchRequest (items[], parallel)
  - Response: BatchResponse (status, totals, results[], timings)
  - Security: requires license in request state; validates per-item qubit limits
  - Notes: parallel defaults to true; batch size constrained by MAX_BATCH_SIZE

Example request/response schemas
- Request: items[] with engine, qubit_count; parallel flag
- Response: status, total_items, successful, failed, results[] with index, status, result, computation_time, total_time, avg_time_per_item

Operational guidance
- Split large batches to stay under MAX_BATCH_SIZE
- Prefer parallel=true for throughput; adjust workload accordingly
- Monitor license tier limits for qubit_count

**Section sources**
- [api/routes/batch.py:104-224](file://api/routes/batch.py#L104-L224)
- [api/routes/batch.py:227-267](file://api/routes/batch.py#L227-L267)
- [api/routes/_engine_shared.py:130-163](file://api/routes/_engine_shared.py#L130-L163)

### Benchmarking API
- Purpose: Three-engine performance verification and system specs
- Endpoints:
  - GET /api/v1/benchmark: full benchmark (1000 iterations per engine), unitarity checks, best ops/sec
  - GET /api/v1/benchmark/quick: quick benchmark (100 iterations), Rust Native only
  - GET /api/v1/benchmark/specs: system specs and engine capabilities

Response schemas
- BenchmarkResponse: status, metrics (engines, unitarity, best_ops_per_sec, benchmark_elapsed_s), timestamp
- Quick benchmark: engine label, iterations, elapsed_s, ops_per_sec, avg_time_us, total_elapsed_ms
- Specs: system, version, architecture, engines (tier_1..3), determinism, precision, unitarity

Interpretation
- ops_per_sec indicates throughput per engine tier
- unitarity checks confirm x² + y² = 1 for correctness
- Use quick benchmark for rapid validation; full benchmark for comprehensive profiling

**Section sources**
- [api/routes/benchmark.py:155-275](file://api/routes/benchmark.py#L155-L275)

### Demo Mode API
- Purpose: Safe, time-limited access for potential customers
- Limits: 1 hour, max 500 qubits, max 50 computations, watermarked results
- Endpoints:
  - POST /api/v1/demo/start: create demo session
  - POST /api/v1/demo/compute: run computation with quotas
  - GET /api/v1/demo/status/{session_id}: session status
  - GET /api/v1/demo/system-status: system-wide status
  - POST /api/v1/demo/end/{session_id}: end session early

Response schemas
- Start: success, session_id, message, limits, time_remaining_seconds
- Compute: success, session_id, result (amplitude, confidence, qubits_processed, execution_time_ms, demo_watermark_visible, note), watermark, time_remaining_seconds, computations_remaining, message
- Status: session_id, is_expired, time_remaining_seconds, time_remaining_minutes, computations_used, computations_remaining, max_qubits_allowed, watermark
- System status: demo_mode_enabled, active_sessions, total_sessions_created, session_limits

Operational guidance
- Use start to initiate a session; compute within limits; check status regularly
- Watermarks indicate demo results; upgrade license for watermark-free results

**Section sources**
- [api/routes/demo.py:91-239](file://api/routes/demo.py#L91-L239)
- [kernel/demo_mode.py:124-296](file://kernel/demo_mode.py#L124-L296)

### Blockchain Integration API
- Purpose: Polygon blockchain integration for license registry
- Endpoints:
  - GET /api/v1/blockchain/status: connection status
  - POST /api/v1/blockchain/register: register license
  - POST /api/v1/blockchain/validate: validate license
  - POST /api/v1/blockchain/suspend: suspend license
  - POST /api/v1/blockchain/revoke: revoke license
  - POST /api/v1/blockchain/usage: record usage
  - GET /api/v1/blockchain/tx/{tx_hash}: transaction details
  - GET /api/v1/blockchain/health: health check

Response schemas
- Status: connected, network, account, contract_deployed
- Registration: success, tx_hash, message
- Validation: valid, exists, owner, expiry, status, hardware_hash, message
- Suspend/Revoke: success, tx_hash, message
- Usage: success, tx_hash, message
- Transaction: tx_hash, block_number, status, gas_used, from, timestamp
- Health: status, blockchain_connected, chain_id, latest_block, contract_loaded, account_configured, timestamp

Operational guidance
- Ensure environment variables for RPC URL, private key, and contract address are configured
- Use validate before compute to ensure active license
- Use tx/{tx_hash} to audit transactions

**Section sources**
- [api/routes/blockchain.py:101-438](file://api/routes/blockchain.py#L101-L438)

### Telemetry API (SDK)
- Purpose: Machine-to-machine telemetry from client SDKs
- Endpoints:
  - POST /api/v1/sdk/heartbeat: license heartbeat + version check
  - POST /api/v1/sdk/report: batch computation event reporting
  - POST /api/v1/sdk/error: error reporting
  - GET /api/v1/sdk/version: latest SDK version (public)

Headers
- X-License-Key: required for all telemetry endpoints

Request/response schemas
- Heartbeat: sdk_version, server_fingerprint, uptime_seconds → HeartbeatResponse (valid, tier, expires_at, latest_sdk_version, update_available, server_bound, message)
- Report: events[] (engine, qubits, batch_size, duration_ms, ops_per_sec, module, success, error_message) → {accepted, failed, total}
- Error: error_type, message, engine, qubits, sdk_version, stack_trace → {received, error_type, ticket_ref}

Operational guidance
- Periodically call heartbeat to keep license valid and detect SDK updates
- Use report to populate dashboards with computation stats
- Use error to surface diagnostics for support

**Section sources**
- [api/routes/telemetry.py:207-395](file://api/routes/telemetry.py#L207-L395)

### Monitoring and Metrics
- Prometheus metrics endpoint: GET /metrics
- Performance metrics endpoint: GET /metrics/performance (JSON)
- Health endpoint: GET /health (with Redis caching)
- Kernel Monitor: tracks computation stats, error rates, latency percentiles, engine utilization

Prometheus metrics
- HTTP request counters, durations, in-progress
- Error counters
- Authentication attempts, token refreshes
- Engine computations, durations, ops/sec, active jobs
- License validations, tiers
- Rate limit violations
- Subscription events, revenue
- Active WebSocket connections, cache hit rate
- Database query durations
- Job status transitions
- Web platform API calls, page views

**Section sources**
- [api/routes/prometheus_metrics.py:218-316](file://api/routes/prometheus_metrics.py#L218-L316)
- [api/gateway.py:392-473](file://api/gateway.py#L392-L473)
- [kernel/monitor.py:18-223](file://kernel/monitor.py#L18-L223)

### WebSocket Streaming
- Endpoint: ws://host/ws/stream
- Authentication: mandatory JWT token (Authorization header preferred)
- Security: origin validation, rate limiting, message size limits, allowed message types, sanitization
- Features: connection pooling, broadcast, progress updates, automatic cleanup

Operational guidance
- Use Authorization header with Bearer token
- Implement client-side rate limiting and handle rate-limit error messages
- Validate message types and sizes before sending

**Section sources**
- [api/websocket.py:59-800](file://api/websocket.py#L59-L800)
- [api/gateway.py:475-564](file://api/gateway.py#L475-L564)

## Dependency Analysis
- Centralized engine routing: _engine_shared provides _amplitude, engine caching, circuit breaker, and license checks
- Batch and demo rely on _engine_shared for engine selection and caching
- Prometheus metrics middleware instruments all endpoints
- Kernel Monitor aggregates performance stats for dashboards
- WebSocket manager enforces security and rate limiting

```mermaid
graph LR
BATCH["batch.py"] --> ENG["_engine_shared.py"]
DEMO["demo.py"] --> ENG
BM["benchmark.py"] --> ENG
BLK["blockchain.py"] --> ENG
TEL["telemetry.py"] --> PROM["prometheus_metrics.py"]
GW["gateway.py"] --> PROM
GW --> WS["websocket.py"]
GW --> KM["kernel/monitor.py"]
```

**Diagram sources**
- [api/routes/batch.py:34-34](file://api/routes/batch.py#L34-L34)
- [api/routes/_engine_shared.py:235-351](file://api/routes/_engine_shared.py#L235-L351)
- [api/routes/prometheus_metrics.py:218-316](file://api/routes/prometheus_metrics.py#L218-L316)
- [api/gateway.py:222-277](file://api/gateway.py#L222-L277)
- [api/websocket.py:59-800](file://api/websocket.py#L59-L800)
- [kernel/monitor.py:18-223](file://kernel/monitor.py#L18-L223)

**Section sources**
- [api/routes/_engine_shared.py:235-351](file://api/routes/_engine_shared.py#L235-L351)
- [api/gateway.py:222-277](file://api/gateway.py#L222-L277)

## Performance Considerations
- Batch processing: parallel execution with controlled concurrency; split large batches; leverage engine caching
- Benchmarking: use quick benchmark for rapid checks; full benchmark for detailed profiling
- Engine selection: _engine_shared routes to Rust Native (≤1023 qubits), WASM Log-Scalar (1024–5B), WASM Unlimited (5B+), with circuit breaker protection
- Throughput: WASM has fixed overhead; batch to maximize throughput
- Monitoring: Prometheus metrics and kernel monitor provide insights for tuning and capacity planning

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions
- License validation failures: ensure X-License-Key is provided and valid; check tier limits
- Rate limiting: reduce request frequency or upgrade tier; observe Retry-After headers
- WebSocket authentication: provide Authorization header with Bearer token; origin must be allowed
- Engine unavailability: circuit breaker may be open after repeated failures; wait for cooldown
- Payload too large: requests exceeding 10MB are rejected; reduce payload size

**Section sources**
- [api/routes/_engine_shared.py:254-267](file://api/routes/_engine_shared.py#L254-L267)
- [api/websocket.py:512-541](file://api/websocket.py#L512-L541)
- [api/gateway.py:282-307](file://api/gateway.py#L282-L307)

## Conclusion
This API documentation outlines the system-level services for batch processing, benchmarking, demonstration, blockchain integration, and telemetry. It provides endpoint definitions, schemas, operational guidance, and monitoring capabilities to support reliable, secure, and observable deployments.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Endpoint Reference Summary
- Batch: POST /api/v1/batch
- Benchmark: GET /api/v1/benchmark, GET /api/v1/benchmark/quick, GET /api/v1/benchmark/specs
- Demo: POST /api/v1/demo/start, POST /api/v1/demo/compute, GET /api/v1/demo/status/{session_id}, GET /api/v1/demo/system-status, POST /api/v1/demo/end/{session_id}
- Blockchain: GET /api/v1/blockchain/status, POST /api/v1/blockchain/register, POST /api/v1/blockchain/validate, POST /api/v1/blockchain/suspend, POST /api/v1/blockchain/revoke, POST /api/v1/blockchain/usage, GET /api/v1/blockchain/tx/{tx_hash}, GET /api/v1/blockchain/health
- Telemetry: POST /api/v1/sdk/heartbeat, POST /api/v1/sdk/report, POST /api/v1/sdk/error, GET /api/v1/sdk/version
- Monitoring: GET /metrics, GET /metrics/performance, GET /health
- WebSocket: ws://host/ws/stream (JWT required)

**Section sources**
- [api/gateway.py:332-396](file://api/gateway.py#L332-L396)
- [api/websocket.py:475-564](file://api/websocket.py#L475-L564)