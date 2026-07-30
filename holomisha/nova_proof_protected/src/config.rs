//! Configuration module for NOVA PROOF Protected Verification Engine
//!
//! UA: Модуль конфігурації для захищеного двигуна верифікації NOVA PROOF
//! UA: Містить налаштування безпеки та захисту

use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::Path;

/// UA: Основна конфігурація захищеного двигуна верифікації
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SecurityConfig {
    /// UA: Рівень захисту (від 1 до 7, як у системі Temper Levels)
    pub security_level: u8,
    
    /// UA: Ввімкнути захист від налагодження
    pub enable_anti_debug: bool,
    
    /// UA: Ввімкнути обфускацію рядків
    pub enable_string_obfuscation: bool,
    
    /// UA: Ввімкнути сплощення керуючого потоку
    pub enable_control_flow_flattening: bool,
    
    /// UA: Ввімкнути перевірку цілісності
    pub enable_integrity_check: bool,
    
    /// UA: Поріг загроз для автоматичного реагування
    pub threat_threshold: u32,
    
    /// UA: Список процесів для моніторингу
    pub monitored_processes: Vec<String>,
    
    /// UA: Параметри захисту від віртуальних середовищ
    pub vm_detection_enabled: bool,
    
    /// UA: Параметри захисту від пісочниць
    pub sandbox_detection_enabled: bool,
    
    /// UA: Параметри захисту від хукінгу
    pub hook_detection_enabled: bool,
}

impl Default for SecurityConfig {
    fn default() -> Self {
        // UA: Створення типової конфігурації з високим рівнем захисту
        Self {
            security_level: 7, // UA: Найвищий рівень захисту (TOTAL_SECLUSION)
            enable_anti_debug: true,
            enable_string_obfuscation: true,
            enable_control_flow_flattening: true,
            enable_integrity_check: true,
            threat_threshold: 5,
            monitored_processes: vec![
                "x64dbg.exe".to_string(),
                "x32dbg.exe".to_string(),
                "ollydbg.exe".to_string(),
                "ida.exe".to_string(),
                "ida64.exe".to_string(),
                "gdb".to_string(),
                "radare2".to_string(),
                "strace".to_string(),
                "ltrace".to_string(),
                "gdbserver".to_string(),
                "cheatengine-x86_64.exe".to_string(),
                "fiddler.exe".to_string(),
            ],
            vm_detection_enabled: true,
            sandbox_detection_enabled: true,
            hook_detection_enabled: true,
        }
    }
}

/// UA: Конфігурація верифікації
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VerificationConfig {
    /// UA: Максимальний розмір файлу для верифікації
    pub max_file_size_bytes: u64,
    
    /// UA: Підтримувані мови програмування
    pub supported_languages: Vec<String>,
    
    /// UA: Ввімкнути кешування результатів
    pub enable_caching: bool,
    
    /// UA: Максимальний час виконання верифікації (у секундах)
    pub max_verification_time_seconds: u64,
    
    /// UA: Ввімкнути паралельну обробку
    pub enable_parallel_processing: bool,
    
    /// UA: Кількість потоків для паралельної обробки
    pub parallel_threads: usize,
}

impl Default for VerificationConfig {
    fn default() -> Self {
        // UA: Створення типової конфігурації верифікації
        Self {
            max_file_size_bytes: 10 * 1024 * 1024, // 10MB
            supported_languages: vec![
                "rust".to_string(),
                "javascript".to_string(),
                "typescript".to_string(),
                "python".to_string(),
                "cpp".to_string(),
                "go".to_string(),
                "java".to_string(),
                "csharp".to_string(),
            ],
            enable_caching: true,
            max_verification_time_seconds: 300, // 5 хвилин
            enable_parallel_processing: true,
            parallel_threads: num_cpus::get(),
        }
    }
}

/// UA: Загальна конфігурація системи
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AppConfig {
    /// UA: Налаштування безпеки
    pub security: SecurityConfig,
    
    /// UA: Налаштування верифікації
    pub verification: VerificationConfig,
    
    /// UA: URL сервера для перевірки ліцензії
    pub license_server_url: String,
    
    /// UA: Типова затримка між запитами (у мілісекундах)
    pub request_delay_ms: u64,
    
    /// UA: Кількість спроб для мережевих запитів
    pub retry_attempts: u8,
    
    /// UA: Додаткові заголовки для запитів
    pub additional_headers: HashMap<String, String>,
}

impl Default for AppConfig {
    fn default() -> Self {
        // UA: Створення типової загальної конфігурації
        let mut additional_headers = HashMap::new();
        additional_headers.insert("User-Agent".to_string(), "NOVA_PROOF_CLI/1.0".to_string());
        additional_headers.insert("X-NOVA-PROOF-CLIENT".to_string(), "SECURE_VERIFIER".to_string());
        
        Self {
            security: SecurityConfig::default(),
            verification: VerificationConfig::default(),
            license_server_url: "https://license.novaproof.example.com".to_string(),
            request_delay_ms: 100,
            retry_attempts: 3,
            additional_headers,
        }
    }
}

impl AppConfig {
    /// UA: Завантаження конфігурації з файлу
    pub fn load_from_file<P: AsRef<Path>>(path: P) -> Result<Self, Box<dyn std::error::Error>> {
        // UA: Спроба зчитати конфігурацію з файлу
        let content = std::fs::read_to_string(path)?;
        let config: AppConfig = serde_json::from_str(&content)?;
        Ok(config)
    }
    
    /// UA: Збереження конфігурації у файл
    pub fn save_to_file<P: AsRef<Path>>(&self, path: P) -> Result<(), Box<dyn std::error::Error>> {
        // UA: Збереження конфігурації у файл
        let content = serde_json::to_string_pretty(self)?;
        std::fs::write(path, content)?;
        Ok(())
    }
    
    /// UA: Отримання конфігурації з налаштувань середовища
    pub fn from_env() -> Self {
        // UA: Створення конфігурації зі змінних середовища
        let mut config = AppConfig::default();
        
        if let Ok(level) = std::env::var("NOVA_SECURITY_LEVEL") {
            if let Ok(level_num) = level.parse::<u8>() {
                config.security.security_level = level_num.min(7); // UA: Максимум 7 рівень
            }
        }
        
        if let Ok(url) = std::env::var("NOVA_LICENSE_SERVER_URL") {
            config.license_server_url = url;
        }
        
        if let Ok(size_str) = std::env::var("NOVA_MAX_FILE_SIZE") {
            if let Ok(size) = size_str.parse::<u64>() {
                config.verification.max_file_size_bytes = size;
            }
        }
        
        config
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_default_config() {
        // UA: Тест типової конфігурації
        let config = AppConfig::default();
        assert_eq!(config.security.security_level, 7);
        assert!(config.security.enable_anti_debug);
        assert_eq!(config.verification.max_file_size_bytes, 10 * 1024 * 1024);
    }

    #[test]
    fn test_config_serialization() {
        // UA: Тест серіалізації конфігурації
        let config = AppConfig::default();
        let serialized = serde_json::to_string(&config).unwrap();
        let deserialized: AppConfig = serde_json::from_str(&serialized).unwrap();
        assert_eq!(config.security.security_level, deserialized.security.security_level);
    }
}