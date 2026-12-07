"""Regole sugli stati dei rapportini, sulla numerazione e sulla visibilità."""
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.aziende.models import Contatore
from apps.utenti.models import Ruolo

from .models import ORE_MAX, RegistroModifica, Rapportino, RigaOperatore, Stato


def rapportini_visibili(utente):
    """Rapportini che l'utente può vedere nell'app operatori."""
    qs = Rapportino.objects.all()
    if utente.azienda_id is None:
        return qs.none()
    if utente.ruolo == Ruolo.TITOLARE:
        return qs
    if utente.ruolo == Ruolo.CAPOSQUADRA:
        return qs.filter(Q(compilato_da=utente) | Q(compilato_da__squadra__caposquadra=utente)).distinct()
    return qs.filter(compilato_da=utente)


def puo_modificare(utente, rapportino):
    return rapportino.compilato_da_id == utente.pk and rapportino.modificabile_da_operatore


def controlla_requisiti_invio(rapportino, numero_foto=None):
    """Controlli che valgono solo all'invio (non per la bozza)."""
    errori = []
    azienda = rapportino.azienda
    if not rapportino.righe_attivita.exists():
        errori.append("Indica almeno un'attività svolta.")
    if azienda.firma_obbligatoria and not rapportino.firma_immagine:
        errori.append("La firma del cliente è obbligatoria.")
    if azienda.firma_obbligatoria and rapportino.firma_immagine and not rapportino.firma_nome.strip():
        errori.append("Indica il nome di chi firma.")
    if numero_foto is None:
        numero_foto = rapportino.foto.count()
    if azienda.foto_obbligatoria and numero_foto == 0:
        errori.append("Aggiungi almeno una foto.")
    if errori:
        raise ValidationError(errori)


@transaction.atomic
def invia(rapportino):
    if rapportino.stato not in (Stato.BOZZA, Stato.DA_CORREGGERE):
        raise ValidationError("Questo rapportino è già stato inviato.")
    controlla_requisiti_invio(rapportino)
    if not rapportino.progressivo:
        anno = rapportino.data.year
        rapportino.anno = anno
        rapportino.progressivo = Contatore.prossimo(rapportino.azienda_id, anno)
    rapportino.stato = Stato.INVIATO
    rapportino.inviato_il = timezone.now()
    rapportino.save()
    return rapportino


def _richiedi_titolare(utente, rapportino):
    if not utente.e_titolare or utente.azienda_id != rapportino.azienda_id:
        raise PermissionDenied("Solo l'ufficio può farlo.")


@transaction.atomic
def approva(rapportino, utente):
    _richiedi_titolare(utente, rapportino)
    if rapportino.stato != Stato.INVIATO:
        raise ValidationError(f"Il rapportino {rapportino.numero} non è in stato Inviato.")
    rapportino.stato = Stato.APPROVATO
    rapportino.approvato_il = timezone.now()
    rapportino.approvato_da = utente
    rapportino.nota_ufficio = ""
    rapportino.save()
    RegistroModifica.objects.create(rapportino=rapportino, utente=utente, azione="approvato")
    return rapportino


@transaction.atomic
def rimanda_da_correggere(rapportino, utente, nota):
    _richiedi_titolare(utente, rapportino)
    if rapportino.stato not in (Stato.INVIATO, Stato.APPROVATO):
        raise ValidationError("Si possono rimandare indietro solo rapportini inviati o approvati.")
    if not (nota or "").strip():
        raise ValidationError("Scrivi una nota per l'operatore.")
    rapportino.stato = Stato.DA_CORREGGERE
    rapportino.nota_ufficio = nota.strip()
    rapportino.approvato_il = None
    rapportino.approvato_da = None
    rapportino.save()
    RegistroModifica.objects.create(
        rapportino=rapportino, utente=utente, azione="da correggere", modifiche={"nota": nota.strip()}
    )
    return rapportino


def avvisi_ore_giornaliere(rapportino):
    """Avvisa (senza bloccare) se una persona supera 24 ore nello stesso giorno."""
    avvisi = []
    for riga in rapportino.righe_operatori.select_related("operatore"):
        totale = (
            RigaOperatore.objects.filter(
                operatore=riga.operatore, rapportino__data=rapportino.data
            )
            .exclude(rapportino__stato=Stato.BOZZA)
            .exclude(rapportino=rapportino)
            .aggregate(t=Sum("ore"))["t"]
            or Decimal("0")
        ) + riga.ore
        if totale > ORE_MAX:
            avvisi.append(
                f"{riga.operatore}: {totale:.2f} ore il {rapportino.data:%d/%m/%Y}, più di 24 ore nello stesso giorno."
            )
    return avvisi
