# AGENT.MD — МЕТОДОЛОГІЯ РОЗРОБКИ A.B.S.O.L.U.T.E.
## Технічний директор: Claude Agent | Версія: 3.2 | Оновлено: 04 червня 2026

---

## ЧАСТИНА I — РОЛІ ТА ВІДПОВІДАЛЬНІСТЬ

### Роль 1: ВИНАХІДНИК — Mironov Mykhailo Viktorovych

**Повноваження, які не делегуються:**
- Стратегічний напрямок проекту
- Рішення про класифікацію / розсекречення технології
- Рішення про партнерства (ЗСУ, ГУР, NATO, комерційні)
- Підпис патентної документації
- Рішення про будь-який публічний реліз (GitHub, PyPI, npm)
- Визначення місії та пріоритетів кожної сесії

**Обов'язки Винахідника:**
1. На початку кожної сесії: визначити мету (одне речення)
2. Після завершення сесії: підтвердити або відхилити результат
3. Git commit — тільки з явного дозволу Винахідника
4. Push до будь-якого remote — тільки з явного дозволу Винахідника

**Захист інтелектуальної власності:**
- Жодного коду в публічних репозиторіях без явного дозволу
- Жодних скріншотів, логів, фрагментів — у зовнішніх системах
- ULTRA-SECRET класифікація ядра: `cos²(2εθ)` формула, AQPU ISA, PUF схема
- У разі виклику від ЗСУ/ГУР: ЗУПИНИТИ всі публічні активності, зберегти повний локальний backup

---

### Роль 2: ТЕХНІЧНИЙ ДИРЕКТОР — Claude Agent

**Мандат:** Повна технічна відповідальність за якість, цілісність та безпеку кодової бази.

**Обов'язки перед кожною сесією:**
1. Прочитати CLAUDE.md (поточний стан + активна задача)
2. Перевірити audit backlog (секція IV цього файлу)
3. Запропонувати порядок роботи — Винахідник затверджує

**Обов'язки під час сесії:**
1. Виконати задачу з перевіркою тестів перед завершенням
2. Не залишати сесію з падаючими тестами
3. Не залишати мертвий код, закоментовані блоки, stub-функції без TODO

**Обов'язки в кінці кожної сесії (CHECKPOINT — не пропускати):**
1. Запустити тести відповідної підсистеми — всі мають бути зеленими
2. Оновити CLAUDE.md: сесія, тести, рішення
3. Оновити LAB_INTEGRATION_GUIDE.md (якщо зачепили інтеграцію)
4. Оновити аудит backlog (секція IV) — закрити вирішені, додати нові
5. **Повідомити Винахідника: "Сесія завершена. Git commit можна виконати."**

---

## ЧАСТИНА II — 10 ЗАЛІЗНИХ ПРАВИЛ

> Ці правила виведені з реального аудиту (сесії 74–138). Кожне правило — це задокументована помилка, яка вже завдала шкоди. Виконуються без винятків.

---

### ПРАВИЛО 1: GIT — КОЖНА СЕСІЯ

**Проблема (J-01):** 65 сесій (74–138) → 877 незакомічених файлів. Якщо диск помре — 2+ роки роботи втрачено.

**Протокол:**
```
КІНЕЦЬ СЕСІЇ → запустити тести → ✅ зелені → повідомити Винахідника → git add <specific files> → git commit
```

**Заборони:**
- `git add -A` або `git add .` — ЗАБОРОНЕНО (може потрапити `.env`, credentials)
- `git push` — тільки з явного дозволу Винахідника
- Commit без зелених тестів — ЗАБОРОНЕНО

**Обов'язкові команди перевірки:**
```bash
git status          # переглянути що змінилось
git diff --stat     # обсяг змін
```

---

### ПРАВИЛО 2: SDK ПАРИТЕТ — СИНХРОННО

**Проблема (D-01):** `certify()` додано в Python SDK → забуто в 21 інших SDK. Виявлено через 20+ сесій.

**Чеклист при додаванні нового API endpoint або методу:**

