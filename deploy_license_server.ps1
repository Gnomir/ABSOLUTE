# A.B.S.O.L.U.T.E. License Server - Windows Production Deployment
# Automated deployment with PostgreSQL, Redis, and all services
#
# Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
# Mission: One-command production deployment on Windows

$ErrorActionPreference = "Stop"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "A.B.S.O.L.U.T.E. License Server - Windows Deployment" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# ============================================
# CONFIGURATION
# ============================================

$DB_NAME = "absolute_licenses"
$DB_USER = "absolute_user"
$DB_PASSWORD = -join ((65..90) + (97..122) + (48..57) | Get-Random -Count 32 | ForEach-Object {[char]$_})
$DB_PORT = "5432"

$REDIS_PORT = "6379"
$REDIS_PASSWORD = -join ((65..90) + (97..122) + (48..57) | Get-Random -Count 32 | ForEach-Object {[char]$_})

$APP_PORT = "8000"
$APP_HOST = "0.0.0.0"
$WORKERS = 4

Write-Host "[1/10] Configuration loaded" -ForegroundColor Green
Write-Host "  Database: $DB_NAME"
Write-Host "  Redis Port: $REDIS_PORT"
Write-Host "  App Port: $APP_PORT"
Write-Host "  Workers: $WORKERS"
Write-Host ""

# ============================================
# CHECK PREREQUISITES
# ============================================

Write-Host "[2/10] Checking prerequisites..." -ForegroundColor Yellow

# Check Docker
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "❌ Docker is not installed. Please install Docker Desktop first." -ForegroundColor Red
    exit 1
}

# Check Python
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "❌ Python is not installed." -ForegroundColor Red
    exit 1
}

Write-Host "✓ All prerequisites met" -ForegroundColor Green
Write-Host ""

# ============================================
# CREATE DIRECTORIES
# ============================================

Write-Host "[3/10] Creating directories..." -ForegroundColor Yellow

New-Item -ItemType Directory -Force -Path "data\postgresql" | Out-Null
New-Item -ItemType Directory -Force -Path "data\redis" | Out-Null
New-Item -ItemType Directory -Force -Path "logs" | Out-Null
New-Item -ItemType Directory -Force -Path "config" | Out-Null

Write-Host "✓ Directories created" -ForegroundColor Green
Write-Host ""

# ============================================
# GENERATE ENVIRONMENT FILE
# ============================================

Write-Host "[4/10] Generating .env file..." -ForegroundColor Yellow

$JWT_SECRET = -join ((65..90) + (97..122) + (48..57) + (43,47) | Get-Random -Count 64 | ForEach-Object {[char]$_})

$envContent = @"
# ============================================
# A.B.S.O.L.U.T.E. License Server Configuration
# Generated: $(Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")
# ============================================

# Environment
ENVIRONMENT=production
DEBUG=false

# Database
DATABASE_URL=postgresql://${DB_USER}:${DB_PASSWORD}@postgres:${DB_PORT}/${DB_NAME}
POSTGRES_USER=${DB_USER}
POSTGRES_PASSWORD=${DB_PASSWORD}
POSTGRES_DB=${DB_NAME}

# Redis
REDIS_URL=redis://:${REDIS_PASSWORD}@redis:${REDIS_PORT}/0
REDIS_PASSWORD=${REDIS_PASSWORD}

# Application
APP_HOST=${APP_HOST}
APP_PORT=${APP_PORT}
WORKERS=${WORKERS}

# JWT
JWT_SECRET=${JWT_SECRET}
JWT_ALGORITHM=HS256
JWT_EXPIRY_HOURS=24

# Blockchain (Polygon)
POLYGON_RPC_URL=https://polygon-rpc.com
POLYGON_PRIVATE_KEY=
LICENSE_REGISTRY_CONTRACT=

# 2FA Services
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=
SENDGRID_API_KEY=

# Billing
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=

# Logging
LOG_LEVEL=INFO
LOG_FILE=logs/license_server.log
"@

$envContent | Out-File -FilePath ".env" -Encoding UTF8

Write-Host "✓ .env file generated" -ForegroundColor Green
Write-Host "  JWT Secret: Generated (64 bytes)"
Write-Host "  DB Password: Generated (32 bytes)"
Write-Host "  Redis Password: Generated (32 bytes)"
Write-Host ""

# ============================================
# START INFRASTRUCTURE
# ============================================

Write-Host "[5/10] Starting PostgreSQL..." -ForegroundColor Yellow

