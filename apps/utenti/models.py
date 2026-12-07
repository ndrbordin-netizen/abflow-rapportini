from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models

from apps.aziende.contesto import azienda_corrente_id, filtro_disattivato
from apps.aziende.models import Azienda, ModelloAzienda


class ManagerUtenti(UserManager):
    """Il manager di default degli utenti NON filtra per azienda, perché serve
    all'accesso (quando l'azienda non è ancora nota). Per elenchi e menu usare
    sempre `Utente.objects.nella_azienda()`."""

    def nella_azienda(self):
        qs = self.get_queryset()
        if filtro_disattivato():
            return qs
        azienda_id = azienda_corrente_id()
        if azienda_id is None:
            return qs.none()
        return qs.filter(azienda_id=azienda_id)


class Ruolo(models.TextChoices):
    TITOLARE = "titolare", "Titolare / Ufficio"
    CAPOSQUADRA = "caposquadra", "Caposquadra"
    OPERATORE = "operatore", "Operatore"


class Utente(AbstractUser):
    email = models.EmailField("email", unique=True)
    azienda = models.ForeignKey(
        Azienda,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="utenti",
        verbose_name="azienda",
        help_text="Vuota solo per i superadmin AB Flow.",
    )
    ruolo = models.CharField("ruolo", max_length=20, choices=Ruolo.choices, default=Ruolo.OPERATORE)
    squadra = models.ForeignKey(
        "utenti.Squadra",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="membri",
        verbose_name="squadra",
    )

    objects = ManagerUtenti()

    class Meta:
        verbose_name = "utente"
        verbose_name_plural = "utenti"
        ordering = ["last_name", "first_name", "username"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def e_titolare(self):
        return self.azienda_id is not None and self.ruolo == Ruolo.TITOLARE

    @property
    def e_caposquadra(self):
        return self.azienda_id is not None and self.ruolo == Ruolo.CAPOSQUADRA

    def clean(self):
        super().clean()
        if self.email:
            self.email = self.email.strip().lower()
        if self.azienda_id is None and not self.is_superuser:
            self.azienda_id = azienda_corrente_id()
        if self.squadra_id and self.squadra.azienda_id != self.azienda_id:
            raise ValidationError({"squadra": "La squadra non appartiene alla stessa azienda."})
        if not self.is_superuser and self.azienda_id is None:
            raise ValidationError({"azienda": "Ogni utente deve appartenere a un'azienda."})

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def squadre_guidate(self):
        return Squadra.objects.filter(caposquadra=self)

    def colleghi_di_squadra(self):
        """Utenti che il caposquadra può indicare come presenti (lui compreso)."""
        if self.e_caposquadra:
            return Utente.objects.nella_azienda().filter(
                models.Q(squadra__caposquadra=self) | models.Q(pk=self.pk), is_active=True
            ).distinct()
        return Utente.objects.nella_azienda().filter(pk=self.pk)


class Squadra(ModelloAzienda):
    nome = models.CharField("nome", max_length=100)
    caposquadra = models.ForeignKey(
        Utente,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="squadre_guidate_set",
        verbose_name="caposquadra",
    )

    class Meta:
        verbose_name = "squadra"
        verbose_name_plural = "squadre"
        ordering = ["nome"]

    def __str__(self):
        return self.nome
