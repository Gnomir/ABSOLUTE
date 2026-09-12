# Engine Interface Specifications

<cite>
**Referenced Files in This Document**
- [kernel/engine_router.py](file://kernel/engine_router.py)
- [kernel/types.py](file://kernel/types.py)
- [kernel/core_processor.py](file://kernel/core_processor.py)
- [api/routes/_engine_shared.py](file://api/routes/_engine_shared.py)
- [api/routes/compute.py](file://api/routes/compute.py)
- [engines/wasm_bridge.py](file://engines/wasm_bridge.py)
- [engines/vita_engine.py](file://engines/vita_engine.py)
- [core/amplitude_engine.py](file://core/amplitude_engine.py)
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

## Introduction
This document specifies the engine interface contracts and lifecycle for the A.B.S.O.L.U.T.E. platform. It defines the required interface methods, abstract base classes, and contract requirements that custom engines must implement. It explains the engine lifecycle from initialization through execution to cleanup, details the data structures used for input/output (ComputationResult, EngineSelection, and shared engine capabilities), documents the engine registration process with the EngineRouter, and outlines interface inheritance patterns, method signatures, parameter validation requirements, error handling, return value formatting, state management, thread safety considerations, and resource cleanup procedures.

## Project Structure
The engine ecosystem spans several modules:
- Kernel orchestration and routing: EngineRouter, CoreProcessor, shared types
- API integration: EngineShared utilities, compute routes
- Engines: WASM bridge, VITA engine, amplitude engine
- Types and contracts: EngineType, EngineSelection, ComputationResult, ValidationResult, ResourceStatus

```mermaid
graph TB
subgraph "API Layer"
A["FastAPI Routes<br/>compute.py"]
B["_engine_shared.py"]
end
subgraph "Kernel"
C["CoreProcessor"]
D["EngineRouter"]
E["types.py"]
end
subgraph "Engines"
F["WASMBridgeEngine"]
G["VITAEngine"]
H["AmplitudeEngine"]
end
A --> B
A --> C
C --> D
C --> E
D --> E
B --> F
B --> H
C --> F
C --> H
G --> B
```

**Diagram sources**
- [api/routes/compute.py:1-643](file://api/routes/compute.py#L1-L643)
- [api/routes/_engine_shared.py:1-393](file://api/routes/_engine_shared.py#L1-L393)
- [kernel/core_processor.py:1-531](file://kernel/core_processor.py#L1-L531)
- [kernel/engine_router.py:1-269](file://kernel/engine_router.py#L1-L269)
- [kernel/types.py:1-170](file://kernel/types.py#L1-L170)
- [engines/wasm_bridge.py:1-550](file://engines/wasm_bridge.py#L1-L550)
- [engines/vita_engine.py:1-360](file://engines/vita_engine.py#L1-L360)
- [core/amplitude_engine.py:1-291](file://core/amplitude_engine.py#L1-L291)

**Section sources**
- [kernel/engine_router.py:1-269](file://kernel/engine_router.py#L1-L269)
- [kernel/types.py:1-170](file://kernel/types.py#L1-L170)
- [kernel/core_processor.py:1-531](file://kernel/core_processor.py#L1-L531)
- [api/routes/_engine_shared.py:1-393](file://api/routes/_engine_shared.py#L1-L393)
- [api/routes/compute.py:1-643](file://api/routes/compute.py#L1-L643)
- [engines/wasm_bridge.py:1-550](file://engines/wasm_bridge.py#L1-L550)
- [engines/vita_engine.py:1-360](file://engines/vita_engine.py#L1-L360)
- [core/amplitude_engine.py:1-291](file://core/amplitude_engine.py#L1-L291)

## Core Components
- EngineType: Enumerates available engines (RUST_NATIVE, WASM_LOG_TENSOR, WASM_UNLIMITED_SOVEREIGN).
- EngineSelection: Encapsulates routing decision metadata (engine, max_qubits, expected_ops_per_sec, complexity, reason).
- ComputationResult: Standardized result format for computation outcomes.
- EngineRouter: Selects the optimal engine based on qubit count, performance priority, and precision requirements.
- CoreProcessor: Orchestrates license validation, resource checks, engine selection, execution, session tracking, monitoring, and error handling.
- _engine_shared: Provides shared engine utilities, singleton WASM engine, LRU-cached Rust engine, circuit breaker, and capability constants.

Key shared constants and thresholds:
- RUST_NATIVE_MAX_QUBITS: 1,023
- WASM_LOG_TENSOR_MAX_QUBITS: 5,000,000,000
- WASM_UNLIMITED_MAX_QUBITS: 18,446,744,073,709,551,615

**Section sources**
- [kernel/types.py:15-169](file://kernel/types.py#L15-L169)
- [kernel/engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [kernel/core_processor.py:124-328](file://kernel/core_processor.py#L124-L328)
- [api/routes/_engine_shared.py:123-163](file://api/routes/_engine_shared.py#L123-L163)

## Architecture Overview
The engine interface architecture follows a layered design:
- API routes accept requests and delegate to CoreProcessor.
- CoreProcessor validates license, checks resources, selects engine, executes computation, tracks sessions, monitors performance, and aggregates results.
- EngineRouter encapsulates routing logic and thresholds.
- _engine_shared provides shared engine instances and utilities.
- Engines implement the execution contracts and expose standardized methods.

```mermaid
sequenceDiagram
participant Client as "Client"
participant API as "FastAPI compute.py"
participant Core as "CoreProcessor"
participant Router as "EngineRouter"
participant Shared as "_engine_shared"
participant Eng as "Selected Engine"
Client->>API : "POST /api/v1/compute/jobs"
API->>Core : "process(qubits, targets, license)"
Core->>Core : "validate license"
Core->>Core : "check resources"
Core->>Router : "select_engine(qubits, priority)"
Router-->>Core : "EngineSelection"
Core->>Shared : "get engine instance(s)"
Shared-->>Core : "engine(s)"
Core->>Eng : "execute computation"
Eng-->>Core : "engine results"
Core->>Core : "record metrics, update session"
Core-->>API : "ComputationResult"
API-->>Client : "JobResponse"
```

**Diagram sources**
- [api/routes/compute.py:229-397](file://api/routes/compute.py#L229-L397)
- [kernel/core_processor.py:124-328](file://kernel/core_processor.py#L124-L328)
- [kernel/engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [api/routes/_engine_shared.py:235-311](file://api/routes/_engine_shared.py#L235-L311)

## Detailed Component Analysis

### Engine Selection and Routing
EngineRouter implements the selection logic:
- Primary threshold-based selection using RUST_NATIVE_MAX_QUBITS and WASM_LOG_TENSOR_MAX_QUBITS.
- Performance priority overrides: "speed" prefers Rust Native; "accuracy" may force Log-Scalar for qubits > IEEE 754 mantissa bits.
- Returns EngineSelection with metadata for downstream orchestration.

```mermaid
flowchart TD
Start(["select_engine(qubits, precision, priority)"]) --> CheckQubits["Compare against thresholds"]
CheckQubits --> |qubits <= RUST_MAX| RustSel["Select RUST_NATIVE"]
CheckQubits --> |RUST_MAX < qubits <= WASM_MAX| WasmLT["Select WASM_LOG_TENSOR"]
CheckQubits --> |qubits > WASM_MAX| WasmUnlim["Select WASM_UNLIMITED"]
RustSel --> Priority["Apply performance priority"]
WasmLT --> Priority
WasmUnlim --> Priority
Priority --> Speed{"priority == 'speed'?"}
Speed --> |Yes| ForceRust["Force RUST_NATIVE if applicable"]
Speed --> |No| Accuracy{"priority == 'accuracy'?"}
Accuracy --> |Yes| ForceLogTensor["Force WASM_LOG_TENSOR if qubits > 53"]
Accuracy --> |No| Balanced["Use balanced selection"]
ForceRust --> Decision["Build EngineSelection"]
ForceLogTensor --> Decision
Balanced --> Decision
Decision --> Record["Record history and stats"]
Record --> End(["Return EngineSelection"])
```

**Diagram sources**
- [kernel/engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)

**Section sources**
- [kernel/engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [kernel/types.py:90-107](file://kernel/types.py#L90-L107)

### Engine Contracts and Interfaces
Custom engines must implement a consistent interface to integrate with the platform. The following methods and contracts are required:

- Method signature: run(qubits: int, targets: List[float] | np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]
  - Purpose: Execute batch computation for given qubits and targets.
  - Returns: (probabilities, shadow_amplitudes, light_amplitudes) as NumPy arrays.
  - Validation: Inputs must be validated for shape, dtype, and finite values; negative targets should be clamped; NaN/Inf replaced with safe defaults.
  - Chunking: For large batches, implement chunked processing to fit cache and avoid memory pressure.
  - Zero-copy: Prefer zero-copy memory access where possible; otherwise, ensure proper memory management and avoid leaks.
  - Fallbacks: Provide fallback execution paths when WASM/SIMD are unavailable; return placeholder results with warnings when appropriate.

- Method signature: compute(qubits: int, targets: List[float] | np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]
  - Purpose: Alias for run() to ensure API compatibility across engines.
  - Contract: Same validation, chunking, and fallback semantics as run().

- Method signature: get_max_qubits() -> int
  - Purpose: Report maximum supported qubit count for the engine.
  - Contract: Return engine-specific limit aligned with thresholds.

- Method signature: get_zero_copy_stats() -> dict
  - Purpose: Expose zero-copy operation statistics (allocations, fallbacks, errors).
  - Contract: Return a copy of internal stats for monitoring.

- Method signature: reset_arena() -> None
  - Purpose: Reset arena before batch processing.
  - Contract: No syscalls; O(1) operation.

- Method signature: get_arena_stats() -> Tuple[int, int, int]
  - Purpose: Retrieve arena usage (peak, total, current).
  - Contract: Return tuple of integers; return zeros if SIMD not initialized.

- Lifecycle hooks:
  - Initialization: initialize_wasm(wasm_path: str = "omega_core.wasm") -> None
    - Purpose: Initialize WASM runtime and cache function references.
    - Contract: Handle ImportError gracefully; set simd_initialized flag; cache function references to avoid per-call overhead.
  - Cleanup: None required for zero-copy engines; ensure memory buffers are released when returning results.

- Thread safety:
  - Use locks where necessary (e.g., RLock for shared resources).
  - Avoid global mutable state; rely on module-level caches and singletons managed by _engine_shared.

- Error handling:
  - Validate inputs early; raise ValueError for invalid parameters.
  - Catch engine-specific exceptions and wrap them with contextual information.
  - Return structured error metadata in results for diagnostics.

- State management:
  - Maintain minimal internal state; rely on shared caches and singletons.
  - Track performance metrics and fallback counters for observability.

Concrete implementation examples:
- WASMBridgeEngine.run(): Implements validation, chunking, zero-copy memory access, fallbacks, and arena management.
- WASMBridgeEngine.compute(): Alias to run().
- WASMBridgeEngine.initialize_wasm(): Initializes WASM runtime and caches function references.
- WASMBridgeEngine.reset_arena()/get_arena_stats(): Arena lifecycle and monitoring.
- VITAEngine.fold_protein(): Demonstrates parameter validation, caching, concurrent execution limits, and result formatting.
- AmplitudeEngine.run(): Analytical computation with threshold handling and determinism verification.

**Section sources**
- [engines/wasm_bridge.py:167-550](file://engines/wasm_bridge.py#L167-L550)
- [engines/vita_engine.py:120-360](file://engines/vita_engine.py#L120-L360)
- [core/amplitude_engine.py:117-186](file://core/amplitude_engine.py#L117-L186)

### Engine Registration and Selection Criteria
- Centralized thresholds: RUST_NATIVE_MAX_QUBITS and WASM_LOG_TENSOR_MAX_QUBITS are exported from kernel.types and imported by EngineRouter and _engine_shared to ensure consistency.
- Priority handling:
  - "speed": Prefer RUST_NATIVE when qubits <= RUST_MAX.
  - "accuracy": Force WASM_LOG_TENSOR when qubits > IEEE 754 mantissa bits (53) to bypass float64 precision limits.
  - "balanced": Use threshold-based selection.
- Selection metadata: EngineSelection includes engine type, max_qubits, expected_ops_per_sec, complexity, and reason for selection.

**Section sources**
- [kernel/types.py:90-118](file://kernel/types.py#L90-L118)
- [kernel/engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [api/routes/_engine_shared.py:125-128](file://api/routes/_engine_shared.py#L125-L128)

### Data Structures for Input/Output
- EngineSelection: engine, max_qubits, expected_ops_per_sec, complexity, reason.
- ComputationResult: success, engine_used, qubits_processed, execution_time_ms, ops_per_sec, results, metadata, error.
- ValidationResult: is_valid, tier, max_qubits, session_token, session_expires_at, hardware_id, error.
- ResourceStatus: cpu_percent, memory_percent, memory_used_mb, memory_total_mb, active_sessions, queued_computations, status.

These structures standardize communication between components and ensure consistent error reporting and metrics collection.

**Section sources**
- [kernel/types.py:110-155](file://kernel/types.py#L110-L155)

### Engine Lifecycle
- Initialization:
  - CoreProcessor.initialize(): Initializes license orchestrator, resource manager, engine router, monitor, session manager, and error handler.
  - WASMBridgeEngine.initialize_wasm(): Initializes WASM runtime and caches function references.
  - _engine_shared: Provides module-level caching for Rust and WASM engines to avoid repeated initialization costs.
- Execution:
  - CoreProcessor.process(): Orchestrates license validation, resource checks, engine selection, computation execution, session tracking, and performance monitoring.
  - _engine_shared._amplitude(): Routes to appropriate engine based on thresholds and returns standardized results.
- Cleanup:
  - WASM engines manage arena memory; reset_arena() and proper buffer releases minimize leaks.
  - Zero-copy engines return copies of results to break references to WASM memory.

**Section sources**
- [kernel/core_processor.py:86-123](file://kernel/core_processor.py#L86-L123)
- [engines/wasm_bridge.py:114-162](file://engines/wasm_bridge.py#L114-L162)
- [api/routes/_engine_shared.py:171-231](file://api/routes/_engine_shared.py#L171-L231)

### Interface Inheritance Patterns
- Engines implement a common interface with methods run(), compute(), get_max_qubits(), reset_arena(), get_arena_stats(), and get_zero_copy_stats().
- WASMBridgeEngine demonstrates a concrete implementation with zero-copy memory access and SIMD optimization.
- VITAEngine composes the shared amplitude computation via _engine_shared._amplitude() and adds domain-specific logic.
- AmplitudeEngine provides an analytical engine for smaller qubit counts and high-precision calculations.

```mermaid
classDiagram
class EngineInterface {
+run(qubits, targets) Tuple
+compute(qubits, targets) Tuple
+get_max_qubits() int
+reset_arena() void
+get_arena_stats() Tuple
+get_zero_copy_stats() dict
}
class WASMBridgeEngine {
+initialize_wasm(wasm_path)
+run(...)
+compute(...)
+get_max_qubits()
+reset_arena()
+get_arena_stats()
+get_zero_copy_stats()
}
class VITAEngine {
+fold_protein(sequence) Dict
+calculate_binding_energy(mol1, mol2) float
+simulate_molecular_dynamics(config, time_steps) List
+run(...)
}
class AmplitudeEngine {
+run() float
+get_performance_metrics() Dict
+verify_determinism(runs) Dict
+calculate_amplitude_high_precision(num_qubits, precision) str
}
EngineInterface <|.. WASMBridgeEngine
EngineInterface <|.. VITAEngine
EngineInterface <|.. AmplitudeEngine
```

**Diagram sources**
- [engines/wasm_bridge.py:17-550](file://engines/wasm_bridge.py#L17-L550)
- [engines/vita_engine.py:77-360](file://engines/vita_engine.py#L77-L360)
- [core/amplitude_engine.py:25-291](file://core/amplitude_engine.py#L25-L291)

## Dependency Analysis
- CoreProcessor depends on EngineRouter, LicenseOrchestrator, ResourceManager, KernelMonitor, SessionManager, and ErrorHandler.
- EngineRouter depends on kernel.types for thresholds and uses BoundedList for history and stats.
- _engine_shared depends on kernel.types for thresholds and provides module-level caches for engines.
- Engines depend on external libraries (wasmtime, numpy, threading) and internal shared utilities.

```mermaid
graph TB
Core["CoreProcessor"] --> Router["EngineRouter"]
Core --> Types["kernel.types"]
Core --> Shared["_engine_shared"]
Router --> Types
Shared --> Types
Shared --> WASM["WASMBridgeEngine"]
Shared --> Rust["OmegaNativeEngine (via LRU cache)"]
VITA["VITAEngine"] --> Shared
WASM --> Numpy["numpy"]
WASM --> Threading["threading"]
```

**Diagram sources**
- [kernel/core_processor.py:65-84](file://kernel/core_processor.py#L65-L84)
- [kernel/engine_router.py:21-26](file://kernel/engine_router.py#L21-L26)
- [api/routes/_engine_shared.py:222-230](file://api/routes/_engine_shared.py#L222-L230)
- [engines/wasm_bridge.py:40-84](file://engines/wasm_bridge.py#L40-L84)

**Section sources**
- [kernel/core_processor.py:65-84](file://kernel/core_processor.py#L65-L84)
- [kernel/engine_router.py:21-26](file://kernel/engine_router.py#L21-L26)
- [api/routes/_engine_shared.py:222-230](file://api/routes/_engine_shared.py#L222-L230)
- [engines/wasm_bridge.py:40-84](file://engines/wasm_bridge.py#L40-L84)

## Performance Considerations
- Zero-copy memory access: WASMBridgeEngine minimizes data copies by writing to WASM memory and reading back efficiently.
- SIMD optimization: Enable SIMD128 where available to improve throughput.
- Chunked processing: Large batches are processed in chunks to fit cache and avoid memory pressure.
- Caching: Module-level caches for WASM and Rust engines reduce initialization overhead.
- Deterministic performance: AmplitudeEngine provides O(1) deterministic computation with high precision for large qubit counts.

[No sources needed since this section provides general guidance]

## Troubleshooting Guide
Common issues and resolutions:
- WASM initialization failures: Check for ImportError and handle fallbacks; verify wasm_path and permissions.
- Arena allocation failures: Validate minimum buffer sizes and handle allocation errors gracefully.
- Concurrency bottlenecks: Use semaphores or thread pools to limit concurrent execution; monitor cache hits and misses.
- Precision problems: For qubits > 53, ensure Log-Scalar engine is selected to bypass IEEE 754 float64 limits.
- Circuit breaker activation: When engines degrade, the circuit breaker prevents cascading failures; monitor failure timestamps and cooldown periods.

**Section sources**
- [engines/wasm_bridge.py:114-162](file://engines/wasm_bridge.py#L114-L162)
- [engines/wasm_bridge.py:220-321](file://engines/wasm_bridge.py#L220-L321)
- [api/routes/_engine_shared.py:47-114](file://api/routes/_engine_shared.py#L47-L114)

## Conclusion
The A.B.S.O.L.U.T.E. engine interface specifications define a robust, standards-based framework for integrating custom engines. By adhering to the documented contracts, validation requirements, and lifecycle procedures, developers can implement engines that seamlessly integrate with the platform’s routing, orchestration, and monitoring systems. The use of shared thresholds, standardized data structures, and consistent error handling ensures reliability, performance, and maintainability across the engine ecosystem.