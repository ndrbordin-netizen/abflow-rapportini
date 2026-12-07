from django.core.management.base import BaseCommand, CommandError

from apps.aziende.models import Azienda
from apps.demo.dati import EMAIL_DEMO, PASSWORD_DEMO, crea_demo


class Command(BaseCommand):
    help = "Crea l'azienda demo «Cascina Esempio – Servizi Agricoli» con dati finti."

    def add_arguments(self, parser):
        parser.add_argument("--rapportini", type=int, default=60)
        parser.add_argument("--seme", type=int, default=2027, help="Seme casuale (stessi dati a ogni esecuzione)")
        parser.add_argument("--senza-foto", action="store_true")
        parser.add_argument(
            "--se-vuoto", action="store_true",
            help="Crea la demo solo se nel database non c'è ancora nessuna azienda (usato all'avvio del container)",
        )

    def handle(self, *args, **opz):
        if opz["se_vuoto"] and Azienda.objects.exists():
            self.stdout.write("Il database contiene già dati: seed_demo non fa nulla.")
            return
        try:
            azienda = crea_demo(seme=opz["seme"], numero_rapportini=opz["rapportini"], con_foto=not opz["senza_foto"])
        except ValueError as e:
            raise CommandError(str(e))
        self.stdout.write(self.style.SUCCESS(f"Creata l'azienda demo «{azienda}»."))
        self.stdout.write(f"  Titolare:  {EMAIL_DEMO['titolare']} / {PASSWORD_DEMO}")
        self.stdout.write(f"  Operatore: {EMAIL_DEMO['operatore']} / {PASSWORD_DEMO}")
