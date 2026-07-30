# Аудит Група A — Ядро-винаходи: O(1), holomisha, математичне ядро

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 cos²(2εθ) формула
- **`core/utils/grover_math.py`** (`compute_amplitude_stable`, `compute_grover_theta`, `compute_k_raw`, `compute_epsilon`) — єдине джерело правди для всіх математичних примітивів. Формула `P = cos²(2εθ)` реалізована коректно.
- Три режими: Regime I `exact_asin` (N≤53), Regime II `log_scale_f64` (54≤N≤1023), Regime III `underflow→1.0` (N>1023) — всі три присутні.
- **`core/grover_approx.py`** (`fast_approx_phase`, `fast_log2_pfail`, `precision_report`) — використовує централізовані утиліти, без дублювання.

### 1.2 Engine routing
- **`api/routes/_engine_shared.py`** — Poincaré disk routing: `R(N) = tanh(log₂(N+1)/10)` (правильна формула). Імпортує `from core.poincare_disk_metric import PoincareDiskMetric`.
- Per-engine circuit breakers: `_cb_wasm_log` + `_cb_wasm_unlimited` — незалежні, адаптивні (100K failures / 60s). ✅
- INNO-001 `_amplitude_threat_aware` wrapper — присутній, використовує contextvars. ✅

### 1.3 Math bridge (float64↔str транспорт)
- **`core/math_bridge.py`** — не імпортує numpy/Decimal; тільки `math`, `struct`, `hashlib` (stdlib). Контракт виконано.
- `build_verify_request()` збагачений k_star, eps_Q31, xxHash canonical. ✅
- `batch_merkle_root()` для batch audit trail. ✅

### 1.4 WASM bridge
- **`engines/wasm_bridge.py`** — Zero-copy (Phase 10-C static buffer), SIMD128, chunking для batch > 16384.
- `WASMFallbackError` замість silent placeholder (P=1.0, X=0.0, Y=1.0) — не фабрикує результатів. ✅
- `_run_fallback()` завжди підіймає `WASMFallbackError`. ✅

### 1.5 holomisha Ψ
- **`holomisha/server/core/digital_specnaz_agents.py`** — рівно **13 агентів** (AgentType enum): SCOUT, TRACER, JUDGE, GHOST_HUNTER, AEGIS, SMITH, SENTINEL, ORACLE, INQUISITOR, ARCHITECT, VALIDATOR, EXORCIST, HARDWARE_GUARDIAN. ✅
- Numpy-free підтверджено: всі матрично-векторні операції через чистий Python (`_matvec`, `_vec_std`).
- **`holomisha/server/core/coalition_orchestrator.py`** — існує, `CoalitionOrchestrator` реалізований. ✅

### 1.6 Synergy Bridge (INT-01..INT-06)
- **`api/routes/synergy.py`** — повний pipeline:
  - INT-01: `_build_verify_req()` (float → str, через `core.math_bridge`)
  - INT-03: `_gen_svc_token()` (HMAC service token)
  - INT-04: `_check_verify_credits()` (Redis atomic DECRBY)
  - INT-06: `_holomisha_verify_amplitude()` (HTTP/direct/stub transport)
  - INT-02: `_persist_certificate()` → `AsyncComputeRepository.insert_certificate()` ✅

### 1.7 Adjoint State
- **`core/adjoint_state.py`** — `AdjointStateMethod.compute_gradients()` — коректна лінійна інтерполяція між `√N` fractal anchors (сесія 20 fix підтверджено). ✅

### 1.8 Poincaré disk production routing
- **`core/poincare_disk_metric.py`** — правильна формула `R(N) = tanh(log₂(N+1)/10)`, `LOG_SCALE = 10.0`, кеш. Імпортується у `_engine_shared.py`. ✅

---

## 2. НЕДООПРАЦЮВАННЯ (incomplete / завжди-fallback)

### FINDING A-01 ⚠️ MEDIUM — `linear_math_lib` практично порожній; `_precision_proof` завжди падає на SHA-256
**Файли:**
- `linear_math_lib/__init__.py` — тільки коментар `# Linear Math Library package`
- `linear_math_lib/certainty_wrapper.py` — лише декоратор `@mathematical_certainty`

