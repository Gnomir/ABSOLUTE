//! RealityForge Ω-6 MAXIMA - Command Line Benchmark Utility
//! 
//! Direct WASM execution without Python overhead
//! Запуск: cargo run --release --bin cli_bench

use std::time::Instant;

fn main() {
    println!("╔══════════════════════════════════════════════════════╗");
    println!("║   REALITYFORGE Ω-6 MAXIMA - CLI BENCHMARK           ║");
    println!("║   Pure Rust SIMD Performance (No Python Overhead)   ║");
    println!("╚══════════════════════════════════════════════════════╝");
    println!();
    
    // Test different batch sizes
    let batch_sizes = [10_000, 50_000, 100_000, 500_000, 1_000_000];
    
    for &batch_size in &batch_sizes {
        run_benchmark(batch_size);
        println!();
    }
    
    println!("╔══════════════════════════════════════════════════════╗");
    println!("║   VERIFICATION RESULTS                              ║");
    println!("╚══════════════════════════════════════════════════════╝");
    verify_mathematical_correctness();
}

fn run_benchmark(batch_size: usize) {
    // Allocate arrays
    let mut targets = vec![0.0f64; batch_size];
    let mut probs = vec![0.0f64; batch_size];
    let mut xs = vec![0.0f64; batch_size];
    let mut ys = vec![0.0f64; batch_size];
    
    // Initialize targets (0.0 to 1.0 range)
    for i in 0..batch_size {
        targets[i] = ((i % 1000) as f64) / 1000.0;
    }
    
    // Warmup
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
    
    // Measure
    let start = Instant::now();
    
    let iterations = match batch_size {
        1_000_000 => 3,
        500_000 => 5,
        100_000 => 10,
        _ => 20,
    };
    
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
    
    println!("Batch: {:>7} targets | Throughput: {:>6.2}M ops/sec | Latency: {:>6.2} ns/op",
             batch_size,
             ops_per_sec / 1_000_000.0,
             (elapsed.as_secs_f64() / total_ops) * 1e9);
}

fn verify_mathematical_correctness() {
    let batch_size = 100_000;
    let mut targets = vec![0.0f64; batch_size];
    let mut probs = vec![0.0f64; batch_size];
    let mut xs = vec![0.0f64; batch_size];
    let mut ys = vec![0.0f64; batch_size];
    
    // Initialize with diverse test cases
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
    
    // Verify unitarity: X² + Y² = 1
    let mut max_error = 0.0f64;
    for i in 0..batch_size {
        let sum_squares = xs[i] * xs[i] + ys[i] * ys[i];
        let error = (sum_squares - 1.0).abs();
        if error > max_error {
            max_error = error;
        }
    }
    
    println!("Unitarity Test (X² + Y² = 1):");
    println!("  Max Error: {:.2e}", max_error);
    if max_error < 1e-10 {
        println!("  ✅ PASSED - Mathematical correctness preserved");
    } else {
        println!("  ❌ FAILED - Unitarity violation detected");
    }
    
    // Verify probability range: 0 ≤ P ≤ 1
    let mut min_p = f64::MAX;
    let mut max_p = f64::MIN;
    for i in 0..batch_size {
        if probs[i] < min_p { min_p = probs[i]; }
        if probs[i] > max_p { max_p = probs[i]; }
    }
    
    println!("Probability Range Test:");
    println!("  Min P: {:.6}, Max P: {:.6}", min_p, max_p);
    if min_p >= 0.0 && max_p <= 1.0 {
        println!("  ✅ PASSED - Probabilities within valid range [0, 1]");
    } else {
        println!("  ❌ FAILED - Invalid probability values");
    }
}
