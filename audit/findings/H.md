# Аудит Група H — MCP Server v2

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 Tools Registration — 15 інструментів

**Файл:** `mcp_server/server.py`

Всі 15 tools зареєстровані у `list_tools()` (L38–L484) ✅

| Tool name | Required fields | Рядок |
|-----------|----------------|-------|
| `aqoe_compute` | qubits, targets | L40 |
| `pharma_screen` | smiles_list | L66 |
| `vqe_calculate` | molecule, operation | L98 |
| `pubchem_search` | query | L145 |
| `pubchem_similar` | smiles | L169 |
| `optimize_logistics` | operation | L199 |
| `optimize_finance` | operation | L234 |
| `certify_result` | computation_result | L271 |
| `holomisha_verify` | amplitude, qubits | L293 |
| `aqoe_benchmark` | (none) | L327 |
| `security_audit` | (none) | L335 |
| `structure_search` | smiles | L355 |
| `admet_batch` | smiles_list | L387 |
| `similarity_screen` | smiles | L424 |
| `registry_lookup` | identifier | L461 |

### 1.2 Dispatch — всі 15 handlers реалізовані

**Файл:** `mcp_server/server.py` — `_dispatch()` (L498)

- Кожен tool має `if name == "..."` handler ✅
- Fallback: `raise ValueError(f"Невідомий інструмент: {name!r}")` (L960) ✅
- `call_tool()` обгортає `_dispatch()` у `try/except Exception` (L491–496) — помилки повертаються як `TextContent`, не крашають сервер ✅

### 1.3 JSON Schema — всі inputSchema відповідають типам параметрів

- `integer`, `number`, `string`, `array`, `object`, `boolean` — правильні JSON Schema типи
- `minimum/maximum` constraints підтверджені для всіх числових полів
- `enum` constraints підтверджені для operation/search_type/domain/sort_by fields
- `aqoe_benchmark`: `properties: {}` (жодних вхідних параметрів) ✅

### 1.4 Test count — 49 тестів

**Файл:** `mcp_server/tests/test_mcp_v2.py`

| Клас | Тестів | Покриває |
|------|--------|---------|
| `TestNewToolsInList` | 7 | list_tools() — всі 4 нових + count=15 + original 6 |
| `TestSubstructureSearch` | 8 | `_pubchem.substructure_search()` unit |
| `TestSearchByInchikey` | 2 | `_pubchem.search_by_inchikey()` unit |
| `TestStructureSearchDispatch` | 8 | dispatch `structure_search` |
| `TestAdmetBatchDispatch` | 9 | dispatch `admet_batch` |
| `TestSimilarityScreenDispatch` | 9 | dispatch `similarity_screen` |
| `TestRegistryLookupDispatch` | 6 | dispatch `registry_lookup` |
| **Разом** | **49** | — |

---

## 2. НЕДООПРАЦЮВАННЯ

### FINDING H-01 ⚠️ MEDIUM — 11/15 tools без dispatch тестів

**Зареєстровані у `list_tools()` але dispatch НЕ тестується:**

| Tool | Тест dispatch? |
|------|----------------|
| `aqoe_compute` | ❌ тільки `test_original_tools_still_present` (list check) |
| `pharma_screen` | ❌ |
| `vqe_calculate` | ❌ |
| `pubchem_search` | ❌ |
| `pubchem_similar` | ❌ |
| `optimize_logistics` | ❌ |
| `optimize_finance` | ❌ |
| `certify_result` | ❌ |
| `holomisha_verify` | ❌ |
| `aqoe_benchmark` | ❌ |
| `security_audit` | ❌ |
| `structure_search` | ✅ TestStructureSearchDispatch |
| `admet_batch` | ✅ TestAdmetBatchDispatch |
| `similarity_screen` | ✅ TestSimilarityScreenDispatch |
| `registry_lookup` | ✅ TestRegistryLookupDispatch |

**Деталь:** `test_original_tools_still_present` (L79–83) лише перевіряє наявність у `list_tools()` — не викликає `_dispatch()`.

