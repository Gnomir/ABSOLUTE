// Build script for NOVA PROOF Protected Binary
//
// UA: Сценарій збірки для захищеного бінарника NOVA PROOF
// UA: Інтегрує захист від зворотного інжинірингу та аналізу

use std::env;
use std::fs;
use std::path::Path;

fn main() {
    // UA: Визначення цільової платформи
    let target = env::var("TARGET").expect("TARGET environment variable not set");
    println!("cargo:rerun-if-env-changed=TARGET");
    
    // UA: Налаштування флагів компіляції для захисту
    if target.contains("windows") {
        // UA: Налаштування для Windows
        println!("cargo:rustc-link-arg=/NXCOMPAT");  // UA: Вмикає DEP (Data Execution Prevention)
        println!("cargo:rustc-link-arg=/DYNAMICBASE");  // UA: Вмикає ASLR (Address Space Layout Randomization)
    } else if target.contains("linux") || target.contains("android") {
        // UA: Налаштування для Linux
        println!("cargo:rustc-link-arg=-Wl,-z,noexecstack");  // UA: Забороняє виконання стеку
        println!("cargo:rustc-link-arg=-Wl,-z,relro,-z,now");  // UA: Робить RELRO (Relocation Read-Only)
    } else if target.contains("apple") || target.contains("darwin") {
        // UA: Налаштування для macOS
        println!("cargo:rustc-link-arg=-Wl,-bind_at_load");  // UA: Прив'язує бібліотеки під час завантаження
    }
    
    // UA: Встановлення змінних для використання в коді
    println!("cargo:rustc-env=BUILD_TARGET={}", target);
    println!("cargo:rustc-env=BUILD_TIMESTAMP={}", chrono::Utc::now().to_rfc3339());
    
    // UA: Генерація унікального ідентифікатора збірки для захисту
    let build_id = uuid::Uuid::new_v4().to_string();
    println!("cargo:rustc-env=BUILD_ID={}", build_id);
    
    // UA: Запис інформації про збірку до файлу
    let out_dir = env::var("OUT_DIR").unwrap();
    let dest_path = Path::new(&out_dir).join("build_info.rs");
    fs::write(
        &dest_path,
        format!(
            r#"// Build information for NOVA PROOF binary
//
// UA: Інформація про збірку для бінарника NOVA PROOF

pub const BUILD_TARGET: &str = "{}";
pub const BUILD_TIMESTAMP: &str = "{}";
pub const BUILD_ID: &str = "{}";
"#,
            target, chrono::Utc::now().to_rfc3339(), build_id
        ),
    ).unwrap();
    
    // UA: Вказуємо Cargo перебудувати при зміні цього файлу
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=llvm-obfuscator-config.toml");
    
    // UA: Додаткові флаги для захисту від аналізу
    if cfg!(target_os = "linux") {
        // UA: Для Linux додаємо додаткові флаги захисту
        println!("cargo:rustc-cdylib-flag=-Wl,-z,separate-code");  // UA: Розділяє сегменти коду
    }
}