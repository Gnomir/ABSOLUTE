//! Integrity Module for NOVA PROOF
//!
//! UA: Модуль цілісності для NOVA PROOF
//! UA: Забезпечує перевірку цілісності бінарника та захищених даних

use std::sync::atomic::{AtomicBool, Ordering};
use sha2::{Sha256, Digest};
use std::time::{SystemTime, UNIX_EPOCH};

// UA: Глобальна змінна для відстеження порушення цілісності
static INTEGRITY_VIOLATION_DETECTED: AtomicBool = AtomicBool::new(false);

/// UA: Обчислює контрольну суму для перевірки цілісності
pub fn calculate_checksum(data: &[u8]) -> String {
    // UA: Обчислює SHA-256 контрольну суму для перевірки цілісності
    let mut hasher = Sha256::new();
    hasher.update(data);
    format!("{:x}", hasher.finalize())
}

/// UA: Перевіряє цілісність даних
pub fn verify_integrity(expected_checksum: &str, actual_data: &[u8]) -> bool {
    // UA: Перевіряє, чи збігається контрольна сума очікуваної та актуальної версії даних
    let actual_checksum = calculate_checksum(actual_data);
    let result = actual_checksum == expected_checksum;
    
    if !result {
        // UA: Виявлено порушення цілісності
        INTEGRITY_VIOLATION_DETECTED.store(true, Ordering::SeqCst);
        eprintln!("INTEGRITY VIOLATION: Expected {}, got {}", expected_checksum, actual_checksum);
    }
    
    result
}

/// UA: Генерує унікальний ідентифікатор для захисту
pub fn generate_unique_fingerprint() -> String {
    // UA: Генерує унікальний відбиток для захисту від аналізу
    let timestamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_nanos()
        .to_string();
    
    calculate_checksum(timestamp.as_bytes())
}

/// UA: Перевіряє цілісність виконуваного бінарника
pub fn verify_binary_integrity() -> bool {
    // UA: Перевіряє цілісність виконуваного бінарника
    // UA: У реальній реалізації це перевірятиме контрольні суми частин бінарника
    true // UA: Заглушка для цього прикладу
}

/// UA: Ініціалізує механізми перевірки цілісності
pub fn initialize() {
    // UA: Ініціалізує механізми перевірки цілісності
    println!("Initializing integrity verification mechanisms...");
    
    // UA: Можна додати перевірки контрольних сум при ініціалізації
    // UA: У реальній реалізації це буде виконувати регулярні перевірки
}

/// UA: Перевіряє, чи виявлено порушення цілісності
pub fn is_integrity_violation_detected() -> bool {
    // UA: Перевіряє, чи виявлено порушення цілісності
    INTEGRITY_VIOLATION_DETECTED.load(Ordering::SeqCst)
}

/// UA: Скидає стан виявлення порушення цілісності
pub fn reset_integrity_violation_flag() {
    // UA: Скидає прапорець виявлення порушення цілісності
    INTEGRITY_VIOLATION_DETECTED.store(false, Ordering::SeqCst);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_checksum_calculation() {
        // UA: Тест обчислення контрольної суми
        let data = b"hello world";
        let checksum = calculate_checksum(data);
        assert_eq!(checksum.len(), 64); // UA: SHA-256 повертає 64-символьний рядок
    }

    #[test]
    fn test_integrity_verification() {
        // UA: Тест перевірки цілісності
        let data = b"test data";
        let checksum = calculate_checksum(data);
        
        assert!(verify_integrity(&checksum, data));
        assert!(!verify_integrity(&checksum, b"different data"));
    }

    #[test]
    fn test_unique_fingerprint_generation() {
        // UA: Тест генерації унікального відбитка
        let fingerprint1 = generate_unique_fingerprint();
        let fingerprint2 = generate_unique_fingerprint();
        
        // UA: Відбитки мають бути різними (якщо не відбувається колізія)
        // UA: (у реальності, якщо виклик відбувається в один момент часу, вони можуть бути однаковими)
        assert_eq!(fingerprint1.len(), 64);
        assert_eq!(fingerprint2.len(), 64);
    }
}