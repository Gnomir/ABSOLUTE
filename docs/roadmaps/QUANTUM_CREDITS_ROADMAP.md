# ДОРОЖНЯ КАРТА РОЗРОБКИ
## A.B.S.O.L.U.T.E. Quantum Credits — Сегмент Одноразових Клієнтів

**Статус:** ЗАПЛАНОВАНО | **Старт:** після стабілізації core-системи  
**Автор системи:** Міронов Михайло Вікторович  
**Загальна тривалість:** ~9 тижнів (3 фази)

---

## ОГЛЯД ФАЗ

```
ФАЗА 1 ──── ФАЗА 2 ──── ФАЗА 3
  MVP         Growth      On-Chain
 3 тижні     3 тижні      3 тижні
                                    
[Credits DB] [Stripe Pay] [Polygon]
[Middleware] [Email Notif][Token DEX]
[Admin API]  [Analytics]  [Governance]
```

---

## ФАЗА 1: MVP — Credits Engine (3 тижні)

**Мета:** Мінімальна робоча система credits. Клієнт може купити, витратити, перевірити баланс.

---

### Тиждень 1 — База даних і ядро

**Пріоритет: КРИТИЧНИЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Схема БД | `api/routes/compute_db.py` | 2 год | Таблиці `credit_accounts`, `credit_ledger`, `credit_packages`, `promo_codes` |
| CreditManager клас | `api/routes/credits.py` (новий) | 4 год | Методи: `get_balance()`, `deduct()`, `add()`, `get_history()` — атомарні SQLite транзакції |
| Seeds пакетів | `data/realityforge.db` | 1 год | Заповнити `credit_packages` чотирма базовими пакетами |
| Unit tests | `tests/unit/test_credits.py` | 3 год | Атомарність списання, expiry, від'ємний баланс |

**Checkpoint:** `python -m pytest tests/unit/test_credits.py -q` → все зелене.

---

### Тиждень 2 — Middleware і API

**Пріоритет: КРИТИЧНИЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Credits middleware | `api/middleware/license_checker.py` | 3 год | Розширити `__call__`: перевірка типу ліцензії, атомарне списання, 402 відповідь |
| Redis кеш балансу | `api/middleware/license_checker.py` | 2 год | TTL 30с, інвалідація при декременті |
| GET /credits/balance | `api/routes/credits.py` | 1 год | |
| GET /credits/history | `api/routes/credits.py` | 1 год | Пагінація |
| GET /credits/packages | `api/routes/credits.py` | 1 год | Публічний ендпоінт |
| GET /credits/estimate | `api/routes/credits.py` | 2 год | Калькулятор бюджету |
| Headers у відповідях | `api/middleware/license_checker.py` | 1 год | `X-Credits-Balance`, `X-Credits-Warning` |

**Checkpoint:** `curl /api/v1/billing/credits/balance` повертає коректний баланс з Redis кешем.

---

### Тиждень 3 — Admin API і ліцензії

**Пріоритет: ВИСОКИЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Credits license type | `license_server/` | 2 год | Нове поле `type='credits'` в licenses, генерація `QC-XXXX-XXXX` ключів |
| Admin: overview | `api/routes/admin.py` | 2 год | GET /admin/credits/overview |
| Admin: grant credits | `api/routes/admin.py` | 1 год | POST /admin/credits/grant |
| Admin: ledger | `api/routes/admin.py` | 2 год | GET /admin/credits/ledger |
| Expiry cron | `scripts/credits_expiry.py` | 2 год | Щоденний скрипт списання прострочених credits |
| Інтеграційні тести | `tests/integration/test_credits_flow.py` | 3 год | Повний flow: реєстрація → купівля → виклик → перевірка балансу |

**Checkpoint Фази 1:**
```
✅ Клієнт може отримати credits (вручну через admin)
✅ Credits списуються при кожному API-виклику
✅ При балансі 0 → 402 Payment Required
✅ Admin бачить ledger
✅ Тести: 15+ нових тестів, всі зелені
```

---

## ФАЗА 2: Growth — Stripe та Нотифікації (3 тижні)

**Мета:** Клієнт може самостійно купити credits карткою. Email-нотифікації. Аналітика.

---

### Тиждень 4 — Stripe Payments

**Пріоритет: КРИТИЧНИЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Stripe Products setup | `scripts/setup_stripe_credits.py` | 2 год | Створити 4 Products і Prices в Stripe Dashboard |
| POST /credits/purchase | `api/routes/credits.py` | 4 год | Stripe PaymentIntent → при успіху зарахувати credits |
| Stripe webhook handler | `api/routes/subscriptions.py` | 3 год | `payment_intent.succeeded`, `charge.refunded` |
| Checkout session | `api/routes/credits.py` | 2 год | Hosted Stripe Checkout для клієнтів без JS-інтеграції |
| POST /credits/promo | `api/routes/credits.py` | 2 год | Активація промокоду |

