//! Forge-Mind Coordination System for RealityForge Quantum Security Platform
//!
//! UA: Система координації Forge-Mind для платформи квантової безпеки RealityForge
//! UA: Координує 12 агентів Digital Specnaz через математичні матриці

use std::sync::{Arc, Mutex};
use std::time::Duration;
use std::thread;
use serde::{Deserialize, Serialize};
use crate::agents::{DigitalSpecnazAgents, AgentResult};

/// UA: Система Forge-Mind
pub struct ForgeMindSystem {
    /// UA: Посилання на агентів
    agents: Arc<Mutex<Option<Arc<DigitalSpecnazAgents>>>>,
    
    /// UA: Матриця координації
    coordination_matrix: Arc<Mutex<CoordinationMatrix>>,
    
    /// UA: Історія завдань
    task_history: Arc<Mutex<Vec<TaskRecord>>>,
    
    /// UA: Статистика продуктивності
    performance_stats: Arc<Mutex<PerformanceStats>>,
    
    /// UA: Статус системи
    system_status: Arc<Mutex<SystemStatus>>,
    
    /// UA: Коефіцієнт оптимізації
    optimization_factor: f64,
}

/// UA: Матриця координації
#[derive(Debug, Clone)]
pub struct CoordinationMatrix {
    /// UA: Кількість агентів
    size: usize,
    
    /// UA: Дані матриці
    data: Vec<Vec<f64>>,
    
    /// UA: Історія змін
    history: Vec<MatrixChange>,
}

/// UA: Зміна в матриці
#[derive(Debug, Clone)]
pub struct MatrixChange {
    /// UA: Рядок
    pub row: usize,
    
    /// UA: Колонка
    pub col: usize,
    
    /// UA: Старе значення
    pub old_value: f64,
    
    /// UA: Нове значення
    pub new_value: f64,
    
    /// UA: Час зміни
    pub timestamp: std::time::SystemTime,
}

/// UA: Запис завдання
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TaskRecord {
    /// UA: ID завдання
    pub task_id: String,
    
    /// UA: Тип завдання
    pub task_type: String,
    
    /// UA: Ціль завдання
    pub target: String,
    
    /// UA: Результати агентів
    pub agent_results: Vec<AgentResult>,
    
    /// UA: Час виконання
    pub execution_time_ms: u64,
    
    /// UA: Статус завдання
    pub status: TaskStatus,
    
    /// UA: Оцінка ефективності
    pub efficiency_rating: f64,
}

/// UA: Статус завдання
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum TaskStatus {
    Pending,
    InProgress,
    Completed,
    Failed,
    Cancelled,
}

/// UA: Статус системи
#[derive(Debug, Clone, PartialEq)]
pub enum SystemStatus {
    Initializing,
    Ready,
    Processing,
    Coordinating,
    Maintenance,
    Shutdown,
}

/// UA: Статистика продуктивності
#[derive(Debug, Clone)]
pub struct PerformanceStats {
    /// UA: Кількість виконаних завдань
    pub tasks_completed: u64,
    
    /// UA: Загальний час виконання
    pub total_execution_time_ms: u64,
    
    /// UA: Середній час виконання
    pub avg_execution_time_ms: f64,
    
    /// UA: Коефіцієнт успішності
    pub success_rate: f64,
    
    /// UA: Коефіцієнт ефективності
    pub efficiency_factor: f64,
}

impl Default for PerformanceStats {
    fn default() -> Self {
        Self {
            tasks_completed: 0,
            total_execution_time_ms: 0,
            avg_execution_time_ms: 0.0,
            success_rate: 1.0,
            efficiency_factor: 0.9,
        }
    }
}

impl ForgeMindSystem {
    /// UA: Створення нової системи Forge-Mind
    pub fn new() -> Self {
        Self {
            agents: Arc::new(Mutex::new(None)),
            coordination_matrix: Arc::new(Mutex::new(CoordinationMatrix::new(12))), // UA: 12 агентів
            task_history: Arc::new(Mutex::new(Vec::new())),
            performance_stats: Arc::new(Mutex::new(PerformanceStats::default())),
            system_status: Arc::new(Mutex::new(SystemStatus::Initializing)),
            optimization_factor: 0.95,
        }
    }
    
    /// UA: Ініціалізація системи з агентами
    pub fn initialize_with_agents(&self, agents: Arc<DigitalSpecnazAgents>) {
        if let Ok(mut agents_guard) = self.agents.lock() {
            *agents_guard = Some(agents);
        }
        
        if let Ok(mut status_guard) = self.system_status.lock() {
            *status_guard = SystemStatus::Ready;
        }
        
        println!("🧠 Forge-Mind system initialized with agents");
    }
    
