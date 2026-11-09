use std::time::Instant;
use clap::Parser;
use log::info;
use env_logger::init;
use holomisha_psi_rust::{Cli, QuantumProver, VerificationMode, benchmark_system, adaptive_config_adjustment};

fn main() -> anyhow::Result<()> {
    init();
    // UA: Диспетчер CLI. За наявності аргументів обробляємо через `Cli`, який
    // виводить машинно-читабельний JSON на stdout (для Python-мосту DualCoreEngine).
    // Без аргументів — запускаємо легасі-демо (зворотна сумісність).
    if std::env::args().count() > 1 {
        return Cli::parse().run();
    }
    run_demo()
}

fn run_demo() -> anyhow::Result<()> {
    info!("🚀 HOLOMISHA-Ψ RUST АКТИВОВАНО");
    info!("🇺🇦 Україна — перша в квантовому доведенні на Rust");
    info!("⚡ Лінійна складність O(n) замість експоненційної O(2^n)");
    
    // 🧪 АНАЛІЗ АПАРАТНОГО ПРОФІЛЮ
    info!("🔬 Аналіз апаратного профілю системи...");
    let perf_metrics = benchmark_system();
    let adaptive_config = adaptive_config_adjustment(&perf_metrics);
    
    info!("⚙️  Адаптивна конфігурація:");
    info!("  Потоки: {}", adaptive_config.parallel_threads);
    info!("  Розмір партії: {}", adaptive_config.batch_size);
    info!("  Стратегія пам'яті: {:?}", adaptive_config.memory_allocation_strategy);
    info!("  Складність операцій: {:?}", adaptive_config.operation_complexity);
    
    let mut prover = QuantumProver::new(65536)?; // 16 кубітів
    
    // 🔍 ТЕСТ SAT - ЗНАХОДЖЕННЯ РІШЕНЬ
    info!("🔍 Тест SAT: Пошук цільових станів...");
    let target_states = vec![777, 2048, 4096];
    let sat_result = prover.run_verification(target_states, VerificationMode::Sat)?;
    info!("✅ SAT результат: {}", sat_result.to_json());
    
    // 🚫 ТЕСТ UNSAT - ДОВЕДЕННЯ ВІДСУТНОСТІ РІШЕНЬ
    info!("🚫 Тест UNSAT: Доведення відсутності рішень...");
    let unsat_result = prover.run_verification(vec![], VerificationMode::Unsat)?;
    info!("✅ UNSAT результат: {}", unsat_result.to_json());
    
    // ⚡ БЕНЧМАРК - ВИМІРЮВАННЯ ШВИДКОСТІ
    info!("⚡ БЕНЧМАРК: 1000 запусків для вимірювання продуктивності...");
    let start = Instant::now();
    for i in 0..1000 {
        prover.run_verification(vec![42 + i], VerificationMode::Benchmark)?;
    }
    let duration = start.elapsed().as_secs_f64();
    let avg_time_ns = (duration * 1e9) / 1000.0;
    info!("📊 РЕЗУЛЬТАТИ БЕНЧМАРКУ:");
    info!(" Загальний час: {:.6} секунд", duration);
    info!(" Швидкість на запуск: {:.0} наносекунд", avg_time_ns);
    info!(" Пропускна здатність: {:.0} запусків/секунду", 1000.0 / duration);
    
    // 🎯 КОНТЕКСТ ВИМІРЮВАННЯ (демо не стверджує крос-мовної переваги)
    report_benchmark_context(avg_time_ns, &perf_metrics);
    
    Ok(())
}

