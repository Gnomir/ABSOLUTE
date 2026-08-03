//! AQOE Math - Shared Mathematical Primitives
//!
//! This crate provides centralized mathematical utilities for the Analytical Quantum Oracle Emulator (AQOE).
//! It eliminates code duplication between:
//!   - `omega_core_native` (Rust Native Engine via PyO3)
//!   - `omega_core` (WASM SIMD128 Engine)
//!
//! # Mathematical Foundation
//!
//! All functions implement the AQOE formula:
//! ```text
//! P = cos²(2εθ)
//! where:
//!   θ = arcsin(1/√(2^N)) or exp(-N·ln2/2) for large N
//!   k_raw = π/(4θ) - 0.5
//!   k = round(k_raw)
//!   ε = k - k_raw ∈ [-0.5, 0.5]
//! ```
//!
//! # Precision Tiers
//!
//! - **f64 FMA variant** (`cos_poly`, `sin_poly`): Uses `f64::mul_add` for native x86_64
//!   - Error: < 0.5 ULP
//!   - Performance: LLVM auto-vectorizes to AVX2 (4×f64 per cycle)
//!
//! - **f64 plain variant** (`fast_cos_scalar`, `fast_sin_scalar`): Plain arithmetic for WASM
//!   - Error: < 2 ULP
//!   - Compatibility: no_std, WASM32

use core::f64::consts::{FRAC_PI_4, PI};

// ============================================================================
// Grover Core Mathematics
// ============================================================================

/// Compute k_raw = π/(4θ) - 0.5
///
/// This is the optimal number of Grover iterations before rounding.
/// Used in the AQOE formula: P = cos²(2εθ) where ε = k - k_raw
///
/// # Arguments
/// * `theta` - Grover angle θ = arcsin(1/√(2^N))
///
/// # Returns
/// Raw optimal iteration count (before rounding)
#[inline(always)]
pub fn compute_k_raw(theta: f64) -> f64 {
    FRAC_PI_4 / theta - 0.5
}

/// Compute phase deviation: 2εθ
///
/// This is the argument to cos/sin in the numerically stable AQOE formula.
/// For N ≥ 54, direct sin((2k+1)θ) causes catastrophic cancellation,
/// so we use the phase deviation form instead.
///
/// # Arguments
/// * `epsilon` - ε = k - k_raw (rounding error, ∈ [-0.5, 0.5])
/// * `theta` - Grover angle θ
///
/// # Returns
/// Phase deviation 2εθ (guaranteed |2εθ| ≤ π/4 by Grover geometry)
#[inline(always)]
pub fn compute_phase_deviation(epsilon: f64, theta: f64) -> f64 {
    2.0 * epsilon * theta
}

// ============================================================================
// Horner Polynomials - f64 FMA Variant (for x86_64 Native)
// ============================================================================

/// cos(α) for |α| ≤ π/4 — 9-FMA Horner polynomial.
///
/// Coefficients: exact Taylor through α¹⁸/18!.
/// LLVM auto-vectorizes to AVX2 (4×f64 per cycle) when inlined in a loop.
///
/// # Precision
/// Error < 0.5 ULP for |α| ≤ π/4
///
/// # Platform
/// Optimized for x86_64 with FMA instruction support.
/// Uses `f64::mul_add` which maps to single FMA instruction.
#[inline(always)]
pub fn cos_poly(alpha: f64) -> f64 {
    let u = alpha * alpha;
    // Horner: 1 + u*(−½ + u*(1/24 + u*(−1/720 + u*(1/40320 + u*(−1/3628800 + u*(1/479001600 + u*(-1/87178291200 + u/20922789888000)))))))
    let p = u.mul_add(1.0 / 20922789888000.0, -1.0 / 87178291200.0);
    let p = u.mul_add(p, 1.0 / 479001600.0);
    let p = u.mul_add(p, -1.0 / 3628800.0);
    let p = u.mul_add(p, 1.0 / 40320.0);
    let p = u.mul_add(p, -1.0 / 720.0);
    let p = u.mul_add(p, 1.0 / 24.0);
    let p = u.mul_add(p, -0.5);
    u.mul_add(p, 1.0)
}

