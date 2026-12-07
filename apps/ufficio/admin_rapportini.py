from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from apps.rapportini.models import Foto, Rapportino, RigaAttivita, RigaMateriale, RigaMezzo, RigaOperatore

from .sito import AdminAzienda, FiltroUtenteAzienda, InlineAzienda, sito_ufficio


class RigaAttivitaInline(InlineAzienda):
    model = RigaAttivita
    fields = ("attivita", "ore", "quantita", "unita")


class RigaOperatoreInline(InlineAzienda):
    model = RigaOperatore
    fields = ("operatore", "ore")


class RigaMezzoInline(InlineAzienda):
    model = RigaMezzo
    fields = ("mezzo", "ore")


class RigaMaterialeInline(InlineAzienda):
    model = RigaMateriale
    fields = ("descrizione", "quantita", "unita")


class FotoInline(InlineAzienda):
    model = Foto
    fields = ("anteprima", "didascalia", "scattata_il")
    readonly_fields = ("anteprima", "scattata_il")

    def has_add_permission(self, request, obj=None):
        return False  # le foto arrivano dall'app operatori

    @admin.display(description="foto")
    def anteprima(self, obj):
        if not obj.pk:
            return "-"
        url = reverse("rapportini:file_foto", args=[obj.pk])
        return format_html('<a href="{}" target="_blank"><img src="{}" style="max-height:90px;border-radius:4px"></a>', url, url)


@admin.register(Rapportino, site=sito_ufficio)
class RapportinoAdmin(AdminAzienda):
    list_display = ("numero_display", "data", "cliente", "cantiere", "compilato_da", "stato")
    list_filter = ("stato", ("compilato_da", FiltroUtenteAzienda), "cliente", "cantiere")
    date_hierarchy = "data"
    search_fields = ("note", "cliente__nome", "cantiere__nome", "firma_nome", "nota_ufficio")
    list_select_related = ("cliente", "cantiere", "compilato_da")
    readonly_fields = (
        "numero_display", "stato", "inviato_il", "approvato_il", "approvato_da", "creato_il", "firma_anteprima",
    )
    fieldsets = (
        (None, {"fields": ("numero_display", "data", "cliente", "cantiere", "compilato_da", "stato")}),
        ("Note", {"fields": ("note", "nota_ufficio")}),
        ("Firma", {"fields": ("firma_anteprima", "firma_nome", "firmato_il")}),
        ("Posizione", {"fields": (("lat", "lng"),)}),
        ("Date", {"fields": ("creato_il", "inviato_il", "approvato_il", "approvato_da")}),
    )
    inlines = [RigaAttivitaInline, RigaOperatoreInline, RigaMezzoInline, RigaMaterialeInline, FotoInline]

    @admin.display(description="firma")
    def firma_anteprima(self, obj):
        if not obj.pk or not obj.firma_immagine:
            return "Nessuna firma"
        url = reverse("rapportini:file_firma", args=[obj.pk])
        return format_html('<img src="{}" style="max-height:120px;background:#fff;border:1px solid #ccc">', url)

    @admin.display(description="numero", ordering="progressivo")
    def numero_display(self, obj):
        return obj.numero
