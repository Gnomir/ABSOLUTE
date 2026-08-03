---
name: new_module
description: >
  Створює новий Python модуль у core/ або api/ за стандартами проєкту
  A.B.S.O.L.U.T.E. Включає правильний header, структуру тест-файлу,
  перевірку SDK-паритету. Використовуй коли треба додати новий компонент
  з нуля і не хочеш пропустити жодного зі стандартів проєкту.
---

# Skill: new_module

## Кроки створення нового модуля

### 1. Визначити категорію

| Категорія | Директорія | Тести |
|---|---|---|
| Математичне ядро | `core/<назва>.py` | `tests/unit/test_<назва>.py` |
| API endpoint | `api/routes/<назва>.py` | `tests/unit/test_<назва>_endpoints.py` |
| SDK метод | `aqoe-sdk-*/` | відповідний тест SDK |

### 2. Стандартний header для core/*.py

```python
"""
<НазваКласу> — <Одне речення опис>
<кількість>==========<рядок>
<Доктрина/специфікація звідки береться>

<Детальний опис логіки>

Convention: <математична конвенція якщо є>
    <формула>

Author: Inventor Mironov Mykhailo Viktorovych
Date: <місяць рік>
Classification: ULTRA-SECRET
"""
```

### 3. Математичні функції — завжди з формулою

```python
def compute_amplitude(n: int, eps: float, tau: float) -> float:
    """
    AQUA amplitude: A = cos²(2·ε·τ·θ_N).

    Args:
        n:   qubit count (N = 2^n or direct N)
        eps: normalised distance ε = 0.5·(1 - cos_sim) ∈ [0,1]
        tau: direct temperature (τ↑ = sharper)

    Returns:
        Amplitude ∈ [0, 1].
    """
    theta = canonical_theta(n)
    return math.cos(2.0 * eps * tau * theta) ** 2
```

### 4. Структура тест-файлу

```python
"""
Tests for core/<назва>.py

Covers:
    <Клас1> — <що тестується>
    <Клас2> — <що тестується>

All tensors are tiny (d <= 16, n <= 64): safe for 4 GB RAM.
"""

import pytest
import torch
from core.<назва> import <ClassToBeTested>

torch.manual_seed(42)


class Test<ГоловнийКлас>:
    def test_<базовий_сценарій>(self):
        ...

    def test_<граничний_випадок>(self):
        ...

    def test_<помилка_кидається>(self):
        with pytest.raises(ValueError):
            ...
```

### 5. Правило 3 — кожна публічна одиниця має тест

```
Список публічних функцій/методів → кожна має тест-метод
```

### 6. Після написання — запустити

```powershell
$env:PYTHONIOENCODING = "utf-8"
$py = "D:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
& $py -m pytest tests/unit/test_<назва>.py -v --tb=short
```

### 7. Якщо новий API endpoint — перевірити SDK паритет

Правило 2: новий endpoint → синхронно у всіх 20 SDK.
Зазначити у CHECKPOINT які SDK оновлені, які ще ні.

## Anti-patterns (ЗАБОРОНЕНО)

```python
# ❌ Маркетинг у технічному коді:
class QuantumOracleEngine:  # "Quantum" вводить в оману

# ✅ Точна назва:
class AQUAAmplitudeEngine:  # Analytical Quantum Amplitude

# ❌ Fallback-заглушка:
except Exception:
    return 0.5  # ЗАБОРОНЕНО

# ✅ Правильна формула або виключення:
except OverflowError:
    return 1.0  # cos²(0) = 1.0 at Mantissa Horizon — математично правильно

# ❌ In-memory без TODO:
_CACHE: dict = {}

# ✅ З TODO:
# TODO Phase B: migrate to Redis/PostgreSQL via Alembic
_CACHE: dict = {}
```