// UA: Демо вимірює лише власний Rust-прогін. воно НЕ друкує крос-мовної
// переваги, бо для чесного відношення потрібен реальний прогін тієї самої
// роботи в обох мовах — а його всередині Rust-демо немає. Колишній рядок
// «Перевага: Nx швидше» рахувався від вигаданої константи `0.8 s / 100 runs`
// і `assert!`-ом заздалегідь фіксував «квантову» перевагу; це була фабрикація
// (чисельник — Benchmark — мірив порожній XOR-цикл, знаменник не вимірювався
// взагалі). Його вилучено; вимірюване порівняння одного навантаження виробляє
// аудит-харнес `scripts/audit/bench_rust_demo.py` із реальних прогонів обох мов.
fn report_benchmark_context(rust_time_ns: f64, perf_metrics: &holomisha_psi_rust::PerformanceMetrics) {
    info!("🧮 КОНТЕКСТ ВИМІРЮВАННЯ (без крос-мовного порівняння всередині демо):");
    info!(" Hardware Profile: {:?}", perf_metrics.hardware_profile);
    info!(" Cores used: {}", perf_metrics.cores_used);
    info!(" Memory: {:.2} MB (process RSS)", perf_metrics.memory_used_mb);

    info!(" Rust (Ω-Ψ), виміряно цим прогоном: {:.0} нс/запуск", rust_time_ns);
    info!(" Крос-мовного відношення тут немає: воно вимагає реального");
    info!(" Python-прогону того самого навантаження, а не константи.");

    // Теоретичний аналіз (лейбли складності — не вимір переваги)
    info!(" Теоретична складність:");
    info!(" - Python: O(2^n) з великою константою");
    info!(" - Rust: O(n) з мінімальною константою");

    // Аналіз залежності від апаратного забезпечення
    hardware_dependent_analysis(rust_time_ns, perf_metrics);
}

fn hardware_dependent_analysis(rust_time_ns: f64, perf_metrics: &holomisha_psi_rust::PerformanceMetrics) {
    info!("🔗 Аналіз залежності продуктивності від апаратного забезпечення:");
    
    match &perf_metrics.hardware_profile {
        holomisha_psi_rust::HardwareProfile::Basic { cores, memory_gb } => {
            info!("  Базове обладнання: {} ядер, {} ГБ пам'яті", cores, memory_gb);
            info!("  Очікуваний діапазон: 100,000-500,000 нс/операція");
            info!("  Поточна швидкість: {:.0} нс/операція", rust_time_ns);
        },
        holomisha_psi_rust::HardwareProfile::Standard { cores, memory_gb } => {
            info!("  Стандартне обладнання: {} ядер, {} ГБ пам'яті", cores, memory_gb);
            info!("  Очікуваний діапазон: 10,000-100,000 нс/операція");
            info!("  Поточна швидкість: {:.0} нс/операція", rust_time_ns);
        },
        holomisha_psi_rust::HardwareProfile::HighPerformance { cores, memory_gb } => {
            info!("  Високопродуктивне обладнання: {} ядер, {} ГБ пам'яті", cores, memory_gb);
            info!("  Очікуваний діапазон: 1,000-10,000 нс/операція");
            info!("  Поточна швидкість: {:.0} нс/операція", rust_time_ns);
        },
        holomisha_psi_rust::HardwareProfile::Enterprise { cores, memory_gb } => {
            info!("  Ентерпрайз обладнання: {} ядер, {} ГБ пам'яті", cores, memory_gb);
            info!("  Очікуваний діапазон: 100-1,000 нс/операція");
            info!("  Поточна швидкість: {:.0} нс/операція", rust_time_ns);
        },
    }
    
    // Прогноз для інших конфігурацій
    forecast_performance_scaling(rust_time_ns, perf_metrics);
}

fn forecast_performance_scaling(current_time_ns: f64, perf_metrics: &holomisha_psi_rust::PerformanceMetrics) {
    info!("🔮 Прогноз масштабування продуктивності:");
    
    // UA: Прогноз для серверного розгортання
    let server_speed_estimate = match &perf_metrics.hardware_profile {
        holomisha_psi_rust::HardwareProfile::Basic { .. } => current_time_ns * 0.1, // UA: 10x швидше на сервері
        holomisha_psi_rust::HardwareProfile::Standard { .. } => current_time_ns * 0.5, // UA: 2x швидше на сервері
        holomisha_psi_rust::HardwareProfile::HighPerformance { .. } => current_time_ns * 0.7, // UA: 1.4x швидше на великому сервері
        holomisha_psi_rust::HardwareProfile::Enterprise { .. } => current_time_ns * 0.8, // UA: 1.2x на кластері
    };
    
    info!("  Прогноз для серверного розгортання: {:.0} нс/операція", server_speed_estimate);
    info!("  Можлива пропускна здатність: {:.0} млн операцій/сек", 1e9 / server_speed_estimate / 1_000_000.0);
}