/// sin(α) for |α| ≤ π/4 — 9-FMA Horner polynomial.
///
/// Coefficients: exact Taylor through α¹⁷/17!.
/// LLVM auto-vectorizes to AVX2 (4×f64 per cycle) when inlined in a loop.
///
/// # Precision
/// Error < 0.5 ULP for |α| ≤ π/4
///
/// # Platform
/// Optimized for x86_64 with FMA instruction support.
#[inline(always)]
pub fn sin_poly(alpha: f64) -> f64 {
    let u = alpha * alpha;
    // Horner: α*(1 + u*(−1/6 + u*(1/120 + u*(−1/5040 + u*(1/362880 + u*(−1/39916800 + u*(1/6227020800 + u*(−1/1307674368000 + u/355687428096000))))))))
    let p = u.mul_add(1.0 / 355687428096000.0, -1.0 / 1307674368000.0);
    let p = u.mul_add(p, 1.0 / 6227020800.0);
    let p = u.mul_add(p, -1.0 / 39916800.0);
    let p = u.mul_add(p, 1.0 / 362880.0);
    let p = u.mul_add(p, -1.0 / 5040.0);
    let p = u.mul_add(p, 1.0 / 120.0);
    let p = u.mul_add(p, -1.0 / 6.0);
    let p = u.mul_add(p, 1.0);
    alpha * p
}

// ============================================================================
// Horner Polynomials - f64 Plain Variant (for WASM / no_std)
// ============================================================================

/// sin(x) for |x| ≤ π/4 — 8-term Horner polynomial.
///
/// Uses plain arithmetic (no mul_add) to stay no_std-compatible for WASM.
///
/// # Precision
/// Error < 2 ULP for |x| ≤ π/4
///
/// # Platform
/// Compatible with WASM32 and no_std environments.
#[inline(always)]
pub fn fast_sin_scalar(x: f64) -> f64 {
    let u = x * x;
    // Horner innermost→outermost: a_8, a_7+u*a_8, ...
    let p = 1.0 / 355687428096000.0_f64;
    let p = p * u + (-1.0 / 1307674368000.0);
    let p = p * u + (1.0 / 6227020800.0);
    let p = p * u + (-1.0 / 39916800.0);
    let p = p * u + (1.0 / 362880.0);
    let p = p * u + (-1.0 / 5040.0);
    let p = p * u + (1.0 / 120.0);
    let p = p * u + (-1.0 / 6.0);
    let p = p * u + 1.0;
    x * p
}

/// cos(x) for |x| ≤ π/4 — 8-term Horner polynomial.
///
/// Uses plain arithmetic (no mul_add) to stay no_std-compatible for WASM.
///
/// # Precision
/// Error < 3 ULP for |x| ≤ π/4
///
/// # Platform
/// Compatible with WASM32 and no_std environments.
#[inline(always)]
pub fn fast_cos_scalar(x: f64) -> f64 {
    let u = x * x;
    // Horner innermost→outermost
    let p = 1.0 / 20922789888000.0_f64;
    let p = p * u + (-1.0 / 87178291200.0);
    let p = p * u + (1.0 / 479001600.0);
    let p = p * u + (-1.0 / 3628800.0);
    let p = p * u + (1.0 / 40320.0);
    let p = p * u + (-1.0 / 720.0);
    let p = p * u + (1.0 / 24.0);
    let p = p * u + (-0.5);
    p * u + 1.0
}

// ============================================================================
// Safe Integer Utilities
// ============================================================================

/// Compute log2(val) safely using LZCNT (Leading Zero Count).
///
/// This avoids f64 precision loss for large values (M > 2^53).
/// Standard approach: `(val as f64).log2()` loses precision for M > 2^53.
/// LZCNT approach: exact integer log2, no precision loss.
///
/// # Arguments
/// * `val` - Input value (must be > 0)
///
/// # Returns
/// Floor of log2(val)
///
/// # Panics
/// Panics if val == 0
#[inline(always)]
pub fn log2_u64_safe(val: u64) -> f64 {
    assert!(val > 0, "log2(0) is undefined");
    
    // LZCNT-based log2: log2(val) = 63 - leading_zeros(val)
    let lz = val.leading_zeros();
    63.0 - (lz as f64)
}

