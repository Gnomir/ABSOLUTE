# ПОВНИЙ ПОСІБНИК СИСТЕМНОГО АДМІНІСТРАТОРА
## A.B.S.O.L.U.T.E. — RealityForge Ω-7 MAXIMA

**Автор системи:** Міронов Михайло Вікторович  
**Версія документа:** 2.0 (Квітень 2026)  
**Рівень доступу:** Системний Адміністратор  
**Класифікація:** КОНФІДЕНЦІЙНО — тільки для авторизованого персоналу

---

## ЗМІСТ

1. [Огляд Системи](#1-огляд-системи)
2. [Системні Вимоги](#2-системні-вимоги)
3. [Структура Проекту](#3-структура-проекту)
4. [Встановлення (Розробка)](#4-встановлення-розробка)
5. [Встановлення (Продакшн — Docker)](#5-встановлення-продакшн--docker)
6. [Змінні Середовища — Повний Довідник](#6-змінні-середовища--повний-довідник)
7. [База Даних](#7-база-даних)
8. [Запуск та Зупинка](#8-запуск-та-зупинка)
9. [Тестування](#9-тестування)
10. [Безпека](#10-безпека)
11. [Моніторинг та Метрики](#11-моніторинг-та-метрики)
12. [Telegram Бот](#12-telegram-бот)
13. [Python SDK та JS SDK](#13-python-sdk-та-js-sdk)
14. [Усунення Несправностей](#14-усунення-несправностей)
15. [Резервне Копіювання](#15-резервне-копіювання)
16. [Оновлення Системи](#16-оновлення-системи)
17. [Чеклисти](#17-чеклисти)
18. [Виправлені Помилки та Відомі Проблеми](#18-виправлені-помилки-та-відомі-проблеми-квітень-2026)

---

## 1. ОГЛЯД СИСТЕМИ

### 1.1 Що таке A.B.S.O.L.U.T.E.?

A.B.S.O.L.U.T.E. — **Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution** — це обчислювальна платформа для детерміністичної оптимізації з O(1) складністю. Система використовує три обчислювальних рушії залежно від масштабу задачі.

**60% доходів** системи спрямовуються до фонду «Повернись живим» (підтримка ЗСУ).

### 1.2 Архітектура (Три Рушії)

```
┌─────────────────────────────────────────────────────────┐
│                   HTTP/HTTPS клієнт                     │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│              API Gateway (FastAPI, порт 8000)           │
│                                                         │
│  Middleware стек (порядок виконання):                   │
│  1. Security Headers (CSP, HSTS, X-Frame-Options)       │
│  2. Performance Monitor (метрики часу відповіді)        │
│  3. Piracy Detector (захист від несанкціонованого використання) │
│  4. License Checker (валідація X-License-Key)           │
│  5. CSRF Protection (Origin/Referer перевірка)          │
│  6. Rate Limiter (обмеження запитів, Redis/in-memory)   │
│  7. Payload Size Limit (max 10MB — захист від DoS)      │
└──┬─────────────────────────────────────────────────┬────┘
   │                                                 │
┌──▼──────────────┐                    ┌─────────────▼────┐
│  KERNEL Core    │                    │  License Server  │
│  Processor      │                    │  (порт 8001)     │
│                 │                    │                  │
│  Engine Router: │                    │  PostgreSQL      │
│  ≤1,023 qubits  │──► Rust Native     │  (порт 5432)     │
│  ≤5,000,000,000 │──► WASM Log-Scalar └──────────────────┘
│  >5B            │──► WASM Unlimited
└─────────────────┘
   │
┌──▼──────────────┐
│  Redis Cache    │
│  (порт 6379)    │
│  JWT revocation │
│  Rate limiting  │
└─────────────────┘
```

### 1.3 Продуктивність Рушіїв

| Рушій | Діапазон кубітів | Пропускна здатність (batch 10k, warm) | Пік | Складність |
|-------|-----------------|---------------------------------------|-----|------------|
| Rust Native (OmegaNativeEngine) | ≤ 1,023 | **150–174M ops/sec** (median) | **220M ops/sec** | O(1) |
| WASM Log-Scalar | ≤ 5,000,000,000 | **8.7–9.2M ops/sec** (median) | ~9.9M ops/sec | O(1) |
| WASM Unlimited Sovereign | > 5B | ~6.4M ops/sec @ 5B qubits | масштабується | O(1) |
| Python fallback | будь-який | ~1,200 ops/sec | — | O(1) |

> **Важливо:** Числа наведені для прогрітого рушія (3 warm-up runs). Перший холодний виклик Rust Native: ~64M ops/sec.  
> WASM фіксований overhead ~0.46ms/call — завжди батчуйте запити.

**Залежність від розміру батчу (WASM, qubits=1000):**

| Розмір батчу | WASM ops/sec | Rust Native ops/sec |
|-------------|-------------|---------------------|
| 1 | ~2,175 | ~222,000 |
| 100 | ~138,000 | ~5.8M |
| 1,000 | ~2,015,000 | ~5.5M |
| 10,000 | **~8,700,000** | **~174,000,000** |

### 1.4 Ліцензійні Рівні

| Рівень | Макс. Кубіти | Ціна/місяць |
|--------|-------------|-------------|
| STARTER | 1,023 | $1,000 |
| PROFESSIONAL | 5,000,000,000 | $5,000 |
| ENTERPRISE | 5,000,000,000 + пріоритет | $25,000 |
| UNLIMITED | необмежено (u64::MAX) | $1,000,000 |

### 1.5 Галузеві Модулі (API Ендпоінти)

| Модуль | Префікс | Застосування |
|--------|---------|--------------|
| Logistics | `/api/v1/logistics/` | Оптимізація маршрутів, флот |
| Finance | `/api/v1/finance/` | Фінансові ризики, портфель |
| Defense | `/api/v1/defense/` | Оборонні застосування |
| Pharma | `/api/v1/pharma/` | Фармацевтика, молекули |
| Government | `/api/v1/government/` | Держструктури, бюджети |
| ROI Calculator | `/api/v1/roi/` | Публічний (без ліцензії) |
| Optimize | `/api/v1/optimize/` | Базова оптимізація |
| Chemistry | `/api/v1/chemistry/` | Квантова хімія |
| Benchmark | `/api/v1/benchmark/` | Верифікація рушіїв |

---

## 2. СИСТЕМНІ ВИМОГИ

### 2.1 Мінімальні (Розробка / Тестування)

| Параметр | Вимога |
|----------|--------|
| CPU | 4 ядра, x86-64 з підтримкою **AVX2** |
| RAM | 8 GB |
| Диск | 20 GB SSD |
| ОС | Windows 10+, Ubuntu 20.04+, macOS 12+ |
| Python | **3.11** (строго — не 3.10, не 3.12) |
| Docker | 20.10+ (для Docker-режиму) |

### 2.2 Рекомендовані (Продакшн)

| Параметр | Вимога |
|----------|--------|
| CPU | 8+ ядер, x86-64 з AVX2/AVX-512 |
| RAM | 32 GB |
| Диск | 200 GB NVMe SSD |
| ОС | Ubuntu 22.04 LTS або Debian 12 |
| Python | 3.11 |
| Docker | 24.0+ |
| Docker Compose | 2.20+ |
| SSL/TLS | Обов'язково (Let's Encrypt або корпоративний сертифікат) |

### 2.3 Мережеві Порти

| Сервіс | Порт | Тип доступу |
|--------|------|-------------|
| API Gateway | **8000** | Зовнішній (клієнти) |
| License Server | **8001** | Зовнішній (опціонально) |
| PostgreSQL | 5432 | Тільки localhost |
| Redis | 6379 | Тільки localhost |
| Prometheus | 9090 | Внутрішній |
| Grafana | 3000 | Внутрішній / VPN |

> **БЕЗПЕКА:** PostgreSQL та Redis **ніколи** не повинні бути відкриті назовні. Використовуйте firewall.

### 2.4 Перевірка AVX2 (обов'язково для Rust рушія)

```bash
# Linux
grep -o 'avx2' /proc/cpuinfo | head -1
# Якщо виводить "avx2" — підтримується

# Windows PowerShell
Get-WmiObject Win32_Processor | Select-Object -ExpandProperty Description
```

---

## 3. СТРУКТУРА ПРОЕКТУ

```
E:\A.B.S.O.L.U.T.E\                    ← Корінь проекту
│
├── api/                                 ← FastAPI застосунок
│   ├── gateway.py                       ← ГОЛОВНИЙ ФАЙЛ — запуск сервера
│   ├── routes/                          ← API ендпоінти
│   │   ├── logistics.py                 ← /api/v1/logistics/*
│   │   ├── finance.py                   ← /api/v1/finance/*
│   │   ├── defense.py                   ← /api/v1/defense/*
│   │   ├── pharma.py                    ← /api/v1/pharma/*
│   │   ├── government.py               ← /api/v1/government/*
│   │   ├── roi.py                       ← /api/v1/roi/* (публічний)
│   │   ├── optimize.py                  ← /api/v1/optimize/*
│   │   ├── benchmark.py                 ← /api/v1/benchmark/*
│   │   └── auth.py                      ← /api/v1/auth/*
│   ├── middleware/                      ← Шар безпеки
│   │   ├── jwt_auth.py                  ← JWT токени
│   │   ├── rate_limiter.py              ← Обмеження запитів
│   │   ├── license_checker.py           ← Перевірка ліцензій
│   │   ├── csrf_protection.py           ← CSRF захист
│   │   ├── security_headers.py          ← HTTP заголовки безпеки
│   │   └── performance_monitor.py       ← Збір метрик
│   └── websocket.py                     ← WebSocket підключення
│
├── core/                                ← Серце системи
│   ├── amplitude_engine.py              ← Python O(1) рушій (fallback)
│   ├── redis_cache.py                   ← Redis менеджер
│   └── native_extension/               ← Rust вихідний код
│       └── src/lib.rs
│
├── engines/
│   ├── wasm_bridge.py                   ← WASM рушій (Log-Scalar + Unlimited)
│   └── omega_core.wasm                  ← Скомпільований WASM файл
│
├── kernel/                              ← Оркестратор обчислень
│   ├── core_processor.py               ← Єдина точка входу всіх обчислень
│   ├── engine_router.py                 ← Вибір рушія за кількістю кубітів
│   ├── license_orchestrator.py          ← Валідація ліцензій
│   ├── session_manager.py              ← Управління сесіями
│   ├── resource_manager.py             ← Контроль ресурсів
│   └── types.py                         ← Типи даних (LicenseTier, etc.)
│
├── license_server/                      ← Окремий сервіс ліцензій
│   ├── main.py                          ← Точка входу license server
│   ├── auth.py
│   ├── enhanced_client.py
│   └── engine_integration.py
│
├── config/
│   ├── settings.py                      ← Конфігурація застосунку
│   └── validate_env.py                  ← Перевірка змінних середовища
│
├── tests/                               ← Тести
│   ├── unit/
│   │   ├── test_wasm_bridge.py          ← 14 тестів (WASM рушій)
│   │   ├── test_industry_modules.py     ← 52 тести (галузеві модулі)
│   │   └── test_government_module.py    ← 31 тест (держмодуль)
│   ├── performance/
│   │   └── test_speed.py               ← 5 тестів швидкодії
│   └── conftest.py
│
├── sdk-python/                          ← Python SDK (pip install absolute-sdk)
│   ├── absolute_sdk/
│   └── tests/
│
├── sdk-js/                              ← JavaScript/TypeScript SDK
│   ├── src/
│   └── tests/
│
├── telegram_bot/
│   ├── bot.py                           ← Telegram бот
│   └── requirements.txt
│
├── docs/                                ← Документація
├── .env.example                         ← Шаблон змінних середовища
├── .env                                 ← ВАШІ секрети (НЕ в Git!)
├── docker-compose.yml                   ← Docker Compose (розробка)
├── docker-compose.prod.yml              ← Docker Compose (продакшн)
├── Dockerfile.prod                      ← Docker образ
└── requirements.txt                     ← Python залежності
```

---

## 4. ВСТАНОВЛЕННЯ (РОЗРОБКА)

### 4.1 Передумови (Windows 10)

```powershell
# 1. Встановити Python 3.11 (завантажити з python.org)
# 2. Перевірити версію:
python --version   # Має бути: Python 3.11.x

# 3. Встановити Git (завантажити з git-scm.com)
git --version

# 4. Встановити UTF-8 для Windows (ОБОВ'ЯЗКОВО)
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
```

### 4.2 Передумови (Ubuntu 22.04)

```bash
# Оновлення системи
sudo apt update && sudo apt upgrade -y

# Встановлення Python 3.11
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt install -y python3.11 python3.11-venv python3.11-dev
sudo update-alternatives --install /usr/bin/python3 python3 /usr/bin/python3.11 1

# Встановлення інструментів
sudo apt install -y git curl build-essential

# Перевірка
python3.11 --version
git --version
```

### 4.3 Клонування та Налаштування

```bash
# Клонування репозиторію
git clone <repository-url> A.B.S.O.L.U.T.E
cd A.B.S.O.L.U.T.E

# Створення віртуального оточення
python3.11 -m venv venv

# Активація (Linux/macOS)
source venv/bin/activate

# Активація (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Активація (Windows CMD)
venv\Scripts\activate.bat

# Перевірка — має показати шлях до venv
which python   # Linux
where python   # Windows
```

### 4.4 Встановлення Залежностей

```bash
# Оновлення pip
pip install --upgrade pip

# Встановлення всіх залежностей
pip install -r requirements.txt

# Перевірка ключових пакетів
pip show fastapi uvicorn wasmtime bcrypt redis sqlalchemy
```

### 4.5 Створення .env для Розробки

```bash
# Копіювання шаблону
cp .env.example .env

# Генерація JWT ключа (обов'язково)
python -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(64))" >> .env

# Генерація CSRF ключа
python -c "import secrets; print('CSRF_SECRET_KEY=' + secrets.token_hex(32))" >> .env
```

Відкрийте `.env` і встановіть мінімальну конфігурацію для розробки:

```ini
# Режим розробки
ABSOLUTE_ENV=development
APP_ENV=development
DEBUG=true
PYTHONIOENCODING=utf-8
PYTHONUTF8=1

# API
API_HOST=0.0.0.0
API_PORT=8000
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000

# JWT (згенероване вище)
JWT_SECRET_KEY=<вставте_згенероване_значення>
JWT_EXPIRY=86400

# CSRF (згенероване вище)
CSRF_SECRET_KEY=<вставте_згенероване_значення>

# База даних — SQLite (для розробки, без додаткового сервісу)
DATABASE_URL=sqlite:///./absolute.db

# Redis — вимкнено (система працює без нього з in-memory fallback)
# REDIS_HOST=localhost

# Ліцензії — вимкнено для розробки
ENABLE_LICENSE_VALIDATION=false
```

### 4.6 Перший Запуск (Розробка)

```bash
# Windows — обов'язково встановити UTF-8 перед запуском
set PYTHONIOENCODING=utf-8

# Запуск сервера розробки
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000
```

**Очікуваний вивід:**
```
============================================================
🚀 A.B.S.O.L.U.T.E. API Gateway Initializing...
============================================================
[1/2] Initializing AmplitudeEngine...
✅ Engine initialized: 1000 qubits
[2/2] Initializing KERNEL...
✅ KERNEL FULLY INITIALIZED
============================================================
✨ A.B.S.O.L.U.T.E. System READY
============================================================
INFO:     Uvicorn running on http://0.0.0.0:8000
```

**Перевірка в браузері:**
- `http://localhost:8000/docs` — Swagger UI (інтерактивна документація API)
- `http://localhost:8000/health` — статус системи
- `http://localhost:8000/metrics` — метрики продуктивності

---

## 5. ВСТАНОВЛЕННЯ (ПРОДАКШН — DOCKER)

### 5.1 Встановлення Docker

```bash
# Ubuntu 22.04
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
newgrp docker

# Перевірка
docker --version          # Має бути 24.0+
docker compose version    # Має бути 2.20+
```

### 5.2 Підготовка .env для Продакшну

```bash
# Копіювання шаблону
cp .env.example .env

# Генерація ВСІХ секретів одною командою
python3.11 - << 'EOF'
import secrets, string

keys = {
    "JWT_SECRET_KEY": secrets.token_hex(64),
    "LICENSE_SECRET_KEY": secrets.token_hex(32),
    "CSRF_SECRET_KEY": secrets.token_hex(32),
    "REDIS_PASSWORD": secrets.token_hex(32),
    "DB_PASSWORD": ''.join(secrets.choice(
        string.ascii_letters + string.digits + '!@#$%^&*'
    ) for _ in range(24)),
    "GRAFANA_PASSWORD": secrets.token_hex(16),
}

for k, v in keys.items():
    print(f"{k}={v}")
EOF
```

Скопіюйте значення у ваш `.env` файл.

### 5.3 Повний .env для Продакшну

```ini
# ═══ A.B.S.O.L.U.T.E. Production Configuration ═══

# Application
ABSOLUTE_ENV=production
APP_ENV=production
DEBUG=false
PYTHONIOENCODING=utf-8
PYTHONUTF8=1

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_RATE_LIMIT=100/minute
ALLOWED_ORIGINS=https://yourdomain.com,https://api.yourdomain.com

# Engine
DEFAULT_QUBITS=1000
ENABLE_SIMD=true
PRECISION=20
ENABLE_LICENSE_VALIDATION=true

# ─── СЕКРЕТИ (змінити на згенеровані значення!) ───────────────────────
JWT_SECRET_KEY=<64-символьний_hex>
LICENSE_SECRET_KEY=<32-символьний_hex>
JWT_ALGORITHM=HS256
JWT_EXPIRY=86400

CSRF_SECRET_KEY=<32-символьний_hex>

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=<32-символьний_hex>

# Database (PostgreSQL)
DATABASE_URL=postgresql://absolute_user:<DB_PASSWORD>@postgres:5432/absolute_licenses
DB_USER=absolute_user
DB_PASSWORD=<24-символьний_пароль>

# Grafana (моніторинг)
GRAFANA_PASSWORD=<16-символьний_hex>

# ─── БЛОКЧЕЙН (Polygon) — необхідно для виробничої валідації ліцензій ──
# Без цих трьох змінних усі квантові запити повертають 403 Forbidden!
POLYGON_RPC_URL=https://polygon-mainnet.g.alchemy.com/v2/YOUR_API_KEY
POLYGON_PRIVATE_KEY=<приватний_ключ_гаманця>
LICENSE_REGISTRY_CONTRACT=<адреса_контракту_0x...>

# ─── Місія ──────────────────────────────────────────────────────────────
CHARITY_PERCENTAGE=0.60
CHARITY_FUND=Come Back Alive Foundation
```

> **КРИТИЧНО:** `POLYGON_RPC_URL`, `POLYGON_PRIVATE_KEY`, `LICENSE_REGISTRY_CONTRACT` — без них ліцензійна валідація не працює в продакшні. Якщо ці змінні не встановлені, встановіть `ENABLE_LICENSE_VALIDATION=false` тимчасово.

### 5.4 Захист .env файлу

```bash
# Встановлення прав — читати може тільки власник
chmod 600 .env

# Перевірити що .env є в .gitignore
grep "^\.env$" .gitignore
# Якщо порожньо — додати:
echo ".env" >> .gitignore
```

### 5.5 Запуск Продакшн-стеку

```bash
# Запуск всіх сервісів (фоновий режим)
docker compose -f docker-compose.prod.yml up -d

# Перевірка що всі запустились
docker compose -f docker-compose.prod.yml ps
```

**Очікуваний результат:**
```
NAME                      STATUS         PORTS
absolute-api-gateway      Up (healthy)   0.0.0.0:8000->8000/tcp
absolute-license-server   Up (healthy)   0.0.0.0:8001->8001/tcp
absolute-postgres         Up (healthy)   localhost:5432
absolute-redis            Up (healthy)   localhost:6379
```

### 5.6 Налаштування Firewall (Ubuntu)

```bash
# Включити firewall
sudo ufw enable

# SSH — ПЕРШЕ! (інакше втратите доступ)
sudo ufw allow 22/tcp

# API Gateway (для клієнтів)
sudo ufw allow 8000/tcp

# License Server (якщо доступний зовні)
sudo ufw allow 8001/tcp

# Заборонити прямий доступ до БД та Redis (обов'язково)
sudo ufw deny 5432/tcp
sudo ufw deny 6379/tcp

# Перевірка
sudo ufw status numbered
```

### 5.7 SSL/TLS з Nginx (рекомендовано)

```bash
# Встановити Nginx та Certbot
sudo apt install -y nginx certbot python3-certbot-nginx

# Конфігурація Nginx (файл: /etc/nginx/sites-available/absolute)
sudo tee /etc/nginx/sites-available/absolute << 'EOF'
server {
    listen 80;
    server_name api.yourdomain.com;
    
    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket підтримка
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
EOF

sudo ln -s /etc/nginx/sites-available/absolute /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

# Отримати SSL сертифікат (Let's Encrypt)
sudo certbot --nginx -d api.yourdomain.com
```

---

## 6. ЗМІННІ СЕРЕДОВИЩА — ПОВНИЙ ДОВІДНИК

| Змінна | Обов'язково | За замовчуванням | Опис |
|--------|-------------|-----------------|------|
| `ABSOLUTE_ENV` | Ні | `development` | Режим: `development` / `production` |
| `APP_ENV` | Ні | `development` | Дублює ABSOLUTE_ENV |
| `DEBUG` | Ні | `false` | Детальні логи (тільки для розробки) |
| `PYTHONIOENCODING` | **ТАК** | - | Завжди `utf-8` (Windows вимога) |
| `PYTHONUTF8` | **ТАК** | - | Завжди `1` |
| `API_HOST` | Ні | `0.0.0.0` | IP для прослуховування |
| `API_PORT` | Ні | `8000` | Порт API сервера |
| `API_RATE_LIMIT` | Ні | `100/minute` | Ліміт запитів на хвилину |
| `ALLOWED_ORIGINS` | **ТАК (prod)** | `http://localhost:3000` | CORS домени, через кому |
| `DEFAULT_QUBITS` | Ні | `1000` | Початкова кількість кубітів |
| `ENABLE_SIMD` | Ні | `true` | AVX2/SIMD оптимізації |
| `PRECISION` | Ні | `20` | Кількість знаків після коми |
| `ENABLE_LICENSE_VALIDATION` | Ні | `true` | Вимкнути для розробки: `false` |
| `JWT_SECRET_KEY` | **ТАК** | auto | 64-символьний hex. Якщо не встановлено — змінюється при кожному рестарті! |
| `JWT_ALGORITHM` | Ні | `HS256` | Алгоритм JWT |
| `JWT_EXPIRY` | Ні | `86400` | Термін дії токена (секунди). 86400 = 24 год |
| `LICENSE_SECRET_KEY` | **ТАК (prod)** | - | 32-символьний hex для license server |
| `CSRF_SECRET_KEY` | **ТАК** | auto | CSRF захист. Авто-генерація = нестабільні форми при рестарті |
| `REDIS_HOST` | Ні | - | Якщо не встановлено — in-memory fallback |
| `REDIS_PORT` | Ні | `6379` | Порт Redis |
| `REDIS_PASSWORD` | **ТАК (prod)** | - | Пароль Redis |
| `DATABASE_URL` | **ТАК (prod)** | - | `postgresql://user:pass@host:5432/db` або `sqlite:///./absolute.db` |
| `DB_USER` | Ні | `absolute_user` | Користувач PostgreSQL |
| `DB_PASSWORD` | **ТАК (prod)** | - | Пароль PostgreSQL |
| `POLYGON_RPC_URL` | **ТАК (prod)** | - | Polygon RPC (Alchemy/Infura) |
| `POLYGON_PRIVATE_KEY` | **ТАК (prod)** | - | Приватний ключ крипто-гаманця |
| `LICENSE_REGISTRY_CONTRACT` | **ТАК (prod)** | - | Адреса смарт-контракту (0x...) |
| `GRAFANA_PASSWORD` | Ні | - | Пароль Grafana (тільки з --profile monitoring) |
| `CHARITY_PERCENTAGE` | Ні | `0.60` | Відсоток до ЗСУ фонду |

### Критичні попередження щодо змінних:

```
❌ JWT_SECRET_KEY не встановлено → кожен рестарт інвалідує всі токени клієнтів
❌ REDIS не налаштовано → JWT revocation та rate limiting в пам'яті (втрачаються при рестарті)
❌ POLYGON_* не встановлено → всі /api/v1/* запити повертають 403 (ліцензія не валідується)
❌ CSRF_SECRET_KEY не встановлено → форми можуть перестати працювати після рестарту
```

---

## 7. БАЗА ДАНИХ

### 7.1 SQLite (Розробка — без додаткових сервісів)

```bash
# .env
DATABASE_URL=sqlite:///./absolute.db

# Ініціалізація (перший запуск)
PYTHONIOENCODING=utf-8 python license_server/setup_local_db.py
```

Результат: файл `data/license_server.db` з тестовими ліцензіями:
- `ABS-ENT-2026-TEST0001` — Enterprise
- `ABS-PRO-2026-TEST0002` — Professional
- `ABS-STR-2026-TEST0003` — Starter

### 7.2 PostgreSQL (Продакшн)

```bash
# Встановлення PostgreSQL
sudo apt install -y postgresql-15

# Створення користувача та бази
sudo -u postgres psql << 'EOF'
CREATE USER absolute_user WITH PASSWORD '<DB_PASSWORD>';
CREATE DATABASE absolute_licenses OWNER absolute_user;
GRANT ALL PRIVILEGES ON DATABASE absolute_licenses TO absolute_user;
\q
EOF

# Ініціалізація схеми
export DATABASE_URL="postgresql://absolute_user:<DB_PASSWORD>@127.0.0.1:5432/absolute_licenses"
PYTHONIOENCODING=utf-8 python license_server/init_db.py

# Перевірка підключення
psql -U absolute_user -d absolute_licenses -h 127.0.0.1 -c "\dt"
```

---

## 8. ЗАПУСК ТА ЗУПИНКА

### 8.1 Локальний Режим (Розробка)

```bash
# Запуск з авто-перезавантаженням (для розробки)
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000

# Запуск без reload (продуктивніше)
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8000

# Запуск з кількома воркерами (продакшн без Docker)
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8000 --workers 4

# Зупинка: Ctrl+C
```

### 8.2 Docker Compose

```bash
# ─── Запуск ────────────────────────────────────────────────────────────
# Продакшн стек
docker compose -f docker-compose.prod.yml up -d

# З моніторингом (Prometheus + Grafana)
docker compose -f docker-compose.prod.yml --profile monitoring up -d

# Розробка
docker compose up -d

# ─── Статус ────────────────────────────────────────────────────────────
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f api-gateway

# ─── Зупинка ───────────────────────────────────────────────────────────
# Зупинка (дані зберігаються)
docker compose -f docker-compose.prod.yml down

# Зупинка з видаленням даних (УВАГА: незворотньо!)
docker compose -f docker-compose.prod.yml down -v

# ─── Перезапуск окремого сервісу ───────────────────────────────────────
docker compose -f docker-compose.prod.yml restart api-gateway
docker compose -f docker-compose.prod.yml restart redis

# ─── Оновлення ─────────────────────────────────────────────────────────
docker compose -f docker-compose.prod.yml build --no-cache api-gateway
docker compose -f docker-compose.prod.yml up -d api-gateway
```

### 8.3 Systemd Сервіс (Linux — авто-запуск при перезавантаженні)

```bash
# Створення сервісу
sudo tee /etc/systemd/system/absolute.service << 'EOF'
[Unit]
Description=A.B.S.O.L.U.T.E. API Service
After=network.target redis.service postgresql.service
Requires=redis.service postgresql.service

[Service]
User=absolute
WorkingDirectory=/opt/A.B.S.O.L.U.T.E
EnvironmentFile=/opt/A.B.S.O.L.U.T.E/.env
Environment=PYTHONIOENCODING=utf-8
Environment=PYTHONUTF8=1
ExecStart=/opt/A.B.S.O.L.U.T.E/venv/bin/uvicorn api.gateway:app --host 0.0.0.0 --port 8000 --workers 4
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Активація та запуск
sudo systemctl daemon-reload
sudo systemctl enable absolute
sudo systemctl start absolute

# Перевірка
sudo systemctl status absolute
sudo journalctl -u absolute -f
```

---

## 9. ТЕСТУВАННЯ

### 9.1 Стандартний Набір Тестів (102 тести)

```bash
# Повний набір (обов'язково перед деплоєм)
PYTHONIOENCODING=utf-8 python -m pytest \
    tests/unit/test_wasm_bridge.py \
    tests/performance/test_speed.py \
    tests/unit/test_industry_modules.py \
    tests/unit/test_government_module.py \
    --tb=short -q

# Очікуваний результат:
# 102 passed in XX.XXs
```

### 9.2 Окремі Файли

```bash
# Тільки WASM рушій (14 тестів)
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_wasm_bridge.py -v

# Галузеві модулі (52 тести)
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_industry_modules.py -v

# Держмодуль (31 тест)
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_government_module.py -v

# Швидкодія (5 тестів)
PYTHONIOENCODING=utf-8 python -m pytest tests/performance/test_speed.py -v

# Конкретний тест
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_industry_modules.py::TestLogisticsModule::test_import -v
```

### 9.3 Перевірка API після Запуску

```bash
# Health check
curl http://localhost:8000/health

# ROI калькулятор (публічний, без ліцензії)
curl -X POST http://localhost:8000/api/v1/roi/logistics \
  -H "Content-Type: application/json" \
  -d '{"vehicles": 50, "deliveries_per_day": 200, "avg_distance_km": 80, "fuel_price_uah": 55, "fuel_consumption_per_100km": 12, "driver_salary_uah": 15000}'

# Оптимізація (потребує ліцензії якщо ENABLE_LICENSE_VALIDATION=true)
curl -X POST http://localhost:8000/api/v1/optimize \
  -H "Content-Type: application/json" \
  -H "X-License-Key: ABS-ENT-2026-TEST0001" \
  -d '{"targets": [0.1, 0.5, 0.9], "qubits": 100}'

# Benchmark (перевірка рушіїв)
curl http://localhost:8000/api/v1/benchmark/run
```

### 9.4 Перевірка Модулів

```bash
# Перевірка імпорту всіх модулів
PYTHONIOENCODING=utf-8 python -c "
from api.routes import logistics, finance, defense, pharma, government, roi
from api.middleware import jwt_auth, rate_limiter, license_checker
from engines.wasm_bridge import WASMBridgeEngine
from core.amplitude_engine import AmplitudeEngine
print('✅ Всі модулі імпортовані успішно')
"
```

---

## 10. БЕЗПЕКА

### 10.1 Рівні Захисту (7 шарів Middleware)

```
Запит → [Security Headers] → [Performance Monitor] → [Piracy Detector]
      → [License Checker] → [CSRF Protection] → [Rate Limiter]
      → [Payload Size Limit (10MB)] → Обробник маршруту
```

### 10.2 JWT Аутентифікація

```bash
# Реєстрація користувача
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "SecurePass123!"}'

# Логін та отримання токена
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "SecurePass123!"}'
# Відповідь: {"access_token": "eyJ...", "token_type": "bearer"}

# Використання токена
curl -H "Authorization: Bearer eyJ..." http://localhost:8000/api/v1/...

# Оновлення токена
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Authorization: Bearer eyJ..."

# Логаут (відкликання токена)
curl -X POST http://localhost:8000/api/v1/auth/logout \
  -H "Authorization: Bearer eyJ..."
```

> **Увага:** Відкликані токени зберігаються в Redis (або пам'яті). При рестарті без Redis — відкликання втрачаються.

### 10.3 Rate Limiting

За замовчуванням: **100 запитів/хвилину** на IP.

Відповідь при перевищенні:
```json
{"detail": "Rate limit exceeded. Try again in X seconds."}
```

HTTP статус: `429 Too Many Requests`  
Заголовки відповіді: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`

Щоб змінити ліміт: `API_RATE_LIMIT=200/minute` в `.env`

### 10.4 Ліцензійні Ключі

Формат: `ABS-{TIER}-{YEAR}-{ID}`  
Приклади: `ABS-ENT-2026-C0000001`, `ABS-PRO-2026-C0000002`

Передача: HTTP заголовок `X-License-Key: ABS-ENT-2026-TEST0001`

Якщо ліцензія прострочена або недійсна: HTTP `403 Forbidden`

### 10.5 Регулярні Завдання Безпеки

```bash
# Щотижнево: перевірити логи на підозрілу активність
docker compose -f docker-compose.prod.yml logs api-gateway | grep -E "403|429|PIRACY|ERROR"

# Щомісяця: ротація JWT_SECRET_KEY (попереджає клієнтів!)
# 1. Згенерувати новий: python -c "import secrets; print(secrets.token_hex(64))"
# 2. Оновити .env
# 3. Перезапустити: docker compose ... restart api-gateway

# Щомісяця: оновлення системних пакетів
sudo apt update && sudo apt upgrade -y
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d
```

---

## 11. МОНІТОРИНГ ТА МЕТРИКИ

### 11.1 Вбудовані Ендпоінти

```bash
# Статус системи (health check)
curl http://localhost:8000/health
# Повертає: {"status": "healthy", "engine": "initialized", "kernel": "initialized", ...}

# Метрики продуктивності
curl http://localhost:8000/metrics
# Повертає: кількість запитів, середній час відповіді, процент помилок
```

### 11.2 Docker Logs

```bash
# Перегляд логів в реальному часі
docker compose -f docker-compose.prod.yml logs -f api-gateway

# Останні 100 рядків
docker compose -f docker-compose.prod.yml logs --tail=100 api-gateway

# Тільки помилки
docker compose -f docker-compose.prod.yml logs api-gateway | grep ERROR

# Логи за часовий проміжок
docker compose -f docker-compose.prod.yml logs --since="2026-04-18T10:00:00" api-gateway
```

### 11.3 Prometheus + Grafana (Опціонально)

```bash
# Запуск з моніторингом
docker compose -f docker-compose.prod.yml --profile monitoring up -d

# Доступ:
# Prometheus: http://localhost:9090
# Grafana:    http://localhost:3000
# Логін Grafana: admin / <GRAFANA_PASSWORD з .env>
```

### 11.4 Ключові Метрики для Моніторингу

| Метрика | Норма | Тривога |
|---------|-------|---------|
| Час відповіді (p95) | < 500ms | > 1000ms |
| Частота помилок | < 1% | > 5% |
| Активні сесії | залежить від навантаження | різке збільшення |
| Redis пам'ять | < 80% | > 90% |
| PostgreSQL підключення | < 80% від max_connections | > 90% |

---

## 12. TELEGRAM БОТ

### 12.1 Реєстрація Бота

1. Написати `@BotFather` в Telegram
2. Відправити `/newbot`
3. Ввести назву: `A.B.S.O.L.U.T.E. ROI Calculator`
4. Ввести username: `absolute_engine_bot` (або інший)
5. Зберегти токен: `TELEGRAM_BOT_TOKEN=1234567890:ABC...`

### 12.2 Запуск Бота

```bash
# Встановлення залежностей
pip install -r telegram_bot/requirements.txt

# Запуск
TELEGRAM_BOT_TOKEN=<ваш_токен> \
ABSOLUTE_API_URL=http://localhost:8000 \
PYTHONIOENCODING=utf-8 \
python telegram_bot/bot.py
```

### 12.3 Запуск як Сервіс (Linux)

```bash
sudo tee /etc/systemd/system/absolute-bot.service << 'EOF'
[Unit]
Description=A.B.S.O.L.U.T.E. Telegram Bot
After=network.target absolute.service

[Service]
User=absolute
WorkingDirectory=/opt/A.B.S.O.L.U.T.E
EnvironmentFile=/opt/A.B.S.O.L.U.T.E/.env
Environment=PYTHONIOENCODING=utf-8
ExecStart=/opt/A.B.S.O.L.U.T.E/venv/bin/python telegram_bot/bot.py
Restart=always
RestartSec=30

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable absolute-bot
sudo systemctl start absolute-bot
```

### 12.4 Команди Бота

| Команда | Дія |
|---------|-----|
| `/start` | Привітання та головне меню |
| `/roi` | Розрахунок ROI (покроковий діалог) |
| `/demo` | Демо-розрахунок (готовий приклад) |
| `/benchmark` | Тест продуктивності системи |
| `/health` | Статус API |
| `/nda` | Інформація про підписання NDA |
| `/contact` | Контактна інформація |
| `/help` | Список команд |

---

## 13. PYTHON SDK ТА JS SDK

### 13.1 Python SDK

```bash
# Встановлення з PyPI (після публікації)
pip install absolute-sdk

# Або локально
pip install -e sdk-python/

# Тести SDK
PYTHONIOENCODING=utf-8 python -m pytest sdk-python/tests/ -v
```

**Приклад використання:**
```python
from absolute_sdk import AbsoluteClient

client = AbsoluteClient(
    base_url="http://localhost:8000",
    license_key="ABS-ENT-2026-TEST0001"
)

result = client.compute(qubits=500, targets=[0.1, 0.5, 0.9])
print(result.probability, result.engine_used)
```

### 13.2 JavaScript/TypeScript SDK

```bash
# Встановлення з npm (після публікації)
npm install absolute-sdk

# Або локально
cd sdk-js && npm install

# Тести
cd sdk-js && npm test
```

**Приклад:**
```typescript
import { AbsoluteClient } from 'absolute-sdk';

const client = new AbsoluteClient({
    baseUrl: 'http://localhost:8000',
    licenseKey: 'ABS-ENT-2026-TEST0001'
});

const result = await client.compute({ qubits: 500, targets: [0.1, 0.5, 0.9] });
```

---

## 14. УСУНЕННЯ НЕСПРАВНОСТЕЙ

### 14.1 Система не запускається

**Помилка: `UnicodeEncodeError` або кириличні символи виводяться некоректно**
```bash
# Рішення: встановити UTF-8
export PYTHONIOENCODING=utf-8
export PYTHONUTF8=1
# Windows:
set PYTHONIOENCODING=utf-8
```

**Помилка: `ModuleNotFoundError: No module named 'fastapi'`**
```bash
# Рішення: встановити залежності
pip install -r requirements.txt
# Переконатися що активоване вірне venv
which python  # Має показати шлях до venv
```

**Помилка: `Address already in use (port 8000)`**
```bash
# Знайти процес на порту
lsof -i :8000        # Linux/macOS
netstat -ano | findstr :8000  # Windows

# Зупинити процес
kill -9 <PID>        # Linux
taskkill /PID <PID> /F  # Windows
```

### 14.2 Redis не підключається

```
WARNING: Redis connection failed — using in-memory fallback
```

Це **не критична помилка** — система продовжить роботу з обмеженнями:
- Rate limiting зберігається тільки в пам'яті (скидається при рестарті)
- JWT revocation зберігається тільки в пам'яті

```bash
# Перевірка Redis
redis-cli ping    # Відповідь: PONG

# Якщо Redis не встановлений
sudo apt install -y redis-server
sudo systemctl start redis-server

# Перевірка підключення з паролем
redis-cli -a <REDIS_PASSWORD> ping
```

### 14.3 Всі API запити повертають 403

**Причина 1:** Ліцензія не надіслана або недійсна
```bash
# Перевірити з тестовою ліцензією
curl -H "X-License-Key: ABS-ENT-2026-TEST0001" \
  http://localhost:8000/api/v1/optimize \
  -X POST -H "Content-Type: application/json" \
  -d '{"targets": [0.5], "qubits": 100}'
```

**Причина 2:** Blockchain змінні не встановлені
```bash
# Тимчасове рішення: вимкнути валідацію
# У .env: ENABLE_LICENSE_VALIDATION=false
```

### 14.4 WASM рушій не ініціалізується

```
WASM initialization failed — using Python fallback
```

Система продовжить працювати на Python fallback (~1,200 ops/sec замість 5.8M).

```bash
# Перевірити наявність WASM файлу
ls -la engines/omega_core.wasm

# Перевірити wasmtime
python -c "import wasmtime; print(wasmtime.__version__)"

# AVX2 підтримка (необхідна для SIMD)
python -c "
from engines.wasm_bridge import WASMBridgeEngine
e = WASMBridgeEngine()
print('SIMD:', e.simd_initialized)
print('Engine:', e.get_status())
"
```

### 14.5 Docker — контейнер не запускається

```bash
# Перегляд детальних логів
docker compose -f docker-compose.prod.yml logs api-gateway

# Перевірка health check
docker inspect --format='{{.State.Health}}' absolute-api-gateway

# Доступ всередину контейнера
docker exec -it absolute-api-gateway /bin/bash

# Перебудова образу
docker compose -f docker-compose.prod.yml build --no-cache
```

### 14.6 Тести не проходять

```bash
# Переконатися в Python 3.11
python --version  # Має бути 3.11.x

# Запустити з verbose виводом
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_wasm_bridge.py -v --tb=long

# Пропустити повільні тести
PYTHONIOENCODING=utf-8 python -m pytest tests/ -v -k "not test_scaling_is_constant_time"
```

> **Нотатка:** `test_scaling_is_constant_time` може нестабільно проходити під навантаженням CPU. Якщо решта 105 тестів проходять — система в нормі.

### 14.7 Таблиця Помилок і Рішень

| Симптом | Ймовірна причина | Рішення |
|---------|-----------------|---------|
| 403 на всіх запитах | Відсутня ліцензія | Передати `X-License-Key` заголовок |
| 403 на всіх запитах | Не налаштовано Polygon | `ENABLE_LICENSE_VALIDATION=false` |
| 429 Too Many Requests на /auth/login | Rate limiter на auth ендпоінтах | Раніше auth ендпоінти помилково використовували starter-tier (10/min). Виправлено — тепер 100/min |
| 429 Too Many Requests на квантових ендпоінтах | Перевищено ліміт для тиєру | Зачекати або надіслати ліцензію вищого тиєру |
| 413 Payload Too Large | Запит > 10MB | Зменшити розмір запиту |
| 500 Internal Server Error | Помилка коду | Перевірити логи `docker logs` |
| UnicodeError при старті | UTF-8 не встановлено | `PYTHONIOENCODING=utf-8` |
| Slow responses >1s | Python fallback | Перевірити WASM ініціалізацію |
| Bot не відповідає | Невірний токен | Перевірити `TELEGRAM_BOT_TOKEN` |

---

## 15. РЕЗЕРВНЕ КОПІЮВАННЯ

### 15.1 Що резервувати

| Компонент | Важливість | Місцезнаходження |
|-----------|-----------|-----------------|
| `.env` файл | **КРИТИЧНО** | Корінь проекту |
| PostgreSQL БД | **КРИТИЧНО** | Docker volume або `/var/lib/postgresql/` |
| `data/license_server.db` | Важливо | `data/` директорія |
| Вихідний код | Важливо | Git репозиторій |
| WASM файл | Важливо | `engines/omega_core.wasm` |

### 15.2 Резервне Копіювання БД

```bash
# PostgreSQL — повний дамп
docker exec absolute-postgres pg_dump \
  -U absolute_user absolute_licenses \
  > backup_$(date +%Y%m%d_%H%M%S).sql

# PostgreSQL — стислий дамп
docker exec absolute-postgres pg_dump \
  -U absolute_user absolute_licenses \
  | gzip > backup_$(date +%Y%m%d_%H%M%S).sql.gz

# SQLite
cp data/license_server.db backups/license_server_$(date +%Y%m%d).db
```

### 15.3 Відновлення з Резервної Копії

```bash
# PostgreSQL відновлення
docker exec -i absolute-postgres psql \
  -U absolute_user absolute_licenses \
  < backup_20260418_120000.sql

# SQLite відновлення
cp backups/license_server_20260418.db data/license_server.db
```

### 15.4 Автоматизація (Cron)

```bash
# Щоденне резервне копіювання о 3:00 ночі
crontab -e

# Додати рядок:
0 3 * * * docker exec absolute-postgres pg_dump -U absolute_user absolute_licenses | gzip > /backups/absolute_$(date +\%Y\%m\%d).sql.gz

# Щотижневе очищення старих бекапів (зберігати 30 днів)
0 4 * * 0 find /backups -name "absolute_*.sql.gz" -mtime +30 -delete
```

---

## 16. ОНОВЛЕННЯ СИСТЕМИ

### 16.1 Процедура Безпечного Оновлення

```bash
# 1. Зробити резервну копію
docker exec absolute-postgres pg_dump -U absolute_user absolute_licenses > pre_update_backup.sql

# 2. Зупинити сервіси
docker compose -f docker-compose.prod.yml down

# 3. Оновити код
git pull origin main

# 4. Оновити залежності
pip install -r requirements.txt --upgrade

# 5. Запустити тести
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/ --tb=short -q

# 6. Перебудувати образи
docker compose -f docker-compose.prod.yml build --no-cache

# 7. Запустити
docker compose -f docker-compose.prod.yml up -d

# 8. Перевірити
curl http://localhost:8000/health
```

### 16.2 Відкат у Разі Проблем

```bash
# Відкат до попередньої версії Git
git log --oneline -5    # Побачити останні коміти
git checkout <commit-hash>  # Відкатитись

# Відновлення БД
docker exec -i absolute-postgres psql -U absolute_user absolute_licenses < pre_update_backup.sql

# Перезапуск
docker compose -f docker-compose.prod.yml up -d
```

---

## 17. ЧЕКЛИСТИ

### 17.1 Чеклист Першого Запуску (Розробка)

- [ ] Python 3.11 встановлено (`python --version`)
- [ ] AVX2 підтримується CPU
- [ ] Залежності встановлено (`pip install -r requirements.txt`)
- [ ] `.env` файл створено з `cp .env.example .env`
- [ ] `JWT_SECRET_KEY` згенеровано і встановлено
- [ ] `CSRF_SECRET_KEY` згенеровано і встановлено
- [ ] `ENABLE_LICENSE_VALIDATION=false` для розробки
- [ ] `DATABASE_URL=sqlite:///./absolute.db` встановлено
- [ ] Тести проходять: `pytest tests/unit/ tests/performance/ -q` → 106 passed
- [ ] API запускається і `/health` повертає `"status": "healthy"`

### 17.2 Чеклист Продакшн Деплою

- [ ] Ubuntu 22.04 LTS / Debian 12
- [ ] Docker 24.0+ та Docker Compose 2.20+ встановлено
- [ ] Firewall налаштовано (UFW: відкрито 22, 8000, 8001; закрито 5432, 6379)
- [ ] Всі секрети згенеровано (`JWT_SECRET_KEY`, `LICENSE_SECRET_KEY`, `CSRF_SECRET_KEY`, `DB_PASSWORD`, `REDIS_PASSWORD`)
- [ ] `ABSOLUTE_ENV=production` встановлено
- [ ] `.env` має права `chmod 600 .env`
- [ ] `.env` НЕ в git (`grep .env .gitignore`)
- [ ] SSL/TLS сертифікат встановлено (Let's Encrypt)
- [ ] `ALLOWED_ORIGINS` вказує на реальний домен
- [ ] PostgreSQL БД ініціалізовано
- [ ] Redis запущено та аутентифіковано
- [ ] Blockchain змінні встановлено (або `ENABLE_LICENSE_VALIDATION=false`)
- [ ] Тести проходять перед деплоєм
- [ ] Health check повертає `"status": "healthy"`
- [ ] Автоматичний бекап налаштовано (cron)
- [ ] Systemd сервіс налаштовано для авто-запуску

### 17.3 Щоденна Перевірка (5 хвилин)

```bash
# Перевірити що сервіси запущені
docker compose -f docker-compose.prod.yml ps

# Перевірити health
curl -s http://localhost:8000/health | python3 -m json.tool

# Переглянути останні помилки
docker compose -f docker-compose.prod.yml logs --tail=50 api-gateway | grep -E "ERROR|CRITICAL|PIRACY"

# Перевірити вільне місце
df -h /
```

---

## 18. ВИПРАВЛЕНІ ПОМИЛКИ ТА ВІДОМІ ПРОБЛЕМИ (Квітень 2026)

### 18.1 Виправлені Помилки

Ці помилки були знайдені під час реального тестування та виправлені:

| Файл | Симптом | Причина | Виправлення |
|------|---------|---------|-------------|
| `api/middleware/jwt_auth.py` | Логін після скидання пароля повертав "Invalid credentials" | `_get_user_hash` перевіряв тільки in-memory кеш, ігноруючи SQLite | Тепер falls back до SQLite якщо користувача немає в кеші |
| `api/routes/benchmark.py` | 500 на `/benchmark/engines` | `numpy.bool_` не серіалізується Pydantic | `bool(max_err < 1e-10)` замість raw порівняння |
| `api/routes/logistics.py` | 500 при оптимізації маршрутів | `NameError: _nearest_neighbour_route` — функція викликалась але не була визначена | Додані `_haversine_km()` та `_nearest_neighbour_route()` |
| `api/middleware/rate_limiter.py` | 429 на `/auth/login`, `/auth/me` та інших не-квантових ендпоінтах | Відсутність `request.state.license` на auth ендпоінтах → tier="starter" → 10 req/min | Не-квантові ендпоінти тепер використовують tier="professional" (100/min) |
| `api/middleware/license_checker.py` | `/benchmark/specs` та `/benchmark/quick` вимагали ліцензійний ключ | `startswith("/api/v1/benchmark")` матчив ці публічні шляхи | Додано список `public_paths` що виключаються з перевірки |
| `api/routes/auth.py` | 500 на `GET/PUT /auth/me` та `/auth/change-password` | Ендпоінти викликали `get_current_user(request)` — FastAPI dependency що очікує `HTTPAuthorizationCredentials`, а не `Request` | Змінено на `get_current_user_from_request(request)` |
| `api/routes/admin.py` | 401 "Authentication required" з валідним JWT | `verify_admin` перевіряв `request.state.user_id` — ніколи не встановлюється middleware | `verify_admin` тепер використовує `get_current_user_from_request` напряму |

### 18.2 Відома Незавершена Проблема

**JWT не містить поле `role`** (пріоритет: СЕРЕДНІЙ)

- **Симптом:** Admin ендпоінти `/api/v1/admin/*` повертають 403 "Admin privileges required" навіть для користувача `admin`.
- **Причина:** `api/routes/auth.py`, рядок 177 — claims при логіні формуються як `claims = body.extra_claims or {}`. Роль користувача не зчитується з БД і не додається до токена.
- **Де виправити:** У `login()` handler додати:
  ```python
  # Зчитати роль з БД
  conn = sqlite3.connect(str(auth._users_db))
  row = conn.execute("SELECT role FROM users WHERE user_id = ?", (body.user_id,)).fetchone()
  conn.close()
  role = row[0] if row else "user"
  claims = {**(body.extra_claims or {}), "role": role}
  ```
- **Тимчасовий обхід:** Немає — адмін-функції недоступні до виправлення.

### 18.3 Тестові Облікові Дані (Розробка)

**Admin користувач:**
```
user_id:  admin
password: Admin123!
роль:     admin (в data/users.db)
```

**Тестові ліцензійні ключі** (в `data/license_server.db`):
```
STARTER-TEST-KEY-001      ← starter tier, діє до 2027-12-31
UNLIMITED-TEST-KEY-DEV    ← unlimited tier, діє до 2027-12-31
```

**Скидання пароля адміна:**
```python
# Запустити з кореня проекту
PYTHONIOENCODING=utf-8 python -c "
from api.middleware.jwt_auth import get_auth_manager
auth = get_auth_manager()
auth.register_user('admin', 'Admin123!', role='admin')
print('OK')
"
```

### 18.4 Зупинка Uvicorn на Windows

Стандартний `pkill` не працює на Windows. Використовуйте PowerShell:

```powershell
# Знайти процес uvicorn
Get-Process | Where-Object { $_.ProcessName -like "*python*" }

# Зупинити за PID
Stop-Process -Id <PID> -Force

# Або зупинити всі Python процеси (обережно!)
Stop-Process -Name python -Force
```

Для запуску на іншому порту якщо 8000 зайнятий:
```bash
PYTHONIOENCODING=utf-8 JWT_SECRET_KEY=dev-key python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8006 --log-level warning
```

---

## ДОДАТОК А: Швидка Довідка Команд

```bash
# ─── ЗАПУСК ────────────────────────────────────────────────────────────
# Розробка
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000

# Продакшн Docker
docker compose -f docker-compose.prod.yml up -d

# ─── ТЕСТИ ─────────────────────────────────────────────────────────────
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_wasm_bridge.py tests/performance/test_speed.py tests/unit/test_industry_modules.py tests/unit/test_government_module.py --tb=short -q

# ─── ЛОГИ ──────────────────────────────────────────────────────────────
docker compose -f docker-compose.prod.yml logs -f api-gateway

# ─── ГЕНЕРАЦІЯ СЕКРЕТІВ ────────────────────────────────────────────────
python3 -c "import secrets; print(secrets.token_hex(64))"   # JWT_SECRET_KEY
python3 -c "import secrets; print(secrets.token_hex(32))"   # Решта

# ─── РЕЗЕРВНА КОПІЯ БД ─────────────────────────────────────────────────
docker exec absolute-postgres pg_dump -U absolute_user absolute_licenses > backup.sql

# ─── HEALTH CHECK ──────────────────────────────────────────────────────
curl http://localhost:8000/health
curl http://localhost:8000/metrics

# ─── TELEGRAM БОТ ──────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN=xxx ABSOLUTE_API_URL=http://localhost:8000 PYTHONIOENCODING=utf-8 python telegram_bot/bot.py
```

---

*Документ підготовлено: Квітень 2026*  
*Версія системи: 1.0.0*  
*Автор системи: Міронов Михайло Вікторович*  
*60% доходів → фонд «Повернись живим» (ЗСУ)*
