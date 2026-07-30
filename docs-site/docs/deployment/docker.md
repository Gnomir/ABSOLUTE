# Docker Deployment Guide

Complete guide to deploying A.B.S.O.L.U.T.E. with Docker and Docker Compose.

---

## Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- 4GB RAM minimum (8GB recommended)
- 20GB disk space
- Python 3.11+ (for local development)

---

## Quick Start

### 1. Clone Repository

```bash
git clone https://github.com/your-org/A.B.S.O.L.U.T.E.git
cd A.B.S.O.L.U.T.E
```

### 2. Configure Environment

```bash
cp .env.example .env
nano .env  # Edit configuration
```

**Essential environment variables:**

```bash
# Database
DATABASE_URL=postgresql+asyncpg://absolute:password@postgres:5432/absolute_db

# Redis
REDIS_URL=redis://redis:6379/0

# Security
SECRET_KEY=your-super-secret-key-change-in-production
CSRF_SECRET_KEY=your-csrf-secret-key

# License
LICENSE_SERVER_URL=https://license.absolute-quantum.com

# Optional
LOG_LEVEL=info  # debug, info, warning, error
WORKERS=4       # Number of worker processes
```

### 3. Start Services

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f api

# Check health
curl http://localhost:8000/health
```

### 4. Verify Deployment

```bash
# Health check
curl http://localhost:8000/health | jq

# Expected response:
# {
#   "status": "healthy",
#   "engine": "initialized",
#   "kernel": "initialized",
#   "redis": {
#     "status": "healthy"
#   }
# }
```

---

## Docker Compose Configuration

### Development

**File:** `docker-compose.yml`

```yaml
version: '3.8'

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+asyncpg://absolute:password@postgres:5432/absolute_db
      - REDIS_URL=redis://redis:6379/0
      - SECRET_KEY=dev-secret-key
      - LOG_LEVEL=debug
    volumes:
      - .:/app
      - ./logs:/app/logs
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    restart: unless-stopped

  postgres:
    image: postgres:15-alpine
    environment:
      - POSTGRES_USER=absolute
      - POSTGRES_PASSWORD=password
      - POSTGRES_DB=absolute_db
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U absolute"]
      interval: 10s
      timeout: 5s
      retries: 3
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 3
    restart: unless-stopped

volumes:
  postgres_data:
  redis_data:
```

### Production

**File:** `docker-compose.prod.yml`

```yaml
version: '3.8'

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.prod
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=${REDIS_URL}
      - SECRET_KEY=${SECRET_KEY}
      - CSRF_SECRET_KEY=${CSRF_SECRET_KEY}
      - LICENSE_SERVER_URL=${LICENSE_SERVER_URL}
      - LOG_LEVEL=info
      - WORKERS=4
    volumes:
      - ./logs:/app/logs
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    restart: always
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 2G
        reservations:
          cpus: '0.5'
          memory: 512M

  postgres:
    image: postgres:15-alpine
    environment:
      - POSTGRES_USER=${POSTGRES_USER}
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
      - POSTGRES_DB=${POSTGRES_DB}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./backups:/backups
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 10s
      timeout: 5s
      retries: 3
    restart: always
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 1G

  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes --maxmemory 512mb --maxmemory-policy allkeys-lru
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 3
    restart: always
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M

  nginx:
    image: nginx:1.25-alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./ssl:/etc/nginx/ssl:ro
    depends_on:
      - api
    restart: always

volumes:
  postgres_data:
  redis_data:
```

---

## Dockerfile

### Development

**File:** `Dockerfile`

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Install Rust extension (optional)
RUN python setup.py build_ext --inplace || echo "Rust extension not available"

# Expose port
EXPOSE 8000

# Run with uvicorn
CMD ["uvicorn", "api.gateway:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

### Production

**File:** `Dockerfile.prod`

```dockerfile
# Build stage
FROM python:3.11-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    rustc \
    cargo \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Copy source code
COPY . .

# Build Rust extension
RUN python setup.py build_ext --inplace || echo "Rust extension not available"

# Production stage
FROM python:3.11-slim

WORKDIR /app

# Install curl for health checks
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application from builder
COPY --from=builder /app .

# Create non-root user
RUN useradd --create-home --shell /bin/bash absolute
USER absolute

# Create logs directory
RUN mkdir -p /app/logs

# Expose port
EXPOSE 8000

# Run with gunicorn for production
CMD ["gunicorn", "api.gateway:app", \
     "--workers", "4", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "--log-level", "info"]
```

---

## Deployment Steps

### 1. Production Deployment

```bash
# 1. Set environment variables
export DATABASE_URL="postgresql+asyncpg://user:pass@db-host:5432/absolute_db"
export REDIS_URL="redis://redis-host:6379/0"
export SECRET_KEY=$(openssl rand -hex 32)
export CSRF_SECRET_KEY=$(openssl rand -hex 32)

# 2. Build production image
docker-compose -f docker-compose.prod.yml build

# 3. Start services
docker-compose -f docker-compose.prod.yml up -d

# 4. Check status
docker-compose -f docker-compose.prod.yml ps

# 5. Verify health
curl http://localhost:8000/health | jq
```

### 2. Database Migrations

```bash
# Run Alembic migrations
docker-compose exec api alembic upgrade head

# Check migration status
docker-compose exec api alembic current
```

### 3. SSL/TLS Setup

```bash
# Create SSL directory
mkdir -p ssl

# Copy certificates
cp /path/to/cert.pem ssl/cert.pem
cp /path/to/key.pem ssl/key.pem