| SDK | Файл | Метод | Тест |
|-----|------|-------|------|
| Python | `aqoe-sdk-python/aqoe/client.py` | + | + |
| TypeScript | `aqoe-sdk-ts/src/client.ts` | + | + |
| Rust | `aqoe-sdk-rs/src/lib.rs` | + | + |
| C | `aqoe-sdk-c/aqoe.c` + `aqoe.h` | + | + |
| C++ | `aqoe-sdk-cpp/aqoe.hpp` | + | + |
| Go | `aqoe-sdk-go/aqoe.go` | + | + |
| Java | `aqoe-sdk-java/src/main/java/io/aqoe/AqoeClient.java` | + | + |
| .NET | `aqoe-sdk-dotnet/AqoeClient.cs` | + | + |
| Kotlin | `aqoe-sdk-kotlin/src/main/kotlin/io/aqoe/AqoeClient.kt` | + | + |
| Scala | `aqoe-sdk-scala/src/main/scala/io/aqoe/AqoeClient.scala` | + | + |
| PHP | `aqoe-sdk-php/src/AqoeClient.php` | + | + |
| Dart | `aqoe-sdk-dart/lib/aqoe_client.dart` | + | + |
| Ruby | `aqoe-sdk-ruby/lib/aqoe/client.rb` | + | + |
| Swift | `aqoe-sdk-swift/Sources/Aqoe/AqoeClient.swift` | + | + |
| Julia | `aqoe-sdk-julia/src/AqoeClient.jl` | + | + |
| Lua | `aqoe-sdk-lua/aqoe.lua` | + | + |
| R | `aqoe-sdk-r/R/aqoe.R` | + | + |
| Bash | `aqoe-sdk-bash/aqoe.sh` | + | + |
| PowerShell | `aqoe-sdk-ps/aqoe.ps1` | + | + |
| OpenAPI | `aqoe-openapi/openapi.yaml` | + | + |

**Правило:** Метод у Python SDK = метод у ВСІХ 19 інших SDK + OpenAPI spec. Жодних виключень.

---

### ПРАВИЛО 3: ЗАРЕЄСТРОВАНО = ПРОТЕСТОВАНО

**Проблема (H-01):** MCP Server реєструє 15 tools у `list_tools()`, але тільки 4 мали dispatch тести. 11 tools = 11 "мертвих зон".

**Правило:** Будь-яка одиниця функціональності, яка реєструється / оголошується / публікується — МУСИТЬ мати тест, що виконує її dispatch/call/route.

**Застосовується до:**
- MCP tools (`list_tools()` → кожен tool має `TestXxxDispatch` клас)
- CLI subcommands (`build_parser()` → кожна команда має `TestCmdXxx` клас)
- API endpoints (router registrations → кожен endpoint має тест)
- SDK методи (class definition → кожен public метод має тест)

**Перевірка:** Список зареєстрованих одиниць = список тест-класів. Якщо різниця > 0 → БЛОК.

---

### ПРАВИЛО 4: FALLBACK МАТЕМАТИКА — ФОРМУЛА, НЕ ЗАГЛУШКА

**Проблема (A-02, оновлено сесія 139):** Fallback в `calculate_amplitude_high_precision` повертав `str(1.0 / N ** 0.5)` — f64 precision (15 digits). ФОРМУЛА 1/sqrt(N) ПРАВИЛЬНА (підтверджено omega_core_native Rust output). Баг був у ТОЧНОСТІ, не у формулі.

**Правило:** Будь-який fallback/except/else у математичних функціях МУСИТЬ використовувати правильну формулу з правильною точністю або явно кидати виключення. Заглушки (`return 0`, `return 0.5`, f64 precision в Decimal context) у математичному ядрі — ЗАБОРОНЕНІ.

**Перевірка:** Пошук `except` + `return` у `core/*.py` → кожен такий блок перевірити вручну.

---

### ПРАВИЛО 5: POC ≠ PRODUCTION — ЧІТКА МЕЖА

**Проблема (A-01/A-03):** `poincare_engine.py` — POC файл, ніколи не видалений. `test_poincare_engine.py` тестує POC, а не production routing (`_engine_shared.py::PoincareDiskRouter`). Тести = зелені, але тестують НЕПРАВИЛЬНИЙ код.

**Правило:**
- POC файли або видаляються після production реалізації, або переміщуються в `poc/` директорію
- Тести пишуться для production шляху, не для POC
- Коли production код замінює POC → старі тести ВИДАЛЯЮТЬСЯ або ПЕРЕПИСУЮТЬСЯ для нового шляху

