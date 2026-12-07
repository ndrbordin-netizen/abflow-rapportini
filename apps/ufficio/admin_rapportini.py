"""Rapportini nel pannello ufficio: elenco con filtri, approvazione, riepilogo mensile, Excel e PDF."""
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import OuterRef, Subquery, Sum
from django.forms.models import model_to_dict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.http import require_POST

from apps.anagrafiche.models import Cantiere, Cliente
from apps.rapportini import servizi
from apps.rapportini.models import (
    Foto, RegistroModifica, Rapportino, RigaAttivita, RigaMateriale, RigaMezzo, RigaOperatore, Stato,
)

from . import esportazioni, riepilogo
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
        return format_html('<a href="{}" target="_blank"><img src="{}" style="max-height:90px;border-radius:4px"></a>',
                           url, url)


class RegistroInline(InlineAzienda):
    model = RegistroModifica
    fields = ("quando", "utente", "azione", "dettaglio")
    readonly_fields = fields
    verbose_name_plural = "registro delle modifiche"
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description="dettaglio")
    def dettaglio(self, obj):
        m = obj.modifiche or {}
        parti = []
        if m.get("nota"):
            parti.append(f"Nota: {m['nota']}")
        for campo, (prima, dopo) in (m.get("campi") or {}).items():
            parti.append(f"{campo}: «{prima}» → «{dopo}»")
        if m.get("messaggio"):
            parti.append(m["messaggio"])
        return " · ".join(parti) or "-"


class FiltroCantiere(admin.RelatedFieldListFilter):
    """Se è scelto un cliente, mostra solo i suoi cantieri."""

    def field_choices(self, field, request, model_admin):
        qs = Cantiere.objects.select_related("cliente")
        cliente = request.GET.get("cliente__id__exact")
        if cliente:
            qs = qs.filter(cliente_id=cliente)
        return [(c.pk, str(c)) for c in qs]


