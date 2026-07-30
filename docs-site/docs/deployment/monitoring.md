# Production Health Checks & Monitoring

Complete guide to monitoring A.B.S.O.L.U.T.E. system health in production.

---

## Health Check Endpoints

### 1. Basic Health Check

**Endpoint:** `GET /health`

**Purpose:** Quick system health verification

**Response:**

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "engine": "initialized",
  "kernel": "initialized",
  "websocket_connections": 12,
  "timestamp": 1715702400.123,
  "redis": {
    "status": "healthy",
    "mode": "production",
    "fallback_enabled": false,
    "connected_clients": 5,
    "used_memory": "2.34M",
    "total_keys": 1234
  },
  "kernel_stats": {
    "total_computations": 45678,
    "success_rate": 0.9987,
    "avg_latency_ms": 12.5
  }
}
```

**HTTP Status Codes:**
- `200` - System healthy
- `503` - Service degraded (check `status` field)

**Monitoring recommendations:**
- Check every 30 seconds in production
- Alert if `status != "healthy"`
- Alert if `redis.status == "error"`
- Track `success_rate` (should be > 0.99)

---

### 2. Prometheus Metrics

**Endpoint:** `GET /metrics`

**Purpose:** Detailed metrics for Prometheus scraping

**Available metrics:**

#### System Metrics
```
absolute_uptime_seconds
absolute_requests_total
absolute_requests_in_progress
absolute_request_duration_seconds
```

#### Engine Metrics
```
absolute_engine_computations_total
absolute_engine_amplitude_calls_total
absolute_engine_qubits_total
absolute_engine_routing_decisions_total
```

#### Cache Metrics
```
absolute_cache_hits_total
absolute_cache_misses_total
absolute_cache_hit_ratio
absolute_cache_keys_total
```

#### Error Metrics
```
absolute_errors_total
absolute_errors_by_type_total
absolute_error_rate
```

**Example Prometheus config:**

```yaml
scrape_configs:
  - job_name: 'absolute-quantum'
    scrape_interval: 15s
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: /metrics
```

---

### 3. Admin Health Dashboard

**Endpoint:** `GET /admin/system/health`

**Purpose:** Detailed system health for administrators

**Authentication required:** Admin role

**Response:**

```json
{
  "overall_status": "healthy",
  "components": {
    "api_gateway": {"status": "healthy", "uptime_hours": 72.5},
    "amplitude_engine": {"status": "healthy", "active_qubits": 5000000},
    "vita_engine": {"status": "healthy", "cache_hit_rate": 0.87},
    "kernel_processor": {"status": "healthy", "computations_per_sec": 450},
    "redis_cache": {"status": "healthy", "memory_usage_percent": 23.4},
    "postgresql": {"status": "healthy", "connections": 15, "max_connections": 100}
  },
  "performance": {
    "avg_response_time_ms": 45.2,
    "p95_response_time_ms": 120.5,
    "p99_response_time_ms": 250.3,
    "requests_per_second": 1250
  },
  "resources": {
    "cpu_usage_percent": 45.2,
    "memory_usage_percent": 62.1,
    "disk_usage_percent": 38.7
  }
}
```

---

## Health Check Implementation

### Python Health Check

```python
import requests
import sys

def check_system_health(base_url: str) -> bool:
    """Check if A.B.S.O.L.U.T.E. system is healthy."""
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        health = response.json()
        
        # Check overall status
        if health.get("status") != "healthy":
            print(f"❌ System unhealthy: {health}")
            return False
        
        # Check Redis
        redis_status = health.get("redis", {}).get("status")
        if redis_status != "healthy":
            print(f"⚠️ Redis degraded: {redis_status}")
            # Don't fail - Redis has fallback mode
        
        # Check kernel success rate
        kernel_stats = health.get("kernel_stats", {})
        success_rate = kernel_stats.get("success_rate", 0)
        if success_rate < 0.95:
            print(f"❌ Low success rate: {success_rate:.2%}")
            return False
        
        print(f"✅ System healthy")
        print(f"   Engine: {health['engine']}")
        print(f"   Kernel: {health['kernel']}")
        print(f"   Redis: {health['redis']['status']}")
        print(f"   WS connections: {health['websocket_connections']}")
        
        return True
        
    except requests.Timeout:
        print("❌ Health check timeout")
        return False
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False

if __name__ == "__main__":
    healthy = check_system_health("http://localhost:8000")
    sys.exit(0 if healthy else 1)
