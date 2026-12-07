import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
from apps.aziende.models import ModelloAzienda, ModelloFiglioRapportino, Unita

ORE_MIN = Decimal("0.25")
ORE_MAX = Decimal("24")


def valida_ore(valore):
    if valore is None:
        return
    if valore <= 0 or valore > ORE_MAX:
        raise ValidationError("Le ore devono essere maggiori di 0 e al massimo 24.")
    if (valore * 4) % 1 != 0:
        raise ValidationError("Le ore vanno indicate a passi di 0,25 (un quarto d'ora).")


def campo_ore(nome="ore"):
    return models.DecimalField(nome, max_digits=5, decimal_places=2, validators=[valida_ore])


def _cartella_rapportino(rapportino):
    return f"aziende/{rapportino.azienda_id}/rapportini/{rapportino.uuid_client}"


def percorso_firma(istanza, nome_file):
    return f"{_cartella_rapportino(istanza)}/firma-{uuid.uuid4().hex[:8]}.png"


def percorso_foto(istanza, nome_file):
    estensione = (nome_file.rsplit(".", 1)[-1] if "." in nome_file else "jpg").lower()[:5]
    return f"{_cartella_rapportino(istanza.rapportino)}/foto-{uuid.uuid4().hex[:10]}.{estensione}"


class Stato(models.TextChoices):
    BOZZA = "bozza", "Bozza"
    INVIATO = "inviato", "Inviato"
    APPROVATO = "approvato", "Approvato"
    DA_CORREGGERE = "da_correggere", "Da correggere"


STATI_MODIFICABILI_OPERATORE = (Stato.BOZZA, Stato.DA_CORREGGERE)


class Rapportino(ModelloAzienda):
    anno = models.PositiveSmallIntegerField("anno numerazione", null=True, blank=True, editable=False)
    progressivo = models.PositiveIntegerField("progressivo", null=True, blank=True, editable=False)
    data = models.DateField("data")
    cliente = models.ForeignKey(Cliente, on_delete=models.RESTRICT, related_name="rapportini", verbose_name="cliente")
    cantiere = models.ForeignKey(
        Cantiere, on_delete=models.RESTRICT, related_name="rapportini", verbose_name="cantiere / appezzamento"
    )
    compilato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, related_name="rapportini_compilati",
        verbose_name="compilato da",
    )
    stato = models.CharField("stato", max_length=15, choices=Stato.choices, default=Stato.BOZZA)
    nota_ufficio = models.TextField("nota dell'ufficio", blank=True)
    note = models.TextField("note", blank=True)
    lat = models.DecimalField("latitudine", max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField("longitudine", max_digits=9, decimal_places=6, null=True, blank=True)
    firma_immagine = models.ImageField("firma", upload_to=percorso_firma, blank=True)
    firma_nome = models.CharField("nome di chi firma", max_length=150, blank=True)
    firmato_il = models.DateTimeField("firmato il", null=True, blank=True)
    creato_il = models.DateTimeField("creato il", auto_now_add=True)
    modificato_il = models.DateTimeField("modificato il", auto_now=True)
    inviato_il = models.DateTimeField("inviato il", null=True, blank=True)
    approvato_il = models.DateTimeField("approvato il", null=True, blank=True)
    approvato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="rapportini_approvati", verbose_name="approvato da",
    )
    uuid_client = models.UUIDField("identificativo dispositivo", default=uuid.uuid4, editable=False)

    class Meta:
        verbose_name = "rapportino"
        verbose_name_plural = "rapportini"
        ordering = ["-data", "-progressivo", "-creato_il"]
        constraints = [
            models.UniqueConstraint(fields=["azienda", "uuid_client"], name="rapportino_uuid_unico"),
            models.UniqueConstraint(
                fields=["azienda", "anno", "progressivo"],
                condition=models.Q(progressivo__isnull=False),
                name="rapportino_numero_unico",
            ),
        ]
        indexes = [models.Index(fields=["azienda", "data"]), models.Index(fields=["azienda", "stato"])]

    def __str__(self):
        return f"Rapportino {self.numero} del {self.data:%d/%m/%Y}" if self.data else "Rapportino"

    @property
    def numero(self):
        if self.progressivo:
            return f"{self.anno}/{self.progressivo:04d}"
        return "bozza"

    @property
    def modificabile_da_operatore(self):
        return self.stato in STATI_MODIFICABILI_OPERATORE

    def clean(self):
        super().clean()
        if self.cantiere_id and self.cliente_id and self.cantiere.cliente_id != self.cliente_id:
            raise ValidationError({"cantiere": "Il cantiere scelto non appartiene a questo cliente."})

    def ore_totali(self):
        return sum((r.ore for r in self.righe_attivita.all()), Decimal("0"))


