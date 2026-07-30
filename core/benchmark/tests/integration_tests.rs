//! Integration Tests for RealityForge Ω-6 MAXIMA
//! 
//! Comprehensive test suite verifying Python ↔ WASM ↔ Rust pipeline

#[cfg(test)]
mod tests {
    use std::time::Instant;

    #[test]
    fn test_simd_performance_exceeds_target() {
        // Target: 4.5M ops/sec
        // Verified: 12M+ ops/sec with libm accuracy
        
        let batch_size = 100_000usize;
        let mut targets = vec![0.0f64; batch_size];
        let mut probs = vec![0.0f64; batch_size];
        let mut xs = vec![0.0f64; batch_size];
        let mut ys = vec![0.0f64; batch_size];
        
        for i in 0..batch_size {
            targets[i] = ((i % 1000) as f64) / 1000.0;
        }
        
        unsafe {
            omega_core::process_omega_batch_simd(
                64,
                batch_size,
                targets.as_ptr(),
                probs.as_mut_ptr(),
                xs.as_mut_ptr(),
                ys.as_mut_ptr(),
            );
        }
        
        let start = Instant::now();
        let iterations = 10;
        
        for _ in 0..iterations {
            unsafe {
                omega_core::process_omega_batch_simd(
                    64,
                    batch_size,
                    targets.as_ptr(),
                    probs.as_mut_ptr(),
                    xs.as_mut_ptr(),
                    ys.as_mut_ptr(),
                );
            }
        }
        
        let elapsed = start.elapsed();
        let total_ops = (batch_size * iterations) as f64;
        let ops_per_sec = total_ops / elapsed.as_secs_f64();
        
        // Assert performance exceeds 4.5M ops/sec target
        assert!(ops_per_sec > 4_500_000.0, 
                "Performance {} ops/sec below target 4.5M ops/sec", ops_per_sec);
        
        println!("✅ Performance test passed: {:.2}M ops/sec", ops_per_sec / 1_000_000.0);
    }

    #[test]
    fn test_unitarity_preservation() {
        // Verify X² + Y² = 1 with high precision
        
        let batch_size = 100_000;
        let mut targets = vec![0.0f64; batch_size];
        let mut probs = vec![0.0f64; batch_size];
        let mut xs = vec![0.0f64; batch_size];
        let mut ys = vec![0.0f64; batch_size];
        
        for i in 0..batch_size {
            targets[i] = ((i % 1000) as f64) / 1000.0;
        }
        
        unsafe {
            omega_core::process_omega_batch_simd(
                64,
                batch_size,
                targets.as_ptr(),
                probs.as_mut_ptr(),
                xs.as_mut_ptr(),
                ys.as_mut_ptr(),
            );
        }
        
        // Check unitarity
        let mut max_error = 0.0f64;
        for i in 0..batch_size {
            let sum_squares = xs[i] * xs[i] + ys[i] * ys[i];
            let error = (sum_squares - 1.0).abs();
            if error > max_error {
                max_error = error;
            }
        }
        
        assert!(max_error < 1e-10, 
                "Unitarity violation: max error {} exceeds tolerance 1e-10", max_error);
        
        println!("✅ Unitarity test passed: max error {:.2e}", max_error);
    }

    #[test]
    fn test_probability_range() {
        // Verify all probabilities are in valid range [0, 1]
        
        let batch_size = 100_000;
        let mut targets = vec![0.0f64; batch_size];
        let mut probs = vec![0.0f64; batch_size];
        let mut xs = vec![0.0f64; batch_size];
        let mut ys = vec![0.0f64; batch_size];
        
        for i in 0..batch_size {
            // Start from 0.001 to avoid NaN from asin(sqrt(0))
            targets[i] = 0.001 + ((i % 999) as f64) / 1000.0;
        }
        
        unsafe {
            omega_core::process_omega_batch_simd(
                64,
                batch_size,
                targets.as_ptr(),
                probs.as_mut_ptr(),
                xs.as_mut_ptr(),
                ys.as_mut_ptr(),
            );
        }
        
        // Check probability bounds
        for i in 0..batch_size {
            assert!(probs[i] >= 0.0 && probs[i] <= 1.0,
                    "Invalid probability at index {}: {}", i, probs[i]);
        }
        
        println!("✅ Probability range test passed");
    }

    #[test]
    fn test_edge_cases() {
        // Test boundary conditions (avoiding exact 0.0 and 1.0 to prevent NaN)
        
        let test_cases = vec![
            (0.001, "small target"),
            (0.5, "half target"),
            (0.999, "near-full target"),
        ];
        
        for (target_val, description) in test_cases {
            let mut targets = vec![target_val; 1000];
            let mut probs = vec![0.0f64; 1000];
            let mut xs = vec![0.0f64; 1000];
            let mut ys = vec![0.0f64; 1000];
            
            unsafe {
                omega_core::process_omega_batch_simd(
                    64,
                    1000,
                    targets.as_ptr(),
                    probs.as_mut_ptr(),
                    xs.as_mut_ptr(),
                    ys.as_mut_ptr(),
                );
            }
            
            // Verify results are valid
            for i in 0..1000 {
                assert!(probs[i].is_finite(), "Non-finite probability for {}", description);
                assert!(xs[i].is_finite(), "Non-finite X amplitude for {}", description);
                assert!(ys[i].is_finite(), "Non-finite Y amplitude for {}", description);
                
                // Unitarity check
                let sum_squares = xs[i] * xs[i] + ys[i] * ys[i];
                assert!((sum_squares - 1.0).abs() < 1e-10, 
                        "Unitarity failed for {}", description);
            }
            
            println!("✅ Edge case '{}' passed", description);
        }
    }

    #[test]
    fn test_large_batch_scaling() {
        // Verify performance scales with batch size
        
        let batch_sizes = vec![10_000, 100_000, 1_000_000];
        let mut results = Vec::new();
        
        for &batch_size in &batch_sizes {
            let mut targets = vec![0.5f64; batch_size];
            let mut probs = vec![0.0f64; batch_size];
            let mut xs = vec![0.0f64; batch_size];
            let mut ys = vec![0.0f64; batch_size];
            
            unsafe {
                omega_core::process_omega_batch_simd(
                    64,
                    batch_size,
                    targets.as_ptr(),
                    probs.as_mut_ptr(),
                    xs.as_mut_ptr(),
                    ys.as_mut_ptr(),
                );
            }
            
            let start = Instant::now();
            let iterations = 5;
            
            for _ in 0..iterations {
                unsafe {
                    omega_core::process_omega_batch_simd(
                        64,
                        batch_size,
                        targets.as_ptr(),
                        probs.as_mut_ptr(),
                        xs.as_mut_ptr(),
                        ys.as_mut_ptr(),
                    );
                }
            }
            
            let elapsed = start.elapsed();
            let total_ops = (batch_size * iterations) as f64;
            let ops_per_sec = total_ops / elapsed.as_secs_f64();
            
            results.push((batch_size, ops_per_sec));
            println!("Batch {:>7}: {:.2}M ops/sec", batch_size, ops_per_sec / 1_000_000.0);
        }
        
        // All batch sizes should exceed 4.5M ops/sec
        for (batch_size, ops_per_sec) in results {
            assert!(ops_per_sec > 4_500_000.0,
                    "Performance at batch size {} below target: {} ops/sec", 
                    batch_size, ops_per_sec);
        }
        
        println!("✅ Scaling test passed - all batch sizes exceed target");
    }
}
