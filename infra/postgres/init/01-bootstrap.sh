#!/usr/bin/env bash
# Runs once when the compose `db` volume is first created (docker-entrypoint-initdb.d).
# Bootstraps the app database and a separate <db>_test database for the test suite, which
# truncates tables and must never point at real data.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -c "CREATE DATABASE \"${POSTGRES_DB}_test\""

for db in "$POSTGRES_DB" "${POSTGRES_DB}_test"; do
  psql -v ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" --dbname "$db" \
    -v owner_pw="$APP_OWNER_PASSWORD" \
    -v user_pw="$APP_USER_PASSWORD" \
    -v auth_pw="$APP_AUTH_PASSWORD" \
    -f /bootstrap/bootstrap.sql
done
