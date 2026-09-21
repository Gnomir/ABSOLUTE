# A.B.S.O.L.U.T.E. — Медична/фарма екосистема

**RealityForge Ω-7 MAXIMA** | Author: Mironov Mykhailo Viktorovych
**Активний напрямок:** медицина/фарма (`medicine-portal/`, `api/routes/pharma*.py`) — єдиний напрямок роботи; логістика/фінанси/уряд/оборона неактивні, військовий контур перенесено в окремий приватний репозиторій.

> **Місія:** 60% комерційної виручки спрямовується у фонд **"Повернись
> живим"** на потреби Збройних Сил України — реально відстежувано в БД
> (`CharityAllocation`, `api/routes/admin.py`), не лише публічна заява.

---

## Що це таке

Платформа для **in-silico скринінгу сполук, ADMET/фізико-хімічного
аналізу, VQE-хімії та підготовки регуляторних доказових пакетів** для
фарма-лабораторій і дослідницьких установ. Реальна ніша — **не** видача
офіційної сертифікації (цього платформа не може), а підготовка
установи до реальної комісії/аудиту доказами через blockchain-реєстр
(`docs/WORK_DISCIPLINE.md`).

**Ключова відмінність:** аналітичне O(1)-ядро (`P = cos²(2εθ)`) працює
на звичайному ноутбуці, без GPU, без дата-центру — не квантовий
комп'ютер, не симулятор, `qubits` — параметр математичної розмірності
(`docs/ARCHITECTURE.md`).

## Компоненти

| Компонент | Що це |
|---|---|
| `api/routes/pharma*.py` | Скринінг сполук, ADMET, VQE-хімія, дискавері-пайплайн, EU AI Act сертифікація |
| `medicine-portal/` | Публічний клієнтський портал (Next.js) |
| `engines/universal_vqe_engine.py` | Реальний ab-initio VQE (PySCF/OpenFermion, Hartree-Fock) |
| `core/` | Заморожене, hash-верифіковане O(1)-ядро (`docs/CORE_GLOSSARY.md`) |
| `holomisha/` | O(√N) формальна верифікація (внутрішній сервіс) |
| `aqoe-cli`, SDK (21 мова) | Клієнтські бібліотеки, `/help` на сайті — повний каталог |
| `mcp_server` | MCP-сервер — 19 інструментів платформи в Claude Desktop/Code |

## Швидкий старт (розробка)

```bash
git clone https://github.com/Gnomir/ABSOLUTE.git absolute
cd absolute
cp .env.example .env
# Заповнити секрети — див. docs/DEPLOYMENT_GUIDE.md розділ 5
docker compose up --build
```

- API: `http://localhost:8000` · Swagger: `http://localhost:8000/docs` · Health: `http://localhost:8000/health`
- Клієнтський портал: `http://localhost:3000`

**Production-розгортання на сервері:** повний мануал —
[`docs/DEPLOYMENT_GUIDE.md`](docs/DEPLOYMENT_GUIDE.md) (вимоги до
сервера, секрети, SSL, перший запуск, оновлення, бекапи, типові
проблеми — усе звірено з реальним `docker-compose.prod.yml`).

## Основні ендпоінти (реальні, `api/routes/pharma*.py`)

```bash
# Автентифікація
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"user_id": "admin", "password": "Admin123!"}'

# Базовий скринінг
curl -X POST http://localhost:8000/api/v1/pharma/screen \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" -H "Content-Type: application/json" \
  -d '{"compounds":[{"id":"DRUG_001","molecular_weight":350.0,"logp":2.5,"hbd":2,"hba":5,"rotatable_bonds":3}]}'

# ADMET-профіль
curl -X POST http://localhost:8000/api/v1/pharma/admet-smiles \
  -H "X-License-Key: UNLIMITED-TEST-KEY-DEV" -H "Content-Type: application/json" \
  -d '{"smiles":"CC(=O)Oc1ccccc1C(=O)O"}'

# Публічний, безавторизаційний бейдж точності (жива блайнд-валідація на 48 еталонних сполуках)
curl http://localhost:8000/api/v1/pharma-chem/validate/badge
```

Повний реєстр ендпоінтів — `docs/ARCHITECTURE.md` секція "Project
Structure" і живий `/docs` (Swagger).

## Тарифи (реальні, `api/utils/license_v2.py`, звірено 21.09.2026)

| План | Ціна/міс | Кубітів | Викликів/день | EU AI Act сертифікатів/міс |
|---|---:|---:|---:|---:|
| Starter | $29 | 20,000 | 10,000 | 1 |
| Professional | $49 | 200,000 | 100,000 | 10 |
| Enterprise | $79 | 1,000,000 | 1,000,000 | 100 |
| Unlimited | за приватним контрактом | 5,000,000,000 | — | — |

Тестові ключі для розробки: `STARTER-TEST-KEY-001`,
`UNLIMITED-TEST-KEY-DEV`.

## Тестування

```bash
PYTHON=".venv/Scripts/python.exe"
TEST_MODE=true PYTHONIOENCODING=utf-8 $PYTHON -m pytest tests/unit/ tests/performance/test_speed.py -q --tb=line
```

Повний перелік тестових файлів, відомі flaky-тести, конвенції — `docs/TESTING.md`.

## Безпека (реально впроваджено)

- JWT HS256 (bcrypt+SHA3-512), HttpOnly/Secure/SameSite=Strict cookies, Redis-відкликання
- 2FA TOTP + backup-коди, телефонна верифікація (Twilio/dev-режим)
- CSRF (Redis-backed), rate limiting (Redis sliding window), license
  brute-force захист (20 спроб/5хв → 429)
- Non-root Docker (`appuser` UID 1000), security headers (CSP/HSTS/...)
- GDPR ст. 17 (`DELETE /auth/account`) — реалізовано, `docs/AUTH_LIMITATIONS.md`
- BYOK LLM-ключі — AES-256-GCM шифрування (`api/utils/credential_vault.py`)

Юридичні чернетки (Privacy Policy, Terms of Service) — `docs/legal/`
(потребують юридичної перевірки перед публікацією).

## Документація

| Документ | Зміст |
|---|---|
| `docs/DEPLOYMENT_GUIDE.md` | Повний мануал встановлення й розгортання на сервері |
| `docs/ARCHITECTURE.md` | Three-Engine Model, структура проєкту, module pattern |
| `docs/ENVIRONMENT.md` | Змінні середовища, локальна розробка, команди |
| `docs/AUTH_LIMITATIONS.md` | Auth-ендпоінти, що готово/не готово |
| `docs/TESTING.md` | Тестові акаунти, повний набір тестів |
| `docs/WORK_DISCIPLINE.md` | Робоча дисципліна: 4-рівнева перевірка готовності |
| `docs/legal/` | Privacy Policy / Terms of Service (чернетки) |
| `audit/findings/K.md` | Журнал усіх знахідок і фіксів медичного напрямку |

## Ліцензія та авторство

Author: Mironov Mykhailo Viktorovych. `core/` — ULTRA-SECRET,
заморожене, hash-верифіковане ядро (`core/CORE_FREEZE_CERTIFICATE.md`)
— не відтворювати й не поширювати винахід.
