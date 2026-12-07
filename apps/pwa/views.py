import json
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache

from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
from apps.rapportini.servizi import puo_modificare, rapportini_visibili


def richiede_azienda(vista):
    @login_required
    def avvolta(request, *args, **kwargs):
        if request.azienda is None:
            return redirect("smista")
        return vista(request, *args, **kwargs)

    avvolta.__name__ = vista.__name__
    return avvolta


@richiede_azienda
def home(request):
    da = timezone.localdate() - timedelta(days=30)
    rapportini = (
        rapportini_visibili(request.user)
        .filter(data__gte=da)
        .select_related("cliente", "cantiere", "compilato_da")
    )
    return render(request, "pwa/home.html", {"rapportini": rapportini})


def _num(valore):
    return None if valore is None else float(valore)


def _configurazione(request, rapportino=None):
    """Tutto quello che serve al modulo, anche senza rete (finisce nella pagina in cache)."""
    utente = request.user
    azienda = request.azienda
    conf = {
        "utente": {"id": utente.pk, "nome": str(utente), "ruolo": utente.ruolo},
        "clienti": [{"id": c.pk, "nome": c.nome} for c in Cliente.objects.filter(attivo=True)],
        "cantieri": [
            {"id": c.pk, "nome": str(c), "cliente": c.cliente_id}
            for c in Cantiere.objects.filter(attivo=True, cliente__attivo=True)
        ],
        "attivita": [
            {"id": a.pk, "nome": a.nome, "unita": a.unita_predefinita} for a in Attivita.objects.filter(attiva=True)
        ],
        "mezzi": [{"id": m.pk, "nome": str(m)} for m in Mezzo.objects.filter(attivo=True)],
        "operatori": [{"id": u.pk, "nome": str(u)} for u in utente.colleghi_di_squadra()],
        "unita": azienda.scelte_unita(con_ore=False),
        "firma_obbligatoria": azienda.firma_obbligatoria,
        "foto_obbligatoria": azienda.foto_obbligatoria,
        "foto_max": settings.FOTO_MAX_PER_RAPPORTINO,
        "foto_lato_max": settings.FOTO_LATO_MAX_PX,
        "oggi": timezone.localdate().isoformat(),
        "url_salva": reverse("rapportini:api_salva"),
        "url_csrf": reverse("rapportini:api_csrf"),
        "url_home": reverse("pwa:home"),
        "esistente": None,
    }
    if rapportino is not None:
        r = rapportino
        conf["esistente"] = {
            "id": r.pk,
            "uuid_client": str(r.uuid_client),
            "stato": r.stato,
            "nota_ufficio": r.nota_ufficio,
            "data": r.data.isoformat(),
            "cliente": r.cliente_id,
            "cantiere": r.cantiere_id,
            "note": r.note,
            "firma_nome": r.firma_nome,
            "firma_url": reverse("rapportini:file_firma", args=[r.pk]) if r.firma_immagine else None,
            "righe_attivita": [
                {"attivita": x.attivita_id, "ore": _num(x.ore), "quantita": _num(x.quantita), "unita": x.unita}
                for x in r.righe_attivita.all()
            ],
            "righe_operatori": [{"operatore": x.operatore_id, "ore": _num(x.ore)} for x in r.righe_operatori.all()],
            "righe_mezzi": [{"mezzo": x.mezzo_id, "ore": _num(x.ore)} for x in r.righe_mezzi.all()],
            "righe_materiali": [
                {"descrizione": x.descrizione, "quantita": _num(x.quantita), "unita": x.unita}
                for x in r.righe_materiali.all()
            ],
            "foto": [{"id": f.pk, "url": reverse("rapportini:file_foto", args=[f.pk])} for f in r.foto.all()],
        }
    return conf


@richiede_azienda
def nuovo(request):
    return render(request, "pwa/modulo.html", {"conf": _configurazione(request), "titolo": "Nuovo rapportino"})


@richiede_azienda
def modifica(request, pk):
    rapportino = get_object_or_404(rapportini_visibili(request.user), pk=pk)
    if not puo_modificare(request.user, rapportino):
        return redirect("pwa:dettaglio", pk=pk)
    return render(
        request,
        "pwa/modulo.html",
        {"conf": _configurazione(request, rapportino), "titolo": f"Modifica rapportino {rapportino.numero}"},
    )


@richiede_azienda
def dettaglio(request, pk):
    rapportino = get_object_or_404(
        rapportini_visibili(request.user).select_related("cliente", "cantiere", "compilato_da", "approvato_da"),
        pk=pk,
    )
    return render(
        request,
        "pwa/dettaglio.html",
        {
            "r": rapportino,
            "puo_modificare": puo_modificare(request.user, rapportino),
            "righe_attivita": rapportino.righe_attivita.select_related("attivita"),
            "righe_operatori": rapportino.righe_operatori.select_related("operatore"),
            "righe_mezzi": rapportino.righe_mezzi.select_related("mezzo"),
            "righe_materiali": rapportino.righe_materiali.all(),
            "foto": rapportino.foto.all(),
        },
    )


def manifest(request):
    azienda = getattr(request, "azienda", None)
    nome = azienda.ragione_sociale if azienda else "AB Flow Rapportini"
    dati = {
        "name": f"Rapportini – {nome}" if azienda else nome,
        "short_name": "Rapportini",
        "lang": "it",
        "start_url": reverse("pwa:home"),
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#F4F6F8",
        "theme_color": azienda.colore_primario if azienda else "#1B2A41",
        "icons": [
            {"src": static("img/icone/icona-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("img/icone/icona-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("img/icone/icona-maskable-512.png"), "sizes": "512x512", "type": "image/png",
             "purpose": "maskable"},
        ],
    }
    return JsonResponse(dati, content_type="application/manifest+json", json_dumps_params={"ensure_ascii": False})


@never_cache
def service_worker(request):
    risposta = render(
        request,
        "pwa/sw.js",
        {
            "versione": settings.VERSIONE_APP,
            "risorse": json.dumps([
                static("css/app.css"),
                static("js/app.js"),
                static("js/coda.js"),
                static("js/modulo.js"),
                static("js/firma.js"),
                static("js/foto.js"),
                static("img/favicon.svg"),
                static("img/logo-abflow.svg"),
                static("img/icone/icona-192.png"),
                static("fonts/inter-latin-400-normal.woff2"),
                static("fonts/inter-latin-500-normal.woff2"),
                static("fonts/inter-latin-600-normal.woff2"),
                static("fonts/space-grotesk-latin-500-normal.woff2"),
                static("fonts/space-grotesk-latin-700-normal.woff2"),
            ]),
            "url_coda": static("js/coda.js"),
        },
        content_type="application/javascript",
    )
    risposta["Service-Worker-Allowed"] = "/"
    return risposta


def offline(request):
    return render(request, "pwa/offline.html")
