"""
Test Script for Monolithic AQUALMTrainer (Engine 3)
"""
import sys
import os

# Додаємо батьківську директорію в шлях для імпорту core
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.aqua_lm_trainer import AQUALMTrainer, AQUATrainerConfig

def main():
    print("=== TEST MONOLITHIC AQUA LM TRAINER ===")
    
    # Ініціалізація конфігурації
    config = AQUATrainerConfig(
        total_steps=1000,
        N_init=32.0,
        voltage_threshold=0.45,
        eviction_threshold=0.5,
        tau_init=1.0
    )
    
    # Ініціалізація монолітного двигуна
    trainer = AQUALMTrainer(config)
    print(f"[INIT] Trainer initialized. N={trainer.N}, theta_N={trainer.theta_N:.4f}\n")
    
    # Симуляція Батчу 1: Текстовий потік (переважно шум)
    # 9 шумових токенів (P=0.01) і 1 релевантний факт (P=1.0)
    batch_1 = [(f"TXT_noise_{i}", 0.01) for i in range(1, 10)]
    batch_1.append(("TXT_FACT_10", 1.0))
    
    print(">>> ЗАПУСК КРОКУ 1: Текстовий Батч")
    report_1 = trainer.train_step(batch_1)
    
    for key, val in report_1.items():
        print(f"  {key}: {val}")
        
    print("\n[АУДИТ КРОКУ 1] Кеш після евікції:")
    for item in trainer.hot_cache:
        print(f"  - {item['id']} | ε={item['epsilon']:.4f} | P={item['amplitude']:.4f}")

    # Симуляція Батчу 2: Мультимодальний шок (Візуальний патч з високою напругою)
    print("\n>>> ЗАПУСК КРОКУ 2: Візуальний Батч (Очікується Експансія)")
    batch_2 = [
        ("IMG_FEATURE_11", 1.0),
        ("IMG_NOISE_12", 0.001)  # Дуже низька амплітуда = високий фазовий зсув (ε)
    ]
    report_2 = trainer.train_step(batch_2)
    
    for key, val in report_2.items():
        print(f"  {key}: {val}")
        
    print("\n[АУДИТ КРОКУ 2] Кеш після експансії та евікції:")
    for item in trainer.hot_cache:
        print(f"  - {item['id']} | ε={item['epsilon']:.4f} | P={item['amplitude']:.4f}")

    # Фінальна перевірка збереження старих знань
    print("\n[ФІНАЛЬНИЙ СТАТУС]")
    print(f"Токенів пройшло через систему: {trainer.total_processed_tokens}")
    print(f"Токенів у гарячому кеші (Кристалізовано): {len(trainer.hot_cache)}")
    print(f"Загалом витіснено шуму: {trainer.evicted_tokens_count}")

if __name__ == "__main__":
    main()
