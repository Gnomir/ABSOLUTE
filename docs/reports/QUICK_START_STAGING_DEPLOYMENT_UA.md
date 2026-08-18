# 🚀 Швидкий Старт: Розгортання та Валідація Фіксу Моніторингу Redis

**Орієнтовний час:** 15 хвилин  
**Складність:** Легко (автоматизований скрипт)

---

## ⚡ Розгортання Однією Командою

```powershell
cd d:\A.B.S.O.L.U.T.E
.\deploy_staging_redis_health.ps1
```

Це все! Скрипт автоматично:
1. ✅ Перевірить залежності (Python, Redis, cURL)
2. ✅ Створить резервну копію файлів
3. ✅ Підтвердить, що фікс моніторингу Redis застосований
4. ✅ Запустить валідаційні тести (10/10 мають пройти)
5. ✅ Запустить staging сервер
6. ✅ Валідує endpoint /health
7. ✅ Буде моніторити 5 хвилин (можна налаштувати)

---

## 📋 Попередні Вимоги

Перед запуском скрипта розгортання переконайтеся:

### 1. Redis Працює

```powershell
redis-cli ping
# Очікується: PONG
```

Якщо Redis НЕ працює:
```powershell
# Запустити Redis сервер
redis-server
```

### 2. Python Середовище Готове

```powershell
python --version
# Очікується: Python 3.11.9

python -m pytest --version
# Очікується: pytest 9.0.2
```

### 3. Змінні Середовища (Опціонально)

Створіть файл `.env`, якщо він не існує:

```bash
# Файл .env (опціонально - будуть використані значення за замовчуванням)
APP_ENV=staging
REDIS_HOST=localhost
REDIS_PORT=6379
JWT_SECRET_KEY=your_secret_key_here
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/absolute_db
```

---

## 🎯 Що Валідує Скрипт

### Фікс Endpoint Моніторингу Redis

