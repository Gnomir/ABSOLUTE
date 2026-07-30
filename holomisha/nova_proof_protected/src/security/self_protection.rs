//! Self-Protection Module for NOVA PROOF
//!
//! UA: Модуль автоматичної самооборони для NOVA PROOF
//! UA: Виявляє та запобігає потенційно шкідливим діям, які можуть призвести до витоку даних/коду

use std::sync::atomic::{AtomicBool, Ordering};
use std::thread;
use std::time::Duration;
use std::collections::HashSet;

// UA: Глобальні змінні для відстеження загроз
static THREAT_DETECTED: AtomicBool = AtomicBool::new(false);
static PROTECTION_ACTIVE: AtomicBool = AtomicBool::new(false);

/// UA: Структура системи автоматичного захисту
pub struct SelfProtectionSystem {
    /// UA: Встановлює, чи система активно здійснює моніторинг
    is_monitoring: bool,
    
    /// UA: Поріг для виявлення підозрілої активності
    threat_threshold: u32,
    
    /// UA: Лічильник виявлених загроз
    threat_count: u32,
    
    /// UA: Список процесів, які підлягають моніторингу
    monitored_processes: Vec<String>,
    
    /// UA: Список підозрілих IP-адрес для мережевого моніторингу
    monitored_ips: HashSet<String>,
}

impl SelfProtectionSystem {
    /// UA: Створення нового екземпляра системи автоматичного захисту
    pub fn new(threat_threshold: u32) -> Self {
        // UA: Створює новий екземпляр системи автоматичного захисту
        Self {
            is_monitoring: false,
            threat_threshold,
            threat_count: 0,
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
                "wireshark".to_string(),
                "tcpdump".to_string(),
                "processhacker".to_string(),
                "sysinternals".to_string(),
            ],
            monitored_ips: HashSet::new(),
        }
    }

    /// UA: Починає процес моніторингу
    pub fn start_monitoring(&mut self) {
        // UA: Починає процес моніторингу
        self.is_monitoring = true;
        PROTECTION_ACTIVE.store(true, Ordering::SeqCst);
        println!("Self-protection system initialized and monitoring started.");
        
        // UA: Додавання IP-адрес до моніторингу
        self.monitored_ips.insert("127.0.0.1".to_string());
        self.monitored_ips.insert("0.0.0.0".to_string());
        
        // UA: Запуск фонового потоку для безперервного моніторингу
        let monitoring_handle = thread::spawn({
            let monitored_processes = self.monitored_processes.clone();
            move || {
                monitoring_loop(monitored_processes);
            }
        });
        
        // UA: Відокремлення потоку для роботи у фоновому режимі
        std::mem::drop(monitoring_handle);
    }

    /// UA: Додає процес до списку моніторингу
    pub fn add_monitored_process(&mut self, process_name: String) {
        // UA: Додає процес до списку моніторингу
        self.monitored_processes.push(process_name);
    }

    /// UA: Виконує один цикл перевірки безпеки
    pub fn perform_single_check(&mut self) -> bool {
        // UA: Виконує один цикл перевірки безпеки
        perform_security_checks();
        !THREAT_DETECTED.load(Ordering::SeqCst)
    }

    /// UA: Отримує поточний рівень загрози
    pub fn get_threat_level(&self) -> u32 {
        // UA: Отримує поточний рівень загрози
        self.threat_count
    }
}

/// UA: Головний цикл моніторингу, який працює безперервно
fn monitoring_loop(monitored_processes: Vec<String>) {
    // UA: Головний цикл моніторингу, що працює безперервно
    loop {
        if !PROTECTION_ACTIVE.load(Ordering::SeqCst) {
            break;
        }
        
        // UA: Виконання різних перевірок безпеки
        perform_security_checks();
        
        // UA: Перевірка наявності підозрілих процесів
        if detect_monitored_processes(&monitored_processes) {
            increment_threat_level();
        }
        
        thread::sleep(Duration::from_millis(500)); // UA: Перевірка кожні 500 мс
    }
}

/// UA: Виконує різні перевірки безпеки для виявлення загроз
fn perform_security_checks() {
    // UA: Виконує різні перевірки безпеки для виявлення загроз
    if detect_debugger() {
        println!("Warning: Debugger detected!");
        increment_threat_level();
    }
    
    if detect_memory_dump_attempt() {
        println!("Warning: Memory dump attempt detected!");
        increment_threat_level();
    }
    
    if detect_reverse_engineering_tools() {
        println!("Warning: Reverse engineering tools detected!");
        increment_threat_level();
    }
    
    if detect_vm_environment() {
        println!("Warning: Virtual machine environment detected!");
        increment_threat_level();
    }
    
    if detect_hooking_tools() {
        println!("Warning: Hooking/patching tools detected!");
        increment_threat_level();
    }
    
    if check_integrity_violations() {
        println!("Warning: Integrity violation detected!");
        increment_threat_level();
    }
}

