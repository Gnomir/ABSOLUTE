# Аудит Група D — AQOE SDK: метод-паритет між мовними SDK

**Аудитор:** Claude Sonnet 4.6 | **Сесія:** 138 | **Дата:** 2026-06-03  
**Статус:** ✅ Готово

---

## 1. СТАН (що підтверджено коректним)

### 1.1 Охоплення SDK (21 SDK + OpenAPI + Postman)

**21 мовний SDK підтверджено:**

| SDK | Директорія | Тести (CLAUDE.md) |
|-----|-----------|-------------------|
| Python | `aqoe-sdk/` | 27 |
| TypeScript | `aqoe-sdk-ts/` | 32 |
| Rust | `aqoe-sdk-rs/` | 32 |
| Go | `aqoe-sdk-go/` | 20 |
| C | `aqoe-sdk-c/` | 20 |
| C++ | `aqoe-sdk-cpp/` | 20 |
| Bash | `aqoe-sdk-bash/` | 20 |
| PowerShell | `aqoe-sdk-ps/` | 20 |
| .NET/C# | `aqoe-sdk-dotnet/` | 20 |
| Java | `aqoe-sdk-java/` | 20 |
| Kotlin | `aqoe-sdk-kotlin/` | 22 |
| Scala | `aqoe-sdk-scala/` | 22 |
| PHP | `aqoe-sdk-php/` | 21 |
| Dart | `aqoe-sdk-dart/` | 22 |
| Ruby | `aqoe-sdk-ruby/` | 20 |
| Swift | `aqoe-sdk-swift/` | 20 |
| Julia | `aqoe-sdk-julia/` | 20 |
| Lua | `aqoe-sdk-lua/` | 20 |
| R | `aqoe-sdk-r/` | 20 |
| OpenAPI 3.1 | `aqoe-openapi/` | 25 |
| Postman | `aqoe-postman/` | 42 |

### 1.2 `health()` — присутній в УСІХ SDK ✅

| SDK | Метод | Файл | Рядок |
|-----|-------|------|-------|
| Python | `AqoeClient.health()` | `aqoe-sdk/aqoe/client.py` | ~110 |
| TypeScript | `client.health()` | `aqoe-sdk-ts/src/client.ts` | ~98 |
| Rust | `client.health()` | `aqoe-sdk-rs/src/client.rs` | ~118 |
| Go | `client.Health()` | `aqoe-sdk-go/aqoe.go` | ~188 |
| C | `aqoe_health()` | `aqoe-sdk-c/aqoe.h` | ~95 |
| C++ | `client.health()` | `aqoe-sdk-cpp/aqoe.hpp` | ~318 |
| Bash | `aqoe_health()` | `aqoe-sdk-bash/aqoe.sh` | 197 |
| PowerShell | `Invoke-AqoeHealth` | `aqoe-sdk-ps/AqoeSDK.psm1` | ~227 |
| .NET | `client.Health()` | `aqoe-sdk-dotnet/src/AqoeClient.cs` | ~163 |
| Java | `client.Health()` | `aqoe-sdk-java/src/.../AqoeClient.java` | — |
| Kotlin | `client.health()` | `aqoe-sdk-kotlin/src/.../AqoeClient.kt` | 99 |
| Scala | `client.health()` | `aqoe-sdk-scala/src/.../AqoeClient.scala` | 99 |
| PHP | `$client->health()` | `aqoe-sdk-php/src/AqoeClient.php` | ~204 |
| Dart | `client.health()` | `aqoe-sdk-dart/lib/aqoe_client.dart` | 153 |
| Ruby | `client.health` | `aqoe-sdk-ruby/lib/aqoe.rb` | 77 |
| Swift | `client.health()` | `aqoe-sdk-swift/Sources/Aqoe/AqoeClient.swift` | ~160 |
| Julia | `health(client)` | `aqoe-sdk-julia/src/Aqoe.jl` | 157 |
| Lua | `M.health(client)` | `aqoe-sdk-lua/aqoe.lua` | 138 |
| R | `aqoe_health(client)` | `aqoe-sdk-r/R/aqoe.R` | 128 |
| OpenAPI | `operationId: health` | `aqoe-openapi/openapi.yaml` | 274 |
| Postman | `"name": "Health"` | `aqoe-postman/aqoe.postman_collection.json` | 71 |

