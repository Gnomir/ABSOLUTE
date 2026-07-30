//! Pure SIMD Performance Benchmark - Native Execution
//! Measures omega_core SIMD performance without Python overhead

use std::time::Instant;

fn main() {
    println!("╔══════════════════════════════════════════════════════╗");
    println!("║   PURE SIMD PERFORMANCE BENCHMARK                   ║");
    println!("║   Production libm accuracy + SIMD128                ║");
    println!("╚══════════════════════════════════════════════════════╝");
    println!();
    
    let batch_size = 100_000usize;
    
    // Allocate arrays
    let mut targets = vec![0.0f64; batch_size];
    let mut probs = vec![0.0f64; batch_size];
    let mut xs = vec![0.0f64; batch_size];
    let mut ys = vec![0.0f64; batch_size];
    
    // Initialize targets (0.0 to 1.0 range)
    for i in 0..batch_size {
        targets[i] = ((i % 1000) as f64) / 1000.0;
    }
    
    println!("Batch size: {} targets", batch_size);
    println!("Warming up...");
    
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
    
    println!("Measuring performance...");
    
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
    
    println!();
    println!("📊 RESULTS:");
    println!("   Throughput: {:.2}M ops/sec", ops_per_sec / 1_000_000.0);
    println!("   Per op: {:.2} ns", (elapsed.as_secs_f64() / total_ops) * 1e9);
    println!();
    println!("Target: 4.5M-5.0M ops/sec");
    println!("Achieved: {:.1}%", (ops_per_sec / 5_000_000.0) * 100.0);
}
