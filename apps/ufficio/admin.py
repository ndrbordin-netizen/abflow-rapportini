"""Pannello ufficio: anagrafiche, utenti, squadre, impostazioni azienda e rapportini."""
from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from django.shortcuts import redirect
from django.urls import reverse

from apps.anagrafiche.models import Attivita, Cantiere, Cliente, Mezzo
from apps.aziende.models import ImpostazioniAzienda, Unita
from apps.utenti.models import Ruolo, Squadra, Utente

from apps.demo.protezione import account_protetto

from .admin_rapportini import RapportinoAdmin  # noqa: F401  (registra i rapportini)
from .sito import AdminAzienda, InlineAzienda, sito_ufficio


# ---------------------------------------------------------------- anagrafiche
class CantiereInline(InlineAzienda):
    model = Cantiere
    fields = ("nome", "comune", "superficie", "unita_superficie", "attivo")
    show_change_link = True


@admin.register(Cliente, site=sito_ufficio)
class ClienteAdmin(AdminAzienda):
    list_display = ("nome", "piva_cf", "telefono", "email", "attivo")
    list_filter = ("attivo",)
    search_fields = ("nome", "piva_cf", "email", "indirizzo")
    inlines = [CantiereInline]


@admin.register(Cantiere, site=sito_ufficio)
class CantiereAdmin(AdminAzienda):
    list_display = ("nome", "cliente", "comune", "superficie", "unita_superficie", "attivo")
    list_filter = ("attivo", "cliente")
    search_fields = ("nome", "comune", "indirizzo", "cliente__nome")
    list_select_related = ("cliente",)
    fieldsets = (
        (None, {"fields": ("cliente", "nome", "attivo")}),
        ("Dove si trova", {"fields": ("indirizzo", "comune", ("lat", "lng"))}),
        ("Superficie", {"fields": (("superficie", "unita_superficie"),)}),
        ("Note", {"fields": ("note",)}),
    )


@admin.register(Attivita, site=sito_ufficio)
class AttivitaAdmin(AdminAzienda):
    list_display = ("nome", "unita_predefinita", "tariffa_oraria", "attiva")
    list_filter = ("attiva", "unita_predefinita")
    search_fields = ("nome",)


@admin.register(Mezzo, site=sito_ufficio)
class MezzoAdmin(AdminAzienda):
    list_display = ("sigla", "descrizione", "tipo", "targa", "attivo")
    list_filter = ("attivo", "tipo")
    search_fields = ("sigla", "descrizione", "targa")


# ---------------------------------------------------------------- squadre e utenti
@admin.register(Squadra, site=sito_ufficio)
class SquadraAdmin(AdminAzienda):
    list_display = ("nome", "caposquadra", "numero_membri")
    search_fields = ("nome",)

    @admin.display(description="membri")
    def numero_membri(self, obj):
        return obj.membri.count()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "caposquadra":
            kwargs["queryset"] = Utente.objects.filter(
                azienda_id=request.user.azienda_id, is_active=True,
                ruolo__in=[Ruolo.CAPOSQUADRA, Ruolo.TITOLARE],
            )
            return super(AdminAzienda, self).formfield_for_foreignkey(db_field, request, **kwargs)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class UtenteCreazioneForm(UserCreationForm):
    class Meta:
        model = Utente
        fields = ("username", "email", "first_name", "last_name", "ruolo", "squadra")


class UtenteModificaForm(UserChangeForm):
    class Meta:
        model = Utente
        fields = ("username", "email", "first_name", "last_name", "ruolo", "squadra", "is_active")


