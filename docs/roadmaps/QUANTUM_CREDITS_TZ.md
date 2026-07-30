# ТЕХНІЧНЕ ЗАВДАННЯ
## A.B.S.O.L.U.T.E. Quantum Credits — Сегмент Одноразових Клієнтів

**Статус:** ЗАПЛАНОВАНО (не реалізовано)  
**Автор системи:** Міронов Михайло Вікторович  
**Версія ТЗ:** 1.0 | **Дата:** Квітень 2026  
**Пріоритет:** СЕРЕДНІЙ (реалізувати після стабілізації core-системи)

---

## 1. МЕТА І ОБҐРУНТУВАННЯ

### 1.1 Проблема

Поточна модель (лише підписки від $1,000/міс) відсікає три великі сегменти:

| Сегмент | Хто | Проблема |
|---------|-----|---------|
| Стартапи / R&D | Дослідники, MVP-команди | $1K/міс — забагато для MVP |
| Держтендери | Держоргани, мерії | Потрібен разовий розрахунок, не підписка |
| Агентства / Інтегратори | IT-компанії, що вбудовують API в свої продукти | Хочуть платити тільки за реальне використання |

### 1.2 Рішення

**Quantum Credits (QC)** — внутрішня одиниця обчислення:

```
1 QC = 1 API-виклик до будь-якого квантового ендпоінту
       (незалежно від розміру батчу та кількості кубітів)
```

Обґрунтування одиниці: O(1) архітектура робить **вартість виклику** константною незалежно від кубітів. 1 виклик з batch=10,000 коштує системі ~1.15ms — те саме що 1 виклик з batch=1. Тому виклик = справедлива одиниця тарифікації.

### 1.3 Вплив на місію

60% від **усіх** надходжень (підписки + Credits) → фонд "Повернись живим". On-chain реалізація (Фаза 2) робить ці відрахування публічно верифікованими.

---

## 2. ФУНКЦІОНАЛЬНІ ВИМОГИ

### 2.1 Пакети Credits (Pay-as-you-go)

| Пакет | Credits | Ціна | Ціна/виклик | Термін дії |
|-------|---------|------|------------|------------|
| **Micro** | 1,000 QC | $50 | $0.050 | 90 днів |
| **Starter** | 10,000 QC | $400 | $0.040 | 180 днів |
| **Growth** | 100,000 QC | $2,500 | $0.025 | 365 днів |
| **Scale** | 1,000,000 QC | $20,000 | $0.020 | 365 днів |

**Overage для підписників:**

| Підписка | Включено QC/міс | Overage |
|----------|----------------|---------|
| Starter | 10,000 QC | $0.050/виклик |
| Professional | 100,000 QC | $0.020/виклик |
| Enterprise | 1,000,000 QC | $0.010/виклик |
| Unlimited | ∞ | — |

### 2.2 Endpoints (нові)

#### Управління кредитами
```
GET  /api/v1/billing/credits/balance      ← поточний баланс
GET  /api/v1/billing/credits/history      ← історія списань
POST /api/v1/billing/credits/purchase     ← купити пакет
POST /api/v1/billing/credits/promo        ← активувати промокод
```

#### Каталог і ціни
```
GET  /api/v1/billing/credits/packages     ← список пакетів (публічний)
GET  /api/v1/billing/credits/estimate     ← розрахувати вартість до виклику
```

#### Адмін
```
GET  /api/v1/admin/credits/overview       ← загальна статистика
POST /api/v1/admin/credits/grant          ← видати credits вручну (бонус, компенсація)
GET  /api/v1/admin/credits/ledger         ← повний ledger всіх транзакцій
```

### 2.3 Логіка авторизації

**Новий flow аутентифікації для pay-as-you-go:**

```
Без підписки → потрібен JWT + X-License-Key (тип: credits)
З підпискою  → як зараз (X-License-Key за рівнем), 
               але credits списуються якщо перевищено квоту
```

**Пріоритет перевірки в middleware:**

```
1. Чи є активна підписка?
   → Так: перевіряємо квоту підписки
     → Квота не вичерпана: дозволяємо, не списуємо QC
     → Квота вичерпана: перевіряємо QC-баланс (overage)
   → Ні: перевіряємо QC-баланс (pay-as-you-go)
     → Баланс > 0: дозволяємо, списуємо 1 QC
     → Баланс = 0: 402 Payment Required
```

