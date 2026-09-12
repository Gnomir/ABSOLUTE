# Engine Router System

<cite>
**Referenced Files in This Document**
- [engine_router.py](file://kernel/engine_router.py)
- [types.py](file://kernel/types.py)
- [bounded_collections.py](file://utils/bounded_collections.py)
- [core_processor.py](file://kernel/core_processor.py)
- [amplitude_engine.py](file://core/amplitude_engine.py)
- [test_engine_router.py](file://tests/unit/test_engine_router.py)
- [monitor.py](file://kernel/monitor.py)
- [resource_manager.py](file://kernel/resource_manager.py)
- [session_manager.py](file://kernel/session_manager.py)
- [license_orchestrator.py](file://kernel/license_orchestrator.py)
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
The Engine Router System is the intelligent decision-making layer that selects the optimal computational engine for quantum amplitude calculations based on benchmark-verified thresholds, performance priorities, and precision requirements. It routes computations to one of three engines:
- Rust Native Engine: Maximum performance for small/medium qubit counts (N ≤ 1,023)
- WASM Log-Scalar Engine: Large-scale computations with logarithmic representation (N ≤ 5,000,000,000)
- WASM Unlimited Engine: Extremely large qubit counts with symbolic representation (N > 5,000,000,000)

The system incorporates IEEE 754 floating-point precision mathematics, ensuring accuracy beyond the limits of standard double-precision arithmetic while maintaining O(1) computational complexity.

## Project Structure
The Engine Router System resides in the kernel module and integrates with several supporting components:

```mermaid
graph TB
subgraph "Kernel Layer"
ER[EngineRouter]
Types[Types & Constants]
Monitor[KernelMonitor]
RM[ResourceManager]
end
subgraph "Utility Layer"
BL[BoundedList]
BD[BoundedDict]
end
subgraph "Core Engines"
AN[AbsoluteOrchestrator]
AE[AmplitudeEngine]
WS[WASM Bridge]
end
subgraph "Support Services"
LO[LicenseOrchestrator]
SM[SessionManager]
EH[ErrorHandler]
end
ER --> Types
ER --> BL
ER --> Monitor
ER --> RM
ER --> LO
ER --> SM
ER --> EH
ER --> AN
ER --> AE
ER --> WS
BL --> BD
```

**Diagram sources**
- [engine_router.py:44-269](file://kernel/engine_router.py#L44-L269)
- [types.py:15-170](file://kernel/types.py#L15-L170)
- [bounded_collections.py:255-335](file://utils/bounded_collections.py#L255-L335)

**Section sources**
- [engine_router.py:1-269](file://kernel/engine_router.py#L1-L269)
- [types.py:1-170](file://kernel/types.py#L1-L170)

## Core Components

### EngineRouter Class
The EngineRouter is the central intelligence that makes routing decisions based on multiple factors:

```mermaid
classDiagram
class EngineRouter {
-BoundedList _routing_history
-Dict _engine_stats
+select_engine(qubit_count, precision_required, performance_priority) EngineSelection
+route(qubit_count, performance_priority) EngineSelection
+get_engine_info(engine) Dict
+get_routing_history() list
+get_engine_stats() Dict
+clear_history() void
}
class EngineSelection {
+EngineType engine
+int max_qubits
+int expected_ops_per_sec
+string complexity
+string reason
}
class BoundedList {
+int max_size
+append(item) void
+copy() List
+get_stats() Dict
}
EngineRouter --> EngineSelection : "creates"
EngineRouter --> BoundedList : "uses"
```

**Diagram sources**
- [engine_router.py:44-269](file://kernel/engine_router.py#L44-L269)
- [types.py:110-118](file://kernel/types.py#L110-L118)
- [bounded_collections.py:255-335](file://utils/bounded_collections.py#L255-L335)

### Benchmark-Verified Performance Thresholds
The system operates on empirically verified performance thresholds established through rigorous benchmarking:

| Engine Type | Qubit Range | Expected Ops/Sec | Complexity | Description |
|-------------|-------------|------------------|------------|-------------|
| Rust Native | N ≤ 1,023 | 271,739,157 | O(1) | Maximum performance for small/medium qubits |
| WASM Log-Scalar | 1,024 ≤ N ≤ 5,000,000,000 | 2,177,226 | O(1) | Logarithmic representation for large qubits |
| WASM Unlimited | N > 5,000,000,000 | 2,177,226 | O(1) | Symbolic representation for extreme qubits |

**Section sources**
- [engine_router.py:10-13](file://kernel/engine_router.py#L10-L13)
- [engine_router.py:54-57](file://kernel/engine_router.py#L54-L57)
- [types.py:90-107](file://kernel/types.py#L90-L107)

## Architecture Overview

```mermaid
sequenceDiagram
participant Client as "Client Request"
participant Core as "CoreProcessor"
participant License as "LicenseOrchestrator"
participant Router as "EngineRouter"
participant Monitor as "KernelMonitor"
participant Engine as "Selected Engine"
Client->>Core : process(qubits, targets, license)
Core->>License : validate(license_key)
License-->>Core : ValidationResult
Core->>Router : select_engine(qubits, priority)
Router->>Router : Apply threshold logic
Router->>Router : Apply performance override
Router-->>Core : EngineSelection
Core->>Engine : Execute computation
Engine-->>Core : ComputationResult
Core->>Monitor : record_computation()
Monitor-->>Core : Performance stats
Core-->>Client : ComputationResult
```

**Diagram sources**
- [core_processor.py:124-328](file://kernel/core_processor.py#L124-L328)
- [engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [monitor.py:44-100](file://kernel/monitor.py#L44-L100)

## Detailed Component Analysis

### Intelligent Routing Algorithm
The routing algorithm implements a multi-factor decision tree:

```mermaid
flowchart TD
Start([Start Routing]) --> CheckQubits["Check Qubit Count"]
CheckQubits --> Q1{"N ≤ 1,023?"}
Q1 --> |Yes| RustNative["Select Rust Native"]
Q1 --> |No| Q2{"N ≤ 5,000,000,000?"}
Q2 --> |Yes| WasmLogTensor["Select WASM Log-Scalar"]
Q2 --> |No| WasmUnlimited["Select WASM Unlimited"]
RustNative --> CheckPriority["Check Performance Priority"]
WasmLogTensor --> CheckPriority
WasmUnlimited --> CheckPriority
CheckPriority --> Priority{"Priority?"}
Priority --> |Speed| SpeedOverride["Force Rust Native"]
Priority --> |Accuracy| AccuracyCheck["Check IEEE 754 Limits"]
Priority --> |Balanced| Balanced["Use Threshold Selection"]
AccuracyCheck --> AccCheck{"N > 53?"}
AccCheck --> |Yes| ForceLogTensor["Force WASM Log-Scalar"]
AccCheck --> |No| Balanced
SpeedOverride --> Record["Record Decision"]
ForceLogTensor --> Record
Balanced --> Record
Record --> End([Return EngineSelection])
```

**Diagram sources**
- [engine_router.py:77-164](file://kernel/engine_router.py#L77-L164)
- [engine_router.py:124-147](file://kernel/engine_router.py#L124-L147)

### IEEE 754 Precision Thresholds
The system incorporates mathematical precision considerations based on IEEE 754 double-precision floating-point standards:

```mermaid
flowchart TD
Start([Precision Check]) --> CheckMantissa["Check Float64 Mantissa Bits"]
CheckMantissa --> Mantissa{"Mantissa Bits = 53"}
Mantissa --> Calc2N["Calculate 2^N"]
Calc2N --> Overflow{"Overflow Occurs?"}
Overflow --> |Yes| LogTensor["Use Log-Scalar Engine"]
Overflow --> |No| DirectCalc["Use Direct Calculation"]
LogTensor --> Record["Record Precision Decision"]
DirectCalc --> Record
Record --> End([Return Precision Strategy])
```

**Diagram sources**
- [engine_router.py:28-37](file://kernel/engine_router.py#L28-L37)
- [engine_router.py:135-146](file://kernel/engine_router.py#L135-L146)

### Engine Selection Class
The EngineSelection data structure encapsulates routing decisions:

| Field | Type | Description |
|-------|------|-------------|
| engine | EngineType | Selected computational engine |
| max_qubits | int | Maximum qubits supported by engine |
| expected_ops_per_sec | int | Expected operations per second |
| complexity | str | Computational complexity notation |
| reason | str | Human-readable justification |

**Section sources**
- [types.py:110-118](file://kernel/types.py#L110-L118)
- [engine_router.py:98-122](file://kernel/engine_router.py#L98-L122)

### Routing History Tracking
The system maintains bounded historical records using BoundedList:

```mermaid
classDiagram
class BoundedList {
+int max_size
+append(item) void
+extend(items) void
+copy() List
+get_stats() Dict
}
class EngineRouter {
-BoundedList _routing_history
-Dict _engine_stats
+get_routing_history() list
+get_engine_stats() Dict
+clear_history() void
}
EngineRouter --> BoundedList : "uses"
```

**Diagram sources**
- [bounded_collections.py:255-335](file://utils/bounded_collections.py#L255-L335)
- [engine_router.py:69](file://kernel/engine_router.py#L69)
- [engine_router.py:240-255](file://kernel/engine_router.py#L240-L255)

**Section sources**
- [bounded_collections.py:255-335](file://utils/bounded_collections.py#L255-L335)
- [engine_router.py:69](file://kernel/engine_router.py#L69)
- [engine_router.py:240-269](file://kernel/engine_router.py#L240-L269)

## Dependency Analysis

```mermaid
graph TB
subgraph "Engine Router Dependencies"
ER[EngineRouter]
ET[EngineType]
ES[EngineSelection]
BL[BoundedList]
end
subgraph "External Dependencies"
PS[psutil]
TH[Threading]
TM[Time]
end
subgraph "Integration Points"
CP[CoreProcessor]
LO[LicenseOrchestrator]
RM[ResourceManager]
MON[KernelMonitor]
end
ER --> ET
ER --> ES
ER --> BL
ER --> PS
ER --> TH
ER --> TM
CP --> ER
CP --> LO
CP --> RM
CP --> MON
```

**Diagram sources**
- [engine_router.py:18-41](file://kernel/engine_router.py#L18-L41)
- [core_processor.py:24-33](file://kernel/core_processor.py#L24-L33)

**Section sources**
- [engine_router.py:18-41](file://kernel/engine_router.py#L18-L41)
- [core_processor.py:24-33](file://kernel/core_processor.py#L24-L33)

## Performance Considerations

### Memory Management
The system employs bounded collections to prevent memory exhaustion:
- BoundedList with maximum size 10,000 entries
- Automatic eviction of oldest entries
- Thread-safe operations with RLock
- O(1) append complexity using deque with maxlen

### Computational Complexity
All routing operations maintain O(1) complexity:
- Threshold comparisons are constant-time
- Dictionary lookups are O(1) average-case
- BoundedList operations are O(1)
- Memory allocation is bounded by configuration

### Performance Optimization Strategies
1. **Centralized Thresholds**: Single source of truth for all routing constants
2. **Bounded Memory**: Prevents unbounded growth in routing history
3. **Thread Safety**: Lock-based synchronization for concurrent access
4. **Early Termination**: Short-circuit evaluation in routing logic

**Section sources**
- [bounded_collections.py:273-290](file://utils/bounded_collections.py#L273-L290)
- [engine_router.py:65-75](file://kernel/engine_router.py#L65-L75)

## Troubleshooting Guide

### Common Routing Scenarios

| Scenario | Input Values | Expected Output | Reasoning |
|----------|--------------|-----------------|-----------|
| Small Qubits | N = 100, Priority = Balanced | Rust Native | Within threshold, maximum performance |
| Medium Qubits | N = 2,000, Priority = Speed | Rust Native | Speed priority overrides threshold |
| Large Qubits | N = 6,000,000,000, Priority = Balanced | WASM Unlimited | Exceeds Log-Scalar threshold |
| High Precision | N = 100, Priority = Accuracy | WASM Log-Scalar | Ensures IEEE 754 accuracy |

### Debugging Tools and Monitoring

```mermaid
flowchart TD
Start([Debug Request]) --> CheckHistory["Check Routing History"]
CheckHistory --> CheckStats["Check Engine Stats"]
CheckStats --> CheckThresholds["Verify Thresholds"]
CheckThresholds --> CheckPrecision["Validate Precision Logic"]
CheckPrecision --> CheckPerformance["Monitor Performance"]
CheckHistory --> HistoryFound{"History Found?"}
HistoryFound --> |Yes| AnalyzeHistory["Analyze Historical Patterns"]
HistoryFound --> |No| EnableLogging["Enable Debug Logging"]
CheckStats --> StatsFound{"Stats Available?"}
StatsFound --> |Yes| Distribution["Check Usage Distribution"]
StatsFound --> |No| Recalculate["Recalculate Statistics"]
CheckPerformance --> Latency["Check Latency Metrics"]
Latency --> Throughput["Check Throughput"]
Throughput --> Errors["Check Error Rates"]
```

**Diagram sources**
- [engine_router.py:240-269](file://kernel/engine_router.py#L240-L269)
- [monitor.py:101-145](file://kernel/monitor.py#L101-L145)

### Monitoring Approaches
1. **Routing History**: Track all routing decisions with qubit counts and outcomes
2. **Engine Statistics**: Monitor usage distribution and total routings
3. **Performance Metrics**: Track actual vs expected operations per second
4. **Error Analysis**: Monitor routing failures and precision issues

**Section sources**
- [engine_router.py:240-269](file://kernel/engine_router.py#L240-L269)
- [monitor.py:101-145](file://kernel/monitor.py#L101-L145)

## Conclusion
The Engine Router System provides a robust, mathematically-grounded approach to computational engine selection. By combining benchmark-verified thresholds, IEEE 754 precision considerations, and performance priority overrides, it ensures optimal computational resource allocation while maintaining system stability through bounded memory management and comprehensive monitoring capabilities.

The system's design prioritizes:
- Mathematical correctness through IEEE 754-aware precision handling
- Performance optimization with O(1) complexity routing
- Scalability through bounded memory structures
- Reliability through comprehensive error handling and monitoring

This architecture enables seamless scaling from small quantum simulations to extremely large-scale computations while maintaining predictable performance characteristics and resource utilization.