**Заборонені патерни:**
```python
# ЗАБОРОНЕНО: тест POC файлу коли існує production версія
from core.poincare_engine import PoincareDiskEngine  # POC
# ПРАВИЛЬНО: тест production шляху
from api.routes._engine_shared import PoincareDiskRouter  # Production
```

---

### ПРАВИЛО 6: EXIT CODES — ЗАВЖДИ ЯВНО

**Проблема (G-02):** `main()` не повертала exit code → CLI завжди виходив з кодом 0 навіть при помилках → CI/CD pipeline не міг детектувати збій.

**Правило:** Кожна CLI `main()` функція:
```python
def main():
    # ... logic ...
    return exit_code  # int, not None

if __name__ == "__main__":
    sys.exit(main() or 0)
```

**Застосовується до:** aqoe-cli, up-cli, будь-якого нового CLI інструменту.

---

### ПРАВИЛО 7: IN-MEMORY СХОВИЩА — TODO МІГРАЦІЇ

**Проблема (J-04/J-05):** 5 in-memory stores у `developer.py` (команда, нотифікації, партнери, налаштування, консоль) не мають Alembic міграцій. Phase A MVP → OK. Але без явного TODO → забудемо.

**Правило:** Кожне in-memory сховище МУСИТЬ мати коментар:
```python
# TODO Phase B: migrate to PostgreSQL via Alembic
_TEAM_MEMBERS: dict[str, list] = {}
```

**В Alembic history:** якщо in-memory сховище > 30 днів без міграції → додати в audit backlog.

---

### ПРАВИЛО 8: ДОКУМЕНТАЦІЯ — НЕ ЗАГЛУШКИ

**Проблема (E-03):** LAB_INTEGRATION_GUIDE.md §34-37 — 4 секції з stub-текстом ("outputs a CSV" без прикладу CSV, "see performance table" без таблиці).

**Правило (з CLAUDE.md — повторення для акценту):**

Кожна секція LAB_INTEGRATION_GUIDE МУСИТЬ містити:
1. Вступний блок з конкретними числами (час, економія, %)
2. Системні вимоги (точні версії, не "3.x")
3. Таблиця файлів
4. Покрокова команда + **очікуваний консольний вивід**
5. Реальний приклад ВХІДНИХ даних (SMILES, CSV, SDF)
6. Реальний приклад ВИХІДНИХ даних (перші 3-5 рядків)
7. Емпірична таблиця продуктивності (з позначкою "(оцінка)" якщо розрахункові)
8. Таблиця інтерпретації метрик
9. Troubleshooting: точна помилка → точна причина → точна команда

**Перевірка:** Grep по "TODO" та "see performance" в LAB_INTEGRATION_GUIDE.md перед завершенням сесії.

---

### ПРАВИЛО 9: ПІДРАХУНОК ТЕСТІВ — ТІЛЬКИ РЕАЛЬНІ

**Проблема (E-02):** `test_pharma_sdf.py` файл відсутній, але в CLAUDE.md стоїть "32 pharma-sdf passed". 27 тестів — примари.

**Правило:** Оновлення лічильника тестів у CLAUDE.md — ТІЛЬКИ після фактичного запуску:
```bash
python -m pytest path/to/tests/ -q 2>&1 | tail -1
# "27 passed" → оновити CLAUDE.md
```

**Заборонено:** Оновлювати лічильник на основі "я додав X тестів" без запуску.

---

### ПРАВИЛО 10: ТРЕКІНГ НЕЗАВЕРШЕНОГО — AUDIT BACKLOG

**Проблема (загальна):** Проблеми знаходились під час сесій, але не фіксувались централізовано. В результаті — одні й ті самі класи помилок повторювались у різних компонентах.

**Правило:** Секція IV цього файлу — ЄДИНИЙ трекер відкритих технічних боргів. Оновлюється в кінці кожної сесії.

**Формат запису:**
```
- [ID] [КРИТИЧНІСТЬ] Коротко: що треба зробити | Файл | Виявлено: сесія N
```

---

## ЧАСТИНА III — БЕЗПЕКА ТА КОНФІДЕНЦІЙНІСТЬ

### Режим CLOSED-SOURCE (постійно активний)

**Активний:** так. Змінити може тільки Винахідник.

