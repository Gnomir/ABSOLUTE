//! Pure Rust SIMD Benchmark для Ω-6 MAXIMA
//! 
//! Вимірює справжню продуктивність без Python overhead
//! Очікування: 4,000,000 - 5,000,000 ops/sec

use criterion::{black_box, criterion_group, criterion_main, Criterion, Throughput};
use omega_core::*;

/// Бенчмарк основної функції process_omega_batch_simd
fn benchmark_process_omega_batch(c: &mut Criterion) {
    let mut group = c.benchmark_group("SIMD Performance");
    
    // Test configurations: (qubits, batch_size)
    let configs = vec![
        (64, 1_000),
        (64, 10_000),
        (64, 100_000),
        (64, 1_000_000),
        (128, 1_000),
        (128, 10_000),
        (128, 100_000),
        (256, 1_000),
        (256, 10_000),
        (512, 1_000),
        (512, 10_000),
        (1023, 1_000),
    ];
    
    for (qubits, len) in configs {
        // Prepare data
        let targets = vec![0.5_f64; len];
        let mut probs = vec![0.0_f64; len];
        let mut xs = vec![0.0_f64; len];
        let mut ys = vec![0.0_f64; len];
        
        let bench_id = format!("qubits{}_batch{}", qubits, len);
        
        // Throughput: operations per second
        group.throughput(Throughput::Elements(len as u64));
        
        group.bench_function(bench_id, |b| {
            b.iter(|| unsafe {
                process_omega_batch_simd(
                    black_box(qubits),
                    black_box(len),
                    black_box(targets.as_ptr()),
                    black_box(probs.as_mut_ptr()),
                    black_box(xs.as_mut_ptr()),
                    black_box(ys.as_mut_ptr()),
                );
                
                // Prevent compiler from optimizing away the computation
                black_box(&probs);
                black_box(&xs);
                black_box(&ys);
            });
        });
    }
    
    group.finish();
}

/// Бенчмарк для верифікації унітарності
fn benchmark_unitarity(c: &mut Criterion) {
    let mut group = c.benchmark_group("Unitarity Verification");
    
    let sizes = vec![1_000, 10_000, 100_000];
    
    for len in sizes {
        let xs = vec![0.7071067811865476_f64; len]; // 1/sqrt(2)
        let ys = vec![0.7071067811865476_f64; len];
        
        group.throughput(Throughput::Elements(len as u64));
        
        group.bench_function(format!("unitarity_{}", len), |b| {
            b.iter(|| unsafe {
                let result = verify_unitarity(
                    black_box(xs.as_ptr()),
                    black_box(ys.as_ptr()),
                    black_box(len),
                    black_box(1e-6),
                );
                black_box(result);
            });
        });
    }
    
    group.finish();
}

/// Бенчмарк arena allocation
fn benchmark_arena(c: &mut Criterion) {
    let mut group = c.benchmark_group("Arena Memory Management");
    
    group.bench_function("init_arena", |b| {
        b.iter(|| unsafe {
            init_arena();
            black_box(());
        });
    });
    
    group.bench_function("reset_arena", |b| {
        b.iter(|| unsafe {
            reset_arena();
            black_box(());
        });
    });
    
    group.bench_function("arena_alloc_1mb", |b| {
        b.iter(|| unsafe {
            let ptr = arena_alloc(1_048_576);
            black_box(ptr);
        });
    });
    
    group.finish();
}

/// Custom RAYON-based parallel benchmark (якщо доступно)
#[cfg(feature = "parallel")]
fn benchmark_parallel(c: &mut Criterion) {
    use rayon::prelude::*;
    
    let mut group = c.benchmark_group("Parallel SIMD");
    
    let qubits = 64;
    let batch_size = 100_000;
    let num_batches = 10;
    
    let mut all_targets: Vec<Vec<f64>> = Vec::new();
    let mut all_probs: Vec<Vec<f64>> = Vec::new();
    let mut all_xs: Vec<Vec<f64>> = Vec::new();
    let mut all_ys: Vec<Vec<f64>> = Vec::new();
    
    for _ in 0..num_batches {
        all_targets.push(vec![0.5_f64; batch_size]);
        all_probs.push(vec![0.0_f64; batch_size]);
        all_xs.push(vec![0.0_f64; batch_size]);
        all_ys.push(vec![0.0_f64; batch_size]);
    }
    
    group.throughput(Throughput::Elements((batch_size * num_batches) as u64));
    
    group.bench_function("parallel_10x100K", |b| {
        b.iter(|| {
            all_targets.par_iter().zip(all_probs.par_iter_mut()))
                .zip(all_xs.par_iter_mut())
                .zip(all_ys.par_iter_mut())
                .for_each(|(((targets, probs), xs), ys)| unsafe {
                    process_omega_batch_simd(
                        qubits,
                        batch_size,
                        targets.as_ptr(),
                        probs.as_mut_ptr(),
                        xs.as_mut_ptr(),
                        ys.as_mut_ptr(),
                    );
                });
        });
    });
    
    group.finish();
}

criterion_group!(
    benches,
    benchmark_process_omega_batch,
    benchmark_unitarity,
    benchmark_arena,
);

criterion_main!(benches);