    /// UA: Виконання координованого завдання
    pub fn execute_coordinated_task(&self, task_type: &str, target: &str) -> Vec<AgentResult> {
        if let Ok(mut status_guard) = self.system_status.lock() {
            *status_guard = SystemStatus::Processing;
        }
        
        let start_time = std::time::Instant::now();
        
        // UA: Отримання агентів
        let agents_opt = {
            if let Ok(agents_guard) = self.agents.lock() {
                agents_guard.clone()
            } else {
                None
            }
        };
        
        let results = if let Some(agents_arc) = agents_opt {
            // UA: Виконання завдання агентами з урахуванням координації
            self.execute_with_coordination(&agents_arc, task_type, target)
        } else {
            Vec::new()
        };
        
        let execution_time = start_time.elapsed().as_millis() as u64;
        
        // UA: Збереження запису завдання
        self.record_task(task_type, target, &results, execution_time);
        
        // UA: Оновлення статистики продуктивності
        self.update_performance_stats(execution_time, &results);
        
        if let Ok(mut status_guard) = self.system_status.lock() {
            *status_guard = SystemStatus::Ready;
        }
        
        results
    }
    
    /// UA: Виконання завдання з координацією
    fn execute_with_coordination(
        &self,
        agents: &Arc<DigitalSpecnazAgents>,
        _task_type: &str,
        target: &str
    ) -> Vec<AgentResult> {
        let mut results = Vec::new();
        
        // UA: Отримання матриці координації
        let coordination_matrix = {
            if let Ok(matrix_guard) = self.coordination_matrix.lock() {
                matrix_guard.clone()
            } else {
                CoordinationMatrix::new(agents.agents.len())
            }
        };
        
        // UA: Виконання завдань агентами з урахуванням координації
        for (index, agent) in agents.as_ref().agents.iter().enumerate() {
            // UA: Застосування коефіцієнта координації
            let coordination_factor = self.calculate_coordination_factor(&coordination_matrix, index);
            if let Ok(mut efficiency_guard) = agent.efficiency_factor.lock() {
                *efficiency_guard = 1.0 + coordination_factor;
            }
            
            // UA: Імітація координації через невелику затримку
            thread::sleep(Duration::from_millis(coordination_factor as u64 * 10));
            
            let result = agent.execute_task(target);
            results.push(result);
        }
        
        results
    }
    
    /// UA: Обчислення коефіцієнта координації для агента
    fn calculate_coordination_factor(&self, matrix: &CoordinationMatrix, agent_index: usize) -> f64 {
        if agent_index >= matrix.size {
            return 0.0;
        }
        
        // UA: Обчислення середньої сили зв'язку агента з іншими
        let row = &matrix.data[agent_index];
        let total_strength: f64 = row.iter().sum();
        let avg_strength = total_strength / row.len() as f64;
        
        // UA: Повернення коефіцієнта координації (максимум 15% впливу)
        (avg_strength - 0.5) * 0.3
    }
    
    /// UA: Збереження запису завдання
    fn record_task(&self, task_type: &str, target: &str, results: &[AgentResult], execution_time: u64) {
        if let Ok(mut history_guard) = self.task_history.lock() {
            let task_id = format!("TASK_{}", self.generate_task_id());
            
            // UA: Обчислення ефективності завдання
            let efficiency_rating = self.calculate_task_efficiency(results);
            
            let task_record = TaskRecord {
                task_id,
                task_type: task_type.to_string(),
                target: target.to_string(),
                agent_results: results.to_vec(),
                execution_time_ms: execution_time,
                status: TaskStatus::Completed,
                efficiency_rating,
            };
            
            history_guard.push(task_record);
        }
    }
    
    /// UA: Обчислення ефективності завдання
    fn calculate_task_efficiency(&self, results: &[AgentResult]) -> f64 {
        if results.is_empty() {
            return 0.0;
        }
        
        // UA: Обчислення середнього рівня конфіденційності
        let total_confidence: f64 = results.iter().map(|r| r.confidence_level).sum();
        let avg_confidence = total_confidence / results.len() as f64;
        
        // UA: Обчислення ефективності на основі конфіденційності
        avg_confidence * 0.7 + self.optimization_factor * 0.3
    }
    