Скрипт перевіряє, що [gateway.py](file:///d:/A.B.S.O.L.U.T.E/api/gateway.py#L453-L466) містить:

**✅ ПРАВИЛЬНИЙ Код (Після Фіксу):**
```python
redis_health = cache.health_check()  # ✓ Використовує існуючий метод
```

**❌ БАГОВИЙ Код (До Фіксу - НЕ МАЄ БУТИ присутнім):**
```python
await cache.ping()  # ✗ AttributeError: немає методу 'ping'
```

### Очікувана Відповідь Health Endpoint

**Коли Redis Під'єднаний:**
```json
{
  "status": "healthy",
  "engine": "initialized",
  "kernel": "initialized",
  "redis": {
    "status": "healthy",
    "mode": "redis",
    "fallback_enabled": false,
    "connected_clients": 5,
    "used_memory": "2.5M",
    "total_keys": 150
  }
}
```

**Коли Redis Недоступний (Режим Fallback):**
```json
{
  "status": "healthy",
  "engine": "initialized",
  "kernel": "initialized",
  "redis": {
    "status": "degraded",
    "mode": "in-memory fallback",
    "fallback_enabled": true
  }
}
```

---

## 🔍 Кроки Ручної Перевірки

Якщо ви хочете вручну перевірити фікс:

### Крок 1: Перевірте Код

```powershell
# Підтвердити, що фікс присутній
Select-String -Path "api\gateway.py" -Pattern "cache\.health_check\(\)"

# Підтвердити, що старий баг видалений
Select-String -Path "api\gateway.py" -Pattern "await cache\.ping\(\)"
# Очікується: НЕМАЄ ЗБІГІВ
```

### Крок 2: Запустіть Сервер Вручну

```powershell
cd d:\A.B.S.O.L.U.T.E
$env:APP_ENV = "staging"
python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8000 --reload
```

### Крок 3: Протестуйте Health Endpoint

```powershell
# Базова перевірка health
curl http://localhost:8000/health | ConvertFrom-Json | ConvertTo-Json -Depth 5

# Або через PowerShell
$response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
$response.redis | Format-List
```

### Крок 4: Протестуйте Режим Redis Fallback

```powershell
# 1. Зупиніть Redis
redis-cli shutdown

# 2. Перезапустіть API сервер (Ctrl+C, потім запустіть знову)

# 3. Перевірте health endpoint
$response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
$response.redis.status
# Очікується: "degraded"

# 4. Запустіть Redis знову
redis-server

# 5. Перезапустіть API сервер

# 6. Підтвердьте відновлення
$response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
$response.redis.status
# Очікується: "healthy"
```

---

## 📊 Команди Моніторингу

### Швидка Перевірка Health (В Один Рядок)

```powershell
while($true) { (Invoke-RestMethod http://localhost:8000/health).redis.status; Start-Sleep 5 }
```

### Детальний Моніторинг

```powershell
.\monitor_health.ps1 -Duration 10 -Interval 5
```

### Перегляд Логів

```powershell
Get-Content logs\*.log -Tail 50
```

---

## ✅ Критерії Успіху

Розгортання вважається успішним, якщо:

1. ✅ Скрипт завершується без помилок
2. ✅ Всі 10 тестів Redis health проходять
3. ✅ Сервер успішно запускається
4. ✅ `/health` endpoint повертає 200 OK
5. ✅ Статус Redis показує "healthy" (або "degraded" якщо Redis недоступний)
6. ✅ Статус Engine: "initialized"
7. ✅ Статус Kernel: "initialized"
8. ✅ Моніторинг показує ≥95% успішності

---

## 🚨 Усунення Проблем

### Проблема: Redis Не Працює

**Симптом:** Health endpoint показує `redis.status: "degraded"`

**Рішення:**
```powershell
redis-server
# Потім перезапустіть API сервер
```

### Проблема: Порт 8000 Вже Використовується

**Симптом:** Сервер не може запуститися

**Рішення:**
```powershell
# Знайти процес, що використовує порт 8000
Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object OwningProcess

# Завершити процес
Stop-Process -Id <PROCESS_ID> -Force
```

### Проблема: Тести Не Проходять

**Симптом:** Тести Redis health не проходять

**Рішення:**
```powershell
# Запустити тести з детальним виводом
python -m pytest tests/test_health_endpoint_redis.py -v --tb=long

# Перевірити, чи фікс застосований
Select-String -Path "api\gateway.py" -Pattern "health_check\(\)"
```

### Проблема: Помилки Імпорту

**Симптом:** `ModuleNotFoundError` при запуску сервера

**Рішення:**
```powershell
# Встановити залежності
pip install -r requirements.txt
```

---

## 📝 Опції Скрипту

```powershell
# Dry run (жодних змін не вноситься)
.\deploy_staging_redis_health.ps1 -DryRun

# Пропустити тести (швидше розгортання)
.\deploy_staging_redis_health.ps1 -SkipTests

# Моніторити 10 хвилин замість 5
.\deploy_staging_redis_health.ps1 -MonitorDuration 10

# Комбінувати опції
.\deploy_staging_redis_health.ps1 -DryRun -SkipTests -MonitorDuration 15
```

---

## 📚 Додаткові Ресурси

- **Повний План Розгортання:** [STAGING_DEPLOYMENT_PLAN.md](file:///d:/A.B.S.O.L.U.T.E/STAGING_DEPLOYMENT_PLAN.md)
- **Звіт Код-Рев'ю:** [FINAL_CODE_REVIEW_AND_DEPLOYMENT_REPORT.md](file:///d:/A.B.S.O.L.U.T.E/FINAL_CODE_REVIEW_AND_DEPLOYMENT_REPORT.md)
- **Верифікація Фіксу Redis:** [REDIS_HEALTH_ENDPOINT_FIX_VERIFICATION.md](file:///d:/A.B.S.O.L.U.T.E/REDIS_HEALTH_ENDPOINT_FIX_VERIFICATION.md)
- **Скрипт Моніторингу Health:** [monitor_health.ps1](file:///d:/A.B.S.O.L.U.T.E/monitor_health.ps1)

---

## 🎯 Що Відбувається Після Розгортання

1. **Сервер працює у фоновому режимі** - Моніторуйте нове вікно PowerShell
2. **Health endpoint доступний** за адресою `http://localhost:8000/health`
3. **Моніторинг працює 5 хвилин** - Показує статус Redis в реальному часі
4. **Логи збережені** в `logs/redis_health_deployment_TIMESTAMP.log`
5. **Резервна копія створена** в `backups/redis_health_staging_TIMESTAMP/`

---

## 🚀 Готові до Розгортання?

```powershell
cd d:\A.B.S.O.L.U.T.E
.\deploy_staging_redis_health.ps1
```

**Успіхів! 🎉**

---

**Створено:** Chief Architect AI Agent  
**Дата:** 7 травня 2026  
**Статус:** Готово до Виконання
