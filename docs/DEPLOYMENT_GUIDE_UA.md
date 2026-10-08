# Гайд розгортання A.B.S.O.L.U.T.E. на продакшн-сервер

**Статус:** перший зведений покроковий посібник (раніше команди були розкидані по `ENVIRONMENT.md`/`AUTH_LIMITATIONS.md`). Усі версії/сервіси нижче — з реальних `docker-compose.prod.yml`/`Dockerfile.prod`, не з пам'яті. Повний аудит-контекст: `docs/reports/LOAD_TEST_AND_AUDIT_2026-10-04_UA.md`.

---

## 1. Залежності сервера

**Головне: сервер потребує лише Docker.** Python/Node/Rust-компіляція відбувається ВСЕРЕДИНІ багатоетапної Docker-збірки (`Dockerfile.prod`, stage `rust-builder` сам встановлює `rustup`) — не потрібно встановлювати жодний з них на хості.

| Залежність | Версія | Де підтверджено |
|---|---|---|
| Docker Engine | 24+ | `docker-compose.prod.yml` синтаксис v2 |
| Docker Compose | v2 (plugin, не standalone `docker-compose`) | — |
| ОС хоста | Linux (x86_64) рекомендовано | `Dockerfile.prod`'s `python:3.11-slim-bookworm` базовий образ |

**Всередині контейнерів (вже зафіксовано в образах, нічого встановлювати вручну):**

| Компонент | Версія | Джерело |
|---|---|---|
| Python | 3.11 (`-slim-bookworm`) | `Dockerfile.prod` |
| Node.js | 20 (`-alpine`) | `medicine-portal/Dockerfile` |
| PostgreSQL | 15 (`-alpine`) | `docker-compose.prod.yml` |
| Redis | 7 (`-alpine`) | `docker-compose.prod.yml` |
| nginx | 1.27 (`-alpine`) | `docker-compose.prod.yml` |
| Rust | stable, `target-cpu=x86-64-v3` (AVX2+FMA, портативно з 2013р.) | `core/native_extension/.cargo/config.toml`, компілюється в `rust-builder` stage |

---

## 2. Порядок встановлення (з нуля)

```bash
# 1. Системні пакети на хості (Debian/Ubuntu приклад)
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # перелогінитись після цього

# 2. Клонувати репозиторій
git clone <repo-url> absolute && cd absolute

# 3. Production-секрети — ВЖЕ згенеровано локально (04.10.2026, K-461) з
#    placeholder-доменом. Перенести на сервер і замінити домен:
scp .env.production user@server:/path/to/absolute/.env
#    На сервері відкрити .env і замінити:
#    ALLOWED_ORIGINS=https://REPLACE-WITH-YOUR-DOMAIN.com
#    на реальний домен. Якщо потрібні НОВІ секрети (а не перенесені) —
#    на самому сервері:
python scripts/rotate_secrets.py --env-path .env --allowed-origins "https://ваш-домен.com"

# 4. Перевірити конфігурацію compose-файлу (без підняття)
docker compose -f docker-compose.prod.yml config

# 5. Alembic-міграції (перший запуск БД)
docker compose -f docker-compose.prod.yml run --rm api-gateway alembic upgrade head

# 6. Базові сервіси
docker compose -f docker-compose.prod.yml up -d postgres redis
docker compose -f docker-compose.prod.yml up -d api-gateway web holomisha

# 7. Моніторинг (рекомендовано з дня 1 — 14 готових alert-правил)
docker compose -f docker-compose.prod.yml --profile monitoring up -d

# 8. SSL — ЛИШЕ коли реальний домен уже вказує на сервер (DNS A-запис):
sudo certbot certonly --standalone -d ваш-домен.com
#    покласти сертифікат туди, куди очікує nginx.conf, потім:
docker compose -f docker-compose.prod.yml --profile ssl up -d

# 9. Фінальний gate перед оголошенням "готово"
python scripts/check_production_ready.py
```

---

## 3. Серверні програми (сервіси) — з реального `docker-compose.prod.yml`

| Сервіс | Профіль | Призначення |
|---|---|---|
| `postgres` | завжди | Основна БД (15-alpine) |
| `redis` | завжди | Кеш, rate-limit, CSRF-nonce, Celery-подібні задачі |
| `api-gateway` | завжди | Головний FastAPI backend |
| `web` | завжди | `medicine-portal` — публічний фронтенд |
| `holomisha` | завжди (внутрішній) | O(√N) верифікаційний двигун (INT-05) |
| `prometheus` | `--profile monitoring` | Метрики, 14 alert-правил |
| `alertmanager` | `--profile monitoring` | Telegram-сповіщення |
| `grafana` | `--profile monitoring` | 12-панельний dashboard |
| `nginx` | `--profile ssl` | SSL-термінація, реверс-проксі (лише після реального домену) |

