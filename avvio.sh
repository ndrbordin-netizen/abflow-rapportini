#!/bin/sh
# Avvio del web service: migrazioni, demo (se attiva e ancora assente), poi gunicorn.
set -e
python manage.py migrate --noinput
if [ "$DEMO_MODE" = "true" ]; then
  python manage.py reset_demo --se-manca
fi
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout 60 \
  --access-logfile -
