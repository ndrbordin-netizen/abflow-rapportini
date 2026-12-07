from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.aziende.models import Azienda
from apps.utenti.models import Ruolo, Utente


class Command(BaseCommand):
    help = "Crea una nuova azienda (tenant) con il suo titolare."

    def add_arguments(self, parser):
        parser.add_argument("ragione_sociale")
        parser.add_argument("--email", required=True, help="Email del titolare (serve per accedere)")
        parser.add_argument("--password", required=True)
        parser.add_argument("--nome", default="")
        parser.add_argument("--cognome", default="")
        parser.add_argument("--piva", default="")

    @transaction.atomic
    def handle(self, *args, **opz):
        email = opz["email"].strip().lower()
        if Utente.objects.filter(email__iexact=email).exists():
            raise CommandError(f"Esiste già un utente con email {email}.")
        azienda = Azienda.objects.create(ragione_sociale=opz["ragione_sociale"], piva=opz["piva"])
        Utente.objects.create_user(
            username=email, email=email, password=opz["password"], azienda=azienda,
            ruolo=Ruolo.TITOLARE, first_name=opz["nome"], last_name=opz["cognome"],
        )
        self.stdout.write(self.style.SUCCESS(f"Creata l'azienda «{azienda}» con titolare {email}."))
