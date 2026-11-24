#!/usr/bin/env bash
# Runs once when the compose `db` volume is first created (docker-entrypoint-initdb.d).
set -euo pipefail
psql -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v owner_pw="$APP_OWNER_PASSWORD" \
  -v user_pw="$APP_USER_PASSWORD" \
  -v auth_pw="$APP_AUTH_PASSWORD" \
  -f /bootstrap/bootstrap.sql