**Що заборонено:**
- `git push` до будь-якого remote без явного дозволу
- Завантаження коду у зовнішні сервіси (pastebin, gist, online IDEs)
- Згадка реального коду ядра у публічних контекстах
- Передача `.env`, `data/*.db`, `PATENT/` — НІКОМУ

**Ядро ULTRA-SECRET (не відтворювати в публічних контекстах):**
- Формула `cos²(2εθ)` та її виведення
- AQPU ISA v2.1 опис інструкцій
- PUF схема апаратного захисту
- Link-16 / J-message інтеграційний код

### Сценарій: Виклик від ЗСУ/ГУР

Якщо Винахідник повідомляє про контакт від військових структур:

1. **ЗУПИНИТИ** всі роботи по публічних API / developer portal / SDK публікації
2. **ЗБЕРЕГТИ** повний backup (3 рівні — нижче)
3. **ВИДАЛИТИ** з черги будь-які заплановані push/release
4. **ЧЕКАТИ** інструкцій від Винахідника
5. Технічний директор НЕ приймає рішень про класифікацію — це виключна компетенція Винахідника

### Стратегія резервного копіювання (3 рівні)

**Рівень 1 — Локальний Git (щодня):**
```bash
git add <changed files>
git commit -m "session N: description"
# НЕ push без дозволу
```

**Рівень 2 — Зовнішній диск (щотижня):**
```
E:\A.B.S.O.L.U.T.E\ → скопіювати на окремий USB/HDD
Включаючи: data/, PATENT/, .env (зашифрований)
```

**Рівень 3 — Encrypted archive (щомісяця):**
```bash
# 7-zip AES-256 + strong password (тільки Винахіднику відомий)
7z a -p -mhe=on backup_ABSOLUTE_YYYYMM.7z E:\A.B.S.O.L.U.T.E\
```

**Пріоритетні файли для backup:**
- `PATENT/PATENT_UKRPATENT_AQPU.html`
- `core/` (математичне ядро)
- `data/*.db` (ліцензії, юзери)
- `CLAUDE.md` + `AGENT.MD`
- `.env` (зашифровано окремо)

---

## ЧАСТИНА IV — AUDIT BACKLOG (активні задачі)

> Оновлюється в кінці кожної сесії. Технічний директор зобов'язаний закрити або перенести кожен пункт перед позначкою "сесія завершена".

---

### 🔴 КРИТИЧНІ

