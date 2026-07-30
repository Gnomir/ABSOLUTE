//! Performance Monitoring and Hardware-Adaptive Scaling for HOLOMISHA-Ψ
//! 
//! UA: Модуль моніторингу продуктивності та адаптивного масштабування для HOLOMISHA-Ψ
//! UA: Вимірює параметри апаратного забезпечення та адаптує продуктивність відповідно

use std::time::Instant;
use log::{info, debug};
use sysinfo::{System, SystemExt};

/// UA: Структура для збору статистики продуктивності
#[derive(Debug, Clone)]
pub struct PerformanceMetrics {
    /// UA: Кількість операцій в секунду
    pub ops_per_second: f64,
    
    /// UA: Середній час операції в наносекундах
    pub avg_operation_time_ns: f64,
    
    /// UA: Використання CPU
    pub cpu_utilization: f64,
    
    /// UA: Використання пам'яті
    pub memory_used_mb: f64,
    
    /// UA: Кількість використаних ядер
    pub cores_used: usize,
    
    /// UA: Тип апаратного забезпечення
    pub hardware_profile: HardwareProfile,
    pub(crate) cpu_load: (),
}

/// UA: Профіль апаратного забезпечення
#[derive(Debug, Clone)]
pub enum HardwareProfile {
    /// UA: Базове обладнання (ноутбуки, старі процесори)
    Basic { cores: usize, memory_gb: usize },
    
    /// UA: Стандартне обладнання (сучасні ноутбуки, невеликі сервери)
    Standard { cores: usize, memory_gb: usize },
    
    /// UA: Високопродуктивне обладнання (великі сервери, HPC)
    HighPerformance { cores: usize, memory_gb: usize },
    
    /// UA: Ентерпрайз рівень (масштабовані кластери)
    Enterprise { cores: usize, memory_gb: usize },
}

/// UA: Класифікує апаратне забезпечення на основі характеристик
pub fn classify_hardware(cores: usize, memory_gb: usize) -> HardwareProfile {
    let compute_power_score = cores * memory_gb;
    
    match compute_power_score {
        score if score < 16 => HardwareProfile::Basic { cores, memory_gb },
        score if score < 64 => HardwareProfile::Standard { cores, memory_gb },
        score if score < 256 => HardwareProfile::HighPerformance { cores, memory_gb },
        _ => HardwareProfile::Enterprise { cores, memory_gb },
    }
}

/// UA: Вимірює продуктивність системи
pub fn benchmark_system() -> PerformanceMetrics {
    info!("🔬 Початок вимірювання продуктивності системи HOLOMISHA-Ψ");
    
    let start = Instant::now();
    
    // UA: Отримуємо інформацію про систему
    let mut sys = System::new_all();
    sys.refresh_all();
    
    // UA: Вимірюємо кількість ядер
    let cores = sys.cpus().len();
    debug!("  Виявлено ядер CPU: {}", cores);
    
    // UA: Отримуємо загальну кількість пам'яті в ГБ
    let total_memory_gb = (sys.total_memory() / (1024 * 1024 * 1024)) as usize;
    debug!("  Загальна пам'ять: {} ГБ", total_memory_gb);
    
    // UA: Класифікуємо апаратне забезпечення
    let hardware_profile = classify_hardware(cores, total_memory_gb);
    
    // UA: Виконуємо тест продуктивності (проста операція для оцінки)
    let test_operations = 1000;
    let test_start = Instant::now();
    for _ in 0..test_operations {
        // UA: Проста операція для оцінки продуктивності
        let _result = (42_u64.pow(3) * 17 + 256) % 997;
    }
    let test_duration = test_start.elapsed().as_nanos() as f64;
    let avg_operation_time_ns = test_duration / test_operations as f64;
    
    // UA: Розраховуємо приблизну продуктивність
    let ops_per_second = test_operations as f64 / test_start.elapsed().as_secs_f64();
    
    let metrics = PerformanceMetrics {
        ops_per_second,
        avg_operation_time_ns,
        cpu_utilization: 100.0, // UA: Припускаємо максимальне використання під час тесту
        memory_used_mb: 10.0,   // UA: Приблизна оцінка використання пам'яті
        cores_used: cores,
        hardware_profile,
    };
    
    info!("📈 Результати вимірювання продуктивності:");
    info!("  Операцій в секунду: {:.0}", metrics.ops_per_second);
    info!("  Середній час операції: {:.2} нс", metrics.avg_operation_time_ns);
    info!("  Кількість ядер: {}", metrics.cores_used);
    info!("  Загальна пам'ять: {} ГБ", total_memory_gb);
    info!("  Профіль обладнання: {:?}", metrics.hardware_profile);
    
    let duration = start.elapsed();
    info!("⏱️  Загальний час вимірювання: {:?}", duration);
    
    metrics
}

