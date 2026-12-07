"""Resta acceso e azzera la demo ogni notte all'ora indicata (ora italiana).

Serve sul server Aruba, dove gira come contenitore a sé: non c'è un cron esterno come su
Render. L'ora è calcolata nel fuso Europe/Rome, quindi d'estate e d'inverno resta le 03:00.
"""
import logging
import time
from datetime import datetime, timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

logger = logging.getLogger(__name__)

# Pause brevi: se l'orologio del server viene corretto, il conto si rifà a ogni risveglio.
PAUSA_MASSIMA_SECONDI = 600


def prossima_esecuzione(adesso, ora, minuto):
    """Il prossimo momento ora:minuto nel fuso orario di `adesso`, strettamente dopo `adesso`."""
    zona = adesso.tzinfo
    giorno = adesso.date()
    while True:
        candidato = datetime(giorno.year, giorno.month, giorno.day, ora, minuto, tzinfo=zona)
        if candidato > adesso:
            return candidato
        giorno += timedelta(days=1)


def leggi_ora(testo):
    try:
        ora, minuto = (int(p) for p in testo.split(":"))
    except ValueError:
        raise CommandError("Ora non valida: usa il formato HH:MM, per esempio 03:00.")
    if not (0 <= ora <= 23 and 0 <= minuto <= 59):
        raise CommandError("Ora non valida: usa il formato HH:MM, per esempio 03:00.")
    return ora, minuto


class Command(BaseCommand):
    help = "Resta in esecuzione e azzera la demo ogni notte (predefinito alle 03:00 ora italiana)."

    def add_arguments(self, parser):
        parser.add_argument("--ora", default="03:00", help="Ora dell'azzeramento, formato HH:MM (ora italiana)")

    def handle(self, *args, **opz):
        if not settings.DEMO_MODE:
            raise CommandError("DEMO_MODE non è attivo: per sicurezza il cron della demo non parte.")
        ora, minuto = leggi_ora(opz["ora"])
        zona = timezone.get_default_timezone()
        while True:
            obiettivo = prossima_esecuzione(timezone.now().astimezone(zona), ora, minuto)
            self.stdout.write(f"Prossimo azzeramento della demo: {obiettivo:%d/%m/%Y %H:%M} (ora italiana).")
            while (mancano := (obiettivo - timezone.now()).total_seconds()) > 0:
                time.sleep(min(mancano, PAUSA_MASSIMA_SECONDI))
            try:
                call_command("reset_demo", stdout=self.stdout)
            except Exception:
                # Un errore di una notte non deve fermare le notti successive.
                logger.exception("Azzeramento della demo non riuscito")
