from django.db import connection
from django.http import HttpResponse


class MiddlewareSalute:
    """Risponde a /health/ (e /salute/) prima dei controlli su dominio e HTTPS.

    Serve al controllo di salute di Coolify o Render, che chiama il contenitore in http con un
    dominio qualsiasi: senza questa scorciatoia riceverebbe un redirect o un errore 400.
    """

    PERCORSI = ("/health/", "/salute/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path in self.PERCORSI:
            with connection.cursor() as c:
                c.execute("SELECT 1")
            return HttpResponse("ok", content_type="text/plain")
        return self.get_response(request)
