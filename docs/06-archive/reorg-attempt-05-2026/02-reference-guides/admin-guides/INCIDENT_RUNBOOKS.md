# A.B.S.O.L.U.T.E. — Incident Response Runbooks

**RealityForge Ω-7 MAXIMA** | Operations Reference  
Contact: cityobukhov@gmail.com | Telegram: @mironov_absolute

All runbooks assume the production stack is running via `docker-compose.prod.yml`.  
Alert notifications arrive via Alertmanager → Telegram. Each runbook maps to one or more Prometheus alert rules.

---

## Runbook Index

| Alert Name | Severity | Runbook |
|------------|----------|---------|
| `AbsoluteAPIDown` | critical | [RB-001: API Gateway Down](#rb-001-api-gateway-down) |
| `CriticalErrorRate` / `HighErrorRate` | critical/warning | [RB-002: High Error Rate](#rb-002-high-error-rate) |
| `WASMEngineDown` / `WASMEngineDegraded` | critical/warning | [RB-003: WASM Engine Degradation](#rb-003-wasm-engine-degradation) |
| `LicenseServerDown` | critical | [RB-004: License Server Down](#rb-004-license-server-down) |
| `RedisDown` | critical | [RB-005: Redis Down](#rb-005-redis-down) |
| `AuthBruteForce` | security | [RB-006: Auth Brute Force Attack](#rb-006-auth-brute-force-attack) |
| `RLSViolationsBurst` | security | [RB-007: RLS Violations Burst](#rb-007-rls-violations-burst) |
| — | P0 | [RB-008: JWT Secret Leak](#rb-008-jwt-secret-leak) |
| — | P1 | [RB-009: Database Connection Exhaustion](#rb-009-database-connection-exhaustion) |

---

## RB-001: API Gateway Down

**Alert:** `AbsoluteAPIDown` — API unreachable for 2 minutes  
**Impact:** All client requests fail. No revenue. SLA breach.

### Diagnosis

```bash
# 1. Check container status
docker ps --filter name=absolute-api-gateway

# 2. Check logs (last 100 lines)
docker logs --tail 100 absolute-api-gateway

# 3. Check health endpoint directly
curl -sf http://localhost:8000/health || echo "UNREACHABLE"

# 4. Check resource limits
docker stats absolute-api-gateway --no-stream
```

### Resolution

**Container crashed:**
```bash
docker restart absolute-api-gateway
# Wait 30s, then verify
sleep 30 && curl http://localhost:8000/health
```

**OOM killed (memory limit hit):**
```bash
# Check if limit was hit
docker inspect absolute-api-gateway | grep -A5 '"OOMKilled"'
# Restart and monitor
docker restart absolute-api-gateway
docker stats absolute-api-gateway
```

**WASM init failure on startup:**
```bash
# Look for WASM error in logs
docker logs absolute-api-gateway 2>&1 | grep -i "wasm\|wasmtime\|error"
# If WASM binary missing/corrupt — rebuild image
docker compose -f docker-compose.prod.yml up --build api-gateway
```

**Disk full:**
```bash
df -h /var/lib/docker
# Clear old images/containers
docker system prune --volumes
```

---

## RB-002: High Error Rate

**Alert:** `HighErrorRate` (>5% for 5 min) or `CriticalErrorRate` (>15% for 2 min)  
**Impact:** Degraded service; clients receiving 5xx responses.

### Diagnosis

```bash
# 1. Check recent error logs
docker logs --tail 200 absolute-api-gateway 2>&1 | grep -E "ERROR|500|502|503"

# 2. Check Prometheus for which endpoints are failing
# Open: http://localhost:9090
# Query: rate(http_requests_total{status=~"5.."}[5m]) by (endpoint)

# 3. Check if error is in a specific module
curl -s http://localhost:8000/benchmark/quick \
  -H "Authorization: Bearer <admin-token>"
```

### Resolution

**Database connection errors:**
```bash
docker logs absolute-postgres --tail 50
# Check PgBouncer pool status
docker exec absolute-pgbouncer psql -h localhost -p 6432 -U absolute pgbouncer -c "SHOW POOLS;"
```

**License server connection errors:**
```bash
curl http://localhost:8001/health
docker logs absolute-license-server --tail 50
```

**Python exception (unhandled):**
```bash
# Get full traceback
docker logs absolute-api-gateway 2>&1 | grep -A 20 "Traceback"
```

---

## RB-003: WASM Engine Degradation

**Alert:** `WASMEngineDown` (throughput = 0) or `WASMEngineDegraded` (<1M ops/sec)  
**Impact:** WASM tier computations (1024–5B qubits) fail or are very slow. Rust Native still works.

### Diagnosis

```bash
# 1. Quick engine verification
curl -s http://localhost:8000/benchmark/quick | python3 -m json.tool

# 2. Check WASM init in logs
docker logs absolute-api-gateway 2>&1 | grep -i "wasm"

# 3. Check if omega_core.wasm exists inside container
docker exec absolute-api-gateway ls -la /app/engines/omega_core.wasm
```

### Resolution

**WASM binary missing:**
```bash
# Rebuild the production image — WASM binary is baked in at build time
docker compose -f docker-compose.prod.yml build api-gateway
docker compose -f docker-compose.prod.yml up -d api-gateway
```

**Multi-worker WASM contention (degraded throughput):**
```bash
# Verify gunicorn is running with --preload
docker exec absolute-api-gateway ps aux | grep gunicorn
# Should show: gunicorn ... --preload

# If missing --preload, restart forces it (Dockerfile.prod CMD has it)
docker restart absolute-api-gateway
```

**Throughput degraded but not zero (CPU throttle):**
```bash
# Check container CPU limits
docker stats absolute-api-gateway --no-stream
# If consistently at 100% of CPU limit, consider increasing limit in docker-compose.prod.yml
# deploy.resources.limits.cpus: '4' → '8'
```

**Known benchmark thresholds (warm engine):**
- Rust Native @1000 qubits, batch 10k: >100M ops/sec expected
- WASM Log-Scalar, batch 10k: >5M ops/sec expected
- Below 1M ops/sec for either → investigate

---

## RB-004: License Server Down

**Alert:** `LicenseServerDown` — license server unreachable for 5 minutes  
**Impact:** New license validations fail. Clients with cached validation may still work up to cache TTL.

### Diagnosis

```bash
# 1. Health check
curl -sf http://localhost:8001/health

# 2. Container status
docker ps --filter name=absolute-license-server

# 3. Logs
docker logs --tail 100 absolute-license-server
```

### Resolution

**Container down:**
```bash
docker restart absolute-license-server
sleep 15 && curl http://localhost:8001/health
```

**Database migration needed:**
```bash
docker logs absolute-license-server 2>&1 | grep -i "migration\|alembic\|relation.*does not exist"
# If migration errors:
docker exec absolute-license-server alembic upgrade head
docker restart absolute-license-server
```

**Temporary workaround (if license server cannot be restored quickly):**  
The API gateway has a 5-minute license validation cache. Clients already validated will continue working for up to 5 minutes without the license server. No immediate action needed for short outages (<5 min).

For extended outages: notify clients via status page. Do NOT set `ENABLE_LICENSE_VALIDATION=false` in production.

---

## RB-005: Redis Down

**Alert:** `RedisDown` — Redis unreachable for 2 minutes  
**Impact:** Rate limiting falls back to in-memory (per-worker, not shared). JWT revocation stops working (tokens cannot be revoked until Redis is restored). CSRF token store falls back to in-memory.

### Diagnosis

```bash
# 1. Health check
docker exec absolute-redis redis-cli -a "${REDIS_PASSWORD}" ping

# 2. Container status
docker ps --filter name=absolute-redis

# 3. Logs
docker logs --tail 50 absolute-redis
```

### Resolution

**Container down:**
```bash
docker restart absolute-redis
# Verify AOF data intact (appendonly yes is configured)
docker exec absolute-redis redis-cli -a "${REDIS_PASSWORD}" info persistence
```

**AOF corruption:**
```bash
# Redis includes a recovery tool
docker exec absolute-redis redis-check-aof --fix /data/appendonly.aof
docker restart absolute-redis
```

**Out of memory:**
```bash
docker exec absolute-redis redis-cli -a "${REDIS_PASSWORD}" info memory
# maxmemory-policy is allkeys-lru — Redis will evict keys automatically
# If container OOM killed, increase memory limit in docker-compose.prod.yml
```

**After Redis recovery — security steps:**
1. All previously revoked JWT tokens may be active again during the outage window.
2. If outage was > 24h (JWT expiry), no action needed — tokens expired naturally.
3. If outage was < 24h: consider forcing all users to re-authenticate by rotating `JWT_SECRET_KEY`.

---

## RB-006: Auth Brute Force Attack

**Alert:** `AuthBruteForce` — >50 auth failures per minute  
**Impact:** Credential stuffing or password spray in progress.

### Diagnosis

```bash
# 1. Check source IPs (from application logs)
docker logs absolute-api-gateway 2>&1 | grep "401\|login\|auth" | tail -50

# 2. Check rate limit blocks in Redis
docker exec absolute-redis redis-cli -a "${REDIS_PASSWORD}" \
  keys "rate_limit:*" | head -20

# 3. Check license brute force blocks
docker exec absolute-redis redis-cli -a "${REDIS_PASSWORD}" \
  keys "license_fail:*" | head -20
```

### Resolution

**Block IP at nginx level (immediate):**
```bash
# Add to nginx/nginx.conf → geo $blocked_ip block
docker exec absolute-nginx nginx -t  # validate first
docker restart absolute-nginx
```

**Force-block IP in Redis (temporary, 1 hour):**
```bash
docker exec absolute-redis redis-cli -a "${REDIS_PASSWORD}" \
  SETEX "manual_block:<IP>" 3600 "1"
```

**If credentials were compromised:**
1. Identify affected user_id from logs.
2. Suspend via admin API: `POST /admin/users/<user_id>/suspend`
3. Revoke all tokens: `DELETE /admin/users/<user_id>/tokens`
4. Notify user to reset password.

---

## RB-007: RLS Violations Burst

**Alert:** `RLSViolationsBurst` — >10 RLS violations per minute  
**Impact:** A client is attempting to access another client's data. Could be a bug or active attack.

### Diagnosis

```bash
# 1. Check audit log for recent RLS violations
curl -H "Authorization: Bearer <admin-token>" \
  "http://localhost:8000/api/v1/admin/audit-log?event_type=rls_violation&limit=50"

# 2. Check which user/license triggered violations
docker logs absolute-api-gateway 2>&1 | grep -i "rls\|violation\|403" | tail -30
```

### Resolution

**If isolated to one user (bug in their code):**
1. Contact the client: their code is sending wrong license keys or user IDs.
2. No immediate action unless persistent.

**If systematic (active data exfiltration attempt):**
1. Suspend the license: `POST /admin/licenses/<key>/suspend`
2. Revoke their JWT tokens: `DELETE /admin/users/<user_id>/tokens`
3. Document for legal.

---

## RB-008: JWT Secret Leak

**Trigger:** JWT_SECRET_KEY exposed in logs, git history, or environment dump.  
**Impact:** Attacker can forge arbitrary JWT tokens as any user including admin.  
**Priority: P0 — Execute immediately.**

### Steps

```bash
# Step 1: Rotate JWT_SECRET_KEY immediately
python -c "import secrets; print(secrets.token_hex(64))"
# Update .env with new value

# Step 2: Restart all services (invalidates ALL existing tokens — users must re-login)
docker compose -f docker-compose.prod.yml up -d

# Step 3: Flush Redis revocation list (no longer needed — all old tokens invalid)
docker exec absolute-redis redis-cli -a "${REDIS_PASSWORD}" FLUSHDB

# Step 4: Audit logs for suspicious activity during exposure window
docker logs absolute-api-gateway 2>&1 | \
  grep -E "admin|DELETE|suspend|issue" | grep "<exposure-start-timestamp>"

# Step 5: Check for unauthorized admin actions
curl -H "Authorization: Bearer <new-admin-token>" \
  "http://localhost:8000/api/v1/admin/audit-log?limit=200"
```

**User communication:**  
All users will be logged out immediately (tokens invalidated). Send notification:  
> "A security update required all active sessions to be reset. Please log in again."

---

## RB-009: Database Connection Exhaustion

**Trigger:** API returns 503 or logs show "connection pool exhausted" / "too many connections"  
**Impact:** New requests fail. Existing long-running requests may complete.

### Diagnosis

```bash
# 1. Check PgBouncer pool status
docker exec absolute-pgbouncer \
  psql -h localhost -p 6432 -U absolute pgbouncer -c "SHOW POOLS;"

# 2. Check PostgreSQL max connections
docker exec absolute-postgres \
  psql -U absolute -c "SELECT count(*) FROM pg_stat_activity;"

# 3. Check for idle connections not being returned
docker exec absolute-postgres \
  psql -U absolute -c \
  "SELECT state, count(*) FROM pg_stat_activity GROUP BY state;"
```

### Resolution

**Kill idle connections (immediate relief):**
```bash
docker exec absolute-postgres psql -U absolute -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity
   WHERE state = 'idle' AND state_change < NOW() - INTERVAL '5 minutes';"
```

**Restart PgBouncer (clears stale pool):**
```bash
docker restart absolute-pgbouncer
```

**Long-term fix:**  
If this recurs, increase `PGBOUNCER_DEFAULT_POOL_SIZE` in `docker-compose.yml` or investigate connection leaks in the application (unclosed async sessions).

---

## Escalation

| Situation | Contact |
|-----------|---------|
| Data breach | cityobukhov@gmail.com (immediate) |
| Sustained attack | Notify upstream hosting provider |
| License contract dispute | cityobukhov@gmail.com |
| All alerts resolved | Update incident log in `docs/for-admin/` |

---

*A.B.S.O.L.U.T.E. Incident Runbooks | RealityForge Ω-7 MAXIMA*
