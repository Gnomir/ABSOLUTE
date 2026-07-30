//! Dynamic Configuration Management for NOVA PROOF
//!
//! UA: Динамічне керування конфігурацією для NOVA PROOF
//! UA: Дозволяє адаптивно змінювати параметри безпеки під час виконання

use std::sync::{Arc, RwLock};
use std::collections::HashMap;
use serde::{Deserialize, Serialize};
use std::time::{SystemTime, UNIX_EPOCH};

/// UA: Типи параметрів конфігурації
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub enum ConfigValueType {
    Boolean(bool),
    Integer(i64),
    Float(f64),
    String(String),
    Array(Vec<ConfigValueType>),
}

/// UA: Запис зміни конфігурації
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConfigChangeRecord {
    /// UA: Час зміни
    pub timestamp: u64,
    
    /// UA: Назва параметра
    pub param_name: String,
    
    /// UA: Старе значення
    pub old_value: Option<ConfigValueType>,
    
    /// UA: Нове значення
    pub new_value: Option<ConfigValueType>,
    
    /// UA: Причина зміни
    pub reason: String,
}

/// UA: Менеджер динамічної конфігурації
pub struct ConfigManager {
    /// UA: Поточна конфігурація
    config: Arc<RwLock<HashMap<String, ConfigValueType>>>,
    
    /// UA: Історія змін
    change_history: Arc<RwLock<Vec<ConfigChangeRecord>>>,
    
    /// UA: Аудит змін
    audit_callback: Option<Arc<dyn Fn(&ConfigChangeRecord) + Send + Sync>>,
}

impl ConfigManager {
    /// UA: Створює новий менеджер конфігурації
    pub fn new() -> Self {
        let mut initial_config = HashMap::new();
        
        // UA: Ініціалізація базової конфігурації
        initial_config.insert("security_level".to_string(), ConfigValueType::Integer(7));
        initial_config.insert("anti_debug_enabled".to_string(), ConfigValueType::Boolean(true));
        initial_config.insert("integrity_check_interval_ms".to_string(), ConfigValueType::Integer(1000));
        initial_config.insert("max_allowed_processes".to_string(), ConfigValueType::Integer(10));
        initial_config.insert("string_obfuscation_enabled".to_string(), ConfigValueType::Boolean(true));
        initial_config.insert("hmac_verification_enabled".to_string(), ConfigValueType::Boolean(true));
        initial_config.insert("advanced_integrity_checks".to_string(), ConfigValueType::Boolean(true));
        initial_config.insert("performance_monitoring_enabled".to_string(), ConfigValueType::Boolean(true));
        initial_config.insert("audit_logging_enabled".to_string(), ConfigValueType::Boolean(true));
        initial_config.insert("threat_detection_sensitivity".to_string(), ConfigValueType::Float(0.85));
        
        Self {
            config: Arc::new(RwLock::new(initial_config)),
            change_history: Arc::new(RwLock::new(Vec::new())),
            audit_callback: None,
        }
    }
    
    /// UA: Встановлює функцію зворотного виклику для аудиту
    pub fn set_audit_callback<F>(&mut self, callback: F)
    where
        F: Fn(&ConfigChangeRecord) + Send + Sync + 'static,
    {
        self.audit_callback = Some(Arc::new(callback));
    }
    
    /// UA: Отримує значення параметра
    pub fn get_value(&self, key: &str) -> Option<ConfigValueType> {
        let config = self.config.read().unwrap();
        config.get(key).cloned()
    }
    
    /// UA: Встановлює значення параметра
    pub fn set_value(&self, key: String, value: ConfigValueType, reason: String) -> Result<bool, String> {
        let mut config = self.config.write().unwrap();
        
        // UA: Зберігаємо старе значення
        let old_value = config.get(&key).cloned();
        
        // UA: Оновлюємо значення
        config.insert(key.clone(), value.clone());
        
        // UA: Створюємо запис зміни
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_secs();
        
        let change_record = ConfigChangeRecord {
            timestamp,
            param_name: key.clone(),
            old_value,
            new_value: Some(value),
            reason,
        };
        
        // UA: Додаємо до історії
        self.change_history.write().unwrap().push(change_record.clone());
        
        // UA: Викликаємо функцію аудиту якщо вона встановлена
        if let Some(ref callback) = self.audit_callback {
            callback(&change_record);
        }
        
        Ok(true)
    }
    
