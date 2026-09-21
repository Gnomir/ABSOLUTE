#!/bin/bash
# A.B.S.O.L.U.T.E. — creates every database listed in POSTGRES_MULTIPLE_DATABASES
# (comma-separated) on first Postgres container start, in addition to the
# single database the official postgres image already creates from
# POSTGRES_DB.
#
# K-369 (21.09.2026, audit/findings/K.md): docker-compose.prod.yml has set
# POSTGRES_MULTIPLE_DATABASES=absolute_production since it was written, with
# a comment claiming "this creates the second [database]" -- but the
# official postgres:15-alpine image has no built-in support for that
# variable at all (confirmed: zero matches for POSTGRES_MULTIPLE_DATABASES
# in the postgres image's own docker-entrypoint.sh, and zero matches for any
# CREATE DATABASE absolute_production anywhere in this repo before this
# file). A fresh production deploy following docker-compose.prod.yml as
# written would have api-gateway's DATABASE_URL point at a database that
# was never created -- first connection attempt fails, migrations can never
# apply, the container crash-loops. Found while researching a deployment
# manual, fixed before writing one that would have walked a real deploy
# into this failure. Standard community pattern (the same script referenced
# by the official postgres Docker Hub docs' "multiple databases" recipe),
# adapted to just this project's one extra database rather than an
# arbitrary list, since that is all POSTGRES_MULTIPLE_DATABASES is set to
# here.
#
# Runs automatically: mounted into /docker-entrypoint-initdb.d/ (see
# docker-compose.prod.yml's `postgres` service `volumes:`), and the official
# postgres image runs every *.sh and *.sql file there, in filename order,
# on first container start (empty data directory only -- never re-runs
# against an existing volume). Filename is prefixed "00_" so it runs BEFORE
# init_db.sql (alphabetical order) -- not that ordering matters between
# these two specifically (init_db.sql's CREATE TABLE statements run against
# POSTGRES_DB=absolute_licenses, this script only touches
# absolute_production), but keeping database-creation-before-table-creation
# is the safer default ordering if either file ever changes.
set -e

if [ -z "$POSTGRES_MULTIPLE_DATABASES" ]; then
    echo "[init_multiple_databases] POSTGRES_MULTIPLE_DATABASES not set -- nothing to do."
    exit 0
fi

echo "[init_multiple_databases] Creating databases: $POSTGRES_MULTIPLE_DATABASES"

create_database() {
    local database=$1
    echo "[init_multiple_databases]   -> $database"
    # --dbname postgres (the always-present system database) -- psql with
    # no --dbname defaults to a database named after --username, which
    # does not exist yet at this point (only POSTGRES_DB does) and made
    # this fail with "database \"absolute_user\" does not exist" during
    # live testing (K-369). CREATE DATABASE also cannot run while
    # connected to the database being created, so "postgres" is correct
    # here regardless.
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
        SELECT 'CREATE DATABASE $database'
        WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$database')\gexec
        GRANT ALL PRIVILEGES ON DATABASE $database TO $POSTGRES_USER;
EOSQL
}

IFS=',' read -ra DBS <<< "$POSTGRES_MULTIPLE_DATABASES"
for db in "${DBS[@]}"; do
    create_database "$(echo "$db" | xargs)"  # xargs trims stray whitespace
done

echo "[init_multiple_databases] Done."
