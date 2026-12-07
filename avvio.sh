#!/bin/sh
# Avvio del container: migrazioni, demo (solo con DEMO_MODE=true e database vuoto), poi gunicorn.
set -e
python manage.py migrate --noinput
if [ "$DEMO_MODE" = "true" ]; then
  python manage.py seed_demo --se-vuoto
fi
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout 60 \
  --forwarded-allow-ips "*" \
  --access-logfile -
