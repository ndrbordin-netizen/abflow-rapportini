"""Dati di prova: due aziende complete per verificare l'isolamento."""
import datetime
import io
from decimal import Decimal

from django.core.files.base import ContentFile
from PIL import Image

from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
from apps.aziende.contesto import contesto_azienda
from apps.aziende.models import Azienda
from apps.rapportini.models import (
    Foto, Rapportino, RegistroModifica, RigaAttivita, RigaMateriale, RigaMezzo, RigaOperatore,
)
from apps.utenti.models import Ruolo, Squadra, Utente


def immagine_png(colore=(200, 80, 20), dim=(40, 30)):
    buffer = io.BytesIO()
    Image.new("RGB", dim, colore).save(buffer, "PNG")
    return buffer.getvalue()


def crea_azienda_completa(sigla):
    """Crea un'azienda con utenti, anagrafiche e un rapportino; `sigla` rende unici i nomi."""
    azienda = Azienda.objects.create(ragione_sociale=f"Azienda {sigla}")
    d = {"azienda": azienda}
    d["titolare"] = Utente.objects.create_user(
        username=f"titolare_{sigla}", email=f"titolare@{sigla}.it", password="password-sicura-1",
        azienda=azienda, ruolo=Ruolo.TITOLARE, first_name="Tito", last_name=f"Titolare{sigla}",
    )
    with contesto_azienda(azienda):
        d["caposquadra"] = Utente.objects.create_user(
            username=f"capo_{sigla}", email=f"capo@{sigla}.it", password="password-sicura-1",
            azienda=azienda, ruolo=Ruolo.CAPOSQUADRA, first_name="Carla", last_name=f"Capo{sigla}",
        )
        d["squadra"] = Squadra.objects.create(nome=f"Squadra {sigla}", caposquadra=d["caposquadra"])
        d["operatore"] = Utente.objects.create_user(
            username=f"operatore_{sigla}", email=f"operatore@{sigla}.it", password="password-sicura-1",
            azienda=azienda, ruolo=Ruolo.OPERATORE, squadra=d["squadra"],
            first_name="Oreste", last_name=f"Operatore{sigla}",
        )
        d["operatore2"] = Utente.objects.create_user(
            username=f"operatore2_{sigla}", email=f"operatore2@{sigla}.it", password="password-sicura-1",
            azienda=azienda, ruolo=Ruolo.OPERATORE, first_name="Olga", last_name=f"Solitaria{sigla}",
        )
        d["cliente"] = Cliente.objects.create(nome=f"Cliente {sigla}")
        d["cantiere"] = Cantiere.objects.create(cliente=d["cliente"], nome=f"Cantiere {sigla}", comune="Vercelli")
        d["attivita"] = Attivita.objects.create(nome=f"Trinciatura {sigla}", tariffa_oraria=Decimal("50"))
        d["mezzo"] = Mezzo.objects.create(sigla=f"TR-{sigla}", descrizione="Trattore")
        r = Rapportino.objects.create(
            data=datetime.date.today(), cliente=d["cliente"], cantiere=d["cantiere"],
            compilato_da=d["operatore"], note=f"Note segrete {sigla}",
        )
        d["rapportino"] = r
        d["riga_attivita"] = RigaAttivita.objects.create(rapportino=r, attivita=d["attivita"], ore=Decimal("2"))
        d["riga_operatore"] = RigaOperatore.objects.create(rapportino=r, operatore=d["operatore"], ore=Decimal("2"))
        d["riga_mezzo"] = RigaMezzo.objects.create(rapportino=r, mezzo=d["mezzo"], ore=Decimal("1.5"))
        d["riga_materiale"] = RigaMateriale.objects.create(rapportino=r, descrizione=f"Gasolio {sigla}")
        d["foto"] = Foto.objects.create(rapportino=r, file=ContentFile(immagine_png(), name="foto.png"))
        d["registro"] = RegistroModifica.objects.create(rapportino=r, utente=d["titolare"], azione="prova")
        r.firma_immagine.save("firma.png", ContentFile(immagine_png((0, 0, 0))), save=True)
    return d