/// UA: Повертає очікуваний діапазон продуктивності для даного обладнання
pub fn get_expected_performance_range(hardware: &HardwareProfile) -> (f64, f64) {
    match hardware {
        HardwareProfile::Basic { .. } => {
            // UA: Базове обладнання: 100,000 нс - 500,000 нс на операцію
            (2_000.0, 10_000.0) // UA: 2K-10K ops/s
        },
        HardwareProfile::Standard { .. } => {
            // UA: Стандартне обладнання: 10,000 нс - 100,000 нс на операцію
            (10_000.0, 100_000.0) // UA: 10K-100K ops/s
        },
        HardwareProfile::HighPerformance { .. } => {
            // UA: Високопродуктивне обладнання: 1,000 нс - 10,000 нс на операцію
            (100_000.0, 1_000_000.0) // UA: 100K-1M ops/s
        },
        HardwareProfile::Enterprise { .. } => {
            // UA: Ентерпрайз обладнання: 100 нс - 1,000 нс на операцію
            (1_000_000.0, 10_000_000.0) // UA: 1M-10M ops/s
        },
    }
}

/// UA: Адаптивна настройка параметрів на основі обладнання
pub fn adaptive_config_adjustment(metrics: &PerformanceMetrics) -> AdaptiveConfig {
    let (min_expected, max_expected) = get_expected_performance_range(&metrics.hardware_profile);
    
    info!("⚙️  Адаптивна настройка параметрів для {:?} обладнання", metrics.hardware_profile);
    
    let is_high_performance = metrics.ops_per_second > max_expected * 0.7;
    let is_low_performance = metrics.ops_per_second < min_expected * 0.3;
    
    AdaptiveConfig {
        parallel_threads: adjust_thread_count(metrics.cores_used, is_high_performance),
        batch_size: adjust_batch_size(is_high_performance, is_low_performance),
        memory_allocation_strategy: if is_high_performance { 
            MemoryStrategy::Aggressive 
        } else { 
            MemoryStrategy::Conservative 
        },
        operation_complexity: if is_high_performance { 
            OperationComplexity::High 
        } else { 
            OperationComplexity::Standard 
        },
    }
}

/// UA: Адаптивна конфігурація на основі обладнання
#[derive(Debug, Clone)]
pub struct AdaptiveConfig {
    /// UA: Кількість паралельних потоків
    pub parallel_threads: usize,
    
    /// UA: Розмір партії операцій
    pub batch_size: usize,
    
    /// UA: Стратегія виділення пам'яті
    pub memory_allocation_strategy: MemoryStrategy,
    
    /// UA: Складність операцій
    pub operation_complexity: OperationComplexity,
}

/// UA: Стратегія виділення пам'яті
#[derive(Debug, Clone)]
pub enum MemoryStrategy {
    /// UA: Агресивне виділення (для високопродуктивного обладнання)
    Aggressive,
    
    /// UA: Консервативне виділення (для обмеженого обладнання)
    Conservative,
}

/// UA: Складність операцій
#[derive(Debug, Clone)]
pub enum OperationComplexity {
    /// UA: Стандартна складність
    Standard,
    
    /// UA: Висока складність (для потужного обладнання)
    High,
}

/// UA: Коригує кількість потоків на основі продуктивності
fn adjust_thread_count(detected_cores: usize, is_high_performance: bool) -> usize {
    if is_high_performance {
        // UA: Для високопродуктивного обладнання використовуємо більше потоків
        (detected_cores * 2).min(64) // UA: Максимум 64 потоки
    } else {
        // UA: Для слабкого обладнання використовуємо менше потоків
        detected_cores.max(1).min(8) // UA: Мінімум 1, максимум 8
    }
}

/// UA: Коригує розмір партії на основі продуктивності
fn adjust_batch_size(is_high_performance: bool, is_low_performance: bool) -> usize {
    if is_high_performance {
        1000 // UA: Велика партія для потужного обладнання
    } else if is_low_performance {
        10   // UA: Мала партія для слабкого обладнання
    } else {
        100  // UA: Стандартна партія
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_hardware_classification() {
        // UA: Тест класифікації базового обладнання
        let basic = classify_hardware(2, 4);
        assert!(matches!(basic, HardwareProfile::Basic { .. }));

        // UA: Тест класифікації стандартного обладнання
        let standard = classify_hardware(4, 8);
        assert!(matches!(standard, HardwareProfile::Standard { .. }));

        // UA: Тест класифікації високопродуктивного обладнання
        let high_perf = classify_hardware(16, 16);
        assert!(matches!(high_perf, HardwareProfile::HighPerformance { .. }));

        // UA: Тест класифікації ентерпрайз обладнання
        let enterprise = classify_hardware(32, 32);
        assert!(matches!(enterprise, HardwareProfile::Enterprise { .. }));
    }

    #[test]
    fn test_performance_range() {
        let basic = HardwareProfile::Basic { cores: 2, memory_gb: 4 };
        let standard = HardwareProfile::Standard { cores: 4, memory_gb: 8 };
        let high_perf = HardwareProfile::HighPerformance { cores: 16, memory_gb: 32 };
        let enterprise = HardwareProfile::Enterprise { cores: 64, memory_gb: 128 };

        let (_basic_min, basic_max) = get_expected_performance_range(&basic);
        let (standard_min, standard_max) = get_expected_performance_range(&standard);
        let (high_perf_min, high_perf_max) = get_expected_performance_range(&high_perf);
        let (enterprise_min, _enterprise_max) = get_expected_performance_range(&enterprise);

        // UA: Перевіряємо, що діапазони зростають з потужністю обладнання
        assert!(standard_min > basic_max);
        assert!(high_perf_min > standard_max);
        assert!(enterprise_min > high_perf_max);
    }
}