# Troubleshooting Procedures

## Overview
This document provides comprehensive troubleshooting procedures for the RealityForge system. The system implements Linear Mathematics with O(√N) complexity and features a dual-core architecture with Rust and Python, 12 specialized Digital Specnaz agents, and seven-level security architecture with four foundational principles.

## Diagnostic Tools and Commands

### System Health Checks
```bash
# Check overall system health
curl -s http://localhost:8000/health | jq '.'

# Check dual-core engine status
curl -s http://localhost:8000/dual-core-status | jq '.'

# Check Linear Mathematics coordinator status
curl -s http://localhost:8000/v1/linear-math/coordinator-status | jq '.'

# Check Linear Mathematics metrics
curl -s http://localhost:8000/v1/linear-math/metrics | jq '.'
```

### System Resource Monitoring
```bash
# Check CPU and memory usage
top -p $(pgrep -f gunicorn) -d 1

# Monitor disk space
df -h

# Monitor memory usage
free -m

# Check network connections
netstat -tulnp | grep :8000
ss -tulnp | grep :8000

# Check file descriptors
lsof -p $(pgrep -f gunicorn) | wc -l
```

### Log Analysis
```bash
# Monitor application logs
tail -f logs/application.log

# Monitor PostgreSQL logs
tail -f /var/log/postgresql/postgresql-*.log

# Monitor Redis logs
redis-cli MONITOR

# Search for specific errors in logs
grep -i "error\|exception\|critical" logs/application.log
grep -i "timeout\|connection refused" logs/application.log
```

## Common Issues and Solutions

### 1. Application Startup Issues

#### Symptom: Application fails to start
**Diagnosis:**
```bash
# Check if the service is running
systemctl status realityforge-app

# Check application logs
journalctl -u realityforge-app -f

# Check if required services are running
systemctl status postgresql redis
```

**Solutions:**
1. **Missing Dependencies:**
```bash
# Verify Python dependencies
source venv/bin/activate
pip list | grep -E "(fastapi|sqlalchemy|structlog|numpy|scipy)"

# Install missing dependencies
pip install -r requirements.txt
```

2. **Configuration Issues:**
```bash
# Verify environment variables
env | grep REALITYFORGE

# Check if configuration file is valid
python -c "from config import CONFIG; print(CONFIG.dict())"
```

3. **Database Connection Issues:**
```bash
# Test database connection
python -c "
from sqlalchemy import create_engine
engine = create_engine('postgresql://user:password@localhost:5432/db')
conn = engine.connect()
print('Connection successful')
conn.close()
"
```

4. **Rust Binary Issues:**
```bash
# Check if Rust is installed
rustc --version

# Check if Rust binaries are compiled
ls -la holomisha_psi_rust/target/release/

# Recompile if needed
cd holomisha_psi_rust && cargo build --release && cd ..
```

### 2. Performance Issues

#### Symptom: Slow response times or high resource usage
**Diagnosis:**
```bash
# Monitor resource usage
htop

# Check application metrics
curl -s http://localhost:8000/admin/metrics

# Monitor database queries
psql -U postgres -d realityforge_db -c "\timing on" -c "SELECT COUNT(*) FROM verification_results;"

# Check for slow queries
psql -U postgres -d realityforge_db -c "SELECT * FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 5;"
```

**Solutions:**
1. **Optimize Worker Count:**
```bash
# Calculate optimal worker count: (2 * CPU cores) + 1
# For 4-core system: 9 workers
# Update systemd service file
sudo vim /etc/systemd/system/realityforge-app.service
# Change: gunicorn main:app -w 9 ...
sudo systemctl daemon-reload
sudo systemctl restart realityforge-app
```

2. **Database Indexing:**
```sql
-- Add indexes to frequently queried columns
psql -U postgres -d realityforge_db << EOF
CREATE INDEX IF NOT EXISTS idx_verification_results_project_id ON verification_results(project_id);
CREATE INDEX IF NOT EXISTS idx_verification_results_created_at ON verification_results(created_at);
CREATE INDEX IF NOT EXISTS idx_verification_results_status ON verification_results(status);
EOF
```

3. **Memory Optimization:**
```bash
# Increase swap space if needed
sudo swapon --show
# Add swap if necessary
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### 3. Security-Related Issues

#### Symptom: Authentication failures or security alerts
**Diagnosis:**
```bash
# Check security-related logs
grep -i "auth\|token\|security\|blocked" logs/application.log

# Check token validity
curl -s -H "Authorization: Bearer <token>" http://localhost:8000/health