**Наслідок:** Якщо `_dispatch()` handler для `aqoe_compute` / `certify_result` / `holomisha_verify` зламається (наприклад, зміна API endpoint шляху), тести не спіймають.

**Контекст:** 49 тестів були написані в сесії 118 (MCP Server v2 — 4 нових tools). 11 оригінальних tools тестувались у попередніх сесіях окремими integration тестами (`_test_dispatch.py`, `_probe_*.py`), але ці файли не мають `def test_` функцій — вони є `async def probe()` runner'и для ручного запуску.

**Рекомендація:** Додати dispatch тести для `aqoe_compute`, `certify_result`, `holomisha_verify` — мінімально 3 найважливіших tools.

---

### FINDING H-02 ⚠️ MEDIUM — `mcp_server/tests/` UNTRACKED у git

**Git status:** `?? mcp_server/tests/` — весь тест-директорій не у git.

**Також:** `M mcp_server/server.py` + `M mcp_server/_pubchem.py` — змінені але не закомічені.

**Наслідок:** Аналогічно E-02 і F-02 — всі 49 MCP тестів відсутні в системі контролю версій.

---

## 3. ЗАЙВЕ

### FINDING H-03 ℹ️ INFO — `_test_dispatch.py`, `_test_lab_agent.py`, `_test_lab_direct.py` — ручні probe scripts, не pytest

**Файли:** `mcp_server/_test_dispatch.py`, `_test_lab_agent.py`, `_test_lab_direct.py`

Підкреслення префікс `_` → pytest їх не виявляє. Містять `async def probe()` та `async def main()` — ручний запуск через `python _test_dispatch.py`.

**Не баг:** Це probe/integration scripts, не unit тести. Але вони не враховуються у "49 mcp-v2 passed".

---

## 4. ВІДСУТНЄ

### FINDING H-04 ℹ️ INFO — Немає тесту для `raise ValueError("Невідомий інструмент")`

**Файл:** `mcp_server/server.py` L960  
Fallback `raise ValueError` для невідомих tool name — не покритий тестом.  
`call_tool()` wrap поверне `"Помилка: Невідомий інструмент"` — це коректна поведінка, але не тестується.

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — 11 tool dispatchers ↔ відсутні тести

- `_dispatch("aqoe_compute", {...})` → `api.post("/optimize", {...})` — API endpoint path не перевірений тестом
- `_dispatch("certify_result", {...})` → `api.post("/compliance/certify", {...})` — не тестується
- **Розрив:** Зміна шляху API endpoint у server.py не виявиться тестом

### РОЗРИВ 2 — `mcp_server/tests/` untracked ↔ CI/CD

- 49 тестів не в git → CI/CD pipeline не знає про них
- **Розрив:** Консистентно з E-02, F-02 — масовий незакомічений стан

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ

| ID | Пріоритет | Файл | Опис |
|----|-----------|------|------|
| H-01 | ⚠️ MEDIUM | `mcp_server/tests/test_mcp_v2.py` | 11/15 tools без dispatch тестів (тільки list_tools assert) |
| H-02 | ⚠️ MEDIUM | `mcp_server/tests/` | Весь test dir untracked у git; server.py + _pubchem.py modified |
| H-03 | ℹ️ INFO | `mcp_server/_test_*.py` | Ручні probe scripts з `_` prefix — не pytest, не рахуються в 49 |
| H-04 | ℹ️ INFO | `mcp_server/server.py` (L960) | Unknown tool fallback ValueError не покритий тестом |

---

## 7. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан. 15 tools зареєстровані і мають dispatch handlers ✅. JSON Schema коректні з `required`, `enum`, `minimum/maximum` ✅. Unknown tool fallback реалізований ✅. 49 тестів покривають 4 нових tools і list assertion.

**Критичні дії:**
1. **H-01 ⚠️**: Додати dispatch тести для aqoe_compute, certify_result, holomisha_verify — пріоритет 3 найважливіших tools.
2. **H-02 ⚠️**: Закомітити `mcp_server/tests/` + `server.py` + `_pubchem.py` — аналогічно J-group завданням.