    /// UA: Перевіряє, чи параметр існує
    pub fn has_parameter(&self, key: &str) -> bool {
        let config = self.config.read().unwrap();
        config.contains_key(key)
    }
    
    /// UA: Отримує всі параметри
    pub fn get_all_parameters(&self) -> HashMap<String, ConfigValueType> {
        let config = self.config.read().unwrap();
        config.clone()
    }
    
    /// UA: Отримує історію змін
    pub fn get_change_history(&self) -> Vec<ConfigChangeRecord> {
        let history = self.change_history.read().unwrap();
        history.clone()
    }
    
    /// UA: Скидає параметр до значення за замовчуванням
    pub fn reset_to_default(&self, key: &str) -> Result<bool, String> {
        match key {
            "security_level" => self.set_value(key.to_string(), ConfigValueType::Integer(7), "Reset to default".to_string()),
            "anti_debug_enabled" => self.set_value(key.to_string(), ConfigValueType::Boolean(true), "Reset to default".to_string()),
            "integrity_check_interval_ms" => self.set_value(key.to_string(), ConfigValueType::Integer(1000), "Reset to default".to_string()),
            "max_allowed_processes" => self.set_value(key.to_string(), ConfigValueType::Integer(10), "Reset to default".to_string()),
            "string_obfuscation_enabled" => self.set_value(key.to_string(), ConfigValueType::Boolean(true), "Reset to default".to_string()),
            "hmac_verification_enabled" => self.set_value(key.to_string(), ConfigValueType::Boolean(true), "Reset to default".to_string()),
            "advanced_integrity_checks" => self.set_value(key.to_string(), ConfigValueType::Boolean(true), "Reset to default".to_string()),
            "performance_monitoring_enabled" => self.set_value(key.to_string(), ConfigValueType::Boolean(true), "Reset to default".to_string()),
            "audit_logging_enabled" => self.set_value(key.to_string(), ConfigValueType::Boolean(true), "Reset to default".to_string()),
            "threat_detection_sensitivity" => self.set_value(key.to_string(), ConfigValueType::Float(0.85), "Reset to default".to_string()),
            _ => Err("Unknown parameter".to_string()),
        }
    }
    
    /// UA: Застосовує набір параметрів
    pub fn apply_config_batch(&self, params: HashMap<String, ConfigValueType>, reason: String) -> Result<usize, String> {
        let mut changes_count = 0;
        
        for (key, value) in params {
            match self.set_value(key, value, reason.clone()) {
                Ok(_) => changes_count += 1,
                Err(e) => return Err(e),
            }
        }
        
        Ok(changes_count)
    }
    
    /// UA: Отримує значення як булеве
    pub fn get_bool(&self, key: &str) -> Option<bool> {
        match self.get_value(key) {
            Some(ConfigValueType::Boolean(v)) => Some(v),
            _ => None,
        }
    }
    
    /// UA: Отримує значення як ціле число
    pub fn get_int(&self, key: &str) -> Option<i64> {
        match self.get_value(key) {
            Some(ConfigValueType::Integer(v)) => Some(v),
            _ => None,
        }
    }
    
    /// UA: Отримує значення як число з плаваючою комою
    pub fn get_float(&self, key: &str) -> Option<f64> {
        match self.get_value(key) {
            Some(ConfigValueType::Float(v)) => Some(v),
            _ => None,
        }
    }
    
    /// UA: Отримує значення як рядок
    pub fn get_string(&self, key: &str) -> Option<String> {
        match self.get_value(key) {
            Some(ConfigValueType::String(v)) => Some(v),
            _ => None,
        }
    }
}

