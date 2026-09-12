# AQOE — Серверна Інфраструктура: Повна Дорожня Мапа

**Документ:** SERVER_INFRASTRUCTURE_ROADMAP.md  
**Роль:** Технічний Директор та провідний Системний Архітектор  
**Дата:** 15 травня 2026  
**Версія:** 1.0 | **Статус:** АКТИВНИЙ  
**Автор системи:** Міронов Михайло Вікторович

---

## ЗМІСТ

1. [Технічні вимоги системи](#1-технічні-вимоги-системи)
2. [Фаза 0 — Пілот (зараз, €0–25/міс)](#2-фаза-0--пілот)
3. [Фаза 1 — Перші клієнти (€50–100/міс)](#3-фаза-1--перші-клієнти)
4. [Фаза 2 — Масштаб 20–100 клієнтів (€200–500/міс)](#4-фаза-2--масштаб)
5. [Фаза 3 — Enterprise 100+ клієнтів (€1500+/міс)](#5-фаза-3--enterprise)
6. [Фаза 4 — Sovereign/Defense (on-premise)](#6-фаза-4--sovereigndefense)
7. [Архітектура контейнерів](#7-архітектура-контейнерів)
8. [База даних](#8-база-даних)
9. [Безпека та постквантова криптографія](#9-безпека-та-постквантова-криптографія)
10. [Моніторинг та спостережуваність](#10-моніторинг-та-спостережуваність)
11. [Резервне копіювання та відновлення](#11-резервне-копіювання-та-відновлення)
12. [CDN та захист від DDoS](#12-cdn-та-захист-від-ddos)
13. [SLA по тарифах](#13-sla-по-тарифах)
14. [Фінансова зведена таблиця](#14-фінансова-зведена-таблиця)

---

## 1. ТЕХНІЧНІ ВИМОГИ СИСТЕМИ

### 1.1 Поточні характеристики (підтверджено емпірично)

| Параметр | Значення | Підтверджено |
|---------|---------|-------------|
| **Rust Native throughput** | 363.6M ops/sec peak / 197.8M avg | ✅ benchmark 2026-05-10 |
| **WASM SIMD128 throughput** | 14.6M ops/sec peak / 7.8M avg | ✅ benchmark 2026-05-10 |
| **Кубіти (max)** | u64::MAX = 18.4 × 10¹⁸ | ✅ математично |
| **Поточна RAM** | 7 GB (2-ядерний @ 2.4 GHz) | ✅ production |
| **Latency** | 0.028–0.051 ms/виклик (Rust) | ✅ виміряно |
| **API маршрути** | 259 (FastAPI) | ✅ |
| **Docker контейнери** | 6 (production) | ✅ |
| **Тести** | 2,766+ unit пройшли | ✅ |

### 1.2 Критичний факт про масштабування

**AQOE є O(1) — це змінює всі правила інфраструктури.**

Традиційні системи: більше клієнтів → більше CPU → дорожче.  
AQOE: більше клієнтів → більше I/O (мережа + БД) → CPU залишається майже незмінним.

```
Традиційна система:  100 клієнтів = 100× CPU
AQOE:               100 клієнтів = 100× мережа + БД, але ≈ 1× CPU час на запит
```

**Висновок:** Наш вузьке місце — не обчислення, а база даних і мережа. Сервер на 4 ядрах впорається з набагато більшим навантаженням, ніж традиційна система.

### 1.3 Мінімальні вимоги до сервера (production-ready)

| Компонент | Мінімум | Рекомендовано | Enterprise |
|-----------|--------|--------------|-----------|
| **CPU** | 2 cores @ 2.4 GHz | 8 cores @ 3.0+ GHz | 16 cores |
| **RAM** | 8 GB | 16 GB | 64 GB |
| **SSD** | 80 GB NVMe | 300 GB NVMe | 1 TB NVMe ×2 |
| **Мережа** | 100 Mbps | 1 Gbps | 10 Gbps |
| **AVX2** | Обов'язково | AVX-512 | AVX-512 |

**Чому AVX2 обов'язково:** Rust Native engine використовує AVX2 VFMADD256 для паралельних Horner polynomial обчислень. Без AVX2 — падіння продуктивності у 3–4×.

---

## 2. ФАЗА 0 — ПІЛОТ

**Мета:** Запустити платформу, отримати перших клієнтів (НАН/КПІ).  
**Термін:** Зараз → перший платний клієнт.  
**Бюджет:** €0 (існуючий ноутбук) або €15–25/місяць (VPS).

### 2.1 Варіант A — Власний ноутбук (€0)

Поточний стан вже готовий. Ноутбук = повноцінний сервер для пілоту.

```
Що зробити:
1. Статична IP або DynDNS (noip.com — безкоштовно)
2. Router port forwarding: 80 → 8000, 443 → 8000
3. Cloudflare як reverse proxy (безкоштовно, приховує IP, SSL)
4. Домен: реєстрація .com/.io — €10–15/рік
```

**Обмеження:** Немає резервування. Якщо ноутбук вимкнути — сервіс недоступний. Для пілоту — прийнятно.

### 2.2 Варіант B — Мінімальний VPS (рекомендовано, €14/міс)

**Провайдер: Hetzner Cloud (Нюрнберг, Німеччина)**  
Обрати: **CPX31** — 4 vCPU (AMD EPYC, AVX2 ✅), 8 GB RAM, 160 GB NVMe SSD.

```
Характеристики CPX31:
- CPU: 4 vCPU AMD EPYC (Zen 3/4) — AVX2 підтримка ✅
- RAM: 8 GB DDR4
- SSD: 160 GB NVMe
- Network: 1 Gbps (20 TB трафік/місяць)
- Ціна: €8.73/місяць (Нюрнберг)
- GDPR: ✅ (Hetzner — Німеччина)
- SLA: 99.9%
```

**Чому Hetzner:**
1. Найкраще співвідношення ціна/продуктивність у Європі
2. Знаходиться в ЄС (GDPR, EU AI Act compliance)
3. Резервні знімки (snapshots) за €0.01/GB/місяць
4. Private networking між серверами безкоштовно
5. ISO 27001 сертифікований дата-центр

**Налаштування для Фази 0:**

```bash
# Один сервер, всі сервіси через docker-compose.prod.yml
# Поточна конфігурація вже готова!

Контейнери (6 штук):
├── absolute-nginx      # SSL termination, reverse proxy
├── absolute-api        # FastAPI, 4 Gunicorn workers + WASM preload
├── absolute-holomisha  # holomisha Ψ, internal only
├── absolute-web        # Next.js, 29 панелей адміну
├── absolute-postgres   # PostgreSQL 16
├── absolute-redis      # Redis 7.2 + AOF persistence
└── absolute-pgbouncer  # Connection pooling

Порти назовні (через nginx):
80  → redirect to 443
443 → absolute-nginx (SSL) → api:8000 / web:3000
```

**Кроки розгортання:**

```bash
# 1. Підключитись до сервера
ssh root@<hetzner-ip>

# 2. Встановити Docker
curl -fsSL https://get.docker.com | sh
usermod -aG docker ubuntu

# 3. Клонувати проєкт (через rsync або архів, без GitHub)
rsync -avz --exclude='.venv' --exclude='__pycache__' \
  D:/A.B.S.O.L.U.T.E/ user@<server>:/opt/absolute/

# 4. Налаштувати .env (production secrets)
python scripts/rotate_secrets.py > .env.production

# 5. Запустити
docker compose -f docker-compose.prod.yml up -d

# 6. SSL через Certbot (Let's Encrypt, безкоштовно)
docker run --rm -v /opt/absolute/nginx/certs:/etc/letsencrypt \
  certbot/certbot certonly --standalone -d yourdomain.com
```

**Вартість Фази 0:**
| Стаття | Ціна |
|--------|------|
| Hetzner CPX31 | €8.73/міс |
| Домен (.io або .com) | €1/міс (~€12/рік) |
| Cloudflare (DDoS + CDN) | €0 (free tier) |
| SSL (Let's Encrypt) | €0 |
| **РАЗОМ** | **€10–15/міс** |

---

## 3. ФАЗА 1 — ПЕРШІ КЛІЄНТИ

**Мета:** 3–20 активних клієнтів, перший дохід.  
**Тригер:** Перший платний клієнт (Publication Pack €49 або Lab-Trial→Research $299).  
**Бюджет:** €50–150/місяць.

### 3.1 Апгрейд сервера

```
Hetzner CPX41:
- CPU: 8 vCPU AMD EPYC (Zen 3/4) — AVX2 + AVX-512 ✅
- RAM: 16 GB DDR4
- SSD: 240 GB NVMe
- Network: 1 Gbps
- Ціна: €17.46/місяць
```

**Розрахунок місткості при O(1):**
- 1 запит = 0.051 ms (Rust Native)
- 1 секунда = ~20,000 запитів на 1 ядро
- 8 ядер = ~160,000 запитів/секунду
- 1 день = ~13.8 мільярдів операцій
- **Для 20 клієнтів по 100K запитів/день** = 2M запитів/день — легко справляється

### 3.2 Додати резервне копіювання

```bash
# Hetzner Backup (20% від ціни сервера = ~€3.5/міс)
# Автоматичні щоденні знімки, зберігаються 7 днів

# Або: Hetzner Object Storage (S3-сумісний)
# €3.83/міс за 1TB — для pg_dump архівів
```

### 3.3 Email для транзакційних повідомлень

```
Resend.com: 3,000 листів/місяць безкоштовно
Або Mailgun: 1,000 листів/місяць безкоштовно
Потрібно для: welcome, purchase confirmation, low-balance warning
```

### 3.4 Uptime моніторинг (зовнішній)

```
UptimeRobot: 50 моніторів, перевірка кожні 5 хв — БЕЗКОШТОВНО
Алерти: Telegram (вже є в alertmanager.yml) або Email
URL: https://uptimerobot.com
```

---

## 4. ФАЗА 2 — МАСШТАБ

**Мета:** 20–100 клієнтів, стабільний дохід $10K+/міс.  
**Тригер:** Revenue > $3,000/місяць або >20 активних клієнтів.  
**Бюджет:** €200–500/місяць.

### 4.1 Архітектура: два сервери

```
┌─────────────────────────────────────────────────────┐
│  Cloudflare (DDoS + CDN + WAF)                      │
└──────────────────┬──────────────────────────────────┘
                   │ HTTPS
          ┌────────▼────────┐
          │  Load Balancer  │  Hetzner Load Balancer
          │  (nginx/HAProxy)│  €5.83/міс
          └───┬─────────┬───┘
              │         │
    ┌─────────▼──┐  ┌───▼─────────┐
    │  App #1    │  │  App #2     │  2× Hetzner CPX41
    │  API +     │  │  API +      │  €17.46/міс кожен
    │  holomisha │  │  holomisha  │  = €35/міс
    │  web       │  │  web        │
    └─────────┬──┘  └──┬──────────┘
              │         │
    ┌─────────▼─────────▼──────────┐
    │     Database Server          │  Hetzner CPX31
    │  PostgreSQL (primary)        │  €8.73/міс
    │  Redis (primary)             │
    │  pgBouncer                   │
    └──────────────────────────────┘
```

### 4.2 PostgreSQL Primary-Standby Replication

```yaml
# Для 99.95% SLA потрібен standby сервер
# Hetzner CPX21 (2 vCPU, 4GB) = €3.92/міс як standby

postgresql.conf (primary):
  wal_level = replica
  max_wal_senders = 3
  hot_standby = on

# Автоматичне failover: Patroni або repmgr
# Час переключення: 10–30 секунд
```

### 4.3 Redis Sentinel (HA для кешу)

```
3 Redis вузли (Sentinel mode):
- 1 Primary: запис + читання
- 1 Replica: читання + failover
- 1 Sentinel: моніторинг + вибори

Час failover: 10–30 секунд автоматично
```

### 4.4 Розрахунок місткості Фаза 2

```
100 клієнтів, кожен по 1M запитів/день = 100M запитів/день
100M / 86,400 секунд = 1,157 запитів/секунду пік

AQOE Rust Native: 197.8M ops/sec avg
Навантаження: 1,157 / 197,800,000 = 0.0006% CPU
Справжній вузьке місце: PostgreSQL (≈5,000 запитів/сек на CPX31)

Висновок: Фаза 2 апаратно витримає 10,000+ клієнтів по 1M запитів/день
```

---

## 5. ФАЗА 3 — ENTERPRISE

**Мета:** 100+ клієнтів, корпоративні контракти, SLA 99.99%.  
**Тригер:** Enterprise контракт ($25K+/міс) або revenue > $50K/міс.  
**Бюджет:** €1,500–3,000/місяць.

### 5.1 Dedicated сервери (Hetzner)

```
Сервер обчислень (2 штуки, active-active):
  Hetzner AX102:
  - CPU: AMD EPYC 9354P (32 cores, AVX-512 ✅✅)
  - RAM: 128 GB DDR5 ECC
  - SSD: 2× 1.92 TB NVMe (RAID-1)
  - Network: 1 Gbps (unbounded)
  - Ціна: €189/міс кожен

Розрахунковий throughput на AX102:
  32 cores × 197.8M = 6,330M ops/sec (6.3B ops/sec) !!!
  Це в 1,740× більше ніж поточний ноутбук.

База даних (HA кластер):
  Hetzner AX41-NVMe (primary + standby):
  - CPU: AMD EPYC 7502P (32 cores)
  - RAM: 64 GB DDR4 ECC
  - SSD: 2× 512 GB NVMe
  - Ціна: €49/міс кожен
```

### 5.2 Kubernetes (K8s) для оркестрації

```yaml
# Helm chart для AQOE
# Автоматичне масштабування API pods по CPU
# Horizontal Pod Autoscaler:

apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: aqoe-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: aqoe-api
  minReplicas: 2
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

### 5.3 HSM для постквантової криптографії

```
Фізичний HSM: Thales Luna Network HSM 7
- Зберігання приватних ключів Kyber-1024 / Dilithium-3
- FIPS 140-2 Level 3 сертифікований
- Ціна: ~€15,000 (one-time) або €800/міс (HSMaaS)

Для старту (до HSM): HashiCorp Vault
- Software HSM, безкоштовний self-hosted
- Transit secrets engine для шифрування
- Auto-unseal через Shamir secret sharing
- Підтримка Kyber через PQC plugin
```

---

## 6. ФАЗА 4 — SOVEREIGN/DEFENSE

**Мета:** ЗСУ, NATO CCDCOE, критична інфраструктура.  
**Модель:** On-premise обладнання у клієнта. AQOE = software-only delivery.  
**Ціна клієнту:** $25,000/міс (Enterprise tier) + hardware kit.

### 6.1 Мінімальний Sovereign Kit Hardware

```
Для клієнта (air-gapped deployment):
┌─────────────────────────────────────────────────────┐
│ 1× Mini PC (Compute Node)                          │
│   - Intel NUC 13 Pro або аналог                    │
│   - CPU: i7-1360P (12 cores, AVX-512 ✅)           │
│   - RAM: 32 GB DDR5                                 │
│   - SSD: 1 TB NVMe                                  │
│   - Ціна: ~$700                                     │
├─────────────────────────────────────────────────────┤
│ 1× Raspberry Pi 5 (Edge AQPU Node)                 │
│   - 4 GB RAM, 64 GB microSD                         │
│   - RP2040 co-processor для AQPU ISA               │
│   - Ціна: ~$100                                     │
├─────────────────────────────────────────────────────┤
│ AQPU Chip Array (STM32H7/nRF52840/RP2040)          │
│   - 10× AQPU nodes                                  │
│   - SPI Ring topology (air-gap)                     │
│   - PUF-броня, Kyber-1024                          │
│   - Ціна: $5/чіп × 10 = $50                        │
├─────────────────────────────────────────────────────┤
│ РАЗОМ hardware kit: ~$850                           │
│ Наша маржа на hardware: $1,149 (Sovereign Kit SKU) │
└─────────────────────────────────────────────────────┘
```

### 6.2 Deployment для Air-Gap

```bash
# Клієнт отримує:
# 1. USB флешку з Docker образами (tar.gz)
# 2. docker-compose.sovereign.yml
# 3. Offline license key (PUF-bound)
# 4. Encrypted .env (розшифровується PUF fingerprint)

# Розгортання без інтернету:
docker load < aqoe-api.tar.gz
docker load < aqoe-holomisha.tar.gz
docker load < aqoe-postgres.tar.gz
docker load < aqoe-redis.tar.gz
docker compose -f docker-compose.sovereign.yml up -d
```

---

## 7. АРХІТЕКТУРА КОНТЕЙНЕРІВ

### 7.1 Поточні 6 контейнерів (production)

```
absolute-nginx        nginx:alpine         ~30 MB   SSL, reverse proxy
absolute-api          python:3.11-slim     ~1.2 GB  FastAPI + WASM + .pyd
absolute-holomisha    python:3.11-slim     ~800 MB  holomisha Ψ server
absolute-web          node:20-alpine       ~500 MB  Next.js 16
absolute-postgres     postgres:16-alpine   ~300 MB  + AOF + RLS
absolute-redis        redis:7-alpine       ~30 MB   + AOF persistence
absolute-pgbouncer    pgbouncer:latest     ~10 MB   connection pooling
```

### 7.2 Додаткові контейнери (Фаза 1+)

```
absolute-mcp-server   python:3.11-slim     ~200 MB  MCP tools for Claude
absolute-prometheus   prom/prometheus      ~200 MB  metrics scraping
absolute-grafana      grafana/grafana      ~300 MB  12 dashboards
absolute-alertmanager prom/alertmanager    ~50 MB   Telegram alerts
absolute-loki         grafana/loki         ~200 MB  log aggregation
absolute-certbot      certbot/certbot      ~50 MB   SSL auto-renewal
```

### 7.3 Ресурси та ліміти (docker-compose.prod.yml)

```yaml
# Рекомендовані limits для CPX31 (8GB RAM):
services:
  absolute-api:
    deploy:
      resources:
        limits:
          cpus: '3.0'
          memory: 3G
        reservations:
          memory: 1G

  absolute-postgres:
    deploy:
      resources:
        limits:
          cpus: '1.5'
          memory: 2G

  absolute-redis:
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M

  absolute-holomisha:
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 1G

  absolute-web:
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M
```

### 7.4 WASM Singleton — критична деталь

```python
# Dockerfile.prod вже має: CMD gunicorn --preload
# WASM JIT ініціалізується в master process ДО fork()
# Всі 4 workers успадковують через copy-on-write
# Економія: ~400 MB RAM (без --preload = 4× окремих ініціалізацій)
# НІКОЛИ не видаляти --preload з Dockerfile.prod!
```

---

## 8. БАЗА ДАНИХ

### 8.1 PostgreSQL 16 — налаштування production

```ini
# /etc/postgresql/16/main/postgresql.conf
# Для сервера з 16 GB RAM:

shared_buffers = 4GB                 # 25% від RAM
effective_cache_size = 12GB          # 75% від RAM
work_mem = 64MB                      # для складних запитів
maintenance_work_mem = 1GB           # для VACUUM/CREATE INDEX
max_connections = 100                # pgBouncer обмежує до реальних
wal_buffers = 64MB
checkpoint_completion_target = 0.9
random_page_cost = 1.1               # NVMe SSD
effective_io_concurrency = 200       # NVMe паралелізм
max_worker_processes = 8
max_parallel_workers = 8
max_parallel_workers_per_gather = 4

# Реплікація (Фаза 2+):
wal_level = replica
max_wal_senders = 3
wal_keep_size = 1GB
```

### 8.2 Redis 7.2 — налаштування production

```ini
# redis.conf
maxmemory 2gb
maxmemory-policy allkeys-lru        # LRU виселення при переповненні
appendonly yes                       # AOF persistence
appendfsync everysec                 # Баланс між надійністю і швидкістю
no-appendfsync-on-rewrite yes
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
save 900 1                           # RDB snapshot кожні 15 хв (1+ зміна)
save 300 10                          # або кожні 5 хв (10+ змін)
bind 127.0.0.1                       # ТІЛЬКИ localhost!
requirepass <REDIS_PASSWORD>
```

### 8.3 SQLite — повне видалення з production

```python
# api/middleware/jwt_auth.py має SQLite як dev fallback
# В production: DB_PASSWORD завжди встановлений → SQLite не використовується
# Перевірка перед деплоєм:
python scripts/check_production_ready.py  # вже є в проєкті
```

### 8.4 Схема резервування БД

```
Таблиці PostgreSQL (production):
├── users                    # автентифікація
├── licenses                 # LicenseV2 + qubits/credits
├── subscriptions            # Stripe billing
├── invoices                 # платіжна історія
├── compute_jobs             # ModuleResult
├── synergy_certificates     # INT-02 SHA-256 certs
├── benchmark_runs           # performance history
├── charity_allocations      # 60% → Come Back Alive
└── module_results           # per-module computation history
```

---

## 9. БЕЗПЕКА ТА ПОСТКВАНТОВА КРИПТОГРАФІЯ

### 9.1 Поточний рівень безпеки (вже реалізовано)

```
✅ JWT HS256 + bcrypt+SHA3-512 + Redis revocation
✅ CSRF: Redis-backed, one-time nonce, replay protection
✅ Rate limiting: composite IP+user_id sliding window
✅ License brute-force: 20 спроб/5хв → 5хв блокування
✅ RLS: PostgreSQL Row-Level Security
✅ Non-root Docker user (appuser UID 1000)
✅ Security headers: CSP, HSTS, X-Frame-Options
✅ Trusted-proxy IP extraction (RFC 1918 CIDR)
✅ HMAC-SHA256 inter-service tokens (TTL 30s)
```

### 9.2 Постквантова криптографія FIPS 203/204/205

```
FIPS 203 = ML-KEM (Kyber-1024)   — заміна RSA/ECDH для key exchange
FIPS 204 = ML-DSA (Dilithium-3)  — заміна ECDSA для підписів
FIPS 205 = SLH-DSA (SPHINCS+)    — hash-based signatures

Статус реалізації:
├── aqpu_kernel/src/lib.rs: kyber_kdf() ✅ (puf_ring_osc + PUF броня)
├── api/routes/defense.py: pqc_assessment ✅ 
├── docs/NATO_STANAG_COMPATIBILITY.md: ✅
└── Production TLS: поки TLS 1.3 (ECDHE) → потрібен upgrade

Що потрібно додати для повного FIPS 203/204/205:
1. liboqs (Open Quantum Safe) Python bindings
   pip install pyoqs  # або oqs-python
2. Замінити JWT підпис: HS256 → Dilithium-3 для enterprise tier
3. Замінити key exchange: ECDHE → Kyber-1024 для TLS (nginx + BoringSSL/OQS)
4. Зберігання ключів: HashiCorp Vault (Фаза 1) → Thales HSM (Фаза 3)
```

### 9.3 Network Security

```
Зовнішні порти (тільки через nginx):
  443/tcp  — HTTPS (API + Web)
  80/tcp   — redirect до 443

Внутрішні порти (Docker network, недоступні зовні):
  5432     — PostgreSQL
  6379     — Redis
  8000     — FastAPI
  8001     — holomisha
  3000     — Next.js

Firewall (ufw на VPS):
  ufw default deny incoming
  ufw allow 22/tcp    # SSH (змінити на нестандартний порт!)
  ufw allow 80/tcp
  ufw allow 443/tcp
  ufw enable
```

### 9.4 Secrets Management

```bash
# Фаза 0-1: .env файл (вже є rotate_secrets.py)
python scripts/rotate_secrets.py

# Фаза 2+: HashiCorp Vault
vault kv put secret/aqoe \
  JWT_SECRET_KEY=$(openssl rand -hex 64) \
  DB_PASSWORD=$(openssl rand -hex 24) \
  REDIS_PASSWORD=$(openssl rand -hex 32)

# Фаза 3+: Thales Luna HSM
# Фізичний HSM, FIPS 140-2 Level 3, незмінні ключі
```

### 9.5 holomisha 13-агентна мережа — ізоляція

```
holomisha Ψ контейнер ізольований:
- Немає прямого зовнішнього доступу
- Тільки internal Docker network: absolute-api → absolute-holomisha
- HMAC-SHA256 service token (TTL 30s, replay protection)
- X-Service-User-ID header для audit trail
- Всі 13 Digital Specnaz агентів — internal threads, не окремі процеси

Аутентифікація між сервісами (INT-03):
  api/utils/service_auth.py: generate_service_token() → HMAC-SHA256
  holomisha/server/core/service_validator.py: validate_service_token()
```

---

## 10. МОНІТОРИНГ ТА СПОСТЕРЕЖУВАНІСТЬ

### 10.1 Поточний стек (вже реалізовано)

```
Prometheus:    scrape interval 15s, 4 targets
Grafana:       12 panels (http_requests, engine_ops, license_checks, latency, p99)
Alertmanager:  14 правил у 4 групах → Telegram HTML format
Telegram:      severity emoji (🔴 critical, 🟡 warning, 🟢 resolved)
```

### 10.2 Додати Loki (log aggregation, Фаза 1)

```yaml
# docker-compose.prod.yml — додати:
absolute-loki:
  image: grafana/loki:latest
  volumes:
    - loki_data:/loki
  command: -config.file=/etc/loki/local-config.yaml

# docker-compose.prod.yml — модифікувати logging для всіх сервісів:
services:
  absolute-api:
    logging:
      driver: loki
      options:
        loki-url: "http://localhost:3100/loki/api/v1/push"
        loki-labels: "service=aqoe-api"
```

### 10.3 Ключові метрики для моніторингу

```
SLI (Service Level Indicators):
├── API latency p50/p95/p99 (ціль: p99 < 100ms)
├── Error rate (ціль: < 0.1%)
├── AQOE throughput (ціль: > 100M ops/sec)
├── holomisha certainty avg (ціль: > 0.99)
├── License validation latency (ціль: p99 < 10ms)
└── DB connection pool utilization (ціль: < 80%)

Алерти (14 правил вже в alert_rules.yml):
├── API down > 1 хв → CRITICAL → Telegram
├── Error rate > 5% → WARNING
├── WASM throughput < 1M → WARNING (деградація)
├── Disk > 85% → WARNING
├── Redis memory > 80% → WARNING
└── PostgreSQL connections > 90% → CRITICAL
```

### 10.4 Sentry (error tracking, Фаза 1)

```python
# pip install sentry-sdk
# api/gateway.py — додати:
import sentry_sdk
sentry_sdk.init(
    dsn="https://<key>@sentry.io/<project>",  # безкоштовно до 5K errors/міс
    traces_sample_rate=0.1,
    environment="production",
)
```

---

## 11. РЕЗЕРВНЕ КОПІЮВАННЯ ТА ВІДНОВЛЕННЯ

### 11.1 Стратегія 3-2-1

```
3 копії даних:
  1. Primary (PostgreSQL на VPS)
  2. Daily backup (Hetzner Object Storage)
  3. Weekly backup (локально або другий регіон)

2 різні носії:
  - NVMe SSD (primary)
  - Object Storage S3-compatible (backup)

1 offsite:
  - Hetzner Object Storage (окремий дата-центр)
```

### 11.2 Автоматичне резервування

```bash
#!/bin/bash
# /opt/absolute/scripts/backup.sh — запускати через cron: 0 2 * * *

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/opt/backups/postgres"
S3_BUCKET="s3://aqoe-backups"

# PostgreSQL dump
docker exec absolute-postgres pg_dump -U $DB_USER $DB_NAME \
  | gzip > "$BACKUP_DIR/pg_$DATE.sql.gz"

# Завантажити до Hetzner Object Storage (S3-compatible)
# aws s3 cp "$BACKUP_DIR/pg_$DATE.sql.gz" "$S3_BUCKET/"

# Видалити локальні бекапи старші 7 днів
find $BACKUP_DIR -name "*.gz" -mtime +7 -delete

echo "Backup completed: pg_$DATE.sql.gz"
```

### 11.3 RTO/RPO Targets

| Tier | RPO (max data loss) | RTO (max downtime) |
|------|--------------------|--------------------|
| Starter | 24 години | 4 години |
| Professional | 1 година | 2 години |
| Enterprise | 15 хвилин | 30 хвилин |
| Unlimited | 1 хвилина | 5 хвилин |

### 11.4 Процедура відновлення

```bash
# Відновити PostgreSQL з backup:
gunzip < pg_20260515_020000.sql.gz | \
  docker exec -i absolute-postgres psql -U $DB_USER $DB_NAME

# Відновити Redis (AOF):
docker stop absolute-redis
cp backup/appendonly.aof /opt/absolute/data/redis/
docker start absolute-redis

# Перезапустити всі сервіси:
docker compose -f docker-compose.prod.yml restart
```

---

## 12. CDN ТА ЗАХИСТ ВІД DDOS

### 12.1 Cloudflare (обов'язково з Фази 0)

```
Безкоштовний план включає:
✅ DDoS Protection (Layer 3/4/7) — практично необмежено
✅ CDN (кешування статики Next.js: JS, CSS, images)
✅ SSL/TLS (приховує реальний IP сервера!)
✅ WAF (5 правил на безкоштовному плані)
✅ Bot protection (базовий)
✅ Analytics (трафік, загрози, latency)

Налаштування:
1. Зареєструватись на cloudflare.com
2. Додати домен, змінити NS до Cloudflare
3. Встановити SSL mode: Full (strict)
4. Page Rules: кешувати /_next/static/* на 1 рік
5. Firewall Rules: блокувати non-EU IP для /api/v1/admin/*
```

### 12.2 Nginx Rate Limiting (додатковий шар)

```nginx
# /etc/nginx/conf.d/aqoe.conf
limit_req_zone $binary_remote_addr zone=api:10m rate=100r/m;
limit_req_zone $binary_remote_addr zone=auth:10m rate=10r/m;

location /api/v1/ {
    limit_req zone=api burst=200 nodelay;
    limit_req_status 429;
    proxy_pass http://absolute-api:8000;
}

location /api/v1/auth/ {
    limit_req zone=auth burst=5 nodelay;
    proxy_pass http://absolute-api:8000;
}
```

---

## 13. SLA ПО ТАРИФАХ

| Tier | Ціна | Uptime SLA | Downtime/рік | Архітектура |
|------|------|-----------|--------------|-------------|
| **Starter** $1K/міс | 99.9% | 8.76 год | 1 VPS + monitoring |
| **Professional** $5K/міс | 99.95% | 4.38 год | 2 VPS + failover DB |
| **Enterprise** $25K/міс | 99.99% | 52.6 хв | HA cluster + HSM |
| **Unlimited** $1M/міс | 99.995% | 26.3 хв | Multi-DC + bare metal |
| **Sovereign** air-gap | 99.99%* | — | On-premise клієнта |

*Sovereign SLA залежить від обладнання клієнта.

---

## 14. ФІНАНСОВА ЗВЕДЕНА ТАБЛИЦЯ

### Витрати на інфраструктуру по фазах

| Фаза | Клієнти | Інфраструктура | Витрати/міс | Виручка/міс |
|------|---------|---------------|------------|------------|
| **0 — Пілот** | 0–3 | 1× Hetzner CPX31 | €15 | €0–$150 |
| **1 — Старт** | 3–20 | 1× Hetzner CPX41 + backup | €50 | $1K–$10K |
| **2 — Ріст** | 20–100 | 2× CPX41 + DB server + LB | €200 | $10K–$100K |
| **3 — Enterprise** | 100+ | 2× AX102 dedicated + K8s | €1,500 | $100K+ |
| **4 — Defense** | per contract | On-premise клієнта | €0 | $25K/клієнт |

### Провайдери по категоріях

| Категорія | Рекомендований | Альтернатива | Примітки |
|-----------|---------------|-------------|---------|
| **VPS/Dedicated** | Hetzner | OVHcloud | Hetzner = найкращий EUR |
| **Object Storage** | Hetzner S3 | Backblaze B2 | €3.83/TB vs $6/TB |
| **CDN + DDoS** | Cloudflare | — | Free tier достатній |
| **Email** | Resend | Mailgun | 3K/міс безкоштовно |
| **Uptime** | UptimeRobot | Freshping | 50 monitors безкоштовно |
| **Error tracking** | Sentry | GlitchTip | 5K events/міс безкоштовно |
| **HSM (Фаза 3)** | HashiCorp Vault | YubiHSM 2 | Vault = software, безкоштовно |
| **SSL** | Let's Encrypt | — | Безкоштовно, auto-renewal |

### Маржинальність по тарифах

| Tier | Виручка | Інфра (пропорційно) | Маржа |
|------|---------|-------------------|-------|
| Publication Pack €49 | €49 | <€1 | **98%** |
| Lab-Research $299 | $299 | $5 | **98%** |
| Starter $1,000 | $1,000 | $15 | **98.5%** |
| Professional $5,000 | $5,000 | $50 | **99%** |
| Enterprise $25,000 | $25,000 | $500 | **98%** |

**O(1) архітектура = майже постійна маржа незалежно від навантаження.**

---

## ДОДАТОК A — КОМАНДИ РОЗГОРТАННЯ

### Перший запуск на Hetzner

```bash
# 1. Підключитись
ssh root@<IP>

# 2. Безпека SSH
sed -i 's/#PermitRootLogin yes/PermitRootLogin no/' /etc/ssh/sshd_config
sed -i 's/#PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config
systemctl restart sshd

# 3. Firewall
ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp
ufw --force enable

# 4. Docker
curl -fsSL https://get.docker.com | sh
systemctl enable docker

# 5. Копіювати проєкт (з Windows)
# PowerShell:
scp -r "D:\A.B.S.O.L.U.T.E\*" ubuntu@<IP>:/opt/absolute/
# Або через архів:
# tar -czf absolute.tar.gz -C E:\ A.B.S.O.L.U.T.E
# scp absolute.tar.gz ubuntu@<IP>:/opt/

# 6. Production secrets
cd /opt/absolute
python scripts/rotate_secrets.py > .env

# 7. Запустити
docker compose -f docker-compose.prod.yml up -d

# 8. SSL
docker compose run --rm certbot certonly \
  --webroot -w /var/www/certbot \
  -d yourdomain.com --email obukhivua@gmail.com

# 9. Перевірка
python scripts/check_production_ready.py
curl https://yourdomain.com/health
```

### Щоденне обслуговування

```bash
# Перевірити статус
docker compose ps

# Перевірити логи
docker compose logs --tail=50 absolute-api

# Оновлення (rolling restart без downtime)
docker compose pull
docker compose up -d --no-deps absolute-api

# Резервування вручну
bash /opt/absolute/scripts/backup.sh
```

---

*Документ оновлювати при кожній зміні архітектури або при переході між фазами.*  
*Наступне оновлення: після отримання першого платного клієнта → Фаза 1.*
