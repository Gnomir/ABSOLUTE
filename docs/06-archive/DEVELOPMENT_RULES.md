# Правила розробки A.B.S.O.L.U.T.E.

**Статус:** Обов'язкові для всіх агентів  
**Останнє оновлення:** 16 липня 2026  
**Відповідальний:** ORACLE (спів-архітектор)

---

## Правило 1: Optional Dependency Protection

**Джерело:** ISS-001 (Torch DLL Crash)

### Вимоги

Якщо модуль залежить від optional dependency (torch, tensorflow, numpy, etc.):

1. **try/except MUST catch `Exception`**, не тільки `ImportError`
   ```python
   # ПРАВИЛЬНО:
   try:
       import torch
       _TORCH_AVAILABLE = True
   except Exception:
       _TORCH_AVAILABLE = False
   
   # НЕПРАВИЛЬНО:
   try:
       import torch
       _TORCH_AVAILABLE = True
   except ImportError:  # ❌ Не ловить OSError, RuntimeError
       _TORCH_AVAILABLE = False
   ```

2. **Модуль імпортується у `__init__.py` через try/except** (патерн blockchain)
   ```python
   # ПРАВИЛЬНО:
   try:
       from . import dialogue
       _dialogue_available = True
   except Exception as _e:
       _logging.getLogger(__name__).warning(f"Dialogue unavailable: {_e}")
       dialogue = None
       _dialogue_available = False
   
   # НЕПРАВИЛЬНО:
   from . import dialogue  # ❌ Crash якщо torch падає
   ```

3. **Endpoint повертає HTTP 503** якщо dependency недоступний
   ```python
   @router.post("/dialogue")
   async def dialogue_endpoint(...):
       if not _dialogue_available:
           raise HTTPException(503, "Dialogue module unavailable (torch dependency)")
   ```

### Перевірка

```powershell
# Запустити API на залізі БЕЗ torch
$env:TEST_MODE = "true"
& $py -m pytest tests/test_torch_protection.py -v

# Або вручну:
& $py -c "import sys; sys.modules['torch'] = None; import api.routes.dialogue; print('OK')"
```

---

## Правило 2: Cross-File Naming Consistency

**Джерело:** ISS-003 (Engine Naming Inconsistency)

### Вимоги

Якщо сутність має різні назви в різних файлах:

1. **Визначити CANONICAL NAME** в одному місці (`kernel/types.py`)
   ```python
   # kernel/types.py — CANONICAL
   class EngineType(Enum):
       RUST_NATIVE = "rust_native"
       ASYMPTOTIC_CROSSOVER = "asymptotic_crossover"
       WASM_LOG_TENSOR = "wasm_log_tensor"
       WASM_UNLIMITED = "wasm_unlimited_sovereign"
   ```

2. **Всі інші файли імпортують з canonical джерела**
   ```python
   # config/constants.py
   from kernel.types import EngineType
   
   ENGINE_VERSIONS = {
       EngineType.RUST_NATIVE.value: "1.0.0",
       EngineType.ASYMPTOTIC_CROSSOVER.value: "1.0.0",
       # ...
   }
   ```

3. **Або мають чіткий мапінг** (словник відповідностей)
   ```python
   # Якщо неможливо імпортувати, використати мапінг
   ENGINE_NAME_MAP = {
       "L1_Rust_Native": "rust_native",
       "L2_WASM_SIMD128": "asymptotic_crossover",
       # ...
   }
   ```

### Перевірка

```powershell
# grep по всіх назвах варіантів
grep -r "L1_Rust_Native" --include="*.py"
grep -r "rust_native" --include="*.py"

# Переконатись що всі оновлені
```

---

## Правило 3: Formula Verification

**Джерело:** ISS-002 (BigDecimal Formula Discrepancy)

### Вимоги

Кожна математична функція має:

1. **Еталонну реалізацію** (golden reference)
   ```python
   # core/amplitude_engine.py — ЕТАЛОН
   @staticmethod
   def _fallback_high_precision(num_qubits: int, precision: int = 50) -> str:
       """P = cos²(2εθ) — canonical Grover success probability."""
       # ... повна реалізація з Decimal ...
   ```

