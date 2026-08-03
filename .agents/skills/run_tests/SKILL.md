---
name: run_tests
description: >
  Запускає pytest тести для A.B.S.O.L.U.T.E. з правильним Python 3.11,
  UTF-8 кодуванням та параметрами. Використовуй коли треба запустити
  тести після змін у коді, перевірити що нічого не зламалось, або
  запустити конкретний тест-файл/клас/функцію.
---

# Skill: run_tests

## Налаштування середовища (ЗАВЖДИ)

```powershell
$env:PYTHONIOENCODING = "utf-8"
$py = "D:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"
```

## Патерни запуску

### Конкретний файл
```powershell
& $py -m pytest tests/unit/test_<назва>.py -v --tb=short
```

### За ключовим словом
```powershell
& $py -m pytest tests/unit/ -k "aqua" -v --tb=short
& $py -m pytest tests/unit/ -k "grover and not slow" -v --tb=short
```

### Тільки перевірка імпортів (collect-only — швидко)
```powershell
& $py -m pytest tests/unit/ --collect-only -q 2>&1
```

### Повний suite (повільно, ~7000 тестів)
```powershell
& $py -m pytest tests/ -v --tb=short 2>&1
```

### Один клас або функція
```powershell
& $py -m pytest tests/unit/test_aqua_longcontext.py::TestCanonicalTheta -v
& $py -m pytest tests/unit/test_aqua_longcontext.py::TestCanonicalTheta::test_n4 -v
```

## Структура тестів

```
tests/unit/          ← основні pytest (148+ файлів)
tests/audit/
tests/integration/
tests/performance/
```

**УВАГА:** `test_*.py` у корені `D:\A.B.S.O.L.U.T.E\` — це standalone скрипти, НЕ pytest.
Не запускати їх через `pytest` — вони не входять до testpaths.

## Інтерпретація результатів

| Результат | Дія |
|---|---|
| `N passed` | ✅ Готово до commit |
| `N failed` | ❌ БЛОК — виправити перед commit |
| `ERROR collecting` | Помилка імпорту — перевірити залежності |
| `no tests ran` | Перевірити шлях і назву файлу |

## Після виправлень

Завжди запускати тести тієї підсистеми яку змінювали. Не залишати сесію з падаючими тестами.