**НЕ в prod-compose** (перевірено `grep`): `web-platform` — лише dev-сервіс.

**Видалено з prod-compose (K-463, 04.10.2026):** `license-server` — не
отримував живого трафіку (не викликався з `api-gateway`, не проксювався
nginx), функціонал повністю дублюється вже живими `/license/*`/`/billing/*`
маршрутами цього ж `api-gateway`. Видалено сам сервіс-блок;
`license_server/`'s `00_init_multiple_databases.sh`/`init_db.sql`
лишились на диску — їх реально використовує `postgres`-сервіс для
створення `absolute_production`.

---

## 4. Рекомендації з підтримки

### Ротація секретів (90 днів)
```bash
python scripts/rotate_secrets.py --env-path .env --force
```
⚠️ Ротація `JWT_SECRET_KEY` одразу розлогінить усіх користувачів — робити в технічне вікно.

### Backup (вже готовий скрипт, лише активувати cron)
`scripts/backup.sh` вже реалізує: pg_dump (2 БД) + SQLite + Redis BGSAVE, перевірку цілісності gzip, 30-денну ретенцію, опційний S3. Активація:
```bash
# Cron, щодня о 03:00:
echo "0 3 * * * /app/scripts/backup.sh >> /var/log/absolute-backup.log 2>&1" | crontab -
```

### Моніторинг
- Grafana dashboard: `monitoring/grafana/dashboards/absolute_overview.json` (вже provisioned).
- Alert-правила: `monitoring/alert_rules.yml` (14 правил, 4 групи).
- **Runbook'и (RB-001..RB-009):** `docs/02-reference-guides/admin-guides/INCIDENT_RUNBOOKS.md` — API Gateway Down, High Error Rate, WASM Degradation, License Server Down, Redis Down, Auth Brute Force, RLS Violations, JWT Secret Leak, DB Connection Exhaustion.

### Docker-обслуговування
`docs/ENVIRONMENT.md`'s секція "Docker Maintenance" — `docker system df`, `docker builder prune`, VHDX-компактування (Windows-хост). На Linux-сервері VHDX не стосується, решта команд ідентичні.

### Перед КОЖНИМ релізом
1. `python scripts/check_production_ready.py` — має бути "✓ ALL CHECKS PASSED".
2. Повний `pytest tests/unit/` — порівняти з базовою лінією (10741 passed, 04.10.2026).
3. Легкий smoke-навантаження (`locust ... -u 10 -t 30s`) — підтвердити живий API.

---

## 5. Відомі ризики (реальні, не гіпотетичні — з `docs/reports/LOAD_TEST_AND_AUDIT_2026-10-04_UA.md`)

1. **Rate-limiter subnet-агрегація не розрізняє tier.** Весь трафік з одного IP/CDN-edge рахується разом — реальний ризик для користувачів за спільним NAT/корпоративним проксі чи для власного масового тестування. Підтверджено Redis-доказом (30-хвилинний lockout від власного легкого навантажувального тесту).
2. ~~`license_server` без CSRF/security-headers middleware.~~ **ВИРІШЕНО (K-463, 04.10.2026):** сервіс-блок повністю видалено з `docker-compose.prod.yml` — функціонал дублювався живими `/license/*`/`/billing/*` маршрутами `api-gateway`, які вже мають цю middleware. `license_server/`'s `00_init_multiple_databases.sh`/`init_db.sql` лишились (використовує `postgres`-сервіс), сам Python-сервіс — ні.
3. **`/api/v1/auth/login` під екстремальним навантаженням (150+ одночасних запитів з одного IP) показав хвіст із повних 30-секундних timeout'ів** (>p99) — потребує окремого профілювання пулу з'єднань (pgbouncer-ліміти, bcrypt CPU-навантаження) перед гарантуванням поведінки під реальним піковим трафіком.
4. **142 застарілих юніт-тести** (детальний список — audit-звіт §1) — API-дрейф, не регресії, але знижують сигнал тестового набору. Рекомендовано окремий прохід на видалення/оновлення, не терміново для деплою.