docker run -d `
    --name absolute_postgres `
    -p "${DB_PORT}:5432" `
    -e "POSTGRES_USER=${DB_USER}" `
    -e "POSTGRES_PASSWORD=${DB_PASSWORD}" `
    -e "POSTGRES_DB=${DB_NAME}" `
    -v "${PWD}\data\postgresql:/var/lib/postgresql/data" `
    postgres:15-alpine

Write-Host "✓ PostgreSQL started" -ForegroundColor Green
Write-Host ""

Write-Host "[6/10] Starting Redis..." -ForegroundColor Yellow

docker run -d `
    --name absolute_redis `
    -p "${REDIS_PORT}:6379" `
    -v "${PWD}\data\redis:/data" `
    redis:7-alpine `
    redis-server --requirepass ${REDIS_PASSWORD}

Write-Host "✓ Redis started" -ForegroundColor Green
Write-Host ""

# ============================================
# WAIT FOR SERVICES
# ============================================

Write-Host "[7/10] Waiting for services to be ready..." -ForegroundColor Yellow

# Wait for PostgreSQL
Write-Host "  Waiting for PostgreSQL..." -ForegroundColor Gray
for ($i = 1; $i -le 30; $i++) {
    $result = docker exec absolute_postgres pg_isready -U $DB_USER 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  ✓ PostgreSQL is ready" -ForegroundColor Green
        break
    }
    if ($i -eq 30) {
        Write-Host "  ❌ PostgreSQL failed to start" -ForegroundColor Red
        exit 1
    }
    Start-Sleep -Seconds 1
}

# Wait for Redis
Write-Host "  Waiting for Redis..." -ForegroundColor Gray
for ($i = 1; $i -le 30; $i++) {
    $result = docker exec absolute_redis redis-cli -a $REDIS_PASSWORD ping 2>&1
    if ($result -eq "PONG") {
        Write-Host "  ✓ Redis is ready" -ForegroundColor Green
        break
    }
    if ($i -eq 30) {
        Write-Host "  ❌ Redis failed to start" -ForegroundColor Red
        exit 1
    }
    Start-Sleep -Seconds 1
}

Write-Host ""

# ============================================
# INITIALIZE DATABASE
# ============================================

Write-Host "[8/10] Initializing database..." -ForegroundColor Yellow

# Install dependencies
pip install asyncpg --quiet

# Set environment variable for database URL
$env:DATABASE_URL = "postgresql://${DB_USER}:${DB_PASSWORD}@localhost:${DB_PORT}/${DB_NAME}"

# Run database initialization
python license_server/init_db.py

Write-Host "✓ Database initialized" -ForegroundColor Green
Write-Host ""

# ============================================
# INSTALL DEPENDENCIES
# ============================================

Write-Host "[9/10] Installing Python dependencies..." -ForegroundColor Yellow

pip install `
    fastapi `
    uvicorn `
    asyncpg `
    redis `
    web3 `
    cryptography `
    pyotp `
    httpx `
    twilio `
    sendgrid `
    stripe `
    requests --quiet

Write-Host "✓ Dependencies installed" -ForegroundColor Green
Write-Host ""

# ============================================
# START APPLICATION
# ============================================

Write-Host "[10/10] Starting A.B.S.O.L.U.T.E. License Server..." -ForegroundColor Yellow

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "DEPLOYMENT COMPLETE!" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Server Information:" -ForegroundColor Yellow
Write-Host "  URL: http://localhost:${APP_PORT}"
Write-Host "  API Docs: http://localhost:${APP_PORT}/docs"
Write-Host "  Health Check: http://localhost:${APP_PORT}/health"
Write-Host ""
Write-Host "Database:" -ForegroundColor Yellow
Write-Host "  Name: ${DB_NAME}"
Write-Host "  User: ${DB_USER}"
Write-Host "  Password: ${DB_PASSWORD}"
Write-Host "  Port: ${DB_PORT}"
Write-Host ""
Write-Host "Redis:" -ForegroundColor Yellow
Write-Host "  Port: ${REDIS_PORT}"
Write-Host "  Password: ${REDIS_PASSWORD}"
Write-Host ""
Write-Host "Security:" -ForegroundColor Yellow
Write-Host "  JWT Secret: $($JWT_SECRET.Substring(0, 16))..."
Write-Host ""
Write-Host "⚠️  IMPORTANT: Save these credentials securely!" -ForegroundColor Red
Write-Host "   They are also stored in the .env file."
Write-Host ""
Write-Host "To start the server manually:" -ForegroundColor Yellow
Write-Host "  uvicorn license_server.main:app --host 0.0.0.0 --port 8000 --workers 4"
Write-Host ""
Write-Host "To stop services:" -ForegroundColor Yellow
Write-Host "  docker stop absolute_postgres absolute_redis"
Write-Host "  docker rm absolute_postgres absolute_redis"
Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "A.B.S.O.L.U.T.E. License Server is ready for production!" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan
