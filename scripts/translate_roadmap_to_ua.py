#!/usr/bin/env python3
"""
Переклад дорожньої карти A.B.S.O.L.U.T.E. на українську мову
"""

import re

file_path = r"C:\Users\Lenovo\AppData\Roaming\Qoder\SharedClientCache\cache\plans\A.B.S.O.L.U.T.E._Master_Roadmap_54f1a732.md"

# Зчитуємо файл
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Словник перекладів для ключових термінів
translations = {
    # Фази
    r'## PHASE (\d+): (.+?)\n': lambda m: f'## ФАЗА {m.group(1)}: {translate_phase_title(m.group(2))}\n',

    # Пріоритети
    'Priority: CRITICAL': 'Пріоритет: КРИТИЧНИЙ',
    'Priority: HIGH': 'Пріоритет: ВИСОКИЙ',
    'Priority: MEDIUM': 'Пріоритет: СЕРЕДНІЙ',
    'Impact: System Security': 'Вплив: Безпека Системи',
    'Impact: Customer Access': 'Вплив: Доступ Клієнтів',
    'Impact: Performance': 'Вплив: Продуктивність',
    'Impact: Commercial Viability': 'Вплив: Комерційна Життєздатність',
    'Impact: Go-Live': 'Вплив: Запуск',
    'Impact: Trust & Legal': 'Вплив: Довіра та Право',
    'Impact: Revenue': 'Вплив: Дохід',
    'Risk: HIGH if not addressed': 'Ризик: ВИСОКИЙ якщо не вирішено',
    'Risk: MEDIUM': 'Ризик: СЕРЕДНІЙ',
    'Risk: LOW': 'Ризик: НИЗЬКИЙ',
    'Risk: HIGH if rushed': 'Ризик: ВИСОКИЙ якщо поспішати',
    'Risk: BLOCKER': 'Ризик: БЛОКУЮЧИЙ',

    # Підзаголовки
    '### Technical Steps:': '### Технічні Кроки:',
    '### Verification:': '### Верифікація:',
    '### Deliverable:': '### Результат:',
    '**Deliverable:**': '**Результат:**',

    # Статуси
    'Current Status:': 'Поточний Статус:',
    'Implementation Files:': 'Файли Реалізації:',
    'Features:': 'Функції:',
    'Technology Stack:': 'Технологічний Стек:',
    'Project Structure:': 'Структура Проекту:',

    # Ресурси
    '## RESOURCE REQUIREMENTS': '## ВИМОГИ ДО РЕСУРСІВ',
    '### Human Resources:': '### Людські Ресурси:',
    '### Infrastructure Costs (Monthly):': '### Витрати на Інфраструктуру (Щомісяця):',
    'Total': 'Разом',
    'Time Commitment': 'Зайнятість',
    'Duration': 'Тривалість',
    'Cost': 'Вартість',

    # Метрики
    '## SUCCESS METRICS': '## МЕТРИКИ УСПІХУ',
    '### Technical KPIs:': '### Технічні KPI:',
    '### Business KPIs:': '### Бізнес KPI:',

    # Ризики
    '## RISK MITIGATION': '## ЗМЕНШЕННЯ РИЗИКІВ',
    'Risk': 'Ризик',
    'Probability': 'Ймовірність',
    'Impact': 'Вплив',
    'Mitigation': 'Зменшення',

    # Затвердження
    '## APPROVAL & SIGN-OFF': '## ЗАТВЕРДЖЕННЯ ТА ПІДПИСИ',
    'Prepared by:': 'Підготовлено:',
    'For:': 'Для:',
    'Date:': 'Дата:',
    'Classification:': 'Класифікація:',
    'Approval Status:': 'Статус Затвердження:',
    'Chief Architect:': 'Головний Архітектор:',
    'Inventor:': 'Винахідник:',
    'Security Auditor:': 'Аудитор Безпеки:',
}


def translate_phase_title(title):
    """Переклад назв фаз"""
    phase_translations = {
        'CRITICAL SECURITY REMEDIATION': 'КРИТИЧНЕ УСУНЕННЯ ПРОБЛЕМ БЕЗПЕКИ',
        'PRODUCTION SECURITY HARDENING': 'ЗАХИСТ БЕЗПЕКИ ВИРОБНИЦТВА',
        'API COMPLETION & ENDPOINT SECURITY': 'ЗАВЕРШЕННЯ API ТА БЕЗПЕКА ENDPOINT',
        'WEB PLATFORM DEVELOPMENT': 'РОЗРОБКА ВЕБ-ПЛАТФОРМИ',
        'THREE-ENGINE OPTIMIZATION': 'ОПТИМІЗАЦІЯ ТРЬОХ РУШІЇВ',
        'ENTERPRISE FEATURES': 'ФУНКЦІЇ ПІДПРИЄМСТВА',
        'PRODUCTION DEPLOYMENT': 'РОЗГОРТАННЯ ВИРОБНИЦТВА',
        'SECURITY AUDIT & COMPLIANCE': 'АУДИТ БЕЗПЕКИ ТА ВІДПОВІДНІСТЬ',
        'LAUNCH & ONGOING OPERATIONS': 'ЗАПУСК ТА ПОТОЧНІ ОПЕРАЦІЇ',
    }
    return phase_translations.get(title, title)


# Застосовуємо переклади
for key, value in translations.items():
    if callable(value):
        content = re.sub(key, value, content)
    else:
        content = content.replace(key, value)

# Записуємо оновлений файл
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("✅ Переклад дорожньої карти завершено!")
print(f"📄 Файл: {file_path}")
