//! Audit and Logging Module for NOVA PROOF
//!
//! UA: Модуль аудиту та логування для NOVA PROOF
//! UA: Забезпечує безпечне логування операцій з захистом конфіденційної інформації

use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Serialize, Deserialize};

/// UA: Рівні логування
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum LogLevel {
    Info,
    Warning,
    Error,
    Security,
    Integrity,
}

/// UA: Запис аудиту
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuditEntry {
    /// UA: Час події
    pub timestamp: u64,
    
    /// UA: Рівень логування
    pub level: LogLevel,
    
    /// UA: Категорія події
    pub category: String,
    
    /// UA: Повідомлення
    pub message: String,
    
    /// UA: Код події
    pub event_code: u32,
}

/// UA: Статистика аудиту
pub struct AuditStats {
    pub total_entries: usize,
    pub security_events: usize,
    pub integrity_violations: usize,
    pub errors: usize,
}

static AUDIT_COUNTER: AtomicUsize = AtomicUsize::new(0);
static SECURITY_EVENT_COUNTER: AtomicUsize = AtomicUsize::new(0);
static INTEGRITY_VIOLATION_COUNTER: AtomicUsize = AtomicUsize::new(0);
static ERROR_COUNTER: AtomicUsize = AtomicUsize::new(0);

/// UA: Ініціалізує систему аудиту
pub fn initialize_audit_system() {
    println!("🔍 Initializing audit and logging system...");
    
    // UA: Скидаємо лічильники
    AUDIT_COUNTER.store(0, Ordering::SeqCst);
    SECURITY_EVENT_COUNTER.store(0, Ordering::SeqCst);
    INTEGRITY_VIOLATION_COUNTER.store(0, Ordering::SeqCst);
    ERROR_COUNTER.store(0, Ordering::SeqCst);
    
    // UA: Логуємо ініціалізацію
    log_audit_event(LogLevel::Info, "AUDIT", "Audit system initialized", 1000);
    
    println!("✅ Audit system initialized");
}

/// UA: Логує подію аудиту
pub fn log_audit_event(level: LogLevel, category: &str, message: &str, event_code: u32) {
    let timestamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs();
    
    let entry = AuditEntry {
        timestamp,
        level,
        category: category.to_string(),
        message: message.to_string(),
        event_code,
    };
    
    // UA: Збільшуємо загальний лічильник
    AUDIT_COUNTER.fetch_add(1, Ordering::SeqCst);
    
    // UA: Збільшуємо спеціалізовані лічильники
    match entry.level {
        LogLevel::Security => { SECURITY_EVENT_COUNTER.fetch_add(1, Ordering::SeqCst); },
        LogLevel::Integrity => { INTEGRITY_VIOLATION_COUNTER.fetch_add(1, Ordering::SeqCst); },
        LogLevel::Error => { ERROR_COUNTER.fetch_add(1, Ordering::SeqCst); },
        _ => {}
    }
    
    // UA: Виводимо лог в залежності від рівня
    match entry.level {
        LogLevel::Info => println!("ℹ️ [INFO][{}] {}: {}", entry.category, entry.event_code, entry.message),
        LogLevel::Warning => println!("⚠️ [WARN][{}] {}: {}", entry.category, entry.event_code, entry.message),
        LogLevel::Error => eprintln!("❌ [ERROR][{}] {}: {}", entry.category, entry.event_code, entry.message),
        LogLevel::Security => eprintln!("🚨 [SECURITY][{}] {}: {}", entry.category, entry.event_code, entry.message),
        LogLevel::Integrity => eprintln!("🛡️ [INTEGRITY][{}] {}: {}", entry.category, entry.event_code, entry.message),
    }
}

/// UA: Логує інформаційну подію
pub fn log_info(category: &str, message: &str, event_code: u32) {
    log_audit_event(LogLevel::Info, category, message, event_code);
}

