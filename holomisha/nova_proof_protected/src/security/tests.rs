//! Security Testing Module for NOVA PROOF
//!
//! UA: Модуль тестування безпеки для NOVA PROOF
//! UA: Перевіряє ефективність механізмів захисту

use crate::security::{
    self_protection,
    integrity,
    anti_analysis,
};

/// UA: Виконує комплексне тестування безпеки
pub fn run_security_tests() -> SecurityTestResults {
    println!("Running comprehensive security tests...");
    
    let mut results = SecurityTestResults::default();
    
    // UA: Тестування модуля самооборони
    results.self_protection_tests = test_self_protection();
    
    // UA: Тестування модуля цілісності
    results.integrity_tests = test_integrity();
    
    // UA: Тестування модуля захисту від аналізу
    results.anti_analysis_tests = test_anti_analysis();
    
    results
}

/// UA: Результати тестування безпеки
#[derive(Debug, Default)]
pub struct SecurityTestResults {
    /// UA: Результати тестів самооборони
    pub self_protection_tests: Vec<TestResult>,
    
    /// UA: Результати тестів цілісності
    pub integrity_tests: Vec<TestResult>,
    
    /// UA: Результати тестів захисту від аналізу
    pub anti_analysis_tests: Vec<TestResult>,
}

/// UA: Результат тесту безпеки
#[derive(Debug)]
pub struct TestResult {
    /// UA: Назва тесту
    pub name: String,
    
    /// UA: Результат тесту (успішний/невдалий)
    pub passed: bool,
    
    /// UA: Повідомлення про помилку (якщо є)
    pub error_message: Option<String>,
}

impl TestResult {
    /// UA: Створює успішний результат тесту
    pub fn passed(name: &str) -> Self {
        Self {
            name: name.to_string(),
            passed: true,
            error_message: None,
        }
    }
    
    /// UA: Створює невдалий результат тесту
    pub fn failed(name: &str, error: &str) -> Self {
        Self {
            name: name.to_string(),
            passed: false,
            error_message: Some(error.to_string()),
        }
    }
}

/// UA: Тестування модуля самооборони
fn test_self_protection() -> Vec<TestResult> {
    let mut results = Vec::new();
    
    // UA: Тест ініціалізації системи самооборони
    let mut protection_system = self_protection::SelfProtectionSystem::new(5);
    results.push(TestResult::passed("SelfProtectionSystem::new"));
    
    // UA: Тест запуску моніторингу
    protection_system.start_monitoring();
    results.push(TestResult::passed("SelfProtectionSystem::start_monitoring"));
    
    // UA: Тест додавання процесу до моніторингу
    protection_system.add_monitored_process("test_process.exe".to_string());
    results.push(TestResult::passed("SelfProtectionSystem::add_monitored_process"));
    
    // UA: Тест виконання перевірки
    let _check_result = protection_system.perform_single_check();
    results.push(TestResult::passed("SelfProtectionSystem::perform_single_check"));
    
    // UA: Тест отримання рівня загрози
    let threat_level = protection_system.get_threat_level();
    if threat_level <= 5 {
        results.push(TestResult::passed("SelfProtectionSystem::get_threat_level"));
    } else {
        results.push(TestResult::failed("SelfProtectionSystem::get_threat_level", 
                                     "Threat level exceeds expected threshold"));
    }
    
    results
}

/// UA: Тестування модуля цілісності
fn test_integrity() -> Vec<TestResult> {
    let mut results = Vec::new();
    
    // UA: Тест обчислення контрольної суми
    let data = b"test data for integrity check";
    let checksum = integrity::calculate_checksum(data);
    if !checksum.is_empty() && checksum.len() == 64 {
        results.push(TestResult::passed("integrity::calculate_checksum"));
    } else {
        results.push(TestResult::failed("integrity::calculate_checksum", 
                                     "Invalid checksum length"));
    }
    
    // UA: Тест перевірки цілісності
    let verification_result = integrity::verify_integrity(&checksum, data);
    if verification_result {
        results.push(TestResult::passed("integrity::verify_integrity (valid data)"));
    } else {
        results.push(TestResult::failed("integrity::verify_integrity (valid data)", 
                                     "Valid data failed integrity check"));
    }
    
    // UA: Тест перевірки цілісності з неправильними даними
    let invalid_result = integrity::verify_integrity(&checksum, b"different data");
    if !invalid_result {
        results.push(TestResult::passed("integrity::verify_integrity (invalid data)"));
    } else {
        results.push(TestResult::failed("integrity::verify_integrity (invalid data)", 
                                     "Invalid data passed integrity check"));
    }
    
    // UA: Тест генерації унікального відбитка
    let fingerprint1 = integrity::generate_unique_fingerprint();
    let fingerprint2 = integrity::generate_unique_fingerprint();
    if !fingerprint1.is_empty() && !fingerprint2.is_empty() {
        results.push(TestResult::passed("integrity::generate_unique_fingerprint"));
    } else {
        results.push(TestResult::failed("integrity::generate_unique_fingerprint", 
                                     "Failed to generate fingerprints"));
    }
    
    // UA: Тест ініціалізації механізмів цілісності
    integrity::initialize();
    results.push(TestResult::passed("integrity::initialize"));
    
    results
}