**Checkpoint:** Реальна оплата $50 через Stripe Test Mode → 1,000 QC на акаунт.

---

### Тиждень 5 — Email та Onboarding

**Пріоритет: СЕРЕДНІЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Email сервіс | `utils/email_service.py` (новий) | 3 год | SendGrid/AWS SES інтеграція |
| Welcome email | `utils/email_service.py` | 1 год | При першій купівлі credits |
| Low balance alert | `utils/email_service.py` | 2 год | При залишку < 10% + < 5% |
| Expiry warning | `utils/email_service.py` | 1 год | За 7 днів до закінчення |
| Invoice email | `utils/email_service.py` | 1 год | PDF інвойс після оплати |
| Self-registration flow | `api/routes/auth.py` | 2 год | Автоматична видача credits-ліцензії при реєстрації |

**Checkpoint:** Email надходить при low balance і після оплати.

---

### Тиждень 6 — Аналітика і звітність

**Пріоритет: СЕРЕДНІЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Charity tracking | `business/db_handler.py` | 2 год | Окремо відстежувати 60% від credits-доходів |
| Admin analytics | `api/routes/admin.py` | 3 год | MRR, conversion rate, top users, by endpoint |
| Monthly report | `scripts/monthly_report.py` | 3 год | PDF/JSON звіт: доходи credits, відрахування в фонд |
| ROI калькулятор оновлення | `api/routes/roi.py` | 2 год | Додати credits-mode в розрахунок |
| Dashboard web | `web-platform/` | 4 год | Сторінка Credits у веб-дашборді: баланс, графік витрат |

**Checkpoint Фази 2:**
```
✅ Клієнт купує credits повністю самостійно (Stripe)
✅ Email нотифікації працюють
✅ Admin бачить revenue аналітику
✅ Web dashboard показує credits-баланс
✅ Charity відрахування відстежуються окремо
```

---

## ФАЗА 3: On-Chain — Polygon Token (3 тижні)

**Мета:** $QABS utility token на Polygon. Credits = on-chain токени. Публічна верифікація місії.

**Передумова:** POLYGON_RPC_URL, POLYGON_PRIVATE_KEY, LICENSE_REGISTRY_CONTRACT налаштовані.

---

### Тиждень 7 — Smart Contract

**Пріоритет: СЕРЕДНІЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| ERC-20 контракт $QABS | `contracts/QABSToken.sol` (новий) | 8 год | Mintable, Burnable, Pausable. 60% charity wallet hardcoded |
| Deploy на Polygon Mumbai | `scripts/deploy_token.py` | 2 год | Testnet спочатку |
| Token-to-credits bridge | `license_server/blockchain_registry.py` | 4 год | Зберегти $QABS → отримати credits |
| Credits-to-token burn | `license_server/blockchain_registry.py` | 3 год | При використанні credits → burn токени |

**Checkpoint:** Smoke test на Mumbai testnet: mint → bridge → use → burn.

---

### Тиждень 8 — Mainnet і DEX

**Пріоритет: СЕРЕДНІЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Deploy на Polygon Mainnet | `scripts/deploy_token.py` | 2 год | |
| QuickSwap liquidity pool | Зовнішній сервіс | 4 год | Надати початкову ліквідність QABS/USDC |
| Transparency dashboard | `web-platform/` | 4 год | On-chain верифікація: скільки QABS спалено, скільки в фонд |
| OTC purchase flow | `api/routes/credits.py` | 3 год | Великі клієнти купують QABS напряму |

---

### Тиждень 9 — Governance і Фінальна

**Пріоритет: НИЗЬКИЙ**

| Задача | Файл | Оцінка | Деталі |
|-------|------|--------|--------|
| Staking mechanism | `contracts/QABSStaking.sol` | 6 год | Стейк QABS → знижка на підписку |
| Governance voting | `contracts/QABSGovernance.sol` | 6 год | Холдери голосують за нові features |
| Security audit | Зовнішній аудитор | — | Обов'язково перед mainnet liquidity |
| Documentation | `docs/technical/` | 3 год | Whitepaper токена |

**Checkpoint Фази 3:**
```
✅ $QABS торгується на QuickSwap
✅ On-chain transparent: кожен може перевірити charity відрахування
✅ Enterprise клієнти можуть купити QABS OTC і заблокувати ціну
✅ Smart contract пройшов аудит
```

