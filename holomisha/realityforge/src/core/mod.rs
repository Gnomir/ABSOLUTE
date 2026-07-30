//! Core module for RealityForge Quantum Security Platform
//!
//! UA: Основний модуль платформи квантової безпеки RealityForge
//! UA: Містить основні конфігурації та структури даних

use serde::{Deserialize, Serialize};
use std::collections::HashMap;

/// UA: Конфігурація RealityForge
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RealityForgeConfig {
    /// UA: Кількість рівнів безпеки (1-7)
    pub security_levels: u8,
    
    /// UA: Максимальний розмір файлу для верифікації
    pub max_file_size: u64,
    
    /// UA: Підтримувані мови програмування
    pub supported_languages: Vec<String>,
    
    /// UA: Прапорець увімкнення захисту від налагодження
    pub enable_anti_debug: bool,
    
    /// UA: Прапорець увімкнення обфускації рядків
    pub enable_string_obfuscation: bool,
    
    /// UA: Прапорець увімкнення перевірки цілісності
    pub enable_integrity_check: bool,
    
    /// UA: Прапорець увімкнення захисту від аналізу
    pub enable_anti_analysis: bool,
    
    /// UA: Прапорець увімкнення просунутих методів захисту
    pub enable_advanced_protection: bool,
    
    /// UA: Прапорець увімкнення самооборони
    pub enable_self_protection: bool,
    
    /// UA: Прапорець увімкнення захисту від витоку даних
    pub enable_data_leak_protection: bool,
    
    /// UA: Прапорець увімкнення захисту від зворотного інжинірингу
    pub enable_reverse_engineering_protection: bool,
    
    /// UA: Додаткові параметри конфігурації
    pub additional_params: HashMap<String, String>,
}

impl Default for RealityForgeConfig {
    fn default() -> Self {
        Self {
            security_levels: 7,
            max_file_size: 10 * 1024 * 1024, // 10MB
            supported_languages: vec![
                "rust".to_string(),
                "javascript".to_string(),
                "typescript".to_string(),
                "python".to_string(),
                "cpp".to_string(),
                "go".to_string(),
                "java".to_string(),
                "csharp".to_string(),
                "scala".to_string(),
                "kotlin".to_string(),
                "swift".to_string(),
                "dart".to_string(),
                "php".to_string(),
                "ruby".to_string(),
                "c".to_string(),
                "assembly".to_string(),
            ],
            enable_anti_debug: true,
            enable_string_obfuscation: true,
            enable_integrity_check: true,
            enable_anti_analysis: true,
            enable_advanced_protection: true,
            enable_self_protection: true,
            enable_data_leak_protection: true,
            enable_reverse_engineering_protection: true,
            additional_params: HashMap::new(),
        }
    }
}

impl RealityForgeConfig {
    /// UA: Створення конфігурації зі змінних середовища
    pub fn from_env() -> Self {
        let mut config = Self::default();
        
        // UA: Отримання рівня безпеки зі змінної середовища
        if let Ok(security_level) = std::env::var("REALITYFORGE_SECURITY_LEVEL") {
            if let Ok(level) = security_level.parse::<u8>() {
                config.security_levels = level.clamp(1, 7);
            }
        }
        
        // UA: Отримання максимального розміру файлу зі змінної середовища
        if let Ok(max_size) = std::env::var("REALITYFORGE_MAX_FILE_SIZE") {
            if let Ok(size) = max_size.parse::<u64>() {
                config.max_file_size = size;
            }
        }
        
        // UA: Отримання прапорців безпеки зі змінних середовища
        config.enable_anti_debug = std::env::var("REALITYFORGE_ANTI_DEBUG")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
            
        config.enable_string_obfuscation = std::env::var("REALITYFORGE_STRING_OBFUSCATION")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
            
        config.enable_integrity_check = std::env::var("REALITYFORGE_INTEGRITY_CHECK")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
            
        config.enable_anti_analysis = std::env::var("REALITYFORGE_ANTI_ANALYSIS")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
            
        config.enable_advanced_protection = std::env::var("REALITYFORGE_ADVANCED_PROTECTION")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
            
        config.enable_self_protection = std::env::var("REALITYFORGE_SELF_PROTECTION")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
            
        config.enable_data_leak_protection = std::env::var("REALITYFORGE_DATA_LEAK_PROTECTION")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
            
        config.enable_reverse_engineering_protection = std::env::var("REALITYFORGE_REVERSE_ENGINEERING_PROTECTION")
            .unwrap_or_else(|_| "true".to_string())
            .parse()
            .unwrap_or(true);
        
        config
    }
    
