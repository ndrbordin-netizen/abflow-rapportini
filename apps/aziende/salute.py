from django.db import connection
from django.http import HttpResponse


class MiddlewareSalute:
    """Risponde a /salute/ prima dei controlli su dominio e HTTPS: serve al controllo di Render."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/salute/":
            with connection.cursor() as c:
                c.execute("SELECT 1")
            return HttpResponse("ok", content_type="text/plain")
        return self.get_response(request)
