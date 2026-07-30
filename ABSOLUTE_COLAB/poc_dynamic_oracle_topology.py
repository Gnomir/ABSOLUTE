import torch
import math

class DynamicOracleTopology:
    def __init__(self, initial_N: float, voltage_threshold: float = 0.45):
        """
        Ініціалізація Динамічного Оракула з контролем Фазової Напруги.
        """
        self.N = float(initial_N)
        self.voltage_threshold = voltage_threshold
        self.theta_N = self._calculate_theta(self.N)

    def _calculate_theta(self, n_qubits: float) -> float:
        """Обчислення канонічної форми theta_N за доктриною AQUA"""
        sqrt_n = math.floor(math.sqrt(n_qubits))
        denominator = 4.0 * max(1.0, float(sqrt_n))
        return math.pi / denominator

    def calculate_phase_voltage(self, ideal_epsilons: torch.Tensor) -> bool:
        """
        Визначає, чи переповнений поточний гіперболічний простір.
        Повертає True, якщо потрібна топологічна експансія.
        """
        # Індекс Фазової Напруги - це максимальне абсолютне наближення до межі 0.5
        max_voltage = torch.max(torch.abs(ideal_epsilons)).item()
        print(f"[Телеметрія] Поточний Індекс Фазової Напруги: {max_voltage:.4f} / 0.5")
        
        return max_voltage >= self.voltage_threshold

    def execute_topological_expansion(self, current_epsilons: torch.Tensor):
        """
        Розтягує геометрію мережі без втрати знань (Топологічна Інваріантність).
        Виконується за час O(1).
        """
        old_N = self.N
        old_theta = self.theta_N
        
        # Додаємо новий вимір (кубіт)
        self.N += 1.0
        self.theta_N = self._calculate_theta(self.N)
        
        # Аналітичне розтягування фаз для збереження ідентичних амплітуд P
        # Оскільки P = cos^2(2 * e_old * theta_old) має дорівнювати cos^2(2 * e_new * theta_new)
        expansion_factor = old_theta / self.theta_N
        new_epsilons = current_epsilons * expansion_factor
        
        print(f"[*] АВТОНОМНИЙ ТРИГЕР: Топологічна експансія простору!")
        print(f"[*] Розмірність N змінено: {old_N} -> {self.N}")
        
        return new_epsilons

# ==========================================
# ПРИКЛАД В ІНТЕГРОВАНОМУ НАВЧАЛЬНОМУ ЦИКЛІ
# ==========================================
if __name__ == "__main__":
    # Ініціалізація системи з 50 кубітами (як у вашому експерименті від 24 червня)
    oracle = DynamicOracleTopology(initial_N=50.0, voltage_threshold=0.45)
    
    # Імітація: обчислено ідеальні фази для нового батчу, які викликають "перенапругу"
    # Наприклад, один з токенів потребує фази 0.48, що є критично близько до 0.5
    calculated_ideal_epsilons = torch.tensor([0.12, -0.48, 0.35])
    
    # 1. Перевірка Фазової Напруги
    needs_expansion = oracle.calculate_phase_voltage(calculated_ideal_epsilons)
    
    if needs_expansion:
        # 2. Збереження доказів амплітуди до експансії (для верифікації детермінізму)
        P_before = torch.cos(2.0 * calculated_ideal_epsilons * oracle._calculate_theta(50.0)) ** 2
        print(f"Амплітуди до експансії: {P_before.tolist()}")
        
        # 3. Виконання миттєвої експансії
        adjusted_epsilons = oracle.execute_topological_expansion(calculated_ideal_epsilons)
        
        # 4. Верифікація Топологічної Інваріантності
        P_after = torch.cos(2.0 * adjusted_epsilons * oracle.theta_N) ** 2
        print(f"Амплітуди після експансії: {P_after.tolist()}")
        
        # Перевірка на ідентичність (різниця має бути нульовою на рівні точності Float)
        max_diff = torch.max(torch.abs(P_before - P_after)).item()
        print(f"Похибка збереження знань: {max_diff:.10f}")
