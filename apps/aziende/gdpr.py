"""Esportazione e cancellazione dei dati di un'azienda (GDPR)."""
import io
import json
import zipfile

from django.core import serializers
from django.core.files.storage import default_storage
from django.http import HttpResponse
from django.utils import timezone

from .contesto import senza_filtro_azienda


def _modelli_azienda():
    from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
    from apps.rapportini.models import (
        Foto, RegistroModifica, Rapportino, RigaAttivita, RigaMateriale, RigaMezzo, RigaOperatore,
    )
    from apps.utenti.models import Squadra, Utente

    return [
        ("utenti", Utente, "azienda"),
        ("squadre", Squadra, "azienda"),
        ("clienti", Cliente, "azienda"),
        ("cantieri", Cantiere, "azienda"),
        ("attivita", Attivita, "azienda"),
        ("mezzi", Mezzo, "azienda"),
        ("rapportini", Rapportino, "azienda"),
        ("righe_attivita", RigaAttivita, "rapportino__azienda"),
        ("righe_operatori", RigaOperatore, "rapportino__azienda"),
        ("righe_mezzi", RigaMezzo, "rapportino__azienda"),
        ("righe_materiali", RigaMateriale, "rapportino__azienda"),
        ("foto", Foto, "rapportino__azienda"),
        ("registro_modifiche", RegistroModifica, "rapportino__azienda"),
    ]


def esporta_azienda(azienda, includi_file=True):
    """Restituisce i byte di uno ZIP con tutti i dati (JSON) e i file dell'azienda."""
    buffer = io.BytesIO()
    with senza_filtro_azienda(), zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("azienda.json", serializers.serialize("json", [azienda], indent=2))
        for nome, modello, percorso in _modelli_azienda():
            qs = modello._base_manager.filter(**{percorso: azienda})
            campi = None
            if nome == "utenti":
                campi = [f.name for f in modello._meta.concrete_fields if f.name != "password"]
            zf.writestr(f"{nome}.json", serializers.serialize("json", qs, indent=2, fields=campi))
        if includi_file:
            from apps.rapportini.models import Foto, Rapportino

            percorsi = [f.file.name for f in Foto._base_manager.filter(rapportino__azienda=azienda)]
            percorsi += [
                r.firma_immagine.name
                for r in Rapportino._base_manager.filter(azienda=azienda).exclude(firma_immagine="")
            ]
            if azienda.logo:
                percorsi.append(azienda.logo.name)
            for percorso in percorsi:
                try:
                    with default_storage.open(percorso, "rb") as f:
                        zf.writestr(f"file/{percorso}", f.read())
                except (FileNotFoundError, OSError):
                    continue
    return buffer.getvalue()


def risposta_esportazione(queryset):
    if queryset.count() == 1:
        azienda = queryset.first()
        dati = esporta_azienda(azienda)
        nome = f"dati-azienda-{azienda.pk}-{timezone.localdate():%Y%m%d}.zip"
    else:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zf:
            for azienda in queryset:
                zf.writestr(f"azienda-{azienda.pk}.zip", esporta_azienda(azienda))
        dati = buffer.getvalue()
        nome = f"dati-aziende-{timezone.localdate():%Y%m%d}.zip"
    risposta = HttpResponse(dati, content_type="application/zip")
    risposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    return risposta


def cancella_azienda(azienda):
    """Cancella l'azienda, tutti i suoi dati e i file collegati."""
    from apps.rapportini.models import Foto, Rapportino

    with senza_filtro_azienda():
        percorsi = [f.file.name for f in Foto._base_manager.filter(rapportino__azienda=azienda)]
        percorsi += [
            r.firma_immagine.name
            for r in Rapportino._base_manager.filter(azienda=azienda).exclude(firma_immagine="")
        ]
        if azienda.logo:
            percorsi.append(azienda.logo.name)
        cancella_dati_azienda(azienda)
        azienda.delete()
    for percorso in percorsi:
        try:
            default_storage.delete(percorso)
        except OSError:
            pass


def cancella_dati_azienda(azienda):
    """Cancella i dati rispettando i vincoli PROTECT (rapportini prima delle anagrafiche)."""
    from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
    from apps.rapportini.models import Rapportino
    from apps.utenti.models import Squadra, Utente

    with senza_filtro_azienda():
        Rapportino._base_manager.filter(azienda=azienda).delete()
        Cantiere._base_manager.filter(azienda=azienda).delete()
        Cliente._base_manager.filter(azienda=azienda).delete()
        Attivita._base_manager.filter(azienda=azienda).delete()
        Mezzo._base_manager.filter(azienda=azienda).delete()
        Utente._base_manager.filter(azienda=azienda).update(squadra=None)
        Squadra._base_manager.filter(azienda=azienda).delete()
        Utente._base_manager.filter(azienda=azienda).delete()
