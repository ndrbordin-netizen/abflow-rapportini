# AB Flow Rapportini – immagine per Render e per il server Aruba (web, cron della demo).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod

# Librerie di sistema per WeasyPrint (PDF).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# collectstatic non usa il database: basta una chiave qualsiasi in fase di build.
RUN SECRET_KEY=build-solo-per-collectstatic python manage.py collectstatic --noinput \
    && mkdir -p /app/media \
    && chmod +x avvio.sh \
    && useradd --create-home app && chown -R app /app
USER app

EXPOSE 8000
CMD ["./avvio.sh"]
