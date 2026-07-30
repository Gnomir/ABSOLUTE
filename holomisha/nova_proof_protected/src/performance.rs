//! Performance Testing Module for NOVA PROOF
//!
//! UA: Модуль тестування продуктивності для NOVA PROOF
//! UA: Вимірює продуктивність захищених механізмів верифікації

use std::time::{Instant, Duration};
use std::sync::atomic::{AtomicU64, Ordering};
use crate::security;

/// UA: Глобальний лічильник продуктивності
static PERFORMANCE_COUNTER: AtomicU64 = AtomicU64::new(0);

/// UA: Структура для результатів тестування продуктивності
pub struct PerformanceResult {
    /// UA: Час виконання в наносекундах
    pub execution_time_ns: u64,
    
    /// UA: Кількість операцій
    pub operations: u64,
    
    /// UA: Продуктивність (операцій/сек)
    pub ops_per_second: f64,
    
    /// UA: Наявність порушення цілісності
    pub integrity_violation: bool,
}

impl PerformanceResult {
    /// UA: Створює новий результат продуктивності
    pub fn new(execution_time_ns: u64, operations: u64, integrity_violation: bool) -> Self {
        let ops_per_second = if execution_time_ns > 0 {
            (operations as f64) / ((execution_time_ns as f64) / 1_000_000_000.0)
        } else {
            operations as f64
        };
        
        Self {
            execution_time_ns,
            operations,
            ops_per_second,
            integrity_violation,
        }
    }
}

/// UA: Виконує тест продуктивності захищеної верифікації
pub fn run_performance_test(iterations: u64) -> PerformanceResult {
    println!("🚀 Running performance test with {} iterations...", iterations);
    
    let start_time = Instant::now();
    
    // UA: Імітація виконання захищених операцій верифікації
    for i in 0..iterations {
        // UA: Перевіряємо цілісність перед кожною операцією
        if security::integrity::is_integrity_violation_detected() ||
           security::advanced_integrity::is_integrity_violation_detected() {
            println!("⚠️ Integrity violation detected during performance test!");
            return PerformanceResult::new(
                start_time.elapsed().as_nanos() as u64,
                i,
                true
            );
        }
        
        // UA: Виконуємо захищену операцію (імітація)
        perform_secure_operation();
        
        // UA: Оновлюємо лічильник продуктивності
        PERFORMANCE_COUNTER.fetch_add(1, Ordering::SeqCst);
        
        // UA: Відображаємо прогрес кожні 1000 ітерацій
        if (i + 1) % 1000 == 0 {
            println!("  Processed {} of {} iterations...", i + 1, iterations);
        }
    }
    
    let elapsed = start_time.elapsed();
    let execution_time_ns = elapsed.as_nanos() as u64;
    
    println!("✅ Performance test completed in {} ns", execution_time_ns);
    
    PerformanceResult::new(
        execution_time_ns,
        iterations,
        false
    )
}

/// UA: Виконує одну захищену операцію (імітація)
fn perform_secure_operation() {
    // UA: Імітація захищеної операції верифікації
    // UA: У реальній реалізації тут буде виконання математичних доведень
    let _result = (0..100).fold(0, |acc, x| acc ^ (x * 37)); // UA: Обчислення для симуляції
    
    // UA: Додаткова перевірка цілісності під час операції
    let _ = security::advanced_integrity::perform_advanced_check();
}

/// UA: Вимірює час виконання однієї операції верифікації
pub fn measure_single_verification_time() -> Duration {
    let start = Instant::now();
    
    // UA: Виконуємо одну операцію верифікації
    perform_secure_operation();
    
    start.elapsed()
}

/// UA: Виконує комплексне тестування продуктивності
pub fn run_comprehensive_performance_test() -> Vec<PerformanceResult> {
    println!("🔬 Running comprehensive performance analysis...");
    
    let test_iterations = [100, 1000, 10000];
    let mut results = Vec::new();
    
    for &iterations in &test_iterations {
        let result = run_performance_test(iterations);
        results.push(result);
        
        // UA: Виводимо результати для цього набору ітерацій
        print_performance_metrics(&results.last().unwrap());
    }
    
    results
}

/// UA: Виводить метрики продуктивності
pub fn print_performance_metrics(result: &PerformanceResult) {
    println!("\n📊 Performance Metrics:");
    println!("   Execution Time: {} ns", result.execution_time_ns);
    println!("   Operations: {}", result.operations);
    println!("   Operations/sec: {:.2}", result.ops_per_second);
    println!("   Integrity Violation: {}", if result.integrity_violation { "YES" } else { "NO" });
    
    if result.operations > 0 {
        let avg_time_per_op = result.execution_time_ns / result.operations;
        println!("   Avg Time per Op: {} ns", avg_time_per_op);
    }
}

/// UA: Отримує поточне значення лічильника продуктивності
pub fn get_performance_counter() -> u64 {
    PERFORMANCE_COUNTER.load(Ordering::SeqCst)
}

/// UA: Скидає лічильник продуктивності
pub fn reset_performance_counter() {
    PERFORMANCE_COUNTER.store(0, Ordering::SeqCst);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_performance_result_creation() {
        let result = PerformanceResult::new(1_000_000_000, 1000, false);
        assert_eq!(result.execution_time_ns, 1_000_000_000);
        assert_eq!(result.operations, 1000);
        assert!(!result.integrity_violation);
    }

    #[test]
    fn test_performance_measurement() {
        let duration = measure_single_verification_time();
        assert!(duration.as_nanos() > 0);
    }

    #[test]
    fn test_performance_counter() {
        reset_performance_counter();
        assert_eq!(get_performance_counter(), 0);
        
        // UA: Імітуємо виконання операцій через функцію, що дійсно збільшує лічильник
        let _ = run_performance_test(5);
        
        assert_eq!(get_performance_counter(), 5);
    }
}