# Or generate self-signed (development only)
openssl req -x509 -newkey rsa:4096 \
  -keyout ssl/key.pem \
  -out ssl/cert.pem \
  -days 365 \
  -nodes
```

### 4. Backup Strategy

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="./backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p $BACKUP_DIR

# Backup PostgreSQL
docker-compose exec -T postgres pg_dump -U absolute absolute_db | \
  gzip > $BACKUP_DIR/postgres.sql.gz

# Backup Redis
docker-compose exec redis redis-cli BGSAVE
sleep 5
cp $(docker-compose exec redis redis-cli CONFIG GET dir | tail -1)/dump.rdb \
  $BACKUP_DIR/redis.rdb

# Backup logs
tar -czf $BACKUP_DIR/logs.tar.gz ./logs

echo "Backup completed: $BACKUP_DIR"
```

**Cron job (daily backups):**

```bash
# Add to crontab
0 2 * * * /path/to/backup.sh >> /var/log/absolute-backup.log 2>&1
```

---

## Scaling

### Horizontal Scaling

```yaml
# docker-compose.scale.yml
version: '3.8'

services:
  api:
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure

  nginx:
    depends_on:
      - api
```

**Scale with Docker Swarm:**

```bash
# Initialize swarm
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.prod.yml absolute

# Scale API workers
docker service scale absolute_api=5
```

### Vertical Scaling

```yaml
# Increase resources in docker-compose.prod.yml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: '4.0'
          memory: 4G
```

---

## Monitoring & Logging

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api

# Last 100 lines
docker-compose logs --tail=100 api

# JSON format (production)
docker-compose logs -f --no-color api | jq
```

### Log Rotation

```json
// /etc/docker/daemon.json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

### Metrics

```bash
# Prometheus metrics
curl http://localhost:8000/metrics

# System resources
docker stats

# Container health
docker inspect --format='{{.State.Health.Status}}' absolute_api_1
```

---

## Troubleshooting

### 1. Container Won't Start

```bash
# Check logs
docker-compose logs api

# Common issues:
# - Port already in use: lsof -i :8000
# - Missing env vars: docker-compose config
# - Build errors: docker-compose build --no-cache
```

### 2. Database Connection Failed

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Test connection
docker-compose exec api python -c "
import asyncpg
import asyncio

async def test():
    conn = await asyncpg.connect('postgresql://absolute:password@postgres:5432/absolute_db')
    print('Connected!')
    await conn.close()

asyncio.run(test())
"
```

### 3. Redis Connection Issues

```bash
# Check Redis is running
docker-compose ps redis

# Test connection
docker-compose exec redis redis-cli ping

# Check memory usage
docker-compose exec redis redis-cli INFO memory
```

### 4. High Memory Usage

```bash
# Check container memory
docker stats

# Clear Redis cache
docker-compose exec redis redis-cli FLUSHDB

# Restart API service
docker-compose restart api

# Increase memory limit in docker-compose.prod.yml
```

### 5. Slow Performance

```bash
# Check CPU usage
docker stats

# View slow queries
docker-compose logs api | grep "slow"

# Check database performance
docker-compose exec postgres psql -U absolute -c "SELECT * FROM pg_stat_activity;"

# Optimize database
docker-compose exec postgres psql -U absolute -c "VACUUM ANALYZE;"
```

---

## Security Best Practices

### 1. Use Secrets

```yaml
# docker-compose.secrets.yml
version: '3.8'

services:
  api:
    secrets:
      - db_password
      - secret_key

secrets:
  db_password:
    file: ./secrets/db_password.txt
  secret_key:
    file: ./secrets/secret_key.txt
```

### 2. Network Isolation

```yaml
version: '3.8'

services:
  api:
    networks:
      - frontend
      - backend
  
  postgres:
    networks:
      - backend
  
  redis:
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true  # No external access
```

### 3. Non-Root User

```dockerfile
# Already in Dockerfile.prod
RUN useradd --create-home --shell /bin/bash absolute
USER absolute
```

### 4. Read-Only Filesystem

```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - ./logs:/app/logs:rw
```

---

## CI/CD Integration

### GitHub Actions

```yaml
# .github/workflows/deploy.yml
name: Deploy

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Build Docker image
        run: docker build -t absolute-quantum:${{ github.sha }} .
      
      - name: Run tests
        run: docker run absolute-quantum:${{ github.sha }} pytest
      
      - name: Deploy to production
        if: github.ref == 'refs/heads/main'
        run: |
          docker-compose -f docker-compose.prod.yml pull
          docker-compose -f docker-compose.prod.yml up -d
          sleep 30
          curl -f http://localhost:8000/health || exit 1
```

---

## Performance Tuning

### 1. Uvicorn Workers

```bash
# Formula: 2 × CPU cores + 1
# For 4-core machine: 9 workers
gunicorn api.gateway:app \
  --workers 9 \
  --worker-class uvicorn.workers.UvicornWorker
```

### 2. Database Connection Pool

```python
# .env
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=10
```

### 3. Redis Optimization

```bash
# docker-compose.prod.yml
redis:
  command: >
    redis-server
    --maxmemory 512mb
    --maxmemory-policy allkeys-lru
    --appendonly yes
    --save 900 1
    --save 300 10
    --save 60 10000
```

---

## Related Documentation

- [Monitoring](monitoring.md) - Health checks and metrics
- [Production Guide](production.md) - Full production setup
- [Troubleshooting](troubleshooting.md) - Common issues

---

**Last updated:** May 14, 2026  
**Version:** 1.0.0
