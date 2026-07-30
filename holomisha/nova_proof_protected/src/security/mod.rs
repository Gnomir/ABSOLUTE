//! Security module for NOVA PROOF Protected Verification Engine
//!
//! UA: Модуль безпеки для захищеного двигуна верифікації NOVA PROOF
//! UA: Містяє механізми захисту та автоматичної самооборони

pub mod self_protection;
pub mod integrity;
pub mod anti_analysis;
pub mod advanced_integrity;
pub mod tests;

// UA: Використовуємо аудит з головного модуля
use crate::audit;

/// UA: Ініціалізація всіх механізмів безпеки
pub fn initialize_security_modules() {
    println!("Initializing security modules...");
    
    // UA: Ініціалізація аудиту першою
    crate::audit::initialize_audit_system();
    crate::audit::log_info("SECURITY", "Starting security modules initialization", 5000);
    
    // UA: Ініціалізація модулів безпеки
    self_protection::initialize();
    integrity::initialize();
    anti_analysis::initialize();
    advanced_integrity::initialize();
    
    // UA: Адаптивна конфігурація безпеки
    adapt_security_to_current_threat_level();
    
    crate::audit::log_info("SECURITY", "Security modules initialized successfully", 5001);
    println!("Security modules initialized successfully.");
}

/// UA: Адаптує безпеку до поточного рівня загрози
fn adapt_security_to_current_threat_level() {
    // UA: Отримуємо глобальний менеджер конфігурації
    let config_manager = crate::config_manager::ConfigManager::global_instance();
    
    // UA: Отримуємо поточний рівень безпеки
    let security_level = config_manager.get_int("security_level").unwrap_or(7);
    
    // UA: Налаштовуємо параметри в залежності від рівня безпеки
    if security_level > 5 {
        // UA: Підвищуємо чутливість виявлення загроз
        let _ = config_manager.set_value(
            "threat_detection_sensitivity".to_string(),
            crate::config_manager::ConfigValueType::Float(0.90 + (security_level as f64 - 5.0) * 0.02),
            "Adapted to high security level".to_string()
        );
        
        // UA: Зменшуємо інтервал перевірки цілісності
        let _ = config_manager.set_value(
            "integrity_check_interval_ms".to_string(),
            crate::config_manager::ConfigValueType::Integer(500 / security_level.max(1)),
            "Adapted to high security level".to_string()
        );
        
        crate::audit::log_security_event("SECURITY_ADAPTATION", &format!("Security adapted to level {}", security_level), 5002);
    } else {
        crate::audit::log_info("SECURITY_ADAPTATION", &format!("Standard security level: {}", security_level), 5003);
    }
}

/// UA: Запускає комплексне тестування безпеки
pub fn run_comprehensive_security_tests() {
    println!("Running comprehensive security tests...");
    audit::log_info("SECURITY_TESTS", "Starting comprehensive security tests", 5100);
    
    let results = tests::run_security_tests();
    tests::print_security_test_results(&results);
    
    audit::print_audit_report();
}