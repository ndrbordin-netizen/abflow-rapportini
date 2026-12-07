from django.conf import settings
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect

from .forms import FormAccesso

UTENTI_DEMO = [
    {"email": "ufficio@demo.abflow.it", "password": "demo", "ruolo": "Titolare / Ufficio"},
    {"email": "operatore@demo.abflow.it", "password": "demo", "ruolo": "Operatore"},
]


class Accedi(auth_views.LoginView):
    template_name = "registration/login.html"
    authentication_form = FormAccesso
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        contesto = super().get_context_data(**kwargs)
        contesto["utenti_demo"] = UTENTI_DEMO if settings.DEMO_MODE else []
        return contesto


def smista(request):
    """Dopo l'accesso: ufficio, app operatori o superadmin a seconda del ruolo."""
    utente = request.user
    if not utente.is_authenticated:
        return redirect("accedi")
    if utente.azienda_id is None:
        if utente.is_superuser:
            return redirect("superadmin:index")
        return redirect("accedi")
    if utente.e_titolare:
        return redirect("ufficio:index")
    return redirect("pwa:home")