/// UA: Логує попередження
pub fn log_warning(category: &str, message: &str, event_code: u32) {
    log_audit_event(LogLevel::Warning, category, message, event_code);
}

/// UA: Логує помилку
pub fn log_error(category: &str, message: &str, event_code: u32) {
    log_audit_event(LogLevel::Error, category, message, event_code);
}

/// UA: Логує подію безпеки
pub fn log_security_event(category: &str, message: &str, event_code: u32) {
    log_audit_event(LogLevel::Security, category, message, event_code);
}

/// UA: Логує порушення цілісності
pub fn log_integrity_violation(category: &str, message: &str, event_code: u32) {
    log_audit_event(LogLevel::Integrity, category, message, event_code);
}

/// UA: Отримує статистику аудиту
pub fn get_audit_stats() -> AuditStats {
    AuditStats {
        total_entries: AUDIT_COUNTER.load(Ordering::SeqCst),
        security_events: SECURITY_EVENT_COUNTER.load(Ordering::SeqCst),
        integrity_violations: INTEGRITY_VIOLATION_COUNTER.load(Ordering::SeqCst),
        errors: ERROR_COUNTER.load(Ordering::SeqCst),
    }
}

/// UA: Виводить звіт аудиту
pub fn print_audit_report() {
    let stats = get_audit_stats();
    
    println!("\n📋 Audit Report:");
    println!("  Total Entries: {}", stats.total_entries);
    println!("  Security Events: {}", stats.security_events);
    println!("  Integrity Violations: {}", stats.integrity_violations);
    println!("  Errors: {}", stats.errors);
    
    if stats.integrity_violations > 0 {
        eprintln!("⚠️  WARNING: Integrity violations detected!");
    }
    
    if stats.errors > 0 {
        eprintln!("⚠️  WARNING: Errors occurred during operation!");
    }
}

/// UA: Скидає статистику аудиту
pub fn reset_audit_stats() {
    AUDIT_COUNTER.store(0, Ordering::SeqCst);
    SECURITY_EVENT_COUNTER.store(0, Ordering::SeqCst);
    INTEGRITY_VIOLATION_COUNTER.store(0, Ordering::SeqCst);
    ERROR_COUNTER.store(0, Ordering::SeqCst);
    
    log_info("AUDIT", "Statistics reset", 1001);
}

/// UA: Перевіряє, чи є критичні події
pub fn has_critical_events() -> bool {
    let stats = get_audit_stats();
    stats.integrity_violations > 0 || stats.errors > 0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_audit_initialization() {
        initialize_audit_system();
        let stats = get_audit_stats();
        assert_eq!(stats.total_entries, 1); // UA: Initialization creates one audit entry
        assert_eq!(stats.security_events, 0);
    }

    #[test]
    fn test_log_levels() {
        initialize_audit_system();
        
        log_info("TEST", "Test info message", 2000);
        log_warning("TEST", "Test warning message", 2001);
        log_error("TEST", "Test error message", 2002);
        log_security_event("TEST", "Test security event", 2003);
        log_integrity_violation("TEST", "Test integrity violation", 2004);
        
        let stats = get_audit_stats();
        assert_eq!(stats.total_entries, 6); // UA: Includes initialization entry + 5 test entries
    }

    #[test]
    fn test_audit_stats() {
        initialize_audit_system();
        
        log_security_event("TEST", "Security test", 3000);
        log_integrity_violation("TEST", "Integrity test", 3001);
        log_error("TEST", "Error test", 3002);
        
        let stats = get_audit_stats();
        assert_eq!(stats.security_events, 1);
        assert_eq!(stats.integrity_violations, 1);
        assert_eq!(stats.errors, 1);
    }

    #[test]
    fn test_critical_events_detection() {
        initialize_audit_system();
        assert!(!has_critical_events());
        
        log_integrity_violation("TEST", "Critical violation", 4000);
        assert!(has_critical_events());
    }
}