class RigaAttivita(ModelloFiglioRapportino):
    rapportino = models.ForeignKey(Rapportino, on_delete=models.CASCADE, related_name="righe_attivita")
    attivita = models.ForeignKey(Attivita, on_delete=models.RESTRICT, verbose_name="attività")
    ore = campo_ore()
    quantita = models.DecimalField(
        "quantità", max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    unita = models.CharField("unità", max_length=3, choices=Unita.choices, blank=True)

    class Meta:
        verbose_name = "attività svolta"
        verbose_name_plural = "attività svolte"
        ordering = ["pk"]

    def __str__(self):
        return f"{self.attivita} – {self.ore} h"

    def importo_stimato(self):
        if self.attivita.tariffa_oraria is None:
            return None
        return (self.ore * self.attivita.tariffa_oraria).quantize(Decimal("0.01"))


class RigaOperatore(ModelloFiglioRapportino):
    rapportino = models.ForeignKey(Rapportino, on_delete=models.CASCADE, related_name="righe_operatori")
    operatore = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.RESTRICT, verbose_name="operatore")
    ore = campo_ore()

    class Meta:
        verbose_name = "operatore presente"
        verbose_name_plural = "operatori presenti"
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["rapportino", "operatore"], name="operatore_unico_per_rapportino")
        ]

    def __str__(self):
        return f"{self.operatore} – {self.ore} h"



class RigaMezzo(ModelloFiglioRapportino):
    rapportino = models.ForeignKey(Rapportino, on_delete=models.CASCADE, related_name="righe_mezzi")
    mezzo = models.ForeignKey(Mezzo, on_delete=models.RESTRICT, verbose_name="mezzo")
    ore = campo_ore("ore di utilizzo")

    class Meta:
        verbose_name = "mezzo usato"
        verbose_name_plural = "mezzi usati"
        ordering = ["pk"]

    def __str__(self):
        return f"{self.mezzo} – {self.ore} h"


class RigaMateriale(ModelloFiglioRapportino):
    rapportino = models.ForeignKey(Rapportino, on_delete=models.CASCADE, related_name="righe_materiali")
    descrizione = models.CharField("descrizione", max_length=200)
    quantita = models.DecimalField(
        "quantità", max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
    )
    unita = models.CharField("unità", max_length=20, blank=True)

    class Meta:
        verbose_name = "materiale usato"
        verbose_name_plural = "materiali usati"
        ordering = ["pk"]

    def __str__(self):
        return self.descrizione


class Foto(ModelloFiglioRapportino):
    rapportino = models.ForeignKey(Rapportino, on_delete=models.CASCADE, related_name="foto")
    file = models.ImageField("file", upload_to=percorso_foto)
    didascalia = models.CharField("didascalia", max_length=200, blank=True)
    scattata_il = models.DateTimeField("scattata il", null=True, blank=True)

    class Meta:
        verbose_name = "foto"
        verbose_name_plural = "foto"
        ordering = ["pk"]

    def __str__(self):
        return self.didascalia or f"Foto {self.pk}"


class RegistroModifica(ModelloFiglioRapportino):
    """Chi ha modificato un rapportino già approvato, quando e cosa."""

    rapportino = models.ForeignKey(Rapportino, on_delete=models.CASCADE, related_name="registro")
    utente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    quando = models.DateTimeField("quando", auto_now_add=True)
    azione = models.CharField("azione", max_length=50)
    modifiche = models.JSONField("modifiche", default=dict)

    class Meta:
        verbose_name = "modifica registrata"
        verbose_name_plural = "registro modifiche"
        ordering = ["-quando"]

    def __str__(self):
        return f"{self.azione} – {self.quando:%d/%m/%Y %H:%M}"