---

## ЗВЕДЕНА ТАБЛИЦЯ ПРІОРИТЕТІВ

| # | Задача | Фаза | Пріоритет | Складність | Цінність |
|---|-------|------|-----------|-----------|---------|
| 1 | Credit DB schema + CreditManager | 1 | 🔴 КРИТИЧНИЙ | НИЗЬКА | ВИСОКА |
| 2 | Middleware: credits deduction | 1 | 🔴 КРИТИЧНИЙ | СЕРЕДНЯ | ВИСОКА |
| 3 | GET /credits/balance, history | 1 | 🔴 КРИТИЧНИЙ | НИЗЬКА | ВИСОКА |
| 4 | Admin: grant + ledger | 1 | 🟠 ВИСОКИЙ | НИЗЬКА | ВИСОКА |
| 5 | Stripe /credits/purchase | 2 | 🔴 КРИТИЧНИЙ | СЕРЕДНЯ | МАКСИМАЛЬНА |
| 6 | Stripe webhook | 2 | 🔴 КРИТИЧНИЙ | СЕРЕДНЯ | МАКСИМАЛЬНА |
| 7 | Email low balance alert | 2 | 🟠 ВИСОКИЙ | НИЗЬКА | СЕРЕДНЯ |
| 8 | Web dashboard credits page | 2 | 🟡 СЕРЕДНІЙ | СЕРЕДНЯ | СЕРЕДНЯ |
| 9 | GET /credits/estimate | 1 | 🟡 СЕРЕДНІЙ | НИЗЬКА | СЕРЕДНЯ |
| 10 | Expiry cron | 1 | 🟠 ВИСОКИЙ | НИЗЬКА | СЕРЕДНЯ |
| 11 | $QABS ERC-20 contract | 3 | 🟡 СЕРЕДНІЙ | ВИСОКА | ВИСОКА (довгостр.) |
| 12 | QuickSwap liquidity | 3 | 🟡 СЕРЕДНІЙ | ВИСОКА | ВИСОКА (довгостр.) |
| 13 | Staking / Governance | 3 | 🟢 НИЗЬКИЙ | ДУЖЕ ВИСОКА | СЕРЕДНЯ |

---

## ФІНАНСОВА МОДЕЛЬ (прогноз)

### Перші 6 місяців після запуску Фази 2

```
Консервативний сценарій:
  Нові клієнти: 30 (credits-only)
  Середній перший чек: $200 (Starter пакет)
  Додатковий дохід/місяць: ~$1,000–3,000
  
Реалістичний сценарій:
  Нові клієнти: 80 (credits-only)
  Середній чек: $400
  Конверсія в підписку: 25% = 20 нових підписок
  Прямий дохід credits: ~$8,000/міс
  Нові підписки: +$20,000/міс
  РАЗОМ: +$28,000/міс
  
Оптимістичний (з on-chain + маркетинг):
  Держтендери: 3-5 Scale пакети ($20K кожен)
  Credits дохід: $30,000/міс
  Нові підписки через funnel: +$50,000/міс
  РАЗОМ: +$80,000/міс
```

**На місію «Повернись живим»:**
```
Реалістично: +$16,800/міс (60% від credits доходу)
Оптимістично: +$48,000/міс
```

---

## ЩО НЕ РОБИМО (SCOPE EXCLUSIONS)

| Ідея | Чому не зараз |
|------|--------------|
| Credits між користувачами | Складна compliance, Money Transmitter ліцензія |
| Credits як інвестиція/спекуляція | Регуляторні ризики (SEC) |
| Credits для не-квантових endpoints | Розмиває цінність пропозиції |
| NFT-ліцензії | Низький попит серед enterprise клієнтів |
| Реферальна програма за credits | Другий пріоритет (після стабілізації) |

---

## ВИМОГИ ДО КОМАНДИ

| Роль | Фаза 1 | Фаза 2 | Фаза 3 |
|------|--------|--------|--------|
| Backend (Python) | 1 FTE | 1 FTE | 0.5 FTE |
| Frontend (Next.js) | — | 0.5 FTE | 0.5 FTE |
| Blockchain (Solidity) | — | — | 1 FTE |
| QA | 0.5 FTE | 0.5 FTE | 0.5 FTE |
| DevOps | — | 0.25 FTE | 0.5 FTE |

---

*Дорожня карта підготовлена: Квітень 2026*  
*Автор системи: Міронов Михайло Вікторович*  
*60% усіх доходів → фонд «Повернись живим» (підтримка ЗСУ)*
