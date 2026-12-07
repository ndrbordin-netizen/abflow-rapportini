"""Dati finti dell'azienda demo «Cascina Esempio – Servizi Agricoli»."""
import io
import math
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFilter

from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
from apps.aziende.contesto import contesto_azienda
from apps.aziende.gdpr import cancella_azienda
from apps.aziende.models import Azienda
from apps.rapportini import servizi
from apps.rapportini.models import (
    Foto, Rapportino, RigaAttivita, RigaMateriale, RigaMezzo, RigaOperatore,
)
from apps.utenti.models import Ruolo, Squadra, Utente

NOME_AZIENDA_DEMO = "Cascina Esempio – Servizi Agricoli"
PASSWORD_DEMO = "demo"
EMAIL_DEMO = {
    "titolare": "ufficio@demo.abflow.it",
    "caposquadra": "caposquadra@demo.abflow.it",
    "operatore": "operatore@demo.abflow.it",
    "operatore2": "luca@demo.abflow.it",
    "operatore3": "giulia@demo.abflow.it",
}

CLIENTI = [
    ("Azienda Agricola Ferraris Giovanni", "01234560028", "Via Roma 12, Trino (VC)"),
    ("Riseria San Michele S.r.l.", "02345670029", "Strada per Vercelli 40, Desana (VC)"),
    ("Comune di Livorno Ferraris", "00345670021", "Piazza Francesco Borgogna 1, Livorno Ferraris (VC)"),
    ("Condominio Le Betulle", "", "Corso Francia 210, Rivoli (TO)"),
    ("Tenuta Bricco Alto", "03456780011", "Frazione Bricco 3, Chieri (TO)"),
    ("Agriturismo Cascina dei Prati", "04567890016", "Strada Vicinale dei Prati, Carmagnola (TO)"),
]
CANTIERI = [
    (0, "Risaia Grande", "Trino", "ha", "18.50"), (0, "Campo del Mulino", "Trino", "ha", "7.20"),
    (0, "Appezzamento Strada Vecchia", "Palazzolo Vercellese", "ha", "4.80"),
    (1, "Risaia Cascina Nuova", "Desana", "ha", "22.00"), (1, "Piazzale magazzino", "Desana", "mq", "3500"),
    (1, "Campo Roggia Busca", "Lignana", "ha", "9.60"),
    (2, "Parco comunale", "Livorno Ferraris", "mq", "12000"), (2, "Banchine strade comunali", "Livorno Ferraris", "mq", "8000"),
    (2, "Scuola primaria – giardino", "Livorno Ferraris", "mq", "1800"),
    (3, "Giardino condominiale", "Rivoli", "mq", "2400"),
    (4, "Vigneto Bricco", "Chieri", "ha", "6.30"), (4, "Noccioleto Sud", "Pino Torinese", "ha", "3.10"),
    (5, "Prato stabile", "Carmagnola", "ha", "5.40"), (5, "Frutteto", "Carmagnola", "ha", "2.20"),
    (5, "Area parcheggio e viali", "Carmagnola", "mq", "2600"),
]
ATTIVITA = [
    ("Trinciatura", "ha", "55.00"), ("Aratura", "ha", "60.00"), ("Semina", "ha", "58.00"),
    ("Raccolta", "ha", "85.00"), ("Taglio erba", "mq", "38.00"), ("Potatura", "pz", "40.00"),
    ("Trattamenti", "ha", "52.00"), ("Trasporto", "q", "45.00"), ("Manutenzione verde", "mq", "35.00"),
    ("Sgombero neve", "ml", "65.00"),
]
MEZZI = [
    ("TR01", "Trattore New Holland T6", "Trattore", "AB123C"), ("TR02", "Trattore Same Explorer", "Trattore", "AC456D"),
    ("TRI1", "Trincia Berti 2,8 m", "Trincia", ""), ("ATM1", "Atomizzatore 1000 l", "Atomizzatore", ""),
    ("FUR1", "Furgone Iveco Daily con cassone", "Furgone", "GH789JK"), ("RAS1", "Rasaerba frontale Kubota", "Rasaerba", ""),
]
MATERIALI = [("Gasolio agricolo", "l"), ("Filo per decespugliatore", "m"), ("Concime granulare", "kg"),
             ("Sale antighiaccio", "kg"), ("Sacchi per sfalci", "pz")]
NOTE = [
    "Lavoro completato senza problemi.", "Terreno molto bagnato nella parte bassa, lavorato solo il lato strada.",
    "Il cliente chiede di ripassare tra due settimane.", "Rami caduti rimossi e portati al punto di raccolta.",
    "Accesso dal cancello posteriore: chiave ritirata in cascina.", "", "", "",
    "Segnalato al cliente un tubo dell'irrigazione rotto.", "Sfalci lasciati in cumulo come richiesto.",
]
FIRMATARI = ["Giovanni Ferraris", "Marco Gallo", "Ufficio tecnico comunale", "Amministratore Rossi",
             "Elena Bricco", "Paola Martini"]


