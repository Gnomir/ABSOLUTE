# System Administration Guides

## Overview
This document provides comprehensive system administration guides for managing the RealityForge system. The system implements Linear Mathematics with O(√N) complexity and features a dual-core architecture with Rust and Python, 12 specialized Digital Specnaz agents, and seven-level security architecture with four foundational principles.

## System Architecture Overview

### Core Components
1. **Dual-Core Engine**: Primary Rust core with Python fallback
2. **Linear Mathematics Coordinator**: Agent coordination with O(√N) complexity
3. **Digital Specnaz Agents**: 12 specialized agents for various tasks
4. **Enhanced Security Manager**: Seven-level security with four foundations
5. **API Layer**: RESTful endpoints with authentication

### System Dependencies
- PostgreSQL database
- Redis cache
- Rust runtime
- Python 3.9+
- System memory and CPU resources

## Daily Operations

### 1. System Startup
```bash
# Start the application
cd /path/to/server_new
source venv/bin/activate
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000

# Or using systemd service
sudo systemctl start realityforge-app
```

### 2. System Shutdown
```bash
# Graceful shutdown
sudo systemctl stop realityforge-app

# Or find and kill the process
ps aux | grep gunicorn
kill -TERM <PID>
```

### 3. Health Monitoring
```bash
# Check system health
curl http://localhost:8000/health

# Monitor logs
tail -f logs/application.log

# Check system resources
htop
df -h
free -m
```

### 4. Service Status Checks
```bash
# Check if services are running
sudo systemctl status realityforge-app
sudo systemctl status postgresql
sudo systemctl status redis

# Check network connections
netstat -tuln | grep :8000
```

## User Management

### 1. Adding New Users
```bash
# Use the admin API or direct database insertion
curl -X POST http://localhost:8000/admin/users \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "newuser",
    "email": "newuser@example.com",
    "permissions": ["read", "write"]
  }'
```

### 2. Managing User Permissions
```bash
# Update user permissions
curl -PUT http://localhost:8000/admin/users/{user_id} \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "permissions": ["read", "write", "admin"]
  }'
```

### 3. Deactivating Users
```bash
# Deactivate a user account
curl -PUT http://localhost:8000/admin/users/{user_id}/deactivate \
  -H "Authorization: Bearer <admin_token>"
```

## Security Management

### 1. Token Management
```bash
# Check active tokens
# Tokens are stored in memory and invalidated on restart
# Monitor token usage in logs
grep "token_created\|token_invalidated" logs/application.log
```

### 2. Security Event Monitoring
```bash
# Monitor security events
grep "security_event\|unauthorized\|blocked" logs/application.log

# Check security metrics
curl http://localhost:8000/admin/security/metrics
```

### 3. Blacklisting Tokens
```bash
# Manually blacklist a token
curl -POST http://localhost:8000/admin/tokens/blacklist \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{"token": "<token_to_blacklist>"}'
```

### 4. Security Level Adjustment
```bash
# Adjust security temper level
# This requires restarting the service with new environment variable
sudo vim /etc/systemd/system/realityforge-app.service
# Change Environment="SECURITY_TEMPER_LEVELS=8"
sudo systemctl daemon-reload
sudo systemctl restart realityforge-app
```

## Performance Monitoring

### 1. Resource Utilization
```bash
# Monitor CPU and memory usage
top -p $(pgrep -f gunicorn)
# Or use htop for a better interface
htop

# Monitor disk usage
df -h
du -sh /path/to/server_new/*

# Monitor network usage
iftop
```

### 2. Application Metrics
```bash
# Check application-specific metrics
curl http://localhost:8000/admin/metrics

# Monitor verification performance
curl http://localhost:8000/dual-core-status
curl http://localhost:8000/v1/linear-math/metrics
```

### 3. Database Performance
```sql
-- Check database performance
-- Connect to PostgreSQL
psql -U postgres -d realityforge_db

-- Check active connections
SELECT count(*) FROM pg_stat_activity;

-- Check slow queries
EXPLAIN ANALYZE SELECT * FROM verification_results WHERE created_at > NOW() - INTERVAL '1 hour';
```

### 4. Redis Cache Performance
```bash
# Connect to Redis
redis-cli

# Check cache hit/miss ratios
INFO stats

# Check memory usage
INFO memory
```

## Backup and Recovery

