#!/usr/bin/env bash
# A.B.S.O.L.U.T.E. — Production Backup Script
# Author: Inventor Mironov Mykhailo Viktorovych
#
# Usage:
#   bash scripts/backup.sh
#
# Cron (daily at 03:00):
#   0 3 * * * /app/scripts/backup.sh >> /var/log/absolute-backup.log 2>&1
#
# Backs up:
#   - PostgreSQL: absolute_production + absolute_licenses
#   - SQLite: users.db + license_server.db
#   - Redis: RDB snapshot
#
# Retention: 30 days (configurable via BACKUP_RETENTION_DAYS)
# Offsite: optional S3 upload (set S3_BUCKET env var)

set -euo pipefail

# ── Config ────────────────────────────────────────────────────────────────────

BACKUP_ROOT="${BACKUP_ROOT:-/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="${BACKUP_ROOT}/${DATE}"
DATA_DIR="${DATA_DIR:-./data}"

PG_CONTAINER="${PG_CONTAINER:-absolute-postgres}"
REDIS_CONTAINER="${REDIS_CONTAINER:-absolute-redis}"
PG_USER="${DB_USER:-absolute_user}"

S3_BUCKET="${S3_BUCKET:-}"   # optional: s3://your-bucket/backups

# ── Helpers ───────────────────────────────────────────────────────────────────

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
fail() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" >&2; exit 1; }

# ── Pre-flight checks ─────────────────────────────────────────────────────────

log "=== A.B.S.O.L.U.T.E. Backup Starting ==="
log "Target directory: ${BACKUP_DIR}"

command -v docker >/dev/null 2>&1 || fail "docker not found"

docker inspect "${PG_CONTAINER}" >/dev/null 2>&1 \
  || fail "PostgreSQL container '${PG_CONTAINER}' not running"

mkdir -p "${BACKUP_DIR}"

# ── PostgreSQL ────────────────────────────────────────────────────────────────

log "Backing up PostgreSQL: absolute_production..."
docker exec "${PG_CONTAINER}" \
  pg_dump -U "${PG_USER}" absolute_production \
  | gzip > "${BACKUP_DIR}/postgres_production_${DATE}.sql.gz" \
  || fail "PostgreSQL backup (absolute_production) failed"
log "  absolute_production: OK ($(du -sh "${BACKUP_DIR}/postgres_production_${DATE}.sql.gz" | cut -f1))"

log "Backing up PostgreSQL: absolute_licenses..."
docker exec "${PG_CONTAINER}" \
  pg_dump -U "${PG_USER}" absolute_licenses \
  | gzip > "${BACKUP_DIR}/postgres_licenses_${DATE}.sql.gz" \
  || fail "PostgreSQL backup (absolute_licenses) failed"
log "  absolute_licenses: OK ($(du -sh "${BACKUP_DIR}/postgres_licenses_${DATE}.sql.gz" | cut -f1))"

# ── SQLite ────────────────────────────────────────────────────────────────────

log "Backing up SQLite databases..."

for db in users.db license_server.db realityforge.db; do
  src="${DATA_DIR}/${db}"
  if [ -f "${src}" ]; then
    cp "${src}" "${BACKUP_DIR}/${db%.db}_${DATE}.db"
    log "  ${db}: OK ($(du -sh "${BACKUP_DIR}/${db%.db}_${DATE}.db" | cut -f1))"
  else
    log "  ${db}: skipped (not found at ${src})"
  fi
done

# ── Redis ─────────────────────────────────────────────────────────────────────

log "Backing up Redis (BGSAVE)..."
if docker inspect "${REDIS_CONTAINER}" >/dev/null 2>&1; then
  if [ -n "${REDIS_PASSWORD:-}" ]; then
    docker exec "${REDIS_CONTAINER}" redis-cli -a "${REDIS_PASSWORD}" BGSAVE
  else
    docker exec "${REDIS_CONTAINER}" redis-cli BGSAVE
  fi
  sleep 3
  docker cp "${REDIS_CONTAINER}:/data/dump.rdb" "${BACKUP_DIR}/redis_${DATE}.rdb" \
    || log "  Redis dump.rdb: not found (AOF-only mode, skipping)"
  log "  Redis: OK"
else
  log "  Redis container not running — skipped"
fi

# ── Verify backups ────────────────────────────────────────────────────────────

log "Verifying backups..."

for f in "${BACKUP_DIR}"/postgres_*.sql.gz; do
  [ -f "$f" ] || continue
  SIZE=$(stat -c%s "$f" 2>/dev/null || stat -f%z "$f")
  if [ "${SIZE}" -lt 100 ]; then
    fail "Backup too small (${SIZE} bytes): ${f}"
  fi
  # Verify gzip integrity
  gzip -t "$f" || fail "Corrupt gzip: ${f}"
  log "  $(basename "$f"): valid (${SIZE} bytes)"
done

# ── Cleanup old backups ───────────────────────────────────────────────────────

log "Removing backups older than ${RETENTION_DAYS} days..."
find "${BACKUP_ROOT}" -maxdepth 1 -type d -mtime "+${RETENTION_DAYS}" \
  -exec rm -rf {} + 2>/dev/null || true
REMAINING=$(find "${BACKUP_ROOT}" -maxdepth 1 -type d | wc -l)
log "  Remaining backup sets: $((REMAINING - 1))"

# ── Optional S3 upload ────────────────────────────────────────────────────────

if [ -n "${S3_BUCKET}" ]; then
  log "Uploading to S3: ${S3_BUCKET}/${DATE}/"
  command -v aws >/dev/null 2>&1 || fail "aws CLI not found (needed for S3 upload)"
  aws s3 cp "${BACKUP_DIR}/" "${S3_BUCKET}/${DATE}/" --recursive --quiet \
    || fail "S3 upload failed"
  log "  S3 upload: OK"
fi

# ── Summary ───────────────────────────────────────────────────────────────────

TOTAL_SIZE=$(du -sh "${BACKUP_DIR}" | cut -f1)
log "=== Backup Complete ==="
log "  Location : ${BACKUP_DIR}"
log "  Total    : ${TOTAL_SIZE}"
log "  Retention: ${RETENTION_DAYS} days"
