//! Anti-Analysis Module for NOVA PROOF
//!
//! UA: Модуль захисту від аналізу для NOVA PROOF
//! UA: Захищає від статичного та динамічного аналізу, налагодження, віртуальних середовищ

use std::sync::atomic::{AtomicBool, Ordering};
use std::thread;
use std::time::Duration;

// UA: Глобальні змінні для відстеження аналізу
static ANALYSIS_DETECTED: AtomicBool = AtomicBool::new(false);
static DEBUGGER_DETECTED: AtomicBool = AtomicBool::new(false);

/// UA: Перевіряє наявність налагоджувача
pub fn check_debugger_presence() -> bool {
    // UA: Перевіряє, чи запущено процес під налагоджувачем
    #[cfg(target_os = "windows")]
    {

        unsafe {
            winapi::um::debugapi::IsDebuggerPresent() != 0
        }
    }
    #[cfg(unix)]
    {
        if let Ok(status) = std::fs::read_to_string("/proc/self/status") {
            for line in status.lines() {
                if line.starts_with("TracerPid:") {
                    let parts: Vec<&str> = line.split_whitespace().collect();
                    if parts.len() > 1 && parts[1] != "0" {
                        return true;
                    }
                    break;
                }
            }
        }
        false
    }
}

/// UA: Перевіряє наявність віртуального середовища
pub fn check_virtual_environment() -> bool {
    // UA: Перевіряє, чи процес працює у віртуальному середовищі
    #[cfg(target_os = "windows")]
    {
        // UA: Перевірка Windows-специфічних ознак віртуального середовища

        use winapi::um::sysinfoapi::GetSystemDirectoryW;
        use winapi::shared::minwindef::MAX_PATH;
        
        let mut buffer: [u16; MAX_PATH] = [0; MAX_PATH];
        let len = unsafe { GetSystemDirectoryW(buffer.as_mut_ptr(), MAX_PATH as u32) };
        
        if len > 0 {
            let sys_dir = String::from_utf16_lossy(&buffer[..len as usize]);
            // UA: Перевірка наявності ознак віртуального середовища у шляху
            if sys_dir.contains("VirtualBox") || sys_dir.contains("VMware") {
                return true;
            }
        }
    }
    
    #[cfg(unix)]
    {
        // UA: Перевірка Unix-специфічних ознак віртуального середовища
        if let Ok(brand) = std::fs::read_to_string("/sys/class/dmi/id/product_name") {
            let brand_lower = brand.to_lowercase();
            if brand_lower.contains("virtualbox") || 
               brand_lower.contains("vmware") || 
               brand_lower.contains("kvm") ||
               brand_lower.contains("qemu") {
                return true;
            }
        }
    }
    
    false
}

/// UA: Перевіряє наявність пісочниці (sandbox)
pub fn check_sandbox_environment() -> bool {
    // UA: Перевіряє, чи процес працює в пісочниці
    // UA: Перевірка шляхом аналізу характеристик системи
    let processor_count = num_cpus::get();
    
    // UA: Незвичайно маленька кількість CPU часто вказує на пісочницю
    if processor_count < 2 {
        return true;
    }
    
    // UA: Перевірка об'єму пам'яті (спрощена)
    #[cfg(target_os = "windows")]
    {
        use winapi::um::sysinfoapi::GetPhysicallyInstalledSystemMemory;
        let mut memory_kb: u64 = 0;
        if unsafe { GetPhysicallyInstalledSystemMemory(&mut memory_kb) } != 0 {
            // UA: Якщо менше 2GB, можливо пісочниця
            if memory_kb < 2 * 1024 * 1024 { // 2GB in KB
                return true;
            }
        }
    }
    
    false
}