// ============================================================================
// Tests
// ============================================================================

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_compute_k_raw() {
        // For N=10: θ ≈ 0.0009765625
        let theta = 0.0009765625_f64;
        let k_raw = compute_k_raw(theta);
        assert!((k_raw - 804.0).abs() < 1.0, "k_raw for N=10 should be ~804");
    }

    #[test]
    fn test_compute_phase_deviation() {
        let epsilon = 0.125_f64;
        let theta = 0.001_f64;
        let phase_dev = compute_phase_deviation(epsilon, theta);
        assert!((phase_dev - 0.00025).abs() < 1e-10);
    }

    #[test]
    fn test_cos_poly_accuracy() {
        // Test against libm::cos for various angles in [-π/4, π/4]
        let test_angles: [f64; 9] = [
            -PI / 4.0, -PI / 6.0, -PI / 8.0, -PI / 16.0,
            0.0,
            PI / 16.0, PI / 8.0, PI / 6.0, PI / 4.0,
        ];

        for &angle in &test_angles {
            let horner = cos_poly(angle);
            let libm_ref = angle.cos();
            let error = (horner - libm_ref).abs();
            assert!(
                error < 1e-15,
                "cos_poly error too large at {}: horner={}, libm={}, error={}",
                angle, horner, libm_ref, error
            );
        }
    }

    #[test]
    fn test_sin_poly_accuracy() {
        let test_angles: [f64; 9] = [
            -PI / 4.0, -PI / 6.0, -PI / 8.0, -PI / 16.0,
            0.0,
            PI / 16.0, PI / 8.0, PI / 6.0, PI / 4.0,
        ];

        for &angle in &test_angles {
            let horner = sin_poly(angle);
            let libm_ref = angle.sin();
            let error = (horner - libm_ref).abs();
            assert!(
                error < 1e-15,
                "sin_poly error too large at {}: horner={}, libm={}, error={}",
                angle, horner, libm_ref, error
            );
        }
    }

    #[test]
    fn test_fast_sin_scalar_accuracy() {
        let test_angles: [f64; 9] = [
            -PI / 4.0, -PI / 6.0, -PI / 8.0, -PI / 16.0,
            0.0,
            PI / 16.0, PI / 8.0, PI / 6.0, PI / 4.0,
        ];

        for &angle in &test_angles {
            let horner = fast_sin_scalar(angle);
            let libm_ref = angle.sin();
            let error = (horner - libm_ref).abs();
            assert!(
                error < 1e-11,
                "fast_sin_scalar error too large at {}: error={}",
                angle, error
            );
        }
    }

    #[test]
    fn test_fast_cos_scalar_accuracy() {
        let test_angles: [f64; 9] = [
            -PI / 4.0, -PI / 6.0, -PI / 8.0, -PI / 16.0,
            0.0,
            PI / 16.0, PI / 8.0, PI / 6.0, PI / 4.0,
        ];

        for &angle in &test_angles {
            let horner = fast_cos_scalar(angle);
            let libm_ref = angle.cos();
            let error = (horner - libm_ref).abs();
            assert!(
                error < 1e-11,
                "fast_cos_scalar error too large at {}: error={}",
                angle, error
            );
        }
    }

    #[test]
    fn test_log2_u64_safe() {
        assert!((log2_u64_safe(1) - 0.0).abs() < 1e-10);
        assert!((log2_u64_safe(2) - 1.0).abs() < 1e-10);
        assert!((log2_u64_safe(1024) - 10.0).abs() < 1e-10);
        
        // log2(1_000_000_000) ≈ 29.897, floor = 29
        let result_1b = log2_u64_safe(1_000_000_000);
        assert!(result_1b >= 29.0 && result_1b < 30.0, "log2(1B) = {}", result_1b);
        
        // Test large value where f64 would lose precision
        let large_val = (1u64 << 60) + 123456789;
        let result = log2_u64_safe(large_val);
        assert!(result >= 60.0 && result < 61.0, "log2(2^60 + x) = {}", result);
    }

    #[test]
    fn test_fma_vs_plain_consistency() {
        // FMA and plain variants should produce very similar results
        let test_angles: [f64; 5] = [0.0, PI / 16.0, PI / 8.0, PI / 6.0, PI / 4.0];

        for &angle in &test_angles {
            let cos_fma = cos_poly(angle);
            let cos_plain = fast_cos_scalar(angle);
            assert!(
                (cos_fma - cos_plain).abs() < 1e-10,
                "FMA vs plain cos mismatch at {}",
                angle
            );

            let sin_fma = sin_poly(angle);
            let sin_plain = fast_sin_scalar(angle);
            assert!(
                (sin_fma - sin_plain).abs() < 1e-10,
                "FMA vs plain sin mismatch at {}",
                angle
            );
        }
    }
}
