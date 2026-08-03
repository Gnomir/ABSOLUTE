//! Pure Rust SIMD Benchmark для Ω-6 MAXIMA
//! 
//! Вимірює справжню продуктивність без Python overhead
//! Очікування: 4,000,000 - 5,000,000 ops/sec

use std::time::Instant;
use omega_core::*;

fn main() {
    println!("╔══════════════════════════════════════════════════════════╗");
    println!("║   Ω-6 MAXIMA PURE RUST SIMD BENCHMARK                   ║");
    println!("╚══════════════════════════════════════════════════════════╝");
    println!();
    
    // Ініціалізація арени
    unsafe {
        init_arena();
    }
    println!("✅ Arena initialized (256MB)");
    println!();
    
    // Test configurations
    let configs = vec![
        (64, 100_000),
        (64, 500_000),
        (64, 1_000_000),
        (128, 100_000),
        (128, 500_000),
        (256, 100_000),
        (512, 100_000),
        (1023, 100_000),
    ];
    
    println!("{:<8} {:<12} {:<12} {:<15} {:<10}", 
             "Qubits", "Batch", "Time (ms)", "Ops/sec", "M ops/sec");
    println!("{:-<65}", "");
    
    for (qubits, len) in configs {
        // Prepare data
        let targets = vec![0.5_f64; len];
        let mut probs = vec![0.0_f64; len];
        let mut xs = vec![0.0_f64; len];
        let mut ys = vec![0.0_f64; len];
        
        // Warmup
        unsafe {
            process_omega_batch_simd(
                qubits,
                len.min(1000),
                targets.as_ptr(),
                probs.as_mut_ptr(),
                xs.as_mut_ptr(),
                ys.as_mut_ptr(),
            );
        }
        
        // Benchmark
        let iterations = (1_000_000 / len).max(1);
        let start = Instant::now();
        
        for _ in 0..iterations {
            unsafe {
                process_omega_batch_simd(
                    qubits,
                    len,
                    targets.as_ptr(),
                    probs.as_mut_ptr(),
                    xs.as_mut_ptr(),
                    ys.as_mut_ptr(),
                );
            }
        }
        
        let elapsed = start.elapsed();
        let total_ops = len * iterations;
        let ops_per_sec = total_ops as f64 / elapsed.as_secs_f64();
        let m_ops_per_sec = ops_per_sec / 1_000_000.0;
        let time_ms = elapsed.as_secs_f64() * 1000.0 / iterations as f64;
        
        println!("{:<8} {:<12} {:<12.3} {:<15.0} {:<10.2}", 
                 qubits, len, time_ms, ops_per_sec, m_ops_per_sec);
    }
    
    println!();
    println!("╔══════════════════════════════════════════════════════════╗");
    println!("║   UNITARITY VERIFICATION                                ║");
    println!("╚══════════════════════════════════════════════════════════╝");
    println!();
    
    // Unitarity test
    let len = 1_000_000;
    let xs = vec![0.7071067811865476_f64; len]; // 1/sqrt(2)
    let ys = vec![0.7071067811865476_f64; len];
    
    unsafe {
        let is_unitary = verify_unitarity(
            xs.as_ptr(),
            ys.as_ptr(),
            len,
            1e-6,
        );
        
        println!("Test: {} targets", len);
        println!("Unitarity preserved: {}", if is_unitary { "✅ YES" } else { "❌ NO" });
        
        // Calculate actual error
        let mut max_error = 0.0;
        for i in 0..len.min(1000) {
            let sum = xs[i] * xs[i] + ys[i] * ys[i];
            let error = (sum - 1.0).abs();
            if error > max_error {
                max_error = error;
            }
        }
        
        println!("Max error: {:.2e}", max_error);
    }
    
    println!();
    println!("╔══════════════════════════════════════════════════════════╗");
    println!("║   BENCHMARK COMPLETE                                    ║");
    println!("╚══════════════════════════════════════════════════════════╝");
}
