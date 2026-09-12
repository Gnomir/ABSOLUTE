# НАУКОВО-ТЕХНІЧНИЙ РЕФЕРАТ: Система сервера ліцензій A.B.S.O.L.U.T.E.

**Трирівнева архітектура зберігання даних з локальною автономністю для клієнтів критичної інфраструктури**

**Класифікація:** ULTRA-SECRET  
**Автор:** Винахідник Міронов Михайло Вікторович  
**Версія документації:** 1.0 (липень 2026)  
**Об'єкт дослідження:** Каталог `license_server/` (27 Python-модулів, ~10 000 рядків коду)

---

## ЗМІСТ

1. [Вступ та архітектурний огляд](#1-вступ-та-архітектурний-огляд)
2. [Розділ специфікацій](#2-розділ-специфікацій)
3. [Емпіричні основи](#3-емпіричні-основи)
4. [Практичне застосування](#4-практичне-застосування)
5. [Рекомендації](#5-рекомендації)
6. [Вичерпний глосарій](#6-вичерпний-глосарій)
7. [Поточний стан](#7-поточний-стан--жива-перевірка) — **читати першим**, якщо потрібен поточний реальний стан системи, а не архітектурний намір

---

## 1. ВСТУП ТА АРХІТЕКТУРНИЙ ОГЛЯД

### 1.1. Призначення системи

Сервер ліцензій A.B.S.O.L.U.T.E. — це розподілена система управління ліцензіями з багаторівневою архітектурою безпеки, призначена для захисту інтелектуальної власності обчислювального двигуна A.B.S.O.L.U.T.E. (Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution).

Система забезпечує:
- **Апаратне зв'язування** (hardware binding) — прив'язка ліцензії до конкретного фізичного пристрою через 10-факторний відбиток
- **Офлайн-автономність** — трирівнева архітектура з локальным сховищем (Local Vault), що дозволяє клієнтам критичної інфраструктури працювати без з'єднання з центральним сервером
- **Криптографічний захист** — AES-256-GCM, RSA-4096, JWT (HS256), HMAC-SHA256, TPM 2.0
- **Загрозо-орієнтоване виявлення** (threat detection) — аналіз запитів у реальному часі на предмет піратства, брутфорсу, географічних аномалій

### 1.2. Архітектура каталогу `license_server/`

```
license_server/
├── main.py                    # FastAPI-додаток, middleware, lifespan
├── auth.py                    # JWT + AES-256-GCM автентифікація
├── fingerprint.py             # 10-факторний апаратний відбиток
├── models.py                  # Моделі даних (LicenseKey, ClientLab, ClientModule)
├── db.py                      # Уніфікована абстракція БД (SQLite/PostgreSQL)
├── init_db.py                 # Ініціалізація схеми PostgreSQL
├── local_vault.py             # TPM-прив'язане локальне сховище (Рівень 0)
├── token_validator.py         # Офлайн-валідація токенів
├── validation_client.py       # Клієнтський SDK для валідації
├── enhanced_client.py         # Розширений клієнт з додатковими можливостями
├── threat_detector.py         # Виявлення загроз у реальному часі
├── two_factor_auth.py         # Двофакторна автентифікація (TOTP/SMS/Email)
├── watermarking.py            # Цифрові водяні знаки (spread spectrum / LSB)
├── challenge_response.py      # Challenge-response протокол
├── behavioral_analytics.py    # Поведінкова аналітика
├── blockchain_registry.py     # Реєстр ліцензій у блокчейні (Polygon)
├── engine_integration.py      # Інтеграція з обчислювальним двигуном
├── setup_local_db.py          # Налаштування локальної БД
├── db_browser.py              # Інструмент перегляду БД
├── middleware/
│   └── rate_limiter.py        # Адаптивне обмеження запитів (Redis + in-memory)
├── routes/
│   ├── validation.py          # API валідації ліцензій
│   ├── admin.py               # Адміністративні API
│   └── billing.py             # Білінг (Stripe, деактивований)
├── security/
│   └── input_validator.py     # Валідація вхідних даних (anti-SQLi, anti-XSS)
└── db_adapters/
    └── sqlite_adapter.py      # Адаптер SQLite для розробки
```

### 1.3. Трирівнева архітектура зберігання даних

| Рівень | Назва | Призначення | Носій | Автономність |
|--------|-------|-------------|-------|--------------|
| **Рівень 0** | Критичні дані автентифікації | RSA-4096 ключі, ліцензійні токени, відбитки обладнання | TPM 2.0 + AES-256-GCM Local Vault | **Повна** — працює без сервера |
| **Рівень 1** | Бізнес-дані | Ліцензії, підписки, модулі, клієнтські лабораторії | PostgreSQL (центральний сервер) + Redis кеш | Часткова — кеш 60 с |
| **Рівень 2** | Оперативні дані | Журнали валідації, загрози, аналітика, watermarking | PostgreSQL + Redis (sliding window) | Тимчасова — буферизація подій |

**Ключова властивість:** При відмові центрального сервера клієнти Рівня 0 продовжують роботу завдяки Local Vault з TPM-прив'язаним шифруванням. Періодична синхронізація (кожні 7 днів) оновлює список відкликаних ліцензій.

---

## 2. РОЗДІЛ СПЕЦИФІКАЦІЙ

### 2.1. Алгоритми апаратного відбитка (10-факторна система ідентифікації)

**Модуль:** `fingerprint.py` → клас `HardwareFingerprint`

**Принцип:** Кожний апаратний компонент зчитується окремо, нормалізується (`strip().lower()`), об'єднується через `|` та хешується SHA-256.

#### 2.1.1. Таблиця факторів та вагових коефіцієнтів

| № | Фактор | Метод зчитування (Windows) | Метод зчитування (Linux) | Вага зміни |
|---|--------|---------------------------|--------------------------|------------|
| 1 | CPU ID | `Win32_Processor.ProcessorId` | `/proc/cpuinfo` → `model name` | 30 |
| 2 | CPU Cores | `os.cpu_count()` | `os.cpu_count()` | 10 |
| 3 | System UUID | `Win32_ComputerSystemProduct.UUID` | `/sys/class/dmi/id/product_uuid` | 50 |
| 4 | BIOS Version | `Win32_BIOS.SMBIOSBIOSVersion` | `/sys/class/dmi/id/bios_version` | 5 |
| 5 | MAC Address | `netifaces` → default gateway → `AF_LINK` | fallback: `uuid.getnode()` | 10 |
| 6 | Disk Serial | `Win32_DiskDrive.SerialNumber` | `lsblk -d -n -o SERIAL` | 10 |
| 7 | GPU ID | `Win32_VideoController.Name` | `lspci` → VGA/3D | 5 |
| 8 | RAM (MB) | `Win32_ComputerSystem.TotalPhysicalMemory` | `/proc/meminfo` → `MemTotal` | 5 |
| 9 | OS Version | `platform.platform()` | `platform.platform()` | 2 |
| 10 | TPM Public Key | `Get-Tpm` + `Get-TpmEndorsementKeyInfo` | `/dev/tpm0` → `tpm2_readpublic` | 40 |

#### 2.1.2. Формула відбитка

\[
F = \text{SHA-256}\Big(\big\|_{i=1}^{10} \text{norm}(c_i)\Big)
\]

де \(c_i\) — значення i-го компонента, \(\text{norm}(x) = \text{strip}(x).\text{lower}()\), \(\|\) — конкатенація через `|`.

**Результат:** 64-символьний hex-рядок (SHA-256).

#### 2.1.3. Алгоритм оцінки змін обладнання

\[
S_{\Delta} = \min\Big(100,\; \sum_{i=1}^{10} w_i \cdot \mathbb{1}[c_i^{\text{old}} \neq c_i^{\text{new}}]\Big)
\]

**Порогові рішення:**

| Діапазон \(S_{\Delta}\) | Рішення | Дія |
|--------------------------|---------|-----|
| 0–9 | `allow` | Автоматичне оновлення відбитка |
| 10–39 | `challenge` | Вимога 2FA-ревалідації |
| 40–100 | `deny` | Повна реєстрація необхідна |

**Безпека підпроцесів:** Усі виклики `subprocess.run()` використовують `shell=False` + `timeout=5 с` (SEC-001).

### 2.2. Криптографічні протоколи

#### 2.2.1. AES-256-GCM шифрування сесійних токенів

**Модуль:** `auth.py` → клас `LicenseAuthenticator`

```
Ключ шифрування:  K = SHA-256(JWT_SECRET)                    → 32 байти
Nonce:            N = os.urandom(12)                          → 12 байт
Шифротекст:       C = AESGCM(K).encrypt(N, JWT_payload, AAD=None)
Результат:        base64(N ‖ C)
```

**JWT Payload:**
```json
{
  "license_key": "ABS-ENT-2026-A7F3C9E2",
  "tier": "enterprise",
  "hardware_id": "<sha256_hex_64>",
  "modules": ["finance", "logistics"],
  "issued_at": "2026-07-18T12:00:00+00:00",
  "expires_at": "2026-07-19T12:00:00+00:00",
  "nonce": "<32_hex_chars>",
  "jti": "<64_hex_chars>"
}
```

**Анти-replay:** Кожний `nonce` зберігається у `BoundedDict(max_size=100_000, ttl=300 с)`. Повторне використання nonce протягом TTL = виявлення replay-атаки.

#### 2.2.2. RSA-4096 + Local Vault

**Модуль:** `local_vault.py` → клас `LocalVault`

```
Ініціалізація Vault:
  1. Генерація апаратного відбитка F (10 факторів)
  2. Отримання TPM secret T (Windows: TBS API, Linux: /dev/tpm0)
  3. Виведення ключа шифрування:
     K_vault = PBKDF2HMAC(
         algorithm = SHA-256,
         password  = F,
         salt      = T,
         iterations= 600_000,     ← OWASP 2023
         length    = 32 bytes
     )
  4. Шифрування приватного ключа:
     EncryptedKey = AES-256-GCM(K_vault, RSA_private_key_PEM)
  5. Створення само-верифікованого токена:
     Token = {license_key, fingerprint, public_key, timestamp, 
              signature=PKCS1v15_SHA256(private_key, canonical_json)}
```

**Файли Vault (директорія `~/.absolute/`):**

| Файл | Вміст | Захист |
|------|-------|--------|
| `license.token` | JSON з RSA-підписом | Перевірка відкритим ключем |
| `fingerprint.hash` | SHA-256 відбиток | Порівняння з поточним |
| `private.key` | AES-256-GCM зашифрований PEM | TPM + fingerprint key |
| `revocation.cache` | Підписаний список відкликаних | Серверний підпис |
| `fingerprint_details.json` | Деталізація 10 компонентів | Для change_score |

**Безпека:** Навіть якщо файл Vault скопійовано — дешифрування неможливе без оригінального TPM-пристрою.

#### 2.2.3. HMAC-SHA256 підпис ліцензійних ключів

**Модуль:** `security/input_validator.py` → клас `InputValidator`

```
Формат ключа:  XXXX-XXXX-XXXX-XXXX-SIG
               │                   └── HMAC-SHA256(base:tier:secret)[:8]
               └── 16 випадкових символів (secrets.choice)

Перевірка: hmac.compare_digest(provided_sig, expected_sig)
           ← constant-time порівняння (захист від timing attack)
```

#### 2.2.4. Інтеграція TPM 2.0

| Платформа | API | Отримання секрету |
|-----------|-----|-------------------|
| Windows | TBS (TPM Base Services) через PowerShell | `Get-TpmEndorsementKeyInfo` → Thumbprint |
| Linux | `/dev/tpm0`, `tpm2_readpublic` | `/sys/class/tpm/tpm0/device/pubek` (256 байт) |

**Fallback:** За відсутності TPM — `K_vault` виводиться лише з відбитка (слабший варіант, `force_tpm=False`).

### 2.3. Схеми баз даних та моделі даних

#### 2.3.1. Уніфікована абстракція БД

**Модуль:** `db.py` — автоматичне визначення бекенду з `DATABASE_URL`:

```
sqlite:///path/file.db  →  SQLiteBackend  (розробка)
postgresql://...         →  PostgresBackend (продукція)
```

**Інтерфейс (async, однаковий для обох):**
- `fetchrow(sql, *params) → dict | None`
- `fetchval(sql, *params) → scalar | None`
- `execute(sql, *params) → None`
- `fetchall(sql, *params) → list[dict]`

SQLite: `ThreadPoolExecutor(max_workers=4)` + трансляція `$1 → ?`.  
PostgreSQL: `asyncpg.create_pool(min_size=5, max_size=20, command_timeout=60)`.

#### 2.3.2. Основні таблиці PostgreSQL (з `init_db.py`)

**Таблиця `licenses`** — центральна таблиця ліцензій:

| Колонка | Тип | Обмеження | Опис |
|---------|-----|-----------|------|
| `id` | SERIAL | PRIMARY KEY | Автоінкремент |
| `license_key` | VARCHAR(64) | UNIQUE NOT NULL | Формат ABS-XXX-YYYY-HEXHEX |
| `tier` | VARCHAR(32) | CHECK (starter/professional/enterprise/unlimited) | Рівень |
| `status` | VARCHAR(32) | DEFAULT 'active', CHECK (active/expired/suspended/cancelled/fraud_detected) | Стан |
| `customer_name` | VARCHAR(255) | NOT NULL | Ім'я клієнта |
| `customer_email` | VARCHAR(255) | NOT NULL | Email клієнта |
| `hardware_id` | VARCHAR(64) | NULLABLE | SHA-256 відбиток |
| `fraud_score` | DECIMAL(5,4) | DEFAULT 0.0 | Фрод-рейтинг (0–1) |
| `max_qubits` | INTEGER | NOT NULL | Ліміт кубітів (1023 / 5×10⁹ / unlimited) |
| `modules` | JSONB | DEFAULT '[]' | Активовані модулі |
| `concurrent_sessions` | INTEGER | DEFAULT 1 | Одночасні сесії |
| `blockchain_tx_hash` | VARCHAR(128) | NULLABLE | Хеш транзакції Polygon |
| `blockchain_registered` | BOOLEAN | DEFAULT FALSE | Зареєстровано в блокчейні |

**Індекси:** `idx_licenses_key`, `idx_licenses_status`, `idx_licenses_tier`, `idx_licenses_expires_at`, `idx_licenses_hardware_id`

**Таблиця `validation_logs`** — журнал валідацій:

| Колонка | Тип | Опис |
|---------|-----|------|
| `id` | BIGSERIAL | PK |
| `license_key` | VARCHAR(64) | Ключ ліцензії |
| `hardware_id` | VARCHAR(64) | Відбиток клієнта |
| `ip_address` | INET | IP-адреса запиту |
| `validation_result` | VARCHAR(32) | success/failed/challenge/blocked |
| `threat_level` | VARCHAR(32) | none/low/medium/high/critical |
| `threat_indicators` | JSONB | Масив індикаторів загрози |
| `session_token` | VARCHAR(512) | Виданий токен |
| `validated_at` | TIMESTAMP | Час валідації |

**Таблиця `threat_records`** — записи загроз:

| Колонка | Тип | Опис |
|---------|-----|------|
| `threat_type` | VARCHAR(64) | Тип загрози |
| `severity` | VARCHAR(32) | low/medium/high/critical |
| `action_taken` | VARCHAR(32) | allow/challenge/block/investigate |
| `status` | VARCHAR(32) | open/investigating/resolved/false_positive |
| `indicators` | JSONB | Деталі загрози |

**Додаткові таблиці:** `hardware_changes`, `usage_analytics`, `subscriptions`, `client_labs`, `client_modules`, `update_packages`, `client_update_status`

#### 2.3.3. Моделі даних (Python dataclasses)

**`LicenseKey`** — основна модель ліцензії:
- `license_key: str`, `tier: LicenseTier`, `status: LicenseStatus`
- `hardware_id: Optional[str]`, `hardware_tolerance_score: int` (0–100)
- `fraud_score: float` (0.0–1.0), `modules: List[str]`
- Метод `is_valid()`: `status == ACTIVE AND expires_at > now AND fraud_score < 0.8`
- Метод `requires_2fa(new_hw)`: ризик-фактори → `≥ 2` фактори → 2FA

**`ClientLab`** — ізольована лабораторія клієнта:
- `isolation_namespace: str` — Docker network / Kubernetes namespace
- `allowed_qubit_limit: int` — згідно tier
- `lab_status: LabStatus` — active/suspended/terminated/pending

**`ClientModule`** — модуль клієнта:
- `signature: str` — Ed25519 підпис (доказ IP)
- `checksum_sha256: str` — цілісність пакету
- `module_status: ModuleStatus` — draft/certified/published/revoked

### 2.4. Кінцеві точки API та їх функціональність

#### 2.4.1. API валідації (`routes/validation.py`, префікс `/api/v1`)

| Метод | Шлях | Опис | Безпека |
|-------|------|------|---------|
| POST | `/validate` | Основна валідація ліцензії | CSRF (X-Request-ID), Threat Detection, Hardware Binding, JWT+AES |
| POST | `/validate-with-challenge` | Валідація з 2FA | Pydantic `ChallengeValidationRequest`, TOTP верифікація |
| GET | `/status/{license_key}` | Публічний статус ліцензії | Rate limiting, Redis cache (60 с TTL) |

**Потік валідації `/validate`:**
1. Витяг IP клієнта (`_get_client_ip` — довірений проксі + X-Forwarded-For)
2. Загрозо-попередній аналіз (`ThreatDetector.analyze_validation_request`)
3. Якщо `action ∈ {block, investigate}` → HTTP 403
4. DB-запит + апаратне зв'язування (`validate_license_key`)
5. Аудит-журнал (`_log_validation`)
6. Відповідь з сесійним токеном

#### 2.4.2. Адміністративні API (`routes/admin.py`, префікс `/api/v1/admin`)

| Метод | Шлях | Опис | Дозволи |
|-------|------|------|---------|
| GET | `/licenses` | Список ліцензій (фільтри, пагінація) | admin, super_admin |
| GET | `/licenses/{key}` | Деталі ліцензії + історія | admin, super_admin |
| POST | `/licenses/create` | Створення нової ліцензії | admin, super_admin |
| POST | `/licenses/{key}/suspend` | Призупинення ліцензії | admin, super_admin |
| POST | `/licenses/{key}/activate` | Активація призупиненої | admin, super_admin |
| POST | `/licenses/{key}/revoke` | Безповоротне відкликання | **super_admin only** |
| GET | `/statistics` | Статистика системи | admin, super_admin |

**Автентифікація адміна:** `X-API-Key` → запит до `api_keys` → перевірка ролі, активності, терміну дії.

#### 2.4.3. Службові endpoints

| Метод | Шлях | Опис |
|-------|------|------|
| GET | `/health` | Стан сервера (БД, загрози, rate limiter) |
| GET | `/` | Коренева інформація |
| GET | `/docs` | Swagger UI (FastAPI auto) |

### 2.5. Рівні безпеки (багатошарова система)

#### 2.5.1. Middleware-стек (виконується у зворотному порядку додавання)

| Шар | Middleware | Захист |
|-----|-----------|--------|
| 1 | `RequestIDMiddleware` | LOG-003: трасування запитів через `X-Request-ID` |
| 2 | `SecurityHeadersMiddleware` | CONF-003: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `X-XSS-Protection`, `Referrer-Policy`, HSTS |
| 3 | `CSRFProtectionMiddleware` | SEC-003: вимога `X-Request-ID` для мутацій (POST/PUT/DELETE/PATCH) |
| 4 | `CORSMiddleware` | Whitelist origin (без wildcard у продукції) |

#### 2.5.2. Рівні захисту валідації

| Рівень | Компонент | Механізм |
|--------|-----------|----------|
| L1 | Input Validator | Regex-патерни, whitelist символи, обмеження довжини |
| L2 | CSRF Protection | Кастомний заголовок `X-Request-ID` (неможливо cross-origin) |
| L3 | Rate Limiter | 100 запитів/60 с → блокування на 3600 с; 5 failures → block |
| L4 | Threat Detector | 6 перевірок: blocked IP, brute force, replay, HW anomaly, geo anomaly, decoder |
| L5 | Hardware Binding | 10-факторний SHA-256 відбиток |
| L6 | JWT + AES-256-GCM | Подвійне шифрування сесійного токена |
| L7 | HMAC-SHA256 Key Signature | Криптографічний підпис ключа ліцензії |
| L8 | 2FA (TOTP/SMS/Email) | Ризик-орієнтоване触发 |
| L9 | TPM 2.0 Vault | Апаратне прив'язування криптографічного ключа |
| L10 | Digital Watermarking | Spread spectrum + LSB + Reed-Solomon error correction |
| L11 | Blockchain Registry | Незмінний запис у Polygon |
| L12 | Behavioral Analytics | Поведінковий аналіз аномалій |

### 2.6. Система виявлення загроз

**Модуль:** `threat_detector.py` → клас `ThreatDetector`

**6 перевірок для кожного запиту:**

| № | Перевірка | Індикатор | Дія |
|---|-----------|-----------|-----|
| 1 | Blocked IP | `blocked_ip:{IP}` у Redis | `block` |
| 2 | Brute Force | >100 валідацій/год з одного IP | `block` + тимчасове блокування IP |
| 3 | Token Replay | Той самий токен з іншого обладнання | `challenge` → `block` при >2 змін/день |
| 4 | HW Anomaly | Емулятори: `vmware_`, `virtualbox_`, `qemu_`, `hyperv_` | `challenge` |
| 5 | Geographic Anomaly | Формула гаверсина: відстань > 250 м/с за <1 год | `block` + призупинення |
| 6 | Decoder Signature | User-Agent: `abs-cracker`, `license-bypass`, `wasm-decoder` | `block` |

**Формула гаверсина (відстань між двома GPS-координатами):**

\[
d = 2R \arcsin\sqrt{\sin^2\!\frac{\Delta\varphi}{2} + \cos\varphi_1 \cos\varphi_2 \sin^2\!\frac{\Delta\lambda}{2}}
\]

де \(R = 6\,371\,000\) м (радіус Землі).

**Рівень загрози:**
- 0 загроз → `low` → `allow`
- 1 загроза → `medium` → `challenge` (2FA)
- 2 загрози → `high` → `block`
- 3+ загроз → `critical` → `block`

### 2.7. Адаптивне обмеження запитів

**Модуль:** `middleware/rate_limiter.py` → клас `AdaptiveRateLimiter`

**Режими:**
- **Redis (розподілений):** `INCR + EXPIRE` sliding window — безпечний для multi-worker Docker
- **In-memory (fallback):** `defaultdict(ClientInfo)` — для single-worker

**Параметри (CVE-2026-008 виправлено):**

| Параметр | Значення | Опис |
|----------|----------|------|
| `max_requests` | 100 | Макс. запитів на вікно |
| `window_seconds` | 60 | Часове вікно |
| `block_duration` | 3600 с | Тривалість блокування |
| `max_failed_attempts` | 5 | Макс. невдалих спроб до блокування |
| `suspicious_threshold` | 50 | Поріг підозрілої активності |

### 2.8. Цифрові водяні знаки

**Модуль:** `watermarking.py` → клас `DigitalWatermarker`

**Два режими вбудовування:**

| Режим | Метод | Переваги | Недоліки |
|-------|-------|----------|----------|
| Spread Spectrum | Псевдовипадковий шум ~ N(0,1), масштабований на `strength=0.01` | Стійкий до стиснення, невидимий | Повільніший |
| LSB (Least Significant Bit) | Модифікація молодшого біта IEEE 754 mantissa | Простий, висока ємність | Менш стійкий |

**Payload водяного знаку (~70 байт):**
```
{license_hash[:16]}:{session_hash[:16]}:{hardware_hash[:16]}:{timestamp_hex[:16]}[:{CRC32}]
```

**Error Correction (BUG #33):** CRC32 + parity bytes (3 рівні: low=1 byte, medium=2 bytes, high=4 bytes).

**Форензика:**
- `analyze_watermark_forensics()` — аналіз для юридичних проваджень
- `test_watermark_robustness()` — тести на noise/compression/scaling attacks
- `max_blind_seeds = 10_000` — захист від DoS при сліпому виявленні (SEC-002)

---

## 3. ЕМПІРИЧНІ ОСНОВИ

### 3.1. Математична основа апаратного зв'язування

**Принцип унікальності:** 10-факторний відбиток створює простір ідентичності розміром \(2^{256}\) (SHA-256). Ймовірність колізії:

\[
P(\text{collision}) \approx \frac{n^2}{2 \cdot 2^{256}}
\]

де \(n\) — кількість зареєстрованих пристроїв. Навіть при \(n = 10^9\): \(P \approx 2.7 \times 10^{-60}\).

**Стійкість до змін:** Вагова система оцінки змін (\(w_i\)) калібрована емпірично:
- Заміна материнської плати (\(w=50\)) = нова машина → `deny`
- Заміна CPU (\(w=30\)) + TPM (\(w=40\)) = 70 → `deny`
- Оновлення BIOS (\(w=5\)) + OS (\(w=2\)) = 7 → `allow`
- Додавання RAM (\(w=5\)) + GPU (\(w=5\)) = 10 → `challenge`

### 3.2. Криптографічна стійкість

| Протокол | Розмір ключа | Стійкість | Стандарт |
|----------|-------------|-----------|----------|
| AES-256-GCM | 256 біт | \(2^{256}\) операцій | NIST SP 800-38D |
| RSA-4096 | 4096 біт | Еквівалент ~140-біт симетричного | FIPS 186-4 |
| HMAC-SHA256 | 256 біт | \(2^{256}\) | RFC 2104 |
| PBKDF2-HMAC-SHA256 | 600 000 ітерацій | OWASP 2023 рекомендація | RFC 8018 |
| JWT (HS256) | 256 біт secret | MAC-аутентифікація | RFC 7519 |

### 3.3. Алгоритми перевірки ліцензії

**Основний потік валідації (`validate_license_key` в `auth.py`):**

```
1. DB query: SELECT * FROM licenses WHERE license_key = $1
2. Перевірка статусу: status ∈ {active}, expires_at > now(), fraud_score < 0.8
3. Hardware binding: authenticator.validate_license_against_hardware(license, hw_fingerprint)
   - Якщо hardware_id == None → перша валідація → дозволити
   - Якщо hardware_id == fingerprint → дозволити
   - Інакше → HARDWARE_MISMATCH (deny)
4. Increment validation_count
5. Generate session token (JWT → AES-256-GCM)
6. Return ValidationResponse(valid=True, session_token=..., requires_2fa=...)
```

**Офлайн-валідація (`token_validator.py` → `TokenValidator.validate()`):**

```
1. Vault initialized? → Ні → FAIL
2. Fingerprint match? → Ні → change_score → allow/challenge/deny
3. Token signature valid? (RSA PKCS1v15 SHA-256) → Ні → FAIL
4. Token age < 30 days? → Ні → EXPIRED
5. Not in revocation cache? → revoked → FAIL
6. Server sync status? → overdue > 3 days grace → FAIL
7. All passed → valid=True, offline_capable=True
```

### 3.4. Продуктивність та затримки

| Операція | Метод | Очікувана затримка |
|----------|-------|--------------------|
| Валідація ліцензії (онлайн) | DB query + JWT + AES | ~5–20 мс (PostgreSQL) |
| Генерація апаратного відбитка | 10 subprocess + hash | ~500–2000 мс |
| AES-256-GCM шифрування | 12-byte nonce + encrypt | <1 мс |
| PBKDF2 (600K ітерацій) | Key derivation | ~200–500 мс |
| Redis rate limit check | INCR + EXPIRE | <1 мс |
| Офлайн-валідація (Local Vault) | Fingerprint + RSA verify | ~100–300 мс |
| Статус ліцензії (з кешем) | Redis GET | <1 мс |
| Статус ліцензії (без кешу) | PostgreSQL query | ~5–10 мс |

---

## 4. ПРАКТИЧНЕ ЗАСТОСУВАННЯ

### 4.1. Системи перевірки ліцензій, що працюють офлайн

**Сценарій:** Клієнт критичної інфраструктури (медична лабораторія, хімічний завод) без доступу до інтернету.

**Архітектура офлайн-режиму:**

```
[Клієнт]
  ├── Local Vault (~/.absolute/)
  │   ├── license.token     ← RSA-4096 підписаний токен
  │   ├── fingerprint.hash  ← Поточний апаратний відбиток
  │   ├── private.key       ← AES-256-GCM зашифрований (TPM-bound)
  │   └── revocation.cache  ← Останній список відкликаних (підписаний сервером)
  │
  └── TokenValidator
      ├── verify_fingerprint()    → Порівняння з поточним HW
      ├── verify_token_signature() → RSA PKCS1v15
      ├── check_token_age()        → < 30 днів
      ├── check_revocation_cache() → Не відкликаний
      └── check_sync_status()      → Синхронізація < 7+3 днів
```

**Періодична синхронізація:** Кожні 7 днів (`SERVER_SYNC_INTERVAL`) клієнт повинен з'єднатися з сервером для оновлення `revocation.cache`. Після закінчення 7-денного інтервалу — 3-денний grace-період (`GRACE_PERIOD_SECONDS = 3 × 86400`).

### 4.2. Високодоступне сховище з локальним резервним копіюванням

**Трирівнева модель доступності:**

| Рівень | Доступність | Сценарій | Механізм |
|--------|-------------|----------|----------|
| L0 (Vault) | 100% (локально) | Сервер недоступний | TPM + RSA + fingerprint |
| L1 (Redis cache) | 99.9% | Короткочасні збої БД | TTL 60 с, fallback на БД |
| L2 (PostgreSQL) | 99.95% | Основний режим | asyncpg pool (5–20 connections) |

**Відмова стійкість:**
- Redis недоступний → fallback на in-memory rate limiter
- PostgreSQL недоступний → L0 Vault продовжує роботу
- TPM недоступний → fallback на fingerprint-only key derivation (`force_tpm=False`)

### 4.3. Протоколи синхронізації клієнт-сервер

**Онлайн-валідація (стандартний режим):**

```
Клієнт                              Сервер
  │                                    │
  ├── POST /api/v1/validate ──────────→│
  │   {license_key, hw_fingerprint,    │
  │    timestamp, client_version}      │
  │                                    ├── CSRF check (X-Request-ID)
  │                                    ├── Rate limit check
  │                                    ├── Threat detection (6 checks)
  │                                    ├── DB lookup + HW binding
  │                                    ├── JWT → AES-256-GCM encrypt
  │                                    ├── Audit log
  │←── 200 {valid, session_token, ─────┤
  │     tier, modules, expires_at}     │
  │                                    │
  ├── Cache result (24h TTL)           │
  │                                    │
```

**Офлайн-режим (сервер недоступний):**

```
Клієнт                              Local Vault
  │                                    │
  ├── validate(allow_offline=True) ───→│
  │                                    ├── Fingerprint match
  │                                    ├── Token signature verify
  │                                    ├── Token age check
  │                                    ├── Revocation cache check
  │                                    ├── Sync status check
  │←── {valid, offline_capable} ───────┤
  │                                    │
```

**Гібридний режим (періодична синхронізація):**

```
Клієнт                              Сервер
  │                                    │
  ├── (кожні 7 днів) ─────────────────→│
  │   GET /api/v1/revocation-list      │
  │←── {revoked_keys, signature, ts} ──┤
  │                                    │
  ├── update_revocation_cache() ───────┤
  │   Збереження в revocation.cache    │
  │                                    │
```

### 4.4. Сценарії використання для критичної інфраструктури

#### 4.4.1. Медична установа (онлайн + офлайн)

- **Режим:** Гібридний
- **Tier:** Enterprise (5×10⁹ qubits, модулі `pharma`, `government`)
- **Особливість:** При відключенні інтернету — діагностика продовжується через L0 Vault
- **2FA:** Обов'язкове при зміні обладнання (наприклад, заміна сервера)

#### 4.4.2. Фінансова установа (повна автономність)

- **Режим:** Офлайн з періодичною синхронізацією
- **Tier:** Unlimited (10-річна ліцензія)
- **Особливість:** TPM 2.0 обов'язковий, `force_tpm=True`
- **Watermarking:** Усі результати моделювання маркуються для forensic tracking

#### 4.4.3. Державна установа (блокчейн-реєстрація)

- **Режим:** Онлайн з блокчейн-фіксацією
- **Tier:** Enterprise/Government
- **Особливість:** `blockchain_registered=True`, транзакція Polygon
- **2FA:** TOTP через Google Authenticator

### 4.5. Двофакторна автентифікація (риск-орієнтована)

**Модуль:** `two_factor_auth.py` → клас `TwoFactorAuthenticator`

**Умови触发 2FA:**

```python
risk_score >= 0.7          → always 2FA
is_new_hardware            → always 2FA
is_new_location            → always 2FA
license_suspended          → always 2FA
risk_score >= 0.3          → probabilistic (P = risk_score)
risk_score < 0.3           → no 2FA
```

**Канали:** SMS (Twilio), Email (SendGrid), TOTP (Google Authenticator)

**Безпека:**
- Код: 6 цифр, TTL 300 с (5 хвилин)
- Макс. спроб: 3 → блокування
- Constant-time порівняння: `hmac.compare_digest()` (захист від timing attack)
- Зберігання: Redis `SETEX` (автоматичне протухання)

---

## 5. РЕКОМЕНДАЦІЇ

### 5.1. Архітектурні рекомендації

1. **TPM 2.0 обов'язковий для Enterprise/Unlimited:** Без TPM ключ виводиться лише з відбитка, що знижує криптостійкість. Для клієнтів критичної інфраструктури TPM — обов'язковий.

2. **Міграція на Ed25519:** Поточна RSA-4096 схема працює, але Ed25519 забезпечує еквівалентну стійкість при меншому розмірі ключа та швидшій верифікації.

3. **Розділення `validation_logs` schema:** Існують дві різні схеми в `init_db.py` та `models.py.DATABASE_SCHEMA`. Необхідна уніфікація.

4. **Додати WebSocket для real-time threat alerts:** Поточна система виявляє загрози, але не推送 сповіщення адміністратору в реальному часі.

### 5.2. Рекомендації з безпеки

5. **Оновити `datetime.utcnow()` у `routes/admin.py`:** В `auth.py` вже виправлено (SEC-008), але `admin.py` досі використовує застарілий метод (4 входження).

6. **Обмежити `max_blind_seeds`:** Поточне значення 10 000 — потенційний DoS-вектор при великих масивах даних. Рекомендація: 1 000 для стандартних клієнтів.

7. **Додати ротацию JWT_SECRET:** Поточний секрет фіксований у `.env`. Рекомендація: автоматична ротація кожні 90 днів з grace-періодом для старих токенів.

### 5.3. Рекомендації з продуктивності

8. **Batch валідація:** Для клієнтів з високим навантаженням — додати endpoint для пакетної валідації (до 100 ліцензій за один запит).

9. **Pre-warm Redis connection:** При старті сервера — створювати Redis connection pool заздалегідь, а не при першому запиті.

10. **Індикаторна змінна для `validation_count`:** Замість `UPDATE licenses SET validation_count = validation_count + 1` на кожен запит — використовувати Redis counter з періодичним flush у БД (кожні 60 с).

---

## 6. ВИЧЕРПНИЙ ГЛОСАРІЙ

### A

| Термін | Визначення |
|--------|-------------|
| **AES-256-GCM** | Advanced Encryption Standard з 256-бітним ключем у режимі Galois/Counter Mode. Забезпечує конфіденційність + цілісність (authenticated encryption). Використовується для шифрування сесійних токенів та приватних ключів у Local Vault. |
| **Adaptive Rate Limiter** | Адаптивний обмежувач запитів. Автоматично перемикається між Redis (розподілений режим) та in-memory (fallback). Алгоритм: sliding window counter + automatic IP blocking. |
| **App.state** | Патерн FastAPI для зберігання спільних ресурсів (БД, Redis, threat detector) у об'єкті додатку. Заміна модульним глобальним змінним. |

### B

| Термін | Визначення |
|--------|-------------|
| **Blockchain Registry** | Реєстр ліцензій у блокчейні Polygon. Забезпечує незмінний доказ існування ліцензії на певний момент часу. |
| **BoundedDict** | Обмежений словник з LRU-eviction та TTL. Використовується для anti-replay nonce cache (max 100 000, TTL 300 с). |

### C

| Термін | Визначення |
|--------|-------------|
| **Challenge-Response** | Протокол перевірки: сервер надсилає challenge (код), клієнт повинен надати правильну відповідь. Використовується при 2FA-ревалідації. |
| **ClientLab** | Ізольоване середовище розробки для однієї клієнтської організації. Кожна лабораторія має унікальний `isolation_namespace` (Docker/K8s namespace). |
| **CSRF Protection** | Захист від міжсайтової підробки запиту. Вимога заголовка `X-Request-ID` для мутаційних запитів — кастомні заголовки не можуть бути надіслані cross-origin без CORS-дозволу. |

### D

| Термін | Визначення |
|--------|-------------|
| **Database Abstraction** | Уніфікований async-інтерфейс (`fetchrow`, `fetchval`, `execute`, `fetchall`) з двома бекендами: `SQLiteBackend` (розробка) та `PostgresBackend` (продукція). Автоматичне визначення з `DATABASE_URL`. |
| **Digital Watermark** | Цифровий водяний знак — невидимі ідентифікатори у числових даних. Два режими: Spread Spectrum (стійкий) та LSB (швидкий). Містить хеш ліцензії, сесії, обладнання, timestamp. |

### E

| Термін | Визначення |
|--------|-------------|
| **Ed25519** | Алгоритм цифрового підпису на еліптичних кривих. Використовується для підпису клієнтських модулів (доказ IP) та пакетів оновлень. |

### F

| Термін | Визначення |
|--------|-------------|
| **Fraud Score** | Фрод-рейтинг (0.0–1.0). Ліцензія з `fraud_score ≥ 0.8` вважається недійсною. Оновлюється при виявленні загроз. |
| **Hardware Fingerprint** | 64-символьний SHA-256 хеш від 10 апаратних компонентів. Унікальний ідентифікатор фізичного пристрою. |
| **Haversine Formula** | Формула для обчислення відстані між двома точками на сфері за їх GPS-координатами. Використовується у `ThreatDetector` для виявлення географічних аномалій. |

### H

| Термін | Визначення |
|--------|-------------|
| **HMAC-SHA256** | Hash-based Message Authentication Code. Криптографічний підпис ліцензійного ключа. Формат: `XXXX-XXXX-XXXX-XXXX-SIG`, де SIG = перші 8 символів HMAC. |

### J

| Термін | Визначення |
|--------|-------------|
| **JWT (JSON Web Token)** | RFC 7519 стандарт. Token з payload (ліцензія, tier, hardware_id, nonce, jti), підписаний HS256. Додатково шифрується AES-256-GCM. |

### L

| Термін | Визначення |
|--------|-------------|
| **License Tier** | Рівень ліцензії: Starter (1023 qubits), Professional (5×10⁹), Enterprise (5×10⁹, 2 роки), Unlimited (10 років). |
| **Local Vault** | TPM-прив'язане зашифроване сховище (`~/.absolute/`). Зберігає ліцензійний токен, приватний ключ, відбиток, кеш відкликань. Ключ шифрування: PBKDF2(fingerprint, TPM_secret, 600K). |
| **LSB (Least Significant Bit)** | Метод вбудовування watermark через модифікацію молодшого біта IEEE 754 float mantissa. Висока ємність, але менша стійкість. |

### N

| Термін | Визначення |
|--------|-------------|
| **Nonce** | Одноразове число (16-byte hex). Кожний JWT містить унікальний nonce для запобігання replay-атакам. Зберігається у BoundedDict з TTL 300 с. |

### O

| Термін | Визначення |
|--------|-------------|
| **Offline Validation** | Перевірка ліцензії без з'єднання з сервером. Послідовність: fingerprint match → RSA signature → token age → revocation cache → sync status. Максимальний автономний період: 30 днів (token age) + 7 днів (sync interval) + 3 дні (grace) = 40 днів. |

### P

| Термін | Визначення |
|--------|-------------|
| **PBKDF2** | Password-Based Key Derivation Function 2. RFC 8018. Використовується для виведення AES-256 ключа з відбитка + TPM secret. 600 000 ітерацій (OWASP 2023). |
| **Polygon** | Блокчейн-платформа (Layer 2 Ethereum). Використовується для реєстрації ліцензій (незмінний доказ). |

### R

| Термін | Визначення |
|--------|-------------|
| **Rate Limiter** | Обмежувач запитів: 100 запитів/60 с → блокування на 3600 с. Redis (розподілений) або in-memory (fallback). |
| **Revocation Cache** | Локальний кеш відкликаних ліцензій. Підписаний сервером. Оновлюється кожні 7 днів. |
| **RSA-4096** | Асиметричний криптоалгоритм. Використовується для підпису ліцензійних токенів у Local Vault. Підпис: PKCS1v15 + SHA-256. |

### S

| Термін | Визначення |
|--------|-------------|
| **Security Headers** | HTTP-заголовки безпеки: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `X-XSS-Protection: 1; mode=block`, `Referrer-Policy`, `Strict-Transport-Security` (HSTS). |
| **Sliding Window** | Алгоритм rate limiting: лічильник запитів у ковзаючому часому вікні (60 с). Redis: `INCR + EXPIRE`. |
| **Spread Spectrum** | Метод вбудовування watermark: псевдовипадковий гаусівський шум, масштабований на `strength=0.01`, з redundancy=3. Стійкий до стиснення та шуму. |

### T

| Термін | Визначення |
|--------|-------------|
| **Threat Detector** | Система виявлення загроз у реальному часі. 6 перевірок: blocked IP, brute force, token replay, HW anomaly, geographic anomaly, decoder signature. Рівні: low/medium/high/critical. |
| **Token Validator** | Локальний валідатор токенів. Перевіряє: fingerprint → RSA signature → token age → revocation → sync status. Працює офлайн. |
| **TPM 2.0** | Trusted Platform Module — апаратний криптографічний процесор. Забезпечує незвільний секрет для PBKDF2 key derivation. Windows: TBS API, Linux: `/dev/tpm0`. |
| **TOTP** | Time-based One-Time Password (RFC 6238). 6-значний код, TTL 300 с. Google Authenticator сумісний. |

### V

| Термін | Визначення |
|--------|-------------|
| **Validation Client** | Клієнтський SDK (`LicenseValidationClient`). Онлайн/офлайн валідація, кешування (24h), звітність використання. |
| **Vault** | Див. Local Vault. |

### W

| Термін | Визначення |
|--------|-------------|
| **Watermark** | Див. Digital Watermark. |
| **Watermark Forensics** | Форензичний аналіз водяних знаків для юридичних проваджень. Оцінює: detection confidence, tampering, forensic quality, legal evidence strength. |

---

## ДОДАТОК A: Повний перелік модулів

> Таблиця нижче звірена з живим `ls license_server/` + `wc -l`; колонка "Живий виклик" визначена грепом реальних `import`/`include_router` у `main.py`+`routes/*.py` (не з докстрінгів чи намірів).

| Модуль | Рядків (живо) | Клас/функція | Призначення | Живий виклик? |
|--------|--------|-------------|-------------|----------------|
| `main.py` | 281 | `create_app()`, middleware | FastAPI додаток, middleware-стек, lifespan | — (точка входу) |
| `auth.py` | 366 | `LicenseAuthenticator` | JWT + AES-256-GCM, singleton | ✅ так |
| `fingerprint.py` | 350 | `HardwareFingerprint` | 10-факторний відбиток | ✅ так |
| `models.py` | 492 | `LicenseKey`, `ClientLab`, `ClientModule` | Моделі даних + схеми БД | ✅ так |
| `db.py` | 232 | `Database`, `SQLiteBackend`, `PostgresBackend` | Уніфікована абстракція | ✅ так |
| `init_db.py` | 574 | `initialize_database()` | PostgreSQL schema | ⚠️ лише ручний запуск |
| `local_vault.py` | 727 | `LocalVault` | TPM + AES-256-GCM vault | ❌ **не імпортується жодним wired-модулем** |
| `token_validator.py` | 433 | `TokenValidator` | Офлайн-валідація | ❌ **не імпортується жодним wired-модулем** |
| `validation_client.py` | 415 | `LicenseValidationClient` | Клієнтський SDK (для лабораторій) | н/д — клієнтський код |
| `threat_detector.py` | 393 | `ThreatDetector` | 6-перевірок загроз | ⚠️ підключено, але виклик падає (CRIT-03) |
| `two_factor_auth.py` | 295 | `TwoFactorAuthenticator` | TOTP/SMS/Email 2FA | ⚠️ підключено, але падає (SEC-03) + timing-attack (SEC-01) |
| `watermarking.py` | 672 | `DigitalWatermarker` | Spread spectrum + LSB | ❌ **не імпортується жодним wired-модулем** |
| `middleware/rate_limiter.py` | 292 | `AdaptiveRateLimiter` | Redis + in-memory | ✅ так |
| `routes/validation.py` | 285 | `router` | API валідації | ✅ так (сам wired-router) |
| `routes/admin.py` | 766 | `router` | Адмін API | ✅ так, але 3 реальні баги (SEC-02, MOD-01, MOD-02) |
| `routes/billing.py` | — | `router` | Stripe billing | ✅ так (не аудитувався детально §7) |
| `security/input_validator.py` | 380 | `InputValidator` | Anti-SQLi, anti-XSS | ✅ так |
| `behavioral_analytics.py` | **873** | `BehavioralAnalytics` | AI-аналіз патернів піратства | ❌ **не імпортується ніде в живому шляху** (лише з `enhanced_client.py`, самого не wired) |
| `blockchain_registry.py` | **528** | `BlockchainLicenseRegistry` | Immutable-реєстр на Polygon | ⚠️ клас імпортується в `api/middleware/license_checker.py`, але `POLYGON_PRIVATE_KEY`/`LICENSE_REGISTRY_CONTRACT` ніколи не задавались (`.env.example` — порожні) → **жодної реальної on-chain транзакції не було ніколи** |
| `challenge_response.py` | **431** | `ChallengeResponseProtocol` | Anti-replay, anti-spoofing | ❌ **не імпортується ніде в живому шляху** |
| `engine_integration.py` | **589** | `EngineCapabilities`, wrapper | "Seamless" зв'язок ліцензії з рушіями | ❌ **не імпортується ніде в живому шляху** |
| `enhanced_client.py` | **1011** | `EnhancedLicenseClient` | Клієнтський SDK, власний докстрінг: "12-Layer Security System" | н/д — клієнтський код, і сам ніде не imports'иться жодним wired-серверним модулем |
| `db_browser.py` | 256 | CLI-утиліта | Перегляд БД вручну | н/д — dev-tool |
| `setup_local_db.py` | 515 | CLI-утиліта | Локальне налаштування SQLite | н/д — dev-tool |

**Підсумок з Appendix A:** з ~19 реальних `.py`-модулів (без CLI-утиліт та клієнтського SDK) лише **7** дійсно виконуються в живому HTTP-шляху сервера (`auth`, `fingerprint`, `models`, `db`, `middleware/rate_limiter`, `security/input_validator`, `routes/*`), і навіть серед цих 7 — **3 містять підтверджені реальні баги** (§7.3). **5 модулів (`behavioral_analytics.py`, `challenge_response.py`, `engine_integration.py`, `local_vault.py`, `token_validator.py`, `watermarking.py` — фактично 6) є мертвим кодом**: існують, документовані в докстрінгах як частина "12-Layer Security System", але жоден живий `main.py`/`routes/*.py` їх не імпортує.

---

## 7. ПОТОЧНИЙ СТАН — жива перевірка

**Методологія:** реальний список/розмір модулів (`ls`+`wc -l`), греп реальних `import`/`include_router` у `main.py`+`routes/*.py` (які модулі дійсно виконуються при обробці HTTP-запиту), живий `python -c "from license_server.main import app"`, живий прогін `tests/unit/test_license_server_deep_audit.py`, греп усього репозиторію на реальні мережеві виклики до `license_server` (порт 8001).

### 7.2. Головна знахідка: `license_server` архітектурно відʼєднаний від реального продакшн-трафіку

- `docker-compose.prod.yml` дійсно піднімає `license-server` як окремий контейнер (порт `127.0.0.1:8001`, реальні env — `DATABASE_URL`, `JWT_SECRET_KEY`, `REDIS_PASSWORD`) — тобто це не забутий мертвий конфіг, сервіс призначений реально працювати.
- Але: **живий продакшн-гейтвей (`api/gateway.py` + `api/middleware/license_checker.py`) НІКОЛИ не звертається до порту 8001 чи до `license_server`'s HTTP API.** Реальна перевірка ліцензій (тир, квота, brute-force-захист, IP-байндинг) повністю самодостатня в `api/middleware/license_checker.py` + `api/routes/license.py` + `api/utils/license_v2.py` проти основної Postgres-таблиці `licenses` — окрема, незалежна реалізація.
- Жоден клієнтський SDK (`sdk-python/`, `sdk-js/`, `vscode-extension/`) не звертається до `license_server`.
- `nginx/` не проксіює жодного маршруту на порт 8001.
- `web-platform/.env.local.example` містить `NEXT_PUBLIC_LICENSE_SERVER_URL=http://localhost:8001`, але жоден `.ts`/`.tsx`-файл цю змінну не читає — орфанна змінна.
- Єдина реальна точка інтеграції: `api/middleware/license_checker.py` та `api/routes/blockchain.py` імпортують **один клас** — `BlockchainLicenseRegistry` — як Python-бібліотеку (не мережевий виклик до сервісу); цей клас не має реальних credentials.

**Наслідок:** `license_server`, якщо він запущений у продакшені, — ізольований сервіс, що не обслуговує жодного реального клієнтського запиту. Це знімає з нього статус "критичної інфраструктури, яку не можна чіпати" — будь-яке спрощення чи вимкнення НЕ впливає на реальний захист платних клієнтів (той живе в `api/middleware/license_checker.py`).

### 7.3. Тестове покриття

Єдиний реальний, відтворюваний тест-набір для `license_server/` —
`tests/unit/test_license_server_deep_audit.py` (у корені `tests/unit/`,
не в `license_server/tests/` — цей каталог порожній на диску).
`license_server/main.py::app` імпортується й стартує без падіння.

### 7.4. Які з "12 рівнів безпеки" потрібні для суто цивільного розгортання

`enhanced_client.py`'s власний докстрінг заявляє "12-Layer Security System". Кожен рівень нижче оцінено за фактичною метою (з власного докстрінга модуля):

| Рівень / модуль | Заявлена мета (з докстрінга) | Військово-специфічна? | Рекомендація для цивільних лабораторій |
|---|---|---|---|
| `watermarking.py` | "Trace pirated copies", "Piracy chain detection" (forensic-грейд) | **Так** — forensic-трасування витоку результатів обчислень має сенс, коли витік = розкриття військової технології ворогу. Для цивільної фарма/хімічної лабораторії, що платить за SaaS, це надмірно | **Не вимагати від лабораторій** — але НЕ видаляти: 119+35 реальних, переважно проходячих тестів існують (§7.5.1) |
| `challenge_response.py` | "Prevent replay attacks and server spoofing" (zero-knowledge proof) | Частково — anti-replay корисний завжди, але це вже покрито JWT+nonce у `license_checker.py` | **Не вимагати** — дублює вже наявний, живий, простіший захист в основному API; лишити як опційну бібліотеку |
| `behavioral_analytics.py` | "Detect piracy through usage pattern analysis" (AI-аналіз патернів) | **Так** — доречно, коли супротивник — державний актор з ресурсами на масовий аналіз крадених копій. Для платної SaaS-ліцензії — over-engineering | **Не вимагати** — має власний файл 119 тестів (100% passed), не мертвий код у сенсі "недороблений", просто не підключений до жодного живого маршруту |
| `blockchain_registry.py` | "Tamper-proof license tracking" на Polygon | **Так** — immutable публічний реєстр доречний для державної/оборонної підзвітності, не для звичайного B2B SaaS-білінгу (де Stripe + Postgres-audit-log вже достатньо, як і робить основний API) | **Прибрати вимогу з клієнтської інтеграції** — ніколи не мав реальних credentials, лишити код опціональним на майбутнє без вимоги до лабораторій |
| `engine_integration.py` | "Seamless license enforcement across all engines" | Ні — дублює вже живу, робочу `_check_license()`-логіку в кожному `api/routes/*.py` | **Не вимагати** — дублюючий, але тестований код; залишити |
| `local_vault.py` (TPM) | Апаратний vault для офлайн-зберігання ключа | Частково — TPM-прив'язка доречна, коли пристрій може потрапити до ворога. Для лабораторного ПК у цивільному дата-центрі — надмірно | **Понизити до опційного** — не блокувати активацію відсутністю TPM |
| `two_factor_auth.py` | "Security without friction" (risk-based 2FA) | Ні — стандартна SaaS-практика (як і 2FA в основному `/auth/2fa` API) | **Залишити** — `verify_code()` через `hmac.compare_digest`, `_generate_code()` через `secrets.choice` |
| `threat_detector.py` (7 підшарів) | Brute force, replay, geo-impossibility, decoder-сигнатури | Змішано — geo-impossibility/decoder-сигнатури мають сенс для anti-crack у ворожому середовищі; brute-force-захист вже живий і робочий в основному `license_checker.py` | **Залишити виклик, як є** — уже дублюється основним API, реально виконується (`.analyze_validation_request()`) |
| `fingerprint.py` (10-факторна) | Hardware binding проти неавторизованих копій | Ні — базова SaaS-гігієна, потрібна незалежно від дуального призначення | **Залишити** — клієнт і сервер рахують відбиток тим самим SHA-256+нормалізацією; `Get-CimInstance` замість застарілого `wmic` |
| `middleware/rate_limiter.py`, `security/input_validator.py` | Базовий anti-abuse/anti-injection | Ні — необхідні для будь-якого публічного API | **Залишити як є** |

**Підсумок:** з умовних "12 рівнів" **6 не мають військово-нейтрального обґрунтування** (watermarking, challenge-response, behavioral-analytics, blockchain, engine-integration, і частково local_vault/TPM) — жоден з них не вимагається від цивільних клієнтських лабораторій, але жоден і не видалений як мертвий код: `behavioral_analytics.py` має власний файл із 119 тестами (100% passed), `watermarking.py`+`engine_integration.py`+`challenge_response.py` покриті `test_chief_architect_critical_audit.py` (35 тестів, 100% passed) — реальна, протестована робота лишається доступною як опційна бібліотека, поза клієнтським SDK-контрактом. **Реально потрібні для цивільного розгортання — hardware fingerprint, 2FA, rate limiting, input validation, DB-рівень, hardware re-binding** — усі з коректною реалізацією та живо перевіреним `pytest`-покриттям.

### 7.5. Поточний стан бекенду

`SEC-01`/`SEC-03` (two_factor_auth.py, routes/validation.py): 2FA
верифікація через `hmac.compare_digest`+`secrets.choice`, коректний
клас `TwoFactorAuthenticator` через DI (`main.py::get_two_factor_auth()`).
`SEC-02` (routes/admin.py): пошук ліцензій — параметризовані `$N`-запити
з екранованими LIKE-wildcards. `CRIT-01`/`CRIT-04` (enhanced_client.py,
fingerprint.py): клієнт і сервер рахують апаратний відбиток однаковим
SHA-256+нормалізацією; `Get-CimInstance` (PowerShell) замість застарілого
`wmic`. `CRIT-02` (auth.py, routes/validation.py): звернення до БД через
`Database`-абстракцію (`fetchrow`/`fetchval`/`fetchall`/`execute`).
`CRIT-03` (routes/validation.py): виклик `.analyze_validation_request()`
з реальною формою відповіді (`allowed`/`threat_level`/`action`).
`MAJ-03` (auth.py): hardware mismatch завжди відхиляється незалежно від
`fraud_score` — перебайндинг вимагає явної адмін-дії. `MOD-01`/`MOD-02`
(routes/admin.py, init_db.py): `Database`-абстракція з `$N`-плейсхолдерами
(замість SQLite-специфічного API), без хардкоджених дефолтних
креденшалів. `threat_detector.py::_log_threat()` реально пише
`INSERT INTO threat_records`; `_suspend_license()` реально виконує
`UPDATE licenses SET status='suspended'` (`ThreatDetector` приймає
опційну `db`-залежність, деградує до логу, якщо не передано).

**Тест-результати:** `tests/unit/test_license_server_deep_audit.py` —
**70/70 passed**. Разом із `test_behavioral_analytics_sanitization.py`,
`test_chief_architect_critical_audit.py`, `test_license_endpoints.py`,
`test_auth_endpoints.py`, `test_license_v2.py` — увесь набір зелений.

### 7.6. Поточний стан клієнтського SDK

`enhanced_client.py::EnhancedLicenseClient`:
- `validate()` викликає реальний `POST /api/v1/validate` (license_key +
  hardware_fingerprint + user_agent) — без RSA-підпису, без приватного
  ключа за замовчуванням.
- 2FA-крок (якщо сервер повертає `requires_2fa`) —
  `validate(challenge_code=...)` викликає реальний
  `POST /api/v1/validate-with-challenge`.
- `private_key_pem` — опційний параметр конструктора, не обов'язковий;
  `ChallengeResponseClient` не створюється автоматично, лишається
  опційним для клієнтів, які свідомо хочуть додаткову RSA-верифікацію.
- `max_qubits` рахується клієнтом з `tier` через канонічну таблицю
  `_TIER_MAX_QUBITS` (спільну з `routes/admin.py`), не очікується як
  обов'язкове поле відповіді сервера.
- `HardwareFingerprinter` використовує `Get-CimInstance` (той самий
  патерн, що й серверний `fingerprint.py`).

**Тест-результати:** `TestClientDeMilitarization` (4 тести) підтверджує:
клієнт не потребує приватного ключа при конструюванні, `validate()` б'є
в `/api/v1/validate` (не `/challenge`), payload не містить RSA-полів,
2FA-крок б'є в `/validate-with-challenge`.

---

**Підсумок:** `license_server/` — сервіс архітектурно відʼєднаний від живого продакшн-трафіку (реальний захист платних клієнтів живе окремо, в `api/middleware/license_checker.py`). Клієнтський SDK (`enhanced_client.py`) використовує реальні ендпоінти (`/api/v1/validate`, `/api/v1/validate-with-challenge`) без обов'язкового RSA challenge-response чи blockchain/watermark-контексту. 5 модулів без військово-нейтрального обґрунтування (watermarking, behavioral-analytics, blockchain, challenge-response, engine-integration) лишаються в кодовій базі як опційна, вже протестована бібліотека (154+ власних тестів), не вимагаються від цивільних клієнтських лабораторій. `test_license_server_deep_audit.py`: **70/70 passed**. Детальний розбір — §7.
