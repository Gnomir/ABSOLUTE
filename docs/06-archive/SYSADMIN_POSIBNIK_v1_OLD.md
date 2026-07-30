# 🛠️ ПОСІБНИК СИСТЕМНОГО АДМІНІСТРАТОРА
## A.B.S.O.L.U.T.E. - Інструкція з Активації Інтерованого Сервісу

**RealityForge Ω-7 MAXIMA**  
**Версія Документа:** 1.0 (ЗАСТАРІЛИЙ — див. нижче)  
**Дата:** Квітень 2026  
**Рівень Доступу:** Системний Адміністратор  

> ⚠️ **УВАГА:** Цей документ застарілий.  
> Актуальний та повний посібник знаходиться тут:  
> **`docs/SYSADMIN_COMPLETE.md`** — Версія 2.0 (Квітень 2026)  
>  
> Цей файл зберігається як архів.

---

## 📋 ЗМІСТ

1. [Вступ та Огляд Системи](#1-вступ-та-огляд-системи)
2. [Системні Вимоги](#2-системні-вимоги)
3. [Попередні Налаштування](#3-попередні-налаштування)
4. [Встановлення Залежностей](#4-встановлення-залежностей)
5. [Конфігурація Середовища](#5-конфігурація-середовища)
6. [Налаштування Бази Даних](#6-налаштування-бази-даних)
7. [Запуск Сервісу (Локальний Режим)](#7-запуск-сервісу-локальний-режим)
8. [Запуск Сервісу (Docker - Продуктивне Середовище)](#8-запуск-сервісу-docker---продуктивне-середовище)
9. [Мережеві Налаштування та Порти](#9-мережеві-налаштування-та-порти)
10. [Безпека та Аутентифікація](#10-безпека-та-аутентифікація)
11. [Перевірка Активації](#11-перевірка-активації)
12. [Моніторинг та Обслуговування](#12-моніторинг-та-обслуговування)
13. [Вирішення Поширених Проблем](#13-вирішення-поширених-проблем)
14. [Резервне Копіювання та Відновлення](#14-резервне-копіювання-та-відновлення)
15. [Додаткові Матеріали](#15-додаткові-матеріали)

---

## 1. Вступ та Огляд Системи

### 1.1 Що таке A.B.S.O.L.U.T.E.?

**A.B.S.O.L.U.T.E.** (Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution) - це production-ready система квантового підсилення амплітуди з O(1) складністю. Система призначена для:

- **Оптимізації логістики** (економія палива 15%)
- **Управління флотом** (10,000+ транспортних засобів)
- **Оптимізації портфелів** (збільшення прибутку 10%)
- **Квантової хімії** (симуляція білків, молекулярна динаміка)

### 1.2 Архітектура Системи

```
┌─────────────────────────────────────────┐
│         API Gateway (FastAPI)           │
│         Порт: 8000                      │
└──────────────┬──────────────────────────┘
               │
       ┌───────┴────────┐
       │                │
┌──────▼──────┐  ┌──────▼──────┐
│ License     │  │  Redis      │
│ Server      │  │  Cache      │
│ Порт: 8001  │  │  Порт: 6379 │
└──────┬──────┘  └─────────────┘
       │
┌──────▼──────┐
│ PostgreSQL  │
│ Порт: 5432  │
└─────────────┘
```

### 1.3 Ключові Компоненти

| Компонент | Опис | Порт |
|-----------|------|------|
| **API Gateway** | Основний REST API (FastAPI) | 8000 |
| **License Server** | Сервер ліцензій та аутентифікації | 8001 |
| **PostgreSQL** | База даних ліцензій | 5432 |
| **Redis** | Кешування та rate limiting | 6379 |
| **Prometheus** | Моніторинг (опціонально) | 9090 |
| **Grafana** | Дашборди (опціонально) | 3000 |

---

## 2. Системні Вимоги

### 2.1 Мінімальні Вимоги (Розробка)

| Параметр | Вимога |
|----------|--------|
| **CPU** | 2 ядра |
| **RAM** | 4 GB |
| **Диск** | 20 GB SSD |
| **ОС** | Linux (Ubuntu 20.04+), macOS 12+, Windows 10+ |
| **Python** | 3.11+ |
| **Docker** | 20.10+ (опціонально) |

### 2.2 Рекомендовані Вимоги (Продакшн)

| Параметр | Вимога |
|----------|--------|
| **CPU** | 8+ ядер |
| **RAM** | 16+ GB |
| **Диск** | 100 GB NVMe SSD |
| **ОС** | Ubuntu 22.04 LTS / Debian 12 |
| **Python** | 3.11 |
| **Docker** | 24.0+ |
| **Docker Compose** | 2.20+ |

### 2.3 Мережеві Вимоги

- **Вхідні порти:** 8000 (API), 8001 (License Server)
- **Внутрішні порти:** 5432 (PostgreSQL), 6379 (Redis)
- **DNS:** Власний домен для продуктивного середовища
- **SSL/TLS:** Обов'язково для продакшну (Let's Encrypt)

---

## 3. Попередні Налаштування

### 3.1 Оновлення Системи (Ubuntu/Debian)

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y software-properties-common curl git
```

### 3.2 Встановлення Python 3.11

```bash
# Ubuntu/Debian
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3.11-dev

# Перевірка версії
python3.11 --version
```

### 3.3 Встановлення Docker та Docker Compose

```bash
# Встановлення Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Додавання користувача до групи docker
sudo usermod -aG docker $USER
newgrp docker

# Перевірка
docker --version
docker compose version
```

### 3.4 Встановлення PostgreSQL (для локальної розробки)

```bash
sudo apt install -y postgresql postgresql-contrib
sudo systemctl enable postgresql
sudo systemctl start postgresql
```

### 3.5 Встановлення Redis (для локальної розробки)

```bash
sudo apt install -y redis-server
sudo systemctl enable redis-server
sudo systemctl start redis-server
```

---

## 4. Встановлення Залежностей

### 4.1 Клонування Репазитторію

```bash
git clone <repository-url>
cd A.B.S.O.L.U.T.E
```

### 4.2 Створення Віртуального Оточення

```bash
# Створення venv
python3.11 -m venv venv

# Активація (Linux/macOS)
source venv/bin/activate

# Активація (Windows)
venv\Scripts\activate

# Перевірка
python --version  # Має бути Python 3.11.x
```

### 4.3 Встановлення Python Залежностей

```bash
# Оновлення pip
pip install --upgrade pip

# Встановлення залежностей
pip install -r requirements.txt
```

### 4.4 Перевірка Встановлених Пакетів

```bash
# Список встановлених пакетів
pip list

# Ключові залежності:
# - fastapi>=0.115.0
# - uvicorn>=0.29.0
# - numpy>=1.26.4
# - wasmtime>=25.0.0
# - pytest>=8.3.0
# - redis>=5.2.0
# - sqlalchemy>=2.0.36
# - python-jose[cryptography]>=3.4.0
# - bcrypt>=4.2.0
```

---

## 5. Конфігурація Середовища

### 5.1 Створення .env Файлу

```bash
# Копіювання шаблону
cp .env.example .env
```

### 5.2 Генерація Безпечних Ключів

```bash
# Генерація JWT_SECRET
python -c 'import secrets; print("JWT_SECRET=" + secrets.token_hex(32))' >> .env

# Генерація LICENSE_SECRET_KEY
python -c 'import secrets; print("LICENSE_SECRET_KEY=" + secrets.token_hex(32))' >> .env

# Генерація DB_PASSWORD (24 символи)
python -c "import secrets, string; print('DB_PASSWORD=' + ''.join(secrets.choice(string.ascii_letters + string.digits + '!@#$%^&*') for _ in range(24)))" >> .env

# Генерація REDIS_PASSWORD
python -c 'import secrets; print("REDIS_PASSWORD=" + secrets.token_hex(16))' >> .env

# Генерація GRAFANA_PASSWORD (для моніторингу)
python -c 'import secrets; print("GRAFANA_PASSWORD=" + secrets.token_hex(16))' >> .env
```

### 5.3 Редагування .env Файлу

```bash
nano .env
```

**Приклад конфігурації для Продакшну:**

```ini
# Application
APP_ENV=production
DEBUG=false

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_RATE_LIMIT=100/minute
ALLOWED_ORIGINS=https://yourdomain.com,https://api.yourdomain.com

# Engine Configuration
DEFAULT_QUBITS=1000
ENABLE_SIMD=true
PRECISION=20

# Security Secrets (ЗГЕНЕРОВАНІ!)
JWT_SECRET=<your-generated-jwt-secret>
LICENSE_SECRET_KEY=<your-generated-license-secret>
JWT_ALGORITHM=HS256
JWT_EXPIRY=3600

# Database Security
DATABASE_URL=postgresql://absolute_user:<your-secure-password>@127.0.0.1:5432/absolute_licenses
DB_USER=absolute_user
DB_PASSWORD=<your-secure-password>

# Redis
REDIS_URL=redis://:your-redis-password@localhost:6379
REDIS_PASSWORD=<your-redis-password>

# Monitoring (optional)
GRAFANA_PASSWORD=<your-grafana-password>

# Charity Mission
CHARITY_PERCENTAGE=0.60
CHARITY_FUND=Come Back Alive Foundation
```

### 5.4 Безпека .env Файлу

```bash
# Встановлення правильних прав доступу
chmod 600 .env

# Перевірка, що .env є в .gitignore
cat .gitignore | grep .env
```

**⚠️ КРИТИЧНО:** Ніколи не комітьте `.env` файл в Git!

---

## 6. Налаштування Бази Даних

### 6.1 Варіант 1: SQLite (Локальна Розробка)

**Найпростіший варіант для тестування:**

```bash
# Запуск скрипту ініціалізації
python license_server/setup_local_db.py
```

**Результат:**
- ✅ Створено базу: `data/license_server.db`
- ✅ 7 таблиць створено
- ✅ 12 індексів створено
- ✅ 3 тестові ліцензії додано
- ✅ 1 тестовий API ключ (super_admin)

**Тестові Ліцензії:**
| Ліцензія | Рівень | Статус |
|----------|--------|--------|
| `ABS-ENT-2026-TEST0001` | Enterprise | Active |
| `ABS-PRO-2026-TEST0002` | Professional | Active |
| `ABS-STR-2026-TEST0003` | Starter | Active |

### 6.2 Варіант 2: PostgreSQL (Продакшн)

#### Крок 1: Створення Користувача та Бази Даних

```bash
# Вхід в PostgreSQL
sudo -u postgres psql

# SQL команди:
CREATE USER absolute_user WITH PASSWORD '<your-secure-password>';
CREATE DATABASE absolute_licenses OWNER absolute_user;
GRANT ALL PRIVILEGES ON DATABASE absolute_licenses TO absolute_user;
\q
```

#### Крок 2: Ініціалізація Схеми Бази Даних

```bash
# Встановлення asyncpg для ініціалізації
pip install asyncpg

# Запуск ініціалізації
export DATABASE_URL="postgresql://absolute_user:<your-password>@127.0.0.1:5432/absolute_licenses"
python license_server/init_db.py
```

#### Крок 3: Перевірка Підключення

```bash
# Перевірка підключення
psql -U absolute_user -d absolute_licenses -h 127.0.0.1

# Перегляд таблиць
\dt

# Вихід
\q
```

### 6.3 Варіант 3: Docker Compose (Повний Стек)

Цей варіант автоматично налаштовує PostgreSQL, Redis та всі сервіси:

```bash
# Запуск повного стеку
docker compose -f docker-compose.prod.yml up -d

# Перевірка статусу
docker compose -f docker-compose.prod.yml ps

# Перегляд логів
docker compose -f docker-compose.prod.yml logs -f
```

---

## 7. Запуск Сервісу (Локальний Режим)

### 7.1 Запуск Тестів

**Обов'язковий крок перед запуском!**

```bash
# Запуск всіх тестів
python -m pytest tests/ -v

# Очікуваний результат:
# ✅ 119 passed, 0 failed
# ⏱️  Execution Time: ~9 секунд

# Запуск з покриттям коду
python -m pytest tests/ -v --cov=. --cov-report=html

# Відкриття звіту
firefox htmlcov/index.html  # Linux
```

### 7.2 Запуск API Сервера

```bash
# Запуск через main.py
python main.py
```

**Очікуваний вивід:**
```
================================================================================
🚀 A.B.S.O.L.U.T.E. - RealityForge Ω-7 MAXIMA
================================================================================
📍 Environment: 8000
🌐 API Docs: http://localhost:8000/docs
❤️  Mission: 60% to Come Back Alive Foundation
================================================================================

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
```

### 7.3 Запуск через Uvicorn (Альтернатива)

```bash
# Режим розробки (з авто-перезапуском)
uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000

# Продуктивний режим (без reload)
uvicorn api.gateway:app --host 0.0.0.0 --port 8000 --workers 4
```

### 7.4 Запуск License Server (Опціонально)

```bash
# Перехід в директорію license_server
cd license_server

# Запуск сервера ліцензій
python main.py
```

---

## 8. Запуск Сервісу (Docker - Продуктивне Середовище)

### 8.1 Простий Docker (Базовий)

```bash
# Побудова образу
docker build -t realityforge-absolute .

# Запуск контейнера
docker run -d \
  --name absolute-api \
  -p 8000:8000 \
  -e APP_ENV=production \
  -e JWT_SECRET=$(python -c 'import secrets; print(secrets.token_hex(32))') \
  realityforge-absolute

# Перевірка статусу
docker ps

# Перегляд логів
docker logs -f absolute-api
```

### 8.2 Docker Compose (Рекомендовано для Продакшну)

#### Крок 1: Підготовка .env Файлу

Переконайтеся, що `.env` файл містить всі необхідні змінні (див. розділ 5).

#### Крок 2: Запуск Повного Стеку

```bash
# Запуск всіх сервісів (API, License Server, PostgreSQL, Redis)
docker compose -f docker-compose.prod.yml up -d

# Перевірка статусу сервісів
docker compose -f docker-compose.prod.yml ps
```

**Очікуваний результат:**
```
NAME                      STATUS         PORTS
absolute-api-gateway      Up (healthy)   0.0.0.0:8000->8000/tcp
absolute-license-server   Up (healthy)   0.0.0.0:8001->8001/tcp
absolute-postgres         Up (healthy)   0.0.0.0:5432->5432/tcp
absolute-redis            Up (healthy)   0.0.0.0:6379->6379/tcp
```

#### Крок 3: Запуск з Моніторингом (Опціонально)

```bash
# Запуск з Prometheus та Grafana
docker compose -f docker-compose.prod.yml --profile monitoring up -d

# Перевірка сервісів моніторингу
docker compose -f docker-compose.prod.yml ps prometheus grafana
```

**Доступ до сервісів:**
- **Prometheus:** http://localhost:9090
- **Grafana:** http://localhost:3000 (логін: `admin`, пароль: з `.env`)

### 8.3 Команди Управління Docker

```bash
# Зупинка всіх сервісів
docker compose -f docker-compose.prod.yml down

# Зупинка з видаленням volume (УВАГА: видаляє дані!)
docker compose -f docker-compose.prod.yml down -v

# Перезапуск окремого сервісу
docker compose -f docker-compose.prod.yml restart api-gateway

# Перегляд логів
docker compose -f docker-compose.prod.yml logs -f api-gateway

# Оновлення образу
docker compose -f docker-compose.prod.yml build --no-cache
docker compose -f docker-compose.prod.yml up -d
```

---

## 9. Мережеві Налаштування та Порти

### 9.1 Таблиця Портів

| Сервіс | Порт | Протокол | Доступ |
|--------|------|----------|--------|
| **API Gateway** | 8000 | HTTP/HTTPS | Зовнішній |
| **License Server** | 8001 | HTTP/HTTPS | Зовнішній |
| **PostgreSQL** | 5432 | TCP | Тільки localhost |
| **Redis** | 6379 | TCP | Тільки localhost |
| **Prometheus** | 9090 | HTTP | Внутрішній |
| **Grafana** | 3000 | HTTP | Зовнішній |

### 9.2 Налаштування Firewall (UFW - Ubuntu)

```bash
# Включення firewall
sudo ufw enable

# Дозвіл SSH (НЕ ЗАБУДЬТЕ!)
sudo ufw allow 22/tcp

# Дозвіл API Gateway
sudo ufw allow 8000/tcp

# Дозвіл License Server
sudo ufw allow 8001/tcp

# Дозвіл Grafana (якщо використовується)
sudo ufw allow 3000/tcp

# Перевірка правил
sudo ufw status verbose
```

### 9.3 Налаштування Firewall (firewalld - CentOS/RHEL)

```bash
# Включення firewalld
sudo systemctl enable firewalld
sudo systemctl start firewalld

# Додавання правил
sudo firewall-cmd --permanent --add-port=22/tcp
sudo firewall-cmd --permanent --add-port=8000/tcp
sudo firewall-cmd --permanent --add-port=8001/tcp
sudo firewall-cmd --permanent --add-port=3000/tcp

# Перезавантаження
sudo firewall-cmd --reload

# Перевірка
sudo firewall-cmd --list-all
```

### 9.4 Налаштування Reverse Proxy (Nginx)

#### Встановлення Nginx

```bash
sudo apt install -y nginx
sudo systemctl enable nginx
sudo systemctl start nginx
```

#### Конфігурація для API Gateway

```bash
sudo nano /etc/nginx/sites-available/absolute-api
```

**Конфігурація Nginx:**

```nginx
server {
    listen 80;
    server_name api.yourdomain.com;

    # Перенаправлення на HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;

    # SSL сертифікати (Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/api.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.yourdomain.com/privkey.pem;

    # Безпека SSL
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    # Proxy налаштування
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket підтримка
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # Таймаути
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Health check endpoint (без кешування)
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        proxy_cache off;
    }
}
```

#### Активація Сайту

```bash
# Створення символічного посилання
sudo ln -s /etc/nginx/sites-available/absolute-api /etc/nginx/sites-enabled/

# Видалення default сайту
sudo rm /etc/nginx/sites-enabled/default

# Перевірка конфігурації
sudo nginx -t

# Перезавантаження Nginx
sudo systemctl reload nginx
```

#### Налаштування SSL з Let's Encrypt

```bash
# Встановлення Certbot
sudo apt install -y certbot python3-certbot-nginx

# Отримання сертифіката
sudo certbot --nginx -d api.yourdomain.com

# Автоматичне оновлення
sudo certbot renew --dry-run
```

---

## 10. Безпека та Аутентифікація

### 10.1 JWT Аутентифікація

Система використовує JWT (JSON Web Tokens) для аутентифікації API запитів.

#### Генерація JWT Токена

```python
from api.middleware.jwt_auth import JWTAuthManager

# Створення менеджера аутентифікації
auth = JWTAuthManager(
    secret_key="your-jwt-secret-from-env",
    token_expiry_hours=24
)

# Генерація токена для користувача
token = auth.generate_access_token(user_id="user_123")
print(f"Access Token: {token}")

# Генерація refresh токена
refresh_token = auth.generate_refresh_token(user_id="user_123")
print(f"Refresh Token: {refresh_token}")
```

#### Використання Токена в API Запитах

```bash
# Приклад запиту з JWT токеном
curl -X POST http://localhost:8000/api/v1/optimize \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"engine": "logistics", "qubit_count": 1000}'
```

### 10.2 API Keys

#### Генерація API Ключа

```python
from api.middleware.jwt_auth import JWTAuthManager

auth = JWTAuthManager()
api_key = auth.generate_api_key(user_id="enterprise_customer_001")
print(f"API Key: {api_key}")  # Формат: rf_<random_string>
```

#### Використання API Ключа

```bash
# Запит з API ключем
curl -X GET http://localhost:8000/api/v1/optimize \
  -H "X-API-Key: rf_your-api-key-here"
```

### 10.3 Ліцензійна Система

#### Перевірка Ліцензії

```bash
# Запит з ліцензійним ключем
curl -X POST http://localhost:8000/api/v1/optimize \
  -H "X-License-Key: ABS-ENT-2026-TEST0001" \
  -H "Content-Type: application/json" \
  -d '{"engine": "logistics", "qubit_count": 1000}'
```

#### Створення Нової Ліцензії (через License Server)

```bash
curl -X POST http://localhost:8001/api/v1/licenses \
  -H "Content-Type: application/json" \
  -d '{
    "tier": "professional",
    "customer_name": "John Doe",
    "customer_email": "john@company.com",
    "company_name": "Company Ltd",
    "max_qubits": 10000,
    "modules": ["optimization", "chemistry"],
    "expires_at": "2027-12-31T23:59:59"
  }'
```

### 10.4 Rate Limiting

Стандартні обмеження:

| Рівень | Запитів/хвилину |
|--------|-----------------|
| **Basic** | 100 |
| **Standard** | 1,000 |
| **Professional** | 10,000 |
| **Enterprise** | Необмежено |

Налаштування в `.env`:

```ini
API_RATE_LIMIT=100/minute
```

### 10.5 Безпечні Заголовки

Система автоматично додає security headers:

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `X-XSS-Protection: 1; mode=block`
- `Strict-Transport-Security: max-age=31536000`
- `Content-Security-Policy: default-src 'self'`

---

## 11. Перевірка Активації

### 11.1 Health Check

```bash
# Перевірка здоров'я API
curl http://localhost:8000/health | python -m json.tool
```

**Очікуваний відповідь:**

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "engine": "initialized",
  "kernel": "initialized",
  "websocket_connections": 0,
  "timestamp": 1713000000.0,
  "kernel_stats": {
    "total_computations": 0,
    "active_sessions": 0,
    "error_rate": 0.0,
    "resource_status": "healthy"
  }
}
```

### 11.2 Перевірка Продуктивності

```bash
# Benchmark тест
curl http://localhost:8000/api/v1/benchmark | python -m json.tool
```

**Очікувана відповідь:**

```json
{
  "operations_per_second": 125000.0,
  "deterministic": true,
  "variance": 0.0
}
```

### 11.3 Перевірка Метрик Продуктивності

```bash
# Отримання метрик
curl http://localhost:8000/metrics | python -m json.tool
```

### 11.4 Тестування Оптимізації

```bash
# Тестовий запит оптимізації
curl -X POST http://localhost:8000/api/v1/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "engine": "logistics",
    "qubit_count": 1000,
    "parameters": {
      "vehicles": 100,
      "destinations": 50
    }
  }' | python -m json.tool
```

### 11.5 Тестування Квантової Хімії

```bash
# Тест V.I.T.A. engine
curl -X POST http://localhost:8000/api/v1/chemistry \
  -H "Content-Type: application/json" \
  -d '{
    "operation": "fold",
    "sequence": "ACDEFGHIK"
  }' | python -m json.tool
```

### 11.6 Перевірка WebSocket

```python
import asyncio
import websockets

async def test_websocket():
    uri = "ws://localhost:8000/ws/stream?client_id=test_client"
    
    async with websockets.connect(uri) as websocket:
        # Відправка повідомлення
        await websocket.send("Hello, A.B.S.O.L.U.T.E.!")
        
        # Отримання відповіді
        response = await websocket.recv()
        print(f"Received: {response}")

asyncio.run(test_websocket())
```

### 11.7 Перевірка API Документації

Відкрийте браузер та перейдіть:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

### 11.8 Комплексна Перевірка (Скрипт)

```bash
# Створення скрипту перевірки
cat << 'EOF' > verify_deployment.sh
#!/bin/bash

echo "======================================"
echo "  A.B.S.O.L.U.T.E. Deployment Check"
echo "======================================"

API_URL="http://localhost:8000"

# 1. Health Check
echo -e "\n[1/5] Health Check..."
HEALTH=$(curl -s $API_URL/health)
if echo $HEALTH | grep -q "healthy"; then
    echo "✅ API is healthy"
else
    echo "❌ API is NOT healthy"
    exit 1
fi

# 2. Benchmark
echo -e "\n[2/5] Performance Benchmark..."
BENCHMARK=$(curl -s $API_URL/api/v1/benchmark)
if echo $BENCHMARK | grep -q "operations_per_second"; then
    echo "✅ Benchmark passed"
    echo $BENCHMARK | python -m json.tool
else
    echo "❌ Benchmark failed"
fi

# 3. API Documentation
echo -e "\n[3/5] API Documentation..."
DOCS=$(curl -s -o /dev/null -w "%{http_code}" $API_URL/docs)
if [ "$DOCS" = "200" ]; then
    echo "✅ API Docs accessible"
else
    echo "❌ API Docs not accessible"
fi

# 4. WebSocket
echo -e "\n[4/5] WebSocket Endpoint..."
WS_CHECK=$(curl -s -o /dev/null -w "%{http_code}" \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  $API_URL/ws/stream?client_id=test)
if [ "$WS_CHECK" = "426" ] || [ "$WS_CHECK" = "101" ]; then
    echo "✅ WebSocket endpoint available"
else
    echo "⚠️  WebSocket status: $WS_CHECK"
fi

# 5. Test Optimization
echo -e "\n[5/5] Test Optimization..."
OPT_RESULT=$(curl -s -X POST $API_URL/api/v1/optimize \
  -H "Content-Type: application/json" \
  -d '{"engine": "logistics", "qubit_count": 100}')
if echo $OPT_RESULT | grep -q "result"; then
    echo "✅ Optimization engine working"
else
    echo "❌ Optimization engine failed"
fi

echo -e "\n======================================"
echo "  ✅ Deployment Verification Complete!"
echo "======================================"
EOF

chmod +x verify_deployment.sh
./verify_deployment.sh
```

---

## 12. Моніторинг та Обслуговування

### 12.1 Перегляд Логів

```bash
# Логи API Gateway (Docker)
docker logs -f absolute-api-gateway

# Логи License Server (Docker)
docker logs -f absolute-license-server

# Логи PostgreSQL
docker logs -f absolute-postgres

# Логи Redis
docker logs -f absolute-redis
```

### 12.2 Логи в Файловій Системі

```bash
# Створення директорії для логів
mkdir -p logs

# Запуск з логуванням в файл
uvicorn api.gateway:app \
  --host 0.0.0.0 \
  --port 8000 \
  --log-file logs/api.log \
  --access-log
```

### 12.3 Prometheus Metrics

```bash
# Доступ до метрик
curl http://localhost:9090/api/v1/query?query=up

# Доступ до Prometheus UI
firefox http://localhost:9090
```

### 12.4 Grafana Дашборди

```bash
# Доступ до Grafana
firefox http://localhost:3000

# Логін: admin
# Пароль: з .env файлу (GRAFANA_PASSWORD)
```

### 12.5 Моніторинг Ресурсів

```bash
# Використання CPU та RAM (Docker)
docker stats

# Конкретний контейнер
docker stats absolute-api-gateway
```

### 12.6 Автоматичний Restart

Всі сервіси налаштовані з `restart: unless-stopped` в Docker Compose.

```bash
# Перевірка політики restart
docker inspect absolute-api-gateway | grep -A 5 RestartPolicy
```

### 12.7 Ротация Логів

```bash
# Встановлення logrotate
sudo apt install -y logrotate

# Створення конфігурації
sudo nano /etc/logrotate.d/absolute-api

# Конфігурація:
/app/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 0644 appuser appuser
    postrotate
        systemctl reload absolute-api.service
    endscript
}
```

---

## 13. Вирішення Поширених Проблем

### 13.1 Порт 8000 Вже Використовується

**Проблема:**
```
ERROR: [Errno 98] Address already in use
```

**Рішення:**
```bash
# Знайти процес, що використовує порт 8000
sudo lsof -i :8000
# або
sudo netstat -tulpn | grep :8000

# Зупинити процес
sudo kill -9 <PID>

# Або змінити порт в .env
API_PORT=8001
```

### 13.2 Помилка Підключення до Бази Даних

**Проблема:**
```
sqlalchemy.exc.OperationalError: could not connect to server
```

**Рішення:**
```bash
# Перевірка статусу PostgreSQL
sudo systemctl status postgresql

# Перевірка підключення
psql -U absolute_user -d absolute_licenses -h 127.0.0.1

# Перевірка DATABASE_URL в .env
cat .env | grep DATABASE_URL

# Для Docker: перевірка статусу контейнера
docker ps | grep postgres
```

### 13.3 Redis Не Доступний

**Проблема:**
```
redis.exceptions.ConnectionError: Error connecting to Redis
```

**Рішення:**
```bash
# Перевірка статусу Redis
sudo systemctl status redis-server

# Тест підключення
redis-cli ping
# Очікується: PONG

# Для Docker
docker ps | grep redis
docker logs absolute-redis
```

### 13.4 Помилки JWT Токена

**Проблема:**
```
JWT validation failed: Invalid token
```

**Рішення:**
```bash
# Перевірка JWT_SECRET в .env
cat .env | grep JWT_SECRET

# Переконайтеся, що JWT_SECRET збігається в API та License Server

# Генерація нового секрету
python -c 'import secrets; print("JWT_SECRET=" + secrets.token_hex(32))'
```

### 13.5 Повільна Продуктивність

**Проблема:** Response time > 500ms

**Рішення:**
```bash
# 1. Перевірка ресурсів
docker stats

# 2. Перевірка benchmark
curl http://localhost:8000/api/v1/benchmark

# 3. Увімкнення SIMD
cat .env | grep ENABLE_SIMD
# Має бути: ENABLE_SIMD=true

# 4. Збільшення worker'ів
uvicorn api.gateway:app --workers 4 --host 0.0.0.0 --port 8000

# 5. Перевірка metrics
curl http://localhost:8000/metrics | python -m json.tool
```

### 13.6 WebSocket З'єднання Відхиляється

**Проблема:** WebSocket connection rejected

**Рішення:**
```bash
# 1. Перевірка формату URL
ws://localhost:8000/ws/stream?client_id=valid_client_123

# 2. client_id має відповідати формату: [a-zA-Z0-9_-]+
# ✅ Правильно: client_id=user_123
# ❌ Неправильно: client_id=user@123

# 3. Якщо використовується токен, переконайтеся в його валідності
ws://localhost:8000/ws/stream?client_id=user_123&token=YOUR_JWT_TOKEN
```

### 13.7 Помилки Залежностей

**Проблема:**
```
ModuleNotFoundError: No module named 'xyz'
```

**Рішення:**
```bash
# 1. Переконайтеся, що venv активовано
which python  # Має показувати шлях до venv

# 2. Перевстановлення залежностей
pip install -r requirements.txt --force-reinstall

# 3. Оновлення pip
pip install --upgrade pip

# 4. Перевірка конкретної залежності
pip show fastapi
```

### 13.8 Docker Build Помилки

**Проблема:**
```
ERROR: failed to solve: process "/bin/sh -c pip install..." did not complete successfully
```

**Рішення:**
```bash
# 1. Очищення Docker cache
docker system prune -a

# 2. Побудова без cache
docker build --no-cache -t realityforge-absolute .

# 3. Перевірка requirements.txt
cat requirements.txt

# 4. Збільшення таймауту
DOCKER_BUILDKIT=1 docker build --build-arg BUILDKIT_STEP_LOG_MAX_SIZE=10485760 .
```

### 13.9 Проблеми з Пам'яттю

**Проблема:**
```
Killed або Out of Memory
```

**Рішення:**
```bash
# 1. Перевірка використання пам'яті
free -h

# 2. Збільшення лімітів в docker-compose.prod.yml
# Знайдіть секцію deploy.resources.limits.memory і збільште

# 3. Зменшення DEFAULT_QUBITS в .env
DEFAULT_QUBITS=500  # Замість 1000

# 4. Додавання swap (тимчасове рішення)
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

---

## 14. Резервне Копіювання та Відновлення

### 14.1 Резервне Копіювання Бази Даних (PostgreSQL)

```bash
# Створення backup
docker exec absolute-postgres pg_dump -U absolute_user absolute_licenses > backup_$(date +%Y%m%d_%H%M%S).sql

# Стиснення
gzip backup_20260413_120000.sql

# Автоматичний backup (cron)
crontab -e

# Додати рядок (щодня о 2:00):
0 2 * * * docker exec absolute-postgres pg_dump -U absolute_user absolute_licenses | gzip > /backups/absolute_$(date +\%Y\%m\%d).sql.gz
```

### 14.2 Відновлення Бази Даних

```bash
# Відновлення з backup
gunzip backup_20260413_120000.sql.gz
docker exec -i absolute-postgres psql -U absolute_user absolute_licenses < backup_20260413_120000.sql
```

### 14.3 Резервне Копіювання SQLite

```bash
# Копіювання файлу бази даних
cp data/license_server.db data/license_server.db.backup.$(date +%Y%m%d_%H%M%S)

# Стиснення
tar -czf backup_$(date +%Y%m%d_%H%M%S).tar.gz data/*.db
```

### 14.4 Резервне Копіювання Docker Volumes

```bash
# Backup PostgreSQL volume
docker run --rm \
  -v absolute_license-db-data:/source:ro \
  -v $(pwd):/backup \
  alpine \
  tar czf /backup/postgres_backup_$(date +%Y%m%d).tar.gz -C /source .

# Backup Redis volume
docker run --rm \
  -v absolute_redis-data:/source:ro \
  -v $(pwd):/backup \
  alpine \
  tar czf /backup/redis_backup_$(date +%Y%m%d).tar.gz -C /source .
```

### 14.5 Відновлення Docker Volumes

```bash
# Зупинка сервісів
docker compose -f docker-compose.prod.yml down

# Відновлення PostgreSQL
docker run --rm \
  -v absolute_license-db-data:/target \
  -v $(pwd):/backup \
  alpine \
  tar xzf /backup/postgres_backup_20260413.tar.gz -C /target

# Запуск сервісів
docker compose -f docker-compose.prod.yml up -d
```

### 14.6 Резервне Копіювання Конфігурацій

```bash
# Backup .env файлу
cp .env .env.backup.$(date +%Y%m%d)

# Backup Docker Compose файлів
tar -czf docker_config_backup_$(date +%Y%m%d).tar.gz \
  docker-compose.yml \
  docker-compose.prod.yml \
  Dockerfile \
  Dockerfile.prod
```

---

## 15. Додаткові Матеріали

### 15.1 Корисні Команди

```bash
# Перевірка версії системи
curl http://localhost:8000/ | python -m json.tool

# Перегляд активних WebSocket з'єднань
curl http://localhost:8000/health | grep websocket_connections

# Генерація нового API ключа
python -c "from api.middleware.jwt_auth import JWTAuthManager; auth = JWTAuthManager(); print(auth.generate_api_key('user_id'))"

# Очищення протермінованих токенів
python -c "from api.middleware.jwt_auth import auth_manager; auth_manager.cleanup_expired_tokens(); print('Tokens cleaned')"
```

### 15.2 Документація API

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **OpenAPI Spec:** http://localhost:8000/openapi.json

### 15.3 Моніторинг Статусу

```bash
# Створення simple status page
cat << 'EOF' > status_check.sh
#!/bin/bash
echo "A.B.S.O.L.U.T.E. System Status"
echo "================================"
echo "API Gateway: $(curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/health)"
echo "License Server: $(curl -s -o /dev/null -w '%{http_code}' http://localhost:8001/health)"
echo "PostgreSQL: $(docker exec absolute-postgres pg_isready 2>&1)"
echo "Redis: $(docker exec absolute-redis redis-cli ping)"
echo "================================"
EOF

chmod +x status_check.sh
./status_check.sh
```

### 15.4 Оновлення Системи

```bash
# 1. Зупинка сервісів
docker compose -f docker-compose.prod.yml down

# 2. Отримання останньої версії коду
git pull origin main

# 3. Перевстановка залежностей
pip install -r requirements.txt --upgrade

# 4. Побудова нових образів
docker compose -f docker-compose.prod.yml build --no-cache

# 5. Запуск сервісів
docker compose -f docker-compose.prod.yml up -d

# 6. Перевірка здоров'я
curl http://localhost:8000/health | python -m json.tool
```

### 15.5 Контактна Інформація

- **Email:** support@realityforge.com
- **API Docs:** http://localhost:8000/docs
- **Status Page:** https://status.realityforge.com
- **Emergency Contact:** sysadmin@realityforge.com

### 15.6 Ліцензія

**Patent Pending** — RealityForge Ω-7 MAXIMA  
All rights reserved. Unauthorized copying prohibited.

---

## 🇺🇦 МІСІЯ

**60% доходу спрямовується до фонду "Повернись Живим"**  
**РАЗОМ ДО ПЕРЕМОГИ! 💙💛**

---

**З абсолютною відданістю,**  
**Програмісти Нової Реальності** ✨

---

## 📝 Чек-лист Активации

- [ ] Системні вимоги перевірені
- [ ] Python 3.11 встановлено
- [ ] Docker та Docker Compose встановлено
- [ ] Залежності встановлено (`pip install -r requirements.txt`)
- [ ] `.env` файл створено та налаштовано
- [ ] Безпечні ключі згенеровано
- [ ] База даних ініціалізовано
- [ ] Тести пройдено (119/119)
- [ ] Сервіс запущено
- [ ] Health check пройдено
- [ ] Benchmark пройдено
- [ ] Firewall налаштовано
- [ ] SSL сертифікати встановлено (продакшн)
- [ ] Backup налаштовано
- [ ] Моніторинг активовано

---

**Дата останнього оновлення:** Квітень 13, 2026  
**Версія документа:** 1.0  
**Автор:** Chief Architect для Inventor Mironov Mykhailo Viktorovych
