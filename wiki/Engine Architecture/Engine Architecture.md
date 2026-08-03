# Engine Architecture

<cite>
**Referenced Files in This Document**
- [engine_router.py](file://kernel/engine_router.py)
- [types.py](file://kernel/types.py)
- [amplitude_engine.py](file://core/amplitude_engine.py)
- [log_tensor.py](file://core/log_tensor.py)
- [wasm_bridge.py](file://engines/wasm_bridge.py)
- [vita_engine.py](file://engines/vita_engine.py)
- [resource_manager.py](file://kernel/resource_manager.py)
- [license_orchestrator.py](file://kernel/license_orchestrator.py)
- [session_manager.py](file://kernel/session_manager.py)
- [orchestrator.py](file://core/orchestrator.py)
- [phase_engine.py](file://core/phase_engine.py)
- [README.md](file://README.md)
- [Dockerfile](file://Dockerfile)
- [THREE_ENGINE_SPECIFICATION.md](file://license_server/docs/THREE_ENGINE_SPECIFICATION.md)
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
This document describes the three-tier engine system of A.B.S.O.L.U.T.E. as a deterministic, O(1)-complexity platform that bypasses traditional quantum simulation constraints. The system comprises:
- Rust Native Engine (OmegaNativeEngine): O(1) performance for small/medium qubit counts with native acceleration.
- WASM Log-Scalar Engine: O(1) scalable engine for large qubit ranges using logarithmic representations.
- WASM Unlimited Engine: O(1) sovereign engine for extremely large-scale computations.

It documents engine selection logic, performance thresholds, resource management, licensing integration, and deployment topology, along with mathematical foundations and system context diagrams.

## Project Structure
The engine architecture spans several modules:
- Kernel: routing, licensing, resource management, session management.
- Core: amplitude engine, log-scalar math, orchestrator, phase engine.
- Engines: WASM bridge and specialized engines (e.g., VITA).
- API and deployment: FastAPI gateway, Docker, monitoring stack.

```mermaid
graph TB
subgraph "API Layer"
GW["FastAPI Gateway"]
end
subgraph "Kernel"
ER["EngineRouter"]
LO["LicenseOrchestrator"]
RM["ResourceManager"]
SM["SessionManager"]
end
subgraph "Core Engines"
AE["AmplitudeEngine (Python fallback)"]
LT["LogTensorArchitecture"]
OR["AbsoluteOrchestrator (WASM control plane)"]
PE["PhaseEngine"]
end
subgraph "WASM Engines"
WB["WASMBridgeEngine"]
VE["VITAEngine"]
end
GW --> ER
GW --> LO
GW --> RM
GW --> SM
ER --> WB
ER --> AE
WB --> OR
AE --> LT
OR --> PE
VE --> ER
```

**Diagram sources**
- [engine_router.py:44-164](file://kernel/engine_router.py#L44-L164)
- [types.py:15-107](file://kernel/types.py#L15-L107)
- [amplitude_engine.py:25-134](file://core/amplitude_engine.py#L25-L134)
- [log_tensor.py:21-84](file://core/log_tensor.py#L21-L84)
- [wasm_bridge.py:17-171](file://engines/wasm_bridge.py#L17-L171)
- [vita_engine.py:77-115](file://engines/vita_engine.py#L77-L115)
- [resource_manager.py:38-102](file://kernel/resource_manager.py#L38-L102)
- [license_orchestrator.py:28-90](file://kernel/license_orchestrator.py#L28-L90)
- [session_manager.py:66-127](file://kernel/session_manager.py#L66-L127)
- [orchestrator.py:19-62](file://core/orchestrator.py#L19-L62)

**Section sources**
- [README.md:66-114](file://README.md#L66-L114)
- [Dockerfile:1-50](file://Dockerfile#L1-L50)

## Core Components
- EngineRouter: selects the optimal engine based on qubit count, performance priority, and precision requirements, with centralized thresholds and routing history.
- AmplitudeEngine: O(1) amplitude amplification with analytical formulas, determinism guarantees, and high-precision fallback via Rust native extension.
- LogTensorArchitecture: logarithmic representation enabling O(1) computation beyond IEEE 754 limits.
- WASMBridgeEngine: zero-copy memory access to WASM core, SIMD128 optimization, and fallback strategies.
- AbsoluteOrchestrator: WASM control plane integrating topology, math, and SIMD for hardware collapse demonstrations.
- LicenseOrchestrator: license validation, caching, hardware binding, and qubit limit enforcement.
- ResourceManager: CPU/memory/session/queue monitoring with predictive scaling and contention detection.
- SessionManager: bounded, HMAC-signed sessions with anomaly and health scoring.
- PhaseEngine: complementary phase-space operations for QFT/QPE and related transforms.

**Section sources**
- [engine_router.py:44-164](file://kernel/engine_router.py#L44-L164)
- [types.py:15-107](file://kernel/types.py#L15-L107)
- [amplitude_engine.py:25-134](file://core/amplitude_engine.py#L25-L134)
- [log_tensor.py:21-84](file://core/log_tensor.py#L21-L84)
- [wasm_bridge.py:17-171](file://engines/wasm_bridge.py#L17-L171)
- [vita_engine.py:77-115](file://engines/vita_engine.py#L77-L115)
- [resource_manager.py:38-102](file://kernel/resource_manager.py#L38-L102)
- [license_orchestrator.py:28-90](file://kernel/license_orchestrator.py#L28-L90)
- [session_manager.py:66-127](file://kernel/session_manager.py#L66-L127)
- [orchestrator.py:19-62](file://core/orchestrator.py#L19-L62)
- [phase_engine.py:30-70](file://core/phase_engine.py#L30-L70)

## Architecture Overview
The system routes computations through a central EngineRouter that evaluates qubit count, performance priority, and precision needs against benchmark-verified thresholds. Licensing and resource constraints further refine selection. The WASM bridge enables zero-copy memory transfers and SIMD acceleration, while the Rust native extension provides the highest throughput for smaller qubit ranges.

```mermaid
sequenceDiagram
participant Client as "Client"
participant Gateway as "API Gateway"
participant Router as "EngineRouter"
participant License as "LicenseOrchestrator"
participant Resource as "ResourceManager"
participant Engine as "Selected Engine"
Client->>Gateway : "Compute request (qubits, targets, priority)"
Gateway->>License : "Validate license and qubit limit"
License-->>Gateway : "ValidationResult"
Gateway->>Resource : "Check availability"
Resource-->>Gateway : "ResourceStatus"
Gateway->>Router : "Select engine (qubits, priority)"
Router-->>Gateway : "EngineSelection"
Gateway->>Engine : "Execute computation"
Engine-->>Gateway : "Result"
Gateway-->>Client : "Response"
```

**Diagram sources**
- [engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [license_orchestrator.py:91-176](file://kernel/license_orchestrator.py#L91-L176)
- [resource_manager.py:104-134](file://kernel/resource_manager.py#L104-L134)
- [wasm_bridge.py:167-321](file://engines/wasm_bridge.py#L167-L321)

## Detailed Component Analysis

### EngineRouter: Selection Logic and Thresholds
- Primary driver: qubit count with centralized thresholds.
- Overrides: performance priority ("speed", "accuracy", "balanced") and IEEE 754 precision considerations.
- Routing history and engine statistics for observability.
- Centralized thresholds exported from kernel.types to prevent duplication and inconsistencies.

```mermaid
flowchart TD
Start(["select_engine(qubits, precision, priority)"]) --> CheckQubits["Compare qubits against thresholds"]
CheckQubits --> |<= RUST_NATIVE_MAX| Rust["Select Rust Native"]
CheckQubits --> |<= WASM_LOG_TENSOR_MAX| LogTensor["Select WASM Log-Scalar"]
CheckQubits --> |> WASM_LOG_TENSOR_MAX| Unlimited["Select WASM Unlimited"]
Rust --> PriorityCheck{"Priority == 'speed'?"}
PriorityCheck --> |Yes| ReturnRust["Return Rust Native"]
PriorityCheck --> |No| AccCheck{"Priority == 'accuracy'?"}
AccCheck --> |Yes| IEEE754["Check IEEE 754 precision threshold"]
IEEE754 --> |> 53| LogTensorAcc["Select WASM Log-Scalar for accuracy"]
IEEE754 --> |<= 53| ReturnRust
AccCheck --> |No| Balanced["Balanced selection"]
LogTensorAcc --> ReturnLogTensor["Return WASM Log-Scalar"]
Balanced --> ReturnLogTensor
Unlimited --> ReturnUnlimited["Return WASM Unlimited"]
```

**Diagram sources**
- [engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [types.py:90-107](file://kernel/types.py#L90-L107)

**Section sources**
- [engine_router.py:44-164](file://kernel/engine_router.py#L44-L164)
- [types.py:54-107](file://kernel/types.py#L54-L107)

### AmplitudeEngine: O(1) Deterministic Amplification
- Analytical formulas replace iterative methods; variance = 0.0.
- Thresholds: rejects beyond 1023 qubits in Python engine; uses high-precision Rust fallback for larger scales.
- Performance verification and determinism checks included.

```mermaid
classDiagram
class AmplitudeEngine {
+int qubit_count
+bool enable_simd
+int precision
+run() float
+get_performance_metrics() Dict
+verify_determinism(runs) Dict
+calculate_amplitude_high_precision(num_qubits, precision) str
}
```

**Diagram sources**
- [amplitude_engine.py:25-134](file://core/amplitude_engine.py#L25-L134)

**Section sources**
- [amplitude_engine.py:25-134](file://core/amplitude_engine.py#L25-L134)

### LogTensorArchitecture: IEEE 754 Bypass
- Log-representation of amplitudes to avoid overflow and maintain precision for large qubit counts.
- Safe dimension access and precision metrics.

```mermaid
classDiagram
class LogTensorArchitecture {
+int qubit_count
+float _log_dimension
+int dimension
+compute_log_amplitudes() np.ndarray
+get_precision_metrics() dict
}
```

**Diagram sources**
- [log_tensor.py:21-84](file://core/log_tensor.py#L21-L84)

**Section sources**
- [log_tensor.py:21-124](file://core/log_tensor.py#L21-L124)

### WASMBridgeEngine: Zero-Copy SIMD Access
- Zero-copy memory access via arena allocation and direct memory views.
- SIMD128 optimization, fallbacks, and chunked processing for large batches.
- Engine capability queries and arena statistics.

```mermaid
sequenceDiagram
participant Caller as "Caller"
participant Bridge as "WASMBridgeEngine"
participant WASM as "WASM Core"
Caller->>Bridge : "run(qubits, targets)"
alt WASM available
Bridge->>WASM : "arena_alloc + write inputs"
Bridge->>WASM : "process_omega_batch_*"
WASM-->>Bridge : "outputs in memory"
Bridge->>Bridge : "read results + reset arena"
Bridge-->>Caller : "probs, xs, ys"
else Fallback
Bridge-->>Caller : "placeholder results or Python engine"
end
```

**Diagram sources**
- [wasm_bridge.py:167-321](file://engines/wasm_bridge.py#L167-L321)

**Section sources**
- [wasm_bridge.py:17-550](file://engines/wasm_bridge.py#L17-L550)

### VITAEngine: Quantum Chemistry Backend
- Uses A.B.S.O.L.U.T.E. engines for protein folding, binding energy, and molecular dynamics.
- Validates inputs, enforces limits, and caches results.

```mermaid
classDiagram
class VITAEngine {
+bool enable_simd
+dict _cache
+fold_protein(sequence) Dict
+calculate_binding_energy(mol1, mol2) float
+simulate_molecular_dynamics(config, time_steps) List
}
```

**Diagram sources**
- [vita_engine.py:77-360](file://engines/vita_engine.py#L77-L360)

**Section sources**
- [vita_engine.py:77-360](file://engines/vita_engine.py#L77-L360)

### AbsoluteOrchestrator: WASM Control Plane
- Demonstrates hardware collapse and high-dimensional computation using WASM SIMD.
- Enforces WASM memory limits to prevent DoS.

```mermaid
classDiagram
class AbsoluteOrchestrator {
+Store store
+Module module
+Instance instance
+execute_hardware_collapse(target_index, num_states) Dict
+run_high_dimensional_demo(qubits) Dict
}
```

**Diagram sources**
- [orchestrator.py:19-138](file://core/orchestrator.py#L19-L138)

**Section sources**
- [orchestrator.py:19-235](file://core/orchestrator.py#L19-L235)

### LicenseOrchestrator and SessionManager
- LicenseOrchestrator validates licenses, caches results, enforces qubit limits, and tracks usage.
- SessionManager manages HMAC-signed sessions, bounded storage, anomaly/health scoring, and license-based limits.

```mermaid
flowchart TD
A["LicenseOrchestrator.validate()"] --> B{"Cache hit?"}
B --> |Yes| C["Return cached ValidationResult"]
B --> |No| D["Validate with server"]
D --> E{"Valid?"}
E --> |Yes| F["Cache + return"]
E --> |No| G["Return invalid + error"]
```

**Diagram sources**
- [license_orchestrator.py:91-176](file://kernel/license_orchestrator.py#L91-L176)

**Section sources**
- [license_orchestrator.py:28-430](file://kernel/license_orchestrator.py#L28-L430)
- [session_manager.py:66-273](file://kernel/session_manager.py#L66-L273)

### PhaseEngine: Phase-Space Operations
- Complements amplitude computations with QFT/IQFT, phase shifts, Givens rotations, and measurement utilities.
- SoA memory layout for SIMD throughput.

```mermaid
classDiagram
class PhaseEngine {
+int n_qubits
+int N
+qft() PhaseEngine
+iqft() PhaseEngine
+phase_shift(phi) PhaseEngine
+givens_rotation(i, j, theta, phi) PhaseEngine
+measure() (int, float)
+measure_phase() (float, float)
}
```

**Diagram sources**
- [phase_engine.py:30-193](file://core/phase_engine.py#L30-L193)

**Section sources**
- [phase_engine.py:30-352](file://core/phase_engine.py#L30-L352)

## Dependency Analysis
- Centralized thresholds in kernel.types ensure consistent routing across modules.
- EngineRouter depends on types for thresholds and logs routing decisions.
- WASMBridgeEngine depends on wasmtime and uses cached function references to minimize overhead.
- LicenseOrchestrator integrates with license_server validation client and caches results.
- ResourceManager monitors system health and predicts bottlenecks for auto-scaling recommendations.

```mermaid
graph LR
Types["kernel/types.py"] --> ER["kernel/engine_router.py"]
ER --> WB["engines/wasm_bridge.py"]
ER --> AE["core/amplitude_engine.py"]
WB --> OR["core/orchestrator.py"]
LO["kernel/license_orchestrator.py"] --> ER
RM["kernel/resource_manager.py"] --> ER
SM["kernel/session_manager.py"] --> LO
AE --> LT["core/log_tensor.py"]
OR --> PE["core/phase_engine.py"]
```

**Diagram sources**
- [types.py:90-107](file://kernel/types.py#L90-L107)
- [engine_router.py:21-26](file://kernel/engine_router.py#L21-L26)
- [wasm_bridge.py:122-140](file://engines/wasm_bridge.py#L122-L140)
- [license_orchestrator.py:260-270](file://kernel/license_orchestrator.py#L260-L270)
- [resource_manager.py:33-34](file://kernel/resource_manager.py#L33-L34)
- [session_manager.py:40-41](file://kernel/session_manager.py#L40-L41)
- [amplitude_engine.py:219-224](file://core/amplitude_engine.py#L219-L224)
- [log_tensor.py:17-18](file://core/log_tensor.py#L17-L18)
- [orchestrator.py:16-16](file://core/orchestrator.py#L16-L16)
- [phase_engine.py:23-23](file://core/phase_engine.py#L23-L23)

**Section sources**
- [types.py:90-107](file://kernel/types.py#L90-L107)
- [engine_router.py:21-26](file://kernel/engine_router.py#L21-L26)
- [wasm_bridge.py:122-140](file://engines/wasm_bridge.py#L122-L140)
- [license_orchestrator.py:260-270](file://kernel/license_orchestrator.py#L260-L270)
- [resource_manager.py:33-34](file://kernel/resource_manager.py#L33-L34)
- [session_manager.py:40-41](file://kernel/session_manager.py#L40-L41)
- [amplitude_engine.py:219-224](file://core/amplitude_engine.py#L219-L224)
- [log_tensor.py:17-18](file://core/log_tensor.py#L17-L18)
- [orchestrator.py:16-16](file://core/orchestrator.py#L16-L16)
- [phase_engine.py:23-23](file://core/phase_engine.py#L23-L23)

## Performance Considerations
- Engine selection prioritizes O(1) complexity across all tiers, with throughput verified empirically:
  - Rust Native: up to 271M ops/sec (batch 10k).
  - WASM Log-Scalar: up to 9.9M ops/sec (batch 10k).
  - WASM Unlimited: scales with batch size.
- Batch dependency: WASM has fixed overhead per call; batching improves throughput.
- Predictive monitoring: ResourceManager forecasts trends and recommends auto-scaling actions.
- Memory efficiency: Log-Scalar uses O(log N) per target, enabling 7GB RAM to process hundreds of millions of targets.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
- Engine selection anomalies:
  - Verify qubit count against thresholds and performance priority.
  - Check routing history and engine statistics for imbalances.
- WASM initialization failures:
  - Ensure WASM runtime is available and arena exports are present.
  - Monitor zero-copy statistics and fallback triggers.
- License validation errors:
  - Confirm cache TTL and hardware ID binding.
  - Invalidate cache on license revocation.
- Resource contention:
  - Review CPU/memory thresholds and queue sizes.
  - Use bottleneck analysis to identify limiting factors.
- Session issues:
  - Validate HMAC-signed session IDs and enforce per-license session limits.
  - Audit anomaly and health scores for suspicious activity.

**Section sources**
- [engine_router.py:240-269](file://kernel/engine_router.py#L240-L269)
- [wasm_bridge.py:494-550](file://engines/wasm_bridge.py#L494-L550)
- [license_orchestrator.py:212-228](file://kernel/license_orchestrator.py#L212-L228)
- [resource_manager.py:568-605](file://kernel/resource_manager.py#L568-L605)
- [session_manager.py:575-620](file://kernel/session_manager.py#L575-L620)

## Conclusion
A.B.S.O.L.U.T.E. achieves O(1) quantum amplitude amplification across three specialized engines, each optimized for distinct qubit ranges and precision needs. Centralized thresholds, robust licensing, and resource management ensure reliable, scalable performance. The WASM bridge and Rust native extension deliver high throughput with zero-copy memory access and SIMD acceleration, while the Log-Scalar architecture bypasses IEEE 754 limitations for large-scale computations.

[No sources needed since this section summarizes without analyzing specific files]

## Appendices

### System Context Diagrams
- Engine selection by qubit range and precision:
```mermaid
graph TB
subgraph "Engine Selection"
A["qubits <= 1,023"] --> B["Rust Native"]
C["1,024 <= qubits <= 5,000,000,000"] --> D["WASM Log-Scalar"]
E["qubits > 5,000,000,000"] --> F["WASM Unlimited"]
end
```
- Mathematical framework and complexity:
```mermaid
graph TB
subgraph "Mathematical Foundation"
G["Analytical formulas"] --> H["O(1) complexity"]
I["Log-representation"] --> J["Bypass IEEE 754"]
K["Deterministic amplification"] --> L["Variance = 0.0"]
end
```

**Diagram sources**
- [engine_router.py:94-122](file://kernel/engine_router.py#L94-L122)
- [THREE_ENGINE_SPECIFICATION.md:29-35](file://license_server/docs/THREE_ENGINE_SPECIFICATION.md#L29-L35)
- [THREE_ENGINE_SPECIFICATION.md:150-175](file://license_server/docs/THREE_ENGINE_SPECIFICATION.md#L150-L175)

### Infrastructure and Deployment
- Containerized deployment with gunicorn workers inheriting WASM JIT via copy-on-write.
- Monitoring stack with Prometheus, Alertmanager, and Grafana dashboards.
- Production profiles for SSL and monitoring.

**Section sources**
- [README.md:635-697](file://README.md#L635-L697)
- [Dockerfile:666-677](file://Dockerfile#L666-L677)