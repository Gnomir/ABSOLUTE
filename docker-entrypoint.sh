#!/bin/bash
# A.B.S.O.L.U.T.E. Docker Entrypoint
# Initializes data directory with seed databases on first run, applies
# pending Alembic migrations against Postgres, then hands off to CMD.

set -e

DATA_DIR="${DATA_DIR:-/app/data}"

mkdir -p "$DATA_DIR"

# Seed databases from /app/data-seed if target doesn't exist yet
SEED_DIR="/app/data-seed"
if [ -d "$SEED_DIR" ]; then
    for f in "$SEED_DIR"/*.db; do
        [ -f "$f" ] || continue
        fname=$(basename "$f")
        if [ ! -f "$DATA_DIR/$fname" ]; then
            cp "$f" "$DATA_DIR/$fname"
            echo "[entrypoint] Seeded $fname from image"
        fi
    done
fi

# ── Apply Alembic migrations (K-305, 19.09.2026, audit/findings/K.md) ──────
# K-304's pre-deployment audit found this container never applied
# migrations at all -- a fresh server deploy with a schema behind head
# would fail silently at the first request touching a missing column,
# not at deploy/start time. alembic/env.py::get_url() ALWAYS targets
# Postgres (never SQLite), so this only runs when a real Postgres target
# is actually configured -- mirroring api/db/database.py's own Postgres-
# vs-SQLite-dev-fallback decision (DB_PASSWORD set, or IS_PRODUCTION, or
# a postgresql-shaped DATABASE_URL) -- otherwise a pure local/demo SQLite
# run would fail here for no reason (no Postgres to connect to at all).
# Retries with a short sleep: in a bare `docker run` deploy (no compose
# depends_on/service_healthy ordering), Postgres may not accept
# connections yet on the container's first few seconds.
if [ -n "$DB_PASSWORD" ] || [ -n "$IS_PRODUCTION" ] || \
   { [ -n "$DATABASE_URL" ] && [[ "$DATABASE_URL" == postgresql* ]]; }; then
    echo "[entrypoint] Postgres configured -- applying Alembic migrations..."
    ATTEMPT=0
    MAX_ATTEMPTS=30
    until alembic upgrade head; do
        ATTEMPT=$((ATTEMPT + 1))
        if [ "$ATTEMPT" -ge "$MAX_ATTEMPTS" ]; then
            echo "[entrypoint] FATAL: alembic upgrade head failed after $MAX_ATTEMPTS attempts -- refusing to start with a possibly-stale schema." >&2
            exit 1
        fi
        echo "[entrypoint] Migration attempt $ATTEMPT failed (Postgres may still be starting) -- retrying in 2s..."
        sleep 2
    done
    echo "[entrypoint] Migrations applied -- schema at head."
else
    echo "[entrypoint] No Postgres configured (DB_PASSWORD/DATABASE_URL/IS_PRODUCTION unset) -- skipping migrations (SQLite dev fallback)."
fi

# Execute the main command (uvicorn/gunicorn)
exec "$@"