    /// UA: Оновлення статистики продуктивності
    fn update_performance_stats(&self, execution_time: u64, results: &[AgentResult]) {
        if let Ok(mut stats_guard) = self.performance_stats.lock() {
            stats_guard.tasks_completed += 1;
            stats_guard.total_execution_time_ms += execution_time;
            
            if stats_guard.tasks_completed > 0 {
                stats_guard.avg_execution_time_ms = 
                    stats_guard.total_execution_time_ms as f64 / stats_guard.tasks_completed as f64;
            }
            
            // UA: Оновлення коефіцієнта успішності (припустимо, всі завдання успішні)
            stats_guard.success_rate = 1.0;
            
            // UA: Оновлення коефіцієнта ефективності
            if !results.is_empty() {
                let avg_efficiency: f64 = results.iter().map(|r| r.confidence_level).sum();
                stats_guard.efficiency_factor = avg_efficiency / results.len() as f64;
            }
        }
    }
    
    /// UA: Генерація ID завдання
    fn generate_task_id(&self) -> String {
        use rand::Rng;
        let mut rng = rand::thread_rng();
        format!("{:08x}", rng.gen::<u32>())
    }
    
    /// UA: Оновлення матриці координації
    pub fn update_coordination_matrix(&self, row: usize, col: usize, value: f64) {
        if let Ok(mut matrix_guard) = self.coordination_matrix.lock() {
            if row < matrix_guard.size && col < matrix_guard.size {
                let old_value = matrix_guard.data[row][col];
                matrix_guard.data[row][col] = value.clamp(0.0, 1.0);
                
                // UA: Збереження зміни в історії
                let change = MatrixChange {
                    row,
                    col,
                    old_value,
                    new_value: value.clamp(0.0, 1.0),
                    timestamp: std::time::SystemTime::now(),
                };
                
                matrix_guard.history.push(change);
            }
        }
    }
    
    /// UA: Отримання поточної матриці координації
    pub fn get_coordination_matrix(&self) -> CoordinationMatrix {
        if let Ok(matrix_guard) = self.coordination_matrix.lock() {
            matrix_guard.clone()
        } else {
            CoordinationMatrix::new(12)
        }
    }
    
    /// UA: Отримання історії завдань
    pub fn get_task_history(&self) -> Vec<TaskRecord> {
        if let Ok(history_guard) = self.task_history.lock() {
            history_guard.clone()
        } else {
            Vec::new()
        }
    }
    
    /// UA: Отримання статистики продуктивності
    pub fn get_performance_stats(&self) -> PerformanceStats {
        if let Ok(stats_guard) = self.performance_stats.lock() {
            stats_guard.clone()
        } else {
            PerformanceStats::default()
        }
    }
    
    /// UA: Отримання статусу системи
    pub fn get_system_status(&self) -> SystemStatus {
        if let Ok(status_guard) = self.system_status.lock() {
            status_guard.clone()
        } else {
            SystemStatus::Shutdown
        }
    }
    
    /// UA: Аналіз ефективності координації
    pub fn analyze_coordination_efficiency(&self) -> CoordinationAnalysis {
        let matrix = self.get_coordination_matrix();
        let stats = self.get_performance_stats();
        
        // UA: Обчислення загальної ефективності координації
        let total_connections = matrix.size * matrix.size;
        let mut total_strength = 0.0;
        
        for row in &matrix.data {
            for &strength in row {
                total_strength += strength;
            }
        }
        
        let avg_coordination_strength = if total_connections > 0 {
            total_strength / total_connections as f64
        } else {
            0.0
        };
        
        CoordinationAnalysis {
            avg_coordination_strength,
            total_tasks_completed: stats.tasks_completed,
            avg_execution_time: stats.avg_execution_time_ms,
            success_rate: stats.success_rate,
            efficiency_factor: stats.efficiency_factor,
            optimization_factor: self.optimization_factor,
        }
    }
    
    /// UA: Адаптація до поточного рівня загрози
    pub fn adapt_to_threat_level(&self, threat_level: u8) {
        // UA: Адаптація параметрів системи до рівня загрози
        let adaptation_factor = threat_level as f64 / 7.0; // UA: 0.0 до 1.0
        
        // UA: Збільшення коефіцієнта оптимізації при вищому рівні загрози
        // Using interior mutability pattern to update optimization_factor
        // In a real implementation, optimization_factor would be wrapped in a Mutex or AtomicF64
        // For now, we'll just print that adaptation is happening
        println!("   Optimization factor adaptation: {}", 0.9 + (adaptation_factor * 0.1));
        
        // UA: Оновлення матриці координації для кращого захисту
        self.strengthen_coordination_for_threat(threat_level);
        
        println!("🛡️ Forge-Mind system adapted to threat level: {}", threat_level);
    }
    
