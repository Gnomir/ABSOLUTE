# Performance Benchmarking and Testing

<cite>
**Referenced Files in This Document**
- [main.rs](file://core/benchmark/src/main.rs)
- [cli_bench.rs](file://core/benchmark/src/bin/cli_bench.rs)
- [pure_rust_bench.rs](file://core/benchmark/src/bin/pure_rust_bench.rs)
- [simd_bench.rs](file://core/benchmark/src/bin/simd_bench.rs)
- [three_tier_test.rs](file://core/benchmark/src/bin/three_tier_test.rs)
- [integration_tests.rs](file://core/benchmark/tests/integration_tests.rs)
- [simd_bench.rs](file://core/omega_core_src/benches/simd_bench.rs)
- [benchmark_native.py](file://core/native_extension/benchmark_native.py)
- [benchmark_phase1.py](file://core/native_extension/benchmark_phase1.py)
- [benchmark.py](file://api/routes/benchmark.py)
- [test_speed.py](file://tests/performance/test_speed.py)
- [load_test_locust.py](file://tests/performance/load_test_locust.py)
- [test_benchmark.py](file://tests/unit/test_benchmark.py)
- [performance_monitor.py](file://api/middleware/performance_monitor.py)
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
This document describes the performance benchmarking and testing framework for custom engines in the A.B.S.O.L.U.T.E. RealityForge Omega-7 MAXIMA platform. It covers the benchmarking architecture spanning Rust microbenchmarks, Python-based integration tests, and end-to-end API performance validation. It explains measurement methodologies (latency profiling, throughput analysis, and resource utilization tracking), the testing pyramid approach, suite structure (CLI, pure Rust, SIMD), guidelines for writing performance tests, comparative benchmarking across the three-tier engine architecture, and continuous performance monitoring and trend analysis.

## Project Structure
The performance benchmarking and testing assets are organized across:
- Rust microbenchmarks and integration tests under core/benchmark
- Criterion-based benches under core/omega_core_src/benches
- Python native extension benchmarks under core/native_extension
- API benchmark routes and middleware under api/
- End-to-end performance tests under tests/performance and tests/unit

```mermaid
graph TB
subgraph "Rust Microbenchmarks"
RB1["core/benchmark/src/bin/cli_bench.rs"]
RB2["core/benchmark/src/bin/pure_rust_bench.rs"]
RB3["core/benchmark/src/bin/simd_bench.rs"]
RB4["core/benchmark/src/bin/three_tier_test.rs"]
RB5["core/benchmark/src/main.rs"]
RB6["core/omega_core_src/benches/simd_bench.rs"]
end
subgraph "Python Benchmarks"
PB1["core/native_extension/benchmark_native.py"]
PB2["core/native_extension/benchmark_phase1.py"]
end
subgraph "API and Middleware"
API1["api/routes/benchmark.py"]
MW1["api/middleware/performance_monitor.py"]
end
subgraph "End-to-End Tests"
ET1["tests/performance/test_speed.py"]
ET2["tests/performance/load_test_locust.py"]
UT1["tests/unit/test_benchmark.py"]
end
RB1 --> API1
RB2 --> API1
RB3 --> API1
RB4 --> API1
RB5 --> API1
RB6 --> API1
PB1 --> API1
PB2 --> API1
API1 --> MW1
ET1 --> API1
ET2 --> API1
UT1 --> API1
```

**Diagram sources**
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)
- [pure_rust_bench.rs:1-122](file://core/benchmark/src/bin/pure_rust_bench.rs#L1-L122)
- [simd_bench.rs:1-70](file://core/benchmark/src/bin/simd_bench.rs#L1-L70)
- [three_tier_test.rs:1-198](file://core/benchmark/src/bin/three_tier_test.rs#L1-L198)
- [main.rs:1-124](file://core/benchmark/src/main.rs#L1-L124)
- [simd_bench.rs:1-173](file://core/omega_core_src/benches/simd_bench.rs#L1-L173)
- [benchmark_native.py:1-59](file://core/native_extension/benchmark_native.py#L1-L59)
- [benchmark_phase1.py:1-266](file://core/native_extension/benchmark_phase1.py#L1-L266)
- [benchmark.py:1-276](file://api/routes/benchmark.py#L1-L276)
- [performance_monitor.py:1-170](file://api/middleware/performance_monitor.py#L1-L170)
- [test_speed.py:1-144](file://tests/performance/test_speed.py#L1-L144)
- [load_test_locust.py:1-243](file://tests/performance/load_test_locust.py#L1-L243)
- [test_benchmark.py:1-262](file://tests/unit/test_benchmark.py#L1-L262)

**Section sources**
- [benchmark.py:1-276](file://api/routes/benchmark.py#L1-L276)
- [performance_monitor.py:1-170](file://api/middleware/performance_monitor.py#L1-L170)

## Core Components
- Rust microbenchmarks: CLI, pure Rust, SIMD, and three-tier validation utilities measure raw engine performance and correctness.
- Criterion benches: Dedicated benchmark suites for SIMD performance, unitarity verification, and arena memory management.
- Python native extension benchmarks: Native Rust extension throughput comparisons and scaling tests.
- API benchmark routes: End-to-end three-tier engine benchmarking with unitarity checks and deterministic correctness.
- Performance middleware: Production-grade request/response metrics collection and reporting.
- End-to-end tests: Regression guards for WASM bridge throughput and load testing harness.

**Section sources**
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)
- [pure_rust_bench.rs:1-122](file://core/benchmark/src/bin/pure_rust_bench.rs#L1-L122)
- [simd_bench.rs:1-70](file://core/benchmark/src/bin/simd_bench.rs#L1-L70)
- [three_tier_test.rs:1-198](file://core/benchmark/src/bin/three_tier_test.rs#L1-L198)
- [simd_bench.rs:1-173](file://core/omega_core_src/benches/simd_bench.rs#L1-L173)
- [benchmark_native.py:1-59](file://core/native_extension/benchmark_native.py#L1-L59)
- [benchmark_phase1.py:1-266](file://core/native_extension/benchmark_phase1.py#L1-L266)
- [benchmark.py:1-276](file://api/routes/benchmark.py#L1-L276)
- [performance_monitor.py:1-170](file://api/middleware/performance_monitor.py#L1-L170)
- [test_speed.py:1-144](file://tests/performance/test_speed.py#L1-L144)
- [load_test_locust.py:1-243](file://tests/performance/load_test_locust.py#L1-L243)

## Architecture Overview
The benchmarking architecture follows a layered approach:
- Tier 1 (Rust Native): High-throughput O(1) native engine via omega_core_native.
- Tier 2 (WASM Log-Scalar): SIMD-accelerated log-scalar engine for large-scale amplitudes.
- Tier 3 (WASM Unlimited): Theoretical unlimited qubits engine for extreme-scale scenarios.

```mermaid
graph TB
subgraph "Tier 1: Rust Native"
RN1["OmegaNativeEngine<br/>O(1) throughput"]
end
subgraph "Tier 2: WASM Log-Scalar"
WT1["WASMBridgeEngine (Log-Scalar)<br/>SIMD, IEEE 754 bypass"]
end
subgraph "Tier 3: WASM Unlimited"
WU1["WASMBridgeEngine (Unlimited)<br/>u64::MAX qubits"]
end
API["API Benchmark Routes"]
PM["Performance Monitoring Middleware"]
API --> RN1
API --> WT1
API --> WU1
RN1 --> PM
WT1 --> PM
WU1 --> PM
```

**Diagram sources**
- [benchmark.py:58-111](file://api/routes/benchmark.py#L58-L111)
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)

**Section sources**
- [benchmark.py:58-111](file://api/routes/benchmark.py#L58-L111)

## Detailed Component Analysis

### Rust Microbenchmarks
- CLI benchmark: Direct SIMD execution without Python overhead, measuring throughput and latency per operation.
- Pure Rust benchmark: Original vs fast approximations for Grover probability to demonstrate algorithmic optimization.
- SIMD benchmark: Native SIMD performance measurement for omega_core SIMD kernels.
- Three-tier validation: End-to-end verification of analytical collapse, hardware collapse, and log-scalar normalization.

```mermaid
flowchart TD
Start(["Start Benchmark"]) --> Prepare["Prepare Arrays<br/>Targets, Probs, Xs, Ys"]
Prepare --> Warmup["Warmup Call"]
Warmup --> Loop{"Iterations"}
Loop --> |Run| SIMDCall["process_omega_batch_simd(...)"]
SIMDCall --> Loop
Loop --> |Done| Stop(["Compute Metrics"])
```

**Diagram sources**
- [cli_bench.rs:29-84](file://core/benchmark/src/bin/cli_bench.rs#L29-L84)
- [simd_bench.rs:29-56](file://core/benchmark/src/bin/simd_bench.rs#L29-L56)

**Section sources**
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)
- [pure_rust_bench.rs:1-122](file://core/benchmark/src/bin/pure_rust_bench.rs#L1-L122)
- [simd_bench.rs:1-70](file://core/benchmark/src/bin/simd_bench.rs#L1-L70)
- [three_tier_test.rs:1-198](file://core/benchmark/src/bin/three_tier_test.rs#L1-L198)

### Criterion-Based Benchmarks
- SIMD Performance: Configurable qubits and batch sizes, throughput tracking, and black-box protection against optimization.
- Unitarity Verification: Validates preservation of x² + y² = 1 across varying sizes.
- Arena Memory Management: Initialization, reset, and allocation benchmarks.
- Parallel SIMD (optional): Rayon-based parallel execution across batches.

```mermaid
sequenceDiagram
participant C as "Criterion"
participant F as "process_omega_batch_simd"
participant D as "Data Vectors"
C->>D : "Prepare targets/probs/xs/ys"
C->>F : "Iterate benchmark"
F-->>C : "Results (black-box)"
C->>C : "Aggregate stats, throughput"
```

**Diagram sources**
- [simd_bench.rs:10-61](file://core/omega_core_src/benches/simd_bench.rs#L10-L61)

**Section sources**
- [simd_bench.rs:1-173](file://core/omega_core_src/benches/simd_bench.rs#L1-L173)

### Python Native Extension Benchmarks
- Native extension throughput: Iteration counts, time, and per-op metrics across sizes.
- Phase 1 validation: Multi-test suite including single-target, batch, unsafe batch, large batch, determinism, and precision verification with target achievement and improvement metrics.

```mermaid
flowchart TD
PStart(["Start Native Benchmark"]) --> Import["Import omega_core_native"]
Import --> Init["Initialize OmegaNativeEngine"]
Init --> Warmup["Warmup Runs"]
Warmup --> Loop["Loop N Iterations"]
Loop --> Measure["Measure Elapsed Time"]
Measure --> Report["Report Throughput and Per-op Time"]
```

**Diagram sources**
- [benchmark_native.py:12-52](file://core/native_extension/benchmark_native.py#L12-L52)
- [benchmark_phase1.py:12-160](file://core/native_extension/benchmark_phase1.py#L12-L160)

**Section sources**
- [benchmark_native.py:1-59](file://core/native_extension/benchmark_native.py#L1-L59)
- [benchmark_phase1.py:1-266](file://core/native_extension/benchmark_phase1.py#L1-L266)

### API Benchmark Routes and Middleware
- Full benchmark route: Executes all three tiers, collects ops/sec, unitarity checks, and best performance summary.
- Quick benchmark: Lightweight Rust-native benchmark with fallback to Python AmplitudeEngine.
- Specs route: Returns system specs and engine capabilities.
- Performance monitoring middleware: Collects request counts, response times, error rates, percentiles, and logs slow requests.

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "Benchmark Routes"
participant Tier1 as "Rust Native"
participant Tier2 as "WASM Log-Scalar"
participant Tier3 as "WASM Unlimited"
participant MW as "Performance Monitor"
Client->>API : "GET /benchmark"
API->>Tier1 : "run_batch(...)"
API->>Tier2 : "run(qubits=..., targets=...)"
API->>Tier3 : "run(qubits=..., targets=...)"
API->>API : "Unitarity checks"
API-->>Client : "BenchmarkResponse"
API->>MW : "Record metrics"
```

**Diagram sources**
- [benchmark.py:58-111](file://api/routes/benchmark.py#L58-L111)
- [performance_monitor.py:117-151](file://api/middleware/performance_monitor.py#L117-L151)

**Section sources**
- [benchmark.py:1-276](file://api/routes/benchmark.py#L1-L276)
- [performance_monitor.py:1-170](file://api/middleware/performance_monitor.py#L1-L170)

### End-to-End Performance Tests
- Speed tests: Single execution, million operations, scalability, and WASM bridge regression thresholds.
- Load testing: Locust-based scenarios for baseline, normal, peak, and stress testing with CSV export.

```mermaid
flowchart TD
LStart(["Locust Start"]) --> Users["Spawn Users"]
Users --> Tasks["Execute Tasks"]
Tasks --> Health["Health Check"]
Tasks --> Jobs["List/Create/Get Jobs"]
Tasks --> Bench["POST /compute/benchmark"]
Tasks --> Metrics["GET /metrics"]
Bench --> Results["CSV Export"]
Metrics --> Results
```

**Diagram sources**
- [load_test_locust.py:42-194](file://tests/performance/load_test_locust.py#L42-L194)

**Section sources**
- [test_speed.py:1-144](file://tests/performance/test_speed.py#L1-L144)
- [load_test_locust.py:1-243](file://tests/performance/load_test_locust.py#L1-L243)

## Dependency Analysis
The benchmarking stack integrates Rust microbenchmarks, Criterion benches, Python native extension benchmarks, API routes, and middleware. API routes orchestrate engine execution and unitarity checks, while middleware captures production metrics for trend analysis.

```mermaid
graph LR
CR["Criterion SIMD Bench"] --> ORG["omega_core"]
RB["Rust CLI/SIMD Bench"] --> ORG
PY["Python Native Bench"] --> ORG
API["API Benchmark Routes"] --> ORG
MW["Performance Monitor"] --> API
ET["E2E Tests"] --> API
```

**Diagram sources**
- [simd_bench.rs:10-61](file://core/omega_core_src/benches/simd_bench.rs#L10-L61)
- [cli_bench.rs:42-73](file://core/benchmark/src/bin/cli_bench.rs#L42-L73)
- [benchmark_native.py:17-29](file://core/native_extension/benchmark_native.py#L17-L29)
- [benchmark.py:62-111](file://api/routes/benchmark.py#L62-L111)
- [performance_monitor.py:117-151](file://api/middleware/performance_monitor.py#L117-L151)

**Section sources**
- [benchmark.py:58-111](file://api/routes/benchmark.py#L58-L111)
- [performance_monitor.py:95-170](file://api/middleware/performance_monitor.py#L95-L170)

## Performance Considerations
- Latency profiling: Use time.perf_counter for precise wall-clock timing; ensure warmup runs before measurements.
- Throughput analysis: Compute ops/sec and per-op time; normalize across batch sizes to assess scaling.
- Resource utilization: Track CPU, memory, and SIMD instruction usage; leverage Criterion’s statistical summaries.
- Statistical significance: Run multiple iterations and report mean, median, and percentiles; guard against regressions with conservative thresholds.
- Determinism and correctness: Enforce unitarity checks (x² + y² = 1) and deterministic outputs across repeated runs.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Engine unavailability: API routes gracefully degrade and mark unavailable engines; verify import paths and environment availability.
- Slow requests: Middleware logs slow requests above threshold; inspect endpoint-specific metrics and error rates.
- Regression detection: WASM bridge tests enforce minimum throughput thresholds; adjust baselines conservatively for CI environments.
- Determinism checks: Unit tests verify mathematical correctness and deterministic outputs; failures indicate numerical instability or incorrect batching.

**Section sources**
- [benchmark.py:62-111](file://api/routes/benchmark.py#L62-L111)
- [performance_monitor.py:144-149](file://api/middleware/performance_monitor.py#L144-L149)
- [test_speed.py:103-128](file://tests/performance/test_speed.py#L103-L128)
- [integration_tests.rs:63-101](file://core/benchmark/tests/integration_tests.rs#L63-L101)

## Conclusion
The A.B.S.O.L.U.T.E. platform employs a comprehensive benchmarking framework spanning Rust microbenchmarks, Criterion benches, Python native extension validations, and API-driven end-to-end testing. The three-tier engine architecture enables rigorous performance validation, correctness guarantees, and continuous monitoring. By combining latency profiling, throughput analysis, and statistical regression detection, teams can maintain high performance and reliability across evolving workloads.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### Benchmark Suite Structure
- CLI benchmarks: Direct SIMD execution without Python overhead.
- Pure Rust benchmarks: Algorithmic optimizations and approximation accuracy.
- SIMD benchmarks: Native SIMD performance and arena memory management.
- Three-tier validation: Analytical collapse, hardware collapse, and log-scalar normalization.
- Criterion benches: Automated statistical benchmarking with throughput and parallel modes.
- Python native benchmarks: Native extension throughput, scaling, determinism, and precision.
- API benchmark routes: Full three-tier benchmarking with unitarity and determinism checks.
- Performance middleware: Production metrics collection and slow request logging.

**Section sources**
- [cli_bench.rs:1-143](file://core/benchmark/src/bin/cli_bench.rs#L1-L143)
- [pure_rust_bench.rs:1-122](file://core/benchmark/src/bin/pure_rust_bench.rs#L1-L122)
- [simd_bench.rs:1-70](file://core/benchmark/src/bin/simd_bench.rs#L1-L70)
- [three_tier_test.rs:1-198](file://core/benchmark/src/bin/three_tier_test.rs#L1-L198)
- [simd_bench.rs:1-173](file://core/omega_core_src/benches/simd_bench.rs#L1-L173)
- [benchmark_native.py:1-59](file://core/native_extension/benchmark_native.py#L1-L59)
- [benchmark_phase1.py:1-266](file://core/native_extension/benchmark_phase1.py#L1-L266)
- [benchmark.py:1-276](file://api/routes/benchmark.py#L1-L276)
- [performance_monitor.py:1-170](file://api/middleware/performance_monitor.py#L1-L170)

### Guidelines for Writing Performance Tests
- Test data generation: Use realistic distributions and edge cases; avoid exact zeros/ones to prevent numerical artifacts.
- Statistical analysis: Report mean, median, p95/p99 response times; compare against historical baselines.
- Regression detection: Establish conservative thresholds; account for CI variance; track trends over time.
- Comparative benchmarking: Execute identical workloads across engines; normalize results; highlight trade-offs (throughput vs precision).
- Continuous monitoring: Integrate middleware metrics; export to Prometheus/Grafana; set alerts for performance degradation.

[No sources needed since this section provides general guidance]