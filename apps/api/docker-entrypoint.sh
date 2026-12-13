#!/bin/sh
# Runs before the API (and the worker). With RUN_MIGRATIONS=1 (the api service in docker-compose):
# migrate Postgres to head, then (in demo mode) seed the demo users, sample project and VIVA-DEMO-01 (idempotent).
set -e
if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  case "${DATABASE_URL:-sqlite}" in
    sqlite*) ;;                                  # SQLite tables are created by the seed script
    *) echo "→ alembic upgrade head"; alembic upgrade head ;;
  esac
  case "$(echo "${DEMO_MODE:-true}" | tr '[:upper:]' '[:lower:]')" in
    false|0|no|off) echo "→ DEMO_MODE off: no demo data" ;;   # a real class shouldn't see demo students
    *) echo "→ seeding demo data"; python -m scripts.seed > /dev/null ;;
  esac
fi
exec "$@"