# Monitor security metrics
curl -s http://localhost:8000/admin/security/metrics
```

**Solutions:**
1. **Token Issues:**
```bash
# Regenerate tokens if needed
curl -X POST http://localhost:8000/token \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "password"}'
```

2. **Security Configuration:**
```bash
# Verify security settings
env | grep SECURITY
python -c "from config import CONFIG; print(f'Security temper levels: {CONFIG.SECURITY_TEMPER_LEVELS}')"
```

### 4. Database Issues

#### Symptom: Database connection errors or slow queries
**Diagnosis:**
```bash
# Check PostgreSQL status
systemctl status postgresql

# Check active connections
psql -U postgres -d realityforge_db -c "SELECT count(*) FROM pg_stat_activity;"

# Check database size
psql -U postgres -d realityforge_db -c "SELECT pg_size_pretty(pg_database_size('realityforge_db'));"
```

**Solutions:**
1. **Connection Limits:**
```sql
-- Check and adjust connection limits
psql -U postgres -d realityforge_db -c "SHOW max_connections;"
-- If needed, update postgresql.conf and restart PostgreSQL
```

2. **Database Maintenance:**
```sql
-- Run maintenance operations
psql -U postgres -d realityforge_db -c "VACUUM ANALYZE;"
psql -U postgres -d realityforge_db -c "REINDEX DATABASE realityforge_db;"
```

### 5. Linear Mathematics Issues

#### Symptom: Linear Mathematics operations failing or producing incorrect results
**Diagnosis:**
```bash
# Test Linear Mathematics functionality
curl -X POST http://localhost:8000/v1/linear-math/transform \
  -H "Content-Type: application/json" \
  -d '{"input_vector": [1.0, 2.0, 3.0]}'

# Test system solving
curl -X POST http://localhost:8000/v1/linear-math/solve-system \
  -H "Content-Type: application/json" \
  -d '{"coefficients": [[2.0, 1.0], [1.0, 2.0]], "constants": [5.0, 4.0]}'
```

**Solutions:**
1. **Mathematical Library Issues:**
```bash
# Verify NumPy and SciPy installations
python -c "import numpy as np; print(np.__version__); import scipy; print(scipy.__version__)"

# Reinstall if needed
pip uninstall numpy scipy
pip install numpy scipy
```

2. **Precision Issues:**
```bash
# Check precision settings
python -c "
import numpy as np
print(f'Machine epsilon: {np.finfo(float).eps}')
print(f'Default precision: {np.finfo(float).precision}')
"
```

### 6. Agent Coordination Issues

#### Symptom: Digital Specnaz agents not coordinating properly
**Diagnosis:**
```bash
# Check agent status
curl -s http://localhost:8000/v1/linear-math/coordinator-status | jq '.agent_coordination'

# Test agent coordination
curl -X POST http://localhost:8000/v1/linear-math/verification \
  -H "Content-Type: application/json" \
  -d '{"code_artifact": "test", "verification_type": "formal"}'
```

**Solutions:**
1. **Coordinator Issues:**
```bash
# Restart coordinator if needed
# The coordinator is part of the Linear Mathematics module
# Restart the main application service
sudo systemctl restart realityforge-app
```

## Advanced Troubleshooting

### 1. Debugging with Python Debugger
```bash
# Start application in debug mode
gdb python3
(gdb) run -m pdb main.py

# Or use Python's built-in debugger
python -m pdb -c continue main.py
```

### 2. Memory Profiling
```bash
# Install memory profiler
pip install memory-profiler psutil

# Profile memory usage
python -m memory_profiler main.py
```

### 3. Performance Profiling
```bash
# Install profiling tools
pip install cProfile flameprof

# Profile performance
python -m cProfile -o profile.stats main.py
```

### 4. Network Diagnostics
```bash
# Check network connectivity
ping localhost
telnet localhost 8000

# Check for port conflicts
sudo lsof -i :8000

# Network performance test
iperf3 -c localhost -p 8000
```

## Log Analysis Patterns

### Error Pattern Recognition
```bash
# Common error patterns to watch for
ERROR_PATTERNS=(
    "Connection refused"
    "Timeout"
    "DatabaseError"
    "OperationalError"
    "Unauthorized"
    "Blocked"
    "Verification failed"
    "Rust binary not found"
    "Linear Mathematics error"
)

# Search for patterns in logs
for pattern in "${ERROR_PATTERNS[@]}"; do
    echo "=== $pattern ==="
    grep -i "$pattern" logs/application.log | tail -5
    echo ""
done
```

### Performance Bottleneck Detection
```bash
# Look for slow operations
grep "duration" logs/application.log | awk '$NF > 1000 {print}'  # Operations taking >1000ms