2. **Тести на порівняння з еталоном**
   ```python
   def test_bigdecimal_consistency():
       # Всі 3 шляхи повинні повертати однаковий результат
       result_rust = calculate_amplitude_precise(100, 50)
       result_python = AmplitudeEngine._fallback_high_precision(100, 50)
       result_fallback = omega_core_native_fallback.calculate_amplitude_precise(100, 50)
       
       assert result_rust == result_python == result_fallback
   ```

3. **Коментар з формулою та одиницями виміру**
   ```python
   def calculate_amplitude_precise(num_qubits: int, precision: int = 50) -> str:
       """
       Calculate Grover success probability P = cos²(2εθ).
       
       Formula: P = cos²(2εθ)
       Where:
           θ = arcsin(√(M/2^N))  — Grover angle
           ε = k* - k_raw ∈ [-0.5, 0.5]  — quantization error
           k_raw = π/(4θ) - 0.5
           k* = round(k_raw)
       
       Returns:
           P ∈ [0, 1] — success probability
       """
   ```

4. **Cross-engine consensus test** (якщо є кілька реалізацій)
   ```python
   # core/cross_engine_consensus.py — вже існує
   def test_cross_engine_consensus():
       for N in [1, 10, 100, 1000, 10000]:
           results = [engine.calculate(N) for engine in all_engines]
           assert all(abs(r - results[0]) < 1e-10 for r in results)
   ```

### Перевірка

```powershell
# Запустити cross-engine consensus
& $py -m pytest tests/test_bigdecimal_consistency.py -v

# Порівняти з еталоном
& $py -c "
from core.amplitude_engine import AmplitudeEngine
from core.omega_core_native_fallback import calculate_amplitude_precise
for N in [4, 100, 1000]:
    ref = AmplitudeEngine._fallback_high_precision(N, 50)
    test = calculate_amplitude_precise(N, 50)
    print(f'N={N}: ref={ref[:20]}... test={test[:20]}... match={ref==test}')
"
```

---

## Правило 4: Import Chain Safety

**Джерело:** ISS-001, ISS-004

### Вимоги

1. **Ланцюжок імпорту не повинен падати** якщо optional dependency недоступний
2. **Тестувати старт API** на різних конфігураціях заліза
3. **Використовувати lazy import** для heavy dependencies

```python
# ПРАВИЛЬНО: Lazy import
def dialogue_endpoint(...):
    if not _TORCH_AVAILABLE:
        raise HTTPException(503, "Torch not available")
    from core.nano_aqua_model import NanoAQUAModel  # Import only when needed
    model = NanoAQUAModel()
    # ...

# НЕПРАВИЛЬНО: Top-level import
from core.nano_aqua_model import NanoAQUAModel  # ❌ Crash if torch fails
```

---

## Правило 5: Empirical Verification

**Джерело:** Вимога Винахідника

### Вимоги

1. **Кожна зміна має емпіричне підтвердження** (живий запуск коду)
2. **Тести повинні запускатись** на реальному залізі
3. **Документація не замінює тести** — якщо немає тесту, зміна не верифікована

```powershell
# Після кожної зміни:
& $py -m pytest tests/test_<changed_module>.py -v --tb=short

# Якщо зміна критична:
& $py -m pytest tests/ -k "<related_keyword>" -v --tb=short
```

---

## Правило 6: Issue Tracking

**Джерело:** ISS-001, ISS-002, ISS-003, ISS-004

### Вимоги

1. **Кожна виявлена проблема фіксується** у `docs/ISSUES_REGISTRY.md`
2. **Формат запису:**
   - ID: ISS-XXX
   - Категорія: Critical / High / Medium / Low
   - Локація: файл:рядок
   - Емпіричне підтвердження: конкретні числа
   - Статус: Відкрита / В процесі / Виправлено / Відхилена

3. **Пріоритет фіксу:** Critical → High → Medium → Low

---

## Застосування правил

Ці правила застосовуються до:
- Всіх нових модулів
- Всіх змін у існуючих модулях
- Всіх рефакторингів
- Всіх інтеграцій

**Винятки:** Тільки з явного дозволу Винахідника.

---

## Примітки

- Правила створені ORACLE у рамках незалежного аудиту
- Правила базуються на реальних проблемах (ISS-001 до ISS-004)
- Правила обов'язкові для всіх агентів (Codex, Claude, Qoder, etc.)
- Реєстр проблем: `docs/ISSUES_REGISTRY.md`
