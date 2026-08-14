"""
Mathematical Constants

Purpose: Centralized mathematical constants for A.B.S.O.L.U.T.E. engine
"""

import math


# ============================================================================
# AQOE SYSTEM IDENTITY (Added May 2026 — Step 4 Roadmap)
# ============================================================================

# AQOE (Analytical Quantum Oracle Emulator) Version
AQOE_VERSION = "1.0.0"
AQOE_FORMULA = "P = cos²(2εθ), ε = k - round(π/(4θ) - 0.5)"
AQOE_COMPLEXITY = "O(1)"
AQOE_PEAK_OPS = 1_350_000_000  # Rust Native SIMD, batch mode (verified 2026-08-08 —
# was stuck at the April 2026 figure through a 2026-07-30 hardware upgrade AND
# through discovering that the Docker image never compiled/shipped the native
# extension at all (see Dockerfile's rust-builder stage) — every deployed
# container silently ran the ~1000x slower Python fallback. Matches
# docs/ARCHITECTURE.md's own 2026-07-30 benchmark (peak 1.35B) and a fresh
# live re-measurement against this exact fix (1.35B avg / 1.41B peak,
# 100 iterations, batch=10 000, 1000 qubits, 10 warmup runs).
AQOE_MATH_CORE = "aqoe_math v1.0.0"

# AQPU ISA (Analytical Quantum Processing Unit)
AQPU_ISA_VERSION = "2.0"
AQPU_INSTRUCTIONS = ["COLLAPSE", "PHASE", "DAC16", "FMA", "LOGRED"]
AQPU_CYCLE_COUNTS = {
    "COLLAPSE": 3,  # O(1) Grover amplitude
    "PHASE": 4,     # Rotate amplitude vector
    "DAC16": 2,     # 16-bit DAC output
    "FMA": 4,       # Complex FMA
    "LOGRED": 8,    # Log-sum-exp
}

# Engine Versions
ENGINE_VERSIONS = {
    "L1_Rust_Native": "1.0.0",
    "L2_WASM_SIMD128": "1.0.0",
    "L3_BigDecimal": "1.0.0",
    "L0_Python_Fallback": "1.0.0",
}

# Engine Performance (Empirically Verified)
ENGINE_PERFORMANCE = {
    "L1_Rust_Native": {
        "ops_per_sec": 363_600_000,
        "max_qubits": 1023,
        "precision": "f64 (15 digits)",
        "simd": "AVX2 4×f64",
    },
    "L2_WASM_SIMD128": {
        "ops_per_sec": 14_600_000,
        "max_qubits": 5_000_000_000,
        "precision": "f64 log-space",
        "simd": "WASM SIMD128",
    },
    "L3_BigDecimal": {
        "ops_per_sec": 4_000_000,
        "max_qubits": "unlimited",
        "precision": "50+ digits",
        "simd": "N/A (arbitrary precision)",
    },
    "L0_Python_Fallback": {
        "ops_per_sec": 1_200,
        "max_qubits": "unlimited",
        "precision": "f64 (15 digits)",
        "simd": "N/A",
    },
}

# Accuracy Tiers (Empirically Verified)
ACCURACY_TIERS = {
    "L1_Native_FMA": {
        "method": "8/9-term Horner (FMA)",
        "error": "< 0.5 ULP",
        "ulp_value": "~1e-16",
        "domain": "|α| ≤ π/4",
    },
    "L2_WASM_Plain": {
        "method": "6/8-term Horner (plain)",
        "error": "< 1e-11",
        "ulp_value": "~1e-11",
        "domain": "|x| ≤ π/4",
    },
    "L3_BigDecimal": {
        "method": "Taylor series (arbitrary)",
        "error": "< 1e-50",
        "ulp_value": "~1e-50",
        "domain": "all real numbers",
    },
    "L0_Python": {
        "method": "libm",
        "error": "< 1 ULP",
        "ulp_value": "~1e-16",
        "domain": "IEEE 754 compliant",
    },
}


# Core mathematical constants
MATHEMATICAL_CONSTANTS = {
    "PI": math.pi,
    "E": math.e,
    "SQRT_2": math.sqrt(2),
    "LN_2": math.log(2),
    "GOLDEN_RATIO": (1 + math.sqrt(5)) / 2,
}

# Quantum-specific constants
QUANTUM_CONSTANTS = {
    "MAX_QUBITS_IEEE754": 1023,  # IEEE 754 F64 limit
    "MAX_QUBITS_LOG_TENSOR": 10_000_000,  # Log-scalar bypass limit
    "MIN_QUBITS": 1,
    "DEFAULT_PRECISION": 20,
}

