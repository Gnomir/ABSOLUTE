//! Performance Monitoring and Hardware-Adaptive Scaling for HOLOMISHA-Ψ
//! 
//! UA: Модуль моніторингу продуктивності та адаптивного масштабування для HOLOMISHA-Ψ
//! UA: Вимірює параметри апаратного забезпечення та адаптує продуктивність відповідно

use std::hint::black_box;
use std::time::Instant;
use log::{info, debug};
use sysinfo::{ProcessExt, System, SystemExt};

use crate::{QuantumProver, VerificationMode};

/// UA: Структура для збору статистики продуктивності
#[derive(Debug, Clone)]
pub struct PerformanceMetrics {
    /// UA: Кількість операцій в секунду
    pub ops_per_second: f64,
    
    /// UA: Середній час операції в наносекундах
    pub avg_operation_time_ns: f64,
    
    /// UA: Завантаження CPU процесом проби за вікно виміру, % від усієї машини (0–100)
    pub cpu_utilization: f64,

    /// UA: Резидентна пам'ять (RSS) процесу після проби, MB — не пам'ять усієї системи
    pub memory_used_mb: f64,
    
    /// UA: Кількість використаних ядер
    pub cores_used: usize,
    
    /// UA: Тип апаратного забезпечення
    pub hardware_profile: HardwareProfile,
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

/// UA: Вимірює продуктивність системи на НАВАНТАЖЕННІ ТОГО САМОГО КЛАСУ,
/// який адаптує: реальних верифікаційних операцій солвера.
///
/// HONESTY (calibration class, closed 2026-10-31): the throughput probe runs
/// `QuantumProver::run_verification` (SAT path over the same power-of-two
/// topology the demo itself verifies against) in a loop-carried, data-dependent
/// chain whose seed, targets and outcome use pass through `black_box`, so the
/// optimizer cannot fold or eliminate it. Previously the probe timed an integer
/// ALU xorshift chain (~1e8 ops/s) while `adaptive_config_adjustment` compares
/// `ops_per_second` against solver-rate expected ranges (max 1e7): the
/// classifier was true-by-construction on every machine and never
/// discriminated. Before that, the body was a compile-time-folded literal. The
/// probe window is time-budgeted (>= 150 ms, hard cap on operations) so the
/// measurement is real on slow hosts without running away on fast ones.
/// `cpu_utilization` and `memory_used_mb` are read from the operating system
/// via `sysinfo` (the CPU sample spans the workload window); they used to be
/// the literal constants `100.0` / `10.0`, which attested metrics no run
/// produced.
///
/// HONESTY (2026-11-09): both are measured for THIS process, not the whole
/// machine. The system-wide reading (`global_cpu_info()`, and the per-CPU
/// average) returned 0.0 on every call under sysinfo 0.29 on Windows 11
/// (checked live: 0.0 under a 10-core rayon load the process counter saw as
/// 1025%), and `used_memory()` is the memory used by the whole OS (~11 GB),
/// not by the probe (~21 MB RSS). Process CPU is normalised by the core count
/// to a 0–100 share of the machine.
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
    
    // UA: Навантаження того самого класу, який керується: реальні SAT-перевірки
    // солвера над доменом-топологією демона (65536). Кожна ітерація залежить від
    // попередньої (ланцюжок через `black_box`), тож оптимізатор не може ні
    // згорнути цикл, ні усунути результат.
    const PROBE_DIMENSION: usize = 65536; // та сама топологія, що й у демона
    const MIN_WINDOW_SECS: f64 = 0.15; // мінімальне вікно виміру
    const MAX_OPERATIONS: u64 = 500_000; // жорстка стеля для швидких машин
    let mut prover = QuantumProver::new(PROBE_DIMENSION)
        .expect("65536 is a power-of-two topology accepted by QuantumProver::new");

    // UA: Перше відвідування процесу відкриває вікно CPU-виміру проби.
    let pid = sysinfo::get_current_pid().ok();
    if let Some(pid) = pid {
        sys.refresh_process(pid);
    }
    let test_start = Instant::now();
    let mut seed: u64 = black_box(0x9E3779B97F4A7C15);
    let mut accumulator: u64 = black_box(0u64);
    let mut completed: u64 = 0;
    while completed < MAX_OPERATIONS {
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        let target = (seed as usize) & (PROBE_DIMENSION - 1);
        let outcome = prover.run_verification(black_box(vec![target]), VerificationMode::Sat);
        // UA: результат споживається у ланцюжку — без цього цикл можна усунути.
        let consumed = match &outcome {
            Ok(r) => r.proof_hash.len() as u64 ^ (r.confidence.to_bits()),
            Err(_) => 1,
        };
        accumulator = black_box(accumulator.wrapping_add(consumed));
        completed += 1;
        if completed >= 32 && test_start.elapsed().as_secs_f64() >= MIN_WINDOW_SECS {
            break;
        }
    }
    let work_secs = test_start.elapsed().as_secs_f64();
    let test_duration = work_secs * 1e9;
    let avg_operation_time_ns = test_duration / completed as f64;
    