/// UA: Виявляє, чи процес знаходиться під налагодженням
fn detect_debugger() -> bool {
    // UA: Виявляє, чи процес знаходиться під налагодженням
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

/// UA: Виявляє спроби вивантаження пам'яті
fn detect_memory_dump_attempt() -> bool {
    // UA: Виявляє спроби вивантаження пам'яті
    // UA: У реалізації тут буде перевірка на наявність процесів, що здійснюють дамп пам'яті
    false // UA: Заглушка для цього прикладу
}

/// UA: Виявляє, чи запущені інструменти для зворотного інжинірингу
fn detect_reverse_engineering_tools() -> bool {
    // UA: Виявляє, чи запущені інструменти для зворотного інжинірингу
    // UA: Це спрощена перевірка - реальна реалізація скануватиме наявність відомих інструментів
    false
}

/// UA: Виявляє, чи працює у віртуальному середовищі
fn detect_vm_environment() -> bool {
    // UA: Виявляє, чи працює у віртуальному середовищі
    // UA: Спрощена перевірка - реальна реалізація використовуватиме кілька методів
    false
}

/// UA: Виявляє, чи активні інструменти хукінгу/патчінгу
fn detect_hooking_tools() -> bool {
    // UA: Виявляє, чи активні інструменти хукінгу/патчінгу
    // UA: Спрощена перевірка - реальна реалізація перевірятиме API хуки
    false
}

/// UA: Перевіряє порушення цілісності бінарника
fn check_integrity_violations() -> bool {
    // UA: Перевіряє порушення цілісності бінарника
    // UA: Спрощена перевірка - реальна реалізація обчислюватиме контрольні суми
    false
}

/// UA: Виявляє наявність моніторингових процесів
pub fn detect_monitored_processes(monitored_processes: &[String]) -> bool {
    // UA: Виявляє наявність моніторингових процесів
    #[cfg(unix)]
    {
        use std::fs;
        use std::path::Path;
        
        if let Ok(entries) = fs::read_dir("/proc") {
            for entry in entries.flatten() {
                if let Ok(cmdline) = fs::read_to_string(entry.path().join("cmdline")) {
                    for process in monitored_processes {
                        if cmdline.contains(process) {
                            return true;
                        }
                    }
                }
            }
        }
    }
    
    #[cfg(windows)]
    {
        use winapi::um::tlhelp32::{
            CreateToolhelp32Snapshot, Process32First, Process32Next, PROCESSENTRY32,
            TH32CS_SNAPPROCESS,
        };
        use winapi::shared::minwindef::DWORD;
        
        unsafe {
            let snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
            if snapshot.is_null() {
                return false;
            }
            
            let mut entry: PROCESSENTRY32 = std::mem::zeroed();
            entry.dwSize = std::mem::size_of::<PROCESSENTRY32>() as DWORD;
            
            if Process32First(snapshot, &mut entry) != 0 {
                loop {
                    // Convert i8 array to string properly for Windows process names
                    let process_name = entry.szExeFile.iter()
                        .map(|&c| c as u8 as char)
                        .take_while(|&c| c != '\0')
                        .collect::<String>()
                        .to_lowercase();
                    
                    for process in monitored_processes {
                        if process_name.contains(&process.to_lowercase()) {
                            return true;
                        }
                    }
                    
                    if Process32Next(snapshot, &mut entry) == 0 {
                        break;
                    }
                }
            }
        }
    }
    
    false
}

/// UA: Збільшує рівень загрози та перевіряє, чи досягнуто порогу
fn increment_threat_level() {
    // UA: Збільшує рівень загрози та перевіряє, чи досягнуто порогу
    use std::sync::atomic::AtomicU32;
    static THREAT_COUNT: AtomicU32 = AtomicU32::new(0);
    
    let current_count = THREAT_COUNT.fetch_add(1, Ordering::SeqCst) + 1;
    
    if current_count >= 5 { // UA: Використовуємо фіксований поріг 5 для цього прикладу
        THREAT_DETECTED.store(true, Ordering::SeqCst);
    }
}

/// UA: Запускає захист від налагодження
pub fn initialize() {
    // UA: Ініціалізує механізм захисту
    println!("Initializing self-protection mechanisms...");
    
    // UA: Запуск захисту від налагодження в окремому потоці
    thread::spawn(|| {
        loop {
            if detect_debugger() {
                eprintln!("Debugger detected! Terminating process.");
                std::process::exit(1);
            }
            thread::sleep(Duration::from_millis(100));
        }
    });
}

/// UA: Перевіряє, чи виявлено загрозу
pub fn is_threat_detected() -> bool {
    // UA: Перевіряє, чи виявлено загрозу
    THREAT_DETECTED.load(Ordering::SeqCst)
}

/// UA: Активує захист системи
pub fn activate_protection() {
    // UA: Активує захист системи
    PROTECTION_ACTIVE.store(true, Ordering::SeqCst);
}

/// UA: Деактивує захист системи
pub fn deactivate_protection() {
    // UA: Деактивує захист системи
    PROTECTION_ACTIVE.store(false, Ordering::SeqCst);
}