### 1. Database Backups
```bash
# Daily backup script
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backup/realityforge"
mkdir -p $BACKUP_DIR

pg_dump -h localhost -U realityforge_user -d realityforge_db > $BACKUP_DIR/db_backup_$DATE.sql
gzip $BACKUP_DIR/db_backup_$DATE.sql

# Keep only last 7 days of backups
find $BACKUP_DIR -name "*.sql.gz" -mtime +7 -delete
```

### 2. Configuration Backups
```bash
# Backup configuration files
tar -czf /backup/config/realityforge_config_$(date +%Y%m%d_%H%M%S).tar.gz .env config.py
```

### 3. Application Data Backups
```bash
# Backup application logs and data
rsync -av /path/to/server_new/logs/ /backup/logs/
rsync -av /path/to/server_new/data/ /backup/data/
```

### 4. Recovery Procedures
```bash
# Restore database from backup
gunzip -c /backup/realityforge/db_backup_YYYYMMDD_HHMMSS.sql.gz | psql -h localhost -U realityforge_user -d realityforge_db

# Restore configuration
tar -xzf /backup/config/realityforge_config_YYYYMMDD_HHMMSS.tar.gz -C /path/to/server_new/

# Restart services after recovery
sudo systemctl restart realityforge-app
sudo systemctl restart postgresql
```

## Troubleshooting

### 1. Common Issues and Solutions

#### Issue: Application Won't Start
**Symptoms**: Service fails to start, logs show errors
**Solutions**:
```bash
# Check logs for specific errors
sudo journalctl -u realityforge-app -f

# Verify environment variables
printenv | grep REALITYFORGE

# Check if dependencies are installed
python -c "import fastapi; import sqlalchemy"

# Verify database connectivity
python -c "from sqlalchemy import create_engine; engine = create_engine('postgresql://...'); engine.connect()"
```

#### Issue: Slow Performance
**Symptoms**: High response times, resource exhaustion
**Solutions**:
```bash
# Check resource usage
htop

# Monitor database queries
sudo tail -f /var/log/postgresql/postgresql-*.log

# Check cache effectiveness
redis-cli INFO stats

# Adjust worker count if needed
sudo vim /etc/systemd/system/realityforge-app.service
# Change worker count: gunicorn main:app -w 8 ...
sudo systemctl daemon-reload && sudo systemctl restart realityforge-app
```

#### Issue: Security Alerts
**Symptoms**: Unauthorized access attempts, blocked requests
**Solutions**:
```bash
# Check security logs
grep -i security logs/application.log
grep -i unauthorized logs/application.log

# Check IP addresses of blocked requests
grep "blocked" logs/application.log | awk '{print $NF}' | sort | uniq -c

# Adjust security settings if needed
# Consider adding trusted IPs to whitelist if appropriate
```

#### Issue: Database Connection Problems
**Symptoms**: Database errors, connection timeouts
**Solutions**:
```bash
# Check if PostgreSQL is running
sudo systemctl status postgresql

# Check connection limits
psql -U postgres -d realityforge_db -c "SHOW max_connections;"
psql -U postgres -d realityforge_db -c "SELECT count(*) FROM pg_stat_activity;"

# Restart PostgreSQL if needed
sudo systemctl restart postgresql
```

### 2. Diagnostic Commands
```bash
# Check system status
systemctl status realityforge-app postgresql redis

# Check network connections
netstat -tulnp | grep :8000

# Check application logs
journalctl -u realityforge-app -f

# Check database logs
tail -f /var/log/postgresql/postgresql-*.log

# Check Redis status
redis-cli ping

# Check disk space
df -h

# Check memory usage
free -m

# Check CPU usage
top -p $(pgrep -f gunicorn)
```

## Maintenance Tasks

### 1. Regular Maintenance Schedule

#### Daily Tasks
- Check system health and logs
- Verify service status
- Monitor resource usage
- Check for security events

#### Weekly Tasks
- Review performance metrics
- Check backup completion
- Update system packages
- Review application logs for patterns

#### Monthly Tasks
- Database maintenance (vacuum, analyze)
- Security audit
- Performance tuning
- Capacity planning

### 2. Database Maintenance
```sql
-- Connect to PostgreSQL
psql -U postgres -d realityforge_db

-- Run maintenance operations
VACUUM ANALYZE;
REINDEX DATABASE realityforge_db;
```