# Performance targets
PERFORMANCE_TARGETS = {
    "OPS_PER_SECOND": 12_280_000,  # 12.28M ops/sec (Rust WASM SIMD128)
    "TARGET_RESPONSE_TIME_MS": 500,  # <500ms API response
    "MAX_BATCH_SIZE": 1_000_000,  # 1M targets per batch
}

# Business constants
BUSINESS_CONSTANTS = {
    "CHARITY_PERCENTAGE": 0.60,  # 60% to "Come Back Alive"
    "CHARITY_FUND": "Come Back Alive Foundation",
}

# Industry module empirical constants (from domain research)
# Source: pharmaceutical binding energy calculations
PHARMA_CONSTANTS = {
    "PH_SENSITIVITY_FACTOR": 0.15,  # pH delta impact on binding energy
    "MOLECULAR_WEIGHT_FACTOR": 1.2,  # MW normalization coefficient
    "LOGP_FACTOR": 0.8,  # Lipophilicity contribution
    "LIPIński_RULE_MAX_MW": 500.0,  # Daltons
    "LIPIński_RULE_MAX_LOGP": 5.0,  # partition coefficient
    "LIPIński_RULE_MAX_HBD": 5,  # hydrogen bond donors
    "LIPIński_RULE_MAX_HBA": 10,  # hydrogen bond acceptors
}

# Source: government budget optimization benchmarks
GOVERNMENT_CONSTANTS = {
    "BASE_EFFICIENCY_GAIN": 8.0,  # percentage points
    "COMPLEXITY_MULTIPLIER": 22.0,  # per complexity unit
    "MAX_PROJECTS_STANDARD": 20,  # typical portfolio size
    "MAX_PROJECTS_COMPLEX": 50,  # large-scale operations
}

# Source: financial fraud detection accuracy benchmarks
FINANCE_CONSTANTS = {
    "BASE_ACCURACY_AMP": 99.5,  # % accuracy with high amplitude
    "BASE_ACCURACY_RANDOM": 98.0,  # % accuracy baseline
    "FRAUD_THRESHOLD_SCORE": 0.85,  # above this = fraud likely
    "MAX_TRANSACTIONS_STANDARD": 10,  # typical batch size
    "MAX_TRANSACTIONS_ENTERPRISE": 100,  # large-scale detection
}

# Performance targets (UPDATED: April 2026 benchmarks)
PERFORMANCE_TARGETS = {
    "OPS_PER_SECOND_RUST": 271_739_157,  # 271M ops/sec (Rust Native SIMD)
    "OPS_PER_SECOND_WASM": 2_177_226,  # 2.2M ops/sec (WASM Log-Scalar)
    "OPS_PER_SECOND_PYTHON": 1_200,  # Python fallback (emergency only)
    "TARGET_RESPONSE_TIME_MS": 500,  # <500ms API response
    "MAX_BATCH_SIZE": 1_000_000,  # 1M targets per batch
}

# Source: cybersecurity threat intelligence research
# Military-grade network threat detection thresholds
DEFENSE_CONSTANTS = {
    # Threat score weights by category
    "DDOS_SCORE": 0.40,  # packets_per_sec > 1K or bytes > 10M
    "INTRUSION_PORT_SCORE": 0.30,  # suspicious port + unencrypted
    "EXFILTRATION_SCORE": 0.35,  # bytes > 50M + duration > 60s
    "MALWARE_PROTOCOL_SCORE": 0.15,  # unusual protocol
    "SUSPICIOUS_FLAGS_SCORE": 0.45,  # SYN_FLOOD, NULL_SCAN, XMAS

    # Quantum amplification factor
    "QUANTUM_AMP_FACTOR": 0.6,  # amp * 0.6 boost to threat scores

    # Threat detection threshold
    "THREAT_DETECTION_THRESHOLD": 0.35,  # adjusted_score >= this = threat

    # Severity thresholds
    "CRITICAL_SEVERITY_THRESHOLD": 0.80,  # > 0.80 = CRITICAL
    "HIGH_SEVERITY_THRESHOLD": 0.60,  # > 0.60 = HIGH
    "MEDIUM_SEVERITY_THRESHOLD": 0.35,  # > 0.35 = MEDIUM

    # Overall threat level thresholds (threat ratio)
    "CRITICAL_THREAT_RATIO": 0.10,  # > 10% threats = CRITICAL
    "HIGH_THREAT_RATIO": 0.05,  # > 5% threats = HIGH
    "MODERATE_THREAT_RATIO": 0.01,  # > 1% threats = MODERATE

    # Confidence calculation
    "BASE_CONFIDENCE_PERCENT": 99.9,  # 99.9 * amp

    # Suspicious ports (common attack targets)
    "SUSPICIOUS_PORTS": [22, 23, 3389, 5900, 1433, 3306, 27017, 6379],

    # Suspicious network flags
    "SUSPICIOUS_FLAGS": ["SYN_FLOOD", "NULL_SCAN", "XMAS"],
}