```

---

## Alerting Rules

### Prometheus Alert Rules

```yaml
groups:
  - name: absolute_quantum_alerts
    rules:
      # System down
      - alert: SystemDown
        expr: up{job="absolute-quantum"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "A.B.S.O.L.U.T.E. system is down"
          description: "System has been unreachable for 1 minute"
      
      # High error rate
      - alert: HighErrorRate
        expr: rate(absolute_errors_total[5m]) > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value | humanizePercentage }} over last 5 minutes"
      
      # Redis fallback mode
      - alert: RedisFallbackMode
        expr: absolute_cache_fallback_active == 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Redis fallback mode activated"
          description: "System using in-memory cache fallback for 5+ minutes"
      
      # High latency
      - alert: HighLatency
        expr: histogram_quantile(0.95, rate(absolute_request_duration_seconds_bucket[5m])) > 0.5
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "High p95 latency"
          description: "p95 latency is {{ $value }}s (threshold: 0.5s)"
      
      # Low cache hit rate
      - alert: LowCacheHitRate
        expr: absolute_cache_hit_ratio < 0.5
        for: 10m
        labels:
          severity: info
        annotations:
          summary: "Low cache hit rate"
          description: "Cache hit rate is {{ $value | humanizePercentage }}"
```

---

## Docker Health Checks

### docker-compose.yml

```yaml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    depends_on:
      redis:
        condition: service_healthy
      postgres:
        condition: service_healthy

  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 3

  postgres:
    image: postgres:15-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U absolute"]
      interval: 10s
      timeout: 5s
      retries: 3
```

---

## Kubernetes Probes

### Deployment manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: absolute-quantum
spec:
  template:
    spec:
      containers:
        - name: api
          image: absolute-quantum:latest
          ports:
            - containerPort: 8000
          
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 30
            periodSeconds: 30
            timeoutSeconds: 10
            failureThreshold: 3
          
          readinessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 3
          
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2000m"
              memory: "2Gi"
```

---

## Monitoring Dashboard

### Grafana Dashboard JSON

```json
{
  "dashboard": {
    "title": "A.B.S.O.L.U.T.E. System Monitor",
    "panels": [
      {
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(absolute_requests_total[5m])",
            "legendFormat": "Requests/sec"
          }
        ]
      },
      {
        "title": "Error Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(absolute_errors_total[5m])",
            "legendFormat": "Errors/sec"
          }
        ]
      },
      {
        "title": "Cache Hit Ratio",
        "type": "singlestat",
        "targets": [
          {
            "expr": "absolute_cache_hit_ratio",
            "legendFormat": "Hit Ratio"
          }
        ]
      },
      {
        "title": "Engine Computations",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(absolute_engine_computations_total[5m])",
            "legendFormat": "Computations/sec"
          }
        ]
      }
    ]
  }
}
```

---

## Troubleshooting

### Common Health Check Issues

#### 1. Redis Connection Failed

**Symptom:**
```json
{
  "redis": {
    "status": "error",
    "error": "Connection refused"
  }
}
```

**Solution:**
```bash
# Check Redis is running
docker ps | grep redis

# Check Redis logs
docker logs <redis-container>

# Test Redis connection
redis-cli ping
# Expected: PONG
```

#### 2. High Memory Usage

**Symptom:**
```json
{
  "resources": {
    "memory_usage_percent": 92.5
  }
}
```

**Solution:**
```bash
# Check memory usage
docker stats

# Clear Redis cache
redis-cli FLUSHDB

# Restart API service
docker-compose restart api
```

#### 3. Low Success Rate

**Symptom:**
```json
{
  "kernel_stats": {
    "success_rate": 0.85
  }
}
```

**Solution:**
```bash
# Check error logs
docker logs <api-container> | grep ERROR

# Check specific error patterns
docker logs <api-container> | grep -i "timeout\|error\|exception"

# Review metrics
curl http://localhost:8000/metrics | grep absolute_errors
```

---

## Best Practices

### 1. Health Check Frequency

| Environment | Interval | Timeout | Retries |
|-------------|----------|---------|---------|
| Development | 60s | 10s | 3 |
| Staging | 30s | 10s | 3 |
| Production | 15s | 5s | 3 |
| Critical | 5s | 3s | 5 |

### 2. Alert Escalation

| Severity | Response Time | Notification | Action |
|----------|---------------|--------------|--------|
| Info | Next business day | Dashboard | Log only |
| Warning | 1 hour | Email/Slack | Investigate |
| Critical | 15 minutes | Page/SMS | Immediate action |
| Emergency | 5 minutes | Phone call | Rollback if needed |

### 3. Maintenance Windows

- Schedule maintenance during low-traffic periods
- Set health check to `maintenance` mode
- Suppress non-critical alerts
- Notify stakeholders 24h in advance

---

## Empirical Verification

Health checks have been empirically verified:

- ✅ `/health` endpoint responds in < 100ms
- ✅ Redis health check handles connection failures gracefully
- ✅ Kernel stats accurately reflect computation success rate
- ✅ Prometheus metrics export correctly
- ✅ Docker health checks work as expected

**Test date:** May 14, 2026

---

## Related Documentation

- [Docker Deployment](docker.md) - Container setup
- [Production Guide](production.md) - Full deployment guide
- [Troubleshooting](troubleshooting.md) - Common issues

---

**Last updated:** May 14, 2026  
**Version:** 1.0.0
