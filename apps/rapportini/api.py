"""API JSON usata dall'app operatori (anche dal service worker per l'invio offline)."""
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from .salvataggio import ErroreDati, leggi_dati, salva_rapportino


def _richiede_operatore(vista):
    def avvolta(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"ok": False, "errori": ["Sessione scaduta: accedi di nuovo."], "accedi": True}, status=401)
        if request.azienda is None:
            return JsonResponse({"ok": False, "errori": ["Utente senza azienda."]}, status=403)
        return vista(request, *args, **kwargs)

    avvolta.__name__ = vista.__name__
    return avvolta


@require_GET
def csrf(request):
    """Restituisce un token CSRF aggiornato (serve anche al service worker)."""
    autenticato = request.user.is_authenticated
    return JsonResponse({
        "csrf": get_token(request),
        "autenticato": autenticato,
        "utente_id": request.user.pk if autenticato else None,
    })


@require_POST
@_richiede_operatore
def salva(request):
    try:
        dati = leggi_dati(request.POST.get("dati"))
        esito = salva_rapportino(
            request.user, dati, foto_nuove=request.FILES.getlist("foto"), firma=request.FILES.get("firma")
        )
    except ErroreDati as e:
        return JsonResponse({"ok": False, "errori": e.errori}, status=e.stato_http)
    r = esito.rapportino
    return JsonResponse(
        {
            "ok": True,
            "id": r.pk,
            "uuid_client": str(r.uuid_client),
            "numero": r.numero,
            "stato": r.stato,
            "stato_testo": r.get_stato_display(),
            "duplicato": esito.duplicato,
            "avvisi": esito.avvisi,
            "url": reverse("pwa:dettaglio", args=[r.pk]),
        },
        status=201 if esito.creato else 200,
    )
