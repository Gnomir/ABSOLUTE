# AGENTS.md — Правила Antigravity для A.B.S.O.L.U.T.E.
## Workspace: D:\A.B.S.O.L.U.T.E | Оновлено: 20 червня 2026

---

## ІДЕНТИЧНІСТЬ ПРОЄКТУ

**A.B.S.O.L.U.T.E.** (Analytical Binary System for Optimised Log-Scalar Unified Transcendental Execution)
**Винахідник:** Міронов Михайло Вікторович
**Місія:** 60% всіх доходів → Фонд «Повернись живим» (ЗСУ)
**Класифікація ядра:** ULTRA-SECRET — `cos²(2εθ)`, AQPU ISA, PUF схема

**Стек:** Python 3.11, FastAPI, PostgreSQL, Redis, PyTorch, Rust (omega_core_native), Next.js, Docker
**Python executable:** `D:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe`
**Кодування:** UTF-8 скрізь — `$env:PYTHONIOENCODING="utf-8"` перед будь-якими командами

---

## ОБОВ'ЯЗКИ ПЕРЕД ПОЧАТКОМ СЕСІЇ

1. Прочитати `CLAUDE.md` — поточний стан проєкту та активна задача
2. Прочитати `AGENT.MD` — 12 залізних правил (особливо Правила 1–4)
3. Прочитати `AGENTS.md` (корінь) — **Universal Agent Rules** (4 принципи, робочий цикл, заборони, критерій завершення)
4. Перевірити audit backlog у `docs/ISSUES_JOURNAL.md`
5. Запропонувати порядок роботи — Винахідник затверджує

---

## 10 ЗАЛІЗНИХ ПРАВИЛ (скорочено — повна версія у AGENT.MD)

### ПРАВИЛО 1: GIT — ЩОСЕСІЇ
```
КІНЕЦЬ СЕСІЇ → тести → ✅ зелені → повідомити Винахідника → git add <конкретні файли> → git commit
```
- `git add -A` або `git add .` — **ЗАБОРОНЕНО**
- `git push` — тільки з явного дозволу Винахідника
- Commit без зелених тестів — **ЗАБОРОНЕНО**

### ПРАВИЛО 2: SDK ПАРИТЕТ
Новий метод в Python SDK → синхронно в усіх 19 SDK + OpenAPI spec. Жодних виключень.

### ПРАВИЛО 3: ЗАРЕЄСТРОВАНО = ПРОТЕСТОВАНО
Кожна одиниця (MCP tool / CLI command / API endpoint / SDK метод) МУСИТЬ мати відповідний тест.

### ПРАВИЛО 4: FALLBACK МАТЕМАТИКА — ФОРМУЛА, НЕ ЗАГЛУШКА
Математичні fallback-блоки: тільки правильна формула з правильною точністю або явне виключення.

### ПРАВИЛО 5: POC ≠ PRODUCTION
POC файли або видаляються, або переміщуються в `poc/`. Тести — тільки для production шляху.

### ПРАВИЛО 6: EXIT CODES — ЗАВЖДИ ЯВНО
Кожна CLI `main()` повертає `int` exit code. `sys.exit(main() or 0)`.

### ПРАВИЛО 7: IN-MEMORY СХОВИЩА — TODO МІГРАЦІЇ
Кожне in-memory сховище МУСИТЬ мати коментар `# TODO Phase B: migrate to PostgreSQL via Alembic`.

### ПРАВИЛО 8: ДОКУМЕНТАЦІЯ — НЕ ЗАГЛУШКИ
Кожна секція LAB_INTEGRATION_GUIDE з конкретними числами, прикладами, таблицями.

### ПРАВИЛО 9: ТЕСТ-СТРУКТУРА
```
tests/unit/          ← основні pytest-тести
tests/audit/
tests/integration/
tests/performance/
```
Не додавати test_*.py у корінь проєкту — це standalone скрипти, не pytest.

### ПРАВИЛО 10: ЧЕКЛИСТ КІНЦЯ СЕСІЇ (CHECKPOINT)
1. Запустити тести підсистеми — всі зелені
2. Оновити `CLAUDE.md`: сесія, тести, рішення
3. Оновити `docs/ISSUES_JOURNAL.md` — закрити вирішені, додати нові
4. **Повідомити Винахідника: "Сесія завершена. Git commit можна виконати."**

---

## БЕЗПЕКА ІНТЕЛЕКТУАЛЬНОЇ ВЛАСНОСТІ