def azienda_demo():
    return Azienda.objects.filter(ragione_sociale=NOME_AZIENDA_DEMO).first()


# ---------------------------------------------------------------- immagini di esempio
def _foto_esempio(rnd, indice):
    w, h = 1200, 900
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    cielo_alto, cielo_basso = (110 + rnd.randint(-20, 20), 160, 220), (200, 220, 235)
    orizzonte = rnd.randint(300, 420)
    for y in range(orizzonte):
        t = y / orizzonte
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(cielo_alto, cielo_basso)))
    verde = [(86, 130, 60), (120, 150, 70), (150, 140, 80), (95, 120, 55)][indice % 4]
    for i, y in enumerate(range(orizzonte, h, 18)):
        tono = tuple(max(0, min(255, c + (12 if i % 2 else -12))) for c in verde)
        d.rectangle([0, y, w, y + 18], fill=tono)
    for _ in range(rnd.randint(2, 5)):  # alberi sull'orizzonte
        x = rnd.randint(0, w)
        r = rnd.randint(30, 70)
        d.ellipse([x - r, orizzonte - 2 * r, x + r, orizzonte + 10], fill=(50, 90, 45))
    if indice % 3 == 0:  # un trattore stilizzato
        x, y = rnd.randint(200, 800), orizzonte + rnd.randint(120, 260)
        d.rectangle([x, y, x + 180, y + 70], fill=(30, 90, 160))
        d.rectangle([x + 110, y - 60, x + 175, y], fill=(30, 90, 160))
        d.ellipse([x - 10, y + 40, x + 70, y + 120], fill=(25, 25, 25))
        d.ellipse([x + 120, y + 50, x + 180, y + 110], fill=(25, 25, 25))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    b = io.BytesIO()
    img.save(b, "JPEG", quality=72)
    return b.getvalue()


def _firma_esempio(rnd):
    w, h = 700, 220
    img = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    punti = []
    x = 40
    fase = rnd.random() * 3
    while x < w - 60:
        y = h / 2 + math.sin(x / rnd.uniform(18, 30) + fase) * rnd.uniform(25, 55) + rnd.uniform(-8, 8)
        punti.append((x, y))
        x += rnd.uniform(6, 12)
    d.line(punti, fill=(17, 24, 39, 255), width=4, joint="curve")
    d.line([(60, h - 40), (w - 120, h - 50)], fill=(17, 24, 39, 255), width=3)
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def _ore(rnd, minimo, massimo):
    return Decimal(rnd.randint(int(minimo * 4), int(massimo * 4))) / 4


