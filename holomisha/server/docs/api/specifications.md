# API Endpoint Specifications

## Base URL
`http://localhost:8000` (default) or configured host/port

## Authentication
Most endpoints require authentication using JWT tokens. Include in headers:
```
Authorization: Bearer <token>
```

## API Version 1

### Root Endpoints

#### GET /
- **Description**: Server root endpoint
- **Response**: Server status and basic information
- **Success Response (200)**:
```json
{
  "status": "running",
  "version": "1.0.0",
  "features": {
    "dual_core": true,
    "linear_mathematics": true,
    "agents_active": 12
  },
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### GET /health
- **Description**: Health check endpoint
- **Response**: System health status
- **Success Response (200)**:
```json
{
  "status": "healthy",
  "dual_core_status": {
    "primary_core": "available",
    "fallback_core": "ready",
    "active_core": "rust"
  },
  "agents_status": {
    "total_agents": 12,
    "active_agents": 12,
    "last_mission_time": "2023-10-27T09:59:55Z"
  },
  "timestamp": "2023-10-27T10:00:00Z"
}
```

### Dual-Core Endpoints

#### GET /dual-core-status
- **Description**: Get status of both cores
- **Authentication**: Optional
- **Success Response (200)**:
```json
{
  "initialized": true,
  "primary_core": "rust",
  "rust_available": true,
  "python_available": true,
  "fallback_history_count": 0,
  "last_fallback": null,
  "four_foundations_status": {
    "zero_state_integrity_verified": true,
    "memory_safety_proof_verified": true,
    "logical_invariance_verified": true,
    "infinite_loop_immunity_verified": true
  },
  "dual_core_architecture": {
    "primary": "Rust (O(n) linear complexity)",
    "fallback": "Python (O(√N) complexity)",
    "automatic_failover": true,
    "mathematical_certainty": true
  },
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### POST /execute-command
- **Description**: Execute commands through dual-core engine
- **Request Body**:
```json
{
  "operation": "verification",
  "code_artifact": "string representation of code to verify",
  "verification_type": "formal|security|logic|enhanced|linear_mathematics",
  "complexity_target": "O(√N)"
}
```
- **Success Response (200)**:
```json
{
  "command_executed": true,
  "command_data": {
    "operation": "verification",
    "code_artifact": "string representation of code to verify",
    "verification_type": "formal",
    "complexity_target": "O(√N)"
  },
  "verification": {
    "verification_id": "uuid-string",
    "status": "completed",
    "result": {
      "verification_type": "enhanced_formal",
      "result": "verified",
      "proof_exists": true,
      "constraints_satisfied": true,
      "linear_mathematics_confirmed": true,
      "deterministic_certainty": true,
      "mathematical_proof_available": true,
      "details": "Enhanced formal verification passed: All safety properties verified using Linear Mathematics"
    },
    "duration_nanoseconds": 1234567,
    "timestamp": "2023-10-27T10:00:00Z",
    "engine_id": "python_fallback_engine",
    "optimization_level": "enhanced",
    "linear_mathematics_applied": true
  },
  "execution_timestamp": "2023-10-27T10:00:00Z"
}
```

### Linear Mathematics Endpoints

#### GET /v1/linear-math/
- **Description**: Linear Mathematics API root
- **Success Response (200)**:
```json
{
  "linear_mathematics_api": "active",
  "endpoints": [
    "/v1/linear-math/transform",
    "/v1/linear-math/solve-system",
    "/v1/linear-math/verification",
    "/v1/linear-math/coordinator-status",
    "/v1/linear-math/metrics"
  ],
  "features": {
    "o_sqrt_n_complexity": true,
    "deterministic_verification": true,
    "mathematical_certainty": true
  },
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### POST /v1/linear-math/transform
- **Description**: Execute linear transformations
- **Request Body**:
```json
{
  "input_vector": [1.0, 2.0, 3.0],
  "transformation_params": {
    "method": "standard",
    "precision": "high"
  }
}
```
- **Success Response (200)**:
```json
{
  "linear_math_metadata": {
    "operation_id": "uuid-string",
    "input_size": 3,
    "theoretical_complexity": "O(√N)",
    "transformation_applied": true,
    "mathematical_certainty": 0.95,
    "synergy_factor": 0.98
  },
  "verification": {
    "command_executed": true,
    "command_data": {
      "operation": "linear_transformation",
      "input_vector": [1.0, 2.0, 3.0],
      "params": {
        "method": "standard",
        "precision": "high"
      },
      "complexity_target": "O(√N)"
    },
    "verification": {
      "verification_id": "uuid-string",
      "status": "completed",
      "result": {
        "verification_type": "linear_mathematics_4d",
        "result": "verified",
        "linear_mathematics_applied": true,
        "deterministic_verification": true,
        "mathematical_proof_available": true,
        "verification_confidence": 0.95,
        "input_vector": [0.001, 0.0005, 0.8],
        "result_vector": [0.8015, 0.1905, 0.85],
        "properties_checked": ["safety", "memory_safety", "validity"],
        "property_results": {
          "safety": true,
          "memory_safety": true,
          "validity": true
        },
        "system_tolerance": 1e-10,
        "complexity_analysis": {
          "theoretical_complexity": "O(√N)",
          "actual_complexity_factor": 1.7320508075688772,
          "linear_transformation_applied": true,
          "deterministic_measurement_accuracy": 1.0
        },
        "four_pillars_verification": {
          "zero_state_integrity": {
            "verification_type": "zero_state_integrity",
            "verified": true,
            "mathematical_proof": {
              "initial_state_hash": -8448048288103674170,
              "current_state_hash": -8448048288103674170,
              "state_distance": 0,
              "is_authorized_transition": true,
              "axiom_compliance": true,
              "mathematical_certainty": 1.0,
              "physical_impossibility": false
            },
            "linear_mathematics_applied": true,
            "deterministic_verification": true,
            "mathematical_certainty": 1.0,
            "complexity_analysis": {
              "theoretical_complexity": "O(√N)",
              "algorithm_optimization": "state_hash_verification"
            }
          },
          "memory_safety_proof": {
            "verification_type": "memory_safety_proof",
            "verified": true,
            "verification_results": [
              {
                "access_address": 0,
                "buffer_size": 100,
                "access_type": "read",
                "safe_access": true,
                "owns_resource": true,
                "verification_details": {
                  "buffer_overflow_check": true,
                  "null_pointer_check": true,
                  "dangling_pointer_check": true,
                  "ownership_check": true
                }
              }
            ],
            "linear_mathematics_applied": true,
            "deterministic_verification": true,
            "mathematical_certainty": 1.0,
            "complexity_analysis": {
              "theoretical_complexity": "O(√N)",
              "algorithm_optimization": "ownership_model_verification"
            }
          },
          "logical_invariance": {
            "verification_type": "logical_invariance",
            "verified": true,
            "invariant_checks": [],
            "linear_mathematics_applied": true,
            "deterministic_verification": true,
            "mathematical_certainty": 1.0,
            "complexity_analysis": {
              "theoretical_complexity": "O(√N)",
              "algorithm_optimization": "invariant_condition_evaluation"
            }
          },
          "infinite_loop_immunity": {
            "verification_type": "infinite_loop_immunity",
            "verified": true,
            "halting_proofs": [
              {
                "algorithm_name": "verification_process",
                "halting_proof": true,
                "termination_conditions_exist": true,
                "termination_reachable": true,
                "bounded_loops": true,
                "decrementing_function": true
              }
            ],
            "linear_mathematics_applied": true,
            "deterministic_verification": true,
            "mathematical_certainty": 1.0,
            "complexity_analysis": {
              "theoretical_complexity": "O(√N)",
              "algorithm_optimization": "halting_problem_verification"
            }
          },
          "all_pillars_verified": true,
          "linear_mathematics_applied": true,
          "deterministic_verification": true,
          "mathematical_certainty": 1.0,
          "complexity_analysis": {
            "theoretical_complexity": "O(√N)",
            "algorithm_optimization": "four_pillars_verification"
          }
        },
        "4d_equation_solution": {
          "solution_vector": [0.001, 0.0005, 0.8],
          "verification_result": [0.001, 0.0005, 0.8],
          "residuals": [0.0, 0.0, 0.0],
          "max_residual": 0.0,
          "avg_residual": 0.0,
          "solution_valid": true,
          "precision_threshold": 1e-12,
          "mathematical_certainty": 1.0,
          "linear_mathematics_applied": true,
          "deterministic_solution": true
        },
        "nanosecond_verification": {
          "execution_time_ns": 1234567.0,
          "min_allowed_ns": 5,
          "max_allowed_ns": 500000,
          "within_range": true,
          "precision_verification_passed": true,
          "nanosecond_accuracy": true
        },
        "execution_time_in_range": true,
        "performance": {
          "duration_nanoseconds": 1234567.0,
          "code_size": 100,
          "sqrt_n_complexity": 10.0
        },
        "core_used": "python",
        "mathematical_certainty": 0.95,
        "complexity_class_verified": "O(√N)",
        "execution_timestamp": "2023-10-27T10:00:00Z",
        "details": "Python Linear Mathematics verification completed. Properties checked: 3, Verified: 3/3",
        "sparse_matrix_operations_available": true
      },
      "duration_nanoseconds": 1234567,
      "timestamp": "2023-10-27T10:00:00Z",
      "engine_id": "python_fallback_engine",
      "optimization_level": "enhanced",
      "linear_mathematics_applied": true
    },
    "execution_timestamp": "2023-10-27T10:00:00Z"
  },
  "linear_transformation_matrices_loaded": 20,
  "quantum_states_tracked": 0,
  "formal_proofs_generated": 0,
  "cache_efficiency": {
    "cache_hits": 0,
    "cache_misses": 0,
    "hit_rate": 0.0
  },
  "current_metrics": {
    "operations_per_second": 811.0,
    "average_latency_ns": 1234567.0,
    "peak_throughput": 0,
    "active_verifications": 0,
    "cache_hits": 0,
    "cache_misses": 0
  },
  "enhancement_level": "advanced",
  "linear_mathematics_optimized": true,
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### POST /v1/linear-math/solve-system
- **Description**: Solve linear equation systems
- **Request Body**:
```json
{
  "coefficients": [[2.0, 1.0], [1.0, 2.0]],
  "constants": [5.0, 4.0]
}
```
- **Success Response (200)**:
```json
{
  "solution": [2.0, 1.0],
  "verification": {
    "verification_passed": true,
    "max_difference": 1.7763568394002505e-15,
    "avg_difference": 8.881784197001252e-16,
    "threshold": 1e-10,
    "verification_passed": true,
    "computed_values": [5.0, 4.0],
    "expected_values": [5.0, 4.0]
  },
  "selected_method": "direct_solve",
  "all_methods": ["direct_solve"],
  "condition_number": 3.0,
  "equation_count": 2,
  "complexity_analysis": {
    "theoretical_complexity": "O(√N)",
    "actual_complexity_factor": 1.4142135623730951,
    "deterministic_verification": true,
    "mathematical_certainty": true
  },
  "linear_mathematics_applied": true,
  "mathematical_certainty": true,
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### POST /v1/linear-math/verification
- **Description**: Execute Linear Mathematics verification
- **Request Body**:
```json
{
  "code_artifact": "code to verify",
  "verification_type": "formal",
  "options": {
    "detailed_output": true
  }
}
```
- **Success Response (200)**:
```json
{
  "verification_id": "uuid-string",
  "status": "completed",
  "result": {
    "verification_type": "enhanced_formal",
    "result": "verified",
    "proof_exists": true,
    "constraints_satisfied": true,
    "linear_mathematics_confirmed": true,
    "deterministic_certainty": true,
    "mathematical_proof_available": true,
    "details": "Enhanced formal verification passed: All safety properties verified using Linear Mathematics"
  },
  "duration_nanoseconds": 1234567,
  "timestamp": "2023-10-27T10:00:00Z",
  "engine_id": "python_fallback_engine",
  "optimization_level": "enhanced",
  "linear_mathematics_applied": true
}
```

#### GET /v1/linear-math/coordinator-status
- **Description**: Get Linear Mathematics coordinator status
- **Success Response (200)**:
```json
{
  "initialized": true,
  "coordinator_id": "uuid-string",
  "dual_core_status": {
    "initialized": true,
    "primary_core": "rust",
    "rust_available": true,
    "python_available": true,
    "fallback_history_count": 0,
    "last_fallback": null,
    "four_foundations_status": {
      "zero_state_integrity_verified": true,
      "memory_safety_proof_verified": true,
      "logical_invariance_verified": true,
      "infinite_loop_immunity_verified": true
    },
    "dual_core_architecture": {
      "primary": "Rust (O(n) linear complexity)",
      "fallback": "Python (O(√N) complexity)",
      "automatic_failover": true,
      "mathematical_certainty": true
    }
  },
  "synergy_matrix_available": true,
  "operation_statistics": {
    "total_operations": 0,
    "successful_operations": 0,
    "failed_operations": 0,
    "success_rate": 1.0,
    "average_duration_ms": 0,
    "recent_operations": []
  },
  "linear_mathematics_features": {
    "theoretical_complexity": "O(√N)",
    "deterministic_verification": true,
    "mathematical_certainty": true,
    "linear_transformation_support": true,
    "quantum_verification_integration": true
  },
  "agent_coordination": {
    "total_agents": 12,
    "active_agents": 12,
    "active_missions": 0,
    "agent_synergies_available": true
  },
  "resource_management": {
    "resource_allocation_enabled": true,
    "linear_mathematics_optimization": true,
    "allocation_strategy": "O(√N)_based",
    "mathematical_certainty_in_allocation": true
  },
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### GET /v1/linear-math/metrics
- **Description**: Get Linear Mathematics performance metrics
- **Success Response (200)**:
```json
{
  "linear_mathematics_metrics": {
    "total_transformations": 0,
    "total_verifications": 0,
    "average_complexity_factor": 0,
    "mathematical_certainty_average": 0.95,
    "verification_success_rate": 1.0,
    "last_operation_time": "2023-10-27T09:59:55Z"
  },
  "dual_core_metrics": {
    "primary_core_usage": 0,
    "fallback_core_usage": 0,
    "switches_count": 0,
    "average_response_time_ns": 0
  },
  "timestamp": "2023-10-27T10:00:00Z"
}
```

### Authentication Endpoints

#### POST /token
- **Description**: Generate authentication token
- **Request Body**:
```json
{
  "username": "user identifier",
  "password": "user password"
}
```
- **Success Response (200)**:
```json
{
  "access_token": "jwt-token-string",
  "token_type": "bearer",
  "expires_in": 3600
}
```

#### POST /logout
- **Description**: Logout and invalidate token
- **Headers Required**: Authorization header with token
- **Success Response (200)**:
```json
{
  "message": "Successfully logged out",
  "timestamp": "2023-10-27T10:00:00Z"
}
```

## Error Responses

All endpoints may return the following error responses:

#### 400 Bad Request
```json
{
  "detail": "Error description",
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### 401 Unauthorized
```json
{
  "detail": "Authentication required",
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### 403 Forbidden
```json
{
  "detail": "Insufficient permissions",
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### 404 Not Found
```json
{
  "detail": "Endpoint not found",
  "timestamp": "2023-10-27T10:00:00Z"
}
```

#### 500 Internal Server Error
```json
{
  "detail": "Internal server error occurred",
  "timestamp": "2023-10-27T10:00:00Z"
}
```

## Rate Limiting

The API implements rate limiting to prevent abuse:
- Anonymous users: 100 requests per hour
- Authenticated users: 1000 requests per hour
- Administrative users: 10000 requests per hour

Rate limit headers are included in all responses:
- `X-RateLimit-Limit`: Maximum requests allowed
- `X-RateLimit-Remaining`: Remaining requests
- `X-RateLimit-Reset`: Time when counter resets