**Проблема:**  
`api/routes/_engine_shared.py::_precision_proof()` (рядок ~198) намагається імпортувати:
```python
from linear_math_lib.linear_verification import LinearProofSystem
from linear_math_lib.linear_algebra import LinearVector
```
Модулів `linear_verification.py` і `linear_algebra.py` **не існує** в директорії `linear_math_lib/` головного репо.  
`ImportError` поглинається тихо через `except Exception: pass` → `_precision_proof` **завжди** повертає SHA-256 fallback.

**Наслідок:** Інтеграція holomisha Ψ precision proof у hot-path `_engine_shared.py` **не активна** в main venv. Активна тільки в `holomisha/.venv_new`.

**Рекомендація:** Або перенести `linear_verification.py` + `linear_algebra.py` до `linear_math_lib/` в головному репо, або задокументувати що `_precision_proof` intentionally falls back.

---

### FINDING A-02 ⚠️ LOW — `calculate_amplitude_high_precision` fallback повертає `1/sqrt(N)` замість cos²(2εθ)
**Файл:** `core/amplitude_engine.py::calculate_amplitude_high_precision`  
**Коли:** тільки якщо `omega_core_native` extension недоступний  
**Що відбувається:** fallback повертає `str(1.0 / (num_qubits ** 0.5))` — формулу `1/√N`, яка є стандартна ймовірність Grover без оптимальних ітерацій.

Це NOT `P = cos²(2εθ)`. Для certified endpoints (synergy bridge) — якщо native extension недоступний — буде отримано неправильне значення з правильним proof hash.

**Рекомендація:** Fallback у `calculate_amplitude_high_precision` повинен використовувати `core/utils/grover_math.compute_amplitude_stable()` замість `1/sqrt(N)`.

---

## 3. ЗАЙВЕ (dead code / redundant)

### FINDING A-03 ℹ️ INFO — `core/poincare_engine.py` — POC файл з неправильною формулою, не імпортується в production
**Файл:** `core/poincare_engine.py`  
**Стан:** Заголовок файлу явно позначає "PROOF-OF-CONCEPT for Phase 10-F research" і "Do not use for production".  
**Формула:** `R(N) = 1 − e^{-N/C}` (exponential decay, стара, неправильна).  
**Production:** використовує `core/poincare_disk_metric.py` з `R(N) = tanh(log₂(N+1)/10)`.  
**Ризик:** Низький (не імпортується в production), але misleading для нових розробників.  
**Рекомендація:** Або видалити, або перемістити в `core/research/` з явним "DO NOT IMPORT" заголовком.

---

### FINDING A-04 ℹ️ INFO — `_persist_certificate_stub` в synergy.py — мертвий код
**Файл:** `api/routes/synergy.py::_persist_certificate_stub()` (~рядки 263-288)  
**Проблема:** Коментар каже "This is an alias to the real function for test isolation", але функція **повністю делегує** до `_persist_certificate` без жодних змін. Ніякої ізоляції немає.  
**Рекомендація:** Видалити stub; тести можуть безпосередньо патчити `_persist_certificate`.

---

### FINDING A-05 ℹ️ INFO — `_run_python_engine` у `engines/wasm_bridge.py` — dead code path
**Функція:** `engines/wasm_bridge.py::_run_python_engine()` (~рядки 755-794)  
**Проблема:** Коментар у `run()` (~рядок 256) зазначає "CRITICAL FIX: Remove WASM fallback for small qubit counts" — стара N<10 WASM fallback видалена. `_run_python_engine` більше не викликається з `run()`.  
**Додатково:** Вона використовує `P = sin²(angle)`, `X = cos(angle)`, `Y = sin(angle)` — не cos²(2εθ) формулу.  
**Рекомендація:** Видалити як dead code.

---

## 4. ВІДСУТНЄ (missing vs roadmap + manifest)