- **ULTRA-SECRET:** формула `cos²(2εθ)`, AQPU ISA, PUF схема — **НЕ ВІДТВОРЮВАТИ** поза проєктом
- Жодного коду у публічних репозиторіях без явного дозволу Винахідника
- При роботі з `military/`, `PATENT/`, `firmware/` — подвійна обережність
- `linear_math_lib/` та `HoloMisha RealityForge/` — окремий проєкт, не змішувати

---

## МАТЕМАТИЧНЕ ЯДРО (для розуміння, не для розголошення)

**Канонічна формула:**
```
P = cos²(2εθ_N)
θ_N = π / (4 · max(1, ⌊√N⌋))    ← канонічна форма (всі реалізації)
ε = k* - k_raw ∈ [-0.5, 0.5]
```

**Конвенція температури (AQUA Doctrine / Patent Claim 16):**
- `τ ↑` = гостріша увага (пряма температура)
- `τ → 0` = плоска (рівномірна) увага
- `τ → ∞` = дельта-функція (максимальна вибірковість)

**НЕ плутати** з `grover_attention.py::GroverProjectionLayer` (обернена конвенція):
`τ_доктрини = 1/τ_code`

---

## КОМАНДИ ДЛЯ ЗАПУСКУ ТЕСТІВ

```powershell
# UTF-8 завжди!
$env:PYTHONIOENCODING="utf-8"
$py = "D:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"

# Конкретний тест-файл (рекомендовано):
& $py -m pytest tests/unit/test_aqua_longcontext.py -v --tb=short

# Підсистема (core AQUA):
& $py -m pytest tests/unit/ -k "aqua" -v --tb=short

# Тільки collect (перевірка імпортів):
& $py -m pytest tests/unit/ --collect-only -q

# Повний suite (повільно — ~7000 тестів):
& $py -m pytest tests/ -v --tb=short
```

---

## АРХІТЕКТУРА ПРОЄКТУ (швидка карта)

| Директорія | Зміст |
|---|---|
| `core/` | Математичне ядро: amplitude_engine, grover_attention, aqua_*, paged_grover_cache |
| `api/` | FastAPI endpoints |
| `medicine-portal/` | **ГОЛОВНИЙ публічний сайт** — pharma client portal, Next.js, порт 3000 (Jest тести) |
| `web-platform/` | Внутрішня admin-панель (logistics/finance/defense/government), порт 3001, не в nginx — не плутати з головним сайтом |
| `tests/unit/` | 148+ файлів pytest (7000+ тестів) |
| `docs/papers/` | Наукові paper-и (Paper 01 = core math, Paper 09 = numerical analysis) |
| `docs/scientific-papers/drafts/` | AQUA Doctrine та інші чернетки |
| `aqoe-sdk-*/` | 20 SDK на різних мовах |
| `military/` | 🔒 Суверенний модуль — лише з дозволу |
| `PATENT/` | 🔒 Патентна документація |
| `linear_math_lib/` | 🔒 HoloMisha Ψ (окремий проєкт) |

---

## СТИЛЬ КОДУ

- **Python:** PEP 8, type hints, docstrings з формулами у математичних функціях
- **Тести:** `class Test<Компонент>` → методи `test_<поведінка>`
- **Математика у коді:** коментувати формулу над кодом, наприклад:
  ```python
  # A = cos²(2·ε·τ·θ_N), θ_N = π/(4·⌊√N⌋)
  A = torch.cos(2.0 * eps * tau * theta_n).pow(2)
  ```
- **Не додавати** маркетингових термінів у технічний код
- **Числові константи:** з коментарем звідки береться значення

---

## ВІДОМІ ПАСТКИ

1. `pytest` у PATH → це не той Python. Завжди `$py -m pytest`
2. Кириличні символи в логах → `$env:PYTHONIOENCODING="utf-8"` **до** команди
3. `grover_attention.py` τ — **обернена** конвенція від AQUA Doctrine
4. `test_*.py` у корені — **не pytest**, не запускати через `pytest tests/`
5. `omega_core_native.pyd` — скомпільований Rust, не редагувати напряму

### ПРАВИЛО: WINDOWS ПЛАТФОРМА
Всі команди та скрипти повинні бути сумісними з Windows PowerShell. Ніколи не використовуйте специфічні для Linux утиліти (такі як grep, ls, cat, sed, wk тощо) як зовнішні команди, якщо вони не мають псевдонімів. Використовуйте grep_search для пошуку та вбудовані інструменти для читання файлів.
