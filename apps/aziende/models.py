from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models, transaction

from .contesto import azienda_corrente_id, filtro_disattivato
from .managers import ManagerAzienda, ManagerFiglioRapportino


class Unita(models.TextChoices):
    ORE = "ore", "Ore"
    ETTARI = "ha", "Ettari"
    METRI_QUADRI = "mq", "Metri quadri"
    METRI_LINEARI = "ml", "Metri lineari"
    PEZZI = "pz", "Pezzi"
    QUINTALI = "q", "Quintali"


def unita_tutte():
    return [u.value for u in Unita]


colore_valido = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Inserisci un colore nel formato #RRGGBB.")


def percorso_logo(istanza, nome_file):
    return f"aziende/{istanza.pk or 'nuova'}/logo/{nome_file}"


class Azienda(models.Model):
    """Tenant: ogni cliente di AB Flow è un'azienda separata."""

    ragione_sociale = models.CharField("ragione sociale", max_length=200)
    piva = models.CharField("partita IVA", max_length=20, blank=True)
    logo = models.ImageField("logo", upload_to=percorso_logo, blank=True)
    colore_primario = models.CharField(
        "colore primario", max_length=7, default="#1B2A41", validators=[colore_valido]
    )
    colore_secondario = models.CharField(
        "colore secondario", max_length=7, default="#C2571A", validators=[colore_valido]
    )
    unita_abilitate = models.JSONField(
        "unità di misura usate",
        default=unita_tutte,
        help_text="Unità proposte nei rapportini.",
    )
    firma_obbligatoria = models.BooleanField("firma obbligatoria all'invio", default=False)
    foto_obbligatoria = models.BooleanField("almeno una foto obbligatoria all'invio", default=False)
    attiva = models.BooleanField("attiva", default=True)
    creata_il = models.DateTimeField("creata il", auto_now_add=True)

    class Meta:
        verbose_name = "azienda"
        verbose_name_plural = "aziende"
        ordering = ["ragione_sociale"]

    def __str__(self):
        return self.ragione_sociale

    def clean(self):
        validi = set(unita_tutte())
        if not isinstance(self.unita_abilitate, list) or not set(self.unita_abilitate) <= validi:
            raise ValidationError({"unita_abilitate": "Unità di misura non valide."})

    def scelte_unita(self, con_ore=True):
        abilitate = set(self.unita_abilitate or unita_tutte())
        return [
            (u.value, u.label)
            for u in Unita
            if u.value in abilitate and (con_ore or u != Unita.ORE)
        ]


class ErroreAzienda(Exception):
    """Tentativo di leggere o scrivere dati di un'altra azienda."""


def _azienda_di(oggetto):
    """Id dell'azienda a cui appartiene un oggetto collegato (o None)."""
    if hasattr(oggetto, "azienda_id"):
        return oggetto.azienda_id
    return None


def controlla_relazioni(istanza, azienda_id, escludi=("azienda",)):
    """Verifica che ogni chiave esterna punti a un oggetto della stessa azienda."""
    errori = {}
    for campo in istanza._meta.concrete_fields:
        if not campo.is_relation or campo.name in escludi or not campo.many_to_one:
            continue
        valore_id = getattr(istanza, campo.attname)
        if valore_id is None:
            continue
        modello = campo.related_model
        if not any(f.name == "azienda" for f in modello._meta.concrete_fields):
            continue
        azienda_collegata = (
            modello._base_manager.filter(pk=valore_id).values_list("azienda_id", flat=True).first()
        )
        if azienda_collegata != azienda_id:
            errori[campo.name] = "Il valore scelto non appartiene alla tua azienda."
    if errori:
        raise ValidationError(errori)


def _controlla_contesto(azienda_id):
    if filtro_disattivato():
        return
    corrente = azienda_corrente_id()
    if corrente is not None and corrente != azienda_id:
        raise ErroreAzienda("Operazione su dati di un'altra azienda non consentita.")


class ModelloAzienda(models.Model):
    """Base per tutti i dati che appartengono a un'azienda."""

    azienda = models.ForeignKey(
        Azienda, on_delete=models.CASCADE, related_name="+", verbose_name="azienda", editable=False
    )

    objects = ManagerAzienda()
    tutti = models.Manager()  # senza filtro: solo per codice di sistema

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.azienda_id is None:
            self.azienda_id = azienda_corrente_id()
        if self.azienda_id is not None:
            controlla_relazioni(self, self.azienda_id)

    def save(self, *args, **kwargs):
        if self.azienda_id is None:
            self.azienda_id = azienda_corrente_id()
        if self.azienda_id is None:
            raise ErroreAzienda(f"{self._meta.verbose_name}: azienda non indicata.")
        _controlla_contesto(self.azienda_id)
        try:
            controlla_relazioni(self, self.azienda_id)
        except ValidationError as e:
            raise ErroreAzienda(str(e.message_dict)) from e
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        _controlla_contesto(self.azienda_id)
        return super().delete(*args, **kwargs)


class ModelloFiglioRapportino(models.Model):
    """Base per righe e foto: l'azienda è quella del rapportino."""

    objects = ManagerFiglioRapportino()
    tutti = models.Manager()

    class Meta:
        abstract = True

    @property
    def azienda_id(self):
        return self.rapportino.azienda_id if self.rapportino_id else None

    def clean(self):
        super().clean()
        if self.rapportino_id:
            controlla_relazioni(self, self.rapportino.azienda_id, escludi=("rapportino",))

    def save(self, *args, **kwargs):
        azienda_id = self.rapportino.azienda_id
        _controlla_contesto(azienda_id)
        try:
            controlla_relazioni(self, azienda_id, escludi=("rapportino",))
        except ValidationError as e:
            raise ErroreAzienda(str(e.message_dict)) from e
        super().save(*args, **kwargs)


class Contatore(models.Model):
    """Ultimo numero di rapportino assegnato, per azienda e anno."""

    azienda = models.ForeignKey(Azienda, on_delete=models.CASCADE, related_name="+")
    anno = models.PositiveSmallIntegerField()
    ultimo_numero = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "contatore"
        verbose_name_plural = "contatori"
        constraints = [
            models.UniqueConstraint(fields=["azienda", "anno"], name="contatore_unico_azienda_anno")
        ]

    @classmethod
    def prossimo(cls, azienda_id, anno):
        """Restituisce il prossimo numero, bloccando la riga per evitare doppioni."""
        with transaction.atomic():
            cls.objects.get_or_create(azienda_id=azienda_id, anno=anno)
            contatore = cls.objects.select_for_update().get(azienda_id=azienda_id, anno=anno)
            contatore.ultimo_numero += 1
            contatore.save(update_fields=["ultimo_numero"])
            return contatore.ultimo_numero


class ImpostazioniAzienda(Azienda):
    """Stessa tabella di Azienda, mostrata nel pannello ufficio come "Impostazioni"."""

    class Meta:
        proxy = True
        verbose_name = "impostazioni azienda"
        verbose_name_plural = "impostazioni azienda"
