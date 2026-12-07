from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.rapportini.servizi import rapportini_visibili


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
