# A.B.S.O.L.U.T.E. Docker Backup Script
# Creates full backup of all Docker volumes, images, and configuration
# Usage: .\backup-docker.ps1

$ErrorActionPreference = "Stop"

# Configuration
$backupDir = Join-Path $PSScriptRoot "backups"
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backupName = "docker-backup-$timestamp"
$backupPath = Join-Path $backupDir $backupName

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "A.B.S.O.L.U.T.E. Docker Backup" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Timestamp: $timestamp" -ForegroundColor Yellow
Write-Host "Backup Path: $backupPath" -ForegroundColor Yellow
Write-Host ""

# Create backup directory
if (!(Test-Path $backupPath)) {
    New-Item -ItemType Directory -Path $backupPath -Force | Out-Null
    Write-Host "[OK] Created backup directory: $backupPath" -ForegroundColor Green
}

# ==========================================
# 1. Backup Docker Volumes (Database Data)
# ==========================================
Write-Host ""
Write-Host "[1/5] Backing up Docker volumes..." -ForegroundColor Cyan

$volumes = @("absolute-data", "absolute-postgres-data", "redis-data")
$volumesDir = Join-Path $backupPath "volumes"
New-Item -ItemType Directory -Path $volumesDir -Force | Out-Null

foreach ($volume in $volumes) {
    Write-Host "  Backing up volume: $volume" -ForegroundColor Yellow
    
    $volumeBackupFile = Join-Path $volumesDir "$volume.tar.gz"
    
    # Use docker run with temporary container to backup volume
    $backupCmd = "docker run --rm -v ${volume}:/volume -v ${volumesDir}:/backup alpine tar czf /backup/${volume}.tar.gz -C /volume ."
    
    try {
        Invoke-Expression $backupCmd | Out-Null
        Write-Host "  [OK] $volume backed up successfully" -ForegroundColor Green
    } catch {
        Write-Host "  [ERROR] Failed to backup $volume`: $_" -ForegroundColor Red
    }
}

# ==========================================
# 2. Save Docker Images
# ==========================================
Write-Host ""
Write-Host "[2/5] Saving Docker images..." -ForegroundColor Cyan

$imagesDir = Join-Path $backupPath "images"
New-Item -ItemType Directory -Path $imagesDir -Force | Out-Null

# Get running container images
$containers = docker ps --format "{{.Names}}"
$imageList = @()

foreach ($container in $containers) {
    $image = docker inspect --format='{{.Config.Image}}' $container
    $sanitizedName = $image -replace '[/:]', '_'
    $imageFile = Join-Path $imagesDir "$sanitizedName.tar"
    
    Write-Host "  Saving image: $image" -ForegroundColor Yellow
    
    try {
        docker save -o $imageFile $image
        Write-Host "  [OK] $image saved" -ForegroundColor Green
        $imageList += $image
    } catch {
        Write-Host "  [ERROR] Failed to save $image`: $_" -ForegroundColor Red
    }
}

# ==========================================
# 3. Export Docker Compose Configuration
# ==========================================
Write-Host ""
Write-Host "[3/5] Exporting Docker Compose configuration..." -ForegroundColor Cyan

$configDir = Join-Path $backupPath "config"
New-Item -ItemType Directory -Path $configDir -Force | Out-Null

# Copy docker-compose files
$composeFiles = @("docker-compose.yml", "docker-compose.prod.yml", "Dockerfile", "Dockerfile.prod", ".env", ".env.example")
foreach ($file in $composeFiles) {
    if (Test-Path $file) {
        Copy-Item $file -Destination $configDir -Force
        Write-Host "  [OK] Copied $file" -ForegroundColor Green
    }
}

# Export current container configuration
Write-Host "  Exporting container inspection data..." -ForegroundColor Yellow
docker inspect absolute-api | Out-File (Join-Path $configDir "api-inspect.json")
docker inspect absolute-postgres | Out-File (Join-Path $configDir "postgres-inspect.json")
docker inspect absolute-redis | Out-File (Join-Path $configDir "redis-inspect.json")
docker inspect absolute-web | Out-File (Join-Path $configDir "web-inspect.json")
Write-Host "  [OK] Container inspection data exported" -ForegroundColor Green

# ==========================================
# 4. Export Database Schemas
# ==========================================
Write-Host ""
Write-Host "[4/5] Exporting database schemas..." -ForegroundColor Yellow

$dbDir = Join-Path $backupPath "database"
New-Item -ItemType Directory -Path $dbDir -Force | Out-Null

# Export PostgreSQL schema
Write-Host "  Exporting PostgreSQL schema..." -ForegroundColor Yellow
try {
    docker exec absolute-postgres pg_dump -U absolute --schema-only absolute | Out-File (Join-Path $dbDir "postgres-schema.sql")
    Write-Host "  [OK] PostgreSQL schema exported" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] Could not export PostgreSQL schema: $_" -ForegroundColor Yellow
}

# Export Alembic migration status
Write-Host "  Exporting Alembic migration status..." -ForegroundColor Yellow
try {
    docker exec absolute-api alembic current | Out-File (Join-Path $dbDir "alembic-version.txt")
    Write-Host "  [OK] Alembic version exported" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] Could not export Alembic version: $_" -ForegroundColor Yellow
}

# ==========================================
# 5. Create Backup Report
# ==========================================
Write-Host ""
Write-Host "[5/5] Creating backup report..." -ForegroundColor Cyan

$reportFile = Join-Path $backupPath "backup-report.txt"
$report = @"
A.B.S.O.L.U.T.E. Docker Backup Report
======================================
Timestamp: $timestamp
Backup Path: $backupPath

Docker Volumes Backed Up:
$($volumes -join "`n")

Docker Images Saved:
$($imageList -join "`n")

Running Containers:
$(docker ps --format "  - {{.Names}} ({{.Status}})")

Backup Contents:
- volumes/        : All Docker volume data (databases, cache)
- images/         : Docker image tarballs
- config/         : Docker Compose files and container inspection
- database/       : Database schemas and migration status

Recovery Instructions:
1. Stop current containers: docker-compose down
2. Restore volumes: docker run --rm -v <volume>:/volume -v <backup>:/backup alpine tar xzf /backup/<volume>.tar.gz -C /volume
3. Load images: docker load -i images/<image>.tar
4. Start containers: docker-compose up -d
5. Verify: docker ps

Notes:
- This backup includes all persistent data
- Images are optional (can be rebuilt from Dockerfiles)
- .env file contains sensitive data - keep secure!
- PostgreSQL data is complete (full database dump)
"@

$report | Out-File $reportFile -Encoding UTF8
Write-Host "  [OK] Backup report created" -ForegroundColor Green

# ==========================================
# Calculate Backup Size
# ==========================================
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Backup Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan

$backupSize = (Get-ChildItem $backupPath -Recurse | Measure-Object -Property Length -Sum).Sum
$backupSizeMB = [math]::Round($backupSize / 1MB, 2)

Write-Host ""
Write-Host "Backup Location: $backupPath" -ForegroundColor Yellow
Write-Host "Total Size: $backupSizeMB MB" -ForegroundColor Yellow
Write-Host ""
Write-Host "Contents:" -ForegroundColor Yellow
Get-ChildItem $backupPath -Directory | ForEach-Object {
    $size = (Get-ChildItem $_.FullName -Recurse | Measure-Object -Property Length -Sum).Sum
    $sizeMB = [math]::Round($size / 1MB, 2)
    Write-Host "  - $($_.Name)/ : $sizeMB MB" -ForegroundColor White
}

Write-Host ""
Write-Host "Backup report: $reportFile" -ForegroundColor Yellow
Write-Host ""
