###############################################################################
# Монітор Health Endpoint A.B.S.O.L.U.T.E.
# =========================================
# Призначення: Безперервний моніторинг /health endpoint для перевірки статусу Redis
# Використання: .\monitor_health.ps1 [-Duration 10] [-Interval 5] [-Url http://localhost:8000]
#
# Автор: Chief Architect AI Agent
# Дата: 7 травня 2026
###############################################################################

[CmdletBinding()]
param(
    [int]$Duration = 10,        # Тривалість в хвилинах
    [int]$Interval = 5,         # Інтервал перевірки в секундах
    [string]$Url = "http://localhost:8000"
)

# ── Налаштування ────────────────────────────────────────────────────────────

$HealthEndpoint = "$Url/health"
$MaxChecks = [int]($Duration * 60 / $Interval)
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$LogFile = "logs\health_monitor_$Timestamp.log"

# Переконатися, що директорія логів існує
if (!(Test-Path "logs")) {
    New-Item -ItemType Directory -Path "logs" -Force | Out-Null
}

# ── Допоміжні Функції ─────────────────────────────────────────────────────────

function Write-Status {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    $timestamp = Get-Date -Format "HH:mm:ss"
    $logEntry = "[$timestamp] $Message"
    
    Write-Host $logEntry -ForegroundColor $Color
    Add-Content -Path $LogFile -Value $logEntry
}

function Get-RedisStatusColor {
    param([string]$Status)
    
    switch ($Status) {
        "healthy" { return "Green" }
        "degraded" { return "Yellow" }
        "unhealthy" { return "Red" }
        "error" { return "Red" }
        default { return "Gray" }
    }
}

function Get-ComponentStatusColor {
    param([string]$Status)
    
    if ($Status -eq "initialized") {
        return "Green"
    } else {
        return "Red"
    }
}

function Export-Results {
    param(
        [array]$Results,
        [string]$Filename
    )
    
    $results | Export-Csv -Path $Filename -NoTypeInformation
    Write-Status "Результати експортовано в: $Filename" "Cyan"
}

# ── Головний Цикл Моніторингу ─────────────────────────────────────────────────────

Write-Host ""
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host "# Монітор Health Endpoint A.B.S.O.L.U.T.E.                                    #" -ForegroundColor Cyan
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host ""
Write-Status "Запуск моніторингу health endpoint" "Cyan"
Write-Status "URL: $HealthEndpoint" "Cyan"
Write-Status "Тривалість: $Duration хвилин" "Cyan"
Write-Status "Інтервал: ${Interval}с" "Cyan"
Write-Status "Максимум перевірок: $MaxChecks" "Cyan"
Write-Status "Файл логів: $LogFile" "Cyan"
Write-Host ""

# Ініціалізувати колекцію результатів
$Results = @()
$HealthyCount = 0
$DegradedCount = 0
$ErrorCount = 0
$FailCount = 0

for ($i = 1; $i -le $MaxChecks; $i++) {
    try {
        $response = Invoke-RestMethod -Uri $HealthEndpoint -Method Get -ErrorAction Stop
        
        # Витягти інформацію про статус
        $redisStatus = $response.redis.status
        $engineStatus = $response.engine
        $kernelStatus = $response.kernel
        $overallStatus = $response.status
        
        # Підрахувати статуси
        if ($redisStatus -eq "healthy") { $HealthyCount++ }
        elseif ($redisStatus -eq "degraded") { $DegradedCount++ }
        else { $ErrorCount++ }
        
        # Відобразити статус
        Write-Status "Перевірка #$i/$MaxChecks" "Cyan"
        Write-Status "  Загальний: $overallStatus" $(Get-ComponentStatusColor $overallStatus)
        Write-Status "  Redis:   $redisStatus" $(Get-RedisStatusColor $redisStatus)
        Write-Status "  Engine:  $engineStatus" $(Get-ComponentStatusColor $engineStatus)
        Write-Status "  Kernel:  $kernelStatus" $(Get-ComponentStatusColor $kernelStatus)
        
        # Показати метрики Redis якщо healthy
        if ($redisStatus -eq "healthy" -and $response.redis.PSObject.Properties.Name -contains "connected_clients") {
            Write-Status "  ├─ Під'єднані Клієнти: $($response.redis.connected_clients)" "Gray"
            Write-Status "  ├─ Використана Пам'ять: $($response.redis.used_memory)" "Gray"
            Write-Status "  └─ Всього Ключів: $($response.redis.total_keys)" "Gray"
        }
        
        # Показати інформацію fallback якщо degraded
        if ($redisStatus -eq "degraded" -and $response.redis.PSObject.Properties.Name -contains "cache_size") {
            Write-Status "  └─ Розмір Fallback Кешу: $($response.redis.cache_size)" "Yellow"
        }
        
        # Показати повідомлення помилки якщо error
        if ($redisStatus -eq "error" -and $response.redis.PSObject.Properties.Name -contains "error") {
            Write-Status "  └─ Помилка: $($response.redis.error)" "Red"
        }
        
        # Записати результат
        $Results += [PSCustomObject]@{
            CheckNumber = $i
            Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
            OverallStatus = $overallStatus
            RedisStatus = $redisStatus
            EngineStatus = $engineStatus
            KernelStatus = $kernelStatus
            FallbackEnabled = $response.redis.fallback_enabled
            ConnectedClients = $response.redis.connected_clients
            UsedMemory = $response.redis.used_memory
            TotalKeys = $response.redis.total_keys
        }
        
        Write-Host ""
        
    } catch {
        $FailCount++
        Write-Status "Перевірка #$i/$MaxChecks - ПОМИЛКА: $_" "Red"
        Write-Host ""
        
        # Записати помилку
        $Results += [PSCustomObject]@{
            CheckNumber = $i
            Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
            OverallStatus = "error"
            RedisStatus = "error"
            EngineStatus = "unknown"
            KernelStatus = "unknown"
            FallbackEnabled = $false
            ConnectedClients = $null
            UsedMemory = $null
            TotalKeys = $null
        }
    }
    
    # Чекати наступної перевірки
    if ($i -lt $MaxChecks) {
        Start-Sleep -Seconds $Interval
    }
}

# ── Звіт-Резюме ───────────────────────────────────────────────────────────

Write-Host ""
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host "# РЕЗЮМЕ МОНІТОРИНГУ                                                          #" -ForegroundColor Cyan
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host ""

$TotalChecks = $Results.Count
$SuccessRate = [math]::Round(($TotalChecks - $FailCount) / $TotalChecks * 100, 2)

Write-Status "Всього Перевірок: $TotalChecks" "Cyan"
Write-Status "Успішно: $($TotalChecks - $FailCount)" "Green"
Write-Status "Невдало: $FailCount" $(if($FailCount -gt 0){"Red"}else{"Green"})
Write-Status "Відсоток Успішності: ${SuccessRate}%" $(if($SuccessRate -ge 95){"Green"}elseif($SuccessRate -ge 80){"Yellow"}else{"Red"})
Write-Host ""

Write-Status "Розподіл Статусів Redis:" "Cyan"
Write-Status "  Healthy:  $HealthyCount ($([math]::Round($HealthyCount/$TotalChecks*100, 1))%)" "Green"
Write-Status "  Degraded: $DegradedCount ($([math]::Round($DegradedCount/$TotalChecks*100, 1))%)" "Yellow"
Write-Status "  Error:    $ErrorCount ($([math]::Round($ErrorCount/$TotalChecks*100, 1))%)" "Red"
Write-Host ""

# Визначити загальний стан здоров'я
if ($SuccessRate -ge 95 -and $HealthyCount -gt $ErrorCount) {
    Write-Status "✅ ЗАГАЛЬНИЙ СТАН: HEALTHY" "Green"
    Write-Status "Система працює нормально." "Green"
} elseif ($SuccessRate -ge 80) {
    Write-Status "⚠️  ЗАГАЛЬНИЙ СТАН: DEGRADED" "Yellow"
    Write-Status "Виявлено деякі проблеми. Перегляньте логи для деталей." "Yellow"
} else {
    Write-Status "❌ ЗАГАЛЬНИЙ СТАН: UNHEALTHY" "Red"
    Write-Status "Виявлено критичні проблеми. Потрібне негайне дослідження." "Red"
}

Write-Host ""

# Експортувати результати
$ResultsFile = "logs\health_monitor_results_$Timestamp.csv"
Export-Results -Results $Results -Filename $ResultsFile

Write-Host ""
Write-Status "Моніторинг завершено. Файл логів: $LogFile" "Cyan"
Write-Status "Файл результатів: $ResultsFile" "Cyan"
Write-Host ""

# Вийти з відповідним кодом
if ($SuccessRate -ge 95) {
    exit 0
} elseif ($SuccessRate -ge 80) {
    exit 1
} else {
    exit 2
}
