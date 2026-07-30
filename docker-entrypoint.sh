#!/bin/bash
# A.B.S.O.L.U.T.E. Docker Entrypoint
# Initializes data directory with seed databases on first run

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

# Execute the main command (uvicorn)
exec "$@"