    // UA: Розраховуємо продуктивність фактично виконаного навантаження
    let ops_per_second = completed as f64 / work_secs;
    
    // UA: Метрики з ОС для ЦЬОГО процесу: друге відвідування закриває вікно
    // навантаження. sysinfo віддає CPU процесу у % одного ядра (12 ядер = до
    // 1200%), тож ділимо на кількість ядер, щоб отримати частку машини.
    // Пам'ять процесу (RSS) у цій версії sysinfo — у байтах, як і total_memory.
    let (cpu_utilization, memory_used_mb) = match pid {
        Some(pid) if sys.refresh_process(pid) => match sys.process(pid) {
            Some(p) => (
                (p.cpu_usage() as f64 / cores.max(1) as f64).clamp(0.0, 100.0),
                p.memory() as f64 / (1024.0 * 1024.0),
            ),
            None => (0.0, 0.0),
        },
        _ => (0.0, 0.0),
    };
    
    let metrics = PerformanceMetrics {
        ops_per_second,
        avg_operation_time_ns,
        cpu_utilization,
        memory_used_mb,
        cores_used: cores,
        hardware_profile,
    };
    
    // UA: Акумулятор використано лише для того, щоб ланцюжок не згорнули;
    // виводимо його одним символом, щоб оптимізатор не міг видалити цикл.
    debug!("  Перевірка ланцюжка (не вимір): {}", accumulator % 7);
    
    info!("📈 Результати вимірювання продуктивності:");
    info!("  Клас навантаження проби: SAT-верифікації солвера, домен {}", PROBE_DIMENSION);
    info!("  Виконано перевірок: {}", completed);
    info!("  Операцій в секунду: {:.0}", metrics.ops_per_second);
    info!("  Середній час операції: {:.2} нс", metrics.avg_operation_time_ns);
    info!("  Кількість ядер: {}", metrics.cores_used);
    info!("  Загальна пам'ять: {} ГБ", total_memory_gb);
    info!("  Пам'ять процесу (RSS): {:.1} MB", metrics.memory_used_mb);
    info!("  Завантаження CPU процесом проби: {:.1}% машини", metrics.cpu_utilization);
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
        // UA: 12*16=192 — всередині діапазону HighPerformance [64, 256).
        // (16,16)=256 рівно на межі і коректно класифікується як Enterprise.
        let high_perf = classify_hardware(12, 16);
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

        let (basic_min, basic_max) = get_expected_performance_range(&basic);
        let (standard_min, standard_max) = get_expected_performance_range(&standard);
        let (high_perf_min, high_perf_max) = get_expected_performance_range(&high_perf);
        let (enterprise_min, enterprise_max) = get_expected_performance_range(&enterprise);

        // UA: Діапазони монотонно зростають з потужністю обладнання: кожна межа
        // наступного профілю строго перевищує однойменну межу попереднього.
        // (Межі суміжні за задумом: max попереднього == min наступного, тому
        //  порівнюємо однойменні межі, а не min проти чужого max.)
        assert!(standard_min > basic_min && standard_max > basic_max);
        assert!(high_perf_min > standard_min && high_perf_max > standard_max);
        assert!(enterprise_min > high_perf_min && enterprise_max > high_perf_max);
    }

    #[test]
    fn test_benchmark_metrics_are_measured_for_this_process() {
        // UA: Регресія: системний CPU під sysinfo 0.29/Windows завжди давав 0.0,
        // а used_memory() — пам'ять усієї ОС. Обидві метрики мають бути
        // виміряні для процесу проби: CPU > 0 під навантаженням, RSS > 0 і
        // менше за загальну пам'ять машини.
        let m = benchmark_system();
        let mut sys = System::new();
        sys.refresh_memory();
        let total_mb = sys.total_memory() as f64 / (1024.0 * 1024.0);
        assert!(m.cpu_utilization > 0.0 && m.cpu_utilization <= 100.0, "cpu={}", m.cpu_utilization);
        assert!(m.memory_used_mb > 0.0, "rss={}", m.memory_used_mb);
        assert!(m.memory_used_mb < total_mb / 4.0, "rss={} total={}", m.memory_used_mb, total_mb);
    }
}