from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.demo.dati import azzera_demo


class Command(BaseCommand):
    help = "Cancella i dati dell'azienda demo e la ricrea (cron notturno su Render)."

    def add_arguments(self, parser):
        parser.add_argument("--forza", action="store_true", help="Esegui anche senza DEMO_MODE=true")
        parser.add_argument("--senza-foto", action="store_true")

    def handle(self, *args, **opz):
        if not settings.DEMO_MODE and not opz["forza"]:
            raise CommandError("DEMO_MODE non è attivo: per sicurezza non tocco nulla (usa --forza se serve).")
        azienda = azzera_demo(con_foto=not opz["senza_foto"])
        self.stdout.write(self.style.SUCCESS(f"Demo azzerata e ricreata: «{azienda}»."))
