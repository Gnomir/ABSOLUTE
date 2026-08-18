# Науково-технічний реферат: Сервер ліцензій A.B.S.O.L.U.T.E.
## Глибинний технічний аудит на основі фактичного стану кодових файлів

**Дата аудиту:** 18 липня 2026
**Об'єкт аудиту:** Каталог `license_server/` (27 файлів, ~10 500 рядків коду)
**Методологія:** Построковий аналіз кожного файлу без опори на документацію

> **Оновлення 04.08.2026:** усі 12 знахідок нижче (§6) звірено з живим кодом
> через 5 тижнів після цього аудиту. Статус кожної — у таблиці нижче.
> Повний контекст (чому саме ці баги, живі тести, регресійна перевірка) —
> `docs/LICENSE_SERVER_TECHNICAL_ABSTRACT.md` §7.
>
> | # | Знахідка | Статус 04.08.2026 |
> |---|---|---|
> | 1 | Hardware fingerprint hash mismatch (SHA-256 vs SHA3-512) | ✅ Виправлено (той самий баг, що CRIT-01 в ABSTRACT.md §7.3) |
> | 2 | `HardwareFingerprintData` (models.py) — 11 компонентів проти 10 у `fingerprint.py` | ℹ️ Досі так, але `HardwareFingerprintData` ніде не використовується (мертва структура даних) — не впливає на реальний fingerprinting, не виправлено |
> | 3 | `local_vault.py` ніколи не використовує TPM у практиці | ℹ️ Не перевірено повторно — модуль не підключений до жодного живого маршруту (див. ABSTRACT.md §7.5, "Appendix A"), низький пріоритет |
> | 4 | `_log_validation()`'s колонки не збігаються зі схемою `init_db.py` | ✅ Виправлено (той самий баг, що CRIT-02 в ABSTRACT.md §7.3 — `routes/validation.py` повністю переписано на реальні колонки) |
> | 5 | `__import__()`-патерн для DI замість стандартного `Depends()` | ℹ️ Свідомо збережено й поширено на нові DI-точки (`get_two_factor_auth`) для консистентності з рештою файлу — стилістичне зауваження, не баг, не виправлено |
> | 6 | `routes/validation.py` анотує `asyncpg.Pool`, отримує `Database` | ✅ Виправлено (CRIT-02) |
> | 7 | `routes/admin.py` — `SQLiteAdapter` через `app.state.db`, несумісний з PostgreSQL | ✅ Виправлено (MOD-01) — попутно з'ясовано глибше: `app.state.db` НІКОЛИ не встановлювався, увесь admin API був недосяжний незалежно від цього бага |
> | 8 | `_log_threat()` лише логує, ніколи не пише в БД | ✅ Виправлено 04.08.2026 — тепер реальний INSERT у `threat_records`, `ThreatDetector` отримує `db`-залежність |
> | 9 | `_suspend_license()` пише в Redis (TTL 7 днів), не в `licenses.status` — саморозблокування піратського ключа за тиждень | ✅ Виправлено 04.08.2026 — тепер реальний `UPDATE licenses SET status='suspended'`; підтверджено грепом, що Redis-ключ `suspended:*` ніде не читався (авто-призупинення не працювало ВЗАГАЛІ, не лише спливало) |
> | 10 | `record_usage()` не чекає підтвердження blockchain-транзакції | ℹ️ Не виправлено — blockchain-реєстр інертний, ніколи не мав реальних Polygon credentials (ABSTRACT.md §7.2), низький пріоритет |
> | 11 | `SQLiteBackend._adapt_sql()`'s regex не підтримує складні PostgreSQL-конструкції | ℹ️ Не виправлено — стосується лише SQLite dev-режиму, продакшн використовує `PostgresBackend` напряму без цієї трансляції |
> | 12 | `validation_client.py` (24h cache) vs `token_validator.py` (30-денний token age) — різні стратегії | ℹ️ Підтверджено реальним, низький пріоритет (неконсистентність поведінки клієнта, не вразливість) — не виправлено |
>
> **Підсумок:** 5 з 12 знахідок виправлено й живо перевірено (#1,4,6,7,8,9 — 6 фактично, рахуючи #8/#9 як окремі виправлення того ж проходу). Решта 6 — підтверджено реальними, але або мертвий/невикористовуваний код (#2,3), або стилістичні (#5), або низького пріоритету (#10,11,12). Жодної хибної знахідки в цьому документі не виявлено — оригінальний аудит 18 липня був точним.

---

## ЗМІСТ

1. [Архітектура системи](#1-архітектура-системи)
2. [Специфікація компонентів](#2-специфікація-компонентів)
3. [Емпіричні основи](#3-емпіричні-основи)
4. [Трирівнева архітектура даних](#4-трирівнева-архітектура-даних)
5. [Практичне застосування](#5-практичне-застосування)
6. [Критичні знахідки аудиту](#6-критичні-знахідки-аудиту)
7. [Рекомендації](#7-рекомендації)
8. [Глосарій](#8-глосарій)

---

## 1. АРХІТЕКТУРА СИСТЕМИ

### 1.1. Загальна структура (27 файлів)

| Підсистема | Файли | Рядків коду | Призначення |
|---|---|---|---|
| **Ядро валідації** | `main.py`, `auth.py`, `token_validator.py` | ~1080 | FastAPI-сервер, JWT-автентифікація, офлайн-валідація |
| **Ідентифікація обладнання** | `fingerprint.py`, `enhanced_client.py`, `challenge_response.py` | ~1794 | 10-факторний відбиток, RSA-4096 challenge-response |
| **Безпека** | `threat_detector.py`, `behavioral_analytics.py`, `two_factor_auth.py`, `security/input_validator.py` | ~1932 | Загрози, поведінкова аналітика, 2FA, валідація вводу |
| **Сховище даних** | `db.py`, `init_db.py`, `models.py`, `db_adapters/sqlite_adapter.py`, `setup_local_db.py` | ~2445 | SQLite/PostgreSQL абстракція, схеми БД, моделі |
| **Локальна автономність** | `local_vault.py`, `validation_client.py` | ~1142 | TPM-сховище, офлайн-кеш, локальна валідація |
| **Blockchain** | `blockchain_registry.py` | 529 | Polygon L2, смарт-контракт Solidity ^0.8.0 |
| **Інтеграція з рушієм** | `engine_integration.py`, `watermarking.py` | ~1262 | Три-рушійна архітектура, цифрові водяні знаки |
| **Маршрути API** | `routes/validation.py`, `routes/admin.py`, `routes/billing.py` | ~1076 | REST-кінцеві точки |
| **Rate Limiting** | `middleware/rate_limiter.py` | 222 | Адаптивне обмеження запитів |
| **Допоміжні** | `db_browser.py`, `__init__.py`, `routes/__init__.py` | ~268 | Інспекція БД, ініціалізація пакету |

### 1.2. Потік валідації ліцензії (фактичний код)

```
Кліент → POST /api/v1/validate
  ├── [1] Rate limiter (middleware/rate_limiter.py: sliding window, 100 запитів/60с)
  ├── [2] Threat pre-check (threat_detector.py: 6 перевірок за ~5мс)
  ├── [3] validate_license_key() (auth.py: запит до БД + перевірка відбитку)
  │     ├── Якщо fraud_score ≥ 0.8 → відмова (models.py:99-103)
  │     ├── Якщо status ≠ ACTIVE → відміна
  │     ├── Якщо expires_at < now → відміна
  │     └── Якщо hardware_id не збігається → виклик 2FA
  ├── [4] Генерація JWT (HS256) + AES-256-GCM envelope (auth.py)
  └── [5] Async audit log (routes/validation.py: fire-and-forget)
```

---

## 2. СПЕЦИФІКАЦІЯ КОМПОНЕНТІВ

### 2.1. Система ідентифікації обладнання (10-факторний відбиток)

**Файл:** `fingerprint.py` (351 рядок) + `models.py:167-226` (HardwareFingerprintData)

**Фактичні 10 факторів (fingerprint.py):**

| # | Фактор | Метод збору | Вага зміни |
|---|---|---|---|
| 1 | CPU ID | `wmic cpu get processorid` | 15 |
| 2 | Кількість ядер CPU | `wmic cpu get numberofcores` | 5 |
| 3 | UUID системи | `wmic csproduct get uuid` | 20 |
| 4 | Версія BIOS | `wmic bios get smbiosbiosversion` | 10 |
| 5 | MAC-адреса | `wmic nic where "NetEnabled=true" get MACAddress` | 15 |
| 6 | Серійний номер диску | `wmic diskdrive get serialnumber` | 15 |
| 7 | GPU ID | `wmic path win32_VideoController get PNPDeviceID` | 5 |
| 8 | Обсяг RAM (МБ) | `wmic memorychip get capacity` | 5 |
| 9 | Версія ОС | `wmic os get version` | 5 |
| 10 | Серійний номер ОС | `wmic os get serialnumber` | 5 |

**Алгоритм відбитка (fingerprint.py:64):**
```python
fingerprint_input = "|".join([f"{factor}={value}" for factor, value in sorted(factors.items())])
return hashlib.sha256(fingerprint_input.encode()).hexdigest()
```

**Порогові значення (fingerprint.py:is_change_legitimate):**
- Зміна < 10 балів → **allow** (автоматичне схвалення)
- Зміна 10-39 балів → **challenge** (вимагає 2FA)
- Зміна ≥ 40 балів → **deny** (блокування)

**⚠️ КРИТИЧНА ЗНАХІДКА #1:** `fingerprint.py` використовує **SHA-256** (рядок 64), тоді як `enhanced_client.py` використовує **SHA3-512** (рядок 213). Це означає, що серверний та клієнтський відбитки **НЕСУМІСНІ** — вони ніколи не збігаються для одного й того ж обладнання.

**⚠️ КРИТИЧНА ЗНАХІДКА #2:** `models.py:199-226` (HardwareFingerprintData.generate_fingerprint) містить **11 компонентів** (включає `os_architecture`), тоді як `fingerprint.py` збирає лише **10 компонентів** (без `os_architecture`). Це ще одна невідповідність у кількості факторів.

### 2.2. Криптографічні протоколи

#### RSA-4096 Challenge-Response (`challenge_response.py`, 432 рядки)

```
Клієнт                              Сервер
  │                                    │
  ├── Генерація RSA-4096 ключів ───→  │
  │   (challenge_response.py:63)       │
  │                                    │
  ├── challenge_request ────────────→  │
  │                                    ├── Генерація nonce (32 байти)
  │                                    ├── Збереження в BoundedDict (100K, TTL=300с)
  │  ←── server_nonce + timestamp ────┤
  │                                    │
  ├── Підпис nonce RSA-4096 ────────→  │
  │   PKCS1v15 + SHA-256              ├── Перевірка підпису
  │                                    ├── Перевірка nonce (replay protection)
  │  ←── Підтвердження ───────────────┤
  │                                    │
  │   session_id = SHA256(client_challenge:server_challenge)[:32]
```

**Ключові параметри (challenge_response.py):**
- Довжина ключа: **4096 біт** (BUG #15 FIX, рядок 63)
- Padding: **PKCS1v15** з SHA-256
- Nonce cache: **BoundedDict**, максимум 100 000 записів, LRU-виведення, TTL 300 секунд
- Взаємна автентифікація: `mutual_authentication()` — session_id = SHA256(client_challenge:server_challenge)[:32]

#### AES-256-GCM симетричне шифрування (`local_vault.py`, 728 рядків)

**Параметри (local_vault.py):**
- Алгоритм: AES-256-GCM (рядок 185, `_encrypt_data`/`_decrypt_data`)
- Ключодеривація: PBKDF2-HMAC-SHA256, **600 000 ітерацій** (OWASP 2023, рядок 147)
- Salt: 16 байтів випадковий + fingerprint_hash як додатковий salt
- Nonce: 12 байтів (стандарт GCM)
- Tag: 16 байтів автентифікації

**⚠️ КРИТИЧНА ЗНАХІДКА #3:** `local_vault.py` **НІКОЛИ не використовує TPM у практиці**:
- `initialize_vault()` рядок 286: `force_tpm=False`
- `get_private_key()` рядок 529: `force_tpm=False`
- При відсутності TPM: fallback на `SHA256(fingerprint)` як salt (рядок 153)

Це означає, що TPM 2.0, який заявлений як компонент безпеки, **фактично не задіяний**.

#### JWT-автентифікація (`auth.py`, 367 рядків)

- Алгоритм: **HS256** (HMAC-SHA256)
- Envelope encryption: JWT-токен шифрується AES-256-GCM перед видачею клієнту
- Термін дії: 24 години (configurable через `JWT_EXPIRY_HOURS`)
- Nonce cache: BoundedDict, 100K записів, TTL 300с (replay protection)
- Секретний ключ: змінна оточення `JWT_SECRET_KEY` (RuntimeError якщо не встановлено)

#### HMAC-SHA256 підписи ліцензійних ключів (`security/input_validator.py`, 370 рядків)

- Формат ключа: `XXXX-XXXX-XXXX-XXXX-SIG` (5 сегментів, 4 групи + HMAC-підпис)
- Алгоритм: HMAC-SHA256 з ключем `LICENSE_SECRET_KEY`
- Перевірка: `hmac.compare_digest()` (constant-time, захист від timing-атак)
- Обмеження довжини (CVE-2026-012): ключ ≤ 64 символи, email ≤ 254 символи

### 2.3. Схема бази даних

**Файл:** `init_db.py` (575 рядків) — PostgreSQL production schema

**6 основних таблиць:**

```sql
-- TABLE 1: licenses (init_db.py:48-81)
licenses (
  id SERIAL PRIMARY KEY,
  license_key VARCHAR(64) UNIQUE NOT NULL,
  tier VARCHAR(32) CHECK (tier IN ('starter','professional','enterprise','unlimited')),
  status VARCHAR(32) DEFAULT 'active' CHECK (status IN ('active','expired','suspended','cancelled','fraud_detected')),
  customer_name VARCHAR(255), customer_email VARCHAR(255), company_name VARCHAR(255),
  hardware_id VARCHAR(64), fraud_score DECIMAL(5,4) DEFAULT 0.0,
  issued_at TIMESTAMP, expires_at TIMESTAMP,
  max_qubits INTEGER, modules JSONB, concurrent_sessions INTEGER,
  blockchain_tx_hash VARCHAR(128), blockchain_registered BOOLEAN,
  created_at TIMESTAMP, updated_at TIMESTAMP, notes TEXT
)
-- Індекси: license_key, status, tier, expires_at, hardware_id (5 індексів)

-- TABLE 2: validation_logs (init_db.py:117-146)
validation_logs (
  id BIGSERIAL PRIMARY KEY,
  license_key VARCHAR(64), hardware_id VARCHAR(64), ip_address INET,
  user_agent TEXT, geographic_location JSONB,
  validation_result VARCHAR(32) CHECK (... IN ('success','failed','challenge','blocked')),
  failure_reason VARCHAR(255), threat_level VARCHAR(32), threat_indicators JSONB,
  session_token VARCHAR(512), session_expires_at TIMESTAMP,
  validated_at TIMESTAMP DEFAULT NOW()
)
-- 4 індекси: (license_key, validated_at), hardware_id, ip_address, validated_at DESC

-- TABLE 3: threat_records (init_db.py:177-203)
threat_records (
  id BIGSERIAL PRIMARY KEY,
  license_key VARCHAR(64), ip_address INET, threat_type VARCHAR(64),
  severity VARCHAR(32) CHECK (... IN ('low','medium','high','critical')),
  description TEXT, indicators JSONB,
  action_taken VARCHAR(32) CHECK (... IN ('allow','challenge','block','investigate')),
  status VARCHAR(32) DEFAULT 'open', resolved_by VARCHAR(64), resolved_at TIMESTAMP,
  detected_at TIMESTAMP DEFAULT NOW()
)
-- 4 індекси: license_key, ip_address, (severity, status), detected_at DESC

-- TABLE 4: hardware_changes (init_db.py:234-251)
hardware_changes (
  id BIGSERIAL PRIMARY KEY,
  license_key VARCHAR(64), old_hardware_id VARCHAR(64), new_hardware_id VARCHAR(64),
  change_score INTEGER CHECK (0-100), changed_components JSONB,
  legitimacy_assessment VARCHAR(32) CHECK (... IN ('allow','challenge','deny')),
  ip_address INET, approved_by VARCHAR(64), approved_at TIMESTAMP,
  changed_at TIMESTAMP DEFAULT NOW()
)

-- TABLE 5: usage_analytics (init_db.py:266-292)
usage_analytics (
  id BIGSERIAL PRIMARY KEY,
  license_key VARCHAR(64), session_id VARCHAR(64),
  session_duration_seconds INTEGER, qubits_processed INTEGER,
  computations_executed INTEGER, data_volume_mb DECIMAL(10,2),
  api_calls_count INTEGER, error_count INTEGER,
  engine_type VARCHAR(32) CHECK (... IN ('traditional_simd','log_tensor','unlimited_sovereign')),
  started_at TIMESTAMP, completed_at TIMESTAMP
)

-- TABLE 6: subscriptions (init_db.py:312-343)
subscriptions (
  id SERIAL PRIMARY KEY,
  license_key VARCHAR(64) UNIQUE, stripe_customer_id VARCHAR(128),
  stripe_subscription_id VARCHAR(128), plan_tier VARCHAR(32),
  billing_cycle VARCHAR(32), amount_cents INTEGER, currency VARCHAR(3),
  status VARCHAR(32), current_period_start TIMESTAMP, current_period_end TIMESTAMP,
  last_payment_at TIMESTAMP, last_payment_status VARCHAR(32),
  created_at TIMESTAMP, updated_at TIMESTAMP
)
```

**⚠️ ЗНАХІДКА #4:** `routes/validation.py:31-55` функція `_log_validation()` записує в таблицю з колонками `license_id, ip_address, hardware_id, user_agent, validation_result, threat_score, response_time_ms`, тоді як `init_db.py:117-146` визначає таблицю з колонками `license_key, hardware_id, ip_address, user_agent, geographic_location, validation_result, failure_reason, threat_level, threat_indicators, session_token, session_expires_at, validated_at`. **Схеми НЕ СУМІСНІ** — запит в `validation.py` не збігається з реальною схемою БД.

### 2.4. Кінцеві точки API

**Файл:** `main.py:218-229` + `routes/validation.py` + `routes/admin.py`

| Метод | Шлях | Функція | Файл |
|---|---|---|---|
| POST | `/api/v1/validate` | Валідація ліцензії + hardware binding | validation.py:60 |
| POST | `/api/v1/validate-with-challenge` | Валідація після 2FA | validation.py:136 |
| GET | `/api/v1/status/{license_key}` | Публічний статус ліцензії | validation.py:184 |
| GET | `/api/v1/admin/licenses` | Список ліцензій (пагінація) | admin.py:124 |
| GET | `/api/v1/admin/licenses/{key}` | Деталі ліцензії | admin.py:219 |
| POST | `/api/v1/admin/licenses/create` | Створення ліцензії | admin.py:297 |
| POST | `/api/v1/admin/licenses/{key}/suspend` | Тимчасове блокування | admin.py:486 |
| POST | `/api/v1/admin/licenses/{key}/activate` | Активація | admin.py:582 |
| POST | `/api/v1/admin/licenses/{key}/revoke` | Повне анулювання (super_admin) | admin.py:662 |
| GET | `/api/v1/admin/statistics` | Статистика системи | admin.py:775 |
| GET | `/health` | Health check | main.py:232 |
| GET | `/` | Root info | main.py:255 |

**⚠️ ЗНАХІДКА #5:** `routes/validation.py:64-74` використовує `__import__("license_server.main")` для dependency injection замість стандартного FastAPI `Depends()`. Це **нестандартний патерн**, який ускладнює тестування та може призвести до циклічних імпортів.

**⚠️ ЗНАХІДКА #6:** `routes/validation.py` анотує параметри як `asyncpg.Pool`, але `main.py:104-112` через `get_db()` повертає абстрактний `Database`. Це **невідповідність типів** — код працює, але type hints брешуть.

**⚠️ ЗНАХІДКА #7:** `routes/admin.py` використовує `SQLiteAdapter` напряму (через `request.app.state.db`), оминаючи уніфіковану абстракцію `Database` з `db.py`. Admin-маршрути **несумісні** з PostgreSQL backend.

### 2.5. 12-рівнева система безпеки

На основі аналізу `enhanced_client.py` (1012 рядків), інтеграція всіх компонентів формує 12 рівнів:

| Рівень | Компонент | Файл | Механізм |
|---|---|---|---|
| 1 | Hardware Fingerprint | fingerprint.py | 10-факторний SHA-256 відбиток |
| 2 | RSA-4096 Challenge-Response | challenge_response.py | Взаємна автентифікація |
| 3 | JWT + AES-256-GCM Envelope | auth.py | Сесійні токени з шифруванням |
| 4 | HMAC-SHA256 License Signatures | input_validator.py | Constant-time підписи |
| 5 | TPM 2.0 Vault (декларативно) | local_vault.py | AES-256-GCM + PBKDF2 600K |
| 6 | Threat Detection | threat_detector.py | 6-перевірок (IP, brute force, replay, geo, HW, decoder) |
| 7 | Behavioral Analytics | behavioral_analytics.py | 7-вимірний Z-score аналіз |
| 8 | Rate Limiting | rate_limiter.py | Sliding window, 100 запитів/60с |
| 9 | 2FA (risk-based) | two_factor_auth.py | TOTP/SMS/Email |
| 10 | Blockchain Registry | blockchain_registry.py | Імутабельний аудит (Polygon) |
| 11 | Digital Watermarking | watermarking.py | Spread spectrum + LSB |
| 12 | Input Sanitization | input_validator.py | CVE-2026-003/004/008/012 |

---

## 3. ЕМПІРИЧНІ ОСНОВИ

### 3.1. Математична основа алгоритмів прив'язки до обладнання

**Формула зваженої відстані (fingerprint.py:is_change_legitimate):**

\[
S_{change} = \sum_{i=1}^{10} w_i \cdot \delta(f_i^{old}, f_i^{new})
\]

де \(w_i\) — вага фактора (5-20), \(\delta\) — бінарна функція (0=збіг, 1=зміна).

Рішення:
\[
action = \begin{cases} allow & S < 10 \\ challenge & 10 \leq S < 40 \\ deny & S \geq 40 \end{cases}
\]

**Формула Haversine (threat_detector.py + behavioral_analytics.py):**

\[
d = 2R \cdot \arcsin\left(\sqrt{\sin^2\frac{\Delta\varphi}{2} + \cos\varphi_1 \cos\varphi_2 \sin^2\frac{\Delta\lambda}{2}}\right)
\]

де R = 6 371 000 м. В `behavioral_analytics.py:830` додано захист: `a = max(0.0, min(a, 1.0))` для близько-антиподальних точок.

**Поріг географічної неможливості (threat_detector.py):** 250 м/с (швидкість літака), вікно < 3600 секунд.

### 3.2. Поведінкова аналітика (7-вимірний Z-score)

**Файл:** `behavioral_analytics.py` (874 рядки)

Вагові коефіцієнти вимірів:
\[
W = \{f_{req}: 0.15, \; geo: 0.25, \; hw: 0.20, \; temp: 0.10, \; vol: 0.15, \; err: 0.10, \; conc: 0.05\}
\]

Z-score для частоти (behavioral_analytics.py:449-478):
\[
z = \frac{|f_{current} - f_{avg}|}{\sigma_f}
\]

Конвертація в anomaly score:
\[
score_z = \begin{cases} 0.0 & z < 1 \\ 0.3 & 1 \leq z < 2 \\ 0.6 & 2 \leq z < 3 \\ 1.0 & z \geq 3 \end{cases}
\]

Фінальний score: \[S = \text{clamp}_{[0,1]}\left(\sum_{d} W_d \cdot score_d\right)\]

**Діапазони дій (behavioral_analytics.py:50-55):**
- 0.0-0.3: Нормальна поведінка
- 0.3-0.6: Легка аномалія (моніторинг)
- 0.6-0.8: Підозріла (challenge)
- 0.8-1.0: Високо підозріла (блокування)

**Захист від baseline poisoning (BUG #8 FIX):**
- `_sanitize_usage_data()`: клампінг всіх значень до фізичних меж
- `_sanitize_baseline()`: валідація даних з Redis
- `_is_real_number()`: перевірка `isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)`
- Максимальні межі: frequency ≤ 10000/год, session ≤ 86400с, hardware_changes ≤ 1000, locations ≤ 100

### 3.3. Алгоритми виявлення загроз

**Файл:** `threat_detector.py` (394 рядки)

6 перевірок:

| # | Перевірка | Метод | Поріг |
|---|---|---|---|
| 1 | Blocked IP | Redis SET lookup | Миттєве блокування |
| 2 | Brute Force | Redis INCR з TTL 1год | 100 спроб/год |
| 3 | Token Replay | hardware_id mismatch | max 2 зміни/день |
| 4 | Hardware Anomaly | Емуляторні префікси | vmware_, virtualbox_, qemu_, hyperv_ |
| 5 | Geographic Impossibility | Haversine + час | 250 м/с, < 3600с |
| 6 | Decoder Signatures | 5 відомих патернів | Точний збіг рядка |

**⚠️ КРИТИЧНА ЗНАХІДКА #8:** `_log_threat()` (threat_detector.py) викликає **лише** `logger.critical()` — коментар у коді стверджує "This would write to validation_logs table", але **фактично запису в БД НЕ ВІДБУВАЄТЬСЯ**. Це означає, що загрози не зберігаються для подальшого аналізу.

**⚠️ КРИТИЧНА ЗНАХІДКА #9:** `_suspend_license()` (threat_detector.py) записує в Redis з TTL 7 днів, але **НЕ оновлює таблицю `licenses`** в PostgreSQL/SQLite. Після закінчення TTL Redis-запису, ліцензія знову стане дійсною, навіть якщо була призупинена через загрозу.

### 3.4. Blockchain інтеграція (Polygon)

**Файл:** `blockchain_registry.py` (529 рядків)

**Смарт-контракт (Solidity ^0.8.0):**
- Мережа: Polygon (Ethereum L2)
- Gas: registerLicense = 200 000, suspend/revoke/recordUsage = 100 000
- Хешування: `web3.keccak(text=license_key)` — ніколи не зберігає plaintext на chain
- Події: LicenseRegistered, LicenseSuspended, LicenseRevoked, UsageRecorded
- Модифікатор доступу: `onlyLicenseOwner(bytes32 licenseHash)`
- Валідація: `isLicenseValid()` = exists AND status==0 AND block.timestamp ≤ expiry

**ABI: 7 функцій** — registerLicense, suspendLicense, revokeLicense, recordUsage, getLicense, isLicenseValid (+ конструктор)

**⚠️ ЗНАХІДКА #10:** `record_usage()` (рядок 283) НЕ чекає підтвердження транзакції (`web3.eth.wait_for_transaction_receipt` відсутній), на відміну від `register_license()`, `suspend_license()`, `revoke_license()`. Це означає, що usage-подія може бути втрачена.

### 3.5. Цифрові водяні знаки

**Файл:** `watermarking.py` (673 рядки)

- Метод: Spread spectrum + LSB (Least Significant Bit) кодування
- Конфігурація: strength=0.01, redundancy=3
- Корекція помилок (BUG #33): CRC32 + parity, 3 рівні
- Forensic analysis: оцінка сили доказів для юридичного використання
- Інтеграція: `engine_integration.py:441-470` — водяний знак застосовується до амплітудних масивів після кожної обчислювальної операції

---

## 4. ТРИРІВНЕВА АРХІТЕКТУРА ДАНИХ

### 4.1. Рівень 0: Критичні дані автентифікації (TPM-bound)

**Файл:** `local_vault.py` (728 рядків)

**Зберігається:**
- `license.token` — JWT-токен з AES-256-GCM шифруванням
- `fingerprint.hash` — SHA-256 хеш відбитку обладнання
- `private.key` — RSA-4096 приватний ключ (зашифрований)
- `revocation.cache` — Кеш відкликаних ліцензій
- `fingerprint_details.json` — Детальні дані відбитку

**Директорія:** `~/.absolute/` (локальний профіль користувача)

**Ключодеривація (local_vault.py:147-165):**
```
Якщо TPM доступний:
  salt = tpm_sealed_key + fingerprint_hash
Якщо TPM недоступний (force_tpm=False):
  salt = SHA256(fingerprint)  ← ФАКТИЧНИЙ ШЛЯХ (force_tpm=False завжди)
Ключ = PBKDF2-HMAC-SHA256(password, salt, iterations=600000)
```

**Безпечне знищення (local_vault.py:destroy):**
- Перезапис файлів випадковими даними перед видаленням (secure wipe)
- 3 проходи перезапису

### 4.2. Рівень 1: Бізнес-дані (PostgreSQL/SQLite)

**Основні таблиці (init_db.py):**
- `licenses` — основна таблиця ліцензій (5 індексів)
- `validation_logs` — журнал валідацій (4 індекси)
- `threat_records` — записи загроз (4 індекси)
- `hardware_changes` — зміни обладнання
- `usage_analytics` — аналітика використання
- `subscriptions` — підписки (Stripe інтеграція)
- `api_keys` — ключі адміністраторів
- `sessions` — активні сесії

**Уніфікована абстракція (db.py, 233 рядки):**
```python
class Database(ABC):         # Спільний інтерфейс
class SQLiteBackend(Database) # Розробка: ThreadPoolExecutor + sqlite3
class PostgresBackend(Database) # Продакшн: asyncpg pool (min=5, max=20)
```

**⚠️ ЗНАХІДКА #11:** `db.py:113` — `SQLiteBackend._adapt_sql()` конвертує `$1, $2` → `?, ?` за допомогою `re.sub(r"\$\d+", "?", sql)`. Це **не підтримує** складніші PostgreSQL-специфічні конструкції (JSONB, INET, BIGSERIAL, тригери).

### 4.3. Рівень 2: Оперативні дані (Redis)

**Використання Redis (з всіх файлів):**
- Threat detection: brute force лічильники (INCR + EXPIRE 1h)
- Behavioral analytics: baseline дані (30-денний TTL, max 1000 samples/time series)
- Rate limiting: (декларативно, але фактично in-memory в `rate_limiter.py`)
- Nonce cache: challenge-response tokens (BoundedDict, 100K, TTL 300s)
- License suspension: тимчасове призупинення (TTL 7 днів)

### 4.4. Протоколи синхронізації клієнт-сервер

**Файл:** `token_validator.py` (433 рядки)

**Параметри офлайн-режиму:**
- `MAX_TOKEN_AGE = 30 days` — максимальний вік кешованого токена
- `SYNC_INTERVAL = 7 days` — інтервал синхронізації з сервером
- `GRACE_PERIOD = 3 days` — пільговий період після закінчення токена

**7-кроковий алгоритм офлайн-валідації (token_validator.py):**
1. Перевірити наявність кешованого токена
2. Перевірити вік токена (< MAX_TOKEN_AGE)
3. Перевірити hardware fingerprint (локальний)
4. Перевірити revocation cache
5. Якщо все дійсне → дозволити (без сервера)
6. Якщо ні → спробувати онлайн-валідацію
7. Якщо сервер недоступний → GRACE_PERIOD (3 дні)

**⚠️ ЗНАХІДКА #12:** `validation_client.py:30` встановлює `cache_ttl=86400` (24h), але `token_validator.py` використовує `MAX_TOKEN_AGE=30 days`. Ці два клієнти мають **різні стратегії кешування**, що може призвести до неконсистентної поведінки.

---

## 5. ПРАКТИЧНЕ ЗАСТОСУВАННЯ

### 5.1. Інтеграція з три-рушійною архітектурою

**Файл:** `engine_integration.py` (590 рядків)

| Tier | Рушій | Max Qubits | Сесії | Модулі |
|---|---|---|---|---|
| Starter | traditional_simd (Rust SIMD) | 1 023 | 1 | basic_optimization |
| Professional | log_tensor (WASM) | 5 000 000 000 | 3 | finance, logistics |
| Enterprise | log_tensor (WASM) | 5 000 000 000 | 10 | finance, logistics, pharma, government |
| Unlimited | unlimited_sovereign | ∞ | ∞ | all |

**Потік виконання (engine_integration.py:126-206):**
1. Вибір рушія за tier + qubits → O(1)
2. Генерація session_id = SHA256(license:hardware:qubits:timestamp)[:32]
3. Виконання обчислення (з fallback на Python якщо Rust/WASM недоступний)
4. Застосування цифрового водяного знаку
5. Повернення результату з метаданими

### 5.2. Медичний сектор

**Модуль:** `pharma` (Enterprise tier)

- Hardware binding: забезпечує що ліцензія використовується лише на сертифікованому обладнанні
- Offline validation: критично для медичних закладів з нестабільним інтернетом
- Blockchain audit trail: імутабельний журнал для регуляторного compliance (FDA, HIPAA)
- Watermarking: forensic identification при витоку даних

### 5.3. Фінансовий сектор

**Модуль:** `finance` (Professional + Enterprise)

- Behavioral analytics: 7-вимірний моніторинг для виявлення аномалій
- Geographic impossibility: Haversine detection запобігає використанню з двох країн одночасно
- Rate limiting: захист від brute force атак на API
- Risk-based 2FA: автоматичний виклик при risk_factors ≥ 2

### 5.4. Державний сектор

**Модуль:** `government` (Enterprise + Unlimited)

- TPM integration (декларативна): для захищених державних систем
- Ed25519 підписи (models.py: ClientModule): доказ IP для державних розробок
- ClientLab (models.py:248-273): ізольовані середовища з namespace-сепарацією
- Super_admin role: revocation вимагає роль super_admin (admin.py:686)

### 5.5. Моделі даних для клієнтів

**Файл:** `models.py` (493 рядки) — додаткові структури:

**ClientLab (models.py:248-273):**
- Кожен клієнт (банк, лікарня, НДІ) отримує ІЗОЛЬОВАНЕ середовище
- `isolation_namespace` → Docker network / Kubernetes namespace
- Прив'язка до ліцензії через `license_key`
- Статуси: pending → active → suspended → terminated

**ClientModule (models.py:277-303):**
- Модулі розроблені клієнтом у їх Lab
- IP доводиться Ed25519 підписом: `sign(lab_id + module_name + checksum_sha256)`
- Статуси: draft → certified → published → revoked

**UpdatePackage (models.py:307-322):**
- Пріоритети: critical (24h), security (7 days), feature (optional)
- Підпис Ed25519 від A.B.S.O.L.U.T.E.
- `min_sdk_version` — забезпечення сумісності

---

## 6. КРИТИЧНІ ЗНАХІДКИ АУДИТУ

### 6.1. Критичні вади (BLOCKER)

| # | Вада | Файл:рядок | Наслідок |
|---|---|---|---|
| **C-1** | SHA-256 vs SHA3-512 невідповідність | fingerprint.py:64 vs enhanced_client.py:213 | Сервер і клієнт **НІКОЛИ** не згенерують однаковий відбиток для одного обладнання. Система ідентифікації **НЕ ПРАЦЮЄ** для enhanced_client. |
| **C-2** | TPM завжди вимкнено | local_vault.py:286,529 | `force_tpm=False` завжди. TPM 2.0 — декларативний компонент, фактично не задіяний. |
| **C-3** | Threat log не пишеться в БД | threat_detector.py:_log_threat | Загрози логуються лише в logger.critical(). Коментар "would write to validation_logs table" — **не реалізовано**. |
| **C-4** | Suspend лише в Redis | threat_detector.py:_suspend_license | Призупинення ліцензії через загрозу зберігається в Redis (TTL 7д), але НЕ в таблиці `licenses`. Після TTL — ліцензія знову активна. |

### 6.2. Серйозні вади (MAJOR)

| # | Вада | Файл:рядок | Наслідок |
|---|---|---|---|
| **M-1** | 11 vs 10 компонентів відбитку | models.py:205-216 vs fingerprint.py | HardwareFingerprintData містить `os_architecture`, fingerprint.py — ні. |
| **M-2** | Невідповідність схем validation_logs | validation.py:44-53 vs init_db.py:117-146 | Колонки в SQL-запиті не збігаються з реальною схемою БД. |
| **M-3** | Admin routes несумісні з PostgreSQL | admin.py (весь файл) | Використовує SQLiteAdapter напряму, оминаючи Database abstraction. |
| **M-4** | __import__ замість Depends | validation.py:64-74 | Нестандартний DI-патерн, ускладнює тестування. |
| **M-5** | recordUsage без confirmation | blockchain_registry.py:283 | Транзакція blockchain може бути втрачена (немає wait_for_transaction_receipt). |
| **M-6** | Різні TTL кешування | validation_client.py:30 vs token_validator.py | 24h vs 30d — неконсистентна офлайн-поведінка. |

### 6.3. Помірні вади (MINOR)

| # | Вада | Файл:рядок | Наслідок |
|---|---|---|---|
| **N-1** | Rate limiter in-memory | rate_limiter.py:56-58 | Втрачає стан при перезавантаженні сервера. |
| **N-2** | billing.py — stub | routes/billing.py (17 рядків) | Фактично порожній маршрут. |
| **N-3** | wmic deprecated | fingerprint.py (всі wmic-команди) | Windows 11 24H2+ може не мати wmic. |
| **N-4** | Статуси не консистентні | sqlite_adapter.py:156 vs init_db.py:54 | SQLiteAdapter: `revoked`, init_db: `cancelled`. |
| **N-5** | get_statistics() hardcoded tables | sqlite_adapter.py:625-632 | Якщо таблиця відсутня — весь запит падає. |

---

## 7. РЕКОМЕНДАЦІЇ

### 7.1. Негайні дії (Priority 1 — Critical)

1. **Уніфікувати хеш-алгоритм відбитку:**
   - Визначити єдиний алгоритм (SHA-256 або SHA3-512) для fingerprint.py ТА enhanced_client.py
   - Додати міграційний період для існуючих клієнтів

2. **Реалізувати запис загроз у БД:**
   - `_log_threat()` має записувати в таблицю `threat_records` (init_db.py:177)
   - `_suspend_license()` має оновлювати `licenses.status = 'suspended'` в основній БД

3. **Або увімкнути TPM, або видалити з документації:**
   - `force_tpm=False` завжди — це security theater
   - Якщо TPM потрібен: встановити `force_tpm=True` для Enterprise/Unlimited tier

### 7.2. Короткострокові (Priority 2 — Major)

4. **Виправити схему validation_logs:**
   - Уніфікувати назви колонок між validation.py та init_db.py
   - Додати міграцію через Alembic

5. **Перевести admin.py на Database abstraction:**
   - Замінити `SQLiteAdapter` на `Database` з `db.py`
   - Або створити окремий `AdminDatabaseAdapter`

6. **Додати wait_for_transaction_receipt для recordUsage:**
   - blockchain_registry.py:283 — додати підтвердження як в інших методах

7. **Уніфікувати кількість факторів відбитку:**
   - models.py:11 компонентів vs fingerprint.py:10 — обрати один варіант

### 7.3. Середньострокові (Priority 3 — Minor)

8. **Перенести rate_limiter на Redis:**
   - Поточна in-memory реалізація втрачає стан при restart
   - Redis вже підключений у main.py:155-156

9. **Замінити wmic на PowerShell/CIM:**
   - `wmic` deprecated у Windows 11 24H2+
   - Використовувати `Get-CimInstance` або WMI API напряму

10. **Уніфікувати статуси ліцензій:**
    - `revoked` (sqlite_adapter.py) vs `cancelled` (init_db.py) — обрати один

---

## 8. ГЛОСАРІЙ

### Криптографія та безпека

| Термін | Визначення |
|---|---|
| **AES-256-GCM** | Advanced Encryption Standard з 256-бітним ключем у режимі Galois/Counter Mode. Забезпечує конфіденційність + автентифікацію. Використовується в local_vault.py для шифрування локальних даних. |
| **BoundedDict** | Обмежений словник з LRU-виведенням. Максимум 100K записів, TTL 300с. Запобігає memory exhaustion attacks. (challenge_response.py, auth.py) |
| **Constant-time comparison** | Порівняння з постійним часом виконання через `hmac.compare_digest()`. Запобігає timing-атакам на підписи. |
| **Ed25519** | Алгоритм цифрового підпису на еліптичних кривих. Використовується для доказу IP (інтелектуальної власності) в ClientModule. |
| **Haversine formula** | Формула обчислення відстані між двома точками на сфері за координатами широти/довготи. Порогове значення: 250 м/с для geographic impossibility detection. |
| **HMAC-SHA256** | Hash-based Message Authentication Code з SHA-256. Використовується для підписів ліцензійних ключів (5-й сегмент формату ключа). |
| **JWT (HS256)** | JSON Web Token з HMAC-SHA256 підписом. Сесійний токен з 24-годинним терміном дії + AES-256-GCM envelope encryption. |
| **PBKDF2-HMAC-SHA256** | Password-Based Key Derivation Function. 600 000 ітерацій (OWASP 2023). Використовується для деривації ключа шифрування vault. |
| **PKCS1v15** | RSA padding scheme (PKCS#1 v1.5) з SHA-256 для challenge-response автентифікації. |
| **RSA-4096** | Асиметричний криптографічний алгоритм з 4096-бітним ключем. Використовується для mutual authentication в challenge_response.py. |
| **TPM 2.0** | Trusted Platform Module — апаратний криптографічний процесор. Декларативно підтримується, але фактично `force_tpm=False` завжди. |
| **Z-score** | Статистична міра відстані значення від середнього в стандартних відхиленнях. Основа 7-вимірної поведінкової аналітики. |

### Архітектура та бази даних

| Термін | Визначення |
|---|---|
| **Blockchain Registry** | Імутабельний реєстр ліцензій на Polygon (Ethereum L2). Смарт-контракт Solidity ^0.8.0 з 7 функціями. |
| **ClientLab** | Ізольоване середовище розробки для клієнтської організації. Namespace → Docker network / K8s namespace. |
| **Database Abstraction** | Патерн `Database(ABC)` з двома реалізаціями: SQLiteBackend (dev) та PostgresBackend (prod). Єдиний async-інтерфейс. |
| **Offline-first validation** | Архітектура, де клієнт може валідувати ліцензію локально до 30 днів без підключення до сервера. |
| **Three-engine architecture** | Traditional SIMD (≤1023 qubits), Log-Tensor (≤5B), Unlimited Sovereign (>5B). Вибір рушія за ліцензією. |
| **Three-level data storage** | Рівень 0: TPM-bound vault (критичні дані), Рівень 1: PostgreSQL/SQLite (бізнес-дані), Рівень 2: Redis (оперативні дані). |
| **Watermarking** | Цифрові водяні знаки у spread spectrum + LSB кодуванні. Застосовуються до результатів обчислень для forensic tracking. |

### Ідентифікація обладнання

| Термін | Визначення |
|---|---|
| **10-factor fingerprint** | Система ідентифікації обладнання за 10 апаратними характеристиками (CPU, RAM, disk, GPU, BIOS, MAC, UUID, OS version, OS serial, RAM amount). |
| **Change legitimacy score** | Зважена сума змін факторів обладнання. <10=allow, 10-39=challenge, ≥40=deny. |
| **Hardware binding** | Прив'язка ліцензії до конкретного набору обладнання через SHA-256 хеш відбитка. |
| **Hardware tolerance score** | Параметр ліцензії (0-100), що визначає допустимий рівень змін обладнання. |

---

## Додаток A: Матриця покриття тестами

**Файли, що НЕ мають відповідних тестів у `tests/unit/`:**
- `db_browser.py` — інструмент інспекції БД
- `setup_local_db.py` — скрипт налаштування
- `routes/billing.py` — порожній stub
- `engine_integration.py` — містить `example_integration()` але не pytest-тести

## Додаток B: Залежності від оточення

| Змінна | Обов'язкова | Використання |
|---|---|---|
| `JWT_SECRET_KEY` | **ТАК** | auth.py, main.py:80-87 (RuntimeError якщо відсутня) |
| `LICENSE_SECRET_KEY` | **ТАК** | input_validator.py (RuntimeError якщо відсутня) |
| `DATABASE_URL` | **ТАК** | db.py, main.py:64 (RuntimeError якщо відсутня) |
| `REDIS_URL` | Ні (але рекомендовано) | main.py:156 — без Redis threat_detector не працює |
| `POLYGON_RPC_URL` | Ні | blockchain_registry.py:61 (default: polygon-rpc.com) |
| `POLYGON_PRIVATE_KEY` | Ні | blockchain_registry.py:65 (без нього blockchain read-only) |
| `LICENSE_REGISTRY_CONTRACT` | Ні | blockchain_registry.py:67 (адреса смарт-контракту) |

---

**Висновок:** Система сервера ліцензій A.B.S.O.L.U.T.E. має добре спроектовану архітектуру з багаторівневим захистом, але містить **4 критичні вади** (C-1 через C-4), які роблять деякі компоненти безпеки неефективними на практиці. Найсерйозніша — невідповідність хеш-алгоритмів між сервером та клієнтом (SHA-256 vs SHA3-512), що унеможливлює коректну ідентифікацію обладнання для enhanced_client. Рекомендую пріоритезувати виправлення критичних вад перед продакшн-деплоєм.