# Look for high resource usage
grep -i "memory\|cpu" logs/application.log
```

## Recovery Procedures

### 1. Service Recovery
```bash
# Restart the service
sudo systemctl restart realityforge-app

# If restart fails, try stopping and starting separately
sudo systemctl stop realityforge-app
sleep 5
sudo systemctl start realityforge-app

# Check status after restart
sudo systemctl status realityforge-app
```

### 2. Database Recovery
```bash
# If database is corrupted
sudo systemctl stop postgresql
sudo -u postgres pg_resetwal --force
sudo systemctl start postgresql

# Restore from backup if needed
gunzip -c /backup/db_backup_YYYYMMDD.sql.gz | psql -U postgres -d realityforge_db
```

### 3. Application State Recovery
```bash
# Clear cache if needed
redis-cli FLUSHALL

# Reset application state if needed
# This would involve clearing temporary files, resetting counters, etc.
sudo rm -rf /tmp/realityforge-*
```

## Diagnostic Scripts

### 1. Comprehensive Health Check Script
```bash
#!/bin/bash
# health_check.sh

echo "=== RealityForge System Health Check ==="
echo "Timestamp: $(date)"
echo ""

echo "--- System Resources ---"
echo "CPU Usage:"
top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1
echo "Memory Usage:"
free | grep Mem | awk '{printf("%.2f%%"), $3/$2 * 100.0}'
echo "Disk Usage:"
df -h | grep -E '^/dev/' | awk '{print $1 ": " $5 " used"}'
echo ""

echo "--- Service Status ---"
echo "RealityForge App: $(systemctl is-active realityforge-app)"
echo "PostgreSQL: $(systemctl is-active postgresql)"
echo "Redis: $(systemctl is-active redis)"
echo ""

echo "--- Application Health ---"
APP_HEALTH=$(curl -s http://localhost:8000/health | jq -r '.status')
echo "Application Status: $APP_HEALTH"
if [ "$APP_HEALTH" = "healthy" ]; then
    DUAL_CORE_STATUS=$(curl -s http://localhost:8000/dual-core-status | jq -r '.active_core')
    echo "Active Core: $DUAL_CORE_STATUS"
else
    echo "Application is unhealthy!"
fi
echo ""

echo "--- Recent Errors ---"
ERROR_COUNT=$(grep -i "error\|exception" logs/application.log | wc -l)
echo "Recent Errors: $ERROR_COUNT"
if [ $ERROR_COUNT -gt 0 ]; then
    echo "Last 5 errors:"
    grep -i "error\|exception" logs/application.log | tail -5
fi
```

### 2. Performance Monitoring Script
```bash
#!/bin/bash
# performance_monitor.sh

echo "=== Performance Metrics ==="
echo "Time: $(date)"
echo ""

echo "--- Application Metrics ---"
curl -s http://localhost:8000/v1/linear-math/metrics | jq '.'

echo "--- System Metrics ---"
echo "Load Average:"
uptime | awk -F'load average:' '{print $2}'

echo "Top 5 processes by CPU:"
ps aux --sort=-%cpu | head -6

echo "Top 5 processes by Memory:"
ps aux --sort=-%mem | head -6
```

## Escalation Procedures

### When to Escalate
Escalate issues to senior administrators when:
1. System is completely down and cannot be recovered
2. Security breaches are suspected
3. Data corruption occurs
4. Performance issues persist after optimization
5. Unknown errors occur that are not covered in this guide

### Escalation Contacts
- Primary: admin@realityforge.example.com
- Secondary: ops@realityforge.example.com
- Emergency: emergency@realityforge.example.com

### Information to Provide
When escalating, provide:
1. System logs from the past hour
2. Output of health checks
3. Steps already taken to resolve the issue
4. Impact assessment
5. Timeframe for resolution needed

## Preventive Measures

### Regular Maintenance
1. **Daily:**
   - Check system health
   - Review logs for errors
   - Verify service status

2. **Weekly:**
   - Update system packages
   - Check disk space
   - Review performance metrics

3. **Monthly:**
   - Run database maintenance
   - Update application
   - Review security settings

### Monitoring Setup
```bash
# Set up monitoring with cron
crontab -e
# Add monitoring tasks
*/5 * * * * /path/to/health_check.sh >> /var/log/health_monitor.log 2>&1
0 1 * * * /usr/bin/psql -U postgres -d realityforge_db -c "VACUUM ANALYZE;"
```

This comprehensive troubleshooting guide provides systematic approaches to diagnose and resolve issues in the RealityForge system with its Linear Mathematics O(√N) complexity and dual-core architecture.