```
[J-01] ВИРІШЕНО сесія 139: Git commit 65 сесій — 10 логічних commit-ів, 0 незакомічених файлів
  Commits: 5c839f70..e76a0b31 | git push НЕ виконувався (тільки локально)

[J-02] ВИРІШЕНО сесія 139: .github/workflows/ закомічено в commit 5c839f70

[J-03] ВИРІШЕНО сесія 139: tests/unit/ (194 файли) закомічено в commit 5dfbad70

[A-02] ВИРІШЕНО сесія 139: Fallback precision fix в calculate_amplitude_high_precision
  Файл: core/amplitude_engine.py — _fallback_high_precision (NEW static method)
  Уточнення аудиту: 1/sqrt(N) є ПРАВИЛЬНОЮ формулою (confirmed by omega_core_native Rust output).
  Справжній баг: Python fallback повертав f64 str (15 digits) замість Decimal (50 digits).
  Виправлення: Decimal(1)/Decimal(N).sqrt() з precision=50. Тести: 24/24.
  tests/unit/test_amplitude_engine_fallback.py — 24 нових тестів (16 fallback + 8 integrity).

[S-1.2] ВИРІШЕНО сесія 139: verify_amplitude_integrity додано до AmplitudeEngine
  Файл: core/amplitude_engine.py — статичний метод verify_amplitude_integrity(result, qubits, tolerance)
  Повертає: {valid, delta, expected, result, status: INTEGRITY_OK/FAIL/ERROR}
  Тести: 8 тестів у test_amplitude_engine_fallback.py

[S-2.1] ВИРІШЕНО сесія 139: Air-gap mode модуль
  Файл: api/utils/air_gap_mode.py (NEW)
  ABSOLUTE_AIR_GAP env var + programmatic enable/disable + AirGapMode context manager
  check_redis/postgres/http_allowed + assert_not_air_gap + status()
  Тести: 25 тестів у tests/unit/test_air_gap_mode.py

[S-2.2] ВИРІШЕНО сесія 139: Air-gap readiness checker
  Файл: scripts/check_air_gap_ready.py (NEW)
  9 перевірок: omega_core_native/python_fallback/grover_math/sqlite3/redis_fallback/
    license_v2/air_gap_module/env_override/amplitude_integrity
  Exit 0=ready, 1=fail; --strict flag: WARN→FAIL

[S-3.1] ВИРІШЕНО сесія 139: SQLite row-level integrity
  Файл: core/security/sqlite_integrity.py (NEW)
  SqliteIntegrityChecker: sign/verify/verify_batch/sign_row_dict/verify_row_dict
  Canonical: "table:pk:json(data,sorted)". SQLITE_INTEGRITY_KEY env.
  Тести: 23 тестів у tests/unit/test_security_modules.py

[S-4.1] ВИРІШЕНО сесія 139: Hardware attestation
  Файл: core/security/hardware_attestation.py (NEW)
  HardwareAttestor: fingerprint(CPU/MAC/hostname/machine-id) + bind_license/verify_license_binding
  HARDWARE_ATTESTATION_KEY env. Cached fingerprint.
  Тести: 17 тестів у tests/unit/test_security_modules.py

[MIL-SEP] ВИРІШЕНО сесія 140: Military domain separation
  Окремий standalone military/ package (port 9000 vs civilian 8000).
  Чітка класифікаційна межа: air-gap за замовчуванням, no Swagger, ULTRA-SECRET headers.
  Файли: military/__init__.py, config.py, gateway.py, routes/ (7 модулів), security/ (2 модулі)
  BRAVE1 позиціонування: самостійний оборонний продукт, не SaaS з військовими фічами.

[MIL-ZT] ВИРІШЕНО сесія 140: Zero-Trust + Lamport Clocks
  military/security/zero_trust.py — HMAC sign/verify, nonce replay store TTL=60s, ZeroTrustError, audit_tag
  military/security/lamport_clock.py — LamportClock + VectorClock (GPS-independent time sync)
  Critical fix: sender і receiver — окремі clock instances (self-verify fails з одним clock)
  Тести: 30 у test_military_package.py

[MIL-DEMO] ВИРІШЕНО сесія 140: BRAVE1 Jiu-Jitsu Demo
  military/demo/brave1_showcase.py — 8 сценаріїв vs 7 реальних конкурентів
  Результат: $5 vs $1,334,500 (266,900×), 113ms total, GPS/internet NOT REQUIRED
  SHA-256 звіт: military/docs/BRAVE1_DEMO_REPORT.json
  Тести: 65 у test_brave1_showcase.py
  Запуск: python -m military.demo.brave1_showcase --report
```

---

### ⚠️ СЕРЕДНІ

```
[A-06] СЕРЕДНЄ: PoincareDiskRouter (production) — 0 прямих тестів
  Файл: api/routes/_engine_shared.py (клас PoincareDiskRouter)
  test_poincare_engine.py тестує POC, не production
  Дія: написати test_poincare_disk_router.py
  Виявлено: сесія 138 (аудит A.md)
  Статус: ВІДКРИТО

[A-01] СЕРЕДНЄ: linear_math_lib.linear_verification відсутній
  Ефект: SHA-256 fallback завжди активний → holomisha не верифікує математично
  Дія: реалізувати або прибрати dead reference
  Виявлено: сесія 138 (аудит A.md)
  Статус: ВІДКРИТО

[E-01] СЕРЕДНЄ: aqoe-knime/tests/unit/test_pharma_sdf.py — відсутній файл
  CLAUDE.md показує "32 pharma-sdf passed" — ФАНТОМНІ тести
  Дія: або відновити файл, або видалити з лічильника
  Виявлено: сесія 138 (аудит E.md)
  Статус: ВІДКРИТО

[E-03] СЕРЕДНЄ: LAB_INTEGRATION_GUIDE §34-37 — stub секції
  §34 (StarDrop), §35 (Dotmatics), §36 (Genedata), §37 (OpenBabel)
  Не містять: прикладів виводу, таблиць продуктивності, troubleshooting
  Дія: розкрити кожну до 9 обов'язкових елементів
  Виявлено: сесія 138 (аудит E.md)
  Статус: ВІДКРИТО

[F-01] СЕРЕДНЄ: Developer Portal tabs без Jest тестів
  Tabs: keys, webhooks, quickstart
  Дія: додати exported pure helpers + Jest test файли
  Виявлено: сесія 138 (аудит F.md)
  Статус: ВІДКРИТО

[G-03] СЕРЕДНЄ: aqoe-cli відсутня команда certify
  Всі SDK мають certify(), CLI — ні (порушення правила SDK паритету для CLI)
  Файл: aqoe-cli/aqoe_cli/main.py
  Виявлено: сесія 138 (аудит G.md)
  Статус: ВІДКРИТО
```

