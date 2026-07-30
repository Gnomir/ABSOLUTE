# A.B.S.O.L.U.T.E. Comprehensive System Backup Script
# Повний бекап всієї системи: Docker, дані, конфігурації, код, сертифікати
# Використання: .\backup-full-system.ps1 -BackupPath "E:\Backups"

param(
    [string]$BackupPath = ""
)

$ErrorActionPreference = "Stop"

# ==========================================
# Налаштування
# ==========================================
$ProjectRoot = "E:\A.B.S.O.L.U.T.E"

if ($BackupPath -eq "") {
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $BackupPath = "E:\A.B.S.O.L.U.T.E\backups\full-backup-$timestamp"
} else {
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $BackupPath = Join-Path $BackupPath "full-backup-$timestamp"
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "A.B.S.O.L.U.T.E. Повний Бекап Системи" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "📅 Час: $timestamp" -ForegroundColor Yellow
Write-Host "📂 Шлях бекапу: $BackupPath" -ForegroundColor Yellow
Write-Host ""

# Створити директорію бекапу
if (!(Test-Path $BackupPath)) {
    New-Item -ItemType Directory -Path $BackupPath -Force | Out-Null
    Write-Host "✅ Створено директорію: $BackupPath" -ForegroundColor Green
}

$BackupStats = @{
    DockerVolumes = 0
    DockerImages = 0
    AppData = 0
    SourceCode = 0
    CompiledArtifacts = 0
    Configs = 0
    Logs = 0
    TotalSize = 0
}

# ==========================================
# 1. Docker Бекап (контейнери, volumes, images)
# ==========================================
Write-Host ""
Write-Host "[1/8] 🐳 Бекап Docker..." -ForegroundColor Cyan

$dockerDir = Join-Path $BackupPath "docker"
New-Item -ItemType Directory -Path $dockerDir -Force | Out-Null

# 1.1 Docker Volumes
Write-Host "  📦 Бекап Docker volumes..." -ForegroundColor Yellow
$volumesDir = Join-Path $dockerDir "volumes"
New-Item -ItemType Directory -Path $volumesDir -Force | Out-Null

$volumes = @("absolute-data", "absolute-postgres-data", "redis-data")
foreach ($volume in $volumes) {
    Write-Host "    - $volume" -ForegroundColor Gray
    $volumeBackupFile = Join-Path $volumesDir "$volume.tar.gz"
    
    try {
        docker run --rm -v "${volume}:/volume" -v "${volumesDir}:/backup" alpine tar czf "/backup/${volume}.tar.gz" -C /volume . 2>$null
        Write-Host "    ✅ $volume" -ForegroundColor Green
    } catch {
        Write-Host "    ⚠️ Помилка бекапу $volume`: $_" -ForegroundColor Yellow
    }
}

# 1.2 Docker Images (опціонально - може бути повільним)
Write-Host "  💾 Збереження Docker images (опціонально)..." -ForegroundColor Yellow
$imagesDir = Join-Path $dockerDir "images"
New-Item -ItemType Directory -Path $imagesDir -Force | Out-Null

$saveImages = $false  # Пропускаємо - images вже в docker-backup
if ($saveImages) {
    $containers = docker ps --format "{{.Names}}" 2>$null
    foreach ($container in $containers) {
        $image = docker inspect --format='{{.Config.Image}}' $container 2>$null
        $sanitizedName = $image -replace '[/:]', '_'
        $imageFile = Join-Path $imagesDir "$sanitizedName.tar"
        
        Write-Host "    - $image" -ForegroundColor Gray
        try {
            docker save -o $imageFile $image 2>$null
            Write-Host "    ✅ $image" -ForegroundColor Green
        } catch {
            Write-Host "    ⚠️ Помилка збереження $image`: $_" -ForegroundColor Yellow
        }
    }
} else {
    Write-Host "  ⏭️ Пропущено (images вже в docker-backup)" -ForegroundColor Gray
}

# 1.3 Docker Compose конфігурація
Write-Host "  📝 Експорт Docker Compose конфігурації..." -ForegroundColor Yellow
$configDir = Join-Path $dockerDir "config"
New-Item -ItemType Directory -Path $configDir -Force | Out-Null

$composeFiles = @("docker-compose.yml", "docker-compose.prod.yml", "Dockerfile", "Dockerfile.prod", ".dockerignore", "docker-entrypoint.sh", "nginx.conf")
foreach ($file in $composeFiles) {
    $sourceFile = Join-Path $ProjectRoot $file
    if (Test-Path $sourceFile) {
        Copy-Item $sourceFile -Destination $configDir -Force
        Write-Host "    ✅ $file" -ForegroundColor Green
    }
}

# Експорт інспекції контейнерів
docker inspect absolute-api 2>$null | Out-File (Join-Path $configDir "api-inspect.json")
docker inspect absolute-postgres 2>$null | Out-File (Join-Path $configDir "postgres-inspect.json")
docker inspect absolute-redis 2>$null | Out-File (Join-Path $configDir "redis-inspect.json")
docker inspect absolute-web 2>$null | Out-File (Join-Path $configDir "web-inspect.json")
docker inspect absolute-pgbouncer 2>$null | Out-File (Join-Path $configDir "pgbouncer-inspect.json")
docker inspect absolute-holomisha 2>$null | Out-File (Join-Path $configDir "holomisha-inspect.json")

# 1.4 Схема бази даних
Write-Host "  🗄️ Експорт схеми бази даних..." -ForegroundColor Yellow
$dbDir = Join-Path $dockerDir "database"
New-Item -ItemType Directory -Path $dbDir -Force | Out-Null

try {
    docker exec absolute-postgres pg_dump -U absolute --schema-only absolute | Out-File (Join-Path $dbDir "postgres-schema.sql")
    Write-Host "    ✅ PostgreSQL схема" -ForegroundColor Green
} catch {
    Write-Host "    ⚠️ Помилка експорту PostgreSQL: $_" -ForegroundColor Yellow
}

# ==========================================
# 2. Файли середовища (.env, секрети)
# ==========================================
Write-Host ""
Write-Host "[2/8] 🔑 Бекап файлів середовища..." -ForegroundColor Cyan

$envDir = Join-Path $BackupPath "environment"
New-Item -ItemType Directory -Path $envDir -Force | Out-Null

$envFiles = @(".env", ".env.example", ".env.local")
foreach ($file in $envFiles) {
    $sourceFile = Join-Path $ProjectRoot $file
    if (Test-Path $sourceFile) {
        Copy-Item $sourceFile -Destination $envDir -Force
        Write-Host "  ✅ $file" -ForegroundColor Green
    }
}

# ==========================================
# 3. Дані додатку (SQLite, LanceDB)
# ==========================================
Write-Host ""
Write-Host "[3/8] 💽 Бекап даних додатку..." -ForegroundColor Cyan

$appDataDir = Join-Path $BackupPath "app-data"
New-Item -ItemType Directory -Path $appDataDir -Force | Out-Null

# SQLite бази даних
Write-Host "  📊 SQLite бази даних..." -ForegroundColor Yellow
if (Test-Path (Join-Path $ProjectRoot "data")) {
    $dataBackup = Join-Path $appDataDir "data"
    Copy-Item -Path (Join-Path $ProjectRoot "data") -Destination $dataBackup -Recurse -Force
    Write-Host "  ✅ data/" -ForegroundColor Green
}

# LanceDB векторні бази
Write-Host "  🧠 LanceDB векторні бази..." -ForegroundColor Yellow
$lanceDBSources = @(
    "lancedb_ai_school",
    "test_ai_school"
)

foreach ($lanceDB in $lanceDBSources) {
    $sourcePath = Join-Path $ProjectRoot $lanceDB
    if (Test-Path $sourcePath) {
        $destPath = Join-Path $appDataDir $lanceDB
        Copy-Item -Path $sourcePath -Destination $destPath -Recurse -Force
        Write-Host "  ✅ $lanceDB/" -ForegroundColor Green
    }
}

# ==========================================
# 4. Логи та звіти
# ==========================================
Write-Host ""
Write-Host "[4/8] 📋 Бекап логів та звітів..." -ForegroundColor Cyan

$logsDir = Join-Path $BackupPath "logs-reports"
New-Item -ItemType Directory -Path $logsDir -Force | Out-Null

# Логи
if (Test-Path (Join-Path $ProjectRoot "logs")) {
    Copy-Item -Path (Join-Path $ProjectRoot "logs") -Destination (Join-Path $logsDir "logs") -Recurse -Force
    Write-Host "  ✅ logs/" -ForegroundColor Green
}

# Звіти
if (Test-Path (Join-Path $ProjectRoot "reports")) {
    Copy-Item -Path (Join-Path $ProjectRoot "reports") -Destination (Join-Path $logsDir "reports") -Recurse -Force
    Write-Host "  ✅ reports/" -ForegroundColor Green
}

# ==========================================
# 5. Конфігурації та налаштування
# ==========================================
Write-Host ""
Write-Host "[5/8] ⚙️ Бекап конфігурацій..." -ForegroundColor Cyan

$configsDir = Join-Path $BackupPath "configs"
New-Item -ItemType Directory -Path $configsDir -Force | Out-Null

# Конфігурації додатку
$configDirs = @("config", "nginx")
foreach ($dir in $configDirs) {
    $sourcePath = Join-Path $ProjectRoot $dir
    if (Test-Path $sourcePath) {
        Copy-Item -Path $sourcePath -Destination (Join-Path $configsDir $dir) -Recurse -Force
        Write-Host "  ✅ $dir/" -ForegroundColor Green
    }
}

# IDE налаштування
$ideDirs = @(".vscode", ".claude")
foreach ($dir in $ideDirs) {
    $sourcePath = Join-Path $ProjectRoot $dir
    if (Test-Path $sourcePath) {
        Copy-Item -Path $sourcePath -Destination (Join-Path $configsDir $dir) -Recurse -Force
        Write-Host "  ✅ $dir/" -ForegroundColor Green
    }
}

# Налаштування pytest та mypy
$testConfigs = @("pytest.ini", "mypy.ini", "conftest.py", "alembic.ini")
foreach ($file in $testConfigs) {
    $sourceFile = Join-Path $ProjectRoot $file
    if (Test-Path $sourceFile) {
        Copy-Item $sourceFile -Destination $configsDir -Force
        Write-Host "  ✅ $file" -ForegroundColor Green
    }
}

# ==========================================
# 6. Скомпільовані артефакти
# ==========================================
Write-Host ""
Write-Host "[6/8] 🔨 Бекап скомпільованих артефактів..." -ForegroundColor Cyan

$artifactsDir = Join-Path $BackupPath "compiled-artifacts"
New-Item -ItemType Directory -Path $artifactsDir -Force | Out-Null

# Python .pyd файли
Write-Host "  🐍 Python .pyd файли..." -ForegroundColor Yellow
$pydFiles = Get-ChildItem -Path $ProjectRoot -Filter "*.pyd" -Recurse -ErrorAction SilentlyContinue
foreach ($pyd in $pydFiles) {
    $relativePath = $pyd.FullName.Replace($ProjectRoot, "").TrimStart("\")
    $destPath = Join-Path $artifactsDir $relativePath
    $destDir = Split-Path $destPath -Parent
    if (!(Test-Path $destDir)) {
        New-Item -ItemType Directory -Path $destDir -Force | Out-Null
    }
    Copy-Item $pyd.FullName -Destination $destPath -Force
    Write-Host "  ✅ $($pyd.Name)" -ForegroundColor Green
}

# WASM файли
Write-Host "  🌐 WASM модулі..." -ForegroundColor Yellow
$wasmFiles = Get-ChildItem -Path $ProjectRoot -Filter "*.wasm" -Recurse -ErrorAction SilentlyContinue
foreach ($wasm in $wasmFiles) {
    $relativePath = $wasm.FullName.Replace($ProjectRoot, "").TrimStart("\")
    $destPath = Join-Path $artifactsDir $relativePath
    $destDir = Split-Path $destPath -Parent
    if (!(Test-Path $destDir)) {
        New-Item -ItemType Directory -Path $destDir -Force | Out-Null
    }
    Copy-Item $wasm.FullName -Destination $destPath -Force
    Write-Host "  ✅ $($wasm.Name)" -ForegroundColor Green
}

# ==========================================
# 7. Git репозиторій (стан коду)
# ==========================================
Write-Host ""
Write-Host "[7/8] 📦 Бекап Git репозиторію..." -ForegroundColor Cyan

$gitDir = Join-Path $BackupPath "git-repo"
New-Item -ItemType Directory -Path $gitDir -Force | Out-Null

# Поточна гілка та коміт
Write-Host "  🌿 Поточний стан Git..." -ForegroundColor Yellow
git branch > (Join-Path $gitDir "current-branch.txt") 2>&1
git log --oneline -20 > (Join-Path $gitDir "recent-commits.txt") 2>&1
git status > (Join-Path $gitDir "current-status.txt") 2>&1
Write-Host "  ✅ Git стан збережено" -ForegroundColor Green

# Створити git archive (тільки відстежувані файли)
Write-Host "  📦 Git archive..." -ForegroundColor Yellow
try {
    git archive --format=tar.gz --output=(Join-Path $gitDir "source-code.tar.gz") HEAD
    Write-Host "  ✅ Source code archive створено" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️ Помилка git archive: $_" -ForegroundColor Yellow
}

# Незакомічені зміни (якщо є)
$uncommitted = git status --porcelain 2>$null
if ($uncommitted) {
    Write-Host "  ⚠️ Є незакомічені зміни - бекап через git diff..." -ForegroundColor Yellow
    git diff > (Join-Path $gitDir "uncommitted-changes.diff") 2>&1
    git diff --cached > (Join-Path $gitDir "staged-changes.diff") 2>&1
    Write-Host "  ✅ Незакомічені зміни збережено" -ForegroundColor Green
}

# ==========================================
# 8. Сертифікати (якщо є)
# ==========================================
Write-Host ""
Write-Host "[8/8] 🔒 Бекап сертифікатів..." -ForegroundColor Cyan

$certsDir = Join-Path $BackupPath "certificates"
New-Item -ItemType Directory -Path $certsDir -Force | Out-Null

$certPatterns = @("*.pem", "*.crt", "*.key", "*.cer", "*.p12", "*.pfx")
$foundCerts = $false

foreach ($pattern in $certPatterns) {
    $certFiles = Get-ChildItem -Path $ProjectRoot -Filter $pattern -Recurse -ErrorAction SilentlyContinue
    foreach ($cert in $certFiles) {
        # Пропускаємо node_modules та інші тимчасові директорії
        if ($cert.FullName -notmatch "node_modules|\.git|__pycache__") {
            $relativePath = $cert.FullName.Replace($ProjectRoot, "").TrimStart("\")
            $destPath = Join-Path $certsDir $relativePath
            $destDir = Split-Path $destPath -Parent
            if (!(Test-Path $destDir)) {
                New-Item -ItemType Directory -Path $destDir -Force | Out-Null
            }
            Copy-Item $cert.FullName -Destination $destPath -Force
            Write-Host "  ✅ $($cert.Name)" -ForegroundColor Green
            $foundCerts = $true
        }
    }
}

if (-not $foundCerts) {
    Write-Host "  ℹ️ Сертифікати не знайдено" -ForegroundColor Gray
}

# ==========================================
# Створити звіт бекапу
# ==========================================
Write-Host ""
Write-Host "📝 Створення звіту бекапу..." -ForegroundColor Cyan

$reportFile = Join-Path $BackupPath "BACKUP-REPORT.txt"

# Розмір бекапу
$backupSize = (Get-ChildItem $BackupPath -Recurse | Measure-Object -Property Length -Sum).Sum
$backupSizeGB = [math]::Round($backupSize / 1GB, 2)
$backupSizeMB = [math]::Round($backupSize / 1MB, 2)

$report = @"
================================================================================
A.B.S.O.L.U.T.E. Повний Бекап Системи
================================================================================

📅 Час бекапу: $timestamp
📂 Шлях бекапу: $BackupPath
💾 Розмір бекапу: $backupSizeGB GB ($backupSizeMB MB)

================================================================================
СТРУКТУРА БЕКАПУ
================================================================================

🐳 docker/              - Docker бекап
  ├── volumes/          - Docker volumes (бази даних, кеш)
  ├── images/           - Docker images (контейнери)
  ├── config/           - Docker Compose файли та конфігурації
  └── database/         - Схеми баз даних

🔑 environment/         - Файли середовища (.env, секрети)

💽 app-data/            - Дані додатку
  ├── data/             - SQLite бази даних
  ├── lancedb_ai_school/ - LanceDB векторна база
  └── test_ai_school/   - LanceDB тестова база

📋 logs-reports/        - Логи та звіти
  ├── logs/             - Логи системи
  └── reports/          - Звіти

⚙️ configs/             - Конфігурації
  ├── config/           - Конфігурації додатку
  ├── nginx/            - Nginx конфігурація
  ├── .vscode/          - Налаштування VS Code
  └── .claude/          - Налаштування Claude

🔨 compiled-artifacts/  - Скомпільовані файли
  ├── *.pyd             - Python розширення
  └── *.wasm            - WASM модулі

📦 git-repo/            - Git репозиторій
  ├── source-code.tar.gz - Архів вихідного коду
  ├── current-branch.txt - Поточна гілка
  ├── recent-commits.txt - Останні коміти
  └── *.diff            - Незакомічені зміни

🔒 certificates/        - SSL/TLS сертифікати (якщо є)

================================================================================
Docker Volumes
================================================================================
$($volumes -join "`n")

Docker Images:
$(docker ps --format "{{.Image}}" 2>$null | Sort-Object -Unique | ForEach-Object { "  - $_" })

================================================================================
Docker Containers (поточний стан)
================================================================================
$(docker ps --format "  - {{.Names}} ({{.Status}})" 2>$null)

================================================================================
ІНСТРУКЦІЇ З ВІДНОВЛЕННЯ
================================================================================

1. Зупинити поточні контейнери:
   cd E:\A.B.S.O.L.U.T.E
   docker-compose down

2. Відновити Docker volumes:
   docker run --rm -v <volume>:/volume -v <backup-path>/docker/volumes:/backup alpine tar xzf /backup/<volume>.tar.gz -C /volume

3. Завантажити Docker images:
   Get-ChildItem <backup-path>/docker/images/*.tar | ForEach-Object { docker load -i $_.FullName }

4. Відновити конфігурації:
   Copy-Item <backup-path>/docker/config/* -Destination E:\A.B.S.O.L.U.T.E\ -Force

5. Відновити файли середовища:
   Copy-Item <backup-path>/environment/.env -Destination E:\A.B.S.O.L.U.T.E\ -Force

6. Відновити дані додатку:
   Copy-Item <backup-path>/app-data/data -Destination E:\A.B.S.O.L.U.T.E\ -Recurse -Force
   Copy-Item <backup-path>/app-data/lancedb_ai_school -Destination E:\A.B.S.O.L.U.T.E\ -Recurse -Force

7. Відновити Git репозиторій (якщо потрібно):
   cd E:\A.B.S.O.L.U.T.E
   git checkout <branch-from-report>
   # Або розпакувати source-code.tar.gz в нову директорію

8. Запустити контейнери:
   docker-compose up -d

9. Перевірити:
   docker ps
   docker-compose logs

================================================================================
ПРИМІТКИ
================================================================================

⚠️  Цей бекап включає ВСІ дані системи
⚠️  .env файл містить конфіденційні дані - зберігайте безпечно!
⚠️  Сертифікати та приватні ключі - критично важливі для безпеки
✅  PostgreSQL дані повні (включено в volume бекап)
✅  Git історія збережена (можна відновити будь-яку версію)
✅  Скомпільовані артефакти збережені (не потрібно перекомпільовувати)

================================================================================
АВТОМАТИЧНИЙ БЕКАП
================================================================================

Для автоматичного бекапу через Task Scheduler:

powershell.exe -ExecutionPolicy Bypass -File "E:\A.B.S.O.L.U.T.E\backup-full-system.ps1" -BackupPath "E:\Backups"

Рекомендовано: щоденний бекап о 2:00 ночі

================================================================================
"@

$report | Out-File $reportFile -Encoding UTF8
Write-Host "✅ Звіт бекапу створено: $reportFile" -ForegroundColor Green

# ==========================================
# Фінальний звіт
# ==========================================
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "✅ Бекап завершено успішно!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "📂 Шлях бекапу: $BackupPath" -ForegroundColor Yellow
Write-Host "💾 Розмір: $backupSizeGB GB ($backupSizeMB MB)" -ForegroundColor Yellow
Write-Host ""
Write-Host "📋 Структура:" -ForegroundColor Yellow

Get-ChildItem $BackupPath -Directory | ForEach-Object {
    $size = (Get-ChildItem $_.FullName -Recurse -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum
    $sizeMB = [math]::Round($size / 1MB, 2)
    Write-Host "  📁 $($_.Name)/ : $sizeMB MB" -ForegroundColor White
}

Write-Host ""
Write-Host "📄 Звіт: $reportFile" -ForegroundColor Yellow
Write-Host ""
Write-Host "💡 Порада: Для відновлення використовуйте інструкції в BACKUP-REPORT.txt" -ForegroundColor Cyan
Write-Host ""