### 3. Log Rotation
```bash
# Configure logrotate
sudo vim /etc/logrotate.d/realityforge

/path/to/server_new/logs/*.log {
    daily
    missingok
    rotate 52
    compress
    delaycompress
    notifempty
    copytruncate
}
```

## Updates and Upgrades

### 1. Application Updates
```bash
# Backup current version
tar -czf backup_$(date +%Y%m%d_%H%M%S).tar.gz /path/to/server_new/

# Pull latest changes
git pull origin main

# Update Python dependencies
source venv/bin/activate
pip install --upgrade -r requirements.txt

# Update Rust components
cd holomisha_psi_rust
git pull origin main
cargo build --release
cd ..

# Run database migrations if needed
alembic upgrade head

# Restart service
sudo systemctl restart realityforge-app
```

### 2. Security Updates
```bash
# Update system packages
sudo apt update && sudo apt upgrade

# Update Python dependencies for security fixes
source venv/bin/activate
pip list --outdated
pip install --upgrade --requirement requirements.txt

# Check for Rust dependency updates
cd holomisha_psi_rust
cargo update
cargo build --release
cd ..
```

## Disaster Recovery

### 1. Emergency Procedures
```bash
# Immediate response to system failure
# 1. Document the issue
# 2. Switch to backup system if available
# 3. Notify stakeholders
# 4. Begin recovery process

# Switch to backup system
sudo systemctl stop production-realityforge-app
sudo systemctl start backup-realityforge-app
```

### 2. Recovery Steps
```bash
# Full system recovery procedure
# 1. Restore from latest backup
# 2. Verify system integrity
# 3. Restore configuration
# 4. Start services
# 5. Verify functionality
# 6. Document the incident
```

## Monitoring and Alerting

### 1. Setting Up Monitoring
```bash
# Example monitoring script
#!/bin/bash
# monitor.sh

# Check if application is responsive
if ! curl -f http://localhost:8000/health >/dev/null 2>&1; then
    echo "$(date): Application health check failed" | mail -s "RealityForge Alert" admin@example.com
fi

# Check disk usage
USAGE=$(df / | tail -1 | awk '{print $5}' | sed 's/%//')
if [ $USAGE -gt 80 ]; then
    echo "$(date): Disk usage is ${USAGE}%" | mail -s "RealityForge Alert" admin@example.com
fi
```

### 2. Log Monitoring
```bash
# Monitor for specific error patterns
tail -f logs/application.log | grep -E "(ERROR|CRITICAL|FATAL)" | \
while read line; do
    echo "$line" | mail -s "RealityForge Error Alert" admin@example.com
done
```

## Configuration Management

### 1. Environment Configuration
```bash
# Manage environment variables securely
# Store sensitive information in environment variables, not in code
# Use .env files for development, but never commit them
# Use systemd environment files for production
```

### 2. Service Configuration
```bash
# Example systemd service file
# /etc/systemd/system/realityforge-app.service

[Unit]
Description=RealityForge Application
After=network.target

[Service]
Type=simple
User=appuser
WorkingDirectory=/path/to/server_new
Environment=DATABASE_URL=postgresql://user:pass@localhost/db
Environment=SECRET_KEY=your-secret-key
ExecStart=/path/to/server_new/venv/bin/gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
Restart=always

[Install]
WantedBy=multi-user.target
```

## Performance Tuning

### 1. Worker Configuration
```bash
# Optimize worker count based on CPU cores
# Formula: (2 * CPU cores) + 1
# For 4-core system: 9 workers
# For 8-core system: 17 workers

# Update systemd service file
sudo vim /etc/systemd/system/realityforge-app.service
# Change: gunicorn main:app -w 9 ...
sudo systemctl daemon-reload
sudo systemctl restart realityforge-app
```

### 2. Database Optimization
```sql
-- Optimize database performance
-- Create indexes on frequently queried columns
CREATE INDEX idx_verification_results_created_at ON verification_results (created_at);
CREATE INDEX idx_projects_owner_id ON projects (owner_id);

-- Analyze tables for query planner
ANALYZE verification_results;
ANALYZE projects;
```

### 3. Caching Optimization
```bash
# Configure Redis for optimal performance
# In redis.conf:
# - Increase maxmemory
# - Set appropriate eviction policy
# - Enable persistence

# Example Redis configuration
maxmemory 2gb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000
```

This comprehensive system administration guide ensures that RealityForge administrators can effectively manage, monitor, and maintain the Linear Mathematics system with O(√N) complexity and dual-core architecture.