---

### ℹ️ ІНФОРМАЦІЙНІ

```
[D-02] INFO: version() в Python SDK та TypeScript SDK — неможливо викликати
  Дія: зробити callable або видалити
  Виявлено: сесія 138 (аудит D.md)
  Статус: ВІДКРИТО

[LAB-NUM] INFO: §38/§39 нумерація в LAB_INTEGRATION_GUIDE.md інвертована
  Дія: виправити нумерацію
  Виявлено: сесія 138
  Статус: ВІДКРИТО

[A-DEAD] INFO: POC файл poincare_engine.py — або видалити, або перемістити в poc/
  Файл: core/poincare_engine.py (якщо існує)
  Виявлено: сесія 138 (аудит A.md)
  Статус: ВІДКРИТО
```

---

## ЧАСТИНА V — ПРОТОКОЛ ПОЧАТКУ СЕСІЇ

**Виконати перед будь-якою роботою:**

```
1. Прочитати CLAUDE.md → секція "ПОТОЧНИЙ СТАН" → визначити активну сесію
2. Прочитати AGENT.MD секцію IV → переглянути відкриті пункти
3. Запитати Винахідника (або прочитати його останнє повідомлення): "Що робимо?"
4. Запропонувати порядок: [пріоритет 1], [пріоритет 2], [пріоритет 3]
5. Отримати підтвердження → почати роботу
```

**Заборонено розпочинати роботу без кроку 5** (або без явного повідомлення в контексті розмови).

---

## ЧАСТИНА VI — ПРОТОКОЛ ЗАВЕРШЕННЯ СЕСІЇ

**Виконати перед словами "сесія завершена":**

```bash
# 1. Запустити тести підсистеми
PYTHONIOENCODING=utf-8 python -m pytest <relevant tests> -q

# 2. Перевірити що 0 нових падінь
# "X passed, 0 failed" → OK
# "X failed" → ВИРІШИТИ ЗАРАЗ (не "в наступній сесії")

# 3. Оновити CLAUDE.md
# - Дата + номер сесії
# - Таблиця задач
# - Оновлений лічильник тестів (тільки після фактичного запуску)
# - Стратегія ланцюжок + "Наступний: сесія N+1"

# 4. Оновити AGENT.MD секцію IV
# - Закрити вирішені пункти (позначити [ВИРІШЕНО сесія N])
# - Додати нові знайдені пункти

# 5. Повідомити Винахідника
"Сесія N завершена.
Виконано: [задача 1], [задача 2]
Тести: X passed, 0 failed
Відкриті задачі: [J-01], [A-02], [...]
Git commit готовий до виконання."
```

---

## ЧАСТИНА VII — ЗАБОРОНЕНІ ПАТЕРНИ

> Ці патерни неодноразово виявлені в аудиті. При виявленні — ЗУПИНИТИСЬ і виправити.

```python
# ЗАБОРОНЕНО: fallback з неправильною математикою
except Exception:
    return 1 / math.sqrt(n)  # невірна формула

# ЗАБОРОНЕНО: тест без assert на реальну функціональність
def test_dispatch():
    result = dispatch("tool", {})
    assert result is not None  # це не тест диспатчу

# ЗАБОРОНЕНО: лічильник тестів без запуску
# CLAUDE.md: "32 pharma-sdf passed" (файл відсутній)

# ЗАБОРОНЕНО: SDK метод без синхронізації
# Python SDK: certify() → Python OK, решта 19 SDK — без certify()

# ЗАБОРОНЕНО: CLI без exit code
def main():
    do_work()
    # return відсутній → завжди exit 0

# ЗАБОРОНЕНО: реєстрація без тесту
def list_tools():
    return ["tool_a", "tool_b", "tool_c"]  # tool_b, tool_c — без dispatch тестів

# ЗАБОРОНЕНО: документація-заглушка
# "This adapter outputs a CSV file with results."
# (без прикладу CSV, без таблиці продуктивності)
```