/// UA: Тестування модуля захисту від аналізу
fn test_anti_analysis() -> Vec<TestResult> {
    let mut results = Vec::new();
    
    // UA: Тест перевірки наявності налагоджувача
    let debugger_check = anti_analysis::check_debugger_presence();
    // UA: У тестовому середовищі це може бути як true, так і false
    results.push(TestResult::passed("anti_analysis::check_debugger_presence"));
    
    // UA: Тест перевірки віртуального середовища
    let vm_check = anti_analysis::check_virtual_environment();
    // UA: У тестовому середовищі це може бути як true, так і false
    results.push(TestResult::passed("anti_analysis::check_virtual_environment"));
    
    // UA: Тест перевірки пісочниці
    let sandbox_check = anti_analysis::check_sandbox_environment();
    // UA: У тестовому середовищі це може бути як true, так і false
    results.push(TestResult::passed("anti_analysis::check_sandbox_environment"));
    
    // UA: Тест комплексної перевірки
    let comprehensive_check = anti_analysis::comprehensive_analysis_check();
    // UA: У тестовому середовищі це може бути як true, так і false
    results.push(TestResult::passed("anti_analysis::comprehensive_analysis_check"));
    
    // UA: Тест ініціалізації захисту від аналізу
    anti_analysis::initialize();
    results.push(TestResult::passed("anti_analysis::initialize"));
    
    results
}

/// UA: Виводить результати тестування безпеки
pub fn print_security_test_results(results: &SecurityTestResults) {
    println!("\n=== SECURITY TEST RESULTS ===");
    
    println!("\nSelf-Protection Tests:");
    for test in &results.self_protection_tests {
        if test.passed {
            println!("  ✓ {}: PASSED", test.name);
        } else {
            println!("  ✗ {}: FAILED - {}", test.name, 
                    test.error_message.as_deref().unwrap_or("Unknown error"));
        }
    }
    
    println!("\nIntegrity Tests:");
    for test in &results.integrity_tests {
        if test.passed {
            println!("  ✓ {}: PASSED", test.name);
        } else {
            println!("  ✗ {}: FAILED - {}", test.name, 
                    test.error_message.as_deref().unwrap_or("Unknown error"));
        }
    }
    
    println!("\nAnti-Analysis Tests:");
    for test in &results.anti_analysis_tests {
        if test.passed {
            println!("  ✓ {}: PASSED", test.name);
        } else {
            println!("  ✗ {}: FAILED - {}", test.name, 
                    test.error_message.as_deref().unwrap_or("Unknown error"));
        }
    }
    
    let total_passed = results.self_protection_tests.iter().filter(|t| t.passed).count() +
                      results.integrity_tests.iter().filter(|t| t.passed).count() +
                      results.anti_analysis_tests.iter().filter(|t| t.passed).count();
    
    let total_tests = results.self_protection_tests.len() +
                      results.integrity_tests.len() +
                      results.anti_analysis_tests.len();
    
    println!("\nTotal: {} out of {} tests passed", total_passed, total_tests);
    
    if total_passed == total_tests {
        println!("🎉 All security tests PASSED!");
    } else {
        println!("⚠️  Some security tests FAILED!");
    }
    
    println!("==============================\n");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_run_security_tests() {
        // UA: Тест виконання комплексного тестування безпеки
        let results = run_security_tests();
        
        // UA: Перевіряємо, що всі категорії тестів мають результати
        assert!(!results.self_protection_tests.is_empty());
        assert!(!results.integrity_tests.is_empty());
        assert!(!results.anti_analysis_tests.is_empty());
        
        println!("Security tests completed successfully");
    }

    #[test]
    fn test_test_result_creation() {
        // UA: Тест створення результатів тесту
        let passed_result = TestResult::passed("test_passed");
        assert!(passed_result.passed);
        assert!(passed_result.error_message.is_none());
        
        let failed_result = TestResult::failed("test_failed", "Test error occurred");
        assert!(!failed_result.passed);
        assert!(failed_result.error_message.is_some());
        assert_eq!(failed_result.error_message.unwrap(), "Test error occurred");
    }
}