### FINDING A-06 🔴 HIGH — `core/poincare_disk_metric.py` (production routing) не має прямих тестів
**Клас:** `core/poincare_disk_metric.py::PoincareDiskMetric`  
**Стан:** `test_poincare_engine.py` (41 тест) тестує `core/poincare_engine.py` (POC із НЕПРАВИЛЬНОЮ формулою exponential decay).  
**Підтверджено:** `tests/unit/test_poincare_engine.py` рядок 15: `from core.poincare_engine import (`  
**Production routing** (`PoincareDiskMetric`, формула tanh) — **нуль прямих тестів** у `tests/unit/`.  
Непряме покриття є через `_engine_shared.py` в `test_engine_shared.py` (40 тестів), але формула `tanh(log₂(N+1)/10)` не верифікується напряму у жодному тесті.

**Рекомендація:** Або перейменувати `test_poincare_engine.py` у `test_poincare_poc.py` і додати `test_poincare_disk_metric.py` для production класу, або переписати існуючий тест файл під `PoincareDiskMetric`.

---

### FINDING A-07 ℹ️ INFO — MANIFEST зазначає `linear_math_lib/certainty_wrapper.py` — реально там тільки decorator
**MANIFEST.md**: очікує `linear_math_lib/__init__.py`, `linear_math_lib/certainty_wrapper.py`.  
**Стан:** Обидва файли присутні ✅. Але `certainty_wrapper.py` — тільки `@mathematical_certainty` decorator без реальної математики. Не є критичним, але треба знати при розширенні.

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ З ІНШИМИ ВУЗЛАМИ

### РОЗРИВ 1 — Тест-файл ↔ production файл (Poincaré)
- `test_poincare_engine.py` → `core/poincare_engine.py` (POC)
- `api/routes/_engine_shared.py` → `core/poincare_disk_metric.py` (production)
- **Розрив:** тести не верифікують production routing клас

### РОЗРИВ 2 — `_precision_proof` ↔ `linear_math_lib`
- `api/routes/_engine_shared.py::_precision_proof()` → `linear_math_lib.linear_verification` (відсутній модуль)
- **Розрив:** завжди SHA-256 fallback; інтеграція holomisha Ψ precision в `_engine_shared.py` неактивна

### РОЗРИВ 3 — `calculate_amplitude_high_precision` ↔ certified pipeline
- `core/amplitude_engine.py::calculate_amplitude_high_precision` fallback → `1/sqrt(N)`
- `api/routes/synergy.py` → certified endpoints очікують cos²(2εθ)
- **Розрив:** якщо native extension недоступний — certified pipeline отримує неправильне значення

### РОЗРИВ 4 — `core/poincare_engine.py` ↔ `core/poincare_disk_metric.py` (naming confusion)
- Дві різні формули в двох файлах з однаковою тематикою
- Розробник може випадково заімпортувати неправильний файл

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Файл | Опис |
|----|-----------|------|------|
| A-01 | ⚠️ MEDIUM | `_engine_shared.py::_precision_proof` | `linear_math_lib.linear_verification` відсутній → завжди SHA-256 fallback |
| A-02 | ⚠️ LOW | `amplitude_engine.py::calculate_amplitude_high_precision` | Fallback = `1/sqrt(N)` замість cos²(2εθ) |
| A-03 | ℹ️ INFO | `core/poincare_engine.py` | POC файл не видалено, може плутати |
| A-04 | ℹ️ INFO | `synergy.py::_persist_certificate_stub` | Dead code stub |
| A-05 | ℹ️ INFO | `wasm_bridge.py::_run_python_engine` | Dead code, неправильна формула |
| A-06 | 🔴 HIGH | `test_poincare_engine.py` | Тестує POC файл, не production routing |
| A-07 | ℹ️ INFO | `linear_math_lib/certainty_wrapper.py` | Тільки decorator, не математика |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан. Математичне ядро (cos²(2εθ)) коректне і централізоване. Всі три engines присутні. holomisha 13 агентів підтверджено. INT-01..INT-06 pipeline функціональний.

**Критичні дії (до production release):**
1. **A-06**: Додати `test_poincare_disk_metric.py` або виправити `test_poincare_engine.py` — production routing клас не протестований напряму.
2. **A-01**: Або перенести `linear_math_lib.linear_verification` в головне репо, або відкрито задокументувати що precision proof = SHA-256 only (не holomisha Ψ) у main API.
3. **A-02**: Виправити fallback у `calculate_amplitude_high_precision` → `compute_amplitude_stable()`.
