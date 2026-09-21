# DEPLOYMENT_GUIDE.md — Встановлення та розгортання на сервері

Повний мануал для production-розгортання медичної/фарма-платформи
A.B.S.O.L.U.T.E. Кожна команда й кожне число нижче звірені з реальними
файлами репозиторію (`docker-compose.prod.yml`, `Dockerfile.prod`,
`.env.example`, `docker-entrypoint.sh`) станом на 21.09.2026, не
переписані зі старих архівних інструкцій (`docs/06-archive/` містить
кілька застарілих версій — не використовуйте їх).

**Старі скрипти в корені репозиторію** (`deploy.sh`, `deploy_int05.*`,
`deploy_license_server.*`, `install.cmd` тощо) — застарілі з різних
етапів 3-річної історії проєкту, деякі посилаються на неіснуючі вже
облікові дані. Цей документ — єдине актуальне джерело для production-
розгортання.

---

## 1. Архітектура того, що розгортається

| Сервіс | Що робить | Порт (лише localhost, крім nginx) |
|---|---|---|
| `api-gateway` | Основний FastAPI-бекенд (медицина/фарма ендпоінти) | 8000 |
| `license-server` | Валідація ліцензій, окремий FastAPI-застосунок | 8001 |
| `postgres` | PostgreSQL 15 — дві бази: `absolute_licenses`, `absolute_production` | 5432 |
| `redis` | Кеш, rate-limit, JWT-відкликання, CSRF-токени | 6379 |
| `web` | `medicine-portal` — публічний Next.js клієнтський портал | немає (лише через nginx) |
| `holomisha` | O(√N) формальна верифікація, внутрішній сервіс | немає зовнішнього доступу |
| `nginx` | Reverse proxy + SSL-термінація | 80, 443 |
| `prometheus`/`grafana`/`alertmanager` | Моніторинг (опційний профіль) | 9090/3001/9093 |

Усі сервіси, крім `nginx`, слухають лише на `127.0.0.1` — зовнішній
доступ можливий тільки через nginx (`docker-compose.prod.yml`).

## 2. Вимоги до сервера

Реальні ліміти ресурсів з `docker-compose.prod.yml` (`deploy.resources.limits`):

| Сервіс | CPU (ліміт) | RAM (ліміт) |
|---|---:|---:|
| api-gateway | 4 | 8 GB |
| license-server | 2 | 4 GB |
| postgres | 2 | 4 GB |
| redis | 1 | 2 GB |
| web | 1 | 1 GB |
| holomisha | 2 | 1 GB |

**Мінімум для реального запуску (без монторингу):** 8 ядер, 16 GB RAM,
50 GB SSD (Docker-образи + логи + Postgres-дані). Це стелі лімітів, не
типове споживання — `api-gateway` реально споживає значно менше при
малому навантаженні (ядро A.B.S.O.L.U.T.E. саме по собі працює на
звичайному ноутбуці без GPU — `docs/ARCHITECTURE.md`), ліміти лише
запобігають одному сервісу з'їсти всю пам'ять хоста.

**ОС:** Linux (Ubuntu 22.04/24.04 LTS рекомендовано) — образи побудовані
на `python:3.11-slim-bookworm`/`node:20-alpine`, лінуксові. Windows-хост
із Docker Desktop підходить лише для розробки, не для production
(`docs/ENVIRONMENT.md` — pyscf/openfermion взагалі не мають Windows-
збірки, працюють тільки в Linux-контейнері).

## 3. Встановлення передумов на сервері

```bash
# Docker Engine + Docker Compose plugin (офіційний скрипт)
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# перелогінитись або: newgrp docker

# Перевірка
docker --version
docker compose version   # має бути v2.x (плагін, не окремий docker-compose)

# Git
sudo apt-get update && sudo apt-get install -y git
```

## 4. Клонування репозиторію

```bash
git clone https://github.com/Gnomir/ABSOLUTE.git absolute
cd absolute
```

(Приватний репозиторій — потрібен SSH-ключ або токен доступу,
налаштований заздалегідь на сервері.)

## 5. Налаштування `.env`

```bash
cp .env.example .env
```

### 5.1. Обов'язкові секрети — згенерувати, не лишати порожніми

Застосунок **відмовляється стартувати** з дефолтними/порожніми
значеннями цих змінних (`config/validate_env.py`, strict mode при
`ABSOLUTE_ENV=production`):

