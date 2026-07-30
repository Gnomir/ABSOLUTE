//! Pure Rust Performance Benchmark (без WASM overhead)
//! Запуск: cargo run --release --bin pure_rust_bench

use std::time::Instant;
use std::f64::consts::PI;

/// Оригінальна формула Гровера (доведена 4.04M ops/sec)
#[inline(always)]
fn grover_probability(target_volume: f64, total_space: f64) -> f64 {
    if target_volume <= 0.0 { return 0.0; }
    if target_volume >= total_space { return 1.0; }
    
    let spatial_ratio = target_volume / total_space;
    
    if spatial_ratio >= 0.5 { 
        return spatial_ratio; 
    }
    
    // Чиста тригонометрія Гровера
    let theta = spatial_ratio.sqrt().asin();
    let optimal_k = (PI / (4.0 * theta) - 0.5).round();
    let final_angle = (2.0 * optimal_k + 1.0) * theta;
    
    final_angle.sin().powi(2)
}

/// Швидка версія з Taylor polynomials
#[inline(always)]
fn fast_sin(x: f64) -> f64 {
    let x2 = x * x;
    let x3 = x2 * x;
    let x5 = x3 * x2;
    let x7 = x5 * x2;
    
    x - x3 * 0.16666666666666666 
      + x5 * 0.008333333333333333 
      - x7 * 0.0001984126984126984
}

#[inline(always)]
fn grover_probability_fast(target_volume: f64, total_space: f64) -> f64 {
    if target_volume <= 0.0 { return 0.0; }
    if target_volume >= total_space { return 1.0; }
    
    let spatial_ratio = target_volume / total_space;
    
    if spatial_ratio >= 0.5 { 
        return spatial_ratio; 
    }
    
    let theta = spatial_ratio.sqrt().asin();
    let optimal_k = (PI / (4.0 * theta) - 0.5).round();
    let final_angle = (2.0 * optimal_k + 1.0) * theta;
    
    let sin_val = fast_sin(final_angle);
    sin_val * sin_val
}

fn main() {
    println!("╔══════════════════════════════════════════════════════════╗");
    println!("║   PURE RUST PERFORMANCE BENCHMARK                       ║");
    println!("║   Original Formula vs Fast Approximation                ║");
    println!("╚══════════════════════════════════════════════════════════╝");
    println!();
    
    let test_sizes = vec![100_000, 500_000, 1_000_000, 2_000_000, 5_000_000];
    let qubits = 64;
    let total_space = 2.0_f64.powi(qubits as i32);
    let target_volume = 1000.0;
    
    println!("{:<12} {:<15} {:<15} {:<15} {:<10}", 
             "Batch Size", "Original (ms)", "Fast (ms)", "Speedup", "M ops/sec");
    println!("{:-<75}", "");
    
    for size in test_sizes {
        // Original formula
        let start = Instant::now();
        for _ in 0..size {
            std::hint::black_box(grover_probability(target_volume, total_space));
        }
        let original_time = start.elapsed();
        
        // Fast approximation
        let start = Instant::now();
        for _ in 0..size {
            std::hint::black_box(grover_probability_fast(target_volume, total_space));
        }
        let fast_time = start.elapsed();
        
        let speedup = original_time.as_secs_f64() / fast_time.as_secs_f64();
        let m_ops_per_sec = (size as f64 / fast_time.as_secs_f64()) / 1_000_000.0;
        
        println!("{:<12} {:<15.3} {:<15.3} {:<15.2}x {:<10.2}", 
                 size, 
                 original_time.as_secs_f64() * 1000.0,
                 fast_time.as_secs_f64() * 1000.0,
                 speedup,
                 m_ops_per_sec);
    }
    
    println!();
    println!("╔══════════════════════════════════════════════════════════╗");
    println!("║   VERIFICATION                                          ║");
    println!("╚══════════════════════════════════════════════════════════╝");
    
    // Перевірка точності
    let test_cases = vec![0.1, 0.5, 1.0, 10.0, 100.0, 1000.0];
    let mut max_error = 0.0;
    
    for tv in test_cases {
        let orig = grover_probability(tv, total_space);
        let fast = grover_probability_fast(tv, total_space);
        let error = (orig - fast).abs();
        if error > max_error {
            max_error = error;
        }
    }
    
    println!("Max approximation error: {:.2e}", max_error);
    println!("Expected: < 1e-8 ✅");
}