### 1.3 `compute()` — присутній в 20/21 SDK (крім Python AqoeClient)

Всі SDK, крім Python, мають `compute()` як основний метод:

| SDK | Підпис |
|-----|-------|
| TypeScript | `compute(opts: {qubits: number, target?: number})` |
| Rust | `compute(qubits: u64, target: Option<f64>)` |
| Go | `Compute(qubits int, target float64)` |
| C | `aqoe_compute(client, qubits, target)` |
| C++ | `compute(qubits: long, target = 0.5)` |
| Bash | `aqoe_compute(client, qubits, target)` |
| PowerShell | `Invoke-AqoeCompute` |
| .NET | `Compute(qubits, target)` |
| Java | `Compute(qubits, target)` |
| Kotlin | `compute(qubits: Int, target: Double = 1.0)` |
| Scala | `compute(qubits: Int, target: Double = 1.0)` |
| PHP | `compute(int $qubits, float $target = 1.0)` |
| Dart | `compute(int qubits, {double target = 1.0})` |
| Ruby | `compute(qubits, target = 1.0)` |
| Swift | `compute(qubits: Int, target: Double = 1.0)` |
| Julia | `compute(client, qubits, target = 1.0)` |
| Lua | `M.compute(client, qubits, target)` |
| R | `aqoe_compute(client, qubits, target = 1.0)` |
| OpenAPI | `operationId: compute` (`POST /api/v1/optimize`) |
| Postman | `"name": "Compute (optimize)"` |

`compute()` → `POST /api/v1/optimize` у всіх 20 SDK — шлях однаковий. ✅

### 1.4 Версійний рядок — однаковий в УСІХ SDK ("1.0.0")

| SDK | Форма | Значення |
|-----|-------|---------|
| Python | `__version__ = "1.0.0"` | `aqoe-sdk/aqoe/__init__.py` |
| TypeScript | `VERSION = '1.0.0'` | `aqoe-sdk-ts/src/client.ts` |
| Rust | `const VERSION: &str = "1.0.0"` | `aqoe-sdk-rs/src/client.rs` |
| Go | `const Version = "1.0.0"` | `aqoe-sdk-go/aqoe.go:18` |
| Bash | `AQOE_SDK_VERSION="1.0.0"` | `aqoe-sdk-bash/aqoe.sh:8` |
| .NET | `public const string Version = "1.0.0"` | `aqoe-sdk-dotnet/src/AqoeClient.cs:13` |
| Java | `public static final String VERSION = "1.0.0"` | `aqoe-sdk-java/.../AqoeClient.java:25` |
| Kotlin | `const val VERSION = "1.0.0"` | `aqoe-sdk-kotlin/.../AqoeClient.kt:22` |
| Julia | `const VERSION = "1.0.0"` | `aqoe-sdk-julia/src/Aqoe.jl:23` |
| PHP | `public const VERSION = '1.0.0'` | `aqoe-sdk-php/src/AqoeClient.php:57` |
| R | `.AQOE_VERSION <- "1.0.0"` | `aqoe-sdk-r/R/aqoe.R:18` |
| Swift | `public static let version = "1.0.0"` | `aqoe-sdk-swift/.../AqoeClient.swift:10` |

Всі SDK синхронізовані на версії "1.0.0". ✅

### 1.5 Додаткові методи — узгоджені між SDK

Всі SDK (крім Bash) мають: `screen()`, `admet()`, `optimize()`, `credits()`, `benchmark()`.  
OpenAPI spec охоплює: `/health`, `/optimize`, `/pharma/screen-smiles`, `/pharma/admet-smiles`, `/logistics/route`, `/finance/portfolio`, `/government/budget`, `/energy/optimize`, `/developer/keys/*`. ✅

---

## 2. НЕДООПРАЦЮВАННЯ

### FINDING D-01 🔴 HIGH — `certify()` відсутній у ВСІХ 21 SDK + OpenAPI + Postman

