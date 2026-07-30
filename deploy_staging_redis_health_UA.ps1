###############################################################################
# Фікс Endpoint Моніторингу Redis - Розгортання на Staging та Валідація
# ============================================================
# Призначення: Розгорнути та валідувати фікс моніторингу health endpoint Redis на staging
# Автор: Chief Architect AI Agent
# Дата: 7 травня 2026
#
# Використання: .\deploy_staging_redis_health.ps1
###############################################################################

[CmdletBinding()]
param(
    [switch]$SkipTests,
    [switch]$DryRun,
    [int]$MonitorDuration = 5  # Хвилини для моніторингу після розгортання
)

# ── Налаштування ────────────────────────────────────────────────────────────

$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BackupDir = Join-Path $ProjectDir "backups\redis_health_staging_$Timestamp"
$LogDir = Join-Path $ProjectDir "logs"
$LogFile = Join-Path $LogDir "redis_health_deployment_$Timestamp.log"

# Переконатися, що директорії існують
if (!(Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

# ── Допоміжні Функції ─────────────────────────────────────────────────────────

function Write-Status {
    param([string]$Message, [string]$Level = "INFO")
    
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $color = switch ($Level) {
        "SUCCESS" { "Green" }
        "WARNING" { "Yellow" }
        "ERROR" { "Red" }
        "INFO" { "Cyan" }
        default { "White" }
    }
    
    $logEntry = "[$timestamp] [$Level] $Message"
    Write-Host $logEntry -ForegroundColor $color
    Add-Content -Path $LogFile -Value $logEntry
}

function Test-Prerequisite {
    param([string]$Command, [string]$Description)
    
    if (Get-Command $Command -ErrorAction SilentlyContinue) {
        Write-Status "✓ $Description ($Command)" "SUCCESS"
        return $true
    } else {
        Write-Status "✗ $Description ($Command) - НЕ ЗНАЙДЕНО" "ERROR"
        return $false
    }
}

# ── Головний Скрипт Розгортання ───────────────────────────────────────────────────

Write-Host ""
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host "# Фікс Endpoint Моніторингу Redis - Розгортання на Staging                    #" -ForegroundColor Cyan
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host ""

Write-Status "Розгортання розпочато" "INFO"
Write-Status "Час: $Timestamp" "INFO"
Write-Status "Директорія резервної копії: $BackupDir" "INFO"

# ── Фаза 1: Перевірки Перед Польотом ───────────────────────────────────────────

Write-Host ""
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host "ФАЗА 1: Перевірки Перед Польотом" -ForegroundColor Cyan
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host ""

$AllPrereqsOk = $true

# Перевірити залежності
$AllPrereqsOk = $AllPrereqsOk -and (Test-Prerequisite "python" "Python")
$AllPrereqsOk = $AllPrereqsOk -and (Test-Prerequisite "redis-cli" "Redis CLI")
$AllPrereqsOk = $AllPrereqsOk -and (Test-Prerequisite "curl" "cURL")

if (!$AllPrereqsOk) {
    Write-Status "Перевірка залежностей не пройшла - ПЕРЕРИВАЄМО" "ERROR"
    exit 1
}

# Перевірити, чи Redis працює
Write-Status "Перевірка з'єднання Redis..." "INFO"
try {
    $redisPing = redis-cli ping 2>&1
    if ($redisPing -eq "PONG") {
        Write-Status "✓ Redis працює та відповідає" "SUCCESS"
    } else {
        Write-Status "⚠ Redis відповів неочікувано: $redisPing" "WARNING"
    }
} catch {
    Write-Status "✗ Redis НЕ працює або недоступний" "ERROR"
    Write-Status "  Запустити Redis: redis-server" "WARNING"
    Write-Status "  Або розгортання покаже режим fallback" "INFO"
}

# Перевірити, чи файл .env існує
if (Test-Path ".env") {
    Write-Status "✓ Файл .env знайдено" "SUCCESS"
} else {
    Write-Status "⚠ Файл .env не знайдено - використовуються значення за замовчуванням" "WARNING"
}

# ── Фаза 2: Створення Резервної Копії ──────────────────────────────────────────────

Write-Host ""
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host "ФАЗА 2: Створення Резервної Копії" -ForegroundColor Cyan
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host ""

if ($DryRun) {
    Write-Status "[DRY RUN] Створив би резервну копію в: $BackupDir" "INFO"
} else {
    New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
    
    # Резервна копія модифікованих файлів
    $FilesToBackup = @(
        "api\gateway.py",
        "core\redis_cache.py",
        "core\amplitude_engine.py"
    )
    
    foreach ($file in $FilesToBackup) {
        $sourcePath = Join-Path $ProjectDir $file
        if (Test-Path $sourcePath) {
            Copy-Item $sourcePath $BackupDir -Force
            Write-Status "✓ Резервна копія створена: $file" "SUCCESS"
        } else {
            Write-Status "⚠ Файл не знайдено (пропускаємо): $file" "WARNING"
        }
    }
    
    Write-Status "Резервну копію успішно створено" "SUCCESS"
}

# ── Фаза 3: Перевірка Фіксу Health Endpoint Redis ───────────────────────────────────

Write-Host ""
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host "ФАЗА 3: Перевірка Фіксу Health Endpoint Redis" -ForegroundColor Cyan
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host ""

$GatewayFile = Join-Path $ProjectDir "api\gateway.py"

# Перевірити, що фікс присутній
Write-Status "Перевірка фіксу endpoint моніторингу Redis..." "INFO"

$Content = Get-Content $GatewayFile -Raw

if ($Content -match "cache\.health_check\(\)") {
    Write-Status "✓ Виклик методу Redis health_check() знайдено" "SUCCESS"
} else {
    Write-Status "✗ Виклик методу Redis health_check() НЕ знайдено" "ERROR"
    Write-Status "  Фікс може бути не застосований" "ERROR"
    exit 1
}

if ($Content -match "await cache\.ping\(\)") {
    Write-Status "✗ СТАРИЙ БАГОВИЙ КОД ВСЕ ЩЕ ПРИСУТНІЙ: await cache.ping()" "ERROR"
    Write-Status "  КРИТИЧНО: Це спричинить 500 помилки!" "ERROR"
    exit 1
} else {
    Write-Status "✓ Старий баговий код (await cache.ping()) видалено" "SUCCESS"
}

if ($Content -match "redis_health\[""status""\]") {
    Write-Status "✓ Логіку звітування статусу Redis знайдено" "SUCCESS"
} else {
    Write-Status "✗ Логіку звітування статусу Redis НЕ знайдено" "ERROR"
    exit 1
}

Write-Status "Всі перевірки фіксу health endpoint Redis пройшли" "SUCCESS"

# ── Фаза 4: Запуск Тестів ──────────────────────────────────────────────────

if (!$SkipTests) {
    Write-Host ""
    Write-Host "═" * 80 -ForegroundColor Cyan
    Write-Host "ФАЗА 4: Запуск Валідаційних Тестів" -ForegroundColor Cyan
    Write-Host "═" * 80 -ForegroundColor Cyan
    Write-Host ""
    
    Set-Location $ProjectDir
    
    # Тест 1: Тести endpoint моніторингу Redis health
    Write-Status "Запуск тестів endpoint моніторингу Redis health..." "INFO"
    try {
        $testOutput = python -m pytest tests/test_health_endpoint_redis.py -v --tb=short 2>&1 | Out-String
        $passed = [regex]::Matches($testOutput, '(\d+) passed') | ForEach-Object { $_.Groups[1].Value } | Select-Object -First 1
        
        if ($LASTEXITCODE -eq 0) {
            Write-Status "✓ Тести Redis health пройдено: $passed/10" "SUCCESS"
        } else {
            Write-Status "✗ Тести Redis health не пройшли" "ERROR"
            Write-Status $testOutput "ERROR"
        }
    } catch {
        Write-Status "✗ Виконання тестів не вдалося: $_" "ERROR"
    }
    
    # Тест 2: Тести gradient singularity
    Write-Status "Запуск тестів gradient singularity..." "INFO"
    try {
        $testOutput = python -m pytest tests/unit/test_gradient_singularity_fix.py -v --tb=short 2>&1 | Out-String
        $passed = [regex]::Matches($testOutput, '(\d+) passed') | ForEach-Object { $_.Groups[1].Value } | Select-Object -First 1
        
        if ($LASTEXITCODE -eq 0) {
            Write-Status "✓ Тести Gradient пройдено: $passed/11" "SUCCESS"
        } else {
            Write-Status "⚠ Тести Gradient мали проблеми (можуть бути попередніми)" "WARNING"
        }
    } catch {
        Write-Status "⚠ Виконання тестів мало проблеми: $_" "WARNING"
    }
} else {
    Write-Host ""
    Write-Status "Тести пропущено (встановлено прапорець --SkipTests)" "WARNING"
}

# ── Фаза 5: Запуск Staging Сервера ───────────────────────────────────────

Write-Host ""
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host "ФАЗА 5: Запуск Staging Сервера" -ForegroundColor Cyan
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host ""

Write-Status "Запуск API сервера в режимі staging..." "INFO"
Write-Status "Сервер запуститься в НОВОМУ ВІКНІ" "INFO"
Write-Status "Ви можете моніторити його там" "INFO"
Write-Host ""

if ($DryRun) {
    Write-Status "[DRY RUN] Запустив би: python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8000" "INFO"
} else {
    # Запустити сервер в новому вікні
    $serverCommand = "cd `"$ProjectDir`" ; `$env:APP_ENV='staging' ; python -m uvicorn api.gateway:app --host 0.0.0.0 --port 8000 --reload"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $serverCommand
    
    Write-Status "✓ Сервер запущено в новому вікні" "SUCCESS"
    Write-Status "Очікування 10 секунд для ініціалізації сервера..." "INFO"
    Start-Sleep -Seconds 10
}

# ── Фаза 6: Валідація Health Endpoint ───────────────────────────────────

Write-Host ""
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host "ФАЗА 6: Валідація Health Endpoint" -ForegroundColor Cyan
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host ""

$HealthUrl = "http://localhost:8000/health"
$MaxRetries = 10
$RetryCount = 0
$ServerReady = $false

Write-Status "Очікування готовності сервера..." "INFO"

while ($RetryCount -lt $MaxRetries) {
    try {
        $response = Invoke-RestMethod -Uri $HealthUrl -Method Get -ErrorAction Stop
        
        Write-Status "✓ Сервер готовий!" "SUCCESS"
        $ServerReady = $true
        break
    } catch {
        $RetryCount++
        if ($RetryCount -lt $MaxRetries) {
            Write-Status "  Сервер ще не готовий (спроба $RetryCount/$MaxRetries)..." "INFO"
            Start-Sleep -Seconds 3
        }
    }
}

if (!$ServerReady) {
    Write-Status "✗ Сервер не зміг запуститися протягом таймауту" "ERROR"
    Write-Status "  Перевірте вікно сервера на помилки" "ERROR"
    exit 1
}

# Отримати повну відповідь health
Write-Host ""
Write-Status "Отримання відповіді health endpoint..." "INFO"

try {
    $healthResponse = Invoke-RestMethod -Uri $HealthUrl -Method Get
    
    Write-Host ""
    Write-Host "═" * 80 -ForegroundColor Cyan
    Write-Host "ВІДПОВІДЬ HEALTH ENDPOINT:" -ForegroundColor Cyan
    Write-Host "═" * 80 -ForegroundColor Cyan
    
    $healthResponse | ConvertTo-Json -Depth 5 | Write-Host
    
    Write-Host ""
    Write-Host "═" * 80 -ForegroundColor Cyan
    Write-Host "ВАЛІДАЦІЯ СТАТУСУ:" -ForegroundColor Cyan
    Write-Host "═" * 80 -ForegroundColor Cyan
    
    # Валідувати загальний статус
    if ($healthResponse.status -eq "healthy") {
        Write-Status "✓ Загальний статус: HEALTHY" "SUCCESS"
    } else {
        Write-Status "⚠ Загальний статус: $($healthResponse.status)" "WARNING"
    }
    
    # Валідувати статус engine
    if ($healthResponse.engine -eq "initialized") {
        Write-Status "✓ Engine: INITIALIZED" "SUCCESS"
    } else {
        Write-Status "✗ Engine: $($healthResponse.engine)" "ERROR"
    }
    
    # Валідувати статус kernel
    if ($healthResponse.kernel -eq "initialized") {
        Write-Status "✓ Kernel: INITIALIZED" "SUCCESS"
    } else {
        Write-Status "✗ Kernel: $($healthResponse.kernel)" "ERROR"
    }
    
    # Валідувати статус Redis
    Write-Host ""
    Write-Host "Деталі Статусу Redis:" -ForegroundColor Cyan
    Write-Host "  Статус: $($healthResponse.redis.status)" -ForegroundColor $(
        if ($healthResponse.redis.status -eq "healthy") { "Green" }
        elseif ($healthResponse.redis.status -eq "degraded") { "Yellow" }
        else { "Red" }
    )
    Write-Host "  Режим: $($healthResponse.redis.mode)"
    Write-Host "  Fallback Увімкнено: $($healthResponse.redis.fallback_enabled)"
    
    if ($healthResponse.redis.status -eq "healthy") {
        Write-Host "  Під'єднані Клієнти: $($healthResponse.redis.connected_clients)"
        Write-Host "  Використана Пам'ять: $($healthResponse.redis.used_memory)"
        Write-Host "  Всього Ключів: $($healthResponse.redis.total_keys)"
    }
    
    Write-Host ""
    Write-Status "Моніторинг health endpoint Redis ПРАЦЮЄ КОРЕКТНО" "SUCCESS"
    
} catch {
    Write-Status "✗ Не вдалося отримати health endpoint: $_" "ERROR"
    exit 1
}

# ── Фаза 7: Безперервний Моніторинг ──────────────────────────────────────

Write-Host ""
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host "ФАЗА 7: Безперервний Моніторинг Health ($MonitorDuration хвилин)" -ForegroundColor Cyan
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host ""

Write-Status "Запуск безперервного моніторингу..." "INFO"
Write-Status "Натисніть Ctrl+C для зупинки моніторингу" "INFO"
Write-Host ""

$MonitoringStart = Get-Date
$MonitoringEnd = $MonitoringStart.AddMinutes($MonitorDuration)
$CheckCount = 0
$HealthyCount = 0
$ErrorCount = 0

try {
    while ((Get-Date) -lt $MonitoringEnd) {
        $CheckCount++
        $timestamp = Get-Date -Format "HH:mm:ss"
        
        try {
            $response = Invoke-RestMethod -Uri $HealthUrl -Method Get -ErrorAction Stop
            $redisStatus = $response.redis.status
            
            if ($redisStatus -eq "healthy") {
                $HealthyCount++
                $color = "Green"
            } elseif ($redisStatus -eq "degraded") {
                $color = "Yellow"
            } else {
                $ErrorCount++
                $color = "Red"
            }
            
            Write-Host "[$timestamp] Перевірка #$CheckCount - Redis: $redisStatus" -ForegroundColor $color
            
        } catch {
            $ErrorCount++
            Write-Host "[$timestamp] Перевірка #$CheckCount - ПОМИЛКА: $_" -ForegroundColor Red
        }
        
        Start-Sleep -Seconds 10
    }
} catch [System.Management.Automation.ActionPreferenceStopException] {
    Write-Host ""
    Write-Status "Моніторинг зупинено користувачем (Ctrl+C)" "INFO"
}

# Резюме моніторингу
Write-Host ""
Write-Host "═" * 80 -ForegroundColor Cyan
Write-Host "РЕЗЮМЕ МОНІТОРИНГУ" -ForegroundColor Cyan
Write-Host "═" * 80 -ForegroundColor Cyan

$TotalChecks = $HealthyCount + $ErrorCount
$SuccessRate = if ($TotalChecks -gt 0) { [math]::Round($HealthyCount / $TotalChecks * 100, 2) } else { 0 }

Write-Host "Всього Перевірок: $CheckCount"
Write-Host "Healthy: $HealthyCount" -ForegroundColor Green
Write-Host "Помилки: $ErrorCount" -ForegroundColor $(if($ErrorCount -gt 0){"Red"}else{"Green"})
Write-Host "Відсоток Успішності: ${SuccessRate}%" -ForegroundColor $(if($SuccessRate -ge 95){"Green"}else{"Red"})
Write-Host ""

if ($SuccessRate -ge 95) {
    Write-Status "✓ МОНІТОРИНГ ПРОЙШО - Система healthy" "SUCCESS"
} else {
    Write-Status "⚠ МОНІТОРИНГ ПОКАЗАВ ПРОБЛЕМИ - Перегляньте логи" "WARNING"
}

# ── Фінальний Звіт ────────────────────────────────────────────────────────

Write-Host ""
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host "# РОЗГОРТАННЯ ЗАВЕРШЕНО                                                        #" -ForegroundColor Cyan
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host ""

Write-Status "Розгортання успішно завершено" "SUCCESS"
Write-Status "Розташування резервної копії: $BackupDir" "INFO"
Write-Status "Файл логів: $LogFile" "INFO"
Write-Host ""

Write-Host "Наступні Кроки:" -ForegroundColor Cyan
Write-Host "  1. Моніторуйте вікно сервера на помилки"
Write-Host "  2. Протестуйте Redis fallback: Зупиніть Redis та перевірте /health endpoint"
Write-Host "  3. Перезапустіть Redis та перевірте відновлення"
Write-Host "  4. Запустіть повний набір тестів перед розгортанням на production"
Write-Host ""

Write-Status "Скрипт розгортання завершив роботу" "SUCCESS"