```bash
python3 -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_hex(64))"
python3 -c "import secrets; print('LICENSE_SECRET_KEY=' + secrets.token_hex(32))"
python3 -c "import secrets; print('CREDENTIAL_ENCRYPTION_KEY=' + secrets.token_hex(32))"
python3 -c "import secrets; print('CSRF_SECRET_KEY=' + secrets.token_hex(32))"
python3 -c "import secrets; print('REDIS_PASSWORD=' + secrets.token_hex(32))"
python3 -c "import secrets, string; print('DB_PASSWORD=' + ''.join(secrets.choice(string.ascii_letters+string.digits+'!@#\$%^&*') for _ in range(24)))"
python3 -c "import secrets; print('CACHE_ISOLATION_SECRET=' + secrets.token_hex(32))"
python3 -c "import secrets; print('CACHE_SIGNING_SECRET=' + secrets.token_hex(32))"
python3 -c "import secrets; print('INTER_SERVICE_SECRET=' + secrets.token_hex(64))"
```

Вставте кожен результат у відповідний рядок `.env`. **Або** скористайтесь
готовим скриптом (перевіряє, чи ви на `ABSOLUTE_ENV=production`, і
вимагає `--force` для ротації, оскільки зміна `JWT_SECRET_KEY` миттєво
розлогінить усіх користувачів):

```bash
python3 scripts/rotate_secrets.py --dry-run   # спершу перегляньте, що буде записано
python3 scripts/rotate_secrets.py             # реально запише .env
```

### 5.2. Інші обов'язкові значення

```bash
ALLOWED_ORIGINS=https://ваш-домен.com
NEXT_PUBLIC_API_URL=https://ваш-домен.com
LICENSE_KEY=<реальний, не тестовий ліцензійний ключ>   # інакше Lab Assistant
                                                          # мовчки використає UNLIMITED-TEST-KEY-DEV
ANTHROPIC_API_KEY=<з https://console.anthropic.com/>    # для Lab Assistant / Admin Assistant
```

### 5.3. Блокчейн (Polygon) — потрібен для валідації ліцензій

Без цих трьох змінних **усі quantum API-виклики повертають 403**
(коментар прямо в `docker-compose.prod.yml`):

```bash
POLYGON_RPC_URL=https://polygon-mainnet.g.alchemy.com/v2/ВАШ_КЛЮЧ
POLYGON_PRIVATE_KEY=<гаманець, що задеплоїв контракт, hex без 0x>
LICENSE_REGISTRY_CONTRACT=0x...
```

`RECEIPT_REGISTRY_CONTRACT` — окремий, опційний контракт (blockchain
reproducibility-анкоринг); без нього лише 2 ендпоінти повертають 503,
решта платформи не зачеплена.

### 5.4. Опційно (моніторинг)

```bash
GRAFANA_PASSWORD=<якщо плануєте --profile monitoring>
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALERT_CHAT_ID=
```

## 6. Домен і SSL

**Партнерське рішення, ще не прийняте на момент написання цього
документа** (`audit/findings/K.md` K-362) — домен для медичної
платформи ще не куплено. Без нього продакшн-HTTPS не підняти. Коли
домен буде:

1. **DNS:** A-запис домену → публічний IP сервера.
2. **`nginx/nginx.conf`:** замінити `server_name holomisha.com
   www.holomisha.com` (рядки ~76, ~91 — це незамінений плейсхолдер
   чужого бренду, не свідомий вибір) на реальний домен, у 2 місцях.
