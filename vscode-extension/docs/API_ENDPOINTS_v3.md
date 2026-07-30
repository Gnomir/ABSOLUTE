# A.B.S.O.L.U.T.E. API Endpoint Reference v3.0.0

**Complete API documentation for VS Code Extension v3.0.0**

**Base URL:** `http://localhost:8000`  
**Authentication:** `X-License-Key` header required for all endpoints except `/health`  
**Content-Type:** `application/json`

---

## Table of Contents

1. [System Endpoints](#system-endpoints)
2. [Core Computing](#core-computing)
3. [Mathematical Tools (P0+P1+P2)](#mathematical-tools)
4. [Climate Module](#climate-module)
5. [Pharma Module](#pharma-module)
6. [Government Module](#government-module)
7. [Defense Module](#defense-module)
8. [Energy Grid Module](#energy-grid-module)
9. [UIT Module](#uit-module)
10. [Industrial Modules](#industrial-modules)
11. [Error Responses](#error-responses)

---

## System Endpoints

### Health Check

**GET** `/health`

Check system health status. **No authentication required.**

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "engine": "initialized",
  "kernel": "initialized",
  "websocket_connections": 0,
  "timestamp": 1778705694.787454,
  "redis": {
    "status": "healthy",
    "mode": "redis",
    "fallback_enabled": false,
    "connected_clients": 2,
    "used_memory": "1.24M",
    "total_keys": 12
  },
  "kernel_stats": {
    "total_computations": 0,
    "active_sessions": 0,
    "error_rate": 0.0,
    "resource_status": "normal"
  }
}
```

**VS Code Command:** `absolute.showHealth`

---

## Core Computing

### Compute Amplitude

**POST** `/api/v1/compute/amplitude`

Compute quantum amplitude amplification for given qubit count.

**Headers:**
```
X-License-Key: your-license-key
Content-Type: application/json
```

**Request Body:**
```json
{
  "qubits": 1000
}
```

**Response:**
```json
{
  "qubits": 1000,
  "probability": 0.973456,
  "amplitude_x": 0.707106,
  "amplitude_y": 0.707106,
  "dominant_amplitude": 0.973456,
  "engine": "rust_native",
  "ops_per_second": 271700000,
  "complexity": "O(1)",
  "execution_time_ms": 0.0037
}
```

**VS Code Command:** `absolute.computeSelection`

---

### Run Benchmark

**POST** `/api/v1/benchmark`

Run performance benchmark across all three engines.

**Request Body:**
```json
{
  "qubits_list": [100, 1000, 10000],
  "iterations": 10
}
```

**Response:**
```json
{
  "benchmarks": [
    {
      "engine": "rust_native",
      "qubits": 1000,
      "ops_per_sec": 271700000,
      "execution_time_ms": 0.0037,
      "complexity": "O(1)"
    },
    {
      "engine": "wasm_log_scalar",
      "qubits": 1000000,
      "ops_per_sec": 2200000,
      "execution_time_ms": 0.45,
      "complexity": "O(1)"
    }
  ]
}
```

**VS Code Command:** `absolute.runBenchmark`

---

## Mathematical Tools

### Poincaré Disk (P1)

**GET** `/api/v1/math/poincare/{qubits}`

Select optimal quantum engine based on hyperbolic geometry.

**Path Parameters:**
- `qubits` (integer): Number of qubits

**Response:**
```json
{
  "qubits": 2048,
  "hyperbolic_radius": 0.9642,
  "regime": "wasm_log_scalar",
  "selected_engine": "WASM Log-Scalar",
  "formula": "R(2048) = tanh(2.002) = 0.9642"
}
```

**VS Code Command:** `absolute.computePoincare`

---

### Ricci Flow (P2)

**POST** `/api/v1/math/ricci/smooth`

Smooth energy landscapes for protein folding optimization.

**Request Body:**
```json
{
  "grid_size": [20, 20],
  "max_iterations": 100,
  "convergence_tol": 1e-6,
  "learning_rate": 0.01
}
```

**Response:**
```json
{
  "grid_size": [20, 20],
  "iterations": 100,
  "convergence": true,
  "initial_variance": 0.234567,
  "final_variance": 0.029876,
  "variance_reduction": 87.26
}
```

**VS Code Command:** `absolute.computeRicci`

---

### Riemann Sphere (P2)

**POST** `/api/v1/math/riemann/gradient`

Compute stable VQE gradients near North Pole (ε = 0).

**Request Body:**
```json
{
  "epsilon": 0.0,
  "theta": 0.5
}
```

**Response:**
```json
{
  "epsilon": 0.0,
  "theta": 0.5,
  "gradient": 0.123456,
  "chart": "North Pole",
  "continuity": "C∞ (smooth)",
  "full_gradient": 0.123456
}
```

**VS Code Command:** `absolute.computeRiemann`

---

## Climate Module

### Climate Disaster Prediction

**POST** `/api/v1/climate/predict`

Predict climate disasters with quantum-enhanced accuracy.

**Request Body:**
```json
{
  "region": "gulf_stream",
  "horizon_hours": 72,
  "disaster_types": ["hurricane", "flood", "wildfire"],
  "resolution_km": 5.0,
  "confidence_threshold": 0.97,
  "performance_priority": "accuracy",
  "qubits": 512
}
```

**Response:**
```json
{
  "result": {
    "request_id": "req_123",
    "region": "gulf_stream",
    "horizon_hours": 72,
    "risk_assessments": [
      {
        "disaster_type": "hurricane",
        "probability": 0.673,
        "confidence": 0.97,
        "risk_level": "HIGH",
        "early_warning_hours": 48,
        "recommended_action": "Evacuate coastal areas",
        "timestamp": 1778705694
      }
    ],
    "bounding_oracle_latency_ms": 12.3,
    "spatial_search_latency_ms": 8.7,
    "total_sensors_processed": 15000,
    "timestamp": 1778705694
  }
}
```

**VS Code Commands:**
- `absolute.computeClimatePrediction`
- `absolute.computeOceanTurbulence`
- `absolute.computeUrbanHeat`

---

### Ocean Turbulence Analysis

**POST** `/api/v1/climate/ocean-turbulence`

Detect vortex formations and turbulence patterns.

**Request Body:**
```json
{
  "location": {"lat": 25.5, "lon": -70.3},
  "depth_m": 100,
  "sensor_count": 5000,
  "qubits": 256
}
```

**Response:**
```json
{
  "result": {
    "region": {"lat": 25.5, "lon": -70.3},
    "spiral_deviation": 0.0234,
    "phi_resonance": 1.618,
    "turbulence_intensity": 3.45,
    "anomaly_detected": false,
    "vortex_center": null,
    "vortex_radius_km": 0,
    "rotation_speed_ms": 0,
    "timestamp": 1778705694
  }
}
```

---

### Urban Heat Island Analysis

**POST** `/api/v1/climate/urban-heat`

Optimize tree planting to reduce urban heat.

**Request Body:**
```json
{
  "city_name": "New York City",
  "city_area_km2": 100,
  "population": 1000000,
  "budget_usd": 5000000,
  "green_zones": 150,
  "target_trees": 2000,
  "qubits": 128
}
```

**Response:**
```json
{
  "result": {
    "city_name": "New York City",
    "current_heat_index": 8.7,
    "optimized_heat_index": 6.2,
    "heat_reduction_pct": 28.7,
    "recommended_planting_sites": [
      {"lat": 40.7128, "lon": -74.0060, "priority": "HIGH", "trees": 500}
    ],
    "voronoi_cells_count": 150,
    "hexagonal_symmetry_score": 0.94,
    "estimated_cost_usd": 4500000,
    "lives_impacted": 1000000,
    "timestamp": 1778705694
  }
}
```

---

## Pharma Module

### Drug Screening

**POST** `/api/v1/pharma/screen`

Screen compounds for drug candidates.

**Request Body:**
```json
{
  "compounds": [
    {
      "id": "compound_1",
      "molecular_weight": 300.0,
      "logp": 2.5,
      "hbd": 2,
      "hba": 5,
      "rotatable_bonds": 3
    }
  ],
  "target_protein": "ACE2",
  "binding_threshold_kcal": -7.0
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "compounds_screened": 1000,
    "qubits_used": 1000,
    "hits": [
      {
        "id": "compound_042",
        "binding_energy_kcal_mol": -9.2,
        "lipinski_compliant": true,
        "drug_likeness_score": 0.94
      }
    ],
    "hit_rate_pct": 12.3,
    "best_binding_energy": -9.2,
    "avg_screening_time_us": 234.5,
    "computation_time_ms": 45.6
  }
}
```

**VS Code Commands:**
- `absolute.computePharmaScreen`
- `absolute.computeProteinFold`
- `absolute.computeVQE`

---

### Protein Folding

**POST** `/api/v1/pharma/fold`

Predict 3D protein structure.

**Request Body:**
```json
{
  "sequence_length": 100,
  "qubits": 1000
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "sequence_length": 100,
    "qubits_used": 1000,
    "folding_energy": -234.56,
    "rmsd_angstrom": 2.3,
    "confidence_score": 0.947,
    "computation_time_ms": 123.4
  }
}
```

---

### VQE Electronic Structure

**POST** `/api/v1/pharma/vqe`

Compute molecular electronic structure.

**Request Body:**
```json
{
  "qubits": 128,
  "molecule": "H2O",
  "optimizer": "gradient_descent"
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "qubits_used": 128,
    "energy_eigenvalue": -74.962341,
    "iterations": 45,
    "convergence": true,
    "energy_gap": 0.003421,
    "fidelity": 0.9987,
    "computation_time_ms": 234.5
  }
}
```

---

## Government Module

### Budget Optimization

**POST** `/api/v1/government/budget`

Optimize budget allocation across departments.

**Request Body:**
```json
{
  "departments": [
    {
      "department": "Ministry of Health",
      "current_allocation": 100.0,
      "min_required": 50.0,
      "priority_score": 7.0,
      "efficiency_score": 6.0
    }
  ],
  "total_budget": 1000,
  "optimization_target": "balanced"
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "departments_count": 10,
    "total_budget": 1000,
    "qubits_used": 1000,
    "optimization_score": 0.94,
    "budget_efficiency_gain_pct": 15.3,
    "equity_index": 0.92,
    "waste_reduction_pct": 8.7,
    "computation_time_ms": 67.8
  }
}
```

**VS Code Commands:**
- `absolute.optimizeBudget`
- `absolute.detectFraud`
- `absolute.optimizeUrban`
- `absolute.dispatchEmergency`

---

### Fraud Detection

**POST** `/api/v1/government/audit`

Detect anomalies in procurement records.

**Request Body:**
```json
{
  "records": [
    {
      "record_id": "proc_1",
      "price": 100000,
      "bidders": 3,
      "award_time_days": 30,
      "category": "infrastructure"
    }
  ],
  "sensitivity": "high"
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "records_analyzed": 500,
    "qubits_used": 500,
    "flagged_count": 23,
    "total_flagged_value": 12345678,
    "corruption_risk_index": 7.8,
    "computation_time_ms": 89.2
  }
}
```

---

### Urban Planning

**POST** `/api/v1/government/urban`

Optimize infrastructure maintenance.

**Request Body:**
```json
{
  "nodes": [
    {
      "node_id": "node_1",
      "node_type": "bridge",
      "capacity": 1000,
      "current_load": 800,
      "condition": 0.7
    }
  ],
  "population": 1000000,
  "goals": ["safety", "efficiency"],
  "budget": 500
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "nodes_analyzed": 100,
    "qubits_used": 100,
    "overloaded_nodes": 12,
    "computation_time_ms": 45.6
  }
}
```

---

### Emergency Dispatch

**POST** `/api/v1/government/emergency`

Optimize emergency response dispatch.

**Request Body:**
```json
{
  "units": [
    {
      "unit_id": "unit_1",
      "unit_type": "ambulance",
      "lat": 50.45,
      "lon": 30.52,
      "status": "available",
      "response_time_min": 5
    }
  ],
  "incidents": [
    {
      "incident_id": "inc_1",
      "incident_type": "medical",
      "severity": 4,
      "lat": 50.46,
      "lon": 30.53,
      "people_affected": 5
    }
  ]
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "units_count": 20,
    "incidents_count": 10,
    "qubits_used": 100,
    "dispatch_plan": [
      {
        "incident_id": "inc_001",
        "incident_type": "medical",
        "severity": 5,
        "assigned_unit": "unit_007",
        "distance_km": 2.1,
        "est_response_time_min": 3.2,
        "priority": "CRITICAL"
      }
    ],
    "unassigned_incidents": [],
    "response_efficiency_score": 0.94,
    "avg_response_time_min": 4.2,
    "critical_incidents": 2,
    "computation_time_ms": 78.9
  }
}
```

---

## Defense Module

### Threat Detection

**POST** `/api/v1/defense/threat`

Detect network threats and attack patterns.

**Request Body:**
```json
{
  "events": [
    {
      "event_id": "evt_1",
      "source_ip": "192.168.1.100",
      "dest_port": 443,
      "protocol": "TCP",
      "bytes_transferred": 5000,
      "duration_ms": 1000,
      "packets_per_sec": 100,
      "is_encrypted": true
    }
  ],
  "analysis_depth": "deep"
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "events_analyzed": 1000,
    "qubits_used": 1000,
    "threats_detected": 47,
    "threat_level": "HIGH",
    "detection_confidence_pct": 97.3,
    "computation_time_ms": 123.4
  }
}
```

**VS Code Commands:**
- `absolute.detectThreats`
- `absolute.analyzeIntelligence`
- `absolute.assessCrypto`

---

### Intelligence Analysis

**POST** `/api/v1/defense/intel`

Analyze intelligence sources for patterns.

**Request Body:**
```json
{
  "sources": [
    {
      "source_id": "src_1",
      "type": "signals",
      "content": "intelligence_data",
      "confidence": 0.8
    }
  ]
}
```

**Response:**
```json
{
  "result": {
    "patterns_identified": 7,
    "confidence_score": 0.87
  }
}
```

---

### Crypto Vulnerability Assessment

**POST** `/api/v1/defense/crypto`

Assess cryptographic algorithms for post-quantum security.

**Request Body:**
```json
{
  "algorithms": [
    {"algorithm": "RSA", "key_size": 2048}
  ]
}
```

**Response:**
```json
{
  "result": {
    "overall_risk_score": "MEDIUM"
  }
}
```

---

## Energy Grid Module

### Energy Grid Optimization

**POST** `/api/v1/energy/grid/optimize`

Optimize grid load balancing and renewable integration.

**Request Body:**
```json
{
  "nodes": [
    {
      "node_id": "node_1",
      "node_type": "substation",
      "current_load_mw": 50.0,
      "capacity_mw": 100.0,
      "renewable_pct": 30.0
    }
  ],
  "optimization_goal": "balanced"
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "nodes_optimized": 100,
    "qubits_used": 100,
    "load_balance_score": 94.7,
    "renewable_integration_pct": 67.3,
    "cost_savings_usd": 123456.78,
    "peak_reduction_pct": 23.4,
    "grid_stability_index": 0.96,
    "computation_time_ms": 89.2
  }
}
```

**VS Code Commands:**
- `absolute.optimizeEnergyGrid`
- `absolute.benchmarkEnergyGrid`

---

### Energy Grid Benchmark

**POST** `/api/v1/energy/grid/benchmark`

Benchmark grid optimization performance.

**Request Body:**
```json
{
  "iterations": 10,
  "node_sizes": [10, 100, 1000]
}
```

---

## UIT Module

### UIT Synthesis

**POST** `/api/v1/uit/synthesize`

Synthesize Universal Inverse Transducer.

**Request Body:**
```json
{
  "input_channels": 8,
  "output_channels": 8,
  "transformation_type": "optimal"
}
```

**Response:**
```json
{
  "result": {
    "status": "success",
    "quantum_engine": "rust_native",
    "input_channels": 8,
    "output_channels": 8,
    "qubits_used": 100,
    "efficiency_score": 0.9997,
    "inverse_error": 1.23e-12,
    "transduction_gain": 24.5,
    "computation_time_ms": 34.5
  }
}
```

**VS Code Commands:**
- `absolute.synthesizeUIT`
- `absolute.benchmarkUIT`

---

### UIT Benchmark

**POST** `/api/v1/uit/benchmark`

Benchmark UIT performance.

**Request Body:**
```json
{
  "iterations": 10,
  "channel_sizes": [4, 8, 16, 32]
}
```

---

## Industrial Modules (Legacy)

### Logistics

**POST** `/api/v1/logistics/route`

Optimize delivery routes.

**VS Code Command:** `absolute.computeLogistics`

---

### Finance

**POST** `/api/v1/finance/portfolio`

Optimize investment portfolio.

**VS Code Command:** `absolute.computeFinance`

---

## Error Responses

### 400 Bad Request
```json
{
  "error": "Invalid request",
  "message": "Qubits must be positive integer"
}
```

### 401 Unauthorized
```json
{
  "error": "License key required",
  "message": "Please provide X-License-Key header with your request"
}
```

### 403 Forbidden
```json
{
  "error": "Invalid or expired license",
  "message": "License key is not valid or has expired. Please contact support."
}
```

### 404 Not Found
```json
{
  "error": "Not found",
  "message": "Endpoint does not exist"
}
```

### 500 Internal Server Error
```json
{
  "error": "Internal server error",
  "message": "An unexpected error occurred"
}
```

---

## Quick Reference

| Module | Endpoints | Commands |
|--------|-----------|----------|
| System | 1 | 1 |
| Core | 2 | 2 |
| Math P0+P1+P2 | 3 | 3 |
| Climate | 3 | 3 |
| Pharma | 3 | 3 |
| Government | 4 | 4 |
| Defense | 3 | 3 |
| Energy Grid | 2 | 2 |
| UIT | 2 | 2 |
| Industrial | 2 | 2 |
| **TOTAL** | **25** | **29** |

---

**Version:** 3.0.0  
**Last Updated:** 2026-05-13  
**Author:** Chief Architect  
**Classification:** RESTRICTED - State Property of Ukraine
