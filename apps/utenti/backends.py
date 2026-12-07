from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class BackendEmailONomeUtente(ModelBackend):
    """Accesso con email oppure nome utente (senza distinzione maiuscole)."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        Utente = get_user_model()
        if username is None:
            username = kwargs.get(Utente.USERNAME_FIELD)
        if not username or password is None:
            return None
        username = username.strip()
        candidati = list(
            Utente._default_manager.filter(Q(username__iexact=username) | Q(email__iexact=username))[:2]
        )
        if len(candidati) != 1:
            Utente().set_password(password)  # tempo costante contro l'enumerazione
            return None
        utente = candidati[0]
        if utente.check_password(password) and self.user_can_authenticate(utente):
            return utente
        return None

    def user_can_authenticate(self, user):
        if not super().user_can_authenticate(user):
            return False
        if user.azienda_id is not None and not user.azienda.attiva:
            return False
        return True