3. **Сертифікат (Let's Encrypt, безкоштовно):**

```bash
# Спершу підняти nginx БЕЗ SSL-профілю для проходження HTTP-01 challenge,
# або отримати сертифікат standalone-режимом certbot до першого запуску
# nginx-контейнера:
sudo apt-get install -y certbot
sudo certbot certonly --standalone -d ваш-домен.com -d www.ваш-домен.com

# Скопіювати сертифікати туди, де їх очікує nginx.conf:
sudo mkdir -p ./nginx/certs
sudo cp /etc/letsencrypt/live/ваш-домен.com/fullchain.pem ./nginx/certs/
sudo cp /etc/letsencrypt/live/ваш-домен.com/privkey.pem ./nginx/certs/
```

4. **Автопоновлення** (Let's Encrypt сертифікати живуть 90 днів):

```bash
# Cron-завдання (root):
0 3 * * * certbot renew --quiet && docker compose -f /path/to/absolute/docker-compose.prod.yml restart nginx
```

## 7. Перший запуск

```bash
# Основний стек (без моніторингу, без nginx/SSL — для первинної перевірки):
docker compose -f docker-compose.prod.yml up -d postgres redis license-server holomisha api-gateway web

# Перевірити, що всі здорові:
docker compose -f docker-compose.prod.yml ps
```

**Що відбувається автоматично при старті `api-gateway`**
(`docker-entrypoint.sh`, K-305):
1. Засіює SQLite dev-fallback бази з образу, якщо є (нема ефекту в
   продакшні — Postgres обов'язковий).
2. Застосовує Alembic-міграції (`alembic upgrade head`) з повтором до
   30 разів по 2с, якщо Postgres ще не приймає з'єднань. **Не потрібно
   вручну запускати міграції** — якщо контейнер `Up (healthy)`, схема
   БД уже актуальна.

Коли обидві бази/міграції підтверджено (крок 8 нижче), додайте nginx:

```bash
docker compose -f docker-compose.prod.yml --profile ssl up -d nginx
```

## 8. Перевірка готовності

```bash
python3 scripts/check_production_ready.py --host http://localhost:8000
```

Перевіряє: змінні середовища, `/health`, реальний connect до Postgres/
Redis, базові ендпоінти. Якщо є падіння — скрипт друкує, що саме не
готове, до фактичного відкриття домену клієнтам.

Ручна перевірка через реальний домен (після кроку 6-7):

```bash
curl -I https://ваш-домен.com                    # 200
curl -I http://ваш-домен.com                     # 301 → https
curl https://ваш-домен.com/health                # API живий
curl https://ваш-домен.com/api/v1/pharma-chem/validate/badge   # публічний, без авторизації
```

## 9. Моніторинг (опційно)

```bash
docker compose -f docker-compose.prod.yml --profile monitoring up -d prometheus alertmanager grafana
```

Grafana — `http://127.0.0.1:3001` (лише localhost, доступ через SSH-
тунель: `ssh -L 3001:localhost:3001 user@сервер`). Alertmanager
надсилає в Telegram, якщо `TELEGRAM_BOT_TOKEN`/`TELEGRAM_ALERT_CHAT_ID`
задані.

## 10. Оновлення (redeploy)

```bash
git pull origin master
docker compose -f docker-compose.prod.yml build api-gateway web license-server holomisha
docker compose -f docker-compose.prod.yml up -d
```

Міграції застосуються автоматично при перезапуску `api-gateway`
(той самий `docker-entrypoint.sh`). Даунтайм — час перебудови образу
+ health-check `start_period` (10-20с залежно від сервісу).

## 11. Резервне копіювання

Реальні назви бази/користувача з `docker-compose.prod.yml`:

```bash
# Повний дамп обох баз (ліцензії + основна):
docker exec absolute-postgres pg_dump -U absolute_user absolute_licenses > backup_licenses_$(date +%Y%m%d).sql
docker exec absolute-postgres pg_dump -U absolute_user absolute_production > backup_production_$(date +%Y%m%d).sql

# Відновлення:
cat backup_production_20260921.sql | docker exec -i absolute-postgres psql -U absolute_user absolute_production
```

Старі скрипти в корені (`backup-docker.ps1`, `backup_system.py`)
використовують інше ім'я користувача (`absolute`, не `absolute_user`)
— застарілі, не сумісні з поточним `docker-compose.prod.yml`, не
використовувати без виправлення.

## 12. Типові проблеми (реально знайдені цієї сесії)

| Симптом | Причина | Фікс |
|---|---|---|
| `api-gateway` крашиться при старті, "database does not exist" | `POSTGRES_MULTIPLE_DATABASES` не підтримується нативно образом `postgres:15-alpine` | Виправлено K-369 (`license_server/00_init_multiple_databases.sh`) — переконайтесь, що використовуєте версію репозиторію після цього коміту |
| Кожен воркер зависає на першому запиті, SIGKILL по таймауту | `gunicorn --preload` + WASM-двигун несумісні після fork() (post-fork deadlock) | Вже виправлено в `Dockerfile.prod` (прапорець прибрано) — якщо бачите це, перевірте, чи не використовуєте застарілий образ |
| Усі quantum/pharma API-виклики повертають 403 | `POLYGON_RPC_URL`/`POLYGON_PRIVATE_KEY`/`LICENSE_REGISTRY_CONTRACT` не задані | Заповнити секцію 5.3 |
| `/` (лендінг/кабінет) повертає 502 через nginx | Сервіс `web` не запущено (`docker compose ... up -d` без нього) | Переконатись, що `web` у списку сервісів кроку 7 |
| Домен у SSL-сертифікаті не збігається з реальним | `nginx/nginx.conf`'s `server_name` — незамінений плейсхолдер `holomisha.com` | Виправити вручну, крок 6.2 (K-362, ще не автоматизовано) |

---

**Пов'язані документи:** `docs/ENVIRONMENT.md` (змінні середовища,
локальна розробка), `docs/ARCHITECTURE.md` (структура застосунку),
`docs/AUTH_LIMITATIONS.md` (що ще не задеплоєно — SSL-сертифікати,
blockchain-верифікація ліцензій), `audit/findings/K.md` (K-305, K-362,
K-369 — джерела фактів цього документа).
