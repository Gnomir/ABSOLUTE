# АДМІНІСТРАТИВНИЙ JWT-ЗАХИСТ СИСТЕМНИХ ЕНДПОІНТІВ

**Версія:** 1.0.0  
**Дата:** 18 липня 2026  
**Автор:** Chief Architect  
**Класифікація:** 🔒 ОБМЕЖЕНИЙ ДОСТУП — Тільки для адміністраторів  
**Статус:** ✅ Впроваджено у продакшн

---

## 📋 Вступ

Цей документ описує механізм захисту системних ендпоінтів A.B.S.O.L.U.T.E. за допомогою JWT-токенів з роллю `admin`. Всі діагностичні, моніторингові та документаційні ендпоінти тепер доступні лише авторизованим адміністраторам.

### Призначення

Запобігти несанкціонованому доступу до:
- Системної діагностики (`/health`, `/metrics`)
- API-документації (`/docs`, `/redoc`, `/openapi.json`)
- Адміністративних сторінок веб-платформи (`/admin/docs`, `/admin/monitoring`)

---

## 🔐 Архітектура Захисту

### 1. Backend (FastAPI — `api/gateway.py`)

#### 1.1 Вимкнення Публічної Документації

```python
app = FastAPI(
    docs_url=None,      # SEC: /docs вимагає admin JWT
    redoc_url=None,     # SEC: /redoc вимагає admin JWT
    openapi_url=None,   # SEC: /openapi.json вимагає admin JWT
)
```

#### 1.2 Захищені Ендпоінти

| Ендпоінт | Метод | Авторизація | Опис |
|----------|-------|-------------|------|
| `/health` | GET | `verify_admin` (JWT + role=admin) | Повна діагностика системи |
| `/metrics` | GET | `verify_admin` (JWT + role=admin) | Prometheus-метрики |
| `/docs` | GET | `verify_admin` (JWT + role=admin) | Swagger UI |
| `/redoc` | GET | `verify_admin` (JWT + role=admin) | ReDoc документація |
| `/openapi.json` | GET | `verify_admin` (JWT + role=admin) | OpenAPI схема |

#### 1.3 Публічний Ендпоінт (Docker Health Check)

| Ендпоінт | Метод | Авторизація | Опис |
|----------|-------|-------------|------|
| `/health/live` | GET | **Немає** (публічний) | Liveness probe для Docker/K8s |

**Важливо:** `/health/live` повертає лише `{"status": "ok"}` — не розкриває внутрішню інформацію про стан Redis, KERNEL, engine тощо.

#### 1.4 Механізм `verify_admin`

```python
# api/routes/admin.py
async def verify_admin(request: Request) -> dict:
    """
    Перевірка адміністративних привілеїв через JWT.
    
    1. Парсинг JWT з Authorization: Bearer <token>
    2. Перевірка підпису та терміну дії
    3. Перевірка ролі: role == "admin"
    4. Повернення {user_id, role} або HTTP 401/403
    """
```

**Код помилки:**
- `401 Unauthorized` — відсутній або недійсний JWT-токен
- `403 Forbidden` — валідний токен, але роль не `admin`

### 2. Frontend (Next.js — `web-platform/`)

#### 2.1 Адміністративні Сторінки

| Шлях | Файл | Захист |
|------|------|--------|
| `/admin/docs` | `app/(dashboard)/admin/docs/page.tsx` | `AdminLayout` (JWT + role=admin) |
| `/admin/monitoring` | `app/(dashboard)/admin/monitoring/page.tsx` | `AdminLayout` (JWT + role=admin) |

#### 2.2 AdminLayout (`app/(dashboard)/admin/layout.tsx`)

```typescript
// Перевірка на клієнті через useAuth() context
if (user?.role !== 'admin') {
    router.replace('/dashboard');  // Редирект не-адмінів
}
```

#### 2.3 Передача JWT у Fetch-запитах

```typescript
// monitoring/page.tsx — додавання JWT до системних запитів
const token = localStorage.getItem('auth_token');
const headers = token ? { 'Authorization': `Bearer ${token}` } : {};

fetch('/health', { headers });
fetch('/metrics', { headers });
fetch('/metrics/performance', { headers });
```

#### 2.4 Next.js Rewrites (Проксі до Backend)

```typescript
// next.config.ts — проксування /health, /metrics до FastAPI
async rewrites() {
    const backendUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
    return [
        { source: '/health', destination: `${backendUrl}/health` },
        { source: '/metrics', destination: `${backendUrl}/metrics` },
    ];
}
```

