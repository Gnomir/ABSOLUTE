# Production Deployment Guide

Complete guide for deploying A.B.S.O.L.U.T.E. to production environments.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Architecture Overview](#architecture-overview)
3. [Infrastructure Setup](#infrastructure-setup)
4. [Deployment Steps](#deployment-steps)
5. [Security Hardening](#security-hardening)
6. [Performance Optimization](#performance-optimization)
7. [Monitoring & Alerting](#monitoring--alerting)
8. [Backup & Disaster Recovery](#backup--disaster-recovery)
9. [Scaling Strategies](#scaling-strategies)
10. [Maintenance Procedures](#maintenance-procedures)

---

## Prerequisites

### Infrastructure Requirements

| Component | Minimum | Production | High Availability |
|-----------|---------|------------|-------------------|
| CPU | 4 cores | 8 cores | 16+ cores |
| RAM | 8 GB | 16 GB | 32+ GB |
| Storage | 50 GB SSD | 100 GB SSD | 500+ GB NVMe |
| Network | 100 Mbps | 1 Gbps | 10 Gbps |
| OS | Ubuntu 22.04 | Ubuntu 22.04 LTS | Ubuntu 22.04 LTS |

### Software Requirements

```bash
# Docker Engine
Docker version 20.10.0+

# Docker Compose
Docker Compose version 2.0.0+

# Nginx (reverse proxy)
nginx version 1.25.0+

# PostgreSQL
PostgreSQL 15+

# Redis
Redis 7.0+

# SSL/TLS Certificates
Let's Encrypt or commercial certificate
```

### Domain & DNS

```
DNS Records:
  absolute-quantum.com        A     203.0.113.10
  api.absolute-quantum.com    CNAME absolute-quantum.com
  docs.absolute-quantum.com   CNAME absolute-quantum.com
  www.absolute-quantum.com    CNAME absolute-quantum.com
```

---

## Architecture Overview

### Production Architecture

```
                    ┌──────────────────┐
                    │   Load Balancer  │
                    │   (nginx/HAProxy)│
                    └────────┬─────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
     ┌────────▼────┐ ┌──────▼──────┐ ┌─────▼──────┐
     │  API Node 1 │ │  API Node 2 │ │ API Node 3 │
     │  (Gunicorn) │ │  (Gunicorn) │ │ (Gunicorn) │
     └────────┬────┘ └──────┬──────┘ └─────┬──────┘
              │              │              │
              └──────────────┼──────────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
     ┌────────▼────┐ ┌──────▼──────┐ ┌─────▼──────┐
     │  PostgreSQL │ │    Redis    │ │   NFS/S3   │
     │   (Primary) │ │  (Cluster)  │ │  (Backup)  │
     └─────────────┘ └─────────────┘ └────────────┘
```

### Network Topology

```
Internet
    │
    ▼
┌─────────────────────┐
│  DMZ (Public)       │
│  - Nginx (80/443)   │
│  - SSL Termination  │
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Application Tier   │
│  - API Servers      │
│  - Worker Nodes     │
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Data Tier          │
│  - PostgreSQL       │
│  - Redis Cluster    │
│  (Private Network)  │
└─────────────────────┘
```

---

## Infrastructure Setup

### 1. Server Provisioning

#### Ubuntu Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install essential packages
sudo apt install -y \
    apt-transport-https \
    ca-certificates \
    curl \
    gnupg \
    lsb-release \
    ufw \
    fail2ban

# Configure firewall
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable

# Enable fail2ban
sudo systemctl enable fail2ban
sudo systemctl start fail2ban
```

#### Docker Installation

```bash
# Install Docker
curl -fsSL https://get.docker.com | sh

# Add user to docker group
sudo usermod -aG docker $USER
newgrp docker

# Install Docker Compose
sudo apt install -y docker-compose-plugin

# Verify installation
docker --version
docker compose version
```

### 2. SSL/TLS Certificate

#### Let's Encrypt (Free)

```bash
# Install Certbot
sudo apt install -y certbot python3-certbot-nginx

# Obtain certificate
sudo certbot --nginx -d absolute-quantum.com -d api.absolute-quantum.com

# Auto-renewal (already configured by certbot)
sudo certbot renew --dry-run
```

#### Commercial Certificate

```bash
# Create directory for certificates
sudo mkdir -p /etc/nginx/ssl

# Copy certificate files
sudo cp your-domain.crt /etc/nginx/ssl/cert.pem
sudo cp your-domain.key /etc/nginx/ssl/key.pem

# Set permissions
sudo chmod 600 /etc/nginx/ssl/*.pem
sudo chown root:root /etc/nginx/ssl/*.pem
```

### 3. Database Setup

#### PostgreSQL Production Configuration

```bash
# Create PostgreSQL container
docker run -d \
  --name postgres \
  --restart always \
  -e POSTGRES_USER=absolute \
  -e POSTGRES_PASSWORD=$(openssl rand -hex 32) \
  -e POSTGRES_DB=absolute_db \
  -v postgres_data:/var/lib/postgresql/data \
  -p 127.0.0.1:5432:5432 \
  postgres:15-alpine \
  -c max_connections=200 \
  -c shared_buffers=2GB \
  -c effective_cache_size=6GB \
  -c maintenance_work_mem=512MB \
  -c checkpoint_completion_target=0.9 \
  -c wal_buffers=16MB \
  -c default_statistics_target=100 \
  -c random_page_cost=1.1 \
  -c effective_io_concurrency=200 \
  -c work_mem=10MB \
  -c min_wal_size=1GB \
  -c max_wal_size=4GB \
  -c max_worker_processes=8 \
  -c max_parallel_workers_per_gather=4 \
  -c max_parallel_workers=8 \
  -c max_parallel_maintenance_workers=4
```

**postgresql.conf optimizations:**

```conf
# Memory
shared_buffers = 2GB
effective_cache_size = 6GB
maintenance_work_mem = 512MB
work_mem = 10MB

# WAL
wal_buffers = 16MB
min_wal_size = 1GB
max_wal_size = 4GB
checkpoint_completion_target = 0.9

# Performance
random_page_cost = 1.1
effective_io_concurrency = 200
max_worker_processes = 8
max_parallel_workers_per_gather = 4
max_parallel_workers = 8

# Logging
log_min_duration_statement = 1000
log_checkpoints = on
log_connections = on
log_disconnections = on
log_lock_waits = on
```

#### Database Migration

```bash
# Run migrations
docker-compose exec api alembic upgrade head

# Verify migration status
docker-compose exec api alembic current

# Create indexes for production
docker-compose exec postgres psql -U absolute -c "
  CREATE INDEX CONCURRENTLY idx_compounds_smiles ON compounds(smiles);
  CREATE INDEX CONCURRENTLY idx_proteins_sequence ON proteins(sequence);
  CREATE INDEX CONCURRENTLY idx_computations_created_at ON computations(created_at);
"
```

### 4. Redis Setup

#### Redis Production Configuration

```bash
# Create Redis container
docker run -d \
  --name redis \
  --restart always \
  -v redis_data:/data \
  -p 127.0.0.1:6379:6379 \
  redis:7-alpine \
  redis-server \
  --appendonly yes \
  --maxmemory 2gb \
  --maxmemory-policy allkeys-lru \
  --requirepass $(openssl rand -hex 32) \
  --save 900 1 \
  --save 300 10 \
  --save 60 10000

# Set password in environment
export REDIS_URL="redis://:$(cat /path/to/redis-password)@localhost:6379/0"
```

---

## Deployment Steps

### 1. Environment Configuration

Create `.env.production`:

```bash
# Application
APP_ENV=production
DEBUG=false
LOG_LEVEL=info
WORKERS=9  # 2 × CPU cores + 1

# Database
DATABASE_URL=postgresql+asyncpg://absolute:<strong-password>@postgres:5432/absolute_db
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=10

# Redis
REDIS_URL=redis://:<redis-password>@redis:6379/0
REDIS_MAX_CONNECTIONS=50

# Security
SECRET_KEY=<generate-with-openssl-rand-hex-32>
CSRF_SECRET_KEY=<generate-with-openssl-rand-hex-32>
CORS_ORIGINS=https://absolute-quantum.com,https://www.absolute-quantum.com

# License
LICENSE_SERVER_URL=https://license.absolute-quantum.com
LICENSE_TOKEN=<your-license-token>

# Monitoring
SENTRY_DSN=https://<key>@sentry.io/<project>
PROMETHEUS_ENABLED=true

# Email (for notifications)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=noreply@absolute-quantum.com
SMTP_PASSWORD=<smtp-password>
```

### 2. Build & Deploy

```bash
# 1. Pull latest code
git pull origin main

# 2. Set environment variables
cp .env.production .env

# 3. Build production images
docker-compose -f docker-compose.prod.yml build --no-cache

# 4. Run database migrations
docker-compose -f docker-compose.prod.yml run --rm api alembic upgrade head

# 5. Start services
docker-compose -f docker-compose.prod.yml up -d

# 6. Verify deployment
sleep 30
curl -f http://localhost:8000/health || exit 1

# 7. Check logs
docker-compose -f docker-compose.prod.yml logs -f
```

### 3. Nginx Configuration

Create `/etc/nginx/sites-available/absolute-quantum`:

```nginx
upstream api_backend {
    server 127.0.0.1:8000;
    # Add more servers if load balancing
    # server 127.0.0.1:8001;
    # server 127.0.0.1:8002;
}

# HTTP → HTTPS redirect
server {
    listen 80;
    server_name absolute-quantum.com www.absolute-quantum.com api.absolute-quantum.com;
    
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }
    
    location / {
        return 301 https://$host$request_uri;
    }
}

# HTTPS
server {
    listen 443 ssl http2;
    server_name absolute-quantum.com www.absolute-quantum.com;
    
    ssl_certificate /etc/letsencrypt/live/absolute-quantum.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/absolute-quantum.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    
    # Static files
    location /static/ {
        alias /var/www/absolute-quantum/static/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
    
    # API proxy
    location /api/ {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
    
    # WebSocket support
    location /ws {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }
    
    # Health check (public)
    location /health {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
    
    # Docs (public)
    location /docs {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
}

# API subdomain
server {
    listen 443 ssl http2;
    server_name api.absolute-quantum.com;
    
    ssl_certificate /etc/letsencrypt/live/absolute-quantum.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/absolute-quantum.com/privkey.pem;
    
    location / {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Rate limiting
        limit_req zone=api burst=20 nodelay;
    }
}
```

**Enable site:**

```bash
sudo ln -s /etc/nginx/sites-available/absolute-quantum /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

---

## Security Hardening

### 1. Application Security

```python
# api/gateway.py security middleware

# Rate limiting
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

# CORS
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://absolute-quantum.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Security headers
from starlette.middleware.base import BaseHTTPMiddleware

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

app.add_middleware(SecurityHeadersMiddleware)
```

### 2. Database Security

```bash
# Restrict PostgreSQL access
# pg_hba.conf
host    absolute_db    absolute    127.0.0.1/32    scram-sha-256
host    absolute_db    absolute    ::1/128         scram-sha-256

# Use strong passwords
ALTER USER absolute WITH PASSWORD '<strong-password>';

# Create read-only user for backups
CREATE USER backup_reader WITH PASSWORD '<backup-password>';
GRANT CONNECT ON DATABASE absolute_db TO backup_reader;
GRANT USAGE ON SCHEMA public TO backup_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO backup_reader;
```

### 3. Redis Security

```bash
# Require password
redis-cli CONFIG SET requirepass "<strong-password>"

# Disable dangerous commands
# redis.conf
rename-command FLUSHDB ""
rename-command FLUSHALL ""
rename-command CONFIG ""
rename-command DEBUG ""

# Bind to localhost only
bind 127.0.0.1
```

### 4. Secret Management

#### Using Docker Secrets

```yaml
# docker-compose.secrets.yml
version: '3.8'

services:
  api:
    secrets:
      - db_password
      - redis_password
      - secret_key

secrets:
  db_password:
    file: ./secrets/db_password.txt
  redis_password:
    file: ./secrets/redis_password.txt
  secret_key:
    file: ./secrets/secret_key.txt
```

#### Using Vault (Advanced)

```bash
# Install HashiCorp Vault
# Store secrets
vault kv put secret/absolute/database url="postgresql://..."
vault kv put secret/absolute/redis url="redis://..."
vault kv put secret/absolute/app secret_key="..."

# Retrieve in application
vault kv get secret/absolute/database
```

---

## Performance Optimization

### 1. Gunicorn Configuration

```python
# gunicorn.conf.py
import multiprocessing

# Worker processes
workers = multiprocessing.cpu_count() * 2 + 1  # 9 for 4-core
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000

# Timeout
timeout = 120
keepalive = 5

# Logging
accesslog = "-"
errorlog = "-"
loglevel = "info"

# Process naming
proc_name = "absolute-quantum"

# Preload
preload_app = True

# Graceful timeout
graceful_timeout = 30
```

### 2. Database Connection Pool

```python
# .env.production
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=10
DATABASE_POOL_TIMEOUT=30
DATABASE_POOL_RECYCLE=3600

# In application
from sqlalchemy.ext.asyncio import create_async_engine

engine = create_async_engine(
    DATABASE_URL,
    pool_size=DATABASE_POOL_SIZE,
    max_overflow=DATABASE_MAX_OVERFLOW,
    pool_timeout=DATABASE_POOL_TIMEOUT,
    pool_recycle=DATABASE_POOL_RECYCLE,
)
```

### 3. Redis Caching Strategy

```python
from core.redis_cache import get_cache

cache = get_cache()

# Cache expensive computations
@cache.cached(key_prefix="vqe_result", timeout=3600)
async def compute_vqe(molecule: str, basis_set: str):
    # Expensive computation
    result = await engine.compute_vqe(molecule, basis_set)
    return result

# Cache with invalidation
async def update_protein_folding(sequence: str):
    # Clear old cache
    await cache.delete(f"protein_folding:{sequence}")
    
    # Compute new result
    result = await vita_engine.fold_protein(sequence)
    
    # Cache new result
    await cache.set(
        f"protein_folding:{sequence}",
        result,
        expire=86400  # 24 hours
    )
    
    return result
```

### 4. Static File Optimization

```nginx
# nginx.conf
location /static/ {
    alias /var/www/absolute-quantum/static/;
    
    # Gzip compression
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_comp_level 6;
    gzip_types text/plain text/css application/json application/javascript text/xml;
    
    # Browser caching
    expires 30d;
    add_header Cache-Control "public, immutable";
    
    # Open file cache
    open_file_cache max=1000 inactive=60s;
    open_file_cache_valid 30s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;
}
```

---

## Monitoring & Alerting

### 1. Prometheus Integration

```python
# Install prometheus client
pip install prometheus-client

# api/metrics.py
from prometheus_client import Counter, Histogram, generate_latest
from fastapi import APIRouter, Response

router = APIRouter()

REQUEST_COUNT = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('http_request_duration_seconds', 'HTTP request duration')

@router.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type="text/plain")

# Middleware to track metrics
@app.middleware("http")
async def track_metrics(request, call_next):
    with REQUEST_DURATION.time():
        response = await call_next(request)
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=request.url.path,
            status=response.status_code
        ).inc()
        return response
```

### 2. Grafana Dashboard

Import dashboard ID: `12345` (example)

**Key metrics to monitor:**
- Request rate (req/s)
- Error rate (%)
- Response time (p50, p95, p99)
- Database connection pool usage
- Redis hit/miss ratio
- CPU and memory usage
- Disk I/O

### 3. Alert Rules

```yaml
# prometheus/alerts.yml
groups:
  - name: absolute_alerts
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.05
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "High error rate: {{ $value | humanizePercentage }}"
      
      - alert: HighLatency
        expr: histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High p95 latency: {{ $value }}s"
      
      - alert: DatabaseConnectionPoolExhausted
        expr: db_connection_pool_available == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Database connection pool exhausted"
      
      - alert: RedisDown
        expr: redis_up == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Redis is down"
```

---

## Backup & Disaster Recovery

### 1. Automated Backups

#### PostgreSQL Backup Script

```bash
#!/bin/bash
# backup_postgres.sh

BACKUP_DIR="/backups/postgres"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=30

# Create backup
pg_dump -U absolute absolute_db | gzip > "$BACKUP_DIR/absolute_db_$TIMESTAMP.sql.gz"

# Remove old backups
find $BACKUP_DIR -name "*.sql.gz" -mtime +$RETENTION_DAYS -delete

echo "Backup completed: absolute_db_$TIMESTAMP.sql.gz"
```

#### Redis Backup

```bash
#!/bin/bash
# backup_redis.sh

BACKUP_DIR="/backups/redis"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=7

# Trigger Redis BGSAVE
redis-cli BGSAVE
sleep 5

# Copy dump file
cp /var/lib/redis/dump.rdb "$BACKUP_DIR/redis_$TIMESTAMP.rdb"

# Remove old backups
find $BACKUP_DIR -name "*.rdb" -mtime +$RETENTION_DAYS -delete

echo "Redis backup completed: redis_$TIMESTAMP.rdb"
```

#### Cron Jobs

```bash
# Edit crontab
crontab -e

# Add backup schedules
0 2 * * * /path/to/backup_postgres.sh >> /var/log/backup.log 2>&1
0 3 * * * /path/to/backup_redis.sh >> /var/log/backup.log 2>&1
```

### 2. Disaster Recovery Plan

#### Recovery Steps

```bash
# 1. Stop services
docker-compose down

# 2. Restore PostgreSQL
gunzip < /backups/postgres/absolute_db_20260514_020000.sql.gz | \
  docker-compose run --rm postgres psql -U absolute -h postgres absolute_db

# 3. Restore Redis
docker-compose up -d redis
sleep 5
docker cp /backups/redis/redis_20260514_020000.rdb \
  $(docker ps -q redis):/data/dump.rdb
docker-compose restart redis

# 4. Verify data integrity
docker-compose exec postgres psql -U absolute -c "SELECT COUNT(*) FROM computations;"
docker-compose exec redis redis-cli DBSIZE

# 5. Start services
docker-compose up -d

# 6. Verify health
curl http://localhost:8000/health
```

#### Recovery Time Objectives

| Metric | Target | Actual |
|--------|--------|--------|
| RTO (Recovery Time Objective) | < 1 hour | ~30 minutes |
| RPO (Recovery Point Objective) | < 24 hours | 24 hours (daily backups) |

---

## Scaling Strategies

### 1. Vertical Scaling

```yaml
# Increase container resources
services:
  api:
    deploy:
      resources:
        limits:
          cpus: '4.0'
          memory: 4G
```

### 2. Horizontal Scaling

```bash
# Docker Swarm
docker swarm init
docker stack deploy -c docker-compose.prod.yml absolute

# Scale API workers
docker service scale absolute_api=5

# Kubernetes
kubectl scale deployment/absolute-api --replicas=5
```

### 3. Database Scaling

#### Read Replicas

```bash
# Create read replica
docker run -d \
  --name postgres-replica \
  -e POSTGRES_USER=absolute \
  -e POSTGRES_PASSWORD=<password> \
  postgres:15-alpine \
  postgres -c hot_standby=on

# Configure replication
# primary postgresql.conf:
wal_level = replica
max_wal_senders = 3

# replica postgresql.conf:
hot_standby = on
primary_conninfo = 'host=<primary-ip> user=replicator password=<password>'
```

#### Connection Pooling (PgBouncer)

```bash
# Add PgBouncer
docker run -d \
  --name pgbouncer \
  -p 6432:6432 \
  -v ./pgbouncer.ini:/etc/pgbouncer/pgbouncer.ini:ro \
  edoburu/pgbouncer

# pgbouncer.ini
[databases]
absolute_db = host=postgres dbname=absolute_db

[pgbouncer]
listen_port = 6432
listen_addr = *
auth_type = md5
auth_file = /etc/pgbouncer/userlist.txt
pool_mode = transaction
max_client_conn = 1000
default_pool_size = 20
```

---

## Maintenance Procedures

### 1. Zero-Downtime Deployment

```bash
#!/bin/bash
# zero_downtime_deploy.sh

# 1. Deploy new version alongside old
docker-compose -f docker-compose.prod.yml pull
docker-compose -f docker-compose.prod.yml up -d --no-deps api

# 2. Wait for health check
for i in {1..30}; do
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ New version is healthy"
        break
    fi
    echo "⏳ Waiting for health check... ($i/30)"
    sleep 2
done

# 3. Remove old containers
docker-compose -f docker-compose.prod.yml up -d

# 4. Run migrations
docker-compose exec api alembic upgrade head

# 5. Verify
curl http://localhost:8000/health | jq
```

### 2. Database Migration

```bash
# 1. Backup database
pg_dump -U absolute absolute_db | gzip > backup_before_migration.sql.gz

# 2. Run migration
docker-compose exec api alembic upgrade head

# 3. Verify migration
docker-compose exec api alembic current

# 4. Test application
curl http://localhost:8000/health

# 5. Rollback if needed
# docker-compose exec api alembic downgrade -1
```

### 3. Log Rotation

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

### 4. Certificate Renewal

```bash
# Check certificate expiration
sudo certbot certificates

# Renew certificate
sudo certbot renew

# Test renewal
sudo certbot renew --dry-run

# Reload nginx
sudo systemctl reload nginx
```

---

## Related Documentation

- [Docker Setup](docker.md) - Container configuration
- [Monitoring](monitoring.md) - Health checks and metrics
- [Troubleshooting](../troubleshooting/common-issues.md) - Common issues

---

**Last updated:** May 14, 2026  
**Version:** 1.0.0
