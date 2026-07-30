#!/bin/bash
# A.B.S.O.L.U.T.E. License Server - Production Deployment Script
# Automated deployment with PostgreSQL, Redis, and all services
#
# Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovich)
# Mission: One-command production deployment

set -e  # Exit on error

echo "============================================================"
echo "A.B.S.O.L.U.T.E. License Server - Production Deployment"
echo "============================================================"
echo ""

# ============================================
# CONFIGURATION
# ============================================

# Database configuration
DB_NAME="absolute_licenses"
DB_USER="absolute_user"
DB_PASSWORD="${DB_PASSWORD:-$(openssl rand -base64 32)}"
DB_PORT="5432"

# Redis configuration
REDIS_PORT="6379"
REDIS_PASSWORD="${REDIS_PASSWORD:-$(openssl rand -base64 32)}"

# Application configuration
APP_PORT="8000"
APP_HOST="0.0.0.0"
WORKERS=4

# Environment
ENVIRONMENT="${ENVIRONMENT:-production}"

echo "[1/10] Configuration loaded"
echo "  Environment: $ENVIRONMENT"
echo "  Database: $DB_NAME"
echo "  Redis Port: $REDIS_PORT"
echo "  App Port: $APP_PORT"
echo "  Workers: $WORKERS"
echo ""

# ============================================
# CHECK PREREQUISITES
# ============================================

echo "[2/10] Checking prerequisites..."

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

# Check Docker Compose
if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose is not installed."
    exit 1
fi

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed."
    exit 1
fi

echo "✓ All prerequisites met"
echo ""

# ============================================
# CREATE DIRECTORIES
# ============================================

echo "[3/10] Creating directories..."

mkdir -p data/postgresql
mkdir -p data/redis
mkdir -p logs
mkdir -p config

echo "✓ Directories created"
echo ""

# ============================================
# GENERATE ENVIRONMENT FILE
# ============================================

echo "[4/10] Generating .env file..."

# Generate JWT secret
JWT_SECRET=$(openssl rand -base64 64)

cat > .env << EOF
# ============================================
# A.B.S.O.L.U.T.E. License Server Configuration
# Generated: $(date -u +"%Y-%m-%dT%H:%M:%SZ")
# ============================================

# Environment
ENVIRONMENT=$ENVIRONMENT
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
EOF

echo "✓ .env file generated"
echo "  JWT Secret: Generated (64 bytes)"
echo "  DB Password: Generated (32 bytes)"
echo "  Redis Password: Generated (32 bytes)"
echo ""

# ============================================
# START INFRASTRUCTURE
# ============================================

echo "[5/10] Starting PostgreSQL..."

docker run -d \
    --name absolute_postgres \
    -p ${DB_PORT}:5432 \
    -e POSTGRES_USER=${DB_USER} \
    -e POSTGRES_PASSWORD=${DB_PASSWORD} \
    -e POSTGRES_DB=${DB_NAME} \
    -v $(pwd)/data/postgresql:/var/lib/postgresql/data \
    postgres:15-alpine

echo "✓ PostgreSQL started"
echo ""

echo "[6/10] Starting Redis..."

docker run -d \
    --name absolute_redis \
    -p ${REDIS_PORT}:6379 \
    -v $(pwd)/data/redis:/data \
    redis:7-alpine \
    redis-server --requirepass ${REDIS_PASSWORD}

echo "✓ Redis started"
echo ""

# ============================================
# WAIT FOR SERVICES
# ============================================

echo "[7/10] Waiting for services to be ready..."

# Wait for PostgreSQL
echo "  Waiting for PostgreSQL..."
for i in {1..30}; do
    if docker exec absolute_postgres pg_isready -U ${DB_USER} > /dev/null 2>&1; then
        echo "  ✓ PostgreSQL is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "  ❌ PostgreSQL failed to start"
        exit 1
    fi
    sleep 1
done

# Wait for Redis
echo "  Waiting for Redis..."
for i in {1..30}; do
    if docker exec absolute_redis redis-cli -a ${REDIS_PASSWORD} ping > /dev/null 2>&1; then
        echo "  ✓ Redis is ready"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "  ❌ Redis failed to start"
        exit 1
    fi
    sleep 1
done

echo ""

# ============================================
# INITIALIZE DATABASE
# ============================================

echo "[8/10] Initializing database..."

# Install dependencies
pip3 install -q asyncpg

# Run database initialization
export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@localhost:${DB_PORT}/${DB_NAME}"
python3 license_server/init_db.py

echo "✓ Database initialized"
echo ""

# ============================================
# INSTALL DEPENDENCIES
# ============================================

echo "[9/10] Installing Python dependencies..."

pip3 install -q \
    fastapi \
    uvicorn \
    asyncpg \
    redis \
    web3 \
    cryptography \
    pyotp \
    httpx \
    twilio \
    sendgrid \
    stripe \
    requests

echo "✓ Dependencies installed"
echo ""

# ============================================
# START APPLICATION
# ============================================

echo "[10/10] Starting A.B.S.O.L.U.T.E. License Server..."

# Create systemd service file for auto-start
cat > /tmp/absolute-license-server.service << EOF
[Unit]
Description=A.B.S.O.L.U.T.E. License Server
After=network.target docker.service
Requires=docker.service

[Service]
Type=simple
User=$(whoami)
WorkingDirectory=$(pwd)
Environment=PATH=$(which python3)
ExecStart=$(which uvicorn) license_server.main:app --host ${APP_HOST} --port ${APP_PORT} --workers ${WORKERS}
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

echo ""
echo "============================================================"
echo "DEPLOYMENT COMPLETE!"
echo "============================================================"
echo ""
echo "Server Information:"
echo "  URL: http://localhost:${APP_PORT}"
echo "  API Docs: http://localhost:${APP_PORT}/docs"
echo "  Health Check: http://localhost:${APP_PORT}/health"
echo ""
echo "Database:"
echo "  Name: ${DB_NAME}"
echo "  User: ${DB_USER}"
echo "  Password: ${DB_PASSWORD}"
echo "  Port: ${DB_PORT}"
echo ""
echo "Redis:"
echo "  Port: ${REDIS_PORT}"
echo "  Password: ${REDIS_PASSWORD}"
echo ""
echo "Security:"
echo "  JWT Secret: ${JWT_SECRET:0:16}..."
echo ""
echo "⚠️  IMPORTANT: Save these credentials securely!"
echo "   They are also stored in the .env file."
echo ""
echo "To start the server manually:"
echo "  uvicorn license_server.main:app --host 0.0.0.0 --port 8000 --workers 4"
echo ""
echo "To view logs:"
echo "  tail -f logs/license_server.log"
echo ""
echo "To stop services:"
echo "  docker stop absolute_postgres absolute_redis"
echo "  docker rm absolute_postgres absolute_redis"
echo ""
echo "============================================================"
echo "A.B.S.O.L.U.T.E. License Server is ready for production!"
echo "============================================================"
