# A.B.S.O.L.U.T.E. Docker Restore Script
# Відновлення Docker з бекапу
# Використання: .\restore-docker.ps1 -BackupPath "D:\A.B.S.O.L.U.T.E\backups\docker-backup-20260506_152004"

param(
    [string]$BackupPath = ""
)

$ErrorActionPreference = "Stop"

# ==========================================
# Налаштування
# ==========================================
$ProjectRoot = "D:\A.B.S.O.L.U.T.E"

if ($BackupPath -eq "") {
    # Автоматично знайти останній Docker бекап
    $dockerBackups = Get-ChildItem "D:\A.B.S.O.L.U.T.E\backups" -Directory | Where-Object {$_.Name -like "docker-backup-*"} | Sort-Object Name -Descending
    
    if ($dockerBackups.Count -eq 0) {
        Write-Host "❌ Docker бекапи не знайдено!" -ForegroundColor Red
        Write-Host "Використовуйте: .\restore-docker.ps1 -BackupPath `"шлях\до\бекапу`"" -ForegroundColor Yellow
        exit 1
    }
    
    $BackupPath = $dockerBackups[0].FullName
    Write-Host "📦 Використовуємо останній бекап: $($dockerBackups[0].Name)" -ForegroundColor Yellow
}

# Перевірка чи існує бекап
if (!(Test-Path $BackupPath)) {
    Write-Host "❌ Бекап не знайдено: $BackupPath" -ForegroundColor Red
    exit 1
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "A.B.S.O.L.U.T.E. Відновлення Docker" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "📂 Бекап: $BackupPath" -ForegroundColor Yellow
Write-Host ""

# Підтвердження
Write-Host "⚠️  УВАГА: Ця операція:" -ForegroundColor Yellow
Write-Host "  1. Зупинить всі поточні Docker контейнери" -ForegroundColor Yellow
Write-Host "  2. Видалить поточні Docker volumes" -ForegroundColor Yellow
Write-Host "  3. Відновить volumes з бекапу" -ForegroundColor Yellow
Write-Host "  4. Завантажить Docker images з бекапу" -ForegroundColor Yellow
Write-Host "  5. Запустить контейнери заново" -ForegroundColor Yellow
Write-Host ""

$confirm = Read-Host "Продовжити? (y/n)"
if ($confirm -ne "y" -and $confirm -ne "Y") {
    Write-Host "❌ Відновлення скасовано" -ForegroundColor Red
    exit 0
}

Write-Host ""

# ==========================================
# 1. Зупинити поточні контейнери
# ==========================================
Write-Host "[1/6] 🛑 Зупинка поточних контейнерів..." -ForegroundColor Cyan

try {
    cd $ProjectRoot
    docker-compose down
    Write-Host "✅ Контейнери зупинено" -ForegroundColor Green
} catch {
    Write-Host "⚠️ Помилка зупинки контейнерів: $_" -ForegroundColor Yellow
}

# ==========================================
# 2. Видалити поточні volumes
# ==========================================
Write-Host ""
Write-Host "[2/6] 🗑️ Видалення поточних Docker volumes..." -ForegroundColor Cyan

$volumes = @("absolute-data", "absolute-postgres-data", "redis-data")

foreach ($volume in $volumes) {
    Write-Host "  Видалення volume: $volume" -ForegroundColor Yellow
    try {
        docker volume rm $volume 2>$null
        Write-Host "  ✅ $volume видалено" -ForegroundColor Green
    } catch {
        Write-Host "  ℹ️ $volume не існує або вже видалено" -ForegroundColor Gray
    }
}

# ==========================================
# 3. Створити нові volumes
# ==========================================
Write-Host ""
Write-Host "[3/6] 📦 Створення нових Docker volumes..." -ForegroundColor Cyan

foreach ($volume in $volumes) {
    Write-Host "  Створення volume: $volume" -ForegroundColor Yellow
    try {
        docker volume create $volume
        Write-Host "  ✅ $volume створено" -ForegroundColor Green
    } catch {
        Write-Host "  ❌ Помилка створення $volume`: $_" -ForegroundColor Red
    }
}

# ==========================================
# 4. Відновити volumes з бекапу
# ==========================================
Write-Host ""
Write-Host "[4/6] 📥 Відновлення Docker volumes з бекапу..." -ForegroundColor Cyan

$volumesBackupDir = Join-Path $BackupPath "volumes"

if (!(Test-Path $volumesBackupDir)) {
    Write-Host "❌ Directorія volumes не знайдена в бекапі: $volumesBackupDir" -ForegroundColor Red
    exit 1
}

foreach ($volume in $volumes) {
    $volumeBackupFile = Join-Path $volumesBackupDir "$volume.tar.gz"
    
    if (!(Test-Path $volumeBackupFile)) {
        Write-Host "  ⚠️ Бекап не знайдено: $volumeBackupFile" -ForegroundColor Yellow
        continue
    }
    
    Write-Host "  Відновлення: $volume" -ForegroundColor Yellow
    
    try {
        # Відновити volume з бекапу
        docker run --rm -v "${volume}:/volume" -v "${volumesBackupDir}:/backup" alpine tar xzf "/backup/${volume}.tar.gz" -C /volume
        
        Write-Host "  ✅ $volume відновлено" -ForegroundColor Green
    } catch {
        Write-Host "  ❌ Помилка відновлення $volume`: $_" -ForegroundColor Red
    }
}

# ==========================================
# 5. Завантажити Docker images
# ==========================================
Write-Host ""
Write-Host "[5/6] 📤 Завантаження Docker images з бекапу..." -ForegroundColor Cyan

$imagesBackupDir = Join-Path $BackupPath "images"

if (Test-Path $imagesBackupDir) {
    $imageFiles = Get-ChildItem $imagesBackupDir -Filter "*.tar"
    
    if ($imageFiles.Count -eq 0) {
        Write-Host "  ℹ️ Docker images не знайдено в бекапі" -ForegroundColor Gray
    } else {
        foreach ($imageFile in $imageFiles) {
            Write-Host "  Завантаження: $($imageFile.Name)" -ForegroundColor Yellow
            
            try {
                docker load -i $imageFile.FullName
                Write-Host "  ✅ $($imageFile.Name) завантажено" -ForegroundColor Green
            } catch {
                Write-Host "  ❌ Помилка завантаження $($imageFile.Name)`: $_" -ForegroundColor Red
            }
        }
    }
} else {
    Write-Host "  ℹ️ Directorія images не знайдена (буде використано локальні images)" -ForegroundColor Gray
}

# ==========================================
# 6. Запустити контейнери
# ==========================================
Write-Host ""
Write-Host "[6/6] 🚀 Запуск Docker контейнерів..." -ForegroundColor Cyan

# Відновити конфігурацію
$configBackupDir = Join-Path $BackupPath "config"
if (Test-Path $configBackupDir) {
    Write-Host "  Відновлення конфігурації..." -ForegroundColor Yellow
    
    $configFiles = Get-ChildItem $configBackupDir -File | Where-Object {$_.Name -like "*.yml" -or $_.Name -like "*.yaml" -or $_.Name -like "Dockerfile*" -or $_.Name -like ".env*"}
    
    foreach ($configFile in $configFiles) {
        $destPath = Join-Path $ProjectRoot $configFile.Name
        Copy-Item $configFile.FullName -Destination $destPath -Force
        Write-Host "  ✅ $($configFile.Name) відновлено" -ForegroundColor Green
    }
}

# Запустити контейнери
try {
    cd $ProjectRoot
    docker-compose up -d
    Write-Host "✅ Контейнери запущено" -ForegroundColor Green
} catch {
    Write-Host "❌ Помилка запуску контейнерів: $_" -ForegroundColor Red
    exit 1
}

# ==========================================
# Перевірка
# ==========================================
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "🔍 Перевірка стану контейнерів..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

Start-Sleep -Seconds 5

docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "✅ Відновлення завершено!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "💡 Корисні команди:" -ForegroundColor Yellow
Write-Host "  docker ps                    - Показати запущені контейнери" -ForegroundColor White
Write-Host "  docker-compose logs -f       - Переглянути логи" -ForegroundColor White
Write-Host "  docker-compose down          - Зупинити контейнери" -ForegroundColor White
Write-Host ""

# Перевірка здоров'я контейнерів
Write-Host "🏥 Стан здоров'я контейнерів:" -ForegroundColor Yellow
$containers = docker ps --format "{{.Names}}"

foreach ($container in $containers) {
    $health = docker inspect --format='{{if .State.Health}}{{.State.Status}}{{else}}no health check{{end}}' $container 2>$null
    Write-Host "  $container : $health" -ForegroundColor White
}

Write-Host ""
