from django.db import models

from .contesto import azienda_corrente_id, filtro_disattivato


class ManagerAzienda(models.Manager):
    """Manager di default: restituisce solo i record dell'azienda corrente.

    `percorso_azienda` è il campo (anche attraverso relazioni) che porta
    all'azienda. È un attributo di classe perché Django ricrea il manager
    senza argomenti per le relazioni inverse (es. rapportino.righe_attivita).
    """

    percorso_azienda = "azienda"

    def get_queryset(self):
        qs = super().get_queryset()
        if filtro_disattivato():
            return qs
        azienda_id = azienda_corrente_id()
        if azienda_id is None:
            return qs.none()
        return qs.filter(**{f"{self.percorso_azienda}_id": azienda_id})


class ManagerFiglioRapportino(ManagerAzienda):
    """Per righe, foto e registro: l'azienda è quella del rapportino."""

    percorso_azienda = "rapportino__azienda"