@admin.register(Utente, site=sito_ufficio)
class UtenteUfficioAdmin(UserAdmin):
    """Operatori, capisquadra e altri utenti dell'ufficio della stessa azienda."""

    form = UtenteModificaForm
    add_form = UtenteCreazioneForm
    list_display = ("username", "get_full_name", "email", "ruolo", "squadra", "is_active")
    list_filter = ("ruolo", "is_active")
    search_fields = ("username", "first_name", "last_name", "email")
    ordering = ("last_name", "first_name")
    filter_horizontal = ()
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Dati personali", {"fields": ("first_name", "last_name", "email")}),
        ("Ruolo", {"fields": ("ruolo", "squadra", "is_active")}),
        ("Date", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("username", "email", "first_name", "last_name", "ruolo", "squadra",
                       "password1", "password2"),
        }),
    )
    readonly_fields = ("last_login", "date_joined")

    def get_queryset(self, request):
        # Il manager degli utenti non filtra (serve all'accesso): qui filtriamo sempre.
        return super().get_queryset(request).filter(azienda_id=request.user.azienda_id)

    def _e_titolare(self, request, obj=None):
        if not request.user.e_titolare:
            return False
        return obj is None or obj.azienda_id == request.user.azienda_id

    def has_module_permission(self, request):
        return self._e_titolare(request)

    def has_view_permission(self, request, obj=None):
        return self._e_titolare(request, obj)

    def has_add_permission(self, request):
        return self._e_titolare(request)

    def has_change_permission(self, request, obj=None):
        return self._e_titolare(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and (obj.pk == request.user.pk or account_protetto(obj)):
            return False
        return self._e_titolare(request, obj)

    def get_readonly_fields(self, request, obj=None):
        campi = super().get_readonly_fields(request, obj)
        if account_protetto(obj):
            campi = tuple(campi) + ("username", "email", "ruolo", "is_active")
        return campi

    def user_change_password(self, request, id, form_url=""):
        utente = self.get_object(request, id)
        if account_protetto(utente):
            from django.contrib import messages
            from django.shortcuts import redirect

            messages.warning(request, "Nella demo la password degli utenti di prova non si può cambiare.")
            return redirect("ufficio:utenti_utente_change", id)
        return super().user_change_password(request, id, form_url)

    def save_model(self, request, obj, form, change):
        obj.azienda_id = request.user.azienda_id
        obj.is_staff = False
        obj.is_superuser = False
        super().save_model(request, obj, form, change)

    @admin.display(description="nome")
    def get_full_name(self, obj):
        return obj.get_full_name()


# ---------------------------------------------------------------- impostazioni azienda
class ImpostazioniAziendaForm(forms.ModelForm):
    unita_abilitate = forms.MultipleChoiceField(
        label="Unità di misura usate",
        choices=Unita.choices,
        widget=forms.CheckboxSelectMultiple,
        help_text="Le unità proposte agli operatori nei rapportini.",
    )

    class Meta:
        model = ImpostazioniAzienda
        fields = (
            "ragione_sociale", "piva", "logo", "colore_primario", "colore_secondario",
            "unita_abilitate", "firma_obbligatoria", "foto_obbligatoria",
        )
        widgets = {
            "colore_primario": forms.TextInput(attrs={"type": "color"}),
            "colore_secondario": forms.TextInput(attrs={"type": "color"}),
        }


@admin.register(ImpostazioniAzienda, site=sito_ufficio)
class ImpostazioniAziendaAdmin(admin.ModelAdmin):
    form = ImpostazioniAziendaForm
    fieldsets = (
        ("Dati azienda", {"fields": ("ragione_sociale", "piva", "logo")}),
        ("Colori", {"fields": ("colore_primario", "colore_secondario")}),
        ("Rapportini", {"fields": ("unita_abilitate", "firma_obbligatoria", "foto_obbligatoria")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).filter(pk=request.user.azienda_id)

    def has_module_permission(self, request):
        return request.user.e_titolare

    def has_view_permission(self, request, obj=None):
        return request.user.e_titolare and (obj is None or obj.pk == request.user.azienda_id)

    has_change_permission = has_view_permission

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        return redirect(reverse("ufficio:aziende_impostazioniazienda_change", args=[request.user.azienda_id]))

    def response_change(self, request, obj):
        self.message_user(request, "Impostazioni salvate.")
        return redirect(reverse("ufficio:index"))