impl Default for ConfigManager {
    fn default() -> Self {
        Self::new()
    }
}

/// UA: Глобальний менеджер конфігурації
static mut CONFIG_MANAGER_INSTANCE: Option<ConfigManager> = None;
static CONFIG_MANAGER_INIT: std::sync::Once = std::sync::Once::new();

impl ConfigManager {
    /// UA: Отримує глобальний екземпляр менеджера конфігурації
    pub fn global_instance() -> &'static ConfigManager {
        unsafe {
            CONFIG_MANAGER_INIT.call_once(|| {
                CONFIG_MANAGER_INSTANCE = Some(ConfigManager::new());
            });
            CONFIG_MANAGER_INSTANCE.as_ref().unwrap()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_config_manager_creation() {
        let manager = ConfigManager::new();
        
        assert!(manager.has_parameter("security_level"));
        assert!(manager.has_parameter("anti_debug_enabled"));
        assert!(manager.has_parameter("integrity_check_interval_ms"));
    }

    #[test]
    fn test_set_and_get_value() {
        let manager = ConfigManager::new();
        
        let result = manager.set_value(
            "test_param".to_string(),
            ConfigValueType::Integer(42),
            "Test change".to_string()
        );
        assert!(result.is_ok());
        
        let value = manager.get_int("test_param");
        assert_eq!(value, Some(42));
    }

    #[test]
    fn test_config_change_history() {
        let manager = ConfigManager::new();
        
        manager.set_value(
            "history_test".to_string(),
            ConfigValueType::Boolean(true),
            "History test".to_string()
        ).unwrap();
        
        let history = manager.get_change_history();
        assert_eq!(history.len(), 1);
        assert_eq!(history[0].param_name, "history_test");
        assert_eq!(history[0].reason, "History test");
    }

    #[test]
    fn test_reset_to_default() {
        let manager = ConfigManager::new();
        
        manager.set_value(
            "security_level".to_string(),
            ConfigValueType::Integer(10),
            "Custom value".to_string()
        ).unwrap();
        
        assert_eq!(manager.get_int("security_level"), Some(10));
        
        manager.reset_to_default("security_level").unwrap();
        
        assert_eq!(manager.get_int("security_level"), Some(7));
    }

    #[test]
    fn test_batch_config_application() {
        let manager = ConfigManager::new();
        
        let mut params = HashMap::new();
        params.insert("batch_test_1".to_string(), ConfigValueType::Integer(1));
        params.insert("batch_test_2".to_string(), ConfigValueType::Boolean(true));
        
        let result = manager.apply_config_batch(params, "Batch test".to_string());
        assert!(result.is_ok());
        assert_eq!(result.unwrap(), 2);
        
        assert_eq!(manager.get_int("batch_test_1"), Some(1));
        assert_eq!(manager.get_bool("batch_test_2"), Some(true));
    }

    #[test]
    fn test_different_value_types() {
        let manager = ConfigManager::new();
        
        // UA: Тестування різних типів значень
        manager.set_value(
            "bool_test".to_string(),
            ConfigValueType::Boolean(true),
            "Bool test".to_string()
        ).unwrap();
        
        manager.set_value(
            "int_test".to_string(),
            ConfigValueType::Integer(123),
            "Int test".to_string()
        ).unwrap();
        
        manager.set_value(
            "float_test".to_string(),
            ConfigValueType::Float(3.14),
            "Float test".to_string()
        ).unwrap();
        
        manager.set_value(
            "string_test".to_string(),
            ConfigValueType::String("test".to_string()),
            "String test".to_string()
        ).unwrap();
        
        assert_eq!(manager.get_bool("bool_test"), Some(true));
        assert_eq!(manager.get_int("int_test"), Some(123));
        assert_eq!(manager.get_float("float_test"), Some(3.14));
        assert_eq!(manager.get_string("string_test"), Some("test".to_string()));
    }
}