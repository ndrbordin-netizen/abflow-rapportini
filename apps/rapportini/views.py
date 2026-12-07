"""Accesso protetto a foto, firme e logo: solo per gli utenti dell'azienda."""
import mimetypes

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404

from .models import Foto
from .servizi import rapportini_visibili


def _servi_file(campo_file):
    if not campo_file:
        raise Http404
    if settings.S3_BUCKET:
        # URL firmato e a scadenza (5 minuti).
        return HttpResponseRedirect(campo_file.url)
    try:
        f = campo_file.open("rb")
    except (FileNotFoundError, OSError):
        raise Http404
    tipo = mimetypes.guess_type(campo_file.name)[0] or "application/octet-stream"
    risposta = FileResponse(f, content_type=tipo)
    risposta["Cache-Control"] = "private, max-age=3600"
    return risposta


def _rapportini_per(utente):
    if utente.e_titolare:
        from .models import Rapportino

        return Rapportino.objects.all()
    return rapportini_visibili(utente)


@login_required
def file_foto(request, pk):
    foto = get_object_or_404(Foto.objects.filter(rapportino__in=_rapportini_per(request.user)), pk=pk)
    return _servi_file(foto.file)


@login_required
def file_firma(request, pk):
    rapportino = get_object_or_404(_rapportini_per(request.user), pk=pk)
    return _servi_file(rapportino.firma_immagine)


@login_required
def file_logo(request):
    if request.azienda is None:
        raise Http404
    return _servi_file(request.azienda.logo)