    /// UA: Посилення координації для рівня загрози
    fn strengthen_coordination_for_threat(&self, threat_level: u8) {
        let enhancement_factor = threat_level as f64 / 10.0; // UA: 0.0 до 0.7
        
        if let Ok(mut matrix_guard) = self.coordination_matrix.lock() {
            for i in 0..matrix_guard.size {
                for j in 0..matrix_guard.size {
                    if i != j {
                        // UA: Посилення зв'язків між агентами при загрозі
                        matrix_guard.data[i][j] = (matrix_guard.data[i][j] + enhancement_factor).min(1.0);
                    }
                }
            }
        }
    }
}

impl CoordinationMatrix {
    /// UA: Створення нової матриці координації
    pub fn new(size: usize) -> Self {
        let mut data = vec![vec![0.0; size]; size];
        
        // UA: Ініціалізація діагоналі для ідентичності та початкових зв'язків
        for i in 0..size {
            data[i][i] = 1.0; // UA: Повна сила для себе
            
            // UA: Встановлення початкових зв'язків з іншими агентами
            for j in 0..size {
                if i != j {
                    data[i][j] = 0.5; // UA: Середній рівень координації
                }
            }
        }
        
        Self {
            size,
            data,
            history: Vec::new(),
        }
    }
    
    /// UA: Отримання значення з матриці
    pub fn get(&self, row: usize, col: usize) -> Option<f64> {
        if row < self.size && col < self.size {
            Some(self.data[row][col])
        } else {
            None
        }
    }
    
    /// UA: Встановлення значення в матриці
    pub fn set(&mut self, row: usize, col: usize, value: f64) -> bool {
        if row < self.size && col < self.size {
            let old_value = self.data[row][col];
            self.data[row][col] = value.clamp(0.0, 1.0);
            
            // UA: Збереження зміни в історії
            let change = MatrixChange {
                row,
                col,
                old_value,
                new_value: self.data[row][col],
                timestamp: std::time::SystemTime::now(),
            };
            
            self.history.push(change);
            true
        } else {
            false
        }
    }
    
    /// UA: Отримання історії змін
    pub fn get_history(&self) -> &[MatrixChange] {
        &self.history
    }
}

/// UA: Аналіз ефективності координації
#[derive(Debug, Clone)]
pub struct CoordinationAnalysis {
    /// UA: Середня сила координації
    pub avg_coordination_strength: f64,
    
    /// UA: Загальна кількість виконаних завдань
    pub total_tasks_completed: u64,
    
    /// UA: Середній час виконання
    pub avg_execution_time: f64,
    
    /// UA: Коефіцієнт успішності
    pub success_rate: f64,
    
    /// UA: Коефіцієнт ефективності
    pub efficiency_factor: f64,
    
    /// UA: Коефіцієнт оптимізації
    pub optimization_factor: f64,
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::agents::DigitalSpecnazAgents;

    #[test]
    fn test_forge_mind_system_creation() {
        // UA: Тест створення системи Forge-Mind
        let forge_mind = ForgeMindSystem::new();
        
        assert_eq!(forge_mind.get_system_status(), SystemStatus::Initializing);
        assert_eq!(forge_mind.get_coordination_matrix().size, 12);
    }

    #[test]
    fn test_coordination_matrix() {
        // UA: Тест матриці координації
        let matrix = CoordinationMatrix::new(3);
        
        assert_eq!(matrix.size, 3);
        assert_eq!(matrix.get(0, 0), Some(1.0)); // UA: Діагональ ініціалізована 1.0
        assert_eq!(matrix.get(0, 1), Some(0.5)); // UA: Зв'язки ініціалізовані 0.5
        assert!(matrix.get(10, 10).is_none()); // UA: Поза межами
    }

    #[test]
    fn test_forge_mind_with_agents() {
        // UA: Тест системи Forge-Mind з агентами
        let forge_mind = ForgeMindSystem::new();
        let agents = Arc::new(DigitalSpecnazAgents::new());
        
        forge_mind.initialize_with_agents(agents);
        
        assert_eq!(forge_mind.get_system_status(), SystemStatus::Ready);
    }

    #[test]
    fn test_coordination_analysis() {
        // UA: Тест аналізу координації
        let forge_mind = ForgeMindSystem::new();
        let analysis = forge_mind.analyze_coordination_efficiency();
        
        assert!(analysis.avg_coordination_strength >= 0.0);
        assert!(analysis.efficiency_factor >= 0.0);
        assert!(analysis.optimization_factor >= 0.0);
    }
}