**Важливо:** Next.js проксує запити до FastAPI, але JWT-токен передається через `headers` у `fetch()` — Next.js не додає його автоматично.

---

## 🐳 Docker Health Check

### Конфігурація (`docker-compose.yml`)

```yaml
# absolute-api service
healthcheck:
  test: ["CMD", "python", "-c", 
    "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/live')"]
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 10s
```

**Чому `/health/live`:**
- Docker health check не має JWT-токену
- `/health/live` — публічний, повертає мінімальну інформацію
- `/health` (повна діагностика) — захищений, потребує admin JWT

---

## 📖 Приклади Використання

### Отримання Admin JWT-токену

```bash
# Авторизація (отримання токену)
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your_password"}'

# Відповідь:
# {
#   "access_token": "eyJhbGciOiJIUzI1NiIs...",
#   "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
#   "token_type": "bearer"
# }
```

### Доступ до Захищених Ендпоінтів

```bash
# Health check (з JWT)
curl -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIs..." \
  http://localhost:8000/health

# Відповідь (200 OK):
# {
#   "status": "healthy",
#   "engine": "initialized",
#   "kernel": "initialized",
#   "redis": {"status": "healthy", "mode": "standalone"},
#   ...
# }

# Health check (без JWT) — 401
curl http://localhost:8000/health
# Відповідь: {"detail": "Authentication required"}

# Metrics (з JWT)
curl -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIs..." \
  http://localhost:8000/metrics

# Liveness probe (публічний, без JWT)
curl http://localhost:8000/health/live
# Відповідь: {"status": "ok"}
```

### Доступ до Swagger UI

```bash
# Відкрити в браузері:
# http://localhost:8000/docs
# → Перенаправляє на сторінку авторизації (401 без JWT)

# З JWT-токеном (через Authorization header у браузері неможливо —
# використовуйте веб-платформу /admin/docs)
```

---

## ⚠️ Зворотна Сумісність

### Зміни, що Порушують Сумісність

| Зміна | Вплив | Міграція |
|-------|-------|----------|
| `/health` тепер потребує JWT | Моніторинг-системи, зовнішні health checks | Використовуйте `/health/live` або додайте JWT |
| `/metrics` тепер потребує JWT | Prometheus scrape | Додайте Authorization header у Prometheus config |
| `/docs`, `/redoc` потребують JWT | Розробники, інтеграції | Використовуйте `/admin/docs` у веб-платформі |
| `openapi_url=None` | Генерація клієнтів з OpenAPI | Використовуйте `/openapi.json` з JWT |

### Рекомендації для Моніторингу

**Prometheus:**
```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'absolute-api'
    metrics_path: '/metrics'
    authorization:
      credentials: '<admin-jwt-token>'
    static_configs:
      - targets: ['absolute-api:8000']
```

**Grafana:**
- Використовуйте `/health` як datasource з Bearer token
- Або створіть API-ключ для Grafana з роллю `admin`

---

## 🔍 Верифікація

### Перевірка Доступності

```bash
# Без JWT — усі мають повернути 401
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health     # → 401
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/metrics    # → 401
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/docs       # → 401
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/redoc      # → 401

# /health/live — публічний, має повернути 200
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health/live  # → 200
```

### Перевірка Docker Health

```bash
docker ps --filter "name=absolute-api" --format "{{.Status}}"
# → Up X minutes (healthy)
```

---

## 📝 Примітки

1. **JWT-токени мають термін дії 30 хвилин** — для автоматизованих систем (Prometheus, Grafana) потрібен механізм оновлення токенів або довготривалі API-ключі.

2. **Роль `superadmin`** також має доступ до всіх адміністративних ендпоінтів (перевіряється в `verify_admin` як `role in ('admin', 'superadmin')`).

3. **WebSocket з'єднання** не потребують JWT для підключення, але використовують окремий механізм авторизації через `ws_manager`.

4. **Dashboard (`/dashboard`)** залишається публічним — це статичний HTML-файл Sovereign Control Panel, який не містить чутливих даних.

---

## 📚 Пов'язані Документи

- [Аутентифікаційний Модуль: Звіт про Безпеку](AUTHENTICATION_SECURITY_REVIEW_UA.md)
- [Посібник Системного Адміністратора](../../02-reference-guides/admin-guides/SYSADMIN_COMPLETE.md)
- [Архітектура Системи](../architecture/)

---

**Затверджено:** Винахідник Миронов Михайло Вікторович  
**Дата затвердження:** 18 липня 2026  
**Наступний перегляд:** 18 жовтня 2026
