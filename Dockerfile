# AB Flow Rapportini – immagine di produzione (Coolify, Render o server proprio).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    MEDIA_ROOT=/app/media \
    PORT=8000

# Librerie di sistema per WeasyPrint (PDF) e curl per il controllo di salute di Coolify.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# collectstatic non usa il database: basta una chiave qualsiasi in fase di build.
RUN SECRET_KEY=build-solo-per-collectstatic python manage.py collectstatic --noinput \
    && mkdir -p /app/media \
    && chmod +x avvio.sh \
    && useradd --create-home --uid 1000 app && chown -R app /app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health/' % os.environ.get('PORT', '8000'), timeout=4)"
CMD ["./avvio.sh"]