# ---------------------------------------------------------------- creazione
@transaction.atomic
def crea_demo(seme=2027, numero_rapportini=60, con_foto=True):
    if azienda_demo() is not None:
        raise ValueError("L'azienda demo esiste già: usa reset_demo.")
    rnd = random.Random(seme)
    azienda = Azienda.objects.create(
        ragione_sociale=NOME_AZIENDA_DEMO, piva="09876543210", colore_primario="#1B2A41", colore_secondario="#C2571A",
        unita_abilitate=["ha", "mq", "ml", "pz", "q"],
    )
    with contesto_azienda(azienda):
        def utente(chiave, nome, cognome, ruolo, squadra=None):
            return Utente.objects.create_user(
                username=EMAIL_DEMO[chiave], email=EMAIL_DEMO[chiave], password=PASSWORD_DEMO,
                first_name=nome, last_name=cognome, azienda=azienda, ruolo=ruolo, squadra=squadra,
            )

        titolare = utente("titolare", "Anna", "Bellini", Ruolo.TITOLARE)
        capo = utente("caposquadra", "Paolo", "Rinaldi", Ruolo.CAPOSQUADRA)
        squadra = Squadra.objects.create(nome="Squadra campi", caposquadra=capo)
        capo.squadra = squadra
        capo.save()
        operatori = [
            utente("operatore", "Marco", "Ferrero", Ruolo.OPERATORE, squadra),
            utente("operatore2", "Luca", "Gariglio", Ruolo.OPERATORE, squadra),
            utente("operatore3", "Giulia", "Actis", Ruolo.OPERATORE),
        ]
        clienti = [Cliente.objects.create(nome=n, piva_cf=p, indirizzo=i, telefono=f"0161 {rnd.randint(100000, 999999)}")
                   for n, p, i in CLIENTI]
        cantieri = [
            Cantiere.objects.create(cliente=clienti[c], nome=n, comune=com, unita_superficie=u, superficie=Decimal(s))
            for c, n, com, u, s in CANTIERI
        ]
        attivita = [Attivita.objects.create(nome=n, unita_predefinita=u, tariffa_oraria=Decimal(t))
                    for n, u, t in ATTIVITA]
        mezzi = [Mezzo.objects.create(sigla=s, descrizione=d, tipo=t, targa=tg) for s, d, t, tg in MEZZI]

        foto_pronte = [_foto_esempio(rnd, i) for i in range(8)] if con_foto else []
        compilatori = [capo] * 3 + operatori * 3
        oggi = timezone.localdate()
        giorni = [oggi - timedelta(days=n) for n in range(1, 62) if (oggi - timedelta(days=n)).weekday() < 6]
        date = sorted(rnd.choice(giorni) for _ in range(numero_rapportini))

        for i, giorno in enumerate(date):
            chi = rnd.choice(compilatori)
            cantiere = rnd.choice(cantieri)
            r = Rapportino.objects.create(
                data=giorno, cliente=cantiere.cliente, cantiere=cantiere, compilato_da=chi,
                note=rnd.choice(NOTE),
                lat=Decimal(f"{45.10 + rnd.random() * 0.2:.6f}"), lng=Decimal(f"{7.60 + rnd.random() * 0.9:.6f}"),
            )
            ore_totali = Decimal("0")
            for a in rnd.sample(attivita[:9] if giorno.month not in (12, 1, 2) else attivita, rnd.randint(1, 2)):
                ore = _ore(rnd, 1, 5)
                ore_totali += ore
                quantita = None
                if a.unita_predefinita != "ore" and rnd.random() < 0.7:
                    quantita = Decimal(rnd.randint(5, 200)) / (10 if a.unita_predefinita in ("ha", "q") else 1)
                RigaAttivita.objects.create(rapportino=r, attivita=a, ore=ore, quantita=quantita,
                                            unita=a.unita_predefinita if quantita is not None else "")
            presenti = [chi] if chi.ruolo != Ruolo.CAPOSQUADRA else [chi] + rnd.sample(operatori[:2], rnd.randint(0, 2))
            for p in presenti:
                RigaOperatore.objects.create(rapportino=r, operatore=p, ore=min(ore_totali, Decimal("10")))
            for m in rnd.sample(mezzi, rnd.randint(0, 2)):
                RigaMezzo.objects.create(rapportino=r, mezzo=m, ore=_ore(rnd, 0.5, float(min(ore_totali, 8))))
            if rnd.random() < 0.3:
                desc, unita = rnd.choice(MATERIALI)
                RigaMateriale.objects.create(rapportino=r, descrizione=desc, quantita=Decimal(rnd.randint(1, 60)),
                                             unita=unita)
            for n in range(rnd.randint(0, 3) if foto_pronte else 0):
                f = Foto(rapportino=r, didascalia="", scattata_il=timezone.make_aware(
                    datetime.combine(giorno, time(rnd.randint(8, 17), rnd.randint(0, 59)))))
                f.file.save("foto.jpg", ContentFile(rnd.choice(foto_pronte)), save=False)
                f.save()
            if rnd.random() < 0.75:
                r.firma_immagine.save("firma.png", ContentFile(_firma_esempio(rnd)), save=False)
                r.firma_nome = rnd.choice(FIRMATARI)
                r.firmato_il = timezone.make_aware(datetime.combine(giorno, time(17, rnd.randint(0, 59))))
                r.save()

            # stato: i più vecchi approvati, gli ultimi giorni ancora da vedere
            eta = (oggi - giorno).days
            sorte = rnd.random()
            if eta <= 4 and sorte < 0.3:
                continue  # resta in bozza
            servizi.invia(r)
            momento = timezone.make_aware(datetime.combine(giorno, time(18, rnd.randint(0, 59))))
            Rapportino.objects.filter(pk=r.pk).update(inviato_il=momento)
            if eta > 7 and sorte < 0.85 or eta > 3 and sorte < 0.4:
                servizi.approva(r, titolare)
                Rapportino.objects.filter(pk=r.pk).update(approvato_il=momento + timedelta(days=rnd.randint(1, 3)))
            elif sorte > 0.92:
                servizi.rimanda_da_correggere(r, titolare, rnd.choice([
                    "Manca il mezzo usato nel pomeriggio.", "Controlla le ore: sembrano troppe per questo appezzamento.",
                    "Aggiungi la quantità lavorata in ettari.",
                ]))
    return azienda


def azzera_demo(**opzioni):
    azienda = azienda_demo()
    if azienda is not None:
        cancella_azienda(azienda)
    return crea_demo(**opzioni)
