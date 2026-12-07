"""Salvataggio di un rapportino inviato dall'app operatori (online o dalla coda offline).

Il telefono invia un modulo multipart con:
- `dati`: JSON con i campi del rapportino (vedi `salva_rapportino`);
- `foto`: zero o più immagini nuove (già compresse sul telefono);
- `firma`: immagine PNG della firma (facoltativa).

`uuid_client` è generato dal telefono: se lo stesso rapportino arriva due volte
non si crea un doppione.
"""
import io
import json
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo

from . import servizi
from .models import (
    Foto, Rapportino, RegistroModifica, RigaAttivita, RigaMateriale, RigaMezzo, RigaOperatore, Stato, valida_ore,
)

DIMENSIONE_MAX_FILE = 12 * 1024 * 1024


class ErroreDati(Exception):
    def __init__(self, errori, stato_http=400):
        super().__init__("; ".join(errori))
        self.errori = errori
        self.stato_http = stato_http


@dataclass
class Esito:
    rapportino: Rapportino
    creato: bool
    duplicato: bool = False
    avvisi: list = field(default_factory=list)


# ------------------------------------------------------------------ conversioni
def _decimale(valore, nome, errori, obbligatorio=False):
    if valore in (None, ""):
        if obbligatorio:
            errori.append(f"{nome}: valore mancante.")
        return None
    try:
        d = Decimal(str(valore).replace(",", "."))
    except (InvalidOperation, ValueError):
        errori.append(f"{nome}: numero non valido.")
        return None
    if not d.is_finite():
        errori.append(f"{nome}: numero non valido.")
        return None
    return d


def _ore(valore, nome, errori):
    ore = _decimale(valore, nome, errori, obbligatorio=True)
    if ore is None:
        return None
    try:
        valida_ore(ore)
    except ValidationError as e:
        errori.append(f"{nome}: {e.messages[0]}")
        return None
    return ore


def _quantita(valore, nome, errori):
    q = _decimale(valore, nome, errori)
    if q is not None and (q < 0 or q >= Decimal("100000000")):
        errori.append(f"{nome}: quantità non valida.")
        return None
    return q


def _coordinata(valore, limite):
    try:
        d = Decimal(str(valore)).quantize(Decimal("0.000001"))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return d if abs(d) <= limite else None


def _id(valore):
    try:
        return int(valore)
    except (TypeError, ValueError):
        return None


def _data_ora(valore):
    if not valore:
        return None
    try:
        dt = datetime.fromisoformat(str(valore).replace("Z", "+00:00"))
    except ValueError:
        return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    return dt


# ------------------------------------------------------------------ immagini
def _prepara_immagine(file_caricato, formato, nome_errore, errori):
    """Verifica che sia davvero un'immagine e la riduce se il telefono non l'ha già fatto."""
    if file_caricato.size > DIMENSIONE_MAX_FILE:
        errori.append(f"{nome_errore}: file troppo grande.")
        return None
    try:
        dati = file_caricato.read()
        img = Image.open(io.BytesIO(dati))
        img.verify()
        img = Image.open(io.BytesIO(dati))
        img = ImageOps.exif_transpose(img)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        errori.append(f"{nome_errore}: il file non è un'immagine valida.")
        return None
    lato_max = settings.FOTO_LATO_MAX_PX
    if formato == "JPEG":
        if max(img.size) > lato_max:
            img.thumbnail((lato_max, lato_max))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        uscita = io.BytesIO()
        img.save(uscita, "JPEG", quality=82, optimize=True)
        return ContentFile(uscita.getvalue(), name="foto.jpg")
    # firma
    if max(img.size) > 1200:
        img.thumbnail((1200, 1200))
    uscita = io.BytesIO()
    img.save(uscita, "PNG", optimize=True)
    return ContentFile(uscita.getvalue(), name="firma.png")


# ------------------------------------------------------------------ salvataggio
def leggi_dati(testo):
    try:
        dati = json.loads(testo or "")
    except json.JSONDecodeError:
        raise ErroreDati(["Dati del rapportino non leggibili."])
    if not isinstance(dati, dict):
        raise ErroreDati(["Dati del rapportino non leggibili."])
    return dati


def _righe(dati, chiave):
    righe = dati.get(chiave) or []
    if not isinstance(righe, list):
        raise ErroreDati([f"Formato non valido per {chiave}."])
    return [r for r in righe if isinstance(r, dict)]