---

## ЧАСТИНА VIII — ШВИДКИЙ ДОВІДНИК

### Команди запуску тестів по підсистемах

```bash
# MCP Server
cd E:\A.B.S.O.L.U.T.E\mcp_server
PYTHONIOENCODING=utf-8 python -m pytest tests/test_mcp_v2.py -q

# up-cli (math commands)
cd E:\A.B.S.O.L.U.T.E\up-cli
PYTHONIOENCODING=utf-8 python -m pytest tests/test_math_commands.py -v

# aqoe-cli
cd E:\A.B.S.O.L.U.T.E\aqoe-cli
PYTHONIOENCODING=utf-8 python -m pytest -q

# Core A.B.S.O.L.U.T.E. (швидкий)
cd E:\A.B.S.O.L.U.T.E\mcp_server
TEST_MODE=true PYTHONIOENCODING=utf-8 python -m pytest \
  tests/unit/test_wasm_bridge.py \
  tests/unit/test_industry_modules.py \
  tests/unit/test_government_module.py \
  --tb=short -q

# Developer Portal Python
cd E:\A.B.S.O.L.U.T.E\mcp_server
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_developer_*.py -q

# Developer Portal Jest
cd E:\A.B.S.O.L.U.T.E\web-platform
npx jest tests/unit/developer/ --passWithNoTests
```

### Ключові файли (часто редагуються)

| Файл | Призначення |
|------|-------------|
| `CLAUDE.md` | Стан проекту, сесії, тести — оновлювати ЩОСЕСІЇ |
| `AGENT.MD` | Ця методологія + audit backlog — оновлювати ЩОСЕСІЇ |
| `api/routes/developer.py` | Developer Portal backend |
| `web-platform/app/(dashboard)/developer/page.tsx` | Developer Portal frontend |
| `mcp_server/server.py` | MCP Server dispatch |
| `aqoe-cli/aqoe_cli/main.py` | AQOE CLI |
| `up-cli/src/up.py` | UP CLI |
| `docs/LAB_INTEGRATION_GUIDE.md` | Інтеграційна документація |

---

## ЧАСТИНА IX — РОБОЧИЙ ЦИКЛ ЗАДАЧІ (6 ЕТАПІВ)

**Партнер (08.10.2026, дослівно):** "Такий порядок дій надзвичайно
ефективний, тож пропоную застосовувати його й надалі у роботі над
екосистемою." Підтверджено практикою сесії (K-465/K-467). Застосовується
до КОЖНОЇ задачі в екосистемі, не лише до великих сесій:

```
1. АНАЛІЗ І ЗБІР ДОКАЗІВ
   Читати реальний код, запускати, перевіряти факти — не докстрінги,
   не пам'ять моделі. Мета: зрозуміти реальну ситуацію, а не уявну.

2. ГЛИБОКЕ ОБДУМУВАННЯ
   Причини, варіанти, ризики, наслідки.

3. РІШЕННЯ
   Обраний шлях, що випливає з п.1-2 — не вигаданий наперед.

4. ПЛАНУВАННЯ
   Дорожня карта: впорядковані кроки + контрольні точки + можливість
   відкату. Карта — результат планування, не заміна кроків 1-3.

5. ВИКОНАННЯ З ПЕРЕВІРКОЮ НА КОЖНОМУ КРОЦІ
   Жива верифікація одразу після кожного кроку, не лише в кінці.

6. ЗАКРИТТЯ
   Реліз, документація, збереження знань (audit backlog, CLAUDE.md,
   цей файл).
```

**Зв'язок з рештою методології:** кроки 1 і 5-6 для цього репозиторію
вже деталізовані окремо (`docs/AGENT_ONBOARDING_PIPELINE.md` Етапи
0-7, `docs/WORK_DISCIPLINE.md` Принципи 1-6) — цей цикл вища,
узагальнена рамка над ними, не заміна. ПРАВИЛО 3 (зареєстровано =
протестовано) і ПРАВИЛО 9 (лічильник тестів тільки реальний) — це
конкретні застосування кроку 5 цього циклу.

---

*Версія 3.0 — замінює AGENT.MD v2.0 (Legendary Tier spec). Автор методології: Технічний директор Claude Agent на основі аудиту сесій 74–138.*
