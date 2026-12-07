"""Produzione (Docker su Coolify, Render o server proprio): HTTPS dietro un proxy."""
import os

from .base import *  # noqa: F401,F403

DEBUG = env_bool("DEBUG", False)  # noqa: F405
if SECRET_KEY.startswith("solo-per-sviluppo"):  # noqa: F405
    raise RuntimeError("Imposta la variabile SECRET_KEY in produzione.")

render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
if render_host:
    ALLOWED_HOSTS.append(render_host)  # noqa: F405
    CSRF_TRUSTED_ORIGINS.append(f"https://{render_host}")  # noqa: F405

# Il proxy (Traefik/Caddy di Coolify) termina l'HTTPS e lo segnala con X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)  # noqa: F405
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False

# L'app vive su un solo sottodominio (rapportini.abflow.it): HSTS non va esteso agli altri
# sottodomini di abflow.it né inserito nella lista di preload dei browser.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]