def salva_rapportino(utente, dati, foto_nuove=(), firma=None):
    """Crea o aggiorna il rapportino descritto da `dati`. Restituisce un `Esito`."""
    azienda = utente.azienda
    errori = []

    try:
        uuid_client = uuid.UUID(str(dati.get("uuid_client")))
    except (ValueError, TypeError):
        raise ErroreDati(["Identificativo del rapportino mancante."])
    azione = dati.get("azione")
    if azione not in ("bozza", "invia"):
        raise ErroreDati(["Azione non valida."])

    esistente = Rapportino.objects.filter(uuid_client=uuid_client).first()
    if esistente is not None:
        if esistente.compilato_da_id != utente.pk:
            raise ErroreDati(["Non puoi modificare un rapportino compilato da un altro utente."], 403)
        if not esistente.modificabile_da_operatore:
            # Già inviato (per esempio arriva due volte dalla coda offline): nessun doppione.
            return Esito(esistente, creato=False, duplicato=True)

    # --- testata
    try:
        data_lavoro = date.fromisoformat(str(dati.get("data")))
    except ValueError:
        data_lavoro = None
        errori.append("Indica la data del lavoro.")
    if data_lavoro and data_lavoro > timezone.localdate() + timedelta(days=1):
        errori.append("La data non può essere nel futuro.")

    cliente = Cliente.objects.filter(pk=_id(dati.get("cliente")), attivo=True).first()
    if cliente is None:
        errori.append("Scegli il cliente.")
    cantiere = Cantiere.objects.filter(pk=_id(dati.get("cantiere")), attivo=True).first()
    if cantiere is None:
        errori.append("Scegli il cantiere o l'appezzamento.")
    elif cliente is not None and cantiere.cliente_id != cliente.pk:
        errori.append("Il cantiere scelto non appartiene a questo cliente.")

    unita_ammesse = {v for v, _ in azienda.scelte_unita()}

    # --- attività
    righe_attivita = []
    attivita_ok = {a.pk: a for a in Attivita.objects.filter(attiva=True)}
    for i, r in enumerate(_righe(dati, "righe_attivita"), start=1):
        attivita = attivita_ok.get(_id(r.get("attivita")))
        if attivita is None:
            errori.append(f"Attività {i}: scegli un'attività dall'elenco.")
            continue
        ore = _ore(r.get("ore"), f"Attività {i} ({attivita})", errori)
        quantita = _quantita(r.get("quantita"), f"Attività {i} ({attivita})", errori)
        unita = (r.get("unita") or "").strip()
        if quantita is not None and unita and unita not in unita_ammesse:
            errori.append(f"Attività {i}: unità di misura non valida.")
        if quantita is None:
            unita = ""
        righe_attivita.append((attivita, ore, quantita, unita))

    # --- operatori presenti
    righe_operatori = []
    ammessi = {u.pk: u for u in utente.colleghi_di_squadra()}
    visti = set()
    for i, r in enumerate(_righe(dati, "righe_operatori"), start=1):
        operatore = ammessi.get(_id(r.get("operatore")))
        if operatore is None:
            errori.append(f"Operatore {i}: non puoi indicare questa persona.")
            continue
        if operatore.pk in visti:
            errori.append(f"{operatore}: indicato più di una volta.")
            continue
        visti.add(operatore.pk)
        righe_operatori.append((operatore, _ore(r.get("ore"), f"Ore di {operatore}", errori)))
    if not righe_operatori and righe_attivita:
        totale = sum((o for _, o, _, _ in righe_attivita if o), Decimal("0"))
        if totale > 0:
            righe_operatori.append((utente, min(totale, Decimal("24"))))

    # --- mezzi
    righe_mezzi = []
    mezzi_ok = {m.pk: m for m in Mezzo.objects.filter(attivo=True)}
    for i, r in enumerate(_righe(dati, "righe_mezzi"), start=1):
        mezzo = mezzi_ok.get(_id(r.get("mezzo")))
        if mezzo is None:
            errori.append(f"Mezzo {i}: scegli un mezzo dall'elenco.")
            continue
        righe_mezzi.append((mezzo, _ore(r.get("ore"), f"Ore di {mezzo.sigla}", errori)))

    # --- materiali
    righe_materiali = []
    for i, r in enumerate(_righe(dati, "righe_materiali"), start=1):
        descrizione = str(r.get("descrizione") or "").strip()[:200]
        if not descrizione:
            if r.get("quantita") not in (None, ""):
                errori.append(f"Materiale {i}: scrivi la descrizione.")
            continue
        quantita = _quantita(r.get("quantita"), f"Materiale {i}", errori)
        righe_materiali.append((descrizione, quantita, str(r.get("unita") or "").strip()[:20]))

    # --- foto
    foto_mantieni = set()
    if esistente is not None:
        richieste = {_id(x) for x in (dati.get("foto_mantieni") or [])}
        foto_mantieni = set(esistente.foto.filter(pk__in=richieste).values_list("pk", flat=True))
    foto_max = settings.FOTO_MAX_PER_RAPPORTINO
    if len(foto_mantieni) + len(foto_nuove) > foto_max:
        errori.append(f"Puoi allegare al massimo {foto_max} foto.")
    date_scatto = dati.get("foto_scattate_il") or []
    foto_preparate = []
    for i, f in enumerate(foto_nuove, start=1):
        contenuto = _prepara_immagine(f, "JPEG", f"Foto {i}", errori)
        if contenuto is not None:
            scatto = _data_ora(date_scatto[i - 1]) if i - 1 < len(date_scatto) else None
            foto_preparate.append((contenuto, scatto))

    # --- firma
    firma_contenuto = _prepara_immagine(firma, "PNG", "Firma", errori) if firma is not None else None
    firma_nome = str(dati.get("firma_nome") or "").strip()[:150]
    firma_rimuovi = bool(dati.get("firma_rimuovi"))

    note = str(dati.get("note") or "").strip()[:5000]
    lat = _coordinata(dati.get("lat"), 90) if dati.get("lat") not in (None, "") else None
    lng = _coordinata(dati.get("lng"), 180) if dati.get("lng") not in (None, "") else None

    # --- requisiti dell'invio, controllati prima di scrivere qualsiasi file
    if azione == "invia":
        if not righe_attivita:
            errori.append("Indica almeno un'attività svolta.")
        ha_firma = firma_contenuto is not None or (
            esistente is not None and esistente.firma_immagine and not firma_rimuovi
        )
        if azienda.firma_obbligatoria and not ha_firma:
            errori.append("La firma del cliente è obbligatoria.")
        if azienda.firma_obbligatoria and ha_firma and not firma_nome:
            errori.append("Indica il nome di chi firma.")
        if azienda.foto_obbligatoria and not (foto_mantieni or foto_preparate):
            errori.append("Aggiungi almeno una foto.")

    if errori:
        raise ErroreDati(errori)

    with transaction.atomic():
        if esistente is not None:
            r = Rapportino.objects.select_for_update().get(pk=esistente.pk)
            if not r.modificabile_da_operatore:
                return Esito(r, creato=False, duplicato=True)
            creato = False
        else:
            r = Rapportino(uuid_client=uuid_client, compilato_da=utente, azienda=azienda)
            creato = True
        r.data = data_lavoro
        r.cliente = cliente
        r.cantiere = cantiere
        r.note = note
        r.lat, r.lng = lat, lng
        r.firma_nome = firma_nome
        if firma_rimuovi and r.firma_immagine:
            r.firma_immagine.delete(save=False)
            r.firma_immagine = ""
            r.firmato_il = None
        r.save()
        if firma_contenuto is not None:
            if r.firma_immagine:
                r.firma_immagine.delete(save=False)
            r.firma_immagine.save("firma.png", firma_contenuto, save=False)
            r.firmato_il = timezone.now()
            r.save(update_fields=["firma_immagine", "firmato_il"])

        r.righe_attivita.all().delete()
        RigaAttivita.objects.bulk_create(
            [RigaAttivita(rapportino=r, attivita=a, ore=o, quantita=q, unita=u) for a, o, q, u in righe_attivita]
        )
        r.righe_operatori.all().delete()
        RigaOperatore.objects.bulk_create([RigaOperatore(rapportino=r, operatore=u, ore=o) for u, o in righe_operatori])
        r.righe_mezzi.all().delete()
        RigaMezzo.objects.bulk_create([RigaMezzo(rapportino=r, mezzo=m, ore=o) for m, o in righe_mezzi])
        r.righe_materiali.all().delete()
        RigaMateriale.objects.bulk_create(
            [RigaMateriale(rapportino=r, descrizione=d, quantita=q, unita=u) for d, q, u in righe_materiali]
        )

        for vecchia in r.foto.exclude(pk__in=foto_mantieni):
            vecchia.file.delete(save=False)
            vecchia.delete()
        for contenuto, scatto in foto_preparate:
            foto = Foto(rapportino=r, scattata_il=scatto or timezone.now())
            foto.file.save("foto.jpg", contenuto, save=False)
            foto.save()

        stato_prima = r.stato
        if azione == "invia":
            servizi.invia(r)
            if stato_prima == Stato.DA_CORREGGERE:
                RegistroModifica.objects.create(rapportino=r, utente=utente, azione="corretto e reinviato")

    return Esito(r, creato=creato, avvisi=servizi.avvisi_ore_giornaliere(r))
