"""In modalità demo gli account di prova non si possono rompere (password, disattivazione, cancellazione)."""
from django.conf import settings

from .dati import EMAIL_DEMO


def account_protetto(utente):
    return settings.DEMO_MODE and utente is not None and (utente.email or "").lower() in EMAIL_DEMO.values()
