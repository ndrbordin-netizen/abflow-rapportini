from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.aziende.models import ModelloAzienda, Unita


class Cliente(ModelloAzienda):
    nome = models.CharField("nome", max_length=200)
    piva_cf = models.CharField("P.IVA / codice fiscale", max_length=20, blank=True)
    indirizzo = models.CharField("indirizzo", max_length=250, blank=True)
    email = models.EmailField("email", blank=True)
    telefono = models.CharField("telefono", max_length=40, blank=True)
    note = models.TextField("note", blank=True)
    attivo = models.BooleanField("attivo", default=True)

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clienti"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Cantiere(ModelloAzienda):
    class UnitaSuperficie(models.TextChoices):
        ETTARI = "ha", "Ettari"
        METRI_QUADRI = "mq", "Metri quadri"

    cliente = models.ForeignKey(
        Cliente, on_delete=models.RESTRICT, related_name="cantieri", verbose_name="cliente"
    )
    nome = models.CharField("nome", max_length=200)
    indirizzo = models.CharField("indirizzo", max_length=250, blank=True)
    comune = models.CharField("comune", max_length=100, blank=True)
    superficie = models.DecimalField(
        "superficie", max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    unita_superficie = models.CharField(
        "unità superficie", max_length=2, choices=UnitaSuperficie.choices, default=UnitaSuperficie.ETTARI
    )
    lat = models.DecimalField("latitudine", max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField("longitudine", max_digits=9, decimal_places=6, null=True, blank=True)
    note = models.TextField("note", blank=True)
    attivo = models.BooleanField("attivo", default=True)

    class Meta:
        verbose_name = "cantiere / appezzamento"
        verbose_name_plural = "cantieri e appezzamenti"
        ordering = ["cliente__nome", "nome"]

    def __str__(self):
        return f"{self.nome} ({self.comune})" if self.comune else self.nome


class Attivita(ModelloAzienda):
    nome = models.CharField("nome", max_length=150)
    unita_predefinita = models.CharField(
        "unità predefinita", max_length=3, choices=Unita.choices, default=Unita.ORE
    )
    tariffa_oraria = models.DecimalField(
        "tariffa oraria (€)", max_digits=8, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    attiva = models.BooleanField("attiva", default=True)

    class Meta:
        verbose_name = "attività"
        verbose_name_plural = "attività"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Mezzo(ModelloAzienda):
    sigla = models.CharField("sigla", max_length=30)
    descrizione = models.CharField("descrizione", max_length=200, blank=True)
    tipo = models.CharField("tipo", max_length=80, blank=True, help_text="Per esempio trattore, trincia, furgone.")
    targa = models.CharField("targa", max_length=20, blank=True)
    attivo = models.BooleanField("attivo", default=True)

    class Meta:
        verbose_name = "mezzo / attrezzatura"
        verbose_name_plural = "mezzi e attrezzature"
        ordering = ["sigla"]

    def __str__(self):
        return f"{self.sigla} – {self.descrizione}" if self.descrizione else self.sigla

    def clean(self):
        super().clean()
        if self.sigla and Mezzo.tutti.filter(azienda_id=self.azienda_id, sigla__iexact=self.sigla).exclude(pk=self.pk).exists():
            raise ValidationError({"sigla": "Esiste già un mezzo con questa sigla."})