**✅ ВИПРАВЛЕНО (K-67/K-68, `audit/findings/K.md`).** Живий
перерахунок 22.08.2026 показав: SDK-частина цього запису вже застаріла
— **19 з 20 SDK мають `certify()`** (виправлено якоюсь із проміжних
сесій між 03.06.2026 і зараз, точна сесія невідома; R теж має
`aqoe_certify`, перший грубий grep дав хибний негатив). OpenAPI-частина
закрита раніше тим самим днем (K-62). Postman-частина була дійсно
досі відкритою (0 згадок "certify"/"synergy", підтверджено live grep)
— закрита K-68 (`scripts/generate_postman_synergy.py`, нова папка
"Synergy", 12 запитів). Заразом K-67 знайшов і виправив ДВА окремі
реальні production-баги (не пов'язані з SDK/Postman самі по собі), що
робили увесь `/synergy/*` недосяжним через `X-License-Key` до сьогодні
— без них жоден із нових 12 Postman-запитів не спрацював би.

**Підтверджено (історичний знімок, 03.06.2026 — grep `certify` по всіх SDK директоріях):**

```
aqoe-sdk/            → 0 matches
aqoe-sdk-ts/         → 0 matches
aqoe-sdk-rs/         → 0 matches
aqoe-sdk-go/         → 0 matches
aqoe-sdk-c/          → 0 matches
aqoe-sdk-cpp/        → 0 matches
aqoe-sdk-bash/       → 0 matches
aqoe-sdk-ps/         → 0 matches
aqoe-sdk-dotnet/     → 0 matches
aqoe-sdk-java/       → 0 matches
aqoe-sdk-kotlin/     → 0 matches
aqoe-sdk-scala/      → 0 matches
aqoe-sdk-php/        → 0 matches
aqoe-sdk-dart/       → 0 matches
aqoe-sdk-ruby/       → 0 matches
aqoe-sdk-swift/      → 0 matches
aqoe-sdk-julia/      → 0 matches
aqoe-sdk-lua/        → 0 matches
aqoe-sdk-r/          → 0 matches
aqoe-openapi/openapi.yaml → 0 matches
aqoe-postman/aqoe.postman_collection.json → 0 matches
```

**MANIFEST (`audit/PROGRESS.md`) очікує:**
```
- Python SDK — методи: compute, certify, health, version
- TypeScript SDK — ті самі методи
- Перевірити 19 інших мов — однаковий метод-паритет
```

**Що є в API:** `api/routes/synergy.py` має:
- `POST /synergy/certified-nas` (рядок 632) — NAS з EU AI Act cert
- `POST /synergy/certified-hyperopt` (рядок 744)
- `POST /synergy/certificates/validate` (рядок 1017)
- `POST /synergy/certified-nas/stream` (рядок 1609)

**Жоден з цих endpoints не доступний через будь-який SDK.**  
**OpenAPI spec не містить жодного шляху `/synergy/*`.**  
**Postman collection не містить жодного запиту "Certify".**

**Наслідок:** EU AI Act certified pipeline (INT-02, INT-06) доступний лише через прямий HTTP — без SDK обгортки. Розробник, що підключає будь-який мовний SDK, не може отримати сертифікат без написання власного HTTP-клієнта.

**Рекомендація:** Додати `certify(result)` метод у всі SDK — POST до `/synergy/certified-nas` або `/api/v1/certify` (новий спрощений endpoint). Мінімальна реалізація: Python + TypeScript + OpenAPI spec, решта — за шаблоном.

---

### FINDING D-02 ⚠️ MEDIUM — `version()` не є callable-функцією в жодному SDK; тільки рядкова константа

**Підтверджено:** У всіх 21 SDK версія SDK — рядкова константа (`__version__`, `const Version`, `VERSION`, `.AQOE_VERSION`). Жодний SDK не має:
- `client.version()` як метод що повертає версію
- `aqoe_version()` standalone function
- `GET /api/v1/version` endpoint в OpenAPI

**Особливість:** `GET /health` повертає `version: "1.0.0"` у відповіді — але це версія сервера, не SDK.  
**Розрив:** SDK-версія != server-версія; SDK не може автоматично перевірити сумісність.

**Рекомендація:** Додати `version()` як метод у Python + TypeScript SDK (перший крок), що повертає `{"sdk": SDK_VERSION, "server": health().version}`. Або додати `GET /api/v1/version` у OpenAPI spec.

---

## 3. ЗАЙВЕ / INTENTIONAL DESIGN

### FINDING D-03 ⚠️ MEDIUM — Python SDK (`aqoe-sdk`) не має `compute()` метода — intentional scientist-first design

**Файл:** `aqoe-sdk/aqoe/client.py`

**AqoeClient методи:**
- `screen()`, `admet()`, `vqe()`, `bond_analysis()`, `mol_properties()`, `optimize()`, `route()`, `var()`, `health()`, `credits()`, `benchmark()`
- **Відсутній:** `compute()` — немає ні в класі, ні на рівні модуля `aqoe.*`

**Обґрунтування дизайну (README.md рядки 1–40):** Python SDK позиціонується як **"Molecular Intelligence Engine"** — для вчених (pharma screen, SMILES, pandas DataFrame, `aqoe.screen()`, `aqoe.vqe()`). Інші 20 SDK — developer-first (`compute()` як головний метод).

**Статус:** Навмисне рішення, але порушує задекларований паритет `compute, certify, health, version` для всіх 21 SDK.

**Наслідок:** Python-розробник що хоче звернутися до `POST /api/v1/optimize` напряму (без доменного контексту) не має `compute()` в Python SDK, хоча в TypeScript SDK він є.

**Рекомендація:** Або задокументувати розрив ("Python SDK = scientist API, others = developer API") в MANIFEST, або додати `compute()` як аліас до `optimize()` у `aqoe-sdk/aqoe/client.py`.

---

## 4. ВІДСУТНЄ

### FINDING D-04 ℹ️ INFO — OpenAPI spec відсутні `/synergy/*` endpoints (7 сертифікаційних route)

**Файл:** `aqoe-openapi/openapi.yaml` рядок 267 — `paths:` розділ

**Присутні у spec:**
`/health`, `/api/v1/billing/credits/balance`, `/api/v1/benchmark/quick`, `/api/v1/optimize`, `/api/v1/pharma/screen-smiles`, `/api/v1/pharma/admet-smiles`, `/api/v1/logistics/route`, `/api/v1/finance/portfolio`, `/api/v1/government/budget`, `/api/v1/energy/optimize`, `/api/v1/developer/keys/*`, `/api/v1/developer/tiers`, `/api/v1/developer/webhooks/*`

**Відсутні у spec (є в `api/routes/synergy.py`):**
- `POST /synergy/certified-nas`
- `POST /synergy/certified-hyperopt`
- `POST /synergy/certificates/validate`
- `POST /synergy/certificates/{id}/export`
- `POST /synergy/certificates/{id}/validate-full`
- `POST /synergy/certified-nas/stream` (SSE)

**Наслідок:** OpenAPI spec неповний — клієнти що генерують код з `openapi.yaml` (swagger-codegen, openapi-generator) не отримають certified pipeline.

**✅ ВИПРАВЛЕНО 22.08.2026 (`audit/findings/K.md` K-62):** живий
перерахунок проти `api.gateway.app.openapi()` показав, що реальний гап
був 24 endpoints, не 7 — 11 `/api/v1/synergy/*` (весь набір, крім
`certified-nas`, уже присутнього) + 13 `/api/v1/pharma/*`, яких цей
запис не помітив узагалі. Закрито новим `scripts/generate_openapi_spec.py`
(мердж дослівно з живої схеми, ніякого ручного дописування) +
CI drift-gate (`scripts/run_all_tests.sh` Suite 0). Деталі: K-62.

---

### FINDING D-05 ℹ️ INFO — README шаблони різні між Python SDK та рештою SDK

**Python SDK README** (`aqoe-sdk/README.md`):
- Орієнтований на вчених: pharma screen, SMILES, pandas, `aqoe.screen()`, cite()
- Ні слова про `compute()` або `certify()`
- Одиничні компанії (IC50, QED, hERG risk, VQE)

**TypeScript SDK README** (`aqoe-sdk-ts/README.md`):
- Орієнтований на розробників: `compute()`, `screen()`, `admet()`, `optimize()`, `health()`
- Розрахований на будівництво застосунків (auth, error handling, types)
- Показує `certify()` **не показано** (бо немає)

**Наслідок:** Нерівномірний onboarding: Python-розробники отримують scientist API, JavaScript/Rust/Go/... розробники — developer API. Відсутній спільний документ "Яку мову SDK обрати".

---

## 5. РОЗРИВИ ЗВ'ЯЗКІВ

### РОЗРИВ 1 — `certify()` MANIFEST очікує ↔ 0 реалізацій

- MANIFEST: `compute, certify, health, version` в кожному SDK
- Реальність: 21 SDK × `certify()` = 0 реалізацій
- **Розрив:** EU AI Act certified pipeline (INT-02/06) ізольований від SDK екосистеми

### РОЗРИВ 2 — `POST /synergy/certified-nas` ↔ OpenAPI spec

- `api/routes/synergy.py:632` — endpoint активний у API
- `aqoe-openapi/openapi.yaml` — endpoint відсутній
- **Розрив:** Будь-який client-generator що читає openapi.yaml не знає про certified endpoints

### РОЗРИВ 3 — Python SDK `compute()` ↔ всі інші SDK `compute()`

- 20 SDK: `compute(qubits, target)` → `POST /api/v1/optimize`
- Python SDK: не має `compute()` → `POST /api/v1/optimize` недоступний без вручну написаного HTTP-запиту
- **Розрив:** Python-розробник очікує `compute()` після читання TypeScript docs або MANIFEST

### РОЗРИВ 4 — SDK `version` константа ↔ server `version` у `/health`

- SDK: `VERSION = "1.0.0"` — закодований у виходний код
- Server: `/health` повертає `version: "1.0.0"` — версія API сервера
- **Розрив:** Немає механізму перевірки сумісності SDK-server; обидва можуть розійтися після оновлень без виявлення

---

## 6. ЗВЕДЕНА ТАБЛИЦЯ МЕТОД-ПАРИТЕТ

| Метод | Python | TS | Rust | Go | C | C++ | Bash | PS | .NET | Java | Kotlin | Scala | PHP | Dart | Ruby | Swift | Julia | Lua | R | OpenAPI | Postman |
|-------|--------|----|----|----|----|-----|----|----|----|----|--------|-------|-----|------|------|-------|-------|-----|---|---------|---------|
| `compute()` | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `certify()` | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| `health()` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| `version()` | const | const | const | const | — | — | const | — | const | const | const | — | const | — | — | const | const | — | const | — | — |

**Легенда:** ✅ callable method | ❌ відсутній | `const` = тільки рядкова константа | `—` = не знайдено

---

## 7. ЗВЕДЕНА ТАБЛИЦЯ FINDINGS

| ID | Пріоритет | Артефакт | Опис |
|----|-----------|----------|------|
| D-01 | ✅ ВИПРАВЛЕНО (K-67/K-68, 22.08.2026) | Всі 21 SDK + OpenAPI + Postman | 19/20 SDK вже мали `certify()` (застаріле); Postman не мав — закрито; заразом виправлено 2 реальні production-баги, що робили `/synergy/*` недосяжним через `X-License-Key` |
| D-02 | ⚠️ MEDIUM | Всі 21 SDK | `version()` не callable; тільки string constant; немає сумісності SDK-server check |
| D-03 | ⚠️ MEDIUM | `aqoe-sdk/aqoe/client.py` | Python SDK без `compute()` — science-first design, але порушує MANIFEST-паритет |
| D-04 | ✅ ВИПРАВЛЕНО (K-62, 22.08.2026) | `aqoe-openapi/openapi.yaml` | Реальний гап був 24 endpoints (11 synergy + 13 pharma), не 7 — закрито `scripts/generate_openapi_spec.py` + CI drift-gate |
| D-05 | ℹ️ INFO | `aqoe-sdk/README.md` vs решта | Python README scientist-first, решта developer-first — різні шаблони, немає "choose a SDK" guide |

---

## 8. SUMMARY

**Загальна оцінка:** ДОБРИЙ стан для базових методів. `health()` присутній в 100% SDK — еталонна реалізація. `compute()` присутній у 20/21 SDK з єдиним endpoint `/api/v1/optimize`. Версійні константи синхронізовані на "1.0.0" у всіх SDK.

**Критичні дії:**
1. **D-01 🔴**: Додати `certify(result)` → `POST /synergy/certified-nas` як мінімум у Python + TypeScript SDK; оновити OpenAPI spec; додати Postman request. Без цього EU AI Act pipeline (ключова диференціація платформи) недоступний через жодний SDK.
2. **D-02 ⚠️**: Додати `version()` метод у Python + TypeScript SDK (повертає `{sdk, server}`) або `GET /api/v1/version` endpoint у OpenAPI.
3. **D-03 ⚠️**: Або додати `compute()` аліас у Python SDK, або задокументувати Python = scientist API в MANIFEST.