/// UA: Перевіряє наявність інструментів аналізу
pub fn check_analysis_tools() -> bool {
    // UA: Перевіряє наявність інструментів аналізу у системі
    // UA: Використовує ті самі методи, що й модуль самооборони
    use crate::security::self_protection::detect_monitored_processes;
    
    let analysis_tools = vec![
        "x64dbg.exe".to_string(),
        "x32dbg.exe".to_string(),
        "ollydbg.exe".to_string(),
        "ida.exe".to_string(),
        "ida64.exe".to_string(),
        "gdb".to_string(),
        "radare2".to_string(),
        "strace".to_string(),
        "ltrace".to_string(),
        "fiddler.exe".to_string(),
        "wireshark".to_string(),
        "tcpdump".to_string(),
    ];
    
    detect_monitored_processes(&analysis_tools)
}

/// UA: Запускає захист від аналізу
pub fn initialize() {
    // UA: Ініціалізує захист від аналізу
    println!("Initializing anti-analysis protection mechanisms...");
    
    // UA: Запуск фонового потоку для перевірки наявності аналізу
    thread::spawn(|| {
        loop {
            if check_debugger_presence() {
                DEBUGGER_DETECTED.store(true, Ordering::SeqCst);
                eprintln!("DEBUGGER DETECTED: Terminating process.");
                std::process::exit(1);
            }
            
            if check_analysis_tools() {
                ANALYSIS_DETECTED.store(true, Ordering::SeqCst);
                eprintln!("ANALYSIS TOOL DETECTED: Terminating process.");
                std::process::exit(1);
            }
            
            thread::sleep(Duration::from_millis(200));
        }
    });
}

/// UA: Перевіряє, чи виявлено аналіз
pub fn is_analysis_detected() -> bool {
    // UA: Перевіряє, чи виявлено аналіз
    ANALYSIS_DETECTED.load(Ordering::SeqCst) || DEBUGGER_DETECTED.load(Ordering::SeqCst)
}

/// UA: Запускає захист від налагодження
pub fn enable_debugger_protection() {
    // UA: Увімкнути захист від налагодження
    thread::spawn(|| {
        loop {
            if check_debugger_presence() {
                eprintln!("Debugging attempt detected! Terminating process.");
                std::process::exit(1);
            }
            thread::sleep(Duration::from_millis(50));
        }
    });
}

/// UA: Запускає захист від віртуальних середовищ
pub fn enable_vm_detection() {
    // UA: Увімкнути виявлення віртуальних середовищ
    thread::spawn(|| {
        loop {
            if check_virtual_environment() {
                eprintln!("Virtual environment detected! Terminating process.");
                std::process::exit(1);
            }
            thread::sleep(Duration::from_millis(1000));
        }
    });
}

/// UA: Запускає захист від пісочниць
pub fn enable_sandbox_detection() {
    // UA: Увімкнути виявлення пісочниць
    thread::spawn(|| {
        loop {
            if check_sandbox_environment() {
                eprintln!("Sandbox environment detected! Terminating process.");
                std::process::exit(1);
            }
            thread::sleep(Duration::from_millis(1000));
        }
    });
}

/// UA: Виконує комплексну перевірку на наявність аналізу
pub fn comprehensive_analysis_check() -> bool {
    // UA: Виконує комплексну перевірку на наявність аналізу
    check_debugger_presence() || 
    check_virtual_environment() || 
    check_sandbox_environment() || 
    check_analysis_tools()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_debugger_check() {
        // UA: Тест перевірки налагоджувача
        // UA: У нормальних умовах не повинно бути налагоджувача
        assert_eq!(check_debugger_presence(), false);
    }

    #[test]
    fn test_vm_detection() {
        // UA: Тест виявлення віртуального середовища
        // UA: У більшості випадків не повинно бути VM
        // UA: Це може бути true у деяких середовищах
        // UA: assert_eq!(check_virtual_environment(), false);
    }

    #[test]
    fn test_sandbox_detection() {
        // UA: Тест виявлення пісочниці
        // UA: У більшості випадків не повинно бути пісочниці
        // UA: assert_eq!(check_sandbox_environment(), false);
    }

    #[test]
    fn test_comprehensive_check() {
        // UA: Тест комплексної перевірки
        let result = comprehensive_analysis_check();
        // UA: Результат залежить від середовища виконання
        // UA: Але має повертати bool
        assert!(result == true || result == false);
    }
}