### 2.4 Реєстрація без підписки

Новий flow для одноразового клієнта:

```
1. POST /api/v1/auth/register          ← реєстрація (email + password)
2. GET  /api/v1/billing/credits/packages ← вибір пакету
3. POST /api/v1/billing/credits/purchase ← оплата через Stripe
4. Отримує license_key типу "credits"   ← не прив'язаний до tier
5. Використовує API поки є QC
```

### 2.5 Поведінка при вичерпанні Credits

```json
HTTP 402 Payment Required
{
  "error": "insufficient_credits",
  "message": "Your Quantum Credits balance is 0. Purchase more to continue.",
  "current_balance": 0,
  "purchase_url": "https://absolute-quantum.com/billing/credits",
  "packages": [
    {"name": "Micro", "credits": 1000, "price_usd": 50},
    {"name": "Starter", "credits": 10000, "price_usd": 400}
  ]
}
```

**Попередження при низькому балансі (< 10% пакету):**
```
X-Credits-Balance: 87
X-Credits-Warning: low_balance
```

---

## 3. ТЕХНІЧНІ ВИМОГИ

### 3.1 Структура БД (нові таблиці в `realityforge.db`)

```sql
-- Баланс credits по кожному користувачу
CREATE TABLE credit_accounts (
    user_id         TEXT PRIMARY KEY,
    balance         INTEGER NOT NULL DEFAULT 0,  -- поточний баланс QC
    lifetime_earned INTEGER NOT NULL DEFAULT 0,  -- всього отримано за весь час
    lifetime_spent  INTEGER NOT NULL DEFAULT 0,  -- всього витрачено за весь час
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Повна історія всіх операцій з credits (незмінна)
CREATE TABLE credit_ledger (
    id              TEXT PRIMARY KEY,             -- UUID
    user_id         TEXT NOT NULL,
    amount          INTEGER NOT NULL,             -- + поповнення, - списання
    balance_after   INTEGER NOT NULL,             -- баланс після операції
    operation_type  TEXT NOT NULL,               -- 'purchase', 'api_call', 
                                                 --  'subscription_grant', 'promo',
                                                 --  'admin_grant', 'expiry', 'refund'
    job_id          TEXT,                        -- для api_call: посилання на job
    package_id      TEXT,                        -- для purchase: який пакет
    stripe_payment_id TEXT,                      -- для purchase: Stripe PI id
    expires_at      TEXT,                        -- коли ці credits спливають
    metadata        TEXT DEFAULT '{}',           -- JSON для додаткових даних
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);
CREATE INDEX idx_credit_ledger_user ON credit_ledger(user_id, created_at DESC);

-- Пакети credits (конфігурація, керується адміном)
CREATE TABLE credit_packages (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    credits_amount  INTEGER NOT NULL,
    price_cents     INTEGER NOT NULL,
    validity_days   INTEGER NOT NULL DEFAULT 365,
    is_active       INTEGER NOT NULL DEFAULT 1,
    stripe_price_id TEXT,                        -- Stripe Price ID
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Промокоди
CREATE TABLE promo_codes (
    code            TEXT PRIMARY KEY,
    credits_amount  INTEGER NOT NULL,
    max_uses        INTEGER NOT NULL DEFAULT 1,
    used_count      INTEGER NOT NULL DEFAULT 0,
    valid_until     TEXT,
    created_by      TEXT NOT NULL,               -- admin user_id
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);
```

### 3.2 Middleware зміни

**Файл: `api/middleware/license_checker.py`**

Розширити `__call__` для підтримки credits-type license:

```python
# Після валідації license_key додати:
if validation_result.get('type') == 'credits':
    balance = await self._check_and_deduct_credit(request, license_key)
    if balance < 0:
        return JSONResponse(
            status_code=402,
            content=self._insufficient_credits_response()
        )
    request.state.credit_balance = balance
    request.state.credits_mode = True
```

**Новий метод:**
```python
async def _check_and_deduct_credit(self, request: Request, license_key: str) -> int:
    """Atomically check and deduct 1 QC. Returns balance after deduction."""
    # Use SQLite transaction for atomicity
    # Returns -1 if insufficient balance
```

### 3.3 Stripe інтеграція

**Нові Stripe Products:**

```python
CREDIT_PACKAGES = {
    "micro":  {"credits": 1_000,     "price_cents": 5_000,    "validity_days": 90},
    "starter":{"credits": 10_000,    "price_cents": 40_000,   "validity_days": 180},
    "growth": {"credits": 100_000,   "price_cents": 250_000,  "validity_days": 365},
    "scale":  {"credits": 1_000_000, "price_cents": 2_000_000,"validity_days": 365},
}
```

**Webhook events:**
- `payment_intent.succeeded` → зарахувати credits на аккаунт
- `payment_intent.payment_failed` → нотифікувати клієнта
- `charge.refunded` → списати credits назад

### 3.4 Ліцензійні ключі для credits

**Новий тип ліцензії в `license_server.db`:**

```sql
-- Додаємо поле type до licenses
ALTER TABLE licenses ADD COLUMN type TEXT DEFAULT 'subscription';
-- type: 'subscription' | 'credits' | 'trial'

-- credits-ліцензія не має tier, але має user_id прив'язку
INSERT INTO licenses (license_key, user_id, tier, status, type)
VALUES ('QC-USER-HASH-XXXX', 'user@company.com', 'credits', 'active', 'credits');
```

**Формат credits license key:**
```
QC-{user_hash_8chars}-{random_16chars}
Приклад: QC-A3F7B2C1-8E9D2F3A4B5C6D7E
```

---

## 4. API СПЕЦИФІКАЦІЯ (нові ендпоінти)

### GET /api/v1/billing/credits/packages
**Публічний** — без auth.

```json
Response 200:
{
  "packages": [
    {
      "id": "micro",
      "name": "Micro",
      "credits": 1000,
      "price_usd": 50,
      "price_per_call_usd": 0.05,
      "validity_days": 90,
      "best_for": "Prototype / PoC"
    },
    {
      "id": "starter",
      "name": "Starter",
      "credits": 10000,
      "price_usd": 400,
      "price_per_call_usd": 0.04,
      "validity_days": 180,
      "best_for": "Small production workload"
    }
  ]
}
```

### POST /api/v1/billing/credits/purchase
**Auth required.**

```json
Request:
{
  "package_id": "starter",
  "payment_method_id": "pm_stripe_xxx"  // Stripe PaymentMethod
}

Response 200:
{
  "transaction_id": "credit-tx-uuid",
  "credits_added": 10000,
  "new_balance": 10087,
  "expires_at": "2027-04-19T00:00:00Z",
  "invoice_url": "https://invoice.stripe.com/...",
  "license_key": "QC-A3F7B2C1-8E9D2F3A4B5C6D7E"
}
```

### GET /api/v1/billing/credits/balance
**Auth required.**

```json
Response 200:
{
  "balance": 9234,
  "lifetime_earned": 11000,
  "lifetime_spent": 1766,
  "expires_breakdown": [
    {"credits": 9234, "expires_at": "2027-04-19T00:00:00Z"}
  ],
  "estimated_calls_remaining": 9234,
  "low_balance_warning": false
}
```

### GET /api/v1/billing/credits/history
**Auth required.**

```json
Response 200:
{
  "transactions": [
    {
      "id": "ledger-uuid",
      "type": "api_call",
      "amount": -1,
      "balance_after": 9234,
      "endpoint": "/api/v1/logistics/route",
      "timestamp": "2026-04-19T14:32:11Z"
    },
    {
      "id": "ledger-uuid-2",
      "type": "purchase",
      "amount": 10000,
      "balance_after": 10000,
      "package": "starter",
      "price_paid_usd": 400,
      "timestamp": "2026-04-19T10:00:00Z"
    }
  ],
  "total": 42
}
```

### GET /api/v1/billing/credits/estimate
**Без auth.** Допомагає клієнту розрахувати бюджет.

```
Query: ?calls_per_day=500&days=30
```

```json
Response 200:
{
  "estimated_calls": 15000,
  "recommended_package": "growth",
  "estimated_cost_usd": 375,
  "alternatives": [
    {"package": "starter", "shortage_calls": 5000, "suggestion": "buy 2x Starter"},
    {"package": "growth",  "surplus_calls": 85000, "valid_months": 5}
  ]
}
```

---

## 5. НЕФУНКЦІОНАЛЬНІ ВИМОГИ

### 5.1 Атомарність списання

Списання credits **MUST** бути атомарним:

```sql
BEGIN IMMEDIATE;
  SELECT balance FROM credit_accounts WHERE user_id = ? AND balance > 0;
  -- якщо balance = 0 → ROLLBACK, повернути 402
  UPDATE credit_accounts SET balance = balance - 1 WHERE user_id = ?;
  INSERT INTO credit_ledger (...) VALUES (...);
COMMIT;
```

При використанні Redis: DECR з перевіркою на 0 (атомарна операція).

### 5.2 Продуктивність

- Перевірка балансу: < 2ms (не повинна збільшувати latency API)
- Кешувати баланс в Redis: TTL 30 секунд
- При декременті: інвалідувати кеш

### 5.3 Expiry

Credits мають строк дії. Cron job щоночі:

```python
# Щодня о 00:05 UTC
DELETE FROM credit_ledger 
WHERE operation_type = 'purchase' 
  AND expires_at < datetime('now')
  AND id NOT IN (SELECT DISTINCT source_id FROM credit_ledger WHERE operation_type = 'expiry');

# Для кожного expiry — записати негативну транзакцію і знизити баланс
```

### 5.4 Аудит і звітність

- Кожне списання має `job_id` → повна трасабельність
- Admin endpoint `/admin/credits/ledger` — незмінна книга
- Щомісячний звіт: скільки QC витрачено, скільки коштів зібрано, скільки → Come Back Alive

---

## 6. БЕЗПЕКА

### 6.1 Захист від race conditions

Подвійне списання (double-spend) неможливе завдяки `BEGIN IMMEDIATE` SQLite transaction або Redis DECR атомарності.

### 6.2 Захист від зловживань

- Rate limit для `/credits/purchase`: максимум 5 покупок на годину з одного IP
- Максимум 10 активних credits-ліцензій на один email
- Аномалії: якщо витрата > 1000 QC/хвилину → alert адміну

### 6.3 Промокоди

- Одноразові за замовчуванням
- Час дії обмежений
- Логуються з IP активації

---

## 7. UX СЦЕНАРІЇ

### Сценарій 1: Дослідник з університету

```
1. Відкриває docs/for-clients/USAGE_GUIDE.md
2. Бачить "Try for $50" (Micro package)
3. Реєструється email + password
4. Оплачує карткою через Stripe Checkout
5. Отримує QC-ліцензію на email
6. Робить до 1,000 API викликів протягом 90 днів
7. Отримує попередження на email коли залишилось 10%
```

### Сценарій 2: IT-агентство

```
1. Проводить пілот для держклієнта (потребує 50,000 викликів)
2. Купує Growth пакет ($2,500)
3. Вбудовує API у свій продукт
4. Після пілоту — переводить клієнта на Enterprise підписку
5. Агентство отримує partner discount 15%
```

### Сценарій 3: Держоргани (тендерна логіка)

```
1. Тендер на "одноразовий розрахунок бюджету міста"
2. Закупляють Scale пакет ($20,000) через держзакупівлі
3. Використовують 50,000 QC з 1,000,000
4. Залишок переносять на наступний квартал
5. Звітність: blockchain запис підтверджує кожен виклик
```

---

## 8. МЕТРИКИ УСПІХУ

| KPI | Ціль (6 місяців після запуску) |
|-----|-------------------------------|
| Нові клієнти (credits-only) | ≥ 50 |
| Конверсія credits → підписка | ≥ 20% |
| ARPU credits-клієнта | ≥ $200 |
| Частка credits у доходах | 15–25% |
| Середній час до першого виклику | < 15 хвилин |

---

## 9. ЗАЛЕЖНОСТІ ТА ПЕРЕДУМОВИ

| Залежність | Статус | Необхідно перед стартом |
|------------|--------|------------------------|
| Stripe інтеграція | ✅ Є в коді (subscriptions.py) | Додати нові Products |
| JWT auth система | ✅ Готова | — |
| license_server.db схема | ✅ Є | Додати поле `type` |
| Redis (для кешу балансу) | ⚠️ Опційний | Є in-memory fallback |
| Email нотифікації | ❌ Немає | Потрібен SendGrid/SES |
| Polygon blockchain | ❌ Не розгорнуто | Тільки для Фази 2 |

---

*ТЗ підготовлено: Квітень 2026*  
*Автор системи: Міронов Михайло Вікторович*  
*60% доходів → фонд «Повернись живим» (ЗСУ)*
