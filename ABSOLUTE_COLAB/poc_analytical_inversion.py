import torch
import math

def analytical_phase_update(p_target: torch.Tensor, current_epsilon: torch.Tensor, N: float):
    """
    Метод Гіперболічної Фазової Синхронізації (HPS).
    Аналітично розраховує ідеальний фазовий зсув (epsilon) за 1 гіперболічний прохід
    без використання стохастичних оптимізаторів чи обчислення градієнтів.
    
    Параметри:
    p_target (torch.Tensor): Цільова ймовірність (наприклад, 1.0 для правильного токена, 0.0 для "сміття").
    current_epsilon (torch.Tensor): Поточний стан фази токена.
    N (float): Поточна розмірність квантового простору (кількість кубітів).
    
    Повертає:
    torch.Tensor: Нове значення epsilon, нормалізоване для гіперболічного диска Пуанкаре.
    """
    # 1. Обчислення канонічного фазового кута theta_N
    # Формула: theta_N = pi / (4 * max(1, floor(sqrt(N))))
    sqrt_n = math.floor(math.sqrt(N))
    denominator = 4.0 * max(1.0, float(sqrt_n))
    theta_n = math.pi / denominator
    
    # Запобігання помилкам "горизонту мантиси" (числова стабільність Float32)
    # Гарантуємо, що ймовірність лежить строго в межах [0.0, 1.0]
    p_target_safe = torch.clamp(p_target, min=0.0, max=1.0)
    
    # 2. Пряма Аналітична Інверсія (замість loss.backward)
    # Обертаємо формулу P = cos^2(2 * epsilon * theta_N)
    # epsilon_ideal = arccos(sqrt(P_target)) / (2 * theta_N)
    sqrt_p = torch.sqrt(p_target_safe)
    arccos_val = torch.acos(sqrt_p)
    
    epsilon_ideal = arccos_val / (2.0 * theta_n)
    
    # 3. Нормалізація у скалярному просторі
    # Фазовий зсув (epsilon) має знаходитись у межах [-0.5, 0.5]
    epsilon_ideal = torch.clamp(epsilon_ideal, min=-0.5, max=0.5)
    
    # 4. Обчислення дельти (якщо необхідно для плавності або метрик)
    # delta_epsilon = epsilon_ideal - current_epsilon
    # У парадигмі AQUA ми можемо просто миттєво перезаписати фазу:
    
    return epsilon_ideal

# ==========================================
# ПРИКЛАД ВИКОРИСТАННЯ У НАВЧАЛЬНОМУ ЦИКЛІ
# ==========================================
if __name__ == "__main__":
    # Налаштування простору
    qubits_N = 50.0  # Стартова розмірність
    
    # Імітація батчу: 3 токени (2 правильні, 1 сміттєвий)
    # Замість one-hot encoding класичних LLM, ми задаємо цільові амплітуди
    target_amplitudes = torch.tensor([1.0, 1.0, 0.0]) 
    
    # Поточні фази (випадково ініціалізовані або з попереднього кроку)
    current_epsilons = torch.tensor([0.12, -0.05, 0.3]) 
    
    # МИТТЄВЕ НАВЧАННЯ (O(1))
    # Відсутність оптимізатора з плаваючою помилкою (SGD) та квантового шуму
    new_epsilons = analytical_phase_update(
        p_target=target_amplitudes, 
        current_epsilon=current_epsilons, 
        N=qubits_N
    )
    
    print("Старі фази (epsilon):", current_epsilons.tolist())
    print("Нові ідеальні фази (epsilon_ideal):", new_epsilons.tolist())
    
    # Перевірка правильності геометрії:
    # Підставимо нові фази назад у базову формулу AQUA
    theta_test = math.pi / (4.0 * max(1.0, math.floor(math.sqrt(qubits_N))))
    calculated_probabilities = torch.cos(2.0 * new_epsilons * theta_test) ** 2
    print("Перевірка амплітуд після апдейту (має збігатися з цілями):", calculated_probabilities.tolist())
