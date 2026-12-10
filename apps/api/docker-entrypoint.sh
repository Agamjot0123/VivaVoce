#!/bin/sh
# Runs before the API (and the worker). With RUN_MIGRATIONS=1 (the api service in docker-compose):
# migrate Postgres to head, then seed the demo users, sample project and VIVA-DEMO-01 (idempotent).
set -e
if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  case "${DATABASE_URL:-sqlite}" in
    sqlite*) ;;                                  # SQLite tables are created by the seed script
    *) echo "→ alembic upgrade head"; alembic upgrade head ;;
  esac
  echo "→ seeding demo data"
  python -m scripts.seed > /dev/null
fi
exec "$@"