    /// UA: Перевірка чи підтримується мова програмування
    pub fn is_language_supported(&self, language: &str) -> bool {
        self.supported_languages.iter().any(|lang| lang.eq_ignore_ascii_case(language))
    }
    
    /// UA: Отримання рівня безпеки за назвою
    pub fn get_security_level_by_name(&self, level_name: &str) -> u8 {
        match level_name.to_uppercase().as_str() {
            "BASIC" => 1,
            "STANDARD" => 2,
            "ENHANCED" => 3,
            "ADVANCED" => 4,
            "EXPERT" => 5,
            "MASTER" => 6,
            "TOTAL_SECLUSION" => 7,
            _ => 7, // UA: За замовчуванням максимальний рівень
        }
    }
    
    /// UA: Отримання назви рівня безпеки за номером
    pub fn get_security_level_name(&self, level: u8) -> &'static str {
        match level {
            1 => "BASIC",
            2 => "STANDARD",
            3 => "ENHANCED",
            4 => "ADVANCED",
            5 => "EXPERT",
            6 => "MASTER",
            7 => "TOTAL_SECLUSION",
            _ => "UNKNOWN",
        }
    }
}

/// UA: Результат перевірки конфігурації
#[derive(Debug, Clone)]
pub struct ConfigCheckResult {
    /// UA: Чи є конфігурація дійсною
    pub is_valid: bool,
    
    /// UA: Повідомлення про перевірку
    pub message: String,
    
    /// UA: Виявлені проблеми
    pub issues: Vec<String>,
}

/// UA: Статистика використання
#[derive(Debug, Clone)]
pub struct UsageStats {
    /// UA: Кількість виконаних верифікацій
    pub verification_count: u64,
    
    /// UA: Загальна кількість рядків коду
    pub total_lines_of_code: u64,
    
    /// UA: Загальна кількість одиниць складності
    pub total_complexity_units: u64,
    
    /// UA: Загальна тривалість верифікацій у наносекундах
    pub total_verification_duration_ns: u128,
    
    /// UA: Кількість виявлених проблем
    pub total_detected_issues: u64,
    
    /// UA: Середній час верифікації у наносекундах
    pub avg_verification_time_ns: u128,
}

impl Default for UsageStats {
    fn default() -> Self {
        Self {
            verification_count: 0,
            total_lines_of_code: 0,
            total_complexity_units: 0,
            total_verification_duration_ns: 0,
            total_detected_issues: 0,
            avg_verification_time_ns: 0,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_default_config() {
        // UA: Тест конфігурації за замовчуванням
        let config = RealityForgeConfig::default();
        
        assert_eq!(config.security_levels, 7);
        assert_eq!(config.max_file_size, 10 * 1024 * 1024); // 10MB
        assert!(config.enable_anti_debug);
        assert!(config.enable_string_obfuscation);
        assert!(config.is_language_supported("rust"));
        assert!(config.is_language_supported("python"));
        assert!(config.is_language_supported("javascript"));
    }

    #[test]
    fn test_security_level_names() {
        // UA: Тест назв рівнів безпеки
        let config = RealityForgeConfig::default();
        
        assert_eq!(config.get_security_level_name(1), "BASIC");
        assert_eq!(config.get_security_level_name(7), "TOTAL_SECLUSION");
        assert_eq!(config.get_security_level_by_name("BASIC"), 1);
        assert_eq!(config.get_security_level_by_name("TOTAL_SECLUSION"), 7);
    }

    #[test]
    fn test_language_support() {
        // UA: Тест підтримки мов
        let config = RealityForgeConfig::default();
        
        assert!(config.is_language_supported("rust"));
        assert!(config.is_language_supported("RUST"));
        assert!(config.is_language_supported("RuSt"));
        assert!(!config.is_language_supported("nonexistent"));
    }
}