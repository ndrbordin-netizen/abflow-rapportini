from .contesto import contesto_azienda, senza_filtro_azienda


class MiddlewareAzienda:
    """Imposta l'azienda dell'utente collegato per tutta la richiesta.

    - utente di un'azienda: si vedono solo i dati di quell'azienda;
    - superadmin AB Flow (superuser senza azienda): nessun filtro;
    - utente anonimo o senza azienda: nessun dato.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        utente = getattr(request, "user", None)
        request.azienda = None
        if utente is not None and utente.is_authenticated:
            if utente.azienda_id is not None:
                if not utente.azienda.attiva:
                    with contesto_azienda(None):
                        return self.get_response(request)
                request.azienda = utente.azienda
                with contesto_azienda(utente.azienda):
                    return self.get_response(request)
            if utente.is_superuser:
                with senza_filtro_azienda():
                    return self.get_response(request)
        with contesto_azienda(None):
            return self.get_response(request)