@admin.register(Rapportino, site=sito_ufficio)
class RapportinoAdmin(AdminAzienda):
    list_display = ("numero_display", "data", "cliente", "cantiere", "compilato_da", "ore_display", "stato_display",
                    "pdf_link")
    list_display_links = ("numero_display", "data")
    list_filter = (
        "stato",
        ("data", admin.DateFieldListFilter),
        "cliente",
        ("cantiere", FiltroCantiere),
        ("compilato_da", FiltroUtenteAzienda),
    )
    date_hierarchy = "data"
    search_fields = ("note", "cliente__nome", "cantiere__nome", "cantiere__comune", "firma_nome", "nota_ufficio",
                     "righe_attivita__attivita__nome", "righe_materiali__descrizione", "compilato_da__first_name",
                     "compilato_da__last_name")
    search_help_text = "Cerca in cliente, cantiere, note, attività, materiali, operatore e firma."
    list_select_related = ("cliente", "cantiere", "compilato_da")
    list_per_page = 50
    actions = ["approva_selezionati", "esporta_selezionati_excel"]
    readonly_fields = (
        "numero_display", "stato", "nota_ufficio", "inviato_il", "approvato_il", "approvato_da", "creato_il",
        "firma_anteprima", "firma_nome", "firmato_il", "posizione",
    )
    fieldsets = (
        (None, {"fields": ("numero_display", "stato", "nota_ufficio", "data", "cliente", "cantiere", "compilato_da")}),
        ("Note", {"fields": ("note",)}),
        ("Firma", {"fields": ("firma_anteprima", "firma_nome", "firmato_il")}),
        ("Posizione e date", {"fields": ("posizione", "creato_il", "inviato_il", "approvato_il", "approvato_da")}),
    )
    inlines = [RigaAttivitaInline, RigaOperatoreInline, RigaMezzoInline, RigaMaterialeInline, FotoInline,
               RegistroInline]

    def get_queryset(self, request):
        # Subquery: la somma resta giusta anche quando la ricerca aggiunge join sulle righe.
        ore = (
            RigaAttivita.tutti.filter(rapportino=OuterRef("pk"))
            .values("rapportino").annotate(t=Sum("ore")).values("t")
        )
        return super().get_queryset(request).annotate(ore_totali_ann=Subquery(ore))

    # ------------------------------------------------------------ colonne
    @admin.display(description="numero", ordering="progressivo")
    def numero_display(self, obj):
        return obj.numero

    @admin.display(description="ore", ordering="ore_totali_ann")
    def ore_display(self, obj):
        ore = getattr(obj, "ore_totali_ann", None)
        return "-" if ore is None else f"{ore:.2f}".replace(".", ",")

    @admin.display(description="stato", ordering="stato")
    def stato_display(self, obj):
        return format_html('<span class="stato stato-{}">{}</span>', obj.stato, obj.get_stato_display())

    @admin.display(description="PDF")
    def pdf_link(self, obj):
        return format_html('<a href="{}" target="_blank">PDF</a>', reverse("ufficio:rapportini_pdf", args=[obj.pk]))

    @admin.display(description="firma")
    def firma_anteprima(self, obj):
        if not obj.pk or not obj.firma_immagine:
            return "Nessuna firma"
        url = reverse("rapportini:file_firma", args=[obj.pk])
        return format_html('<img src="{}" style="max-height:120px;background:#fff;border:1px solid #ccc">', url)

    @admin.display(description="posizione GPS")
    def posizione(self, obj):
        if obj.lat is None or obj.lng is None:
            return "-"
        return format_html(
            '<a href="https://www.openstreetmap.org/?mlat={}&amp;mlon={}#map=17/{}/{}" target="_blank" rel="noopener">'
            "{}, {}</a>", obj.lat, obj.lng, obj.lat, obj.lng, obj.lat, obj.lng)

    # ------------------------------------------------------------ azioni in blocco
    @admin.action(description="Approva i rapportini selezionati")
    def approva_selezionati(self, request, queryset):
        approvati, saltati = 0, 0
        for r in queryset.filter(stato=Stato.INVIATO):
            servizi.approva(r, request.user)
            approvati += 1
        saltati = queryset.exclude(stato=Stato.APPROVATO).count()
        if approvati:
            self.message_user(request, f"Approvati {approvati} rapportini.", messages.SUCCESS)
        if saltati:
            self.message_user(request, f"{saltati} rapportini non erano in stato «Inviato» e non sono stati approvati.",
                              messages.WARNING)

    @admin.action(description="Esporta in Excel i rapportini selezionati")
    def esporta_selezionati_excel(self, request, queryset):
        return esportazioni.excel_elenco(queryset, request.user.azienda)

    # ------------------------------------------------------------ registro delle modifiche dopo l'approvazione
    def save_model(self, request, obj, form, change):
        if change and obj.stato == Stato.APPROVATO and form.changed_data:
            originale = Rapportino.objects.get(pk=obj.pk)
            prima, dopo = model_to_dict(originale), model_to_dict(obj)
            request._modifiche_rapportino = {
                form.fields[c].label or c: [self._testo(form, c, prima.get(c)), self._testo(form, c, dopo.get(c))]
                for c in form.changed_data
            }
        super().save_model(request, obj, form, change)

    @staticmethod
    def _testo(form, campo, valore):
        f = form.fields.get(campo)
        if hasattr(f, "queryset") and valore:
            ogg = f.queryset.model._default_manager.filter(pk=valore).first()
            return str(ogg) if ogg else str(valore)
        if hasattr(valore, "strftime"):
            return valore.strftime("%d/%m/%Y")
        return "" if valore is None else str(valore)

    def log_change(self, request, obj, message):
        voce = super().log_change(request, obj, message)
        if obj.stato == Stato.APPROVATO:
            campi = getattr(request, "_modifiche_rapportino", {})
            testo = voce.get_change_message() if voce else ""
            if campi or testo:
                RegistroModifica.objects.create(
                    rapportino=obj, utente=request.user, azione="modificato dopo l'approvazione",
                    modifiche={"campi": campi, "messaggio": testo},
                )
        return voce

    # ------------------------------------------------------------ pagine su misura
    def get_urls(self):
        vista = self.admin_site.admin_view
        return [
            path("riepilogo/", vista(self.vista_riepilogo), name="rapportini_riepilogo"),
            path("esporta/", vista(self.vista_esporta_elenco), name="rapportini_esporta"),
            path("<int:pk>/pdf/", vista(self.vista_pdf), name="rapportini_pdf"),
            path("<int:pk>/revisione/", vista(self.vista_revisione), name="rapportini_revisione"),
            path("<int:pk>/approva/", vista(require_POST(self.vista_approva)), name="rapportini_approva"),
            path("<int:pk>/rimanda/", vista(require_POST(self.vista_rimanda)), name="rapportini_rimanda"),
        ] + super().get_urls()

    def _oggetto(self, request, pk):
        if not self.has_view_permission(request):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        return get_object_or_404(self.get_queryset(request), pk=pk)

    def vista_pdf(self, request, pk):
        return esportazioni.risposta_pdf(self._oggetto(request, pk), scarica=request.GET.get("scarica") == "1")

    def vista_revisione(self, request, pk):
        r = self._oggetto(request, pk)
        contesto = {
            **self.admin_site.each_context(request),
            "title": f"Revisione rapportino {r.numero}",
            "r": r,
            "opts": self.model._meta,
            "righe_attivita": r.righe_attivita.select_related("attivita"),
            "righe_operatori": r.righe_operatori.select_related("operatore"),
            "righe_mezzi": r.righe_mezzi.select_related("mezzo"),
            "righe_materiali": r.righe_materiali.all(),
            "foto": r.foto.all(),
            "avvisi": servizi.avvisi_ore_giornaliere(r) if r.stato != Stato.BOZZA else [],
        }
        return render(request, "ufficio/revisione.html", contesto)

    def _prossimo_da_approvare(self, request, dopo):
        succ = self.get_queryset(request).filter(stato=Stato.INVIATO).exclude(pk=dopo.pk).order_by("data", "progressivo")
        return succ.first()

    def vista_approva(self, request, pk):
        r = self._oggetto(request, pk)
        try:
            servizi.approva(r, request.user)
            self.message_user(request, f"Rapportino {r.numero} approvato.", messages.SUCCESS)
        except ValidationError as e:
            self.message_user(request, " ".join(e.messages), messages.ERROR)
            return redirect("ufficio:rapportini_revisione", pk=pk)
        prossimo = self._prossimo_da_approvare(request, r) if request.POST.get("prossimo") else None
        if prossimo:
            return redirect("ufficio:rapportini_revisione", pk=prossimo.pk)
        return redirect(reverse("ufficio:rapportini_rapportino_changelist") + "?stato__exact=inviato")

    def vista_rimanda(self, request, pk):
        r = self._oggetto(request, pk)
        try:
            servizi.rimanda_da_correggere(r, request.user, request.POST.get("nota", ""))
            self.message_user(request, f"Rapportino {r.numero} rimandato all'operatore da correggere.",
                              messages.SUCCESS)
        except ValidationError as e:
            self.message_user(request, " ".join(e.messages), messages.ERROR)
            return redirect("ufficio:rapportini_revisione", pk=pk)
        return redirect(reverse("ufficio:rapportini_rapportino_changelist") + "?stato__exact=inviato")

    def vista_esporta_elenco(self, request):
        """Excel dell'elenco con gli stessi filtri e la stessa ricerca della pagina."""
        cl = self.get_changelist_instance(request)
        return esportazioni.excel_elenco(cl.get_queryset(request), request.user.azienda)

    def vista_riepilogo(self, request):
        oggi = timezone.localdate()
        anno, mese = riepilogo.mese_da_testo(request.GET.get("mese"), oggi)
        cliente_id = request.GET.get("cliente") or None
        cantiere_id = request.GET.get("cantiere") or None
        solo_approvati = request.GET.get("solo_approvati") == "1"
        clienti = Cliente.objects.all()
        cantieri = Cantiere.objects.select_related("cliente")
        if cliente_id:
            cantieri = cantieri.filter(cliente_id=cliente_id)
        if cliente_id and not clienti.filter(pk=cliente_id).exists():
            cliente_id = None
        if cantiere_id and not cantieri.filter(pk=cantiere_id).exists():
            cantiere_id = None
        rip = riepilogo.calcola(anno, mese, cliente_id, cantiere_id, solo_approvati)
        if request.GET.get("formato") == "excel":
            return esportazioni.excel_riepilogo(rip, request.user.azienda)
        contesto = {
            **self.admin_site.each_context(request),
            "title": f"Riepilogo mensile – {rip.titolo}",
            "opts": self.model._meta,
            "rip": rip,
            "mese_valore": f"{anno}-{mese:02d}",
            "clienti": clienti,
            "cantieri": cantieri,
            "cliente_id": str(cliente_id or ""),
            "cantiere_id": str(cantiere_id or ""),
            "solo_approvati": solo_approvati,
            "querystring": request.GET.urlencode(),
        }
        return render(request, "ufficio/riepilogo.html", contesto)

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["da_approvare"] = self.get_queryset(request).filter(stato=Stato.INVIATO).count()
        extra_context.setdefault("title", "Rapportini")
        return super().changelist_view(